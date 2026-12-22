"""Turn the downloaded report PDFs into one clean table of outbreaks.

Run from the repository root:

    python -m pipeline.extract

Reads the PDFs listed in data/report_index.csv and updates data/outbreaks.csv.
Rows that cannot be read are listed in data/extract_issues.csv, never guessed.
Reports whose PDF is not on this computer keep the rows they already have.
"""

import csv
import re
import sys
from dataclasses import asdict, dataclass, fields
from datetime import date

import pdfplumber

from pipeline.collect import DATA, INDEX_PATH, RAW_DIR, read_index

OUTBREAKS_PATH = DATA / "outbreaks.csv"
ISSUES_PATH = DATA / "extract_issues.csv"

OUTBREAK_ID = re.compile(r"[A-Z]{2,3}/[A-Z]{2,4}/\d{4}/\d{1,2}/\d+")
DATE = re.compile(r"\d{1,2}-\d{1,2}-(?:\d{4}|\d{2})")
MIN_COLUMNS = 8  # Smaller tables on the page are fragments of single cells.
SMALL_WORDS = {"and", "of", "in", "or", "the"}

STATES = {
    name.lower(): name
    for name in (
        "Andaman and Nicobar Islands", "Andhra Pradesh", "Arunachal Pradesh", "Assam", "Bihar",
        "Chandigarh", "Chhattisgarh", "Dadra and Nagar Haveli and Daman and Diu", "Delhi", "Goa",
        "Gujarat", "Haryana", "Himachal Pradesh", "Jammu and Kashmir", "Jharkhand", "Karnataka",
        "Kerala", "Ladakh", "Lakshadweep", "Madhya Pradesh", "Maharashtra", "Manipur",
        "Meghalaya", "Mizoram", "Nagaland", "Odisha", "Puducherry", "Punjab", "Rajasthan",
        "Sikkim", "Tamil Nadu", "Telangana", "Tripura", "Uttar Pradesh", "Uttarakhand",
        "West Bengal",
    )
}


@dataclass(frozen=True)
class Outbreak:
    outbreak_id: str
    report_year: int
    report_week: int
    state: str
    district: str
    disease: str
    cases: int
    deaths: int
    start_date: str
    reporting_date: str  # Empty for late reports, which give only one date.
    status: str
    reported_late: bool
    comment: str
    source_url: str
    source_page: int


@dataclass(frozen=True)
class Issue:
    report_year: int
    report_week: int
    source_page: int
    outbreak_id: str
    problem: str


def join_lines(text):
    """Join a cell's lines, mending words that the narrow column split in two."""
    result = ""
    for line in text.split("\n"):
        line = line.strip()
        word_tail = re.fullmatch(r"[a-z]{1,3}", line) and line not in SMALL_WORDS
        result += line if word_tail or not result else f" {line}"
    return re.sub(r"\s+", " ", result).strip()


def clean_state(text):
    name = re.sub(r"^the ", "", join_lines(text).replace("&", "and").lower())
    if name not in STATES:
        raise ValueError(f"unknown state {join_lines(text)!r}")
    return STATES[name]


def clean_date(text):
    day, month, year = (int(part) for part in text.split("-"))
    return date(year + 2000 if year < 100 else year, month, day).isoformat()


def clean_count(text, name):
    if not re.fullmatch(r"\d+", text):
        raise ValueError(f"{name} is {text!r}, not a number")
    return int(text)


def build_outbreak(cells, comment_lines, late, page, source):
    """Check one row's cells and return an Outbreak, or raise ValueError."""
    expected = 9 if late else 10
    if len(cells) != expected:
        raise ValueError(f"expected {expected} filled cells, found {len(cells)}")
    dates = cells[6:-2]
    for text in dates:
        if not DATE.fullmatch(text):
            raise ValueError(f"{text!r} is not a date")
    return Outbreak(
        outbreak_id=cells[0],
        report_year=source.year,
        report_week=source.week,
        state=clean_state(cells[1]),
        district=join_lines(cells[2]),
        disease=join_lines(cells[3]),
        cases=clean_count(cells[4], "cases"),
        deaths=clean_count(cells[5], "deaths"),
        start_date=clean_date(dates[0]),
        reporting_date=clean_date(dates[1]) if len(dates) == 2 else "",
        status=join_lines(cells[-2]),
        reported_late=late,
        comment=re.sub(r"\s+", " ", " ".join(comment_lines)).strip(),
        source_url=source.url,
        source_page=page,
    )


