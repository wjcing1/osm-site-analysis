#!/usr/bin/env python3
"""Render a lightweight SVG static map from a structured analysis result."""

import argparse
import html
import json
import math
import sys


LAYER_STYLES = {
    "roads": {"stroke": "#8f8477", "fill": "none", "stroke_width": 2},
    "transit": {"stroke": "#c84c2f", "fill": "#f6b49b", "stroke_width": 2},
    "water": {"stroke": "#2a7f9e", "fill": "#8fd3e8", "stroke_width": 2},
    "buildings": {"stroke": "#7b7b7b", "fill": "#d9d1c7", "stroke_width": 1},
    "land-use": {"stroke": "#7d9154", "fill": "#d8e4b4", "stroke_width": 1},
    "amenities": {"stroke": "#b85c38", "fill": "#f0b59b", "stroke_width": 1},
    "context": {"stroke": "#444444", "fill": "none", "stroke_width": 1},
    "site": {"stroke": "#111111", "fill": "#f7f0dc", "stroke_width": 2.4},
}

ROAD_CLASS_ORDER = ["soft", "local", "tertiary", "secondary", "primary"]

ROAD_CLASS_STYLES = {
    "primary": {"stroke": "#4f4037", "fill": "none", "stroke_width": 3.6},
    "secondary": {"stroke": "#6a584d", "fill": "none", "stroke_width": 3.0},
    "tertiary": {"stroke": "#847468", "fill": "none", "stroke_width": 2.4},
    "local": {"stroke": "#a49689", "fill": "none", "stroke_width": 1.8},
    "soft": {"stroke": "#c7baae", "fill": "none", "stroke_width": 1.15},
}

ROAD_CLASS_LABELS = {
    "primary": "Primary roads",
    "secondary": "Secondary roads",
    "tertiary": "Tertiary roads",
    "local": "Local roads",
    "soft": "Tracks and paths",
}


def iter_coordinates(geometry):
    geometry_type = geometry.get("type")
    coordinates = geometry.get("coordinates")
    if not coordinates:
        return []
    if geometry_type == "Point":
        return [coordinates]
    if geometry_type == "LineString":
        return coordinates
    if geometry_type == "Polygon":
        points = []
        for ring in coordinates:
            points.extend(ring)
        return points
    if geometry_type == "MultiPolygon":
        points = []
        for polygon in coordinates:
            for ring in polygon:
                points.extend(ring)
        return points
    if geometry_type == "MultiLineString":
        points = []
        for line in coordinates:
            points.extend(line)
        return points
    return []


def collect_bbox(structured_result):
    all_points = []
    resolved_geometry = structured_result.get("resolved_geometry")
    if resolved_geometry:
        all_points.extend(iter_coordinates(resolved_geometry))

    for layer in structured_result.get("map_payload", {}).get("layers", []):
        for feature in layer.get("features", []):
            geometry = feature.get("geometry") or {}
            all_points.extend(iter_coordinates(geometry))

    if not all_points:
        return (0.0, 0.0, 1.0, 1.0)

    xs = [point[0] for point in all_points]
    ys = [point[1] for point in all_points]
    min_x, max_x = min(xs), max(xs)
    min_y, max_y = min(ys), max(ys)
    if math.isclose(min_x, max_x):
        max_x += 1.0
    if math.isclose(min_y, max_y):
        max_y += 1.0
    return (min_x, min_y, max_x, max_y)


def project(point, bbox, width, height, padding):
    min_x, min_y, max_x, max_y = bbox
    inner_width = width - 2 * padding
    inner_height = height - 2 * padding
    x = padding + ((point[0] - min_x) / (max_x - min_x)) * inner_width
    y = height - padding - ((point[1] - min_y) / (max_y - min_y)) * inner_height
    return (round(x, 2), round(y, 2))


def road_class_from_tags(tags):
    highway = (tags or {}).get("highway", "")
    if highway in {"motorway", "motorway_link", "trunk", "trunk_link", "primary", "primary_link"}:
        return "primary"
    if highway in {"secondary", "secondary_link"}:
        return "secondary"
    if highway in {"tertiary", "tertiary_link"}:
        return "tertiary"
    if highway in {"residential", "service", "living_street", "unclassified"}:
        return "local"
    return "soft"


def style_for_feature(layer_name, feature):
    if layer_name == "roads":
        tags = (feature.get("properties") or {}).get("tags", {})
        return ROAD_CLASS_STYLES[road_class_from_tags(tags)]
    return LAYER_STYLES.get(layer_name, LAYER_STYLES["context"])


def svg_for_geometry(geometry, style, bbox, width, height, padding):
    geometry_type = geometry.get("type")
    coordinates = geometry.get("coordinates")
    if not coordinates:
        return ""
    stroke = style["stroke"]
    fill = style["fill"]
    stroke_width = style["stroke_width"]

    if geometry_type == "Point":
        cx, cy = project(coordinates, bbox, width, height, padding)
        radius = 6 if stroke_width >= 2.2 else 5
        return f'<circle cx="{cx}" cy="{cy}" r="{radius}" fill="{fill}" stroke="{stroke}" stroke-width="{stroke_width}" />'

    if geometry_type == "LineString":
        points = " ".join(
            f"{x},{y}" for x, y in (project(point, bbox, width, height, padding) for point in coordinates)
        )
        return f'<polyline points="{points}" fill="none" stroke="{stroke}" stroke-width="{stroke_width}" />'

    if geometry_type == "Polygon":
        parts = []
        for ring in coordinates:
            points = " ".join(
                f"{x},{y}" for x, y in (project(point, bbox, width, height, padding) for point in ring)
            )
            parts.append(
                f'<polygon points="{points}" fill="{fill}" stroke="{stroke}" stroke-width="{stroke_width}" />'
            )
        return "".join(parts)

    return ""


