#!/usr/bin/env python3
"""Fetch OSM-first context for site analysis."""

import argparse
import json
import sys
import urllib.parse
import urllib.request


DEFAULT_USER_AGENT = "codex-osm-site-analysis/0.1"
NOMINATIM_URL = "https://nominatim.openstreetmap.org/search"
OVERPASS_URL = "https://overpass-api.de/api/interpreter"

MODULE_FILTERS = {
    "traffic": [
        'way["highway"]',
        'node["highway"="bus_stop"]',
        'node["public_transport"]',
    ],
    "hydrology": [
        'way["waterway"]',
        'relation["waterway"]',
        'way["natural"="water"]',
        'relation["natural"="water"]',
    ],
    "land-use": [
        'way["landuse"]',
        'relation["landuse"]',
        'way["building"]',
        'node["amenity"]',
    ],
    "site-context": [
        'way["highway"]',
        'way["building"]',
        'way["landuse"]',
        'way["natural"="water"]',
        'node["amenity"]',
        'way["leisure"="park"]',
    ],
}


def normalize_modules(modules):
    if not modules:
        return ["site-context"]
    normalized = []
    for module in modules:
        key = module.strip().lower()
        if key in MODULE_FILTERS and key not in normalized:
            normalized.append(key)
    return normalized or ["site-context"]


def build_overpass_query(south, west, north, east, modules):
    module_keys = normalize_modules(modules)
    bbox = f"({south},{west},{north},{east})"
    statements = []
    for module_key in module_keys:
        for selector in MODULE_FILTERS[module_key]:
            statements.append(f"  {selector}{bbox};")
    joined = "\n".join(statements)
    return f"""[out:json][timeout:60];
(
{joined}
);
out geom;
"""


def http_get_json(url, params, headers=None):
    query = urllib.parse.urlencode(params)
    request = urllib.request.Request(f"{url}?{query}", headers=headers or {})
    with urllib.request.urlopen(request, timeout=60) as response:
        return json.loads(response.read().decode("utf-8"))


def geocode_place(query):
    results = http_get_json(
        NOMINATIM_URL,
        {
            "q": query,
            "format": "jsonv2",
            "limit": 5,
            "polygon_geojson": 1,
        },
        headers={"User-Agent": DEFAULT_USER_AGENT},
    )
    if not results:
        raise ValueError(f"No geocoding results found for {query!r}")
    return results[0]


def derive_extent(args, geocoded=None):
    if all(value is not None for value in [args.south, args.west, args.north, args.east]):
        return {
            "south": args.south,
            "west": args.west,
            "north": args.north,
            "east": args.east,
        }
    if geocoded and "boundingbox" in geocoded:
        south, north, west, east = geocoded["boundingbox"]
        return {
            "south": float(south),
            "west": float(west),
            "north": float(north),
            "east": float(east),
        }
    if args.lat is not None and args.lon is not None:
        pad = args.buffer_degrees
        return {
            "south": args.lat - pad,
            "west": args.lon - pad,
            "north": args.lat + pad,
            "east": args.lon + pad,
        }
    raise ValueError("A query, bbox, or lat/lon input is required to derive the analysis extent.")


def extract_geometry(geocoded):
    geojson = geocoded.get("geojson")
    if geojson:
        return geojson
    if "lat" in geocoded and "lon" in geocoded:
        return {"type": "Point", "coordinates": [float(geocoded["lon"]), float(geocoded["lat"])]}
    return {"type": "Polygon", "coordinates": []}


def fetch_overpass(query_text):
    request = urllib.request.Request(
        OVERPASS_URL,
        data=urllib.parse.urlencode({"data": query_text}).encode("utf-8"),
        headers={"User-Agent": DEFAULT_USER_AGENT},
    )
    with urllib.request.urlopen(request, timeout=120) as response:
        return json.loads(response.read().decode("utf-8"))


