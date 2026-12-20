"""Fictional, offline publishers. These routes never fall back to the network."""

import json
from dataclasses import dataclass
from pathlib import Path

from .transport import HTML, JSON, Response


@dataclass(frozen=True)
class Sample:
    page: str
    html: str
    endpoint: str
    fields: dict

    def request(self, url: str, mime: str, limit: int) -> Response:
        if url == self.page:
            return Response(200, {"content-type": HTML}, self.html.encode())
        if url == self.endpoint:
            raw = json.dumps({"version": 1, "page_url": self.page} | self.fields, ensure_ascii=False)
            return Response(200, {"content-type": JSON}, raw.encode())
        return Response(404, {})


SAMPLES = {
    "library": Sample(
        "https://books.example/visit/hours",
        """<head><link rel="canonical" href="/visit/hours">
            <link rel="alternate" href="../notes/open.json" type="application/json" id="context-brief">
            </head>""",
        "https://books.example/notes/open.json",
        dict(type="library", title="달빛 도서관",
             summary="평일 저녁 9시까지 엽니다. 반납함은 정문 오른쪽에 있습니다.",
             source_url="https://books.example/guide#hours", checked_on="2026-12-18"),
    ),
    "trail": Sample(
        "https://trails.example/ridge/",
        """<head><link href="https://trails.example/api/card?name=ridge"
             id="context-brief" rel="alternate" type="application/json"></head>""",
        "https://trails.example/api/card?name=ridge",
        dict(type="trail", title="Ridge Trail",
             summary="Follow the blue markers from the lake to the north overlook.",
             source_url="https://parks.example/routes/ridge"),
    ),
}

DEMO_NAMES = (*SAMPLES, "museum")


def sample_for(name: str) -> Sample:
    if name != "museum":
        return SAMPLES[name]
    root = Path(__file__).resolve().parents[1] / "examples" / "museum"
    return Sample(
        "https://museum.example/",
        (root / "index.html").read_text(encoding="utf-8"),
        "https://museum.example/guide.json",
        json.loads((root / "guide.json").read_text(encoding="utf-8")),
    )
