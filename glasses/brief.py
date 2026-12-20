"""Discovery and validation of the experimental v1 publisher profile."""

import json
import re
import unicodedata
from dataclasses import dataclass
from datetime import date
from html.parser import HTMLParser

from .transport import HTML, JSON, BriefError, Issue, Request, checked_url, fetch


@dataclass(frozen=True)
class Evidence:
    label: str
    url: str | None
    checked_on: date | None
    heading: str | None = None
    content: str | None = None


@dataclass(frozen=True)
class Brief:
    page_url: str
    kind: str
    title: str
    summary: str
    evidence: tuple[Evidence, ...]
    partial: bool = False
    snapshot_date: date | None = None

    @property
    def sources(self) -> tuple[Evidence, ...]:
        """Only linked records are navigable. Two facts may cite the same URL."""
        return tuple(item for item in self.evidence if item.url is not None)


class _EndHead(Exception):
    """Stop the parser before it consumes the untrusted body."""


class _Head(HTMLParser):
    """Accept metadata only. No script evaluation or subresource loading."""

    def __init__(self):
        super().__init__()
        self.skip = []
        self.links = {}

    def handle_starttag(self, tag, attrs):
        if tag in {"template", "noscript", "script", "style", "title"}:
            self.skip.append(tag)
            return
        if self.skip or tag in {"html", "head", "meta", "basefont", "bgsound"}:
            return
        if tag not in {"base", "link"}:
            raise _EndHead
        fields = dict(attrs)
        rel = (fields.get("rel") or "").lower().split()
        if tag == "base" and "href" in fields:
            key = "base"
        elif tag == "link" and "canonical" in rel:
            key = "canonical"
        elif (tag == "link" and fields.get("id") == "context-brief" and "alternate" in rel
              and (fields.get("type") or "").strip().lower() == JSON):
            key = "brief"
        else:
            return
        if key in self.links or len(fields) != len(attrs) or not fields.get("href"):
            raise BriefError(Issue.INVALID)
        self.links[key] = fields["href"]

    def handle_data(self, data):
        if not self.skip and data.strip():
            raise _EndHead

    def handle_endtag(self, tag):
        if self.skip:
            if tag == self.skip[-1]:
                self.skip.pop()
        elif tag in {"head", "html", "body"}:
            raise _EndHead


def discover(page_url: str, html: str) -> tuple[str, str]:
    head = _Head()
    try:
        head.feed(html)
        head.close()
    except _EndHead:
        pass
    except (ValueError, AssertionError) as exc:
        raise BriefError(Issue.INVALID) from exc
    links = head.links
    if "brief" not in links:
        raise BriefError(Issue.MISSING)
    base = checked_url(links["base"], base=page_url) if "base" in links else page_url
    canonical = checked_url(links["canonical"], base=base) if "canonical" in links else page_url
    return canonical, checked_url(links["brief"], base=base)


def _unique(pairs):
    obj = dict(pairs)
    if len(obj) != len(pairs):
        raise BriefError(Issue.INVALID)
    return obj


def _invalid_constant(_):
    raise BriefError(Issue.INVALID)


def _text(value, limit):
    if not isinstance(value, str) or len(value) > limit:
        raise BriefError(Issue.INVALID)
    value = unicodedata.normalize("NFC", " ".join(value.split()))
    if not any(unicodedata.category(c)[0] in "LNPS" for c in value):
        raise BriefError(Issue.INVALID)
    if any(unicodedata.category(c) in {"Cc", "Cs", "Cf"} and c != "\u200d" for c in value):
        raise BriefError(Issue.INVALID)
    return value


def _day(value):
    if value is None:
        return None
    if not isinstance(value, str) or not re.fullmatch(r"[0-9]{4}-[0-9]{2}-[0-9]{2}", value):
        raise BriefError(Issue.INVALID)
    try:
        return date.fromisoformat(value)
    except ValueError as exc:
        raise BriefError(Issue.INVALID) from exc


def _record(value):
    if not isinstance(value, dict):
        raise BriefError(Issue.INVALID)
    return value


def _optional_text(value, limit):
    if value is None or (isinstance(value, str) and not value.strip()):
        return None
    return _text(value, limit)


def _proof(label, record, date_field="checked_on", *, heading=None, content=None):
    source = _record(record).get("source_url")
    if source is not None:
        if not isinstance(source, str) or not source:
            raise BriefError(Issue.INVALID)
        source = checked_url(source, keep_fragment=True)
    return Evidence(label, source, _day(record.get(date_field)), heading, content)


def _story(label, record):
    title = _optional_text(_record(record).get("title"), 500)
    return _proof(label, record, "verified_on", heading=label if title else None, content=title)


def _topic(number, record):
    topic = _optional_text(_record(record).get("topic"), 500)
    question = _optional_text(record.get("question"), 4096)
    excerpt = _optional_text(record.get("excerpt"), 4096)
    text = "\n".join(part for part in (question, excerpt) if part)
    return _proof(f"문답 {number}", record, heading=topic if text else None, content=text or topic)


def _evidence(data, kind):
    # Dates always travel with their own record, never with another item's URL.
    items = []
    if kind in {"town", "zone"} and data.get("stage") is not None:
        stage = _record(data["stage"])
        items.append(_proof("단계", stage, content=_optional_text(stage.get("value"), 500)))
    if kind == "news":
        for key, label in (("official", "공식 소식"), ("media", "언론 보도")):
            feed = data.get(key)
            if feed is not None:
                latest = _record(feed).get("latest")
                if latest is not None:
                    items.append(_story(label, latest))
                elif feed.get("source_url") is not None:
                    items.append(_proof(label + " 목록", feed))
    if kind == "qa":
        topics = data.get("topics")
        if topics is not None:
            if not isinstance(topics, list) or len(topics) > 64:
                raise BriefError(Issue.INVALID)
            for number, topic in enumerate(topics, 1):
                items.append(_topic(number, topic))

    if not items or any(data.get(k) is not None for k in ("source_url", "checked_on", "verified_on")):
        label = "수록본" if kind in {"map", "town", "zone"} else "본문"
        field = "checked_on" if "checked_on" in data else "verified_on"
        items.append(_proof(label, data, field))
    if kind in {"town", "zone"} and data.get("recent_official") is not None:
        items.append(_story("관련 소식", data["recent_official"]))
    return tuple(items)


def parse_brief(raw: str, canonical: str) -> Brief:
    try:
        data = _record(json.loads(raw, object_pairs_hook=_unique, parse_constant=_invalid_constant))
    except (ValueError, RecursionError) as exc:
        raise BriefError(Issue.INVALID) from exc
    version = data.get("version")
    if type(version) is not int:
        raise BriefError(Issue.INVALID)
    if version != 1:
        raise BriefError(Issue.UNSUPPORTED)
    page = _text(data.get("page_url"), 4096)
    if "#" in page or checked_url(page) != canonical:
        raise BriefError(Issue.MISMATCH)
    kind = _text(data.get("type"), 80)
    return Brief(canonical, kind, _text(data.get("title"), 500), _text(data.get("summary"), 4096),
                 _evidence(data, kind), data.get("coverage") == "partial", _day(data.get("snapshot_date")))


def read_brief(url: str, request: Request | None = None) -> Brief:
    stage = "html"
    try:
        page, html = fetch(url, HTML, request)
        stage = "discovery"
        canonical, link = discover(page, html)
        stage = "json"
        _, raw = fetch(link, JSON, request)
        stage = "validation"
        return parse_brief(raw, canonical)
    except BriefError as exc:
        exc.stage = stage
        raise
