"""Run the desktop simulator or render a page to the terminal."""

import argparse
import sys

from .brief import read_brief
from .check import check_pages
from .display import DEFAULT_SIZE, SCREENS, Console, DeviceAdapter, error_frame, paginate
from .samples import DEMO_NAMES, sample_for
from .transport import BriefError


def show(url, adapter: DeviceAdapter, request=None, size=DEFAULT_SIZE) -> int:
    try:
        brief = read_brief(url, request)
    except BriefError as exc:
        adapter.present(error_frame(exc.code, size))
        return 1
    for number, group in enumerate(paginate(brief, size=size)):
        # Show each source once without repeating every page for every source.
        for frame in group if number == 0 else group[:1]:
            adapter.present(frame)
    return 0


def main(argv=None):
    parser = argparse.ArgumentParser(description="페이지 브리프를 읽습니다. 인자 없이 실행하면 로컬 시뮬레이터가 열립니다.")
    group = parser.add_mutually_exclusive_group()
    group.add_argument("url", nargs="?", help="공개 HTTPS 페이지 URL")
    group.add_argument("--demo", choices=DEMO_NAMES, help="오프라인 예시")
    group.add_argument("--check", metavar="URL", nargs="+", help="공개 페이지별 연동 결과와 소요 시간을 JSON으로 출력")
    parser.add_argument("--size", choices=SCREENS, default=DEFAULT_SIZE, help="화면 크기 (기본 32x8)")
    args = parser.parse_args(argv)
    if args.check:
        return check_pages(args.check)
    if args.demo:
        sample = sample_for(args.demo)
        print("오프라인 예시 · 시뮬레이터")
        return show(sample.page, Console(), sample.request, args.size)
    if args.url is not None:
        return show(args.url, Console(), size=args.size)
    try:
        from .simulator import run
    except ImportError:
        parser.error("Tk를 사용할 수 없습니다. URL 또는 --demo library 로 콘솔에서 실행하세요.")
    return run(args.size)


if __name__ == "__main__":
    if hasattr(sys.stdout, "reconfigure") and not sys.stdout.isatty():
        sys.stdout.reconfigure(encoding="utf-8")
    sys.exit(main())
