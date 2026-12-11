# Drupal Releases Lifecycle Graph

Generate a timeline of the support lifecycle of **Drupal core minor versions** (active support → security fixes only → end of life), to help teams anticipate upgrades.

![Example output](graph_example.png)

## Features

- 🟩 **Active support** and 🟨 **security fixes only** phases for each minor version.
- 🏷️ Version badge colored by its **current** status (active, security only, end of life, not released yet).
- ▨ **Estimated dates** (not yet announced by the Drupal team) are drawn **hatched**; end-of-life date shown next to each supported version (`~` = estimate).
- 📍 Dashed line for **today**; past phases are faded.
- 🌍 **French** or **English** labels.
- 🎯 Choose the **first and last versions** to display.
- 💾 Preview window or export to **PNG / SVG / PDF**.

## Installation

Requires Python 3.9+.

```bash
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
```

## Usage

```bash
# Preview window, English: 2 previous release cycles, supported versions and the next cycle.
python drupal_releases_graph.py

# French, versions 10.3 to 12.0, exported to PNG.
python drupal_releases_graph.py --lang fr --first 10.3 --last 12.0 -o drupal.png

# Vector export.
python drupal_releases_graph.py -o drupal.svg
```

| Option | Description | Default |
|---|---|---|
| `--lang {en,fr}` | Chart language | `en` |
| `--past N` | Number of ended release cycles shown before the supported ones | `2` |
| `--first VERSION` | First version displayed (e.g. `10.3`), overrides `--past` | |
| `--future N` | Number of upcoming release cycles shown | `1` |
| `--last VERSION` | Last version displayed (e.g. `12.0`), overrides `--future` | |
| `-o, --output FILE` | Save to file (`.png`, `.svg`, `.pdf`) instead of opening a preview | preview |
| `--data FILE` | CSV data file | `releases.csv` |
| `--today YYYY-MM-DD` | Reference date (to reproduce a chart at a given date) | today |
| `--dpi N` | Resolution for raster exports | `200` |

Versions are grouped by **release cycle** (minors released together, e.g. 10.5 and 11.2 in June 2025), oldest first, Drupal 10 before Drupal 11 within a cycle. `--first`/`--last` select whole cycles: `--first 10.5` also shows 11.2.

## Updating the data

All dates live in [`releases.csv`](releases.csv), based on the official [Drupal core release schedule](https://www.drupal.org/about/core/policies/core-release-cycles/schedule):

```csv
version,release,active_end,security_end
11.4,2026-07-01,2026-12-09,2027-04-21
12.0,2026-12-09,~2027-06-16,~2027-12-08
```

- Dates are ISO (`YYYY-MM-DD`).
- Prefix a date with `~` when it is an **estimate**; remove the `~` once the date is announced.
- `active_end` is usually the release of the next minor version.

### Automatic sync

`sync_releases.py` (standard library only) updates `releases.csv` from the [endoflife.date API](https://endoflife.date/drupal):

```bash
python sync_releases.py --dry-run   # show changes
python sync_releases.py             # apply them
```

- A **confirmed** date (no `~`) is never overwritten.
- An **estimated** date is confirmed with the API date once that date is past.
- New versions are added; their future dates are marked as estimated.

A [GitHub Actions workflow](.github/workflows/sync.yml) runs it every Monday (or manually), regenerates `graph_example.png` and commits the result to the default branch.

## License

[MIT](LICENSE)
