"""Device-independent text layout. A device adapter consumes immutable frames."""

import unicodedata
from dataclasses import dataclass, replace
from datetime import date
from itertools import zip_longest
from typing import Protocol
from urllib.parse import urlsplit

from .brief import Brief, Evidence
from .transport import Issue

SCREENS = {"24x6": (24, 6), "32x8": (32, 8), "40x10": (40, 10)}
DEFAULT_SIZE = "32x8"
COLUMNS, ROWS = SCREENS[DEFAULT_SIZE]
STALE_DAYS = 30


@dataclass(frozen=True)
class Frame:
    lines: tuple[str, ...]
    title_rows: int = 1
    source_url: str | None = None
    page_url: str | None = None
    issue: Issue | None = None
    warning: bool = False
    columns: int = COLUMNS
    page: int = 1
    page_count: int = 1


class DeviceAdapter(Protocol):
    def present(self, frame: Frame) -> None: ...


def cells(text: str) -> int:
    return sum(2 if unicodedata.east_asian_width(c) in "WF" else 1
               for c in text if unicodedata.category(c) not in {"Mn", "Me", "Cf"})


def _wrap(text, columns):
    """Keep words together when possible. Split unbroken text by display width."""
    lines = []
    line = ""
    width = 0
    for word in text.split():
        if line and width + 1 + cells(word) > columns:
            lines.append(line)
            line, width = "", 0
        if line:
            line += " "
            width += 1
        for c in word:
            size = cells(c)
            if width + size > columns:
                lines.append(line)
                line, width = "", 0
            line += c
            width += size
    if line:
        lines.append(line)
    return lines


def _clip(text, columns):
    if cells(text) <= columns:
        return text
    width = 0
    for i, char in enumerate(text):
        width += cells(char)
        if width >= columns:
            return text[:i].rstrip() + "…"


def _footer(brief, proof, columns, today):
    host = urlsplit(proof.url).netloc if proof.url else "미상"
    if len(host) > columns - 5:
        host = "…" + host[-(columns - 6):]
    checked = proof.checked_on
    notes = []
    if not checked and brief.snapshot_date:
        notes.append(f"기준일 {brief.snapshot_date}")
    elif not proof.url or not checked:
        notes.append("미확인")
    if checked:
        age = (today - checked).days
        if age < 0:
            notes.append("미래 날짜")
        elif age > STALE_DAYS:
            notes.append("오래됨")
    if brief.partial:
        notes.append("일부" if columns < 32 else "일부 수록")
    date_line = f"확인일 {checked or '미상'}"
    label = proof.label
    if columns < 32:
        label = label.replace(" 소식", "").replace(" 보도", "").replace("문답 ", "문답")
    label = _clip(label, columns - cells(date_line) - 1)
    divider = "·" if columns < 32 else " · "
    return (f"출처 {host}", f"{label} {date_line}", divider.join(notes) or "사이트 제공"), bool(notes)


def _pages(brief: Brief, proof: Evidence, today: date, size: str):
    """Lay out one record independently, clipping only its heading."""
    columns, rows = SCREENS[size]
    title = _wrap(proof.heading or brief.title, columns)
    max_title = 1 if rows == 6 else 2
    if len(title) > max_title:
        title = title[:max_title - 1] + [_clip(" ".join(title[max_title - 1:]), columns)]
    height = rows - 3 - len(title)
    lines = [line for part in (proof.content or brief.summary).splitlines()
             for line in _wrap(part, columns)]
    count = (len(lines) + height - 1) // height
    footer, warning = _footer(brief, proof, columns, today)
    for i in range(count):
        body = title + lines[i * height:(i + 1) * height]
        body.extend([""] * (rows - 3 - len(body)))
        yield Frame(tuple(body) + footer, len(title), proof.url, brief.page_url,
                    warning=warning, columns=columns, page=i + 1, page_count=count)


def reading(brief: Brief, today: date | None = None, *, size=DEFAULT_SIZE):
    """Return unlinked page text and one independently paginated sequence per source."""
    today = today or date.today()
    sources = tuple(tuple(_pages(brief, item, today, size)) for item in brief.sources)
    unlinked = [item for item in brief.evidence if item.url is None]
    # Keep the original summary accessible when every item has its own text.
    if all(item.content for item in brief.evidence):
        unlinked.insert(0, Evidence("페이지", None, None))
    overview = tuple(frame for item in unlinked for frame in _pages(brief, item, today, size))
    if len(unlinked) > 1:
        overview = tuple(replace(frame, page=i, page_count=len(overview))
                         for i, frame in enumerate(overview, 1))
    return overview, sources


def page_starts(pages: tuple[Frame, ...]) -> list[int]:
    """Offsets in the body text, independent of wrapping and repeated headings."""
    starts = [0]
    for frame in pages[:-1]:
        # Wrapping can drop spaces at line breaks, so count only non-space text.
        body = frame.lines[frame.title_rows:-3]
        starts.append(starts[-1] + sum(len(line.replace(" ", "")) for line in body))
    return starts


def paginate(brief: Brief, today: date | None = None, *, size=DEFAULT_SIZE):
    """Group records by page number, omitting records that have already ended."""
    today = today or date.today()
    records = brief.evidence or (Evidence("페이지", None, None),)
    for group in zip_longest(*(_pages(brief, item, today, size) for item in records)):
        yield tuple(frame for frame in group if frame is not None)


def frames(brief: Brief, today: date | None = None) -> tuple[Frame, ...]:
    """Default glance view, one frame per source."""
    return next(paginate(brief, today))


_HINTS = {
    Issue.MISSING: "명시된 브리프 링크가 없습니다.",
    Issue.UNSUPPORTED: "이 뷰어는 정수 버전 1만 지원합니다.",
    Issue.INVALID: "링크 또는 브리프 데이터를 읽을 수 없습니다.",
    Issue.MISMATCH: "브리프가 가리키는 페이지가 다릅니다.",
    Issue.BLOCKED: "공개 HTTPS 주소와 같은 출처의 링크만 허용합니다.",
    Issue.HTTP: "사이트가 요청을 처리하지 못했습니다.",
    Issue.TIMEOUT: "잠시 후 다시 시도하세요.",
    Issue.NETWORK: "연결 상태 또는 사이트 인증서를 확인하세요.",
    Issue.TLS: "서버 인증서를 신뢰할 수 없어 연결을 중단했습니다.",
    Issue.TOO_LARGE: "페이지 또는 브리프가 읽기 한도를 넘었습니다.",
    Issue.MEDIA: "UTF-8 HTML과 JSON만 읽을 수 있습니다.",
}


def error_frame(issue: Issue, size=DEFAULT_SIZE) -> Frame:
    columns, rows = SCREENS[size]
    lines = [issue.value, ""] + _wrap(_HINTS[issue], columns)
    return Frame(tuple(lines + [""] * (rows - len(lines))), issue=issue, columns=columns)


class Console:
    def present(self, frame: Frame) -> None:
        if frame.page_count > 1:
            print(f"요약 {frame.page} / {frame.page_count}")
        print("+" + "-" * (frame.columns + 2) + "+")
        for row in frame.lines:
            print("| " + row + " " * (frame.columns - cells(row)) + " |")
        print("+" + "-" * (frame.columns + 2) + "+")
        if frame.page_url:
            print("페이지", frame.page_url)
        if frame.source_url:
            print("출처 원문", frame.source_url)
