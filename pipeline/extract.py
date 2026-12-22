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
from concurrent.futures import ProcessPoolExecutor
from dataclasses import asdict, dataclass, fields
from datetime import date

import pdfplumber

from pipeline.districts import tidy
from pipeline.collect import DATA, INDEX_PATH, RAW_DIR, read_index

OUTBREAKS_PATH = DATA / "outbreaks.csv"
ISSUES_PATH = DATA / "extract_issues.csv"

OUTBREAK_ID = re.compile(r"[A-Z]{1,3}/[A-Z]{2,8}/?20\d{2}/\d{1,2}/\d+")
DATE = re.compile(r"(\d{1,2})[-/.](\d{1,2})[-/.](\d{4}|\d{2})\.?")  # Day comes first.
MIN_TABLE_WIDTH = 0.6  # Share of the page. Narrower tables are parts of a cell.
MIN_ROW_LINE = 0.95  # Share of the table's width a line must cross to divide rows.
MIN_COLUMN_LINE = 0.8  # Share of its height. Section titles interrupt these lines.
MIN_COLUMN_WIDTH = 12
MIN_COLUMNS = 8  # Notes on the page, such as the COVID-19 status, have fewer.
SMALL_WORDS = {"and", "of", "in", "or", "the", "with", "due", "to"}

# Spellings used in the reports for the same disease, in lower case.
DISEASE_ALIASES = {
    "acute diarrhea disease": "Acute Diarrheal Disease",
    "acute diarrheal diseases": "Acute Diarrheal Disease",
    "acute diarrhoeal disease": "Acute Diarrheal Disease",
    "acute gastroenteriti": "Acute Gastroenteritis",
    "acute hepatitis a": "Hepatitis A",
    "acute hepatitis b": "Hepatitis B",
    "acute hepatitis e": "Hepatitis E",
    "acute hepatitis-a": "Hepatitis A",
    "hepatitis-a": "Hepatitis A",
    "hepatitis a&e": "Hepatitis A & E",
    "hepatitis a/e": "Hepatitis A & E",
    "animal bite - dog bite": "Dog Bite",
    "animal bite dog bite": "Dog Bite",
    "cchf": "Crimean-Congo Hemorrhagic Fever",
    "crimean congo hemorrhagic fever": "Crimean-Congo Hemorrhagic Fever",
    "crimean- congo hemorrhagic fever": "Crimean-Congo Hemorrhagic Fever",
    "chicken pox": "Chickenpox",
    "chikungunya & dengue": "Dengue & Chikungunya",
    "dengue and chikungunya": "Dengue & Chikungunya",
    "choelra": "Cholera",
    "dysentry": "Dysentery",
    "enteric fever": "Typhoid",
    "food poisioning": "Food Poisoning",
    "human rabies": "Rabies",
    "measles and rubella": "Measles & Rubella",
    "monkey pox": "Mpox",
    "west nile": "West Nile Fever",
    "zika virus": "Zika Virus Disease",
}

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


STATES |= {
    alias: "Dadra and Nagar Haveli and Daman and Diu"
    for alias in ("dadra and nagar haveli", "daman and diu", "dandn haveli")
}


@dataclass(frozen=True)
class Outbreak:
    outbreak_id: str
    report_year: int
    report_week: int
    state: str
    district: str
    district_as_printed: str
    disease: str
    disease_as_printed: str
    cases: int
    deaths: int
    start_date: str
    reporting_date: str  # Empty for late reports and follow-ups, which give only one date.
    status: str
    reported_late: bool
    follow_up: bool  # An update to an outbreak in an earlier report. Do not count it again.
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
        first_word = line.split(" ")[0]
        word_tail = re.fullmatch(r"[a-z]{1,3}", first_word) and first_word not in SMALL_WORDS
        result += line if word_tail or not result else f" {line}"
    return re.sub(r"\s+", " ", result).strip()


def clean_state(text):
    name = re.sub(r"^the ", "", join_lines(text).replace("&", "and").lower())
    if name not in STATES:
        raise ValueError(f"unknown state {join_lines(text)!r}")
    return STATES[name]


