from pathlib import Path

from analysis import charts, report, stats

SOURCE = {"source_url": "https://example.org/report", "source_page": "3"}


def outbreak(number, week=10, **changes):
    return {"outbreak_id": f"ID{number}", "report_year": "2024", "report_week": str(week), "state": "Goa",
            "district": "North Goa", "disease": "Cholera", "cases": 5, "deaths": 0, "reported_late": "False",
            "germs": "", "tested": False, "days": 1, "doubts": [], "setting": "Unknown", "source": "Food", "comment": "Secret detail.", **SOURCE, **changes}


def test_a_week_belongs_to_the_month_of_its_thursday():
    assert stats.month_of({"report_year": "2024", "report_week": "5"}) == (2024, 2)
    assert stats.month_of({"report_year": "2025", "report_week": "1"}) == (2025, 1)
    assert stats.weeks_in(2024, 2) == [5, 6, 7, 8, 9]


def test_dates_that_cannot_be_right_are_left_out():
    dates = {"start_date": "2024-03-05", "reporting_date": "2024-03-08"}
    assert stats.days_to_report(dates) == 3
    assert stats.days_to_report({**dates, "reporting_date": "2024-03-01"}) is None
    assert stats.days_to_report({**dates, "reporting_date": ""}) is None


def test_usual_needs_every_earlier_report():
    weeks = {(2024, week): [0] * week for week in (6, 7, 8, 9, 10)}
    assert stats.usual(weeks, (2024, 10)) == 7.5
    assert stats.usual(weeks, (2024, 9)) is None
    assert stats.usual({(2024, w): [0] for w in (50, 51, 52)} | {(2025, 1): [0] * 5, (2025, 2): []}, (2025, 2)) == 2


def test_weekly_report_adds_up_and_quotes_no_comment():
    rows = [outbreak(1, germs="Vibrio cholerae", tested=True), outbreak(2, disease="Measles", cases=1200, deaths=1, days=9)]
    text = report.weekly_report((2024, 10), {(2024, 10): rows})
    assert "**2 outbreaks** in 1 state or territory, with 1,205 cases and 1 death." in text
    assert "| Measles | 1 | 1,200 | 1 |" in text
    assert "mentioned in 1 of 2 outbreaks, and a germ was found in 1." in text
    assert "1 of 2 outbreaks with usable dates took more than 7 days" in text
    assert "Water is a suspected source in 0 of 2 outbreaks, and food in 2." in text
    assert "Secret" not in text


def test_long_tables_keep_the_total():
    lines = [{"name": str(n), "outbreaks": 1, "cases": 2, "deaths": 0} for n in range(5)]
    assert report.rows_table("X", lines, 3)[-1] == "| 2 more | 2 | 4 | 0 |"
    assert len(report.rows_table("X", lines, 4)) == 2 + 5


def test_monthly_report_names_missing_weeks():
    text = report.monthly_report((2024, 3), [outbreak(1, 10), outbreak(2, 12)])
    assert "Covers 2 weekly reports: 10, 12. **Not complete: weeks 11, 13 missing.**" in text


def test_charts_do_not_change_when_the_numbers_do_not(tmp_path):
    paths = [tmp_path / name for name in ("a.svg", "b.svg")]
    for path in paths:
        charts.weekly({(2024, 10): [1, 2], (2024, 12): [1]}, path, count=4)
    assert paths[0].read_bytes() == paths[1].read_bytes()


def test_saved_reports_match_the_data():
    outbreaks, _ = stats.load()
    weeks = stats.by_week(outbreaks)
    for week in weeks:
        path = report.REPORTS / "weekly" / f"{week[0]}-W{week[1]:02}.md"
        assert path.read_text(encoding="utf-8") == report.weekly_report(week, weeks)
    assert report.latest(outbreaks, weeks, stats.by_month(outbreaks)) in Path(report.README).read_text(encoding="utf-8")
