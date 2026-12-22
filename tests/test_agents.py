import re

import pytest

from agents import reviewer, workflow

WEEK, MONTH = "2025-W13", "2024-01"


@pytest.fixture(scope="module")
def database():
    return reviewer.connect()


def problems(database, name, text):
    return reviewer.Review(database, name, text).run()


@pytest.mark.parametrize("folder, name", [("weekly", WEEK), ("monthly", MONTH)])
def test_every_changed_number_is_noticed(database, folder, name):
    text = (reviewer.REPORTS / folder / f"{name}.md").read_text(encoding="utf-8")
    assert problems(database, name, text) == []
    # Skip links, IDs, the title and the fixed "7 days" and "4 reports".
    counted = [m for m in re.finditer(r"(?<![\w/,-])\d[\d,]*(?![\w/-])", text)
               if not re.search(r"^# .*$|https?:\S*$", text[text.rfind("\n", 0, m.start()) + 1:m.start()])
               and not re.match(r" days to| reports before", text[m.end():])]
    assert len(counted) > 60
    for match in counted:
        wrong = str(int(match[0].replace(",", "")) + 1)
        changed = text[:match.start()] + wrong + text[match.end():]
        assert problems(database, name, changed), f"missed {match[0]!r} at {text[max(0, match.start() - 40):match.end() + 20]!r}"


def test_an_unknown_line_with_a_number_is_a_problem(database):
    text = (reviewer.REPORTS / "weekly" / f"{WEEK}.md").read_text(encoding="utf-8")
    assert len(problems(database, WEEK, text + "\nWeddings caused 12 outbreaks.\n")) == 1


def run(*steps):
    return workflow.build(steps).invoke({"log": []})


def test_steps_run_in_order(capsys):
    result = run(("first", lambda state: 0), ("second", lambda state: 0))
    assert result["log"] == ["first", "second"] and "failed" not in result


@pytest.mark.parametrize("broken", [lambda state: 1, lambda state: 1 / 0])
def test_a_failed_step_stops_the_run(broken, monkeypatch):
    monkeypatch.delenv("GITHUB_TOKEN", raising=False)
    result = run(("first", lambda state: 0), ("second", broken), ("third", lambda state: 0))
    assert result["log"] == ["first", "second"] and result["failed"] == "second"


class Reply:
    def __init__(self, data=None):
        self.data = data

    def raise_for_status(self):
        pass

    def json(self):
        return self.data


@pytest.mark.parametrize("open_issues, address", [
    ([], "https://api.github.com/repos/me/repo/issues"),
    ([{"title": workflow.ISSUE_TITLE, "number": 7}], "https://api.github.com/repos/me/repo/issues/7/comments"),
])
def test_a_failure_uses_one_issue(open_issues, address, monkeypatch):
    sent = []
    monkeypatch.setenv("GITHUB_REPOSITORY", "me/repo")
    monkeypatch.setenv("GITHUB_TOKEN", "test")
    monkeypatch.setattr(workflow.requests.Session, "get", lambda self, url, **options: Reply(open_issues))
    monkeypatch.setattr(workflow.requests.Session, "post", lambda self, url, json, **options: sent.append((url, json)) or Reply())
    workflow.alert({"failed": "collector", "problem": "403\n```\n@someone"})
    [(url, body)] = sent
    assert url == address and "collector" in body["body"] and "\n    @someone" in body["body"]