def clean_disease(text):
    name = join_lines(text).rstrip(".")
    if name.lower() in DISEASE_ALIASES:
        return DISEASE_ALIASES[name.lower()]
    # Reports mix "Fever with rash" and "Fever with Rash". Keep short forms such as HMPV.
    words = name.split(" ")
    return " ".join(w.capitalize() if re.fullmatch(r"[a-z]+", w) and w not in SMALL_WORDS else w for w in words)


def clean_status(text):
    status = join_lines(text)
    known = {"undercontrol": "Under Control", "undercontorl": "Under Control",
             "undersurveillance": "Under Surveillance"}
    return known.get(status.replace(" ", "").lower(), status)


def clean_date(text):
    match = DATE.fullmatch(text)
    if match is None:
        raise ValueError(f"{text!r} is not a date")
    day, month, year = (int(part) for part in match.groups())
    return date(year + 2000 if year < 100 else year, month, day).isoformat()


def clean_count(text, name):
    if not re.fullmatch(r"\d+", text):
        raise ValueError(f"{name} is {text!r}, not a number")
    return int(text)


def build_outbreak(cells, section, page, source):
    """Check one row's cells and return an Outbreak, or raise ValueError."""
    expected = 10 if section == "current" else 9
    if len(cells) != expected:
        raise ValueError(f"expected {expected} columns, found {len(cells)}")
    if "" in cells:
        raise ValueError(f"column {cells.index('') + 1} is empty")
    state, district = clean_state(cells[1]), join_lines(cells[2])
    return Outbreak(
        outbreak_id=cells[0],
        report_year=source.year,
        report_week=source.week,
        state=state,
        district=tidy(state, district),
        district_as_printed=district,
        disease=clean_disease(cells[3]),
        disease_as_printed=join_lines(cells[3]),
        cases=clean_count(cells[4], "cases"),
        deaths=clean_count(cells[5], "deaths"),
        start_date=clean_date(cells[6]),
        reporting_date=clean_date(cells[7]) if section == "current" else "",
        status=clean_status(cells[-2]),
        reported_late=section == "late",
        follow_up=section == "follow_up",
        comment=re.sub(r"\s+", " ", cells[-1]).strip(),
        source_url=source.url,
        source_page=page,
    )


def parse_pages(pages, source):
    """Read (page text, tables) pairs. Return (outbreaks, issues).

    A row with an outbreak ID starts a record. A row without one, at the top of
    the next page, is the rest of the record that the page break cut in two.
    """
    records = []  # Each is (page, section, cells).
    issues = []
    seen_in_text = {}
    section = "current"
    current = None

    def issue(page, outbreak_id, problem):
        issues.append(Issue(source.year, source.week, page, outbreak_id, problem))

    for number, (text, tables) in enumerate(pages, start=1):
        for found in OUTBREAK_ID.findall(text):
            seen_in_text.setdefault(found, number)
        for table in tables:
            for position, row in enumerate(table):
                cells = [(cell or "").strip() for cell in row]
                if not any(cells):
                    continue
                first = re.sub(r"\s", "", cells[0])
                if len(cells) > 1 and OUTBREAK_ID.fullmatch(re.sub(r"\s", "", cells[1])):
                    cells = cells[1:]  # Some reports add a serial number column.
                    first = re.sub(r"\s", "", cells[0])
                if OUTBREAK_ID.fullmatch(first):
                    current = [first, *cells[1:]]
                    records.append((number, section, current))
                elif "OFPREVIOUSWEEK" in (title := re.sub(r"\s", "", "".join(cells)).upper()):
                    section, current = "follow_up" if "FOLLOW" in title else "late", None
                elif len(cells) < MIN_COLUMNS:
                    continue
                elif any(re.sub(r"\s", "", cell).lower().startswith("uniqueid") for cell in cells[:2]):
                    current = None
                elif current and position == 0 and not first and len(cells) >= len(current):
                    rest = cells[len(cells) - len(current):]
                    current[:] = [f"{a}\n{b}".strip() for a, b in zip(current, rest)]
                elif records or OUTBREAK_ID.search(text):
                    issue(number, "", f"unexpected row: {join_lines(' | '.join(filter(None, cells)))[:200]}")

    outbreaks = {}
    for page, part, cells in records:
        try:
            outbreak = build_outbreak(cells, part, page, source)
        except ValueError as error:
            issue(page, cells[0], str(error))
            continue
        if outbreak.outbreak_id in outbreaks:
            issue(page, cells[0], "outbreak ID appears twice")
            continue
        outbreaks[outbreak.outbreak_id] = outbreak
    in_tables = {cells[0] for _, _, cells in records}
    for missing in seen_in_text.keys() - in_tables:
        if not any(read.startswith(missing) for read in in_tables):  # The ID may wrap.
            issue(seen_in_text[missing], missing, "ID is on the page but no table row was read")
    if not seen_in_text and not records:
        # Older reports have no outbreak IDs, so none of their rows can be read yet.
        issues = [Issue(source.year, source.week, 0, "", "no outbreak IDs in this report")]
    return list(outbreaks.values()), sorted(issues, key=lambda i: (i.source_page, i.outbreak_id))


