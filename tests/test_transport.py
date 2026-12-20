import http.client
import io
import json
import socket
import ssl
import unittest
from unittest.mock import Mock, call, patch

from glasses.brief import read_brief
from glasses.transport import (
    HTML, JSON, LIMITS, MAX_REDIRECTS, BriefError, Issue, Response, checked_url, fetch,
)

PAGE = "https://arts.example/welcome"


def answer(ip):
    family = socket.AF_INET6 if ":" in ip else socket.AF_INET
    return family, socket.SOCK_STREAM, 6, "", (ip, 443)


class TransportTests(unittest.TestCase):
    def assert_issue(self, code, operation, *args):
        with self.assertRaises(BriefError) as caught:
            operation(*args)
        self.assertIs(caught.exception.code, code)

    def test_r5_policy_applies_before_fetch(self):
        request = Mock()
        for url in ("http://x.example/", "ftp://x.example/a", "file:///tmp/a", "//x.example/a",
                    "https://localhost/", "https://foo.local/", "https://intranet/", "https://127.1/",
                    "https://2130706433/", "https://0x7f000001/", "https://[fd00::1]/", "https://[::1]/",
                    "https://[::ffff:127.0.0.1]/", "https://[64:ff9b::7f00:1]/", "https://[2002:7f00::1]/",
                    "https://192.168.1.10/", "https://169.254.169.254/", "https://224.0.0.1/",
                    "https://name:x@arts.example", "https://arts.example:8080", "https://arts.example:bad",
                    "https://arts.example\\@bad.example/", "https://arts.example/\r\nX-Fake:1",
                    "https://[::1", "https://a..example/", "https://arts.example/%xx", PAGE * 200):
            with self.subTest(url=url[:80]):
                self.assert_issue(Issue.BLOCKED, read_brief, url, request)
        request.assert_not_called()
        self.assertEqual(checked_url("HTTPS://Arts.Example:443/책#id"), "https://arts.example/%EC%B1%85")

    def test_r5_reject_all_if_dns_contains_non_public_address(self):
        with patch("glasses.transport.socket.getaddrinfo") as dns, patch("glasses.transport.socket.socket") as tcp:
            for ip in ("127.0.0.1", "172.20.0.1", "100.64.0.1", "fe80::1", "0.0.0.0", "ff02::1"):
                dns.return_value = [answer("8.8.8.8"), answer(ip)]
                self.assert_issue(Issue.BLOCKED, fetch, PAGE, HTML)
            tcp.assert_not_called()

    def test_r5_pin_numeric_address_and_keep_tls_hostname(self):
        wire = b"HTTP/1.1 200 OK\r\nContent-Type: text/html\r\nContent-Length: 2\r\n\r\nok"
        with (patch("glasses.transport.socket.getaddrinfo", return_value=[answer("8.8.8.8")]) as dns,
              patch("glasses.transport.socket.socket") as tcp,
              patch.object(ssl.SSLContext, "wrap_socket", autospec=True) as wrap):
            wrap.return_value.makefile.return_value = io.BytesIO(wire)
            self.assertEqual(fetch(PAGE + "?x=1#frag", HTML)[1], "ok")
            dns.assert_called_once_with("arts.example", 443, type=socket.SOCK_STREAM)
            tcp.return_value.__enter__.return_value.connect.assert_called_once_with(("8.8.8.8", 443))
            context = wrap.call_args.args[0]
            self.assertTrue(context.check_hostname)
            self.assertEqual(context.verify_mode, ssl.CERT_REQUIRED)
            self.assertEqual(wrap.call_args.kwargs["server_hostname"], "arts.example")
            sent = wrap.return_value.sendall.call_args.args[0]
            self.assertIn(b"GET /welcome?x=1 HTTP/1.1", sent)
            self.assertIn(b"Host: arts.example", sent)
            self.assertNotIn(b"Cookie", sent)
            self.assertNotIn(b"Referer", sent)

    def test_r5_fallback_uses_validated_addresses_and_rechecks_the_brief(self):
        html = b'<link id=context-brief rel=alternate type=application/json href="/note">'
        page = b"HTTP/1.1 200 OK\r\nContent-Type: text/html\r\n\r\n" + html
        first = [answer("2001:4860:4860::8888"), answer("8.8.8.8")]
        with (patch("glasses.transport.socket.getaddrinfo", side_effect=[first, [answer("10.0.0.3")]]),
              patch("glasses.transport.socket.socket") as tcp,
              patch.object(ssl.SSLContext, "wrap_socket", autospec=True) as wrap):
            connect = tcp.return_value.__enter__.return_value.connect
            connect.side_effect = [OSError("no IPv6 route"), None]
            wrap.return_value.makefile.return_value = io.BytesIO(page)
            self.assert_issue(Issue.BLOCKED, read_brief, PAGE)
            self.assertEqual(connect.call_args_list, [
                call(("2001:4860:4860::8888", 443)), call(("8.8.8.8", 443)),
            ])

    def test_r5_reject_oversized_length_before_reading(self):
        wire = b"HTTP/1.1 200 OK\r\nContent-Type: application/json\r\nContent-Length: 65537\r\n\r\n"
        with (patch("glasses.transport.socket.getaddrinfo", return_value=[answer("8.8.8.8")]),
              patch("glasses.transport.socket.socket"),
              patch.object(ssl.SSLContext, "wrap_socket", autospec=True) as wrap):
            wrap.return_value.makefile.return_value = io.BytesIO(wire)
            self.assert_issue(Issue.TOO_LARGE, fetch, PAGE, JSON)

    def test_r5_redirects_use_final_page_and_each_hop_is_checked(self):
        final = "https://arts.example/events/"
        html = b'<link id="context-brief" type="application/json" rel="alternate" href="card">'
        body = json.dumps(dict(version=1, page_url=final, title="Today", summary="Matinee", type="event"))
        routes = {
            PAGE: Response(301, {"location": "/events/"}),
            final: Response(200, {"content-type": HTML}, html),
            final + "card": Response(307, {"location": "../summary"}),
            "https://arts.example/summary": Response(200, {"content-type": JSON}, body.encode()),
        }
        self.assertEqual(read_brief(PAGE, lambda address, *_: routes.pop(address)).page_url, final)
        self.assertFalse(routes)
        for target in ("//other.example/", "http://arts.example/", "https://127.0.0.1/"):
            for mime in (HTML, JSON):
                request = Mock(return_value=Response(302, {"location": target}))
                self.assert_issue(Issue.BLOCKED, fetch, PAGE, mime, request)
                self.assertEqual(request.call_count, 1)
        loop = Mock(return_value=Response(308, {"location": PAGE}))
        self.assert_issue(Issue.HTTP, fetch, PAGE, HTML, loop)
        self.assertEqual(loop.call_count, MAX_REDIRECTS + 1)

    def test_r4_http_status_and_transport_failures(self):
        for status in (204, 302, 403, 404, 500):
            self.assert_issue(Issue.HTTP, fetch, PAGE, JSON, Mock(return_value=Response(status, {})))
        for error in (OSError(), ssl.SSLError(), http.client.IncompleteRead(b""), socket.gaierror()):
            self.assert_issue(Issue.NETWORK, fetch, PAGE, HTML, Mock(side_effect=error))
        self.assert_issue(Issue.TIMEOUT, fetch, PAGE, JSON, Mock(side_effect=TimeoutError()))

    def test_r5_strict_media_encoding_and_limits(self):
        for mime, limit in LIMITS.items():
            good = {"content-type": mime}
            for code, headers, body in (
                (Issue.MEDIA, {}, b"{}"),
                (Issue.MEDIA, {"content-type": "text/plain"}, b"{}"),
                (Issue.MEDIA, {"content-type": mime + "; charset=euc-kr"}, b"{}"),
                (Issue.MEDIA, good | {"content-encoding": "gzip"}, b"x"),
                (Issue.INVALID, good, b"\xff"),
                (Issue.NETWORK, good | {"content-length": "8"}, b"123"),
                (Issue.TOO_LARGE, good, b"x" * (limit + 1)),
            ):
                request = Mock(return_value=Response(200, headers, body))
                self.assert_issue(code, fetch, PAGE, mime, request)
                request.assert_called_once_with(PAGE, mime, limit)
            valid = Mock(return_value=Response(200, good, b"a" * limit))
            self.assertEqual(len(fetch(PAGE, mime, valid)[1]), limit)