def site_marker_svg(geometry, bbox, width, height, padding):
    coordinates = geometry.get("coordinates")
    if geometry.get("type") != "Point" or not coordinates:
        return svg_for_geometry(geometry, LAYER_STYLES["site"], bbox, width, height, padding)
    cx, cy = project(coordinates, bbox, width, height, padding)
    return (
        f'<circle cx="{cx}" cy="{cy}" r="10" fill="#ffffff" fill-opacity="0.75" stroke="#111111" stroke-width="1.5" />'
        f'<circle cx="{cx}" cy="{cy}" r="5.5" fill="#111111" stroke="#f7f0dc" stroke-width="2.2" />'
    )


def render_layer_features(layer_name, features, bbox, width, height, padding):
    if layer_name != "roads":
        style = LAYER_STYLES.get(layer_name, LAYER_STYLES["context"])
        return "".join(
            svg_for_geometry(feature.get("geometry") or {}, style_for_feature(layer_name, feature), bbox, width, height, padding)
            for feature in features
        )

    grouped = {road_class: [] for road_class in ROAD_CLASS_ORDER}
    for feature in features:
        grouped[road_class_from_tags((feature.get("properties") or {}).get("tags", {}))].append(feature)

    parts = []
    for road_class in ROAD_CLASS_ORDER:
        for feature in grouped[road_class]:
            parts.append(
                svg_for_geometry(
                    feature.get("geometry") or {},
                    style_for_feature(layer_name, feature),
                    bbox,
                    width,
                    height,
                    padding,
                )
            )
    return "".join(parts)


def render_svg_map(structured_result, width=1200, height=900, include_transit=True):
    title = structured_result.get("map_payload", {}).get("title") or structured_result.get("task_type", "Site Analysis")
    bbox = collect_bbox(structured_result)
    padding = 60
    layer_groups = []
    legend_items = []
    road_legend_needed = False

    for layer in structured_result.get("map_payload", {}).get("layers", []):
        layer_name = layer.get("name", "context")
        if layer_name == "transit" and not include_transit:
            continue
        feature_markup = render_layer_features(layer_name, layer.get("features", []), bbox, width, height, padding)
        if feature_markup:
            layer_groups.append(f'<g id="{html.escape(layer_name)}">{feature_markup}</g>')
            if layer_name == "roads":
                road_legend_needed = True
            else:
                legend_items.append((layer_name, LAYER_STYLES.get(layer_name, LAYER_STYLES["context"])))

    resolved_geometry = structured_result.get("resolved_geometry")
    if resolved_geometry:
        site_style = LAYER_STYLES["site"]
        site_markup = site_marker_svg(resolved_geometry, bbox, width, height, padding)
        if site_markup:
            layer_groups.append(f'<g id="site">{site_markup}</g>')
            legend_items.append(("site", site_style))

    if road_legend_needed:
        legend_items = (
            [(ROAD_CLASS_LABELS[key], ROAD_CLASS_STYLES[key]) for key in ["primary", "secondary", "tertiary", "local", "soft"]]
            + legend_items
        )

    legend_markup = []
    legend_y = 90
    for layer_name, style in legend_items:
        legend_markup.append(
            f'<line x1="{width - 220}" y1="{legend_y}" x2="{width - 190}" y2="{legend_y}" '
            f'stroke="{style["stroke"]}" stroke-width="{style["stroke_width"]}" />'
        )
        legend_markup.append(
            f'<text x="{width - 180}" y="{legend_y + 5}" font-size="16" fill="#222222">{html.escape(layer_name)}</text>'
        )
        legend_y += 28

    return f"""<svg xmlns="http://www.w3.org/2000/svg" width="{width}" height="{height}" viewBox="0 0 {width} {height}">
  <rect width="100%" height="100%" fill="#f6f1e8" />
  <text x="60" y="48" font-size="28" font-family="Helvetica, Arial, sans-serif" fill="#1e1e1e">{html.escape(title)}</text>
  <rect x="{width - 240}" y="40" width="180" height="{max(80, len(legend_items) * 28 + 24)}" fill="#fffdf7" stroke="#d7d1c8" />
  <text x="{width - 220}" y="66" font-size="18" font-family="Helvetica, Arial, sans-serif" fill="#1e1e1e">Legend</text>
  {''.join(legend_markup)}
  {''.join(layer_groups)}
</svg>
"""


def parse_args(argv):
    parser = argparse.ArgumentParser(description="Render a lightweight SVG map from a structured analysis JSON file.")
    parser.add_argument("--input", required=True, help="Structured result JSON file")
    parser.add_argument("--output", required=True, help="Output SVG path")
    parser.add_argument("--width", type=int, default=1200)
    parser.add_argument("--height", type=int, default=900)
    return parser.parse_args(argv)


def main(argv=None):
    args = parse_args(argv or sys.argv[1:])
    try:
        with open(args.input, "r", encoding="utf-8") as handle:
            structured_result = json.load(handle)
        svg = render_svg_map(structured_result, width=args.width, height=args.height)
        with open(args.output, "w", encoding="utf-8") as handle:
            handle.write(svg)
    except Exception as exc:  # pragma: no cover - CLI safety
        print(str(exc), file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
