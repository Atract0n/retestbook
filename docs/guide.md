# Retestbook field guide

[English overview](../README.md) · [Português](../README.pt-BR.md) · [Example report](example.md)

## Choose how to run it

| Setup | First run |
| --- | --- |
| From a Git checkout | `python -m retestbook demo` |
| From an extracted portable build | `python retestbook.pyz demo` |
| Installed in a virtual environment with `python -m pip install .` | `retestbook demo` |

Python 3.10+ with SQLite is required. Building an installed package uses setuptools. Running from source or a portable build only uses the standard library. On Windows, `py -3` can be used in place of `python`.

`python tools/build.py` builds `dist/retestbook.pyz`, `dist/SHA256SUMS` and a portable ZIP. Copy the zipapp to a separate working folder and run it there. Use `python retestbook.pyz --help` to browse commands. Substitute that invocation for `python -m retestbook` in the examples below.

## Separate your projects

```sh
python -m retestbook --dir ./reviews init "Studio" --scope "Authorized retention review"
python -m retestbook --dir ./reviews init "Workshop" --scope "Training only"
python -m retestbook --dir ./reviews projects
python -m retestbook --dir ./reviews -p Studio list
python -m retestbook --dir ./reviews use Studio
python -m retestbook --dir ./reviews desk
```

The directory option sets the parent of `.retestbook` and defaults to your current directory. Evidence and export paths are relative to your shell's working directory. Place global options before the command.

- `init` creates and selects a project. `use` changes the saved selection. `-p` and the desk's `p` switch temporarily. `P` creates a project and saves it as the default.
- Project IDs such as `RB-001` start at 1 in each project. The database is shared. Use different working folders when projects must have separate storage.
- In a form, **Tab** cycles choices. **Enter** accepts a field. **Backspace** in an empty field moves back one step. **Esc** cancels.
- **R** reloads the current project after updates from another process. If the terminal is too small, resize it or use `list` and `show`. A non-interactive desk prints a list and exits.

## Compare rounds

Run these commands in a new workspace. The project and observations are fictional.

```sh
python -m retestbook init "Example" --scope "Authorized records review"
python -m retestbook add "Unassigned archive" --asset Billing --risk high --owner Finance --impact "No reviewer assigned" --fix "Record an owner"
python -m retestbook note 1 "Check the next sample"
python -m retestbook mark intake
python -m retestbook retest 1 pass --note "The sample has a reviewer"
python -m retestbook mark reviewed
python -m retestbook retest RB-001 fail --note "The new sample has no reviewer"
python -m retestbook marks
python -m retestbook diff reviewed --change reopened
python -m retestbook show 1
```

A baseline records the last event ID in a project. Two baselines in the same second can represent different states. The comparison looks at the endpoints. In the example above, `diff reviewed` shows **reopened**, while `diff intake` shows **unresolved**. The timeline retains the intervening pass.

| At baseline | Now | Change |
| --- | --- | --- |
| Absent | Any | `new` |
| Open or reopened | Fixed | `fixed` |
| Fixed | Open or reopened | `reopened` |
| Open or reopened | Open or reopened | `unresolved` |
| Fixed | Fixed | `unchanged` |

A new finding that was fixed before the next review counts as `new` in the change totals and `fixed` in the state totals. The progress bar always refers to current state across the whole project.

## Focus the list

```sh
python -m retestbook list --order owner --search "billing finance" --risk high
python -m retestbook diff reviewed --state reopened --order id --json
```

All search terms must match across ID, title, area, owner, severity, current state or change. The search ignores case. Choose an exact state or change using the filters. The default order shows outstanding findings before fixed ones, then severity and ID. Other orders are `id`, `asset` and `owner`.

The desk supports the same filters. **d** opens Compare and cycles the change categories. Switching back to Findings clears that change filter. **c** clears all filters. **b** cycles previous baselines. Search and filters narrow the list while totals still represent the project.

## Match a local evidence file

Use a file you can keep separately. For a simple exercise from a source checkout, use the project's license.

```sh
python -m retestbook attach 1 LICENSE
python -m retestbook verify 1 LICENSE
python -m retestbook show 1
```

`attach` records a SHA-256 digest and byte count in a new event. `verify` compares against the most recent fingerprint for this finding. Append `--event N` using the event number from `show` to choose an earlier record. `retest` also accepts `--file PATH` to store the retest result and fingerprint together.

| Exit | Meaning |
| --- | --- |
| `0` | Command completed, including a recorded `fail` or a successful file match |
| `1` | File differs from the selected record |
| `2` | Invalid input, missing evidence record, file or database error |

The program never copies the original into the notebook. The comparison assumes the stored reference is trustworthy.

## Export for review

```sh
python -m retestbook export handoff.html --since reviewed
python -m retestbook --lang pt export revisao.md --since reviewed
python -m retestbook export summary.json
```

Use a new filename in an existing directory. The desk exports the **whole active project** with the selected baseline, initially the latest. The CLI uses a baseline only with `--since`. For a filtered JSON array, use `list --json` or `diff NAME --json`.

HTML is self-contained, has an index and includes a print layout. Markdown works in GitHub. The `--lang pt` option translates human-readable report labels. JSON uses stable English keys and values. Times are UTC. JSON schema version 1 includes project name, scope, generation time, demo flag, baseline, state totals, change totals and findings. Each finding includes its ID, title, area, severity, state, owner, impact, recommended fix, fingerprint count, last update, previous state and change.

**Review before sharing.** Notes, file paths and hashes are omitted by the exporter. Any text you enter in report fields is included. Notes can be read in the desk, `show` and the database. The SQLite file and exported reports are unencrypted. Keep reports outside public repositories. Quit all instances before copying the notebook for backup. Keep evidence originals separately.
