import http.client
import io
import json
import ssl
import unittest
from contextlib import redirect_stdout
from unittest.mock import Mock, patch

from glasses.__main__ import main
from glasses.check import inspect_page
from glasses.samples import DEMO_NAMES, sample_for
from glasses.transport import HTML, JSON, LIMITS, Response


def http_reply(wire):
    """Parse offline HTTP bytes with the same response reader as HTTPSConnection."""
    stream = Mock()
    stream.makefile.return_value = io.BytesIO(wire)
    reply = http.client.HTTPResponse(stream)
    reply.begin()
    return reply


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

    def test_r16_cli_reports_json_status_when_length_rejected_before_read(self):
        page = http_reply(b"HTTP/1.1 200 OK\r\nContent-Type: text/html\r\n\r\n"
                          b'<link id="context-brief" rel="alternate" type="application/json" href="/private">')
        brief = http_reply(b"HTTP/1.1 200 OK\r\nContent-Type: application/json\r\n"
                           b"Content-Length: 65537\r\n\r\n")
        output = io.StringIO()
        with (patch("glasses.transport._PublicConnection") as connection,
              patch.object(brief, "read") as read, redirect_stdout(output)):
            connection.return_value.getresponse.side_effect = [page, brief]
            code = main(["--check", "https://books.example/private?token=secret"])
            read.assert_not_called()
        self.assertEqual(code, 1)
        report = json.loads(output.getvalue())
        self.assertEqual(report["result"], "TOO_LARGE")
        self.assertEqual([(r["resource"], r["status"]) for r in report["requests"]],
                         [("html", 200), ("json", 200)])
        self.assertNotIn("bytes", report["requests"][-1])
        self.assertEqual((report["stage"], report["reason"]), ("json", "declared_too_large"))
        self.assertNotIn("private", output.getvalue())
        self.assertNotIn("secret", output.getvalue())

    def test_r16_duplicate_header_preserves_redirect_status_without_values(self):
        replies = [
            http_reply(b"HTTP/1.1 301 Moved\r\nLocation: /next\r\n\r\n"),
            http_reply(b"HTTP/1.1 307 Redirect\r\nLocation: /private\r\nlocation: /secret\r\n\r\n"),
        ]
        with patch("glasses.transport._PublicConnection") as connection:
            connection.return_value.getresponse.side_effect = replies
            report = inspect_page("https://books.example/")
        self.assertEqual([r["status"] for r in report["requests"]], [301, 307])
        self.assertEqual((report["result"], report["stage"], report["reason"]),
                         ("INVALID", "html", "duplicate_header"))
        self.assertTrue(all(step["ms"] >= 0 for step in report["requests"]))
        for value in ("private", "secret", "/next"):
            self.assertNotIn(value, json.dumps(report))

    def test_r16_read_error_retains_status_only_after_response(self):
        for error, result in ((TimeoutError("secret"), "TIMEOUT"), (OSError("secret"), "NETWORK")):
            with self.subTest(result=result):
                reply = http_reply(b"HTTP/1.1 200 OK\r\nContent-Type: text/html\r\n\r\n")
                with (patch("glasses.transport._PublicConnection") as connection,
                      patch.object(reply, "read", side_effect=error)):
                    connection.return_value.getresponse.return_value = reply
                    after = inspect_page("https://books.example/")
                before = inspect_page("https://books.example/", Mock(side_effect=error))
                self.assertEqual(after["requests"][0]["status"], 200)
                self.assertEqual(after["reason"], "body_read")
                self.assertIsNone(before["requests"][0]["status"])
                for report in (before, after):
                    self.assertEqual((report["stage"], report["result"]), ("html", result))
                    self.assertNotIn("secret", json.dumps(report))

    def test_r16_diagnostics_distinguish_input_discovery_http_and_validation(self):
        sample = sample_for("library")
        blocked = inspect_page("https://user:secret@books.example/", sample.request)
        self.assertEqual((blocked["stage"], blocked["requests"]), ("input", []))
        self.assertNotIn("secret", json.dumps(blocked))
        missing = inspect_page(sample.page, Mock(return_value=Response(200, {"content-type": HTML})))
        self.assertEqual((missing["result"], missing["stage"]), ("MISSING", "discovery"))
        page = sample.request(sample.page, HTML, LIMITS[HTML])
        for response, result, stage in (
            (Response(404, {}), "HTTP", "json"),
            (Response(200, {"content-type": JSON}, b"secret"), "INVALID", "validation"),
        ):
            report = inspect_page(sample.page, Mock(side_effect=[page, response]))
            self.assertEqual((report["result"], report["stage"]), (result, stage))
            self.assertEqual(report["requests"][-1]["status"], response.status)
            self.assertNotIn("secret", json.dumps(report))

    def test_r16_rejected_responses_only_include_fixed_diagnostic_codes(self):
        sample = sample_for("library")
        for reply, result, reason in (
            (Response(302, {}), "HTTP", "missing_location"),
            (Response(308, {"location": "/secret"}), "HTTP", "redirect_limit"),
            (Response(200, {}, b"x" * (LIMITS[HTML] + 1)), "TOO_LARGE", "body_too_large"),
            (Response(200, {"content-length": "99"}, b"secret"), "NETWORK", "length_mismatch"),
            (Response(200, {"content-type": HTML}, b"\xffsecret"), "INVALID", "invalid_utf8"),
        ):
            with self.subTest(reason=reason):
                report = inspect_page(sample.page, Mock(return_value=reply))
                self.assertEqual((report["result"], report["stage"], report["reason"]),
                                 (result, "html", reason))
                self.assertEqual(report["requests"][-1]["status"], reply.status)
                self.assertNotIn("secret", json.dumps(report))
        success = inspect_page(sample.page, sample.request)
        self.assertEqual(success["result"], "OK")
        self.assertNotIn("stage", success)
        self.assertNotIn("reason", success)
