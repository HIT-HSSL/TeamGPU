import os
import pathlib
import re
import subprocess
import unittest


ROOT = pathlib.Path(__file__).parents[1]
REQUIRED_FILES = (
    ROOT / ".gitignore",
    ROOT / "LICENSE",
    ROOT / "examples" / "targets.tsv",
    ROOT / "README.md",
    ROOT / "docs" / "deployment.md",
    ROOT / "docs" / "security.md",
    ROOT / "docs" / "grafana-users.md",
)


def repository_files():
    result = subprocess.run(
        [
            "git",
            "ls-files",
            "--cached",
            "--others",
            "--exclude-standard",
        ],
        cwd=ROOT,
        check=True,
        capture_output=True,
        text=True,
    )
    return [ROOT / line for line in result.stdout.splitlines() if line]


class RepositorySafetyTests(unittest.TestCase):
    def test_release_baseline_files_exist(self):
        missing = [str(path.relative_to(ROOT)) for path in REQUIRED_FILES if not path.is_file()]
        self.assertEqual(missing, [])

    def test_repository_contains_no_sensitive_material(self):
        forbidden_patterns = {
            "private key": re.compile(r"BEGIN (?:OPENSSH|RSA|EC|DSA) PRIVATE KEY"),
            "public key material": re.compile(r"ssh-(?:ed25519|rsa|ecdsa-[^ ]+)\s+AAAA[0-9A-Za-z+/=]+"),
            "private IPv4": re.compile(
                r"(?<![0-9])(?:10\.(?:[0-9]{1,3}\.){2}[0-9]{1,3}|"
                r"192\.168\.(?:[0-9]{1,3}\.)[0-9]{1,3}|"
                r"172\.(?:1[6-9]|2[0-9]|3[01])\.(?:[0-9]{1,3}\.)[0-9]{1,3})(?![0-9])"
            ),
            "absolute home path": re.compile(r"/(?:home|Users)/[A-Za-z0-9._-]+/"),
        }
        forbidden_terms = [
            term.strip()
            for term in os.environ.get("TEAMGPU_FORBIDDEN_TERMS", "").split(",")
            if term.strip()
        ]
        violations = []

        for path in repository_files():
            relative = path.relative_to(ROOT).as_posix()
            if relative == "config/targets.tsv":
                violations.append(f"tracked runtime inventory: {relative}")
            if relative.startswith(("secrets/", "data/", "logs/", "run/", "apps/", "artifacts/")):
                violations.append(f"tracked runtime path: {relative}")
            if path.suffix.lower() in {".zip", ".gz", ".tgz", ".key", ".pem"}:
                violations.append(f"tracked binary or credential file: {relative}")
            try:
                content = path.read_text(encoding="utf-8")
            except UnicodeDecodeError:
                violations.append(f"non-text file: {relative}")
                continue
            for label, pattern in forbidden_patterns.items():
                if pattern.search(content):
                    violations.append(f"{label}: {relative}")
            lowered = content.lower()
            for term in forbidden_terms:
                if term.lower() in lowered:
                    violations.append(f"forbidden local term: {relative}")

        self.assertEqual(violations, [])


if __name__ == "__main__":
    unittest.main()
