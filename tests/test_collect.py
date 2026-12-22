import pytest
import requests

from pipeline import collect as c

PDF = "/WriteReadData/l892s/"
LISTING = f"""
<table>
<tr><td>2026</td><td><a href="{PDF}111.pdf">1st</a> <a href="WriteReadData/l892s/222.pdf">2nd</a></td></tr>
<tr><td>2025</td><td><a href="{c.SITE}{PDF}333.pdf">52nd</a></td></tr>
</table>
<a href="{PDF}999.pdf">Training manual</a>
<a href="index.php">Home</a>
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
    ]
    assert unreadable == []


@pytest.mark.parametrize("row", [
    f'<tr><td><a href="{PDF}1.pdf">3rd</a></td></tr>',
    f'<tr><td>2026 <a href="{PDF}1.pdf">60th</a></td></tr>',
    '<tr><td>2026 <a href="https://example.com/1.pdf">3rd</a></td></tr>',
])
def test_week_links_that_cannot_be_trusted_are_reported(row):
    reports, unreadable = c.parse_listing(f"<table>{row}</table>")
    assert reports == [] and len(unreadable) == 1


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
    assert (raw / "2025-W52-333.pdf").read_bytes() == b"%PDF-1.4 333"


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
