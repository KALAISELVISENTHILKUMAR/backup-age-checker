"""Watch explicitly listed local backup files for freshness transitions."""
import argparse
from datetime import datetime, timezone
import json
import math
from pathlib import Path, PurePosixPath
import re
import stat
import sys
import time

NS = 1_000_000_000
ID = re.compile(r"[A-Za-z0-9][A-Za-z0-9_.-]{0,79}")


def expect(valid, reason):
    if not valid:
        raise ValueError(reason)


def local_path(raw):
    expect(isinstance(raw, str) and raw and not any(c in raw for c in ("\\", ":", "\0")),
           "path must be relative and use forward slashes")
    path = PurePosixPath(raw)
    expect(path.as_posix() == raw and raw != "." and not path.is_absolute() and ".." not in path.parts,
           "path must be a normalized relative file path")
    return path


def load_plan(path):
    def unique(items):
        result = {}
        for key, value in items:
            expect(key not in result, f"duplicate key: {key}")
            result[key] = value
        return result

    with Path(path).open("rb") as stream:
        raw = stream.read(262_145)
    expect(len(raw) <= 262_144, "configuration exceeds 256 KiB")
    data = json.loads(raw, object_pairs_hook=unique)
    expect(isinstance(data, dict) and set(data) == {"targets"} and
           isinstance(data["targets"], list) and 1 <= len(data["targets"]) <= 100,
           "configuration must contain 1–100 explicit backup targets")
    result, names, paths = [], set(), set()
    for item in data["targets"]:
        expect(isinstance(item, dict) and set(item) == {"name", "path", "max_age_seconds"}, "invalid target")
        name, path, age = item["name"], local_path(item["path"]), item["max_age_seconds"]
        expect(isinstance(name, str) and ID.fullmatch(name) and name not in names, "invalid or duplicate target name")
        expect(path not in paths and type(age) is int and 1 <= age <= 31_536_000, "invalid age or duplicate path")
        names.add(name)
        paths.add(path)
        result.append((name, path, age))
    return sorted(result)


def iso_ns(value):
    seconds, remainder = divmod(value, NS)
    base = datetime.fromtimestamp(seconds, timezone.utc)
    return base.strftime("%Y-%m-%dT%H:%M:%S") + f".{remainder:09d}Z"


def observe(root, relative, max_age):
    """Use metadata only. Never follow links or recurse into a directory."""
    current = root
    try:
        for i, part in enumerate(relative.parts):
            current = current / part
            observed = current.lstat()
            final = i == len(relative.parts) - 1
            if stat.S_ISLNK(observed.st_mode):
                return "invalid-path", {"reason": "symlink-not-followed"}, None
            if not (stat.S_ISREG(observed.st_mode) if final else stat.S_ISDIR(observed.st_mode)):
                return "invalid-path", {"reason": "not-a-regular-file" if final else "ancestor-not-directory"}, None
    except FileNotFoundError:
        return "missing", {"reason": "backup-file-not-present"}, None
    except OSError as error:
        return "unreadable", {"reason": "metadata-unavailable", "errno": error.errno}, None
    age = time.time_ns() - observed.st_mtime_ns
    stale_after = observed.st_mtime_ns + max_age * NS
    try:
        evidence = {"mtime_utc": iso_ns(observed.st_mtime_ns), "size_bytes": observed.st_size,
                    "stale_after_utc": iso_ns(stale_after)}
    except (OverflowError, OSError, ValueError):
        return "unreadable", {"reason": "metadata-time-out-of-range"}, None
    if age < 0:
        return "future-timestamp", evidence, observed.st_mtime_ns
    if age > max_age * NS:
        return "stale", evidence, None
    return "fresh", evidence, stale_after + 1


def run(root, entries, interval, duration):
    end = time.monotonic() + duration
    previous = {}
    while True:
        nearest_ns = None
        for name, path, max_age in entries:
            state, evidence, deadline = observe(root, path, max_age)
            last = previous.get(name)
            if last != state:
                event = {"type": "backup-state-change", "name": name, "path": path.as_posix(),
                         "previous": last, "state": state, "observed_at_utc": iso_ns(time.time_ns()),
                         "max_age_seconds": max_age, "evidence": evidence}
                print(json.dumps(event, sort_keys=True, separators=(",", ":")), flush=True)
                previous[name] = state
            if deadline is not None:
                nearest_ns = deadline if nearest_ns is None else min(deadline, nearest_ns)
        remaining = end - time.monotonic()
        if remaining <= 0:
            return int(any(s != "fresh" for s in previous.values()))
        until_boundary = interval
        if nearest_ns is not None:
            until_boundary = max(0.001, (nearest_ns - time.time_ns()) / NS)
        time.sleep(min(remaining, interval, until_boundary))


def bound(raw, lo, hi):
    value = float(raw)
    if not math.isfinite(value) or not lo <= value <= hi:
        raise argparse.ArgumentTypeError(f"must be finite and between {lo} and {hi} seconds")
    return value


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("config", type=Path, help="trusted operator file naming exact relative targets")
    p.add_argument("--root", type=Path, required=True, help="explicit local backup root")
    p.add_argument("--interval", type=lambda v: bound(v, 0.02, 3600), default=1.0)
    p.add_argument("--duration", type=lambda v: bound(v, 0.02, 86400), default=60.0)
    args = p.parse_args()
    try:
        root = args.root.resolve(strict=True)
        expect(root.is_dir(), "root must be a local directory")
        entries = load_plan(args.config)
        return run(root, entries, args.interval, args.duration)
    except (OSError, ValueError, UnicodeError) as error:
        print(f"Invalid monitor configuration: {error}", file=sys.stderr)
        return 2
    except KeyboardInterrupt:
        return 130


if __name__ == "__main__":
    sys.exit(main())
