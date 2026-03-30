#!/usr/bin/env python3
"""Run the end-to-end OSM site analysis pipeline."""

import argparse
import importlib.util
import json
import sys
from pathlib import Path
from types import SimpleNamespace


SCRIPT_DIR = Path(__file__).resolve().parent


def load_script_module(script_name):
    script_path = SCRIPT_DIR / script_name
    spec = importlib.util.spec_from_file_location(script_name.replace(".py", ""), script_path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


FETCH_MODULE = load_script_module("fetch_osm_context.py")
QUALITY_MODULE = load_script_module("check_quality.py")
RENDER_MODULE = load_script_module("render_static_map.py")


def group_features_by_layer(features):
    grouped = {}
    for feature in features:
        properties = feature.get("properties") or {}
        layer_name = properties.get("layer", "context")
        grouped.setdefault(layer_name, []).append(feature)
    return [{"name": name, "features": items} for name, items in grouped.items()]


def build_report(structured_result, title):
    source_names = ", ".join(source.get("source", "unknown") for source in structured_result.get("source_layers", [])) or "unknown"
    extent = structured_result.get("analysis_extent", {})
    warnings = structured_result.get("warnings") or ["No major warnings recorded."]
    quality_checks = structured_result.get("quality_checks", [])
    validation_actions = structured_result.get("validation_actions") or []

    findings = structured_result.get("derived_metrics") or {}
    if findings:
        findings_lines = "\n".join(f"- `{key}`: {value}" for key, value in findings.items())
    else:
        findings_lines = "- No derived metrics were added in this run."

    quality_lines = "\n".join(
        f"- `{item.get('check', 'check')}` [{item.get('severity', 'unknown')}]: {item.get('message', '')}"
        for item in quality_checks
    ) or "- No quality checks recorded."

    validation_lines = "\n".join(f"- {item}" for item in validation_actions) or "- No external validation actions were recorded."
    warnings_lines = "\n".join(f"- {item}" for item in warnings)

    return f"""# {title}

## Scope

- Task type: `{structured_result.get('task_type', 'site-context')}`
- Sources: {source_names}
- Extent: `{json.dumps(extent, ensure_ascii=True)}`

## Findings

{findings_lines}

## Evidence Quality

- Confidence: `{structured_result.get('confidence_level', 'unknown')}`
{quality_lines}

## Validation and Repair

{validation_lines}

## Risks and Limits

{warnings_lines}
"""


def enrich_structured_result(structured_result, title=None):
    result = json.loads(json.dumps(structured_result))
    quality_report = QUALITY_MODULE.run_quality_checks(result)
    result["quality_checks"] = quality_report["quality_checks"]
    result["warnings"] = quality_report["warnings"]
    result["confidence_level"] = quality_report["confidence_level"]
    result.setdefault("validation_actions", [])
    result.setdefault("derived_metrics", {})
    result["map_payload"] = {
        "title": title or result.get("task_type", "Site Analysis").replace("-", " ").title(),
        "layers": group_features_by_layer(result.get("feature_collection", {}).get("features", [])),
    }
    result["report_payload"] = {
        "title": title or result["map_payload"]["title"],
        "confidence_level": result["confidence_level"],
        "warning_count": len(result["warnings"]),
    }
    return result, quality_report


def execute_pipeline(structured_result, output_dir, title=None):
    output_dir = Path(output_dir)
    output_dir.mkdir(parents=True, exist_ok=True)

    enriched_result, quality_report = enrich_structured_result(structured_result, title=title)
    report_title = title or enriched_result["map_payload"]["title"]
    report_md = build_report(enriched_result, report_title)
    include_transit = enriched_result.get("task_type") != "traffic"
    svg = RENDER_MODULE.render_svg_map(enriched_result, include_transit=include_transit)

    structured_path = output_dir / "structured_result.json"
    quality_path = output_dir / "quality_report.json"
    report_path = output_dir / "report.md"
    map_path = output_dir / "map.svg"

    structured_path.write_text(json.dumps(enriched_result, indent=2) + "\n", encoding="utf-8")
    quality_path.write_text(json.dumps(quality_report, indent=2) + "\n", encoding="utf-8")
    report_path.write_text(report_md, encoding="utf-8")
    map_path.write_text(svg, encoding="utf-8")

    return {
        "structured_result": enriched_result,
        "quality_report": quality_report,
        "paths": {
            "structured_result": structured_path,
            "quality_report": quality_path,
            "report": report_path,
            "map": map_path,
        },
    }


def fetch_structured_result(args):
    fetch_args = SimpleNamespace(
        query=args.query,
        lat=args.lat,
        lon=args.lon,
        south=args.south,
        west=args.west,
        north=args.north,
        east=args.east,
        buffer_degrees=args.buffer_degrees,
        modules=args.modules,
        output=None,
    )
    return FETCH_MODULE.run(fetch_args)


def parse_args(argv):
    parser = argparse.ArgumentParser(description="Run an end-to-end OSM site analysis pipeline.")
    parser.add_argument("--input", help="Existing structured result JSON input")
    parser.add_argument("--output-dir", required=True, help="Directory for pipeline artifacts")
    parser.add_argument("--title", help="Optional report and map title")
    parser.add_argument("--query", help="Place name or address")
    parser.add_argument("--lat", type=float, help="Latitude")
    parser.add_argument("--lon", type=float, help="Longitude")
    parser.add_argument("--south", type=float)
    parser.add_argument("--west", type=float)
    parser.add_argument("--north", type=float)
    parser.add_argument("--east", type=float)
    parser.add_argument("--buffer-degrees", type=float, default=0.01)
    parser.add_argument("--module", dest="modules", action="append", help="Analysis module")
    return parser.parse_args(argv)


def main(argv=None):
    args = parse_args(argv or sys.argv[1:])
    try:
        if args.input:
            structured_result = json.loads(Path(args.input).read_text(encoding="utf-8"))
        else:
            structured_result = fetch_structured_result(args)
        artifacts = execute_pipeline(
            structured_result=structured_result,
            output_dir=args.output_dir,
            title=args.title,
        )
    except Exception as exc:  # pragma: no cover - CLI safety
        print(str(exc), file=sys.stderr)
        return 1

    print(json.dumps({key: str(value) for key, value in artifacts["paths"].items()}, indent=2))
    return 0


if __name__ == "__main__":
    sys.exit(main())
