import pytest

from pipeline import validate as v
from pipeline.districts import tidy
from pipeline.extract import OUTBREAKS_PATH, read_rows

DISTRICTS = {("Goa", "North Goa"), ("Kerala", "Kollam")}


def row(**changes):
    return {"outbreak_id": "GA/NGO/2024/10/1", "report_year": "2024", "report_week": "10", "state": "Goa",
            "district": "North Goa", "cases": "12", "deaths": "0", "start_date": "2024-03-01",
            "reporting_date": "2024-03-04", "follow_up": "False", **changes}


def test_a_sound_row_raises_no_doubt():
    assert v.validate([row()], DISTRICTS) == []


@pytest.mark.parametrize("changes, name", [
    ({"deaths": "13"}, "More deaths than cases"),
    ({"cases": "0"}, "No cases"),
    ({"cases": "1000"}, "Very large outbreak"),
    ({"start_date": ""}, "No start date"),
    ({"start_date": "2024-03-05"}, "Reported before it started"),
    ({"start_date": "2024-03-11", "reporting_date": ""}, "Starts after the report week"),
    ({"start_date": "2023-12-01"}, "Starts long before the report"),
    ({"district": "Norht Goa"}, "New district name"),
    ({"state": "Atlantis"}, "Unknown state"),
])
def test_each_doubt(changes, name):
    assert [entry["check"] for entry in v.validate([row(**changes)], DISTRICTS)] == [name]


def test_repeated_ids_count_only_without_follow_ups():
    assert v.validate([row(), row(follow_up="True")], DISTRICTS) == []
    assert [entry["check"] for entry in v.validate([row(), row()], DISTRICTS)] == ["Repeated outbreak ID"] * 2


def test_an_id_from_another_state():
    kerala = {"state": "Kerala", "district": "Kollam"}
    rows = [row(), row(outbreak_id="KL/1", **kerala), row(outbreak_id="KL/2", **kerala), row(outbreak_id="GA/3", **kerala)]
    assert [(entry["outbreak_id"], entry["check"]) for entry in v.validate(rows, DISTRICTS)] == [
        ("GA/3", "ID belongs to another state")]


@pytest.mark.parametrize("state, printed, name", [
    ("Kerala", "Thiruvananth apuram", "Thiruvananthapuram"),
    ("Karnataka", "Tumkur", "Tumakuru"),
    ("Kerala", "Tumkur", "Tumkur"),
    ("Kerala", "Kollam, Idukki", "Several districts"),
])
def test_district_spelling(state, printed, name):
    assert tidy(state, printed) == name


def test_the_saved_queue_is_up_to_date():
    districts = {(r["state"], r["district"]) for r in read_rows(v.DISTRICTS_PATH)}
    queue = v.validate(read_rows(OUTBREAKS_PATH), districts)
    assert [(q["outbreak_id"], q["check"]) for q in queue] == [(q["outbreak_id"], q["check"]) for q in read_rows(v.QUEUE_PATH)]
