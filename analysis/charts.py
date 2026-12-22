"""Draw the charts used in the reports and the README, as SVG files."""

from datetime import date

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt

PAPER, INK, SOFT, BAR, GRID = "#fbfaf4", "#10261e", "#4b6156", "#1f7a55", "#dfe5da"
STYLE = {
    "font.family": "DejaVu Sans", "font.size": 11, "text.color": INK, "axes.labelcolor": SOFT,
    "xtick.color": SOFT, "ytick.color": SOFT, "figure.facecolor": PAPER, "axes.facecolor": PAPER,
    "axes.edgecolor": GRID, "grid.color": GRID, "axes.axisbelow": True,
    "svg.hashsalt": "outbreakroots",  # Keeps the file the same when the numbers are the same.
}


def save(figure, path, title, subtitle):
    height = figure.get_figheight()
    figure.text(0.02, 1 - 0.16 / height, title, fontsize=15, fontweight="bold", va="top")
    figure.text(0.02, 1 - 0.5 / height, subtitle, fontsize=10.5, color=SOFT, va="top")
    path.parent.mkdir(parents=True, exist_ok=True)
    figure.savefig(path, metadata={"Date": None})
    plt.close(figure)


def clean(axes, grid):
    for side in ("top", "right", "left"):
        axes.spines[side].set_visible(False)
    axes.grid(axis=grid, linewidth=0.8)
    axes.tick_params(length=0)


def weekly(weeks, path, count=52):
    """Outbreaks in each of the last weeks. A week without a report is marked, not drawn as zero."""
    newest = date.fromisocalendar(*max(weeks), 4)
    shown = [date.fromordinal(newest.toordinal() - 7 * n) for n in range(count - 1, -1, -1)]
    values = [len(weeks.get(tuple(day.isocalendar()[:2]), ())) for day in shown]
    missing = [x for x, day in enumerate(shown) if tuple(day.isocalendar()[:2]) not in weeks]
    with plt.rc_context(STYLE):
        figure, axes = plt.subplots(figsize=(10, 4.4))
        figure.subplots_adjust(left=0.06, right=0.98, top=0.79, bottom=0.13)
        axes.bar(range(count), values, width=0.78, color=BAR)
        for x in missing:
            axes.text(x, 1, "no report", rotation=90, ha="center", va="bottom", fontsize=9, color=SOFT)
        clean(axes, "y")
        firsts = [x for x, day in enumerate(shown) if x == 0 or day.month != shown[x - 1].month]
        axes.set_xticks(firsts, [f"{shown[x]:%b}\n{shown[x]:%Y}" if n == 0 or shown[x].month == 1 else f"{shown[x]:%b}"
                                 for n, x in enumerate(firsts)])
        axes.set_xlim(-0.6, count - 0.4)
        for x in {max(range(count), key=values.__getitem__), count - 1}:
            axes.annotate(values[x], (x, values[x]), xytext=(0, 3), textcoords="offset points", ha="center", fontweight="bold")
        year, week = max(weeks)
        save(figure, path, "Outbreaks in each weekly report", f"India, {count} weeks up to week {week} of {year}. Source: IDSP weekly reports.")


def bars(lines, path, title, subtitle, percent=False):
    """Horizontal bars for (name, value) pairs, in the order given."""
    with plt.rc_context(STYLE):
        height = 1.5 + 0.34 * len(lines)
        figure, axes = plt.subplots(figsize=(10, height))
        figure.subplots_adjust(left=0.27, right=0.94, top=1 - 0.95 / height, bottom=0.2 / height)
        names, values = zip(*lines)
        axes.barh(range(len(lines)), values, height=0.72, color=BAR)
        axes.set_yticks(range(len(lines)), names)
        axes.set_ylim(len(lines) - 0.5, -0.5)
        axes.set_xticks([])
        clean(axes, "x")
        axes.spines["bottom"].set_visible(False)
        axes.tick_params(axis="y", labelcolor=INK)
        for y, value in enumerate(values):
            axes.annotate(f"{value:.0%}" if percent else f"{value:,}", (value, y), xytext=(5, 0),
                          textcoords="offset points", va="center")
        save(figure, path, title, subtitle)
