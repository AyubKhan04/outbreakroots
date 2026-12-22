"""Write the weekly and monthly reports, the overview and the README summary.

    python -m analysis.report

Every number comes from the files in data/. Reports hold counts only and never
quote a comment, so no detail about a patient can reach them. Running this again
changes only the files whose numbers changed.
"""

import calendar
import re
import sys

from analysis import charts, stats
from pipeline.collect import DATA

ROOT = DATA.parent
REPORTS = ROOT / "reports"
README = ROOT / "README.md"
START, END = "<!-- latest:start -->", "<!-- latest:end -->"
NOTE = ("Source: Integrated Disease Surveillance Programme (IDSP), Ministry of Health & Family Welfare, "
        "Government of India. This is a research project, not official health guidance.")


def count(number, noun, plural=None):
    return f"{number:,} {noun if number == 1 else plural or noun + 's'}"


def rows_table(heading, lines, limit=None):
    if limit and len(lines) == limit + 1:  # A last row for a single name would save nothing.
        limit += 1
    text = [f"| {heading} | Outbreaks | Cases | Deaths |", "|---|---:|---:|---:|"]
    text += [f"| {line['name']} | {line['outbreaks']:,} | {line['cases']:,} | {line['deaths']:,} |" for line in lines[:limit]]
    if limit and len(lines) > limit:
        rest = lines[limit:]
        text.append(f"| {len(rest)} more | " + " | ".join(f"{sum(line[n] for line in rest):,}" for n in ("outbreaks", "cases", "deaths")) + " |")
    return text


def outbreak_table(rows):
    return ["| Outbreak | Place | Disease | Cases | Deaths |", "|---|---|---|---:|---:|"] + [
        f"| [{row['outbreak_id']}]({row['source_url']}) (page {row['source_page']}) | {row['district']}, {row['state']} "
        f"| {row['disease']} | {row['cases']:,} | {row['deaths']:,} |" for row in rows]


def body(numbers):
    """The part that weekly and monthly reports share."""
    lines = ["## Diseases", "", *rows_table("Disease", numbers["by_disease"], 10), "",
             "## States", "", *rows_table("State or territory", numbers["by_state"], 10), ""]
    if numbers["deadly"]:
        lines += ["## Outbreaks with deaths", "", *outbreak_table(numbers["deadly"]), ""]
    lines += ["## Largest outbreaks", "", *outbreak_table(numbers["largest"]), "",
              "## Investigation", "",
              f"- Samples from patients are mentioned in {numbers['tested']:,} of {count(numbers['outbreaks'], 'outbreak')}, "
              f"and a germ was found in {numbers['germ']:,}."]
    if numbers["germs"]:
        lines.append("- Germs found: " + ", ".join(f"{name} ({times})" for name, times in numbers["germs"]) + ".")
    if numbers["dated"]:
        lines.append(f"- {numbers['slow']:,} of {count(numbers['dated'], 'outbreak')} with usable dates took more than "
                     f"{stats.SLOW} days to be reported.")
    if numbers["late"]:
        lines.append(f"- {count(numbers['late'], 'outbreak')} started in an earlier week but appeared for the first time now.")
    if numbers["doubtful"]:
        lines.append(f"- {count(numbers['doubtful'], 'outbreak')} may hold a mistake and "
                     f"{'is' if numbers['doubtful'] == 1 else 'are'} in the [review queue](../../data/review_queue.csv).")
    return lines + ["", "---", "", NOTE, ""]


def headline(numbers):
    return (f"**{count(numbers['outbreaks'], 'outbreak')}** in {count(numbers['states'], 'state or territory', 'states and territories')}, "
            f"with {count(numbers['cases'], 'case')} and {count(numbers['deaths'], 'death')}.")


def compared(number, average):
    if average is None:
        return ""
    if round(average) == number:
        return f" That is about the same as the average of the {stats.EARLIER_WEEKS} reports before."
    return (f" That is {'more' if number > average else 'fewer'} than the average of {average:.0f} "
            f"in the {stats.EARLIER_WEEKS} reports before.")


def weekly_report(week, weeks):
    numbers = stats.summary(weeks[week])
    return "\n".join([f"# Week {week[1]} of {week[0]}", "",
                      headline(numbers) + compared(numbers["outbreaks"], stats.usual(weeks, week)), "", *body(numbers)])


