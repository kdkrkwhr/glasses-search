import io
import json
import ssl
import unittest
from contextlib import redirect_stdout
from unittest.mock import Mock, patch

from glasses.__main__ import main
from glasses.check import inspect_page
from glasses.samples import DEMO_NAMES, sample_for
from glasses.transport import Response


class IntegrationTests(unittest.TestCase):
    def test_r7_each_exchange_measured_redirection_included(self):
        sample = sample_for("museum")
        seen = []

        def request(url, *args):
            seen.append(url)
            if len(seen) == 1:
                return Response(302, {"location": "/"})
            return sample.request(url, *args)

        report = inspect_page(sample.page + "private?token=secret#frag", request)
        self.assertEqual(report["result"], "OK")
        self.assertEqual(report["type"], "exhibition")
        self.assertEqual(report["sources"], 1)
        self.assertEqual(seen[1:], [sample.page, sample.endpoint])
        self.assertEqual([step["status"] for step in report["requests"]], [302, 200, 200])
        self.assertEqual([step["resource"] for step in report["requests"]], ["html", "html", "json"])
        self.assertTrue(all(step["ms"] >= 0 for step in report["requests"]))
        self.assertGreaterEqual(report["total_ms"], 0)
        for private in ("private", "token", "secret", "frag", sample.fields["title"]):
            self.assertNotIn(private, json.dumps(report, ensure_ascii=False))

    def test_r7_safe_failures_and_nonzero_exit_for_mixed_results(self):
        sample = sample_for("library")
        stream = io.StringIO()
        with patch("glasses.transport._https", side_effect=sample.request) as send, redirect_stdout(stream):
            status = main(["--check", "https://user:pw@books.example/", sample.page])
        self.assertEqual(status, 1)
        self.assertNotIn("pw", stream.getvalue())
        reports = [json.loads(line) for line in stream.getvalue().splitlines()]
        self.assertEqual([(r["index"], r["result"]) for r in reports], [(1, "BLOCKED"), (2, "OK")])
        self.assertEqual(reports[0]["requests"], [])
        self.assertEqual(send.call_count, 2)

    def test_r7_failure_classification_including_tls(self):
        url = "https://gallery.example/"
        for error, status in ((TimeoutError(), "TIMEOUT"), (OSError(), "NETWORK"),
                              (ssl.SSLCertVerificationError(), "TLS")):
            report = inspect_page(url, Mock(side_effect=error))
            self.assertEqual(report["result"], status)
            self.assertIsNone(report["requests"][0]["status"])
        response = Response(200, {"content-type": "text/html"}, b"<title>Site</title>")
        self.assertEqual(inspect_page(url, Mock(return_value=response))["result"], "MISSING")

    def test_r11_three_independent_offline_origins(self):
        sites = [sample_for(name) for name in DEMO_NAMES]
        reports = [inspect_page(site.page, site.request) for site in sites]
        self.assertEqual(len({r["host"] for r in reports}), 3)
        self.assertTrue(all(r["result"] == "OK" for r in reports))
        self.assertEqual([r["type"] for r in reports], ["library", "trail", "exhibition"])
