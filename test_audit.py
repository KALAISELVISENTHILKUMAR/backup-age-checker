import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

ROOT = Path(__file__).resolve().parent


def run(path):
    return subprocess.run([sys.executable, str(ROOT / "audit.py"), str(path)],
                          capture_output=True, text=True, check=False)


class AuditTests(unittest.TestCase):
    def run_text(self, text):
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / "input"
            path.write_text(text, encoding="utf-8")
            return run(path)

    def test_clean_exit_and_json(self):
        result = self.run_text("{\"as_of\":\"2026-12-08T12:00:00+00:00\",\"max_age_hours\":24,\"backups\":[{\"resource\":\"example\",\"last_success\":\"2026-12-07T12:00:00Z\"}]}\n")
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(json.loads(result.stdout)["finding_count"], 0)

    def test_demo_findings(self):
        result = run(ROOT / "demo.json")
        self.assertEqual(result.returncode, 1, result.stderr)
        self.assertEqual(json.loads(result.stdout)["finding_count"], 1)

    def test_invalid_input(self):
        result = self.run_text("{\"as_of\":\"2026-12-08T12:00:00Z\",\"max_age_hours\":24,\"backups\":[{\"resource\":\"example\",\"last_success\":\"2026-12-08T13:00:00Z\"}]}\n")
        self.assertEqual(result.returncode, 2)
        self.assertIn("Invalid input:", result.stderr)
        self.assertEqual(result.stdout, "")

    def test_missing_file(self):
        with tempfile.TemporaryDirectory() as folder:
            result = run(Path(folder) / "missing")
        self.assertEqual(result.returncode, 2)

    def test_help(self):
        result = run("--help")
        self.assertEqual(result.returncode, 0)
        self.assertIn("usage:", result.stdout)


if __name__ == "__main__":
    unittest.main()
