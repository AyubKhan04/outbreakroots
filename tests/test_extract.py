import csv

import pytest

from pipeline import extract as e
from pipeline.collect import Report

SOURCE = Report(2025, 10, "https://example.com/report.pdf")
HEADER = ["Unique ID.", "Name of\nState/UT", "Name of\nDistrict", "Disease", "No. of\nCases",
          "No. of\nDeaths", "Date of Start", "Date of\nReporting", "Current\nStatus", "Comments", "", None]
ROW = ["TN/TVM/2025/10/25", "Tamil Nadu", "Tiruvannamal\nai", "Acute\nDiarrheal\nDisease", "12", "1",
       "28-02-2025", "03-03-25", "Under\nControl", "", "Cases reported from", None]
LATE_ROW = ["MP/ANP/2025/10/26", "Madhya\nPradesh", "Anuppur", "Food\nPoisoning", "40", "0",
            "26-02-2025", "Under\nSurveillance", "", "Cases from a university.", "", ""]


def line(text):
    return [""] * 10 + [text, None]


def page(*rows):
    text = "\n".join(row[0] for row in rows if row[0])
    return text, [list(rows)]


def test_comment_continues_across_rows_and_pages():
    pages = [page(HEADER, ROW, line("a hostel.")), page(line("Samples were sent."))]
    [outbreak], issues = e.parse_pages(pages, SOURCE)
    assert issues == []
    assert outbreak.comment == "Cases reported from a hostel. Samples were sent."
    assert (outbreak.district, outbreak.disease) == ("Tiruvannamalai", "Acute Diarrheal Disease")
    assert (outbreak.cases, outbreak.deaths) == (12, 1)
    assert (outbreak.start_date, outbreak.reporting_date) == ("2025-02-28", "2025-03-03")
    assert (outbreak.source_page, outbreak.source_url) == (1, SOURCE.url)


def test_late_reports_have_one_date():
    title = line("")
    title[1] = "DISEASE OUTBREAKS OF PREVIOUS WEEKS REPORTED LATE"
    pages = [page(HEADER, ROW), page(title, HEADER, line("Outbreak"), LATE_ROW)]
    outbreaks, issues = e.parse_pages(pages, SOURCE)
    assert issues == []
    assert [(o.reported_late, o.reporting_date) for o in outbreaks] == [(False, "2025-03-03"), (True, "")]
    assert outbreaks[0].comment == "Cases reported from"


@pytest.mark.parametrize("column, value, problem", [
    (4, "", "expected 10 filled cells"),
    (4, "1O", "not a number"),
    (6, "31-02-2025", "day"),
    (6, "soon", "not a date"),
    (1, "Atlantis", "unknown state"),
])
def test_unreadable_rows_become_issues(column, value, problem):
    row = [value if i == column else cell for i, cell in enumerate(ROW)]
    outbreaks, issues = e.parse_pages([page(HEADER, row)], SOURCE)
    assert outbreaks == []
    assert len(issues) == 1 and problem in issues[0].problem


def test_id_on_page_without_a_table_row_is_an_issue():
    text, tables = page(HEADER, ROW)
    _, issues = e.parse_pages([(text + "\nKL/PLK/2025/10/99", tables)], SOURCE)
    assert [i.outbreak_id for i in issues] == ["KL/PLK/2025/10/99"]


def test_repeated_id_and_empty_report_are_issues():
    outbreaks, issues = e.parse_pages([page(HEADER, ROW, ROW)], SOURCE)
    assert len(outbreaks) == 1 and len(issues) == 1
    assert e.parse_pages([("", [])], SOURCE)[1]


@pytest.mark.parametrize("text, expected", [
    ("Ramanathapura\nm", "Ramanathapuram"),
    ("Fever with\nrash", "Fever with rash"),
    ("Jammu\nand\nKashmir", "Jammu and Kashmir"),
])
def test_join_lines(text, expected):
    assert e.join_lines(text) == expected


def test_saved_dataset_is_consistent():
    with e.OUTBREAKS_PATH.open(encoding="utf-8") as file:
        rows = list(csv.DictReader(file))
    assert rows
    ids = [(r["report_year"], r["report_week"], r["outbreak_id"]) for r in rows]
    assert len(ids) == len(set(ids))
    assert all(int(r["deaths"]) <= int(r["cases"]) for r in rows)
    assert all(r["source_url"] and int(r["source_page"]) > 0 for r in rows)