def element_to_feature(element):
    geometry = None
    if element["type"] == "node":
        geometry = {"type": "Point", "coordinates": [element["lon"], element["lat"]]}
    elif "geometry" in element and element["geometry"]:
        coordinates = [[point["lon"], point["lat"]] for point in element["geometry"]]
        if coordinates and coordinates[0] == coordinates[-1] and len(coordinates) >= 4:
            geometry = {"type": "Polygon", "coordinates": [coordinates]}
        else:
            geometry = {"type": "LineString", "coordinates": coordinates}
    elif "center" in element:
        geometry = {"type": "Point", "coordinates": [element["center"]["lon"], element["center"]["lat"]]}

    return {
        "type": "Feature",
        "id": f'{element["type"]}/{element["id"]}',
        "properties": {
            "osm_type": element["type"],
            "tags": element.get("tags", {}),
            "layer": infer_layer_from_tags(element.get("tags", {})),
        },
        "geometry": geometry,
    }


def infer_layer_from_tags(tags):
    if tags.get("highway") == "bus_stop" or tags.get("public_transport"):
        return "transit"
    if "highway" in tags:
        return "roads"
    if "waterway" in tags or tags.get("natural") == "water":
        return "water"
    if "building" in tags:
        return "buildings"
    if "landuse" in tags:
        return "land-use"
    if "amenity" in tags:
        return "amenities"
    return "context"


def build_context_payload(site_input, resolved_geometry, task_type, extent, primary_source, features):
    return {
        "task_type": task_type,
        "site_input": site_input,
        "resolved_geometry": resolved_geometry,
        "analysis_extent": extent,
        "source_layers": [
            {
                "source": primary_source,
                "role": "primary",
                "modules": [task_type],
            }
        ],
        "feature_collection": {
            "type": "FeatureCollection",
            "features": features,
        },
    }


def run(args):
    geocoded = None
    site_input = {}
    resolved_geometry = None

    if args.query:
        geocoded = geocode_place(args.query)
        site_input = {"query": args.query, "display_name": geocoded.get("display_name")}
        resolved_geometry = extract_geometry(geocoded)
    elif args.lat is not None and args.lon is not None:
        site_input = {"lat": args.lat, "lon": args.lon}
        resolved_geometry = {"type": "Point", "coordinates": [args.lon, args.lat]}
    else:
        raise ValueError("Provide --query or --lat/--lon.")

    extent = derive_extent(args, geocoded=geocoded)
    query_text = build_overpass_query(
        south=extent["south"],
        west=extent["west"],
        north=extent["north"],
        east=extent["east"],
        modules=args.modules,
    )
    overpass_result = fetch_overpass(query_text)
    features = [element_to_feature(element) for element in overpass_result.get("elements", [])]
    payload = build_context_payload(
        site_input=site_input,
        resolved_geometry=resolved_geometry,
        task_type=normalize_modules(args.modules)[0],
        extent=extent,
        primary_source="overpass",
        features=features,
    )
    payload["query_debug"] = {"overpass": query_text}
    return payload


def parse_args(argv):
    parser = argparse.ArgumentParser(description="Fetch OSM-first context for site analysis.")
    parser.add_argument("--query", help="Place name or address")
    parser.add_argument("--lat", type=float, help="Latitude")
    parser.add_argument("--lon", type=float, help="Longitude")
    parser.add_argument("--south", type=float)
    parser.add_argument("--west", type=float)
    parser.add_argument("--north", type=float)
    parser.add_argument("--east", type=float)
    parser.add_argument("--buffer-degrees", type=float, default=0.01)
    parser.add_argument("--module", dest="modules", action="append", help="Analysis module to query")
    parser.add_argument("--output", help="Write JSON to this file instead of stdout")
    return parser.parse_args(argv)


def main(argv=None):
    args = parse_args(argv or sys.argv[1:])
    try:
        payload = run(args)
    except Exception as exc:  # pragma: no cover - CLI safety
        print(str(exc), file=sys.stderr)
        return 1

    output = json.dumps(payload, indent=2)
    if args.output:
        with open(args.output, "w", encoding="utf-8") as handle:
            handle.write(output + "\n")
    else:
        print(output)
    return 0


if __name__ == "__main__":
    sys.exit(main())
