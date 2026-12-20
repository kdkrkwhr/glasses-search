import io
import json
import unittest
from contextlib import redirect_stdout
from concurrent.futures import Future
from datetime import date, timedelta
from unittest.mock import Mock, patch

from glasses.__main__ import main, show
from glasses.brief import Brief, Evidence, parse_brief, read_brief
from glasses.check import inspect_page
from glasses.display import COLUMNS, ROWS, SCREENS, cells, error_frame, frames, paginate, reading
from glasses.samples import SAMPLES, Sample, sample_for
from glasses.transport import BriefError, Issue
from tests.moatown_fixtures import PAGES

TODAY = date(2026, 12, 20)
SOURCE = "https://archive.example/news/9#p1"


def card(checked=TODAY, url=SOURCE, **changes):
    values = dict(page_url="https://publisher.example/", title="하늘 도서관", kind="library",
                  summary="오늘은 오후 6시에 닫습니다.", evidence=(Evidence("본문", url, checked),))
    return Brief(**(values | changes))


def public_pages(kind):
    raw = PAGES[kind][1]
    return frames(parse_brief(raw, json.loads(raw)["page_url"]), TODAY)


def example(**changes):
    fields = dict(type="note", title="일반 페이지", summary="페이지 전체 요약") | changes
    return Sample("https://library.example/",
                  '<link id="context-brief" href="brief" rel="alternate" type="application/json">',
                  "https://library.example/brief", fields)


def compact(text):
    return "".join(text.split())


def body(frame):
    return compact("".join(frame.lines[frame.title_rows:-3]))


