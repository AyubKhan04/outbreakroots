import csv

import pytest

from pipeline import extract as e
from pipeline.collect import Report

SOURCE = Report(2025, 10, "https://example.com/report.pdf")
HEADER = ["Unique ID.", "Name of\nState/UT", "Name of\nDistrict", "Disease", "No. of\nCases",
          "No. of\nDeaths", "Date of Start", "Date of\nReporting", "Current\nStatus", "Comments"]
ROW = ["TN/TVM/2025/10/\n25", "Tamil Nadu", "Tiruvannamal\nai", "Acute\nDiarrhoeal\nDisease", "12", "1",
       "28-02-2025", "03/03/25", "Under\ncontrol", "Cases reported from\na hostel."]
LATE_ROW = ["MP/ANP/2025/10/26", "Madhya\nPradesh", "Anuppur", "Food\nPoisoning", "40", "0",
            "26-02-2025", "Under\nSurveillance", "Cases from a university."]


def page(*rows):
    return "\n".join(row[0] for row in rows if row[0]), [list(rows)]


def test_row_is_cleaned():
    [outbreak], issues = e.parse_pages([page(HEADER, ROW)], SOURCE)
    assert issues == []
    assert outbreak == e.Outbreak(
        outbreak_id="TN/TVM/2025/10/25", report_year=2025, report_week=10, state="Tamil Nadu",
        district="Tiruvannamalai", district_as_printed="Tiruvannamalai", disease="Acute Diarrheal Disease",
        disease_as_printed="Acute Diarrhoeal Disease", cases=12, deaths=1, start_date="2025-02-28",
        reporting_date="2025-03-03", status="Under Control", reported_late=False, follow_up=False,
        comment="Cases reported from a hostel.", source_url=SOURCE.url, source_page=1,
    )


def test_row_cut_by_a_page_break_is_joined():
    rest = ["", "", "", "", "", "", "", "", "", "Samples were sent."]
    [outbreak], issues = e.parse_pages([page(HEADER, ROW), page(rest)], SOURCE)
    assert issues == []
    assert outbreak.comment == "Cases reported from a hostel. Samples were sent."


def test_row_without_an_id_inside_a_page_is_an_issue():
    stray = ["", "", "", "", "", "", "", "", "", "Part of some comment."]
    [outbreak], issues = e.parse_pages([page(HEADER, ROW, stray)], SOURCE)
    assert outbreak.comment == "Cases reported from a hostel."
    assert "unexpected row" in issues[0].problem


def test_late_and_follow_up_sections():
    late_title = ["DISEASE O", "UTBREAKS", "OF P", "REVI", "OUS WEE", "KS REPO", "RTED LATE", "", ""]
    follow_title = ["FOLLOW UP DISEASE OUTBREAKS OF PREVIOUS WEEKS"] + [""] * 8
    follow_row = ["GJ/BKT/2025/08/9", "Gujarat", *LATE_ROW[2:]]
    pages = [page(HEADER, ROW), page(late_title, HEADER, LATE_ROW), page(follow_title, HEADER, follow_row)]
    outbreaks, issues = e.parse_pages(pages, SOURCE)
    assert issues == []
    assert [(o.reported_late, o.follow_up) for o in outbreaks] == [(False, False), (True, False), (False, True)]
    assert [o.reporting_date for o in outbreaks] == ["2025-03-03", "", ""]


def test_serial_number_column_and_notes_are_skipped():
    note = ["COVID-19 STATUS"]
    outbreaks, issues = e.parse_pages([page(["1.", *ROW], note)], SOURCE)
    assert len(outbreaks) == 1 and issues == []


@pytest.mark.parametrize("column, value, problem", [
    (4, "", "column 5 is empty"),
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


def test_repeated_id_and_report_without_ids_are_issues():
    outbreaks, issues = e.parse_pages([page(HEADER, ROW, ROW)], SOURCE)
    assert len(outbreaks) == 1 and len(issues) == 1
    assert [i.problem for i in e.parse_pages([("", [])], SOURCE)[1]] == ["no outbreak IDs in this report"]


@pytest.mark.parametrize("text, expected", [
    ("Ramanathapura\nm", "Ramanathapuram"),
    ("Gastroenterit\nis (Norovirus)", "Gastroenteritis (Norovirus)"),
    ("Fever with\nrash", "Fever with rash"),
    ("Jammu\nand Kashmir", "Jammu and Kashmir"),
])
def test_join_lines(text, expected):
    assert e.join_lines(text) == expected


@pytest.mark.parametrize("text, expected", [
    ("Fever with rash", "Fever with Rash"),
    ("Monkey pox", "Mpox"),
    ("HMPV", "HMPV"),
    ("Leishmaniasis (Kala-Azar)", "Leishmaniasis (Kala-Azar)"),
])
def test_clean_disease(text, expected):
    assert e.clean_disease(text) == expected


def test_only_lines_across_the_table_divide_it():
    def edge(top, x0, x1):
        return {"top": top, "x0": x0, "x1": x1}

    edges = [edge(10, 0, 60), edge(10.5, 60, 100), edge(20, 40, 60), edge(25, 0, 89), edge(30, 0, 100)]
    assert e.dividing_lines(edges, "top", "x0", "x1", 95) == [10.25, 30]


def test_saved_dataset_is_consistent():
    with e.OUTBREAKS_PATH.open(encoding="utf-8") as file:
        rows = list(csv.DictReader(file))
    assert rows
    new = [r["outbreak_id"] for r in rows if r["follow_up"] == "False"]
    assert len(new) == len(set(new))
    assert all(int(r["deaths"]) <= int(r["cases"]) for r in rows)
    assert all(r["source_url"] and int(r["source_page"]) > 0 for r in rows)
