import io
import json
import unittest
from contextlib import redirect_stdout
from concurrent.futures import Future
from datetime import date, timedelta
from unittest.mock import Mock, patch

from glasses.__main__ import main, show
from glasses.brief import Brief, Evidence, parse_brief, read_brief
from glasses.display import COLUMNS, ROWS, SCREENS, cells, error_frame, frames, paginate
from glasses.samples import SAMPLES, sample_for
from glasses.transport import BriefError, Issue
from test_moatown import PAGES

TODAY = date(2026, 12, 20)
SOURCE = "https://archive.example/news/9#p1"


def card(checked=TODAY, url=SOURCE, **changes):
    values = dict(page_url="https://publisher.example/", title="하늘 도서관", kind="library",
                  summary="오늘은 오후 6시에 닫습니다.", evidence=(Evidence("본문", url, checked),))
    return Brief(**(values | changes))


def public_pages(kind):
    raw = PAGES[kind][1]
    return frames(parse_brief(raw, json.loads(raw)["page_url"]), TODAY)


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
                app.resize(size)
                self.assertEqual((app.index, app.position), (1, 0))
                for page in range(len(app.book)):
                    self.assert_canvas(app.pages[app.index])
                    self.assertEqual(app.position, page)
                    app.forward.invoke()
                self.assertEqual(app.position, len(app.book) - 1)
            request.assert_not_called()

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
