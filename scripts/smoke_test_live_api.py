#!/usr/bin/env python3
"""Run a live API smoke test for the OSM site analysis skill."""

import argparse
import importlib.util
import json
import sys
from pathlib import Path


SCRIPT_DIR = Path(__file__).resolve().parent


def load_script_module(script_name):
    script_path = SCRIPT_DIR / script_name
    spec = importlib.util.spec_from_file_location(script_name.replace(".py", ""), script_path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


FETCH_MODULE = load_script_module("fetch_osm_context.py")
PIPELINE_MODULE = load_script_module("run_site_analysis.py")


def run_smoke_test(query, modules, output_dir):
    geocoded = FETCH_MODULE.geocode_place(query)
    extent = {
        "south": float(geocoded["boundingbox"][0]),
        "north": float(geocoded["boundingbox"][1]),
        "west": float(geocoded["boundingbox"][2]),
        "east": float(geocoded["boundingbox"][3]),
    }
    overpass_query = FETCH_MODULE.build_overpass_query(
        south=extent["south"],
        west=extent["west"],
        north=extent["north"],
        east=extent["east"],
        modules=modules,
    )
    overpass_result = FETCH_MODULE.fetch_overpass(overpass_query)
    features = [FETCH_MODULE.element_to_feature(element) for element in overpass_result.get("elements", [])]
    structured_result = FETCH_MODULE.build_context_payload(
        site_input={"query": query, "display_name": geocoded.get("display_name")},
        resolved_geometry=FETCH_MODULE.extract_geometry(geocoded),
        task_type=FETCH_MODULE.normalize_modules(modules)[0],
        extent=extent,
        primary_source="overpass",
        features=features,
    )
    artifacts = PIPELINE_MODULE.execute_pipeline(
        structured_result=structured_result,
        output_dir=output_dir,
        title=f"Smoke Test: {query}",
    )
    return {
        "geocoding": {
            "display_name": geocoded.get("display_name"),
            "osm_type": geocoded.get("osm_type"),
        },
        "overpass": {
            "feature_count": len(features),
            "query": overpass_query,
        },
        "artifacts": artifacts["paths"],
    }


def parse_args(argv):
    parser = argparse.ArgumentParser(description="Run a live OSM API smoke test.")
    parser.add_argument("--query", default="Colosseum, Rome")
    parser.add_argument("--module", dest="modules", action="append", help="Analysis module", default=["traffic"])
    parser.add_argument("--output-dir", required=True)
    return parser.parse_args(argv)


def main(argv=None):
    args = parse_args(argv or sys.argv[1:])
    try:
        summary = run_smoke_test(
            query=args.query,
            modules=args.modules,
            output_dir=Path(args.output_dir),
        )
    except Exception as exc:  # pragma: no cover - CLI safety
        print(str(exc), file=sys.stderr)
        return 1

    print(json.dumps({**summary, "artifacts": {k: str(v) for k, v in summary["artifacts"].items()}}, indent=2))
    return 0


if __name__ == "__main__":
    sys.exit(main())