def monthly_report(month, rows):
    numbers = stats.summary(rows)
    expected, found = stats.weeks_in(*month), sorted({stats.week_of(row)[1] for row in rows})
    missing = [str(number) for number in expected if number not in found]
    coverage = f"Covers {count(len(found), 'weekly report')}: {', '.join(map(str, found))}."
    if missing:
        coverage += f" **Not complete: {'week' if len(missing) == 1 else 'weeks'} {', '.join(missing)} missing.**"
    return "\n".join([f"# {calendar.month_name[month[1]]} {month[0]}", "", headline(numbers), "", coverage, "", *body(numbers)])


def overview(outbreaks, weeks, folder):
    total = stats.summary(outbreaks)
    states = stats.response(outbreaks)
    charts.weekly(weeks, folder / "weekly.svg")
    charts.bars([(line["name"], line["outbreaks"]) for line in total["by_disease"][:12]], folder / "diseases.svg",
                "Most reported diseases", f"Outbreaks in the {len(weeks)} weekly reports collected so far.")
    charts.bars([(line["state"], line["germ"]) for line in states], folder / "germ-found.svg", "How often a germ was found",
                f"Share of outbreaks where the comment names a germ found in patients. States with {stats.ENOUGH} or more outbreaks.",
                percent=True)
    lines = [
        "# Overview", "", headline(total) + f" They come from {len(weeks)} weekly reports.", "",
        "![Outbreaks in each weekly report](charts/weekly.svg)", "", "![Most reported diseases](charts/diseases.svg)", "",
        "## How outbreaks are investigated", "", "![How often a germ was found](charts/germ-found.svg)", "",
        "States write comments differently, so a low share can mean a missing test or only a missing",
        "sentence. Diseases differ too: a mumps outbreak is often recognised without a test.", "",
        f"| State or territory | Outbreaks | Germ found | Took more than {stats.SLOW} days to report |", "|---|---:|---:|---:|",
        *(f"| {line['state']} | {line['outbreaks']:,} | {line['germ']:.0%} | {line['slow']:.0%} |" for line in states), "",
        "## Possible new patterns", "",
        "Causes that several outbreaks share and the settings list does not cover. They are suggestions",
        "for a person to judge, found by [grouping similar sentences](../docs/search.md#new-pattern-candidates).", "",
        "| Cause named | Outbreaks | Districts | In the last 8 reports |", "|---|---:|---:|---:|",
        *(f"| {line['pattern'].capitalize()} | {line['outbreaks']} | {line['districts']} | {line['recent']} |" for line in stats.patterns()),
        "", "---", "", NOTE, "",
    ]
    return "\n".join(lines)


def latest(outbreaks, weeks, months):
    """The part of the README between the two markers."""
    week = max(weeks)
    numbers, complete = stats.summary(weeks[week]), [m for m, rows in months.items() if len({stats.week_of(r) for r in rows}) == len(stats.weeks_in(*m))]
    lines = [
        START, f"**Week {week[1]} of {week[0]}** is the newest report collected.", "",
        headline(numbers) + compared(numbers["outbreaks"], stats.usual(weeks, week)), "",
        *rows_table("Disease", numbers["by_disease"], 5), "",
        "![Outbreaks in each weekly report](reports/charts/weekly.svg)", "",
        f"[Full weekly report](reports/weekly/{week[0]}-W{week[1]:02}.md)",
    ]
    if complete:
        year, month = max(complete)
        lines[-1] += f" · [{calendar.month_name[month]} {year}](reports/monthly/{year}-{month:02}.md)"
    lines[-1] += " · [Overview](reports/overview.md)"
    return "\n".join([*lines, "", f"Dataset: {len(outbreaks):,} outbreaks from {len(weeks)} weekly reports.", END])


def write(path, text):
    path.parent.mkdir(parents=True, exist_ok=True)
    if not path.exists() or path.read_text(encoding="utf-8") != text:
        path.write_text(text, encoding="utf-8")


def main():
    outbreaks, _ = stats.load()
    weeks, months = stats.by_week(outbreaks), stats.by_month(outbreaks)
    for week in weeks:
        write(REPORTS / "weekly" / f"{week[0]}-W{week[1]:02}.md", weekly_report(week, weeks))
    for month, rows in months.items():
        write(REPORTS / "monthly" / f"{month[0]}-{month[1]:02}.md", monthly_report(month, rows))
    write(REPORTS / "overview.md", overview(outbreaks, weeks, REPORTS / "charts"))
    readme = README.read_text(encoding="utf-8")
    if START not in readme or END not in readme:
        print("README.md has lost the markers around its latest-week section", file=sys.stderr)
        return 1
    write(README, re.sub(f"{START}.*{END}", lambda _: latest(outbreaks, weeks, months), readme, flags=re.DOTALL))
    print(f"Wrote {len(weeks)} weekly and {len(months)} monthly reports")
    return 0


if __name__ == "__main__":
    sys.exit(main())
