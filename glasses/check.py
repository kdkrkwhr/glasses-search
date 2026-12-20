"""Opt-in checks use the same URL policy and v1 reader as the simulator."""

import json
from time import perf_counter
from urllib.parse import urlsplit

from .brief import read_brief
from .transport import BriefError, Request, checked_url, measured_request


def inspect_page(url: str, request: Request | None = None) -> dict:
    started = perf_counter()
    report = {"requests": []}
    try:
        report["host"] = urlsplit(checked_url(url)).hostname
        brief = read_brief(url, measured_request(report["requests"], request))
        report.update(result="OK", type=brief.kind, sources=len(brief.sources))
    except BriefError as exc:
        report.update(result=exc.code.name, message=exc.code.value, stage=exc.stage or "input")
        if exc.reason:
            report["reason"] = exc.reason
    report["total_ms"] = round((perf_counter() - started) * 1000)
    return report


def check_pages(urls: list[str]) -> int:
    failed = False
    for index, url in enumerate(urls, 1):
        report = inspect_page(url)
        failed |= report["result"] != "OK"
        print(json.dumps({"index": index, **report}, ensure_ascii=False), flush=True)
    return int(failed)
