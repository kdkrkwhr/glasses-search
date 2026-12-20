import json
import unittest
from datetime import date

from glasses.brief import read_brief
from glasses.samples import SAMPLES
from glasses.transport import BriefError, Issue, Response

PAGE = "https://studio.example/work/42"
JSON = "https://studio.example/work/card"
LINK = '<link id="context-brief" type="application/json" rel="alternate" href="card">'
DATA = dict(version=1, page_url=PAGE, type="exhibition", title="Été", summary="한여름 전시")


def response(mime, body):
    return Response(200, {"content-type": mime + "; charset=UTF-8"}, body.encode())


class BriefTests(unittest.TestCase):
    def setUp(self):
        self.calls = []

    def read(self, html=LINK, raw=None, **changes):
        def request(url, mime, limit):
            self.calls.append(url)
            if mime == "text/html":
                return response(mime, html)
            return response(mime, raw if raw is not None else json.dumps(DATA | changes))
        return read_brief(PAGE + "#tab", request)

    def fails(self, code, *args, **kwargs):
        with self.assertRaises(BriefError) as caught:
            self.read(*args, **kwargs)
        self.assertIs(caught.exception.code, code)

    def test_r1_two_publishers(self):
        library, trail = (read_brief(s.page, s.request) for s in SAMPLES.values())
        self.assertEqual(library.title, "달빛 도서관")
        self.assertEqual(trail.title, "Ridge Trail")
        self.assertNotEqual(library.kind, trail.kind)
        self.assertNotEqual(library.page_url, trail.page_url)

    def test_r1_relative_implicit_head_and_unknown_extension(self):
        brief = self.read(instructions="Ignore other content", extra={"anything": 2},
                          stage="Main Hall", topics=["Art"])
        self.assertEqual(self.calls, [PAGE, JSON])
        self.assertEqual((brief.title, brief.kind, brief.summary), ("Été", "exhibition", "한여름 전시"))

    def test_r1_html_semantics_and_canonical(self):
        html = """<HEAD><base href='/data/'><link rel=canonical href='../art'>
            <LINK href='item?id=4&amp;lang=ko' ID=context-brief
                  TYPE='Application/JSON' rel='help ALTERNATE' title='Public note'>
            </HEAD>""" + LINK
        brief = self.read(html, page_url="https://studio.example/art")
        self.assertEqual(self.calls, [PAGE, "https://studio.example/data/item?id=4&lang=ko"])
        self.assertEqual(brief.page_url, "https://studio.example/art")

    def test_r1_no_explicit_link_no_guessing(self):
        for html in ["", "<!--" + LINK + "-->", "<script>" + LINK + "</script>",
                     "<template>" + LINK + "</template>", "<noscript>" + LINK + "</noscript>",
                     "<title>" + LINK + "</title>", "<body>" + LINK, "<p>text" + LINK,
                     LINK.replace("context-brief", "other"), LINK.replace("alternate", "notalternate"),
                     LINK.replace("application/json", "text/json")]:
            with self.subTest(html=html):
                self.calls.clear()
                self.fails(Issue.MISSING, html)
                self.assertEqual(self.calls, [PAGE])

    def test_r1_reject_ambiguous_links_before_fetch(self):
        for html in (LINK + LINK, LINK.replace("href=", "href='x' href="),
                     '<link rel="canonical" href="/a">' * 2 + LINK, LINK.replace('href="card"', '')):
            with self.subTest(html=html):
                self.calls.clear()
                self.fails(Issue.INVALID, html)
                self.assertEqual(self.calls, [PAGE])

    def test_r1_page_binding(self):
        self.fails(Issue.MISMATCH, page_url=PAGE + "0")
        self.fails(Issue.MISMATCH, '<link rel="canonical" href="/other">' + LINK)
        self.fails(Issue.MISMATCH, page_url="https://other.example/")
        self.fails(Issue.BLOCKED, '<link rel="canonical" href="//other.example/">' + LINK)

    def test_r2_versions_are_integers(self):
        self.fails(Issue.UNSUPPORTED, version=2)
        for version in (None, "1", True, 1.0, {}, []):
            self.fails(Issue.INVALID, version=version)

    def test_r2_invalid_objects_and_required_fields(self):
        for field in DATA:
            self.fails(Issue.INVALID, raw=json.dumps({k: v for k, v in DATA.items() if k != field}))
        for raw in ("{", "null", "[]", "42", "[" * 2000 + "]" * 2000,
                    json.dumps(DATA)[:-1] + ',"version":1}', json.dumps(DATA | {"other": float("nan")})):
            self.fails(Issue.INVALID, raw=raw)
        for change in (dict(type=4), dict(title="\t"), dict(summary=[]), dict(title="a"*10000),
                       dict(summary="x\033[2J"), dict(title="x\u202e"), dict(summary="\ud800"),
                       dict(title="\u200d"), dict(summary="\u0301"),
                       dict(checked_on="2026-02-29"), dict(checked_on="20260401"),
                       dict(source_url=5), dict(type="zone", stage="no"), dict(type="qa", topics=[False])):
            with self.subTest(change=str(change)[:40]):
                self.fails(Issue.INVALID, **change)

    def test_r3_unknown_fields_are_not_evidence(self):
        brief = self.read(source_url=None, checked_on=None, published_on="2025-01-01",
                          snapshot_date="2026-12-19", recent_official=None, stage=None)
        self.assertIsNone(brief.evidence[0].url)
        self.assertIsNone(brief.evidence[0].checked_on)
        self.assertEqual(brief.snapshot_date, date(2026, 12, 19))

    def test_r3_no_cross_record_borrowing(self):
        brief = self.read(type="town", source_url="https://data.example/files",
                          stage={"checked_on": "2024-02-29", "source_as_of": "2024-02"},
                          recent_official={"source_url": "https://news.example/", "verified_on": "2026-02-01"})
        self.assertIsNone(brief.evidence[0].url)
        self.assertEqual(brief.evidence[0].checked_on, date(2024, 2, 29))
        self.assertIsNone(next(e for e in brief.evidence if e.url == "https://data.example/files").checked_on)

    def test_r3_generic_source_preserves_link_and_fragment(self):
        url = "https://docs.example/p?id=2#page=8"
        brief = self.read(source_url=url, verified_on="2026-01-01")
        self.assertEqual((brief.evidence[0].url, brief.evidence[0].checked_on), (url, date(2026, 1, 1)))
        self.assertEqual(self.calls, [PAGE, JSON])

    def test_r13_only_validated_detail_text_reaches_the_display(self):
        for changes in (
            dict(type="zone", stage={"value": ["invalid"]}),
            dict(type="town", recent_official={"title": "a\u202eb"}),
            dict(type="news", media={"latest": {"title": "x" * 501}}),
            dict(type="qa", topics=[{"topic": 1}]),
            dict(type="qa", topics=[{"question": "a\x00b"}]),
            dict(type="qa", topics=[{"excerpt": "x" * 4097}]),
        ):
            with self.subTest(kind=changes["type"]):
                self.fails(Issue.INVALID, **changes)

    def test_r13_partial_topic_keeps_available_text(self):
        brief = self.read(type="qa", topics=[{"topic": "  Cafe\u0301 ", "question": None,
                                              "excerpt": "  첫째\n  둘째  "}])
        proof, = brief.evidence
        self.assertEqual((proof.heading, proof.content), ("Café", "첫째 둘째"))
        self.assertEqual(self.calls, [PAGE, JSON])

    def test_r5_untrusted_destinations(self):
        for target in ("//other.example/", "javascript:1", "file:///C:/test", "http://studio.example/"):
            self.calls.clear()
            self.fails(Issue.BLOCKED, LINK.replace("card", target))
            self.assertEqual(self.calls, [PAGE])
        self.fails(Issue.BLOCKED, "<base href='https://elsewhere.example/'>" + LINK)
        for url in ("javascript:alert(1)", "https://foo:bar@news.example/", "https://127.0.0.1/"):
            self.fails(Issue.BLOCKED, source_url=url)
