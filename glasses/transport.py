"""Bounded, credential-free HTTPS reads. Only this module opens connections."""

import http.client
import ipaddress
import re
import socket
import ssl
import threading
import time
from concurrent.futures import Future
from dataclasses import dataclass
from enum import Enum
from typing import Callable
from urllib.parse import quote, urljoin, urlsplit, urlunsplit

HTML = "text/html"
JSON = "application/json"
LIMITS = {HTML: 512 * 1024, JSON: 64 * 1024}
REDIRECTS = {301, 302, 303, 307, 308}
MAX_REDIRECTS = 3
TIMEOUT = 8.0


class Issue(Enum):
    MISSING = "브리프 없음"
    UNSUPPORTED = "지원하지 않는 버전"
    INVALID = "잘못된 데이터"
    MISMATCH = "페이지 불일치"
    BLOCKED = "안전 정책으로 차단"
    HTTP = "HTTP 응답 오류"
    TIMEOUT = "응답 시간 초과"
    NETWORK = "네트워크 연결 실패"
    TLS = "서버 인증서 확인 실패"
    TOO_LARGE = "응답 크기 초과"
    MEDIA = "지원하지 않는 응답 형식"


class BriefError(Exception):
    def __init__(self, code: Issue, *, status: int | None = None, reason: str | None = None):
        super().__init__(code.value)
        self.code = code
        self.status = status
        self.reason = reason
        self.stage: str | None = None


_REQUEST_ERRORS = (OSError, http.client.HTTPException, ValueError, OverflowError)


def _request_error(exc, status=None):
    if isinstance(exc, TimeoutError):
        code = Issue.TIMEOUT
    elif isinstance(exc, ssl.SSLCertVerificationError):
        code = Issue.TLS
    else:
        code = Issue.NETWORK
    return BriefError(code, status=status, reason="body_read" if status is not None else None)


def _public(address):
    ip = ipaddress.ip_address(address)
    # Also exclude multicast and transition ranges that can embed other addresses.
    if not ip.is_global or ip.is_multicast or ip.is_reserved or (
        ip.version == 6 and (ip not in ipaddress.ip_network("2000::/3") or ip.sixtofour or ip.teredo)
    ):
        raise BriefError(Issue.BLOCKED)
    return ip


def checked_url(value: str, *, base: str | None = None, keep_fragment=False) -> str:
    """Normalize a public HTTPS URL. References may not leave their base origin."""
    if not isinstance(value, str) or not value or len(value) > 4096 or re.search(
        r'[\s\x00-\x1f\x7f-\x9f\\<>"\u200b-\u200f\u202a-\u202e\u2066-\u2069]|%(?![a-fA-F0-9]{2})', value
    ):
        raise BriefError(Issue.BLOCKED)
    try:
        raw = urlsplit(value)
        if (raw.scheme and not raw.netloc) or value.startswith("///"):
            raise BriefError(Issue.BLOCKED)
        parts = urlsplit(urljoin(base, value) if base else value)
        host = parts.hostname
        if (parts.scheme != "https" or not host or parts.username is not None
                or parts.port not in (None, 443) or "%" in host or not host.isascii()):
            raise BriefError(Issue.BLOCKED)
        try:
            literal = ipaddress.ip_address(host)
        except ValueError:
            labels = host.split(".")
            if (len(host) > 253 or len(labels) < 2 or labels[-1] in {"localhost", "local", "internal"}
                    or re.fullmatch(r"(?:0x[\da-f]+|\d+)", labels[-1])
                    or any(not re.fullmatch(r"[a-z0-9](?:[a-z0-9-]{0,61}[a-z0-9])?", s) for s in labels)):
                raise BriefError(Issue.BLOCKED)
        else:
            ip = _public(literal)
            host = f"[{ip}]" if ip.version == 6 else str(ip)
        if parts.netloc.lower() not in (host, host + ":443"):
            raise BriefError(Issue.BLOCKED)
        if base and host != urlsplit(base).netloc:
            raise BriefError(Issue.BLOCKED)
        safe = "/%:@!$&'()*+,;=-._~"
        return urlunsplit(("https", host, quote(parts.path or "/", safe),
                           quote(parts.query, safe + "?"), quote(parts.fragment, safe + "?") if keep_fragment else ""))
    except ValueError as exc:
        raise BriefError(Issue.BLOCKED) from exc


@dataclass(frozen=True)
class Response:
    status: int
    headers: dict[str, str]
    body: bytes = b""


Request = Callable[[str, str, int], Response]


