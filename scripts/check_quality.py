#!/usr/bin/env python3
"""Run lightweight quality checks for OSM site analysis outputs."""

import argparse
import json
import sys


def get_features(structured_result):
    return structured_result.get("feature_collection", {}).get("features", [])


def get_layer_name(feature):
    return (feature.get("properties") or {}).get("layer", "context")


def line_endpoints(feature):
    geometry = feature.get("geometry") or {}
    if geometry.get("type") != "LineString":
        return None
    coordinates = geometry.get("coordinates") or []
    if len(coordinates) < 2:
        return None
    return tuple(coordinates[0]), tuple(coordinates[-1])


def network_components(line_features):
    adjacency = {}
    for feature in line_features:
        endpoints = line_endpoints(feature)
        if not endpoints:
            continue
        start, end = endpoints
        adjacency.setdefault(start, set()).add(end)
        adjacency.setdefault(end, set()).add(start)

    seen = set()
    components = 0
    for node in adjacency:
        if node in seen:
            continue
        components += 1
        stack = [node]
        while stack:
            current = stack.pop()
            if current in seen:
                continue
            seen.add(current)
            stack.extend(adjacency.get(current, ()))
    return components, len(adjacency)


def assess_network_connectivity(features, task_type):
    line_features = [
        feature
        for feature in features
        if (feature.get("geometry") or {}).get("type") == "LineString" and get_layer_name(feature) == "roads"
    ]
    if task_type != "traffic" or len(line_features) < 2:
        return None

    components, nodes = network_components(line_features)
    if nodes == 0:
        return None
    if components <= 1:
        return {
            "check": "network_connectivity",
            "severity": "minor",
            "message": "Line network appears connected at the endpoint level.",
        }

    severity = "severe" if components == len(line_features) else "moderate"
    return {
        "check": "network_connectivity",
        "severity": severity,
        "message": f"Detected {components} disconnected line components across {len(line_features)} features.",
    }


def assess_water_continuity(features, task_type):
    water_lines = [
        feature
        for feature in features
        if (feature.get("geometry") or {}).get("type") == "LineString" and get_layer_name(feature) == "water"
    ]
    if task_type != "hydrology" or len(water_lines) < 2:
        return None

    components, nodes = network_components(water_lines)
    if nodes == 0:
        return None
    if components <= 1:
        return {
            "check": "water_continuity",
            "severity": "minor",
            "message": "Water-connected line features appear continuous at the endpoint level.",
        }

    severity = "severe" if components == len(water_lines) else "moderate"
    return {
        "check": "water_continuity",
        "severity": severity,
        "message": f"Detected {components} disconnected water components across {len(water_lines)} features.",
    }


def polygon_rings(geometry):
    if (geometry or {}).get("type") != "Polygon":
        return []
    return geometry.get("coordinates") or []


def is_closed_ring(ring):
    return len(ring) >= 4 and ring[0] == ring[-1]


def assess_site_boundary_validity(structured_result):
    geometry = structured_result.get("resolved_geometry") or {}
    if geometry.get("type") != "Polygon":
        return None

    rings = polygon_rings(geometry)
    if not rings:
        return {
            "check": "site_boundary_validity",
            "severity": "severe",
            "message": "The site boundary polygon is missing coordinate rings.",
        }

    if any(not is_closed_ring(ring) for ring in rings):
        return {
            "check": "site_boundary_validity",
            "severity": "severe",
            "message": "The site boundary polygon has at least one unclosed ring.",
        }

    return None


def assess_land_use_support(features, task_type):
    if task_type != "land-use":
        return None

    support_features = [
        feature for feature in features if get_layer_name(feature) in {"land-use", "buildings", "amenities"}
    ]
    amenity_count = sum(1 for feature in support_features if get_layer_name(feature) == "amenities")
    land_use_count = sum(1 for feature in support_features if get_layer_name(feature) == "land-use")
    building_count = sum(1 for feature in support_features if get_layer_name(feature) == "buildings")

    if len(support_features) >= 4 and amenity_count >= 1 and (land_use_count >= 1 or building_count >= 2):
        return None

    return {
        "check": "land_use_support",
        "severity": "moderate",
        "message": (
            "Land-use evidence is sparse relative to the requested interpretation; "
            f"found {building_count} buildings, {land_use_count} land-use features, and {amenity_count} amenities."
        ),
    }


def append_check(quality_checks, warnings, check, warning_message=None):
    if not check:
        return
    quality_checks.append(check)
    if warning_message and check["severity"] in {"moderate", "severe"}:
        warnings.append(warning_message)


def run_quality_checks(structured_result):
    features = get_features(structured_result)
    task_type = structured_result.get("task_type", "site-context")
    quality_checks = []
    warnings = []

    if not features:
        quality_checks.append(
            {
                "check": "completeness",
                "severity": "severe",
                "message": "No features were available for analysis in the requested extent.",
            }
        )
        warnings.append("Primary data is empty; conclusions must be treated as low confidence.")
        return {
            "quality_checks": quality_checks,
            "warnings": warnings,
            "confidence_level": "low",
        }

    append_check(
        quality_checks,
        warnings,
        assess_site_boundary_validity(structured_result),
        "Site boundary geometry is invalid; spatial conclusions should be treated cautiously.",
    )
    append_check(
        quality_checks,
        warnings,
        assess_network_connectivity(features, task_type),
        "Road-network continuity is unreliable without external validation.",
    )
    append_check(
        quality_checks,
        warnings,
        assess_water_continuity(features, task_type),
        "Water continuity is unreliable without external validation.",
    )
    append_check(
        quality_checks,
        warnings,
        assess_land_use_support(features, task_type),
        "Land-use evidence is sparse; surrounding-function conclusions should be treated as directional.",
    )

    if not quality_checks:
        quality_checks.append(
            {
                "check": "completeness",
                "severity": "minor",
                "message": "No blocking anomalies were detected by the lightweight checks.",
            }
        )

    severities = [item["severity"] for item in quality_checks]
    if "severe" in severities:
        confidence_level = "low"
    elif "moderate" in severities:
        confidence_level = "medium"
    else:
        confidence_level = "high"

    return {
        "quality_checks": quality_checks,
        "warnings": warnings,
        "confidence_level": confidence_level,
    }


def parse_args(argv):
    parser = argparse.ArgumentParser(description="Run lightweight quality checks on a structured site-analysis result.")
    parser.add_argument("--input", required=True, help="Input JSON file")
    parser.add_argument("--output", help="Optional output JSON file")
    return parser.parse_args(argv)


def main(argv=None):
    args = parse_args(argv or sys.argv[1:])
    try:
        with open(args.input, "r", encoding="utf-8") as handle:
            structured_result = json.load(handle)
        report = run_quality_checks(structured_result)
    except Exception as exc:  # pragma: no cover - CLI safety
        print(str(exc), file=sys.stderr)
        return 1

    output = json.dumps(report, indent=2)
    if args.output:
        with open(args.output, "w", encoding="utf-8") as handle:
            handle.write(output + "\n")
    else:
        print(output)
    return 0


if __name__ == "__main__":
    sys.exit(main())
