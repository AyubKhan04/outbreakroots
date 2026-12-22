import json
import re

import pytest

from pipeline.collect import DATA
from pipeline.extract import read_rows
from search.index import outbreaks_to_index
from tests.test_repo import ROOT
from web import site_data


@pytest.fixture(scope="module")
def site():
    return site_data.build(outbreaks_to_index(), read_rows(DATA / "facts.csv"), read_rows(DATA / "report_index.csv"))


def test_numbers_agree_with_each_other(site):
    total = site["totals"]["outbreaks"]
    assert total == len(site["dots"]) == sum(s["outbreaks"] for s in site["states"]) == sum(site["proof"].values())
    assert site["totals"]["cases"] == sum(s["cases"] for s in site["states"])
    assert site["totals"]["named_event"] == sum(1 for dot in site["dots"] if dot[3] >= 0)
    assert sum(site["months"]) == sum(1 for dot in site["dots"] if dot[0] >= 0)


def test_facts_match_the_dataset():
    keys = ("outbreak_id", "report_year", "report_week")
    assert [[r[k] for k in keys] for r in outbreaks_to_index()] == [[r[k] for k in keys] for r in read_rows(DATA / "facts.csv")]


def test_claims_written_into_the_page_still_hold(site):
    """These headings are fixed text, so new data must not make them wrong."""
    assert site["proof"]["germ"] < site["totals"]["outbreaks"] / 2  # "Fewer than half name the germ"
    assert max(site["months"]) in site["months"][5:9]  # "They climb with the rains."
    weeks = next(row["weeks"] for row in site["coverage"] if row["year"] == site["year"])
    assert set(range(1, 6)) - set(weeks) == {4}  # "One January report is still missing"


def test_no_comment_is_sent_with_the_page(site):
    assert "comment" not in json.dumps(site)


@pytest.mark.parametrize("comment, event", [
    ("Cases ate food at a marriage ceremony.", "Wedding"),
    ("Food was eaten after a funeral ceremony.", "Funeral"),
    ("Village Pujarikanker reported fever.", None),
    ("Samples were sent to a medical college hospital.", None),
    ("Cases reported from a residential school.", "Hostel"),
])
def test_events(comment, event):
    assert site_data.event_of(comment) == event


@pytest.mark.parametrize("disease, family", [
    ("Dengue", "Mosquitoes"), ("Hepatitis A", "Food and water"), ("Hepatitis B", "Everything else"),
    ("Mumps", "Person to person"), ("Rabies", "Everything else"),
])
def test_families(disease, family):
    assert site_data.family_of(disease) == family


def test_every_state_has_a_place_on_the_map(site):
    layouts = (ROOT / "web" / "frontend" / "src" / "layouts.js").read_text()
    tiles = layouts.split("const TILES = {")[1].split("};")[0]
    placed = {a or b for a, b in re.findall(r"(?:'([^']+)'|(\w+)): \[", tiles)}
    assert {s["name"] for s in site["states"]} <= placed
