"""Device-independent text layout. A device adapter consumes immutable frames."""

import unicodedata
from dataclasses import dataclass
from datetime import date
from typing import Protocol
from urllib.parse import urlsplit

from .brief import Brief
from .transport import Issue

COLUMNS = 32
ROWS = 8
STALE_DAYS = 30


@dataclass(frozen=True)
class Frame:
    lines: tuple[str, ...]
    title_rows: int = 1
    source_url: str | None = None
    page_url: str | None = None
    issue: Issue | None = None
    warning: bool = False


class DeviceAdapter(Protocol):
    def present(self, frame: Frame) -> None: ...


def cells(text: str) -> int:
    return sum(2 if unicodedata.east_asian_width(c) in "WF" else 1
               for c in text if unicodedata.category(c) not in {"Mn", "Me", "Cf"})


def _wrap(text, height):
    """Keep words together when possible. Split unbroken text by display width."""
    lines = []
    line = ""
    width = 0
    for word in text.split():
        if line and width + 1 + cells(word) > COLUMNS:
            lines.append(line)
            line, width = "", 0
        if line:
            line += " "
            width += 1
        for c in word:
            size = cells(c)
            if width + size > COLUMNS:
                lines.append(line)
                line, width = "", 0
            line += c
            width += size
    if line:
        lines.append(line)
    if len(lines) > height:
        lines = lines[:height]
        last = lines[-1]
        while cells(last) >= COLUMNS:
            last = last[:-1]
        lines[-1] = last.rstrip() + "…"
    return lines


def frames(brief: Brief, today: date | None = None) -> tuple[Frame, ...]:
    today = today or date.today()
    title = _wrap(brief.title, 2)
    body = title + _wrap(brief.summary, ROWS - 3 - len(title))
    body.extend([""] * (ROWS - 3 - len(body)))
    result = []
    for proof in brief.evidence:
        host = urlsplit(proof.url).netloc if proof.url else "미상"
        if len(host) > COLUMNS - 5:
            host = "…" + host[-(COLUMNS - 6):]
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
            notes.append("일부 수록")
        footer = [
            f"출처 {host}",
            f"{proof.label} 확인일 {checked or '미상'}",
            " · ".join(notes) if notes else "사이트 제공",
        ]
        result.append(Frame(tuple(body + footer), len(title), proof.url, brief.page_url,
                            warning=bool(notes)))
    return tuple(result)


_HINTS = {
    Issue.MISSING: "명시된 브리프 링크가 없습니다.",
    Issue.UNSUPPORTED: "이 뷰어는 정수 버전 1만 지원합니다.",
    Issue.INVALID: "링크 또는 브리프 데이터를 읽을 수 없습니다.",
    Issue.MISMATCH: "브리프가 가리키는 페이지가 다릅니다.",
    Issue.BLOCKED: "공개 HTTPS 주소와 같은 출처의 링크만 허용합니다.",
    Issue.HTTP: "사이트가 요청을 처리하지 못했습니다.",
    Issue.TIMEOUT: "잠시 후 다시 시도하세요.",
    Issue.NETWORK: "연결 상태 또는 사이트 인증서를 확인하세요.",
    Issue.TOO_LARGE: "페이지 또는 브리프가 읽기 한도를 넘었습니다.",
    Issue.MEDIA: "UTF-8 HTML과 JSON만 읽을 수 있습니다.",
}


def error_frame(issue: Issue) -> Frame:
    lines = [issue.value, ""] + _wrap(_HINTS[issue], 3)
    return Frame(tuple(lines + [""] * (ROWS - len(lines))), issue=issue)


class Console:
    def present(self, frame: Frame) -> None:
        print("+" + "-" * (COLUMNS + 2) + "+")
        for row in frame.lines:
            print("| " + row + " " * (COLUMNS - cells(row)) + " |")
        print("+" + "-" * (COLUMNS + 2) + "+")
        if frame.page_url:
            print("페이지", frame.page_url)
        if frame.source_url:
            print("출처 원문", frame.source_url)
