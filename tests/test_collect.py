import pytest
import requests

from pipeline import collect as c

PDF = "/WriteReadData/l892s/"
DRIVE = "https://drive.google.com/file/d/abc_1-2/view"
# Laid out like the real page: mixed addresses, and some years on Google Drive.
LISTING = f"""
<table>
<tr><td>Year</td><td>Week</td></tr>
<tr><td> 2026</td><td><a href="{c.SITE}{PDF}111.pdf">1st</a> <a href="http://www.idsp.mohfw.gov.in{PDF}222.pdf">2nd</a> 3rd</td></tr>
<tr><td>2025 </td><td><a href="{DRIVE}?usp=sharing">1st</a> <a href="http://164.100.54.41{PDF}333.pdf">52nd</a></td></tr>
</table>
<a href="{PDF}999.pdf">Training manual</a>
"""


def response(body=b"", status=200, headers=None):
    result = requests.Response()
    result.status_code = status
    result._content = body if isinstance(body, bytes) else body.encode()
    result.encoding = "utf-8"
    result.headers.update(headers or {})
    return result


class FakeSession:
    def __init__(self, pages):
        self.headers = {}
        self.pages = {f"{c.SITE}/robots.txt": response(status=404), **pages}
        self.requested = []

    def get(self, url, **kwargs):
        self.requested.append(url)
        return self.pages[url]


def client_for(pages, sleeps=None):
    return c.PoliteClient(FakeSession(pages), sleep=(sleeps if sleeps is not None else []).append)


def test_listing_gives_year_week_and_url_newest_first():
    reports, unreadable = c.parse_listing(LISTING)
    assert [(r.year, r.week, r.url) for r in reports] == [
        (2026, 2, f"{c.SITE}{PDF}222.pdf"),
        (2026, 1, f"{c.SITE}{PDF}111.pdf"),
        (2025, 52, f"{c.SITE}{PDF}333.pdf"),
        (2025, 1, DRIVE),
    ]
    assert unreadable == []


@pytest.mark.parametrize("links", [
    f'<a href="{PDF}1.pdf">60th</a>',
    f'<a href="{PDF}1.pdf">Annexure</a>',
    '<a href="https://example.com/1.pdf">3rd</a>',
])
def test_links_that_cannot_be_trusted_are_reported(links):
    reports, unreadable = c.parse_listing(f"<table><tr><td>2026</td><td>{links}</td></tr></table>")
    assert reports == [] and len(unreadable) == 1


def test_one_file_listed_under_two_weeks_is_kept_for_both():
    rows = "".join(f'<tr><td>{y}</td><td><a href="{PDF}1.pdf">15th</a></td></tr>' for y in (2018, 2016))
    reports, unreadable = c.parse_listing(f"<table>{rows}</table>")
    assert [r.year for r in reports] == [2018, 2016] and unreadable == []


def test_adding_a_file_by_hand_replaces_that_week(tmp_path):
    pdf, index, raw = tmp_path / "in.pdf", tmp_path / "index.csv", tmp_path / "raw"
    for body in (b"%PDF-1", b"%PDF-22"):
        pdf.write_bytes(body)
        c.add_file(pdf, c.Report(2025, 1, DRIVE), index, raw)
    assert [(r.week, r.size_bytes, r.url) for r in c.read_index(index)] == [(1, 7, DRIVE)]


def test_collect_downloads_only_new_reports(tmp_path):
    pages = {
        c.LISTING_URL: response(LISTING),
        **{f"{c.SITE}{PDF}{n}.pdf": response(b"%PDF-1.4 " + n.encode()) for n in ("111", "222", "333")},
    }
    index, raw, sleeps = tmp_path / "index.csv", tmp_path / "raw", []
    assert c.collect(client_for(pages, sleeps), limit=2, index_path=index, raw_dir=raw) == []
    assert [(r.year, r.week) for r in c.read_index(index)] == [(2026, 1), (2026, 2)]
    assert sleeps == [c.DELAY_SECONDS] * 3

    client = client_for(pages)
    assert c.collect(client, index_path=index, raw_dir=raw) == []
    assert client.session.requested[2:] == [f"{c.SITE}{PDF}333.pdf"]
    assert (raw / "2025-W52.pdf").read_bytes() == b"%PDF-1.4 333"


def test_failed_download_is_reported_and_not_indexed(tmp_path):
    pages = {
        c.LISTING_URL: response(LISTING),
        f"{c.SITE}{PDF}222.pdf": response("<html>Error</html>"),
        f"{c.SITE}{PDF}111.pdf": response(status=500),
        f"{c.SITE}{PDF}333.pdf": response(b"%PDF-1.4"),
    }
    index = tmp_path / "index.csv"
    failures = c.collect(client_for(pages), index_path=index, raw_dir=tmp_path / "raw")
    assert len(failures) == 2
    assert [r.week for r in c.read_index(index)] == [52]


def test_empty_listing_is_an_error():
    with pytest.raises(c.CollectError):
        c.find_new(client_for({c.LISTING_URL: response("<html></html>")}), [])


def test_robots_rules_are_obeyed():
    robots = response("User-agent: *\nCrawl-delay: 20\nDisallow: /WriteReadData/")
    client = client_for({f"{c.SITE}/robots.txt": robots, c.LISTING_URL: response(LISTING)})
    client.get(c.LISTING_URL)
    assert client.delay == 20
    with pytest.raises(c.CollectError):
        client.get(f"{c.SITE}{PDF}111.pdf")


def test_redirects_and_other_sites_are_refused():
    client = client_for({c.LISTING_URL: response(status=302, headers={"Location": "https://example.com/"})})
    for url in (c.LISTING_URL, "https://example.com/1.pdf"):
        with pytest.raises(c.CollectError):
            client.get(url)