class _PublicConnection(http.client.HTTPSConnection):
    def __init__(self, hostname):
        super().__init__(hostname, port=443, timeout=TIMEOUT)
        self.deadline = time.monotonic() + TIMEOUT
        self.stream = None

    def connect(self):
        # Validate the entire result, then dial a numeric address. Never resolve
        # the name a second time. Host, SNI and certificate checks use the name.
        answers = socket.getaddrinfo(self.host, 443, type=socket.SOCK_STREAM)
        ips = list(dict.fromkeys(_public(address[0]) for *_, address in answers))
        if not ips:
            raise OSError("DNS")
        for index, ip in enumerate(ips):
            remaining = self.deadline - time.monotonic()
            if remaining <= 0:
                raise TimeoutError
            family = socket.AF_INET6 if ip.version == 6 else socket.AF_INET
            with socket.socket(family, socket.SOCK_STREAM) as tcp:
                tcp.settimeout(remaining / (len(ips) - index))
                try:
                    tcp.connect((str(ip), 443))
                except OSError:
                    if index + 1 == len(ips):
                        raise
                    continue
                tcp.settimeout(remaining)
                self.sock = self._context.wrap_socket(tcp, server_hostname=self.host)
                self.stream = self.sock
                return


def _https(url: str, mime: str, limit: int) -> Response:
    parts = urlsplit(url)
    path = parts.path + ("?" + parts.query if parts.query else "")
    connection = _PublicConnection(parts.hostname)
    result = Future()
    status = None

    def exchange():
        nonlocal status
        try:
            connection.request("GET", path, headers={"Accept": mime, "Accept-Encoding": "identity",
                                                     "Connection": "close", "User-Agent": "glasses-search/1"})
            with connection.getresponse() as reply:
                # Headers can be rejected or the body can time out before a Response exists.
                status = reply.status
                headers = {}
                for key, value in reply.getheaders():
                    key = key.lower()
                    if key in headers and key in {"location", "content-type", "content-length", "content-encoding"}:
                        raise BriefError(Issue.INVALID, status=status, reason="duplicate_header")
                    headers[key] = value
                if reply.status == 200 and reply.length is not None and reply.length > limit:
                    raise BriefError(Issue.TOO_LARGE, status=status, reason="declared_too_large")
                body = reply.read(limit + 1) if reply.status == 200 else b""
                result.set_result(Response(reply.status, headers, body))
        except Exception as exc:
            result.set_exception(exc)
        finally:
            connection.close()

    # Socket timeouts alone do not bound DNS or a peer dripping headers.
    threading.Thread(target=exchange, daemon=True).start()
    try:
        return result.result(timeout=TIMEOUT)
    except _REQUEST_ERRORS as exc:
        failure = _request_error(exc, status)
        if isinstance(exc, TimeoutError) and connection.stream:
            try:
                connection.stream.shutdown(socket.SHUT_RDWR)
            except OSError:
                pass
        raise failure from exc


def measured_request(log: list, request: Request | None = None) -> Request:
    """Record each HTTP exchange, including failed attempts, without retaining URLs."""
    def measure(url, mime, limit):
        step = {"resource": "html" if mime == HTML else "json", "status": None}
        start = time.perf_counter()
        try:
            response = (request or _https)(url, mime, limit)
            step.update(status=response.status, bytes=len(response.body))
            return response
        except BriefError as exc:
            step["status"] = exc.status
            raise
        finally:
            step["ms"] = round((time.perf_counter() - start) * 1000)
            log.append(step)

    return measure


def fetch(url: str, mime: str, request: Request | None = None) -> tuple[str, str]:
    """Return the final URL and strict UTF-8 text, including for fixture transports."""
    url = checked_url(url)
    limit = LIMITS[mime]
    for hop in range(MAX_REDIRECTS + 1):
        try:
            reply = (request or _https)(url, mime, limit)
        except _REQUEST_ERRORS as exc:
            raise _request_error(exc) from exc
        headers = reply.headers
        if reply.status in REDIRECTS:
            if hop == MAX_REDIRECTS:
                raise BriefError(Issue.HTTP, reason="redirect_limit")
            if not headers.get("location"):
                raise BriefError(Issue.HTTP, reason="missing_location")
            url = checked_url(headers["location"], base=url)
            continue
        if reply.status != 200:
            raise BriefError(Issue.HTTP)
        if len(reply.body) > limit:
            raise BriefError(Issue.TOO_LARGE, reason="body_too_large")
        length = headers.get("content-length")
        if length is not None and length.strip() != str(len(reply.body)):
            raise BriefError(Issue.NETWORK, reason="length_mismatch")
        media, *params = headers.get("content-type", "").lower().split(";")
        if (media.strip() != mime or headers.get("content-encoding", "identity").lower() != "identity"
                or any(p.strip().startswith("charset") and
                       not re.fullmatch(r'\s*charset\s*=\s*"?utf-8"?\s*', p) for p in params)):
            raise BriefError(Issue.MEDIA)
        try:
            return url, reply.body.decode("utf-8-sig")
        except UnicodeDecodeError as exc:
            raise BriefError(Issue.INVALID, reason="invalid_utf8") from exc
