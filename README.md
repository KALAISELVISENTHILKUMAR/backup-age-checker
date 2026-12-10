# Backup Age Checker

Check how old a backup file is. The terminal monitor detects when a file goes stale and when it recovers. The [browser interface source](docs/index.html) can check real user-selected file metadata without reading file contents.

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

## Watch actual local backup files

`watch.py` is a live, read-only monitor for a user-selected folder. It checks modification-time metadata from the operating system, not timestamps supplied in the old snapshot format. The process wakes at the next known freshness deadline as well as polling for new filesystem state. Thus a file can become stale without any new input. A later atomic replacement with a recent modification time clears that alert.

Create an explicit target configuration outside or inside the selected backup root (copy `watch-config.json` if useful):

```json
{"targets":[{"name":"database","path":"daily/database.backup","max_age_seconds":86400}]}
```

Then point the monitor at an existing directory and run for a bounded session:

```sh
python3 watch.py watch-config.json --root /path/to/authorized/backups --interval 5 --duration 300
python3 -m unittest discover -v
```

There is one initial JSON Lines record per target, then **only state transitions**. Each record contains the target name and relative path, previous state, current state, UTC observation time, freshness threshold in seconds, and available metadata evidence. States are `fresh`, `stale`, `missing`, `future-timestamp`, `invalid-path`, and `unreadable`. For example, stale to fresh is a recovery. A timely refresh that leaves a target fresh does not send a duplicate event. Decisions use the local wall clock; the session time limit uses a monotonic clock. Exit **0** means every last observed target is fresh, **1** means at least one is not, **2** means setup/configuration failed, and **130** means interrupted.

To try it in a disposable folder using Bash, create a backup, watch past its two-second deadline, then replace it in another command while the monitor is running:

```sh
demo="$(mktemp -d)"
printf 'backup v1\n' > "$demo/backup.txt"
printf '%s\n' '{"targets":[{"name":"demo","path":"backup.txt","max_age_seconds":2}]}' > "$demo/config.json"
python3 watch.py "$demo/config.json" --root "$demo" --interval 0.1 --duration 4 &
watch_pid=$!
sleep 2.5
printf 'backup v2\n' > "$demo/new.txt"
mv "$demo/new.txt" "$demo/backup.txt"
wait "$watch_pid"
```

It does not read backup contents, enumerate directories, connect to a service, change permissions or run backups. Target paths must be explicit relative regular files with no symlink traversal. Keep the selected local directory under trusted operator control; this is not a filesystem sandbox against hostile concurrent changes. Modification time is not proof that an export completed successfully or can be restored. An exporter should use atomic replacement, and teams still need separate integrity/restore tests. Runs and CLI tests were verified on local synthetic file fixtures, not real infrastructure.


## Browser interface

[Open Backup Age Checker](https://kalaiselvisenthilkumar.github.io/backup-age-checker/) or [view hosted tests](https://github.com/KALAISELVISENTHILKUMAR/backup-age-checker/actions/runs/48583853870).

This interface checks the modification time of a file you choose. It uses no network data, does not upload files, and stores no file information when the tab closes. The one-time file snapshot works in ordinary browsers; live watching requires a supported Chromium browser and explicit read permission. Keep the tab open and reselect the file when the browser loses its handle after a replacement. A browser tab does not replace the terminal service watcher.

For a local preview, run `python3 -m http.server 8000 --bind 127.0.0.1 --directory docs` and open `http://127.0.0.1:8000/`. Run browser logic tests with `node --test docs/test.mjs`. The public repository never needs actual backup names or timestamps.
