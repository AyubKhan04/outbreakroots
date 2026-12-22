"""Work out the numbers used in the reports, all from the files in data/."""

from collections import Counter, defaultdict
from datetime import date
from statistics import mean

from pipeline.collect import DATA
from pipeline.extract import OUTBREAKS_PATH, read_rows
from pipeline.facts import FACTS_PATH
from pipeline.settle import SETTLED_PATH
from pipeline.validate import LONG_BEFORE, QUEUE_PATH

SLOW = 7  # Days from the first case to the report.
NOT_NAMED = "Unknown"  # The setting when a comment names only a village or ward.
ENOUGH = 30  # Outbreaks a state needs before its percentages are shown.
EARLIER_WEEKS = 4  # Weekly counts are compared with the average of this many reports before.


def identity(row):
    return row["outbreak_id"], row["report_year"], row["report_week"]


def week_of(row):
    return int(row["report_year"]), int(row["report_week"])


def month_of(row):
    """The month that holds the Thursday of the report week, so that a week is never split."""
    thursday = date.fromisocalendar(*week_of(row), 4)
    return thursday.year, thursday.month


def load():
    """Return (outbreaks, follow-ups). Each outbreak also has its facts, labels and doubts."""
    facts = {identity(row): row for row in read_rows(FACTS_PATH)}
    labels = {identity(row): row for row in read_rows(SETTLED_PATH)}
    doubts = defaultdict(list)
    for entry in read_rows(QUEUE_PATH):
        doubts[identity(entry)].append(entry["check"])
    outbreaks, follow_ups = [], []
    for row in read_rows(OUTBREAKS_PATH):
        if row["follow_up"] == "True":
            follow_ups.append(row)
            continue
        fact, settled = facts[identity(row)], labels[identity(row)]
        outbreaks.append({
            **row, "cases": int(row["cases"]), "deaths": int(row["deaths"]), "germs": fact["pathogens"],
            "tested": fact["patient_samples"] == "True", "days": days_to_report(row), "doubts": doubts[identity(row)],
            "setting": settled["setting"], "source": settled["source"],
        })
    return outbreaks, follow_ups


def days_to_report(row):
    """Days from the start to the report. None if a date is missing or the dates cannot be right."""
    if not row["start_date"] or not row["reporting_date"]:
        return None
    days = (date.fromisoformat(row["reporting_date"]) - date.fromisoformat(row["start_date"])).days
    return days if 0 <= days <= LONG_BEFORE else None


def table(rows, field):
    """Return {name, outbreaks, cases, deaths} for each value of a field, most outbreaks first."""
    groups = defaultdict(list)
    for row in rows:
        groups[row[field]].append(row)
    lines = [{"name": name, **totals(found)} for name, found in groups.items()]
    return sorted(lines, key=lambda line: (-line["outbreaks"], -line["cases"], line["name"]))


def totals(rows):
    return {"outbreaks": len(rows), "cases": sum(row["cases"] for row in rows), "deaths": sum(row["deaths"] for row in rows)}


def summary(rows):
    """Everything a weekly or monthly report says about its outbreaks."""
    known_days = [row["days"] for row in rows if row["days"] is not None]
    return {
        **totals(rows),
        "states": len({row["state"] for row in rows}),
        "late": sum(row["reported_late"] == "True" for row in rows),
        "tested": sum(row["tested"] for row in rows),
        "germ": sum(bool(row["germs"]) for row in rows),
        "dated": len(known_days),
        "slow": sum(days > SLOW for days in known_days),
        "doubtful": sum(bool(row["doubts"]) for row in rows),
        "by_disease": table(rows, "disease"),
        "by_state": table(rows, "state"),
        "by_setting": table([row for row in rows if row["setting"] != NOT_NAMED], "setting"),
        "water": sum("ater" in row["source"] for row in rows),
        "food": sum("ood" in row["source"] for row in rows),
        "germs": Counter(germ for row in rows for germ in row["germs"].split("; ") if germ).most_common(),
        "deadly": sorted((row for row in rows if row["deaths"]), key=lambda row: (-row["deaths"], row["outbreak_id"])),
        "largest": sorted(rows, key=lambda row: (-row["cases"], row["outbreak_id"]))[:5],
    }


def by_week(rows):
    groups = defaultdict(list)
    for row in rows:
        groups[week_of(row)].append(row)
    return dict(sorted(groups.items()))


def by_month(rows):
    groups = defaultdict(list)
    for row in rows:
        groups[month_of(row)].append(row)
    return dict(sorted(groups.items()))


def weeks_in(year, month):
    """The report weeks that belong to a month."""
    return [number for number in range(1, date(year, 12, 28).isocalendar().week + 1)
            if month_of({"report_year": year, "report_week": number}) == (year, month)]


def usual(weeks, week):
    """The average number of outbreaks in the reports just before a week, or None if any is missing."""
    start = date.fromisocalendar(*week, 4).toordinal()
    before = [date.fromordinal(start - 7 * n).isocalendar()[:2] for n in range(1, EARLIER_WEEKS + 1)]
    return mean(len(weeks[tuple(w)]) for w in before) if all(tuple(w) in weeks for w in before) else None


def response(rows):
    """For each state with enough outbreaks: how often a germ was found, and how often the report was slow."""
    groups = defaultdict(list)
    for row in rows:
        groups[row["state"]].append(row)
    lines = []
    for state, found in groups.items():
        dated = [row["days"] for row in found if row["days"] is not None]
        if len(found) >= ENOUGH and len(dated) >= ENOUGH:
            lines.append({"state": state, "outbreaks": len(found), "germ": sum(bool(row["germs"]) for row in found) / len(found),
                          "slow": sum(days > SLOW for days in dated) / len(dated)})
    return sorted(lines, key=lambda line: (-line["germ"], line["state"]))


def calendar_of(rows, settings, year):
    """For each month of a year, the outbreaks that started in it at each setting."""
    counts = Counter((int(row["start_date"][5:7]), row["setting"]) for row in rows if row["start_date"][:4] == str(year))
    return [[counts[month, setting] for setting in settings] for month in range(1, 13)]


def cross(rows, first, second):
    """Count outbreaks for each pair of values."""
    return Counter((row[first], row[second]) for row in rows)


def patterns():
    path = DATA / "pattern_candidates.csv"
    return read_rows(path) if path.exists() else []
