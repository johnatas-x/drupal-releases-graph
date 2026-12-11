#!/usr/bin/env python3
"""Update releases.csv from the endoflife.date API.

Merge rules, per date:
- a confirmed date in the CSV (no "~") is never overwritten;
- an estimated date ("~") is replaced by the API date once that date is past
  (it is then a fact, not a forecast);
- a version missing from the CSV is added, its future dates marked as estimated.

Standard library only. Exit code is 0 whether or not the file changed; use
`git diff` (or --check) to detect changes.
"""

import argparse
import json
import sys
import urllib.request
from datetime import date
from pathlib import Path

API_URL = "https://endoflife.date/api/drupal.json"
DEFAULT_DATA = Path(__file__).with_name("releases.csv")
FIELDS = ["version", "release", "active_end", "security_end"]
# CSV column -> endoflife.date field.
API_FIELDS = {"release": "releaseDate", "active_end": "support", "security_end": "eol"}
# Oldest major tracked when adding new versions.
MIN_MAJOR = 10


def version_key(version):
    return tuple(int(part) for part in version.split("."))


def fetch_cycles(url):
    request = urllib.request.Request(url, headers={"User-Agent": "drupal-releases-graph"})
    with urllib.request.urlopen(request, timeout=30) as response:
        return {c["cycle"]: c for c in json.load(response)}


def read_csv(path):
    """Return (comment lines, {version: {field: raw value}})."""
    comments, rows = [], {}
    with open(path, encoding="utf-8") as f:
        lines = [line.rstrip("\n") for line in f]
    data = [line for line in lines if line.strip() and not line.startswith("#")]
    comments = [line for line in lines if line.startswith("#") or not line.strip()]
    for line in data[1:]:  # Skip header.
        values = dict(zip(FIELDS, (v.strip() for v in line.split(","))))
        rows[values["version"]] = values
    return comments, rows


def write_csv(path, comments, rows):
    # Keep the header comment block; drop trailing blank lines.
    while comments and not comments[-1].strip():
        comments.pop()
    with open(path, "w", encoding="utf-8") as f:
        f.writelines(line + "\n" for line in comments)
        f.write(",".join(FIELDS) + "\n")
        for version in sorted(rows, key=version_key):
            f.write(",".join(rows[version][field] for field in FIELDS) + "\n")


def api_date(cycle, field):
    """endoflife.date uses booleans when a date is unknown."""
    value = cycle.get(API_FIELDS[field])
    return date.fromisoformat(value) if isinstance(value, str) else None


def merge(rows, cycles, today):
    """Apply API data to rows in place. Return a list of human-readable changes."""
    changes = []
    for version, cycle in cycles.items():
        if version_key(version)[0] < MIN_MAJOR:
            continue
        dates = {field: api_date(cycle, field) for field in API_FIELDS}

        if version not in rows:
            if None in dates.values():
                changes.append(f"skip {version}: incomplete API data")
                continue
            rows[version] = {"version": version}
            for field, value in dates.items():
                rows[version][field] = value.isoformat() if value <= today else f"~{value.isoformat()}"
            changes.append(f"add {version}: " + ", ".join(rows[version][f] for f in API_FIELDS))
            continue

        row = rows[version]
        for field, value in dates.items():
            current = row[field]
            if not current.startswith("~") or value is None or value > today:
                continue
            row[field] = value.isoformat()
            changes.append(f"confirm {version} {field}: {current} -> {row[field]}")

    # Estimated dates now in the past that the API could not confirm.
    for version, row in rows.items():
        for field in API_FIELDS:
            if row[field].startswith("~") and date.fromisoformat(row[field][1:]) <= today:
                changes.append(f"warning {version} {field}: {row[field]} is past but still estimated")
    return changes


def main():
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--data", type=Path, default=DEFAULT_DATA, help="CSV data file (default: releases.csv)")
    parser.add_argument("--url", default=API_URL, help="endoflife.date API URL")
    parser.add_argument("--today", type=date.fromisoformat, default=date.today(), help="reference date, YYYY-MM-DD")
    parser.add_argument("--dry-run", action="store_true", help="print changes without writing the file")
    parser.add_argument("--check", action="store_true", help="exit with code 1 if the file would change")
    args = parser.parse_args()

    comments, rows = read_csv(args.data)
    changes = merge(rows, fetch_cycles(args.url), args.today)
    for change in changes:
        print(change)

    modified = any(not c.startswith(("warning", "skip")) for c in changes)
    if not modified:
        print("releases.csv is up to date.")
    elif not (args.dry_run or args.check):
        write_csv(args.data, comments, rows)
        print(f"Updated: {args.data}")
    if args.check and modified:
        sys.exit(1)


if __name__ == "__main__":
    main()