def dividing_lines(edges, position, start, end, min_length):
    """Return positions of lines that are long enough to divide the table.

    Cell shading also draws short lines around each line of text. Those cross
    only some of the columns, so they are left out.
    """
    groups = []
    for edge in sorted(edges, key=lambda e: e[position]):
        if groups and edge[position] - groups[-1][-1][position] <= 1.5:
            groups[-1].append(edge)
        else:
            groups.append([edge])
    lines = []
    for group in groups:
        covered, reached = 0, float("-inf")
        for edge in sorted(group, key=lambda e: e[start]):
            covered += max(0, edge[end] - max(edge[start], reached))
            reached = max(reached, edge[end])
        if covered >= min_length:
            lines.append(sum(edge[position] for edge in group) / len(group))
    return lines


def read_table(page, bbox):
    """Return a table's rows, using only the lines that divide whole rows and columns."""
    left, top, right, bottom = bbox
    edges = [
        e for e in page.edges
        if e["x0"] >= left - 2 and e["x1"] <= right + 2 and e["top"] >= top - 2 and e["bottom"] <= bottom + 2
    ]
    rows = dividing_lines([e for e in edges if e["orientation"] == "h"], "top", "x0", "x1", MIN_ROW_LINE * (right - left))
    columns = dividing_lines([e for e in edges if e["orientation"] == "v"], "x0", "top", "bottom", MIN_COLUMN_LINE * (bottom - top))
    if len(rows) < 2 or len(columns) < 2:
        return []
    if right - columns[-1] > MIN_COLUMN_WIDTH:
        columns.append(right)
    table = page.extract_table({
        "vertical_strategy": "explicit",
        "horizontal_strategy": "explicit",
        "explicit_vertical_lines": columns,
        "explicit_horizontal_lines": rows,
    }) or []
    wide = [b - a >= MIN_COLUMN_WIDTH for a, b in zip(columns, columns[1:])]
    return [[cell for cell, keep in zip(row, wide) if keep] for row in table]


def read_pdf(path):
    with pdfplumber.open(path) as pdf:
        for page in pdf.pages:
            boxes = [table.bbox for table in page.find_tables()]
            wide = [box for box in boxes if box[2] - box[0] >= MIN_TABLE_WIDTH * page.width]
            yield page.extract_text() or "", [read_table(page, box) for box in wide]
            page.close()


def extract_report(source):
    return parse_pages(read_pdf(RAW_DIR / source.filename), source)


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
    sources = [s for s in read_index(INDEX_PATH) if (RAW_DIR / s.filename).exists()]
    with ProcessPoolExecutor() as pool:
        results = list(pool.map(extract_report, sources))
    for source, (found, problems) in zip(sources, results):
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
