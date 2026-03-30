import importlib.util
import os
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


@unittest.skipUnless(os.environ.get("OSM_LIVE_SMOKE") == "1", "Set OSM_LIVE_SMOKE=1 to run live API smoke tests")
class LiveSmokeTests(unittest.TestCase):
    def test_live_smoke_produces_pipeline_artifacts(self):
        smoke_module = load_module("smoke_test_live_api.py")

        with tempfile.TemporaryDirectory() as tmpdir:
            result = smoke_module.run_smoke_test(
                query="Colosseum, Rome",
                modules=["traffic"],
                output_dir=Path(tmpdir),
            )

            self.assertTrue(result["geocoding"]["display_name"])
            self.assertGreater(result["overpass"]["feature_count"], 0)
            self.assertTrue(result["artifacts"]["structured_result"].exists())
            self.assertTrue(result["artifacts"]["quality_report"].exists())
            self.assertTrue(result["artifacts"]["report"].exists())
            self.assertTrue(result["artifacts"]["map"].exists())


if __name__ == "__main__":
    unittest.main()
