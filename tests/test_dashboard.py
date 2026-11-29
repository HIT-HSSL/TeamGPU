import json
import pathlib
import unittest


ROOT = pathlib.Path(__file__).parents[1]
DASHBOARD_PATH = ROOT / "config" / "grafana" / "dashboards" / "gpu-overview.json"


class DashboardTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.raw = DASHBOARD_PATH.read_text(encoding="utf-8")
        cls.dashboard = json.loads(cls.raw)

    def test_stats_uses_split_readable_identity(self):
        panel = next(panel for panel in self.dashboard["panels"] if panel["id"] == 35)
        join = next(item for item in panel["transformations"] if item["id"] == "joinByField")
        organize = next(item for item in panel["transformations"] if item["id"] == "organize")
        self.assertEqual(join["options"]["byField"], "uuid")
        self.assertTrue(organize["options"]["excludeByName"]["uuid"])
        self.assertEqual(organize["options"]["renameByName"]["instance"], "Server")
        self.assertEqual(organize["options"]["renameByName"]["index"], "GPU")
        self.assertEqual(organize["options"]["renameByName"]["name"], "Model")

    def test_dashboard_has_top_two_user_panel(self):
        panel = next(
            panel
            for panel in self.dashboard["panels"]
            if panel["title"] == "GPU Users (Top 2 by VRAM)"
        )
        self.assertEqual(panel["targets"][0]["expr"], 'gpu_user_vram_bytes{server=~"$host"}')

    def test_user_panel_formats_gpu_index_as_plain_integer(self):
        panel = next(
            panel
            for panel in self.dashboard["panels"]
            if panel["title"] == "GPU Users (Top 2 by VRAM)"
        )
        override = next(
            item
            for item in panel["fieldConfig"]["overrides"]
            if item["matcher"] == {"id": "byName", "options": "GPU"}
        )
        properties = {item["id"]: item["value"] for item in override["properties"]}
        self.assertEqual(properties["unit"], "none")
        self.assertEqual(properties["decimals"], 0)

    def test_metric_panels_use_readable_legends(self):
        panels = [panel for panel in self.dashboard["panels"] if panel["id"] not in (35, 36)]
        self.assertGreater(len(panels), 0)
        for panel in panels:
            for target in panel.get("targets", []):
                self.assertEqual(target["legendFormat"], "{{instance}} | {{index}} | {{name}}")
                self.assertIn("nvidia_smi_gpu_info", target["expr"])
                self.assertIn('server!=""', target["expr"])

    def test_dashboard_contains_no_sample_deployment_identity(self):
        self.assertNotIn("todesstern", self.raw.lower())
        self.assertNotIn("gpu-dashboard-exporter", self.raw.lower())


if __name__ == "__main__":
    unittest.main()
