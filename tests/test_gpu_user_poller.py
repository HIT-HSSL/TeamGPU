import importlib.util
import pathlib
import unittest


ROOT = pathlib.Path(__file__).parents[1]
MODULE_PATH = ROOT / "bin" / "gpu_user_poller.py"
SNAPSHOT_PATH = ROOT / "bin" / "gpu-user-snapshot"
SPEC = importlib.util.spec_from_file_location("gpu_user_poller", MODULE_PATH)
MODULE = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(MODULE)


class GpuUserPollerTests(unittest.TestCase):
    def test_disappearing_process_does_not_abort_remote_snapshot(self):
        snapshot_script = SNAPSHOT_PATH.read_text(encoding="utf-8")
        self.assertIn('ps -o user:64= -p "$pid" || true', snapshot_script)
        self.assertEqual(MODULE.REMOTE_SNAPSHOT_COMMAND, ".local/bin/gpu-user-snapshot")

    def test_aggregates_and_ranks_top_two_users_per_gpu(self):
        snapshot = """__GPU_INVENTORY__
GPU-a, 0, NVIDIA L40S
GPU-b, 1, NVIDIA L40S
__GPU_PROCESSES__
GPU-a, 101, alice, 1000
GPU-a, 102, alice, 500
GPU-a, 103, bob, 900
GPU-a, 104, charlie, 200
"""
        rows = MODULE.parse_snapshot("gpu-a.example.org", snapshot)
        self.assertEqual([row["username"] for row in rows], ["alice", "bob", "Free"])
        self.assertEqual(rows[0]["vram_bytes"], 1500 * 1024 * 1024)
        self.assertEqual(rows[0]["process_count"], 2)
        self.assertEqual(rows[2]["vram_bytes"], 0)

    def test_renders_identity_and_poll_health_metrics(self):
        row = {
            "server": "gpu-a.example.org",
            "uuid": "GPU-a",
            "gpu_index": "0",
            "gpu_name": "NVIDIA L40S",
            "rank": "1",
            "username": "alice",
            "process_count": 2,
            "vram_bytes": 1572864000,
        }
        metrics = MODULE.render_metrics([row], {"gpu-a.example.org": 1})
        self.assertIn('gpu_user_vram_bytes{server="gpu-a.example.org",uuid="GPU-a"', metrics)
        self.assertIn('username="alice"} 1572864000', metrics)
        self.assertIn('gpu_user_poll_success{server="gpu-a.example.org"} 1', metrics)


if __name__ == "__main__":
    unittest.main()
