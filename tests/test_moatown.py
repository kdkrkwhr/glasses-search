import json
import unittest
from datetime import date

from glasses.brief import read_brief
from glasses.transport import Response
from tests.moatown_fixtures import PAGES


class PublicFormatTests(unittest.TestCase):
    def load(self, kind):
        html, payload = PAGES[kind]
        record = json.loads(payload)
        url = record["page_url"]
        endpoint = "https://moatownmap.com" + html.split('href="')[-1].split('"')[0]
        routes = {
            url: Response(200, {"content-type": "text/html"}, ("<head>" + html + "</head>").encode()),
            endpoint: Response(200, {"content-type": "application/json"}, payload.encode()),
        }
        brief = read_brief(url, lambda address, *_: routes.pop(address))
        self.assertFalse(routes)
        self.assertEqual(brief.kind, kind)
        self.assertEqual((brief.title, brief.summary), (record["title"], record["summary"]))
        return brief, record

    def test_r3_map_is_partial_and_check_log_is_not_a_fact_date(self):
        brief, data = self.load("map")
        self.assertTrue(brief.partial)
        self.assertEqual(brief.snapshot_date, date(2026, 12, 19))
        self.assertEqual(brief.evidence[0].url, data["source_url"])
        self.assertIsNone(brief.evidence[0].checked_on)

    def test_r3_town_and_zone_keep_stage_proof(self):
        for kind in ("town", "zone"):
            brief, data = self.load(kind)
            proof = data["stage"]
            self.assertEqual(brief.evidence[0].url, proof["source_url"])
            self.assertEqual(str(brief.evidence[0].checked_on), proof["checked_on"])
            self.assertTrue(brief.partial)

    def test_r3_news_keeps_two_independent_checks(self):
        brief, data = self.load("news")
        for i, feed in enumerate(("official", "media")):
            item = data[feed]["latest"]
            self.assertEqual(brief.evidence[i].url, item["source_url"])
            self.assertEqual(str(brief.evidence[i].checked_on), item["verified_on"])

    def test_r3_qa_uses_each_topic_date(self):
        brief, data = self.load("qa")
        self.assertEqual([(e.url, str(e.checked_on)) for e in brief.evidence],
                         [(t["source_url"], t["checked_on"]) for t in data["topics"]])
