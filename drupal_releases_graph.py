#!/usr/bin/env python3
"""Render a Gantt-style timeline of Drupal core minor versions lifecycle.

Each version shows two phases: active support (release -> active end) and
security support only (active end -> security end). Data comes from
releases.csv; dates prefixed with "~" are estimates and are drawn hatched.
"""

import argparse
import csv
from dataclasses import dataclass
from datetime import date, timedelta
from pathlib import Path

import matplotlib.dates as mdates
import matplotlib.pyplot as plt
from matplotlib.patches import Patch
from matplotlib.ticker import FuncFormatter

DEFAULT_DATA = Path(__file__).with_name("releases.csv")
SOURCE_URL = "drupal.org/about/core/policies/core-release-cycles/schedule"

# Status colors (validated status palette: good / warning / critical).
COLORS = {
    "upcoming": "#9e9d97",
    "active": "#0ca30c",
    "security": "#fab219",
    "ended": "#d03b3b",
}
# Badge text color, chosen for contrast with the badge background.
BADGE_TEXT = {"upcoming": "#ffffff", "active": "#ffffff", "security": "#0b0b0b", "ended": "#ffffff"}
TEXT = "#0b0b0b"
TEXT_MUTED = "#52514e"
GRID = "#e1e0d9"
AXIS = "#c3c2b7"
SURFACE = "#fcfcfb"

PAST_ALPHA = 0.35

I18N = {
    "fr": {
        "months": ["janv.", "févr.", "mars", "avr.", "mai", "juin",
                   "juil.", "août", "sept.", "oct.", "nov.", "déc."],
        "title": "Cycle de vie des versions Drupal {first} à {last}",
        "active": "Maintenance active",
        "security": "Correctifs de sécurité uniquement",
        "ended": "Version non maintenue",
        "upcoming": "Pas encore sortie",
        "estimated": "Date estimée",
        "today": "Aujourd'hui",
        "footer": "Source : {source} — généré le {today}",
    },
    "en": {
        "months": ["Jan", "Feb", "Mar", "Apr", "May", "Jun",
                   "Jul", "Aug", "Sep", "Oct", "Nov", "Dec"],
        "title": "Drupal {first} to {last} lifecycle",
        "active": "Active support",
        "security": "Security fixes only",
        "ended": "End of life",
        "upcoming": "Not released yet",
        "estimated": "Estimated date",
        "today": "Today",
        "footer": "Source: {source} — generated on {today}",
    },
}


@dataclass
class Release:
    version: str
    release: date
    active_end: date
    security_end: date
    release_estimated: bool = False
    active_end_estimated: bool = False
    security_end_estimated: bool = False

    @property
    def key(self):
        return version_key(self.version)

    def status(self, today):
        if today < self.release:
            return "upcoming"
        if today < self.active_end:
            return "active"
        if today < self.security_end:
            return "security"
        return "ended"


def version_key(version):
    return tuple(int(part) for part in version.split("."))


def parse_date(value):
    """Parse 'YYYY-MM-DD' or '~YYYY-MM-DD' -> (date, is_estimated)."""
    value = value.strip()
    estimated = value.startswith("~")
    return date.fromisoformat(value.lstrip("~")), estimated


def load_releases(path):
    with open(path, newline="", encoding="utf-8") as f:
        rows = csv.DictReader(line for line in f if line.strip() and not line.startswith("#"))
        releases = []
        for row in rows:
            release, release_est = parse_date(row["release"])
            active_end, active_est = parse_date(row["active_end"])
            security_end, security_est = parse_date(row["security_end"])
            releases.append(Release(
                row["version"].strip(), release, active_end, security_end,
                release_est, active_est, security_est,
            ))
    return releases


def release_cycle(release):
    """Minors released together (e.g. 10.5 and 11.2) share a cycle: their release month."""
    return release.release.year, release.release.month


def select_releases(releases, first, last, past, future, today):
    """Keep release cycles from --first to --last.

    Default: `past` ended cycles, the supported ones, then `future` upcoming ones.
    """
    by_version = {r.version: r for r in releases}
    for version in (first, last):
        if version and version not in by_version:
            raise SystemExit(f"Unknown version: {version}")

    cycles = sorted({release_cycle(r) for r in releases})

    def cycles_where(status):
        return [c for c in cycles if all(r.status(today) == status for r in releases if release_cycle(r) == c)]

    if first:
        low = release_cycle(by_version[first])
    else:
        ended = cycles_where("ended")
        oldest_live = next((c for c in cycles if c not in ended), cycles[-1])
        previous = [c for c in ended if c < oldest_live]
        low = previous[-min(past, len(previous))] if past > 0 and previous else oldest_live
    if last:
        high = release_cycle(by_version[last])
    else:
        upcoming = cycles_where("upcoming")
        released = [c for c in cycles if c not in upcoming] or cycles[:1]
        high = upcoming[min(future, len(upcoming)) - 1] if future > 0 and upcoming else released[-1]
    if low > high:
        raise SystemExit(f"--first ({first}) must be released before --last ({last}).")

    selected = [r for r in releases if low <= release_cycle(r) <= high]
    return sorted(selected, key=lambda r: (release_cycle(r), r.key))


def draw_phase(ax, y, start, end, color, today, estimated):
    alpha = PAST_ALPHA if end <= today else 1.0
    ax.barh(
        y, (end - start).days, left=start, height=0.6,
        color=color, alpha=alpha, edgecolor=SURFACE, linewidth=2,
    )
    if estimated:
        # Hatch overlay (separate bar so the hatch keeps full opacity).
        ax.barh(
            y, (end - start).days, left=start, height=0.6,
            facecolor="none", edgecolor=SURFACE, hatch="///", linewidth=0,
        )


