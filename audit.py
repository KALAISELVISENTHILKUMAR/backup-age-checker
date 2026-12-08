"""Check whether each synthetic backup record meets a recovery-point freshness target."""
import argparse
import json
from pathlib import Path
import sys

from datetime import datetime, timezone


def timestamp(value):
    if not isinstance(value, str):
        raise ValueError("Expected an ISO 8601 timestamp")
    moment = datetime.fromisoformat(value.replace("Z", "+00:00"))
    if moment.tzinfo is None:
        raise ValueError("Timestamps need a UTC offset")
    try:
        return moment.astimezone(timezone.utc)
    except OverflowError as error:
        raise ValueError("Timestamp is outside supported UTC range") from error


def inspect(data):
    obj = json.loads(data)
    if not isinstance(obj, dict):
        raise ValueError("Expected a backup object")
    maximum = obj.get("max_age_hours")
    backups = obj.get("backups")
    if type(maximum) is not int or not 1 <= maximum <= 87600:
        raise ValueError("max_age_hours must be an integer from 1 to 87600")
    if not isinstance(backups, list) or not backups:
        raise ValueError("backups must be a nonempty list")
    now = timestamp(obj.get("as_of"))
    seen, findings = set(), []
    for row in backups:
        if not isinstance(row, dict) or "last_success" not in row:
            raise ValueError("Each backup needs a resource and last_success")
        resource = row.get("resource")
        if not isinstance(resource, str) or not resource.strip() or resource in seen:
            raise ValueError("Resource names must be nonempty and unique")
        seen.add(resource)
        saved = row["last_success"]
        if saved is None:
            findings.append({"resource": resource, "rule": "missing_backup"})
            continue
        hours = (now - timestamp(saved)).total_seconds() / 3600
        if hours < 0:
            raise ValueError(f"{resource}: success time is in the future")
        if hours > maximum:
            findings.append({"resource": resource, "rule": "stale_backup", "age_hours": round(hours, 3)})
    return findings


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("input", type=Path, help="Local file to review")
    args = parser.parse_args()
    try:
        data = args.input.read_text(encoding="utf-8-sig")
        findings = inspect(data)
    except (OSError, ValueError) as error:
        print(f"Invalid input: {error}", file=sys.stderr)
        return 2
    print(json.dumps({"finding_count": len(findings), "findings": findings}, indent=2))
    return 1 if findings else 0


if __name__ == "__main__":
    sys.exit(main())
