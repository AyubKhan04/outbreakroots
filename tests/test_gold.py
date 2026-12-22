import csv

import pytest
from openpyxl import load_workbook

from pipeline import gold as g
from pipeline.extract import OUTBREAKS_PATH, read_rows
from pipeline.labels import SETTINGS


def comment(number, text="Cases were reported from a village."):
    return {"number": number, "outbreak_id": f"ID{number}", "comment": text, "disease": "Cholera", "state": "Goa"}


@pytest.mark.parametrize("text, group", [
    ("after a marriage ceremony", "wedding"),
    ("water was found satisfactory", "no keyword"),
    ("sent to Zoram Medical College", "no keyword"),
    ("students of a college", "college"),
    ("health workers visited", "no keyword"),
])
def test_group_of(text, group):
    assert g.group_of(text) == group


def test_sample_is_repeatable_and_has_no_repeats():
    outbreaks = read_rows(OUTBREAKS_PATH)
    first = g.choose(outbreaks)
    assert first == g.choose(outbreaks)
    assert len(first) == len({row["comment"] for row in first}) == 200


def test_saved_sample_matches_the_dataset():
    known = {(r["outbreak_id"], r["report_year"], r["report_week"]) for r in read_rows(OUTBREAKS_PATH)}
    with g.SAMPLE_PATH.open(encoding="utf-8") as file:
        sample = list(csv.DictReader(file))
    assert len(sample) == 200
    assert all((r["outbreak_id"], r["report_year"], r["report_week"]) in known for r in sample)


def test_filled_sheet_is_read_back(tmp_path):
    path = tmp_path / "sheet.xlsx"
    sample = [comment(n) for n in range(1, 5)]
    g.write_sheet(sample, path)
    book = load_workbook(path)
    sheet = book[g.SHEET]
    for row, values in ((4, ("Wedding", "Food", "dal", "No")), (5, ("Party", "Food", "", "No")), (6, ("Jail", None, None, None))):
        for column, value in enumerate(values, start=3):
            sheet.cell(row, column, value)
    book.save(path)
    labels, problems = g.read_sheet(path, sample)
    assert labels == [{"outbreak_id": "ID1", "setting": "Wedding", "source": "Food", "source_detail": "dal",
                       "lab_confirmed": "No", "notes": ""}]
    assert [p.split(":")[0] for p in problems] == ["Row 2", "Row 3"]


def test_guide_explains_every_setting():
    assert set(SETTINGS) <= {name for name, _ in g.GUIDE}


def test_every_test_comment_has_a_label():
    labels = read_rows(g.LABELS_PATH)
    assert [row["outbreak_id"] for row in labels] == [row["outbreak_id"] for row in read_rows(g.SAMPLE_PATH)]
    for row in labels:
        assert row["setting"] in SETTINGS and row["source"] in g.SOURCES and row["lab_confirmed"] in g.LAB_CONFIRMED


def test_the_check_sheet_shows_no_answers(tmp_path):
    path = tmp_path / "check.xlsx"
    g.main(["--check", str(path)])
    rows = list(load_workbook(path)[g.SHEET].iter_rows(min_row=g.FIRST_ROW, values_only=True))
    assert len(rows) == g.CHECKED
    assert all(value is None for row in rows for value in row[2:7])


def test_compare_counts_agreement():
    claude = [{"outbreak_id": "ID1", "setting": "Jail", "source": "Food", "lab_confirmed": "No"}]
    person = [{**claude[0], "source": "Water"}]
    assert g.compare(person, claude) == [
        "setting: 1 of 1 agree", "source: 0 of 1 agree", "lab_confirmed: 1 of 1 agree",
        "ID1 source: person 'Water', Claude 'Food'"]
