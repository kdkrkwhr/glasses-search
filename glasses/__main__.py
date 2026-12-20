"""Run the desktop simulator or render a page to the terminal."""

import argparse
import sys

from .brief import read_brief
from .display import Console, DeviceAdapter, error_frame, frames
from .samples import SAMPLES
from .transport import BriefError


def show(url, adapter: DeviceAdapter, request=None) -> int:
    try:
        brief = read_brief(url, request)
    except BriefError as exc:
        adapter.present(error_frame(exc.code))
        return 1
    for frame in frames(brief):
        adapter.present(frame)
    return 0


def main(argv=None):
    parser = argparse.ArgumentParser(description="페이지 브리프를 읽습니다. 인자 없이 실행하면 로컬 시뮬레이터가 열립니다.")
    group = parser.add_mutually_exclusive_group()
    group.add_argument("url", nargs="?", help="공개 HTTPS 페이지 URL")
    group.add_argument("--demo", choices=SAMPLES, help="오프라인 예시")
    args = parser.parse_args(argv)
    if args.demo:
        sample = SAMPLES[args.demo]
        print("오프라인 예시 · 시뮬레이터")
        return show(sample.page, Console(), sample.request)
    if args.url is not None:
        return show(args.url, Console())
    try:
        from .simulator import run
    except ImportError:
        parser.error("Tk를 사용할 수 없습니다. URL 또는 --demo library 로 콘솔에서 실행하세요.")
    return run()


if __name__ == "__main__":
    if hasattr(sys.stdout, "reconfigure") and not sys.stdout.isatty():
        sys.stdout.reconfigure(encoding="utf-8")
    sys.exit(main())
