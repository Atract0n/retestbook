# Contributing to Retestbook

Try `python -m retestbook demo` first. A useful issue includes the operating system, Python version, terminal dimensions, keys pressed and expected result. Please use fictional data. Keep client names, evidence, private notes and real notebooks out of issues and pull requests.

## Local checks

```sh
python -m unittest discover -s tests -v
python tools/build.py
python dist/retestbook.pyz demo --plain
```

The test suite exercises temporary notebooks, report privacy, evidence matching and keyboard interaction. The pseudo-terminal test runs on POSIX. For terminal changes, try a compact 80 × 24 window, a wide window and `NO_COLOR=1`. Check that quitting restores the cursor and screen.

## Where to start

| File | Responsibility |
| --- | --- |
| `retestbook/book.py` | SQLite events, baselines, comparisons and evidence |
| `retestbook/ui.py` | Keyboard actions and form state |
| `retestbook/view.py` · `retestbook/terminal.py` | Layout, display width and terminal input |
| `retestbook/cli.py` | Command parsing, dispatch and exit codes |
| `retestbook/reports.py` | Public fields, translations and renderers |

Keep runtime dependencies within the Python standard library and the notebook usable offline. Cover changes to the public report fields with privacy tests. Use `python tools/preview.py` to refresh the README tour and sample reports after changing the desk or demo. The generator replays keystrokes on the in-memory example.
