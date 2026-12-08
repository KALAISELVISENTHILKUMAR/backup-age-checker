# Backup Age Checker

Check whether each synthetic backup record meets a recovery-point freshness target. This is an AI-assisted starter with synthetic sample data, not a deployed service.

## Requirements and setup

Python 3.10 or later. No packages, credentials, or setup scripts are needed. Download or clone this repository, then open a terminal in its root. On Windows, use `py -3` if `python3` is unavailable.

## Run the demo

```bash
python3 audit.py demo.json
```

The synthetic demo produces **1 finding** and exits with status `1`. Replace `demo.json` with your own local file using the same format.

`as_of` and `last_success` are ISO 8601 timestamps with offsets. A backup exactly at `max_age_hours` passes; a null last-success timestamp is a finding. Duplicate resources and future success times are invalid.

| Exit code | Meaning |
| --- | --- |
| 0 | Valid input with no findings |
| 1 | Valid input with findings; see JSON on stdout |
| 2 | Missing or invalid input; see stderr |

## Tests

```bash
python3 -m unittest discover -v
```

## Limits

Backup freshness is not a restore test. This compares recorded times only, does not contact a backup service, and does not know whether a record is trustworthy.

## Practice task

Change one value in the sample, predict the result, and explain the checker’s decision. Add a new test before extending a rule.
