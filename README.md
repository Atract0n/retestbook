<img src="docs/assets/retestbook.svg" width="100%" alt="Retestbook — A pentest notebook for your terminal">

[Português do Brasil](README.pt-BR.md) · [Example report](docs/example.md) · [Field guide](docs/guide.md) · [Releases](https://github.com/Atract0n/retestbook/releases) · [MIT](LICENSE)

**Which fixes held up?** Mark the end of a review, record the next round and see what changed. Retestbook keeps findings, evidence fingerprints and retest history together in a local SQLite notebook.

Use it for authorized assessments. It runs offline with Python 3.10+ and the standard library. You supply the findings and retest results.

<img src="docs/assets/desk.svg" width="100%" alt="Retestbook comparing six sample findings. Two new, two fixed, one reopened and one still open. The right pane shows the selected finding’s history.">

## Try a round

**Portable version** · Download the [release ZIP](https://github.com/Atract0n/retestbook/releases), extract it, then run `python retestbook.pyz demo` in that folder. You can also run directly from source.

```sh
git clone https://github.com/Atract0n/retestbook.git
cd retestbook
python -m retestbook demo
```

Use `python3` if needed. The demo lives in memory. Closing it discards your changes and keeps any reports you chose to export.

1. Press **Tab** to compare against `round-1`. Six fictional findings tell four different stories.
2. Press **/**, type `identity` and hit **Enter**. Hit **Enter** again to see why RB-001 reopened.
3. Press **Esc**, then **t**. Enter `pass` and add a private observation. Watch the totals change.
4. Press **:**, type `report` and hit **Enter**. Choose a new file such as `review.html`, then press **Enter** for English or type `pt` for Portuguese.

For a quick look without the interactive screen, run `python -m retestbook demo --plain`.

## Start a notebook

```sh
python -m retestbook init "Design studio" --scope "Authorized review of the support portal"
python -m retestbook
```

Use **a** to add a finding, **m** to name a baseline and **t** to record each retest. A passing retest closes a finding. A later failure reopens it and keeps both observations in the timeline.

| Keys | Action |
| --- | --- |
| `:` or `Ctrl+K` · `?` | Find a command by name or open the keyboard guide |
| `↑` `↓` or `k` `j` · `g` `G` | Move through findings or jump to the first or last |
| `Enter` · `Esc` | Open the timeline or go back |
| `/` · `r` `s` `d` · `c` | Search as you type, filter by risk, state or change, clear filters |
| `o` | Sort by risk, ID, area or owner |
| `1` `2` or `Tab` · `b` | Switch views or cycle through baselines |
| `a` `n` `t` · `m` | Add a finding, private note, retest or baseline |
| `e` `v` | Fingerprint a local file or check it against the latest fingerprint |
| `x` | Export the full project to HTML, Markdown or JSON |
| `p` `P` · `R` · `q` | Switch or create projects, refresh or quit |

The layout adapts to your terminal. At 109 columns and 18 rows, a second pane shows the selected timeline. A UTF-8 terminal of at least 52 × 15 is required for the desk. Set `NO_COLOR=1` to turn off colors.

## Use it in scripts

```sh
python -m retestbook add "Missing review date" --asset Support --risk medium --owner Lee
python -m retestbook mark first
python -m retestbook retest 1 pass --note "Date now visible in the sample"
python -m retestbook diff first --change fixed --json
python -m retestbook --lang pt export review.html --since first
```

The [field guide](docs/guide.md) covers multi-project use, evidence checks, return codes, report fields and portable builds. The [contributing guide](CONTRIBUTING.md) explains how to run the tests and regenerate the terminal tour.

## Before you share

- The local database at `.retestbook/book.sqlite3` is **unencrypted**. Protect it and keep it out of source control. Private notes appear in the desk and `show`. Command-line arguments can remain in shell history.
- Fingerprinting stores the SHA-256 digest and byte count. Keep originals separately. A match checks file equality against that record. It cannot establish provenance or protect a modified database.
- Reports omit private notes, file contents and fingerprints. They **include the full project** even if you filtered the view. Review the scope, titles, owners, assets, impact and fixes before sharing.

[MIT license](LICENSE) · [ATRACTØN](https://github.com/Atract0n)
