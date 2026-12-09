import json
import os
from pathlib import Path
from queue import Empty, Queue
import subprocess
import sys
import tempfile
from threading import Thread
import time
import unittest

ROOT = Path(__file__).resolve().parent


class MonitorTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.folder = Path(self.temp.name)
        self.backup = self.folder / "backup.txt"
        self.config = self.folder / "watch.json"
        self.configure("backup.txt", 1)

    def configure(self, path, max_age):
        data = {"targets": [{"name": "monitor-test", "path": path, "max_age_seconds": max_age}]}
        self.config.write_text(json.dumps(data), encoding="utf-8")

    def command(self, duration, interval):
        return [sys.executable, str(ROOT / "watch.py"), str(self.config), "--root", str(self.folder),
                "--duration", str(duration), "--interval", str(interval)]

    def run_cli(self, duration=0.15, interval=0.03):
        output = subprocess.run(self.command(duration, interval), capture_output=True, text=True,
                                timeout=10)
        return output.returncode, [json.loads(line) for line in output.stdout.splitlines()], output.stderr

    def start(self, duration, interval):
        p = subprocess.Popen(self.command(duration, interval), stdout=subprocess.PIPE,
                             stderr=subprocess.PIPE, text=True)
        self.addCleanup(p.stdout.close)
        self.addCleanup(p.stderr.close)
        self.addCleanup(p.wait)
        self.addCleanup(lambda: p.kill() if p.poll() is None else None)
        events = Queue()

        def collect():
            for line in p.stdout:
                events.put(json.loads(line))

        Thread(target=collect, daemon=True).start()
        return p, events

    def test_deadline_fires_before_long_poll_without_external_events(self):
        self.backup.write_bytes(b"unchanged")
        old_age_ns = time.time_ns() - 600_000_000
        os.utime(self.backup, ns=(old_age_ns, old_age_ns))
        p, events = self.start(1.4, 1.20)
        self.assertEqual(events.get(timeout=4)["state"], "fresh")
        started = time.monotonic()
        event = events.get(timeout=4)
        self.assertEqual((event["previous"], event["state"]), ("fresh", "stale"))
        self.assertLess(time.monotonic() - started, 1.15)
        self.assertEqual(p.wait(timeout=4), 1)

    def test_actual_atomic_backup_replacement_clears_staleness(self):
        self.configure("backup.txt", 10)
        self.backup.write_bytes(b"old")
        old = time.time_ns() - 100 * 10**9
        os.utime(self.backup, ns=(old, old))
        p, events = self.start(0.7, 0.03)
        self.assertEqual(events.get(timeout=4)["state"], "stale")
        staged = self.folder / "new-backup"
        staged.write_bytes(b"actual refreshed artifact")
        staged.replace(self.backup)
        result = events.get(timeout=4)
        self.assertEqual((result["previous"], result["state"]), ("stale", "fresh"))
        self.assertEqual(result["evidence"]["size_bytes"], 25)
        self.assertEqual(p.wait(timeout=4), 0)
        with self.assertRaises(Empty):
            events.get_nowait()

    def test_missing_is_reported_once_and_no_file_created(self):
        code, events, stderr = self.run_cli()
        self.assertEqual(code, 1, stderr)
        self.assertEqual([e["state"] for e in events], ["missing"])
        self.assertFalse(self.backup.exists())

    def test_healthy_idle_does_not_repeat_initial_state(self):
        self.backup.write_bytes(b"baseline")
        original = self.backup.stat()
        code, events, stderr = self.run_cli()
        self.assertEqual(code, 0, stderr)
        self.assertEqual([e["state"] for e in events], ["fresh"])
        self.assertEqual(original.st_mtime_ns, self.backup.stat().st_mtime_ns)
        self.assertEqual(original.st_size, self.backup.stat().st_size)

    def test_symlink_path_is_reported_and_destination_ignored(self):
        target = self.folder / "elsewhere"
        target.write_bytes(b"untouched")
        try:
            self.backup.symlink_to(target)
        except (NotImplementedError, OSError):
            self.skipTest("symlink creation unavailable")
        code, events, _ = self.run_cli()
        self.assertEqual(code, 1)
        self.assertEqual(events[0]["evidence"]["reason"], "symlink-not-followed")

    def test_path_escape_and_duplicate_config_key_declined(self):
        self.configure("../unexpected", 10)
        code, events, stderr = self.run_cli()
        self.assertEqual((code, events), (2, []))
        self.assertIn("normalized relative", stderr)
        self.config.write_text('{"targets":[],"targets":[]}')
        code, events, stderr = self.run_cli()
        self.assertEqual((code, events), (2, []))
        self.assertIn("duplicate key", stderr)


if __name__ == "__main__":
    unittest.main()