def parse_pages(pages, source):
    """Read (page text, tables) pairs. Return (outbreaks, issues).

    A row with an outbreak ID starts a record. The rows below it hold only the
    next lines of its comment, and may continue on the following page.
    """
    records = []  # Each is (page, late, cells, comment lines).
    issues = []
    seen_in_text = {}
    late = False
    current = None
    in_header = False

    def issue(page, outbreak_id, problem):
        issues.append(Issue(source.year, source.week, page, outbreak_id, problem))

    for number, (text, tables) in enumerate(pages, start=1):
        for found in OUTBREAK_ID.findall(text):
            seen_in_text.setdefault(found, number)
        for table in tables:
            if not table or len(table[0]) < MIN_COLUMNS:
                continue
            for row in table:
                cells = [cell.strip() for cell in row if cell and cell.strip()]
                if not cells:
                    continue
                first = re.sub(r"\s", "", cells[0])
                if OUTBREAK_ID.fullmatch(first):
                    current = (number, late, [first, *cells[1:]], [cells[-1]])
                    records.append(current)
                    in_header = False
                elif first.lower().startswith("uniqueid"):
                    current, in_header = None, True
                elif "REPORTED LATE" in join_lines(cells[0]).upper():
                    late, current = True, None
                elif len(cells) == 1 and current:
                    current[3].append(cells[0])
                elif len(cells) > 1 or not in_header:  # Headings can wrap onto extra rows.
                    issue(number, "", f"unexpected row: {' | '.join(cells)[:200]}")

    outbreaks = {}
    for page, was_late, cells, comment in records:
        try:
            outbreak = build_outbreak(cells, comment, was_late, page, source)
        except ValueError as error:
            issue(page, cells[0], str(error))
            continue
        if outbreak.outbreak_id in outbreaks:
            issue(page, cells[0], "outbreak ID appears twice")
            continue
        outbreaks[outbreak.outbreak_id] = outbreak
    in_tables = {cells[0] for _, _, cells, _ in records}
    for missing in seen_in_text.keys() - in_tables:
        issue(seen_in_text[missing], missing, "ID is on the page but no table row was read")
    if not records:
        issue(0, "", "no outbreak rows found")
    return list(outbreaks.values()), sorted(issues, key=lambda i: (i.source_page, i.outbreak_id))


def read_pdf(path):
    with pdfplumber.open(path) as pdf:
        for page in pdf.pages:
            yield page.extract_text() or "", page.extract_tables()
            page.close()


def read_rows(path):
    if not path.exists():
        return []
    with path.open(newline="", encoding="utf-8") as file:
        return list(csv.DictReader(file))


def write_rows(path, row_type, rows):
    rows = sorted(rows, key=lambda r: (int(r["report_year"]), int(r["report_week"]),
                                       int(r["source_page"]), r["outbreak_id"]))
    temporary = path.with_suffix(".tmp")
    with temporary.open("w", newline="", encoding="utf-8") as file:
        writer = csv.DictWriter(file, [f.name for f in fields(row_type)], lineterminator="\n")
        writer.writeheader()
        writer.writerows(rows)
    temporary.replace(path)


def main():
    outbreaks, issues, done = [], [], set()
    for source in read_index(INDEX_PATH):
        path = RAW_DIR / source.filename
        if not path.exists():
            continue
        found, problems = parse_pages(read_pdf(path), source)
        outbreaks += [asdict(row) for row in found]
        issues += [asdict(row) for row in problems]
        done.add((source.year, source.week))
        print(f"{source.filename}: {len(found)} outbreaks, {len(problems)} issues")

    def kept(path):
        return [r for r in read_rows(path) if (int(r["report_year"]), int(r["report_week"])) not in done]

    write_rows(OUTBREAKS_PATH, Outbreak, kept(OUTBREAKS_PATH) + outbreaks)
    write_rows(ISSUES_PATH, Issue, kept(ISSUES_PATH) + issues)
    return 0


if __name__ == "__main__":
    sys.exit(main())
