"""Check every outbreak row and list the doubtful ones for a person to look at.

    python -m pipeline.validate

Nothing is corrected or removed. data/review_queue.csv gives each doubtful row, the
reason, and a link to the report and page, so that it can be compared with the source.
A district that is not in data/districts.csv is either new or a new spelling: add it
to that file, or to pipeline/districts.py.
"""

import csv
import sys
from collections import Counter
from datetime import date

from pipeline.collect import DATA
from pipeline.districts import SEVERAL
from pipeline.extract import OUTBREAKS_PATH, read_rows

DISTRICTS_PATH = DATA / "districts.csv"
QUEUE_PATH = DATA / "review_queue.csv"
FIELDS = ("outbreak_id", "report_year", "report_week", "state", "district", "check", "detail", "source_url", "source_page")
LONG_BEFORE = 90  # Days. Nearly every outbreak is reported within 60 days of its start.
VERY_LARGE = 1000  # Cases. Real, but one misread digit would distort every total.


def check(row, districts):
    """Yield (check, detail) for each doubt about one row."""
    cases, deaths = int(row["cases"]), int(row["deaths"])
    if deaths > cases:
        yield "More deaths than cases", f"{deaths} deaths, {cases} cases"
    if cases == 0:
        yield "No cases", "0 cases"
    if cases >= VERY_LARGE:
        yield "Very large outbreak", f"{cases} cases"

    week_end = date.fromisocalendar(int(row["report_year"]), int(row["report_week"]), 7)
    if not row["start_date"]:
        yield "No start date", ""
    else:
        start = date.fromisoformat(row["start_date"])
        if row["reporting_date"] and start > date.fromisoformat(row["reporting_date"]):
            yield "Reported before it started", f"started {start}, reported {row['reporting_date']}"
        if start > week_end:
            yield "Starts after the report week", f"started {start}, week ended {week_end}"
        elif (week_end - start).days > LONG_BEFORE:
            yield "Starts long before the report", f"started {start}, week ended {week_end}"

    if row["district"] != SEVERAL and (row["state"], row["district"]) not in districts:
        known = any(state == row["state"] for state, _ in districts)
        yield ("New district name" if known else "Unknown state"), f"{row['district']}, {row['state']}"


def state_codes(rows):
    """Return {code: state}, taking the code that most of each state's outbreak IDs start with."""
    seen = {}
    for row in rows:
        seen.setdefault(row["state"], Counter())[row["outbreak_id"].split("/")[0]] += 1
    return {codes.most_common(1)[0][0]: state for state, codes in seen.items()}


def validate(rows, districts):
    """Return the review queue: one entry for each doubt about each row."""
    codes = state_codes(rows)
    times = Counter(row["outbreak_id"] for row in rows if row["follow_up"] != "True")
    queue = []
    for row in rows:
        doubts = list(check(row, districts))
        if row["follow_up"] != "True" and times[row["outbreak_id"]] > 1:
            doubts.append(("Repeated outbreak ID", f"{times[row['outbreak_id']]} rows"))
        code = row["outbreak_id"].split("/")[0]
        if codes.get(code, row["state"]) != row["state"]:
            doubts.append(("ID belongs to another state", f"{code} is {codes[code]}, the row says {row['state']}"))
        queue += [{**row, "check": name, "detail": detail} for name, detail in doubts]
    return queue


def main():
    districts = {(row["state"], row["district"]) for row in read_rows(DISTRICTS_PATH)}
    rows = read_rows(OUTBREAKS_PATH)
    queue = validate(rows, districts)
    with QUEUE_PATH.open("w", newline="", encoding="utf-8") as file:
        writer = csv.DictWriter(file, FIELDS, lineterminator="\n", extrasaction="ignore")
        writer.writeheader()
        writer.writerows(queue)
    print(f"Checked {len(rows)} rows, {len(queue)} doubts to review")
    for name, count in Counter(entry["check"] for entry in queue).most_common():
        print(f"  {name}: {count}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