def render(releases, lang, today):
    t = I18N[lang]
    fig, ax = plt.subplots(figsize=(14, 0.55 * len(releases) + 2.5), facecolor=SURFACE)
    ax.set_facecolor(SURFACE)

    for y, r in enumerate(releases):
        draw_phase(ax, y, r.release, r.active_end, COLORS["active"], today,
                   r.release_estimated or r.active_end_estimated)
        draw_phase(ax, y, r.active_end, r.security_end, COLORS["security"], today,
                   r.active_end_estimated or r.security_end_estimated)

        # End-of-life date, right of the bar, for versions still relevant.
        if r.security_end > today:
            month = t["months"][r.security_end.month - 1]
            label = f"{month} {r.security_end.year}"
            if r.security_end_estimated:
                label = "~" + label
            ax.text(r.security_end + timedelta(days=8), y, label,
                    va="center", ha="left", fontsize=8, color=TEXT_MUTED)

    # Version badges as y tick labels, colored by current status.
    ax.set_yticks(range(len(releases)), [r.version for r in releases])
    for label, r in zip(ax.get_yticklabels(), releases):
        status = r.status(today)
        label.set_fontweight("bold")
        label.set_color(BADGE_TEXT[status])
        label.set_bbox(dict(facecolor=COLORS[status], edgecolor="none", boxstyle="round,pad=0.35"))
    ax.tick_params(axis="y", length=0, pad=10)
    ax.set_ylim(len(releases) - 0.5, -0.5)  # Oldest on top.

    # X axis: localized months, stronger gridline at each year start.
    start = min(r.release for r in releases) - timedelta(days=30)
    end = max(r.security_end for r in releases) + timedelta(days=75)
    ax.set_xlim(start, end)
    span_months = (end - start).days / 30
    interval = 1 if span_months <= 18 else 2 if span_months <= 36 else 3
    ax.xaxis.set_major_locator(mdates.MonthLocator(bymonth=range(1, 13, interval)))
    ax.xaxis.set_major_formatter(FuncFormatter(
        lambda x, _: f"{t['months'][mdates.num2date(x).month - 1]}\n{mdates.num2date(x).year}"
        if mdates.num2date(x).month == 1 else t["months"][mdates.num2date(x).month - 1]
    ))
    ax.tick_params(axis="x", colors=TEXT_MUTED, labelsize=9)
    ax.grid(axis="x", color=GRID, linewidth=0.8)
    for year in range(start.year + 1, end.year + 1):
        ax.axvline(date(year, 1, 1), color=AXIS, linewidth=1.2, zorder=0)
    ax.set_axisbelow(True)
    for side in ("top", "right", "left"):
        ax.spines[side].set_visible(False)
    ax.spines["bottom"].set_color(AXIS)

    # Today marker.
    ax.axvline(today, color=TEXT, linestyle="--", linewidth=1.5)
    ax.annotate(
        f"{t['today']} ({today.isoformat()})", xy=(today, -0.5), xytext=(0, 4),
        textcoords="offset points", ha="center", va="bottom", fontsize=9, color=TEXT,
        annotation_clip=False,
    )

    legend = [
        Patch(facecolor=COLORS["active"], label=t["active"]),
        Patch(facecolor=COLORS["security"], label=t["security"]),
        Patch(facecolor=COLORS["ended"], label=t["ended"]),
        Patch(facecolor=COLORS["upcoming"], label=t["upcoming"]),
        Patch(facecolor=COLORS["upcoming"], edgecolor=SURFACE, hatch="///", label=t["estimated"]),
    ]
    ax.legend(handles=legend, loc="upper center", bbox_to_anchor=(0.5, -0.07),
              ncol=len(legend), frameon=False, fontsize=9)

    ax.set_title(t["title"].format(first=releases_min(releases), last=releases_max(releases)),
                 fontsize=15, fontweight="bold", color=TEXT, pad=24, loc="left")
    fig.text(0.99, 0.005, t["footer"].format(source=SOURCE_URL, today=today.isoformat()),
             ha="right", va="bottom", fontsize=7, color=TEXT_MUTED)
    fig.tight_layout(rect=(0, 0.02, 1, 1))
    return fig


def releases_min(releases):
    return min(releases, key=lambda r: r.key).version


def releases_max(releases):
    return max(releases, key=lambda r: r.key).version


def parse_args():
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--lang", choices=sorted(I18N), default="en", help="chart language (default: en)")
    parser.add_argument("--first", help="first version to display, e.g. 10.3; versions released in the same cycle are included (overrides --past)")
    parser.add_argument("--last", help="last version to display, e.g. 12.0; versions released in the same cycle are included (overrides --future)")
    parser.add_argument("--past", type=int, default=2, help="number of ended release cycles to display before the supported ones (default: 2)")
    parser.add_argument("--future", type=int, default=1, help="number of upcoming release cycles to display (default: 1)")
    parser.add_argument("-o", "--output", type=Path, help="save to file (.png, .svg, .pdf) instead of opening a preview window")
    parser.add_argument("--data", type=Path, default=DEFAULT_DATA, help="CSV data file (default: releases.csv)")
    parser.add_argument("--today", type=date.fromisoformat, default=date.today(), help="reference date, YYYY-MM-DD (default: today)")
    parser.add_argument("--dpi", type=int, default=200, help="output resolution for raster formats (default: 200)")
    return parser.parse_args()


def main():
    args = parse_args()
    releases = select_releases(load_releases(args.data), args.first, args.last, args.past, args.future, args.today)
    fig = render(releases, args.lang, args.today)
    if args.output:
        fig.savefig(args.output, dpi=args.dpi, facecolor=fig.get_facecolor())
        print(f"Saved: {args.output}")
    else:
        plt.show()


if __name__ == "__main__":
    main()
