import importlib.util
import json
import tempfile
import unittest
from pathlib import Path


SKILL_ROOT = Path("/Users/jiachenwang/.codex/skills/osm-site-analysis")


def load_module(script_name):
    script_path = SKILL_ROOT / "scripts" / script_name
    spec = importlib.util.spec_from_file_location(script_name.replace(".py", ""), script_path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


class FetchScriptTests(unittest.TestCase):
    def test_build_overpass_query_includes_requested_modules(self):
        fetch_module = load_module("fetch_osm_context.py")

        query = fetch_module.build_overpass_query(
            south=41.88,
            west=12.48,
            north=41.89,
            east=12.49,
            modules=["traffic", "hydrology"],
        )

        self.assertIn('["highway"]', query)
        self.assertIn('["waterway"]', query)
        self.assertIn('["natural"="water"]', query)
        self.assertIn("(41.88,12.48,41.89,12.49)", query)

    def test_build_context_output_records_sources_and_extent(self):
        fetch_module = load_module("fetch_osm_context.py")

        payload = fetch_module.build_context_payload(
            site_input={"query": "Rome"},
            resolved_geometry={"type": "bbox", "bbox": [12.48, 41.88, 12.49, 41.89]},
            task_type="traffic",
            extent={"south": 41.88, "west": 12.48, "north": 41.89, "east": 12.49},
            primary_source="overpass",
            features=[{"type": "Feature", "properties": {"layer": "roads"}, "geometry": None}],
        )

        self.assertEqual(payload["task_type"], "traffic")
        self.assertEqual(payload["analysis_extent"]["north"], 41.89)
        self.assertEqual(payload["source_layers"][0]["source"], "overpass")
        self.assertEqual(len(payload["feature_collection"]["features"]), 1)

    def test_bus_stop_and_public_transport_are_not_classified_as_roads(self):
        fetch_module = load_module("fetch_osm_context.py")

        self.assertEqual(fetch_module.infer_layer_from_tags({"highway": "bus_stop"}), "transit")
        self.assertEqual(fetch_module.infer_layer_from_tags({"public_transport": "platform"}), "transit")


class QualityScriptTests(unittest.TestCase):
    def test_disconnected_line_features_lower_confidence(self):
        quality_module = load_module("check_quality.py")

        structured_result = {
            "task_type": "traffic",
            "feature_collection": {
                "type": "FeatureCollection",
                "features": [
                    {
                        "type": "Feature",
                        "properties": {"layer": "roads"},
                        "geometry": {"type": "LineString", "coordinates": [[0, 0], [1, 0]]},
                    },
                    {
                        "type": "Feature",
                        "properties": {"layer": "roads"},
                        "geometry": {"type": "LineString", "coordinates": [[10, 10], [11, 10]]},
                    },
                ],
            },
        }

        report = quality_module.run_quality_checks(structured_result)

        self.assertEqual(report["confidence_level"], "low")
        self.assertTrue(any(item["check"] == "network_connectivity" for item in report["quality_checks"]))
        self.assertTrue(report["warnings"])

    def test_empty_feature_collection_is_severe(self):
        quality_module = load_module("check_quality.py")

        report = quality_module.run_quality_checks(
            {"task_type": "hydrology", "feature_collection": {"type": "FeatureCollection", "features": []}}
        )

        self.assertEqual(report["confidence_level"], "low")
        self.assertEqual(report["quality_checks"][0]["severity"], "severe")

    def test_disconnected_hydrology_features_trigger_water_continuity_warning(self):
        quality_module = load_module("check_quality.py")

        structured_result = {
            "task_type": "hydrology",
            "feature_collection": {
                "type": "FeatureCollection",
                "features": [
                    {
                        "type": "Feature",
                        "properties": {"layer": "water"},
                        "geometry": {"type": "LineString", "coordinates": [[0, 0], [1, 0]]},
                    },
                    {
                        "type": "Feature",
                        "properties": {"layer": "water"},
                        "geometry": {"type": "LineString", "coordinates": [[10, 10], [11, 10]]},
                    },
                ],
            },
        }

        report = quality_module.run_quality_checks(structured_result)

        self.assertEqual(report["confidence_level"], "low")
        self.assertTrue(any(item["check"] == "water_continuity" for item in report["quality_checks"]))
        self.assertTrue(any("water" in warning.lower() for warning in report["warnings"]))

    def test_invalid_site_boundary_is_reported_as_severe(self):
        quality_module = load_module("check_quality.py")

        structured_result = {
            "task_type": "site-context",
            "resolved_geometry": {
                "type": "Polygon",
                "coordinates": [[[0, 0], [4, 0], [4, 4], [0, 4]]],
            },
            "analysis_extent": {"south": 0, "west": 0, "north": 4, "east": 4},
            "feature_collection": {
                "type": "FeatureCollection",
                "features": [
                    {
                        "type": "Feature",
                        "properties": {"layer": "buildings"},
                        "geometry": {
                            "type": "Polygon",
                            "coordinates": [[[1, 1], [2, 1], [2, 2], [1, 2], [1, 1]]],
                        },
                    }
                ],
            },
        }

        report = quality_module.run_quality_checks(structured_result)

        self.assertEqual(report["confidence_level"], "low")
        self.assertTrue(any(item["check"] == "site_boundary_validity" for item in report["quality_checks"]))
        self.assertTrue(any("boundary" in warning.lower() for warning in report["warnings"]))

    def test_sparse_land_use_evidence_reduces_confidence(self):
        quality_module = load_module("check_quality.py")

        structured_result = {
            "task_type": "land-use",
            "feature_collection": {
                "type": "FeatureCollection",
                "features": [
                    {
                        "type": "Feature",
                        "properties": {"layer": "buildings"},
                        "geometry": {
                            "type": "Polygon",
                            "coordinates": [[[1, 1], [2, 1], [2, 2], [1, 2], [1, 1]]],
                        },
                    }
                ],
            },
        }

        report = quality_module.run_quality_checks(structured_result)

        self.assertEqual(report["confidence_level"], "medium")
        self.assertTrue(any(item["check"] == "land_use_support" for item in report["quality_checks"]))
        self.assertTrue(any("sparse" in warning.lower() for warning in report["warnings"]))


class RenderScriptTests(unittest.TestCase):
    def test_svg_render_contains_title_and_legend(self):
        render_module = load_module("render_static_map.py")

        structured_result = {
            "task_type": "traffic",
            "resolved_geometry": {
                "type": "Polygon",
                "coordinates": [[[0, 0], [4, 0], [4, 4], [0, 4], [0, 0]]],
            },
            "map_payload": {
                "title": "Traffic Analysis",
                "layers": [
                    {
                        "name": "roads",
                        "features": [
                            {
                                "type": "Feature",
                                "properties": {"layer": "roads"},
                                "geometry": {"type": "LineString", "coordinates": [[0, 1], [4, 3]]},
                            }
                        ],
                    }
                ],
            },
        }

        svg = render_module.render_svg_map(structured_result, width=600, height=400)

        self.assertIn("<svg", svg)
        self.assertIn("Traffic Analysis", svg)
        self.assertIn("roads", svg)

    def test_primary_roads_render_thicker_than_tracks(self):
        render_module = load_module("render_static_map.py")

        primary_style = render_module.style_for_feature(
            "roads", {"type": "Feature", "properties": {"tags": {"highway": "primary"}}}
        )
        track_style = render_module.style_for_feature(
            "roads", {"type": "Feature", "properties": {"tags": {"highway": "track"}}}
        )

        self.assertGreater(primary_style["stroke_width"], track_style["stroke_width"])

    def test_site_layer_renders_after_roads(self):
        render_module = load_module("render_static_map.py")

        structured_result = {
            "task_type": "traffic",
            "resolved_geometry": {"type": "Point", "coordinates": [2, 2]},
            "map_payload": {
                "title": "Traffic Analysis",
                "layers": [
                    {
                        "name": "roads",
                        "features": [
                            {
                                "type": "Feature",
                                "properties": {"layer": "roads", "tags": {"highway": "primary"}},
                                "geometry": {"type": "LineString", "coordinates": [[0, 1], [4, 3]]},
                            }
                        ],
                    }
                ],
            },
        }

        svg = render_module.render_svg_map(structured_result, width=600, height=400)

        self.assertLess(svg.index('<g id="roads">'), svg.index('<g id="site">'))

    def test_traffic_legend_includes_road_hierarchy_labels(self):
        render_module = load_module("render_static_map.py")

        structured_result = {
            "task_type": "traffic",
            "resolved_geometry": {"type": "Point", "coordinates": [2, 2]},
            "map_payload": {
                "title": "Traffic Analysis",
                "layers": [
                    {
                        "name": "roads",
                        "features": [
                            {
                                "type": "Feature",
                                "properties": {"layer": "roads", "tags": {"highway": "primary"}},
                                "geometry": {"type": "LineString", "coordinates": [[0, 1], [4, 3]]},
                            },
                            {
                                "type": "Feature",
                                "properties": {"layer": "roads", "tags": {"highway": "track"}},
                                "geometry": {"type": "LineString", "coordinates": [[0, 3], [4, 1]]},
                            },
                        ],
                    }
                ],
            },
        }

        svg = render_module.render_svg_map(structured_result, width=600, height=400)

        self.assertIn("Primary roads", svg)
        self.assertIn("Secondary roads", svg)
        self.assertIn("Local roads", svg)
        self.assertIn("Tracks and paths", svg)

    def test_site_marker_uses_ring_and_core_symbol(self):
        render_module = load_module("render_static_map.py")

        structured_result = {
            "task_type": "traffic",
            "resolved_geometry": {"type": "Point", "coordinates": [2, 2]},
            "map_payload": {"title": "Traffic Analysis", "layers": []},
        }

        svg = render_module.render_svg_map(structured_result, width=600, height=400)
        site_fragment = svg[svg.index('<g id="site">'):svg.index("</g>", svg.index('<g id="site">'))]

        self.assertGreaterEqual(site_fragment.count("<circle"), 2)

    def test_traffic_map_can_omit_transit_layer(self):
        render_module = load_module("render_static_map.py")

        structured_result = {
            "task_type": "traffic",
            "resolved_geometry": {"type": "Point", "coordinates": [2, 2]},
            "map_payload": {
                "title": "Traffic Analysis",
                "layers": [
                    {
                        "name": "transit",
                        "features": [
                            {
                                "type": "Feature",
                                "properties": {"layer": "transit", "tags": {"public_transport": "platform"}},
                                "geometry": {"type": "Point", "coordinates": [1, 1]},
                            }
                        ],
                    },
                    {
                        "name": "roads",
                        "features": [
                            {
                                "type": "Feature",
                                "properties": {"layer": "roads", "tags": {"highway": "primary"}},
                                "geometry": {"type": "LineString", "coordinates": [[0, 1], [4, 3]]},
                            }
                        ],
                    },
                ],
            },
        }

        svg = render_module.render_svg_map(structured_result, width=600, height=400, include_transit=False)

        self.assertNotIn('<g id="transit">', svg)
        self.assertNotIn("transit", svg)

    def test_cli_writes_svg_file(self):
        render_module = load_module("render_static_map.py")

        structured_result = {
            "task_type": "site-context",
            "resolved_geometry": {"type": "Point", "coordinates": [12.48, 41.89]},
            "map_payload": {"title": "Site Context", "layers": []},
        }

        with tempfile.TemporaryDirectory() as tmpdir:
            input_path = Path(tmpdir) / "input.json"
            output_path = Path(tmpdir) / "map.svg"
            input_path.write_text(json.dumps(structured_result), encoding="utf-8")

            exit_code = render_module.main(
                ["--input", str(input_path), "--output", str(output_path), "--width", "320", "--height", "240"]
            )

            self.assertEqual(exit_code, 0)
            self.assertTrue(output_path.exists())
            self.assertIn("<svg", output_path.read_text(encoding="utf-8"))


class PipelineScriptTests(unittest.TestCase):
    def test_pipeline_writes_all_artifacts(self):
        pipeline_module = load_module("run_site_analysis.py")

        structured_result = {
            "task_type": "traffic",
            "site_input": {"query": "Rome"},
            "resolved_geometry": {
                "type": "Polygon",
                "coordinates": [[[0, 0], [4, 0], [4, 4], [0, 4], [0, 0]]],
            },
            "analysis_extent": {"south": 0, "west": 0, "north": 4, "east": 4},
            "source_layers": [{"source": "overpass", "role": "primary", "modules": ["traffic"]}],
            "feature_collection": {
                "type": "FeatureCollection",
                "features": [
                    {
                        "type": "Feature",
                        "properties": {"layer": "roads"},
                        "geometry": {"type": "LineString", "coordinates": [[0, 1], [4, 3]]},
                    }
                ],
            },
        }

        with tempfile.TemporaryDirectory() as tmpdir:
            output_dir = Path(tmpdir) / "artifacts"

            artifacts = pipeline_module.execute_pipeline(
                structured_result=structured_result,
                output_dir=output_dir,
                title="Traffic Analysis",
            )

            self.assertTrue((output_dir / "structured_result.json").exists())
            self.assertTrue((output_dir / "quality_report.json").exists())
            self.assertTrue((output_dir / "report.md").exists())
            self.assertTrue((output_dir / "map.svg").exists())
            self.assertEqual(artifacts["structured_result"]["confidence_level"], "high")
            self.assertIn("Traffic Analysis", (output_dir / "report.md").read_text(encoding="utf-8"))
            self.assertIn("<svg", (output_dir / "map.svg").read_text(encoding="utf-8"))


if __name__ == "__main__":
    unittest.main()
