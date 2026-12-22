"""Check every number in the weekly and monthly reports against the dataset.

    python -m agents.reviewer

The numbers are worked out again here with SQL, separately from analysis/stats.py,
so a mistake there does not hide itself. A line that holds a number but is not
understood counts as a problem, so nothing goes unchecked.
"""

import re
import sys
from datetime import date

import duckdb

from pipeline.collect import DATA
from pipeline.extract import OUTBREAKS_PATH
from pipeline.facts import FACTS_PATH
from pipeline.settle import SETTLED_PATH
from pipeline.validate import QUEUE_PATH

REPORTS = DATA.parent / "reports"
SAMPLE = r"(\d[\d,]*)"
TOTALS = "count(*), sum(cases), sum(deaths)"


def number(text):
    return int(text.replace(",", ""))


def connect(outbreaks=OUTBREAKS_PATH, facts=FACTS_PATH, queue=QUEUE_PATH, labels=SETTLED_PATH):
    """Load the data files into a private in-memory database."""
    database = duckdb.connect()
    for name, path in (("rows", outbreaks), ("facts", facts), ("queue", queue), ("labels", labels)):
        database.execute(f"create table {name} as select * from read_csv(?, header = true, all_varchar = true)", [str(path)])
    database.execute("""
        create table outbreaks as
        select r.* replace (r.cases::int as cases, r.deaths::int as deaths, r.report_year::int as report_year, r.report_week::int as report_week),
               l.setting, l.source, f.pathogens, f.patient_samples = 'True' as tested,
               strptime(r.report_year || '-W' || lpad(r.report_week, 2, '0') || '-4', '%G-W%V-%u')::date as thursday,
               date_diff('day', try_cast(r.start_date as date), try_cast(r.reporting_date as date)) as days,
               exists (select 1 from queue q where (q.outbreak_id, q.report_year, q.report_week) = (r.outbreak_id, r.report_year, r.report_week)) as doubtful
        from rows r join facts f using (outbreak_id, report_year, report_week)
        join labels l using (outbreak_id, report_year, report_week)
        where r.follow_up <> 'True'""")
    return database


