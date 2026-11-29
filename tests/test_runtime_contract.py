import pathlib
import unittest


ROOT = pathlib.Path(__file__).parents[1]


class RuntimeContractTests(unittest.TestCase):
    def script(self, name):
        return (ROOT / "bin" / name).read_text(encoding="utf-8")

    def test_all_entry_points_use_generic_home(self):
        for name in ("start-all.sh", "stop-all.sh", "status.sh", "add-target.sh"):
            content = self.script(name)
            self.assertIn('TEAMGPU_HOME="${TEAMGPU_HOME:-$HOME/services/teamgpu}"', content)
            self.assertNotIn("/home/", content)

    def test_start_supports_per_target_keys_and_bare_server_labels(self):
        content = self.script("start-all.sh")
        self.assertIn("read -r name destination ssh_port key_file", content)
        self.assertIn('key_file="${key_file:-id_ed25519_teamgpu}"', content)
        self.assertIn('server_address="${destination##*@}"', content)
        self.assertIn("start_background gpu-user-poller", content)

    def test_prometheus_uses_relative_file_discovery(self):
        content = (ROOT / "config" / "prometheus.yml").read_text(encoding="utf-8")
        self.assertIn("config/gpu-exporters.yml", content)
        self.assertNotIn("/home/", content)
        self.assertIn("job_name: gpu-users", content)

    def test_forced_command_allows_only_gpu_queries(self):
        content = self.script("gpu-dashboard-nvidia-smi")
        self.assertIn(".local/bin/gpu-user-snapshot", content)
        self.assertIn("nvidia-smi|nvidia-smi\\ *", content)
        self.assertIn("*) exit 126", content)


if __name__ == "__main__":
    unittest.main()