class LayoutTests(unittest.TestCase):
    def assert_fits(self, frame):
        self.assertEqual(len(frame.lines), ROWS)
        for line in frame.lines:
            self.assertLessEqual(cells(line), COLUMNS, line)

    def test_r3_unknown_never_promoted_to_verified(self):
        frame, = frames(card(None, None), TODAY)
        self.assertEqual(frame.lines[5:7], ("출처 미상", "본문 확인일 미상"))
        self.assertIsNone(frame.source_url)
        self.assertEqual(frame.page_url, "https://publisher.example/")
        self.assertTrue(frame.warning)
        self.assertNotIn(str(TODAY), "".join(frame.lines))
        frame, = frames(card(TODAY, None), TODAY)
        self.assertTrue(frame.warning)
        self.assertIn(str(TODAY), frame.lines[6])

    def test_r3_date_threshold_and_future(self):
        for days, note in ((30, "사이트 제공"), (31, "오래됨"), (-1, "미래 날짜")):
            day = TODAY - timedelta(days=days)
            frame, = frames(card(day), TODAY)
            self.assertIn(str(day), frame.lines[6])
            self.assertIn(note, frame.lines[7])
            self.assertEqual(frame.warning, days != 30)

    def test_r3_scoped_dates_on_lens(self):
        frame, = public_pages("map")
        self.assertEqual(frame.lines[6], "수록본 확인일 미상")
        self.assertIn("기준일 2026-12-19", frame.lines[7])
        self.assertIn("일부 수록", frame.lines[7])
        self.assertTrue(frame.warning)
        self.assertEqual(public_pages("town")[0].lines[6], "단계 확인일 2026-12-10")
        self.assertEqual(public_pages("news")[1].lines[6], "언론 보도 확인일 2026-12-19")
        self.assertEqual(public_pages("qa")[2].lines[6], "문답 3 확인일 2026-11-30")
        for kind in PAGES:
            for frame in public_pages(kind):
                self.assert_fits(frame)

    def test_r4_distinct_failures_without_stale_links(self):
        headings = set()
        for code in Issue:
            frame = error_frame(code)
            self.assert_fits(frame)
            headings.add(frame.lines[0])
            self.assertIsNone(frame.source_url)
            self.assertIsNone(frame.page_url)
        self.assertEqual(len(headings), len(Issue))

    def test_r6_text_width_clipping_and_preserved_provenance(self):
        self.assertEqual(cells("한A界e\u0301"), 6)
        url = "https://" + "a"*56 + ".example/proof#p1"
        for word in ("⛺한글✨", "Ａ한語", "Cafe\u0301", "W", "🍀"):
            frame, = frames(card(title=word*90, summary=word*200, url=url), TODAY)
            self.assert_fits(frame)
            self.assertTrue(frame.lines[1].endswith("…"))
            self.assertGreater(frame.page_count, 1)
            self.assertTrue(frame.lines[5].endswith(".example"))
            self.assertEqual(frame.source_url, url)
            self.assertEqual(frame.lines[6], "본문 확인일 2026-12-20")

    def test_r6_device_boundary_and_plain_text(self):
        device = Mock()
        sample = SAMPLES["library"]
        self.assertEqual(show(sample.page, device, sample.request), 0)
        device.present.assert_called_once_with(frames(read_brief(sample.page, sample.request))[0])
        self.assertEqual(show("data:text/html,ignored", device), 1)
        device.present.assert_called_with(error_frame(Issue.BLOCKED))
        frame, = frames(card(title="<script>1</script>"), TODAY)
        self.assertEqual(frame.lines[0], "<script>1</script>")

    def test_r6_console_offline(self):
        for sample in SAMPLES:
            output = io.StringIO()
            with redirect_stdout(output):
                self.assertEqual(main(["--demo", sample]), 0)
            text = output.getvalue()
            self.assertIn("오프라인 예시", text)
            self.assertIn(SAMPLES[sample].fields["title"], text)
            self.assertIn(SAMPLES[sample].fields["source_url"], text)

    def test_r9_all_pages_fit_without_summary_loss(self):
        proofs = (Evidence("문답 10", SOURCE, TODAY), Evidence("언론 보도", None, TODAY + timedelta(days=1)))
        for size, (cols, rows) in SCREENS.items():
            for summary in ("읽기 시험입니다. " * 32, "W" * 4096, "가A界e\u0301" * 130):
                brief = card(title="큰 제목 " * 32, summary=summary, evidence=proofs, partial=True)
                groups = tuple(paginate(brief, TODAY, size=size))
                self.assertGreater(len(groups), 1)
                reconstructed = []
                for i, group in enumerate(groups, 1):
                    self.assertEqual(len(group), len(proofs))
                    for proof, frame in zip(proofs, group):
                        self.assertEqual((frame.columns, len(frame.lines)), (cols, rows))
                        self.assertTrue(all(cells(row) <= cols for row in frame.lines), frame.lines)
                        self.assertEqual((frame.page, frame.page_count), (i, len(groups)))
                        self.assertEqual(frame.source_url, proof.url)
                        self.assertIn(str(proof.checked_on), frame.lines[-2])
                        self.assertIn("일부", frame.lines[-1])
                    self.assertIn("10", group[0].lines[-2])
                    reconstructed.extend(group[0].lines[group[0].title_rows:-3])
                self.assertEqual("".join(reconstructed).replace(" ", ""), summary.replace(" ", ""))
            for issue in Issue:
                frame = error_frame(issue, size)
                self.assertEqual(len(frame.lines), rows)
                self.assertTrue(all(cells(line) <= cols for line in frame.lines), frame.lines)

    def test_r9_console_can_reach_the_last_page(self):
        output = io.StringIO()
        with redirect_stdout(output):
            self.assertEqual(main(["--demo", "museum", "--size", "24x6"]), 0)
        self.assertIn("요약 5 / 5", output.getvalue())
        self.assertIn("테이블이 있습니다.", output.getvalue())

    def test_r12_check_and_reader_count_records_with_links_only(self):
        topics = [
            {"question": "링크 없음", "checked_on": "2026-12-01"},
            {"question": "첫 질문", "source_url": SOURCE},
            {"question": "두 번째 질문", "source_url": SOURCE, "checked_on": "2026-12-10"},
        ]
        for count in range(3):
            sample = example(type="qa", topics=topics[:count + 1])
            brief = read_brief(sample.page, sample.request)
            overview, sources = reading(brief, TODAY)
            self.assertEqual(inspect_page(sample.page, sample.request)["sources"], count)
            self.assertEqual(len(sources), count)
            self.assertTrue(all(f.source_url is None for f in overview))
            self.assertEqual([body(f) for f in overview],
                             [compact(sample.fields["summary"]), compact(topics[0]["question"])])
            for pages, item in zip(sources, topics[1:]):
                self.assertEqual(pages[0].source_url, SOURCE)
                self.assertEqual(body(pages[0]), compact(item["question"]))
                self.assertIn(item.get("checked_on", "미상"), pages[0].lines[-2])

    def test_r13_each_news_source_keeps_its_entire_headline_and_own_date(self):
        articles = (
            {"title": "공식 발표", "source_url": SOURCE, "verified_on": "2026-12-18"},
            {"title": "긴 기사 제목 " * 23 + "마지막", "source_url": "https://press.example/post",
             "verified_on": "2026-12-15"},
        )
        sample = example(type="news", official={"latest": articles[0]}, media={"latest": articles[1]})
        for size, (cols, rows) in SCREENS.items():
            with self.subTest(size=size):
                device = Mock()
                self.assertEqual(show(sample.page, device, sample.request, size), 0)
                shown = [call.args[0] for call in device.present.call_args_list]
                for item in articles:
                    selected = [f for f in shown if f.source_url == item["source_url"]]
                    self.assertTrue(selected)
                    self.assertEqual("".join(map(body, selected)), compact(item["title"]))
                    self.assertEqual([f.page for f in selected], list(range(1, len(selected) + 1)))
                    for frame in selected:
                        self.assertEqual(frame.page_count, len(selected))
                        self.assertEqual(len(frame.lines), rows)
                        self.assertTrue(all(cells(row) <= cols for row in frame.lines))
                        self.assertIn(item["verified_on"], frame.lines[-2])

    def test_r13_qa_question_excerpt_and_topic_travel_with_their_source(self):
        raw = PAGES["qa"][1]
        data = json.loads(raw)
        brief = parse_brief(raw, data["page_url"])
        for size in SCREENS:
            shown = [frame for group in paginate(brief, TODAY, size=size) for frame in group]
            for topic in data["topics"]:
                selected = [f for f in shown if f.source_url == topic["source_url"]]
                self.assertTrue(selected)
                self.assertIn(topic["topic"][:5], selected[0].lines[0])
                self.assertEqual("".join(map(body, selected)), compact(topic["question"] + topic["excerpt"]))
                for frame in selected:
                    self.assertIn(topic["checked_on"], frame.lines[-2])

    def test_r13_stage_dataset_and_related_notice_are_separate_even_with_the_same_url(self):
        for kind in ("town", "zone"):
            data = json.loads(PAGES[kind][1])
            stage, dataset, notice = public_pages(kind)
            self.assertEqual(stage.source_url, data["stage"]["source_url"])
            self.assertIn(data["stage"]["checked_on"], stage.lines[-2])
            self.assertIn(compact(data["stage"]["value"]), body(stage))
            self.assertEqual(dataset.source_url, data["source_url"])
            self.assertEqual(body(dataset), compact(data["summary"]))
            self.assertEqual(body(notice), compact(data["recent_official"]["title"]))
            self.assertEqual(notice.source_url, data["recent_official"]["source_url"])
            self.assertIn(data["recent_official"]["verified_on"], notice.lines[-2])
            self.assertIn("확인일 미상", dataset.lines[-2])

    def test_r13_missing_details_fall_back_to_the_page(self):
        sample = example(type="news", official={"latest": {"source_url": SOURCE, "title": None}})
        brief = read_brief(sample.page, sample.request)
        frame, = frames(brief, TODAY)
        self.assertEqual(frame.lines[0], brief.title)
        self.assertEqual(body(frame), compact(brief.summary))
        self.assertIn("확인일 미상", frame.lines[-2])

    def test_r13_device_preserves_summary_alongside_news(self):
        raw = json.loads(PAGES["news"][1])
        sample = example(type="news", official=raw["official"], media=raw["media"],
                         summary=raw["summary"], title=raw["title"])
        device = Mock()
        self.assertEqual(show(sample.page, device, sample.request, "24x6"), 0)
        shown = [call.args[0] for call in device.present.call_args_list]
        summary = [frame for frame in shown if frame.source_url is None]
        self.assertEqual("".join(map(body, summary)), compact(raw["summary"]))
        for feed in ("official", "media"):
            item = raw[feed]["latest"]
            pages = [frame for frame in shown if frame.source_url == item["source_url"]]
            self.assertEqual("".join(map(body, pages)), compact(item["title"]))
            self.assertTrue(all(item["verified_on"] in frame.lines[-2] for frame in pages))


class SimulatorTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        try:
            import tkinter as tk
            from glasses.simulator import Simulator
        except ImportError:
            raise unittest.SkipTest("Tk is unavailable")
        try:
            cls.root = tk.Tk()
        except tk.TclError as exc:
            raise unittest.SkipTest(f"Tk display unavailable: {exc}")
        cls.addClassCleanup(cls.root.destroy)
        cls.root.withdraw()
        cls.sim = Simulator(cls.root)

    def setUp(self):
        self.sim.resize("32x8")
        self.sim.example("library")

    def test_r12_no_source_preserves_page_and_disables_navigation_and_source_copy(self):
        app = self.sim
        for sample in (example(), example(checked_on="2026-12-01"),
                       example(type="qa", topics=[{"topic": "A"}, {"topic": "B"}])):
            with self.subTest(fields=sample.fields):
                self.assertEqual(inspect_page(sample.page, sample.request)["sources"], 0)
                app.show_brief(read_brief(sample.page, sample.request), "테스트")
                self.assertEqual(app.source_count["text"], "출처 없음")
                self.assertEqual(app.links[0].get(), sample.page)
                self.assertEqual(str(app.copy_buttons[0]["state"]), "normal")
                self.assertEqual(app.links[1].get(), "—")
                for widget in (app.prev, app.next, app.copy_buttons[1]):
                    self.assertEqual(str(widget["state"]), "disabled")
                self.assertEqual(body(app.pages[0]), compact(sample.fields["summary"]))
                if "checked_on" in sample.fields:
                    self.assertIn(sample.fields["checked_on"], app.pages[0].lines[-2])

    def test_r12_mixed_records_only_count_links_without_borrowing_metadata(self):
        app = self.sim
        sample = example(type="qa", topics=[
            {"question": "미확인 문답", "checked_on": "2026-12-01"},
            {"question": "출처 있는 문답", "source_url": SOURCE},
        ])
        self.assertEqual(inspect_page(sample.page, sample.request)["sources"], 1)
        app.show_brief(read_brief(sample.page, sample.request), "테스트")
        self.assertEqual(app.source_count["text"], "출처 1/1")
        self.assertEqual(app.links[1].get(), SOURCE)
        self.assertIn("확인일 미상", app.pages[0].lines[-2])
        self.assertEqual(body(app.pages[0]), compact("출처 있는 문답"))
        self.assertEqual(str(app.next["state"]), "disabled")
        app.overview_button.invoke()
        self.assertEqual(body(app.pages[0]), compact(sample.fields["summary"]))
        app.forward.invoke()
        self.assertEqual(body(app.pages[0]), compact("미확인 문답"))
        self.assertIn("2026-12-01", app.pages[0].lines[-2])
        self.assertEqual(app.links[1].get(), "—")
        self.assertEqual(str(app.copy_buttons[1]["state"]), "disabled")
        app.overview_button.invoke()
        self.assertEqual(app.links[1].get(), SOURCE)

    def test_r12_unlinked_text_and_error_have_distinct_controls(self):
        app = self.sim
        app.show_brief(card(evidence=(), summary="긴 요약 " * 50), "테스트")
        app.forward.invoke()
        self.assertEqual(app.position, 1)
        app.select(1)
        self.assertEqual((app.index, app.position), (0, 1))
        self.assertEqual(app.source_count["text"], "출처 없음")
        app.display((error_frame(Issue.NETWORK),), "읽기 실패")
        self.assertEqual(app.source_count["text"], "출처 —")
        self.assertEqual(str(app.copy_buttons[0]["state"]), "disabled")

    def test_r13_switching_unequal_sources_keeps_lens_copy_and_speech_in_sync(self):
        app = self.sim
        app.resize("24x6")
        sample = example(type="news", official={"latest": {"title": "짧은 공고", "source_url": SOURCE}},
                         media={"latest": {"title": "긴 제목 " * 32 + "끝부분",
                                           "source_url": "https://press.example/story"}})
        app.show_brief(read_brief(sample.page, sample.request), "테스트")
        self.assertEqual(str(app.forward["state"]), "disabled")
        app.toggle_overlay()
        self.addCleanup(app.hide_overlay)
        app.overlay.withdraw()
        with (patch.object(app, "speech") as voice, patch.object(self.root, "clipboard_clear"),
              patch.object(self.root, "clipboard_append") as append):
            voice.poll.return_value = "next_source"
            app.voice(listen=True)
            self.assertEqual(app.source_count["text"], "출처 2/2")
            self.assertGreater(len(app.book), 1)
            for _ in range(len(app.book) - 1):
                app.forward.invoke()
            frame = app.pages[app.index]
            self.assertIn("끝부분", body(frame))
            self.assert_canvas(frame)
            self.assertIn("출처 2/2", app.overlay.title())
            visible = [app.overlay_lens.itemcget(i, "text") for i in app.overlay_lens.find_withtag("line")]
            self.assertEqual(visible, [line for line in frame.lines if line])
            app.copy_buttons[1].invoke()
            append.assert_called_once_with("https://press.example/story")
            voice.poll.return_value = None
            app.voice()
            voice.start.assert_called_with(text="\n".join(frame.lines), listen=False)
            app.prev.invoke()
            self.assertIsNone(app.speech_timer)
            self.assertEqual((app.index, app.position), (0, 0))
            self.assertEqual(app.links[1].get(), SOURCE)
            self.assertEqual(body(app.pages[0]), compact("짧은 공고"))
            self.assertIn("요약 1/1", app.overlay.title())
            self.assertEqual(str(app.forward["state"]), "disabled")
            app.next.invoke()
            app.overview_button.invoke()
            app.resize("40x10")
            self.assertEqual(body(app.pages[0]), compact(sample.fields["summary"]))
            self.assertEqual(app.links[1].get(), "—")
            app.overview_button.invoke()
            self.assertEqual(app.index, 1)
            self.assertEqual(app.links[1].get(), "https://press.example/story")

    def test_r8_saved_copy_is_only_shown_on_request(self):
        app = self.sim
        sample = sample_for("trail")
        brief = read_brief(sample.page, sample.request)
        success = Future()
        success.set_result((brief, 42))
        app.poll(success)
        self.assertIn("42 ms", app.mode)
        error = Future()
        error.set_exception(BriefError(Issue.NETWORK))
        app.poll(error)
        self.assertIsNone(app.brief)
        self.assertEqual(app.links[1].get(), "—")
        with patch("glasses.simulator.read_brief") as request:
            app.reopen.invoke()
            request.assert_not_called()
        self.assertIn("저장본", app.mode)
        self.assertIn("확인일 미상", app.pages[0].lines[-2])
        self.assertEqual(app.links[1].get(), brief.evidence[0].url)

    def test_r9_independent_navigation_and_resizing(self):
        app = self.sim
        raw = PAGES["qa"][1]
        brief = parse_brief(raw, json.loads(raw)["page_url"])
        app.show_brief(brief, "오프라인 예시")
        with patch("glasses.simulator.read_brief") as request:
            app.next.invoke()
            app.forward.invoke()
            self.assertEqual((app.index, app.position), (1, 1))
            self.assertEqual(app.links[1].get(), brief.evidence[1].url)
            app.prev.invoke()
            self.assertEqual((app.index, app.position), (0, 1))
            app.next.invoke()
            for size in SCREENS:
                offset = sum(len(body(frame)) for frame in app.book[:app.position])
                app.resize(size)
                self.assertEqual(app.index, 1)
                self.assert_reading_offset(offset)
                app.turn(-app.position)
                for page in range(len(app.book)):
                    self.assert_canvas(app.pages[app.index])
                    self.assertEqual(app.position, page)
                    app.forward.invoke()
                self.assertEqual(app.position, len(app.book) - 1)
            request.assert_not_called()

    def assert_reading_offset(self, expected):
        app = self.sim
        start = sum(len(body(frame)) for frame in app.book[:app.position])
        frame = app.pages[app.index]
        self.assertLessEqual(start, expected)
        self.assertLess(expected, start + len(body(frame)))
        self.assertEqual(app.page_count["text"], f"요약 {app.position + 1}/{len(app.book)}")
        self.assert_canvas(frame)

    def test_r15_repeated_resizes_keep_the_same_text_without_drift(self):
        app = self.sim
        app.resize("24x6")
        app.show_brief(card(title="긴 제목 " * 12, summary="가AB " * 60 + "줄바꿈" * 120), "테스트")
        app.turn(8)
        offset = sum(len(body(f)) for f in app.book[:app.position])
        original = app.pages[0]
        self.assertEqual(original.page, 9)
        app.toggle_overlay()
        self.addCleanup(app.hide_overlay)
        app.overlay.withdraw()
        with patch("glasses.simulator.read_brief") as request:
            for size in ("24x6", "32x8", "40x10", "32x8", "24x6"):
                app.resize(size)
                self.assert_reading_offset(offset)
                self.assertIn(app.page_count["text"], app.overlay.title())
                self.assertEqual(app.links[1].get(), SOURCE)
            request.assert_not_called()
        self.assertEqual(app.pages[0], original)

    def test_r15_navigation_after_resize_updates_the_reading_position(self):
        app = self.sim
        app.resize("24x6")
        app.show_brief(card(summary="0123456789" * 100, url=None), "테스트")
        app.turn(10)
        app.resize("40x10")
        self.assert_reading_offset(480)
        app.back.invoke()
        app.resize("24x6")
        self.assert_reading_offset(240)
        self.assertEqual(app.position, 5)
        self.assertEqual(app.source_count["text"], "출처 없음")
        app.example("museum")
        app.resize("32x8")
        self.assertEqual(app.position, 0)

    def test_r15_unlinked_overview_keeps_record_and_selected_source(self):
        app = self.sim
        sample = example(type="qa", summary="전체 " * 70, topics=[
            {"question": "첫째", "source_url": SOURCE},
            {"question": "둘째", "source_url": "https://press.example/b"},
            {"question": "링크 없는 문답", "excerpt": "예시 문단 " * 40, "checked_on": "2026-12-06"},
        ])
        app.show_brief(read_brief(sample.page, sample.request), "테스트")
        app.next.invoke()
        app.overview_button.invoke()
        app.turn(len(app.book) - 1)
        offset = sum(len(body(f)) for f in app.book[:-1])
        for size in ("40x10", "24x6", "32x8"):
            app.resize(size)
            self.assert_reading_offset(offset)
            self.assertTrue(app.in_overview)
            self.assertIn("2026-12-06", app.pages[0].lines[-2])
            self.assertEqual(app.links[1].get(), "—")
        self.assertEqual(app.position, len(app.book) - 1)
        app.overview_button.invoke()
        self.assertEqual(app.index, 1)
        self.assertEqual(app.links[1].get(), "https://press.example/b")

    def test_r10_mirror_tracks_navigation_and_closes(self):
        app = self.sim
        app.resize("24x6")
        app.example("museum")
        app.toggle_overlay()
        self.addCleanup(app.hide_overlay)
        app.overlay.withdraw()
        app.forward.invoke()
        def visible(lens):
            return [lens.itemcget(i, "text") for i in lens.find_withtag("line")]
        self.assertEqual(visible(app.lens), visible(app.overlay_lens))
        self.assertIn("2/5", app.overlay.title())
        app.resize("40x10")
        self.assertEqual(visible(app.lens), visible(app.overlay_lens))
        app.toggle_overlay()
        self.assertIsNone(app.overlay)

    def test_r10_commands_and_unsupported_voice_keep_controls_available(self):
        app = self.sim
        app.example("museum")
        with patch.object(app, "speech") as voice:
            voice.poll.return_value = "next"
            app.voice(listen=True)
            self.assertEqual(app.position, 1)
            voice.start.side_effect = OSError()
            app.voice()
            self.assertIn("사용할 수 없습니다", app.hint["text"])
            app.back.invoke()
            self.assertEqual(app.position, 0)

    def test_r6_actual_canvas_bounds_and_proof_navigation(self):
        app = self.sim
        for kind in PAGES:
            pages = public_pages(kind)
            app.display(pages, "오프라인 예시")
            for i, frame in enumerate(pages):
                if i:
                    app.next.invoke()
                self.assertEqual(app.index, i)
                self.assertEqual(app.links[1].get(), frame.source_url)
                self.assert_canvas(frame)
            if len(pages) > 1:
                app.prev.invoke()
                self.assertEqual(app.index, len(pages) - 2)
        long, = frames(card(title="W"*100, summary="한글"*100))
        for frame in [long, *(error_frame(issue) for issue in Issue)]:
            app.display((frame,), "화면 테스트")
            self.assert_canvas(frame)

    def assert_canvas(self, frame):
        lens = self.sim.lens
        lens.update_idletasks()
        previous = 0
        self.assertEqual(len(lens.find_withtag("line")), sum(bool(row) for row in frame.lines))
        for line in lens.find_withtag("line"):
            x, y, right, bottom = lens.bbox(line)
            self.assertGreaterEqual(x, 0)
            self.assertGreaterEqual(y, previous)
            self.assertLessEqual(right, lens.winfo_reqwidth())
            self.assertLessEqual(bottom, lens.winfo_reqheight())
            previous = bottom

    def test_r4_input_clears_previous_result_on_failure(self):
        app = self.sim
        app.example("trail")
        self.assertIn("parks.example", app.links[1].get())
        app.entry.insert(0, "http://localhost/")
        app.submit.invoke()
        self.assertEqual([v.get() for v in app.links], ["—", "—"])
        if app.busy:
            self.root.after(500, self.root.quit)
            self.root.mainloop()
        self.assertFalse(app.busy)
        self.assertIs(app.pages[0].issue, Issue.BLOCKED)
        self.assertEqual([v.get() for v in app.links], ["—", "—"])
        self.assertEqual(str(app.submit["state"]), "normal")

    def test_r6_copy_preserves_long_link_without_opening_it(self):
        app = self.sim
        app.display(public_pages("zone"), "오프라인 예시")
        with (patch.object(self.root, "clipboard_clear") as clear,
              patch.object(self.root, "clipboard_append") as append):
            app.copy_buttons[1].invoke()
            clear.assert_called_once()
            append.assert_called_once_with(app.pages[0].source_url)
            app.display((error_frame(Issue.NETWORK),), "읽기 실패")
            app.copy_buttons[1].invoke()
            self.assertEqual(append.call_count, 1)