class Review:
    """Checks one report. Problems are collected as sentences."""

    def __init__(self, database, name, text):
        self.database, self.name, self.text, self.problems = database, name, text, []
        first, second = map(int, re.findall(r"\d+", name))
        self.weekly = "W" in name
        self.year, self.part = first, second
        self.where = (f"report_year = {first} and report_week = {second}" if self.weekly
                      else f"year(thursday) = {first} and month(thursday) = {second}")

    def one(self, columns, extra="true", values=()):
        return self.database.execute(f"select {columns} from outbreaks where {self.where} and {extra}", list(values)).fetchone()

    def expect(self, what, printed, actual):
        printed, actual = [tuple(int(n or 0) for n in numbers) for numbers in (printed, actual)]
        if printed != actual:
            self.problems.append(f"{self.name}: {what} says {printed}, the data says {actual}")

    def run(self):
        section = heading = None
        named = []
        for line in self.text.splitlines():
            if line.startswith("## "):
                section, named = line[3:], []
            elif line.startswith("|"):
                cells = [cell.strip() for cell in line.strip("|").split("|")]
                if set(line) <= set("|-: "):
                    continue
                if cells[0] in ("Disease", "State or territory", "Setting", "Outbreak"):
                    heading = cells[0]
                elif heading == "Outbreak":
                    self.outbreak(cells)
                else:
                    self.total({"Disease": "disease", "Setting": "setting"}.get(heading, "state"), cells, named)
            elif re.search(r"\d", line) and not self.sentence(line):
                self.problems.append(f"{self.name}: cannot check {line!r}")
        return self.problems

    def total(self, column, cells, named):
        printed = [number(cell) for cell in cells[1:]]
        if more := re.fullmatch(r"(\d+) more", cells[0]):
            marks = ", ".join("?" * len(named))
            self.expect(f"the rest by {column}", [int(more[1]), *printed],
                        self.one(f"count(distinct {column}), {TOTALS}", f"{column} not in ({marks})", named))
        else:
            named.append(cells[0])
            self.expect(cells[0], printed, self.one(TOTALS, f"{column} = ?", [cells[0]]))

    def outbreak(self, cells):
        found = re.fullmatch(r"\[(.+)\]\((.+)\) \(page (\d+)\)", cells[0])
        row = found and self.one(f"count(*), sum(cases), sum(deaths), min(source_page::int)",
                                 "outbreak_id = ? and source_url = ? and district || ', ' || state = ? and disease = ?",
                                 [found[1], found[2], cells[1], cells[2]])
        if not row or row[0] != 1:
            self.problems.append(f"{self.name}: {cells[0]} does not match one outbreak")
        else:
            self.expect(found[1], [number(cells[3]), number(cells[4]), int(found[3])], row[1:])

    def sentence(self, line):
        """Check a line of text. Return False if it is of no known kind."""
        if line.startswith("# "):
            return True
        if found := re.match(rf"\*\*{SAMPLE} outbreaks?\*\* in {SAMPLE} stat.*?, with {SAMPLE} cases? and {SAMPLE} deaths?\.(.*)$", line):
            self.expect("the headline", [number(n) for n in found.groups()[:4]],
                        self.one("count(*), count(distinct state), sum(cases), sum(deaths)"))
            return self.comparison(number(found[1]), found[5])
        if line.startswith("Covers "):
            printed = [int(n) for n in re.findall(r"\d+", line)]
            weeks = [week for (week,) in self.database.execute(
                f"select distinct report_week from outbreaks where {self.where} order by 1").fetchall()]
            every = [day.isocalendar().week for day in map(date.fromordinal, range(date(self.year, self.part, 1).toordinal(),
                     (date(self.year + self.part // 12, self.part % 12 + 1, 1)).toordinal())) if day.isoweekday() == 4]
            self.expect("the weeks covered", printed, [len(weeks), *weeks, *(week for week in every if week not in weeks)])
            return True
        checks = (
            (rf"- Samples from patients are mentioned in {SAMPLE} of {SAMPLE} outbreaks?, and a germ was found in {SAMPLE}\.",
             "count(*) filter (tested), count(*), count(*) filter (pathogens is not null)"),
            (rf"- {SAMPLE} of {SAMPLE} outbreaks? with usable dates took more than 7 days to be reported\.",
             "count(*) filter (days between 8 and 90), count(*) filter (days between 0 and 90)"),
            (rf"The comment names a setting for {SAMPLE} of {SAMPLE} outbreaks?\.", "count(*) filter (setting <> 'Unknown'), count(*)"),
            (rf"Water is a suspected source in {SAMPLE} of {SAMPLE} outbreaks?, and food in {SAMPLE}\.",
             "count(*) filter (source in ('Water', 'Food and water')), count(*), count(*) filter (source in ('Food', 'Food and water'))"),
            (rf"- {SAMPLE} outbreaks? started in an earlier week but .*", "count(*) filter (reported_late = 'True')"),
            (rf"- {SAMPLE} outbreaks? may hold a mistake and .*", "count(*) filter (doubtful)"),
        )
        for pattern, columns in checks:
            if found := re.fullmatch(pattern, line):
                self.expect(f"{line[:40]!r}", [number(n) for n in found.groups()], self.one(columns))
                return True
        if line.startswith("- Germs found: "):
            printed = {name: int(times) for name, times in re.findall(r"([^,:]+) \((\d+)\)", line.split(": ", 1)[1])}
            actual = dict(self.database.execute(
                f"select germ, count(*) from (select unnest(string_split(pathogens, '; ')) as germ from outbreaks "
                f"where {self.where} and pathogens is not null) group by germ").fetchall())
            if {name.strip(): times for name, times in printed.items()} != actual:
                self.problems.append(f"{self.name}: the germs found do not match the data")
            return True
        return False

    def comparison(self, printed, text):
        """Check 'more than the average of 48 in the 4 reports before'."""
        counts = [times for (times,) in self.database.execute(
            f"select count(*) from outbreaks where thursday between (select min(thursday) - 28 from outbreaks where {self.where}) "
            f"and (select min(thursday) - 7 from outbreaks where {self.where}) group by thursday").fetchall()]
        average = sum(counts) / 4 if self.weekly and len(counts) == 4 else None
        if not text:
            if average is not None:
                self.problems.append(f"{self.name}: the comparison with earlier reports is missing")
        elif average is None:
            self.problems.append(f"{self.name}: compares with earlier reports that are missing")
        elif "about the same" in text:
            self.expect("the usual number", [printed], [round(average)])
        else:
            self.expect("the average before", [number(re.search(r"average of (\d+)", text)[1])], [round(average)])
            if ("more than" in text) != (printed > average):
                self.problems.append(f"{self.name}: more and fewer are swapped")
        return True


def review(database, folder=REPORTS):
    """Return the problems in every weekly and monthly report."""
    problems = []
    for path in sorted([*(folder / "weekly").glob("*.md"), *(folder / "monthly").glob("*.md")]):
        problems += Review(database, path.stem, path.read_text(encoding="utf-8")).run()
    return problems


def main():
    problems = review(connect())
    for problem in problems:
        print(problem, file=sys.stderr)
    print(f"Reviewed the reports: {len(problems)} problems")
    return 1 if problems else 0


if __name__ == "__main__":
    sys.exit(main())
