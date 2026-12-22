import pytest

from pipeline import rules
from pipeline.collect import DATA
from pipeline.extract import OUTBREAKS_PATH, read_rows
from pipeline.gold import LABELS_PATH


@pytest.mark.parametrize("comment, setting", [
    ("Cases ate at a marraige function.", "Wedding"),
    ("Children of the school ate prasad at a temple.", "Religious gathering"),
    ("Cases reported from Village Rampur, Sub-District Bhandara, District Bhandara.", "Unknown"),
    ("Samples were sent to Kasturba Hospital and Zoram Medical College.", "Unknown"),
    ("Cases reported from a school hostel.", "Hostel"),
])
def test_setting(comment, setting):
    assert rules.setting(comment) == setting


@pytest.mark.parametrize("comment, source", [
    ("2 water samples were collected and sent to DPHL. Both samples found unfit for potable purpose.", "Water"),
    ("2 water samples were collected. Both were found fit for potable purpose.", "Not stated"),
    ("Water samples were negative for any fecal contamination.", "Not stated"),
    ("Cases fell ill after having dinner. Pipeline leakages were repaired.", "Food and water"),
    ("Community was given health education on contaminated water and food hygiene.", "Not stated"),
    ("4 stool samples were positive for E.coli. Water was potable.", "Not stated"),
    ("History of dog bite two months ago.", "Other"),
])
def test_source(comment, source):
    assert rules.source(comment) == source


@pytest.mark.parametrize("comment, result", [
    ("3 stool samples were sent. All were negative on culture.", "No"),
    ("Stool sample showed growth of staphylococcus on culture.", "Yes"),
    ("One water sample was positive for Coliform.", "Not stated"),
    ("22 water samples were unfit while 15 stool samples showed growth of Vibrio Cholera.", "Yes"),
    ("5 blood samples were collected and sent to AIIMS.", "Not stated"),
])
def test_lab_confirmed(comment, result):
    assert rules.lab_confirmed(comment) == result


@pytest.mark.parametrize("path", [LABELS_PATH, DATA / "gold_extra_labels.csv"])
def test_rules_stay_as_good_as_when_written(path):
    comments = {row["outbreak_id"]: row["comment"] for row in read_rows(OUTBREAKS_PATH) if row["follow_up"] != "True"}
    labels = read_rows(path)
    for name in ("setting", "source", "lab_confirmed"):
        right = sum(rules.label(comments[row["outbreak_id"]])[name] == row[name] for row in labels)
        assert right / len(labels) >= 0.95
