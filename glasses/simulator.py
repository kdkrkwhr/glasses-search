"""Tk simulator. The desktop and the optional floating display share a frame."""

import sys
import tkinter as tk
from bisect import bisect_right
from concurrent.futures import Future
from datetime import datetime
from threading import Thread
from time import perf_counter
from tkinter import font

from .brief import read_brief
from .display import DEFAULT_SIZE, SCREENS, Frame, error_frame, page_starts, reading
from .samples import sample_for
from .speech import COMMANDS, MESSAGES, Speech
from .transport import BriefError

PAPER = "#f1f5f5"
INK = "#112d33"
MUTED = "#45646a"
ACCENT = "#00685d"
SCREEN = "#091b21"
MINT = "#78f2d0"
AMBER = "#ffc987"
FACE = "Malgun Gothic"


class Lens(tk.Canvas):
    def __init__(self, parent):
        super().__init__(parent, bg=SCREEN, highlightthickness=0)
        self.fonts = {}

    def present(self, frame: Frame) -> None:
        self.delete("all")
        width = frame.columns * 12 + 88
        rows = len(frame.lines)
        footer = rows - 3
        self.config(width=width, height=rows * 32 + 40)
        if not frame.issue:
            self.create_line(23, footer * 32 + 20, width - 23, footer * 32 + 20, fill="#2c444a")
        for i, line in enumerate(frame.lines):
            if not line:
                continue
            bold = i < frame.title_rows
            color = "#f2ffff" if bold else "#d3e3e7"
            if (bold and frame.issue) or (i == rows - 1 and frame.warning):
                color = AMBER
            elif i >= footer and not frame.issue:
                color = MINT
            size = 23 if bold else 19 if i < footer else 17
            y = 14 + i * 32 + (12 if i >= footer else 0)
            while True:
                key = size, bold
                if key not in self.fonts:
                    self.fonts[key] = font.Font(self, family=FACE, size=-size,
                                                weight="bold" if bold else "normal")
                face = self.fonts[key]
                if (face.measure(line) <= width - 52 and face.metrics("linespace") <= 32) or size <= 10:
                    break
                size -= 1
            self.create_text(24, y, text=line, anchor="nw", fill=color, font=face, tags="line")


def _label(parent, text, size=14, color=MUTED, bold=False):
    return tk.Label(parent, text=text, bg=PAPER, fg=color, padx=0, pady=0,
                    font=(FACE, -size, "bold" if bold else "normal"))


def _button(parent, label, command, primary=False):
    return tk.Button(parent, text=label, command=command, font=(FACE, -14, "bold"),
                     bg=ACCENT if primary else "#dfe9e9", fg="white" if primary else INK,
                     activebackground=INK, activeforeground="white", relief="flat",
                     disabledforeground="#7c9295", cursor="hand2", bd=0, padx=10, pady=5)


class Simulator:
    def __init__(self, root, size=DEFAULT_SIZE):
        self.root = root
        self.size = tk.StringVar(root, size)
        self.busy = False
        self.saved = None
        self.overlay = None
        self.speech = Speech()
        self.speech_timer = None
        root.title("Glasses Search  ·  로컬 시뮬레이터")
        root.resizable(False, False)
        root.protocol("WM_DELETE_WINDOW", self.close)
        panel = tk.Frame(root, bg=PAPER, padx=22, pady=16)
        panel.pack()

        def row(top):
            group = tk.Frame(panel, bg=PAPER)
            group.pack(fill="x", pady=(top, 0))
            return group

        header = row(0)
        mark = tk.Canvas(header, width=42, height=25, bg=PAPER, highlightthickness=0)
        mark.pack(side="left", padx=(0, 9))
        for x in (2, 23):
            mark.create_oval(x, 5, x + 16, 21, outline=ACCENT, width=3)
        mark.create_line(18, 12, 23, 12, fill=ACCENT, width=3)
        _label(header, "Glasses Search", 22, INK, True).pack(side="left")
        self.sizes = tk.OptionMenu(header, self.size, *SCREENS, command=self.resize)
        self.sizes.config(bg="#dfe9e9", fg=INK, font=(FACE, -14, "bold"),
                          relief="flat", highlightthickness=0, bd=0)
        self.sizes.pack(side="right")
        _label(header, "시뮬레이터 크기", 13).pack(side="right", padx=8)

        _label(row(12), "페이지 URL  ·  HTTPS", 13, bold=True).pack(side="left")
        address = row(6)
        self.submit = _button(address, "읽기", self.start, True)
        self.submit.pack(side="right", ipady=3, ipadx=5)
        self.entry = tk.Entry(address, relief="flat", fg=INK, font=("Segoe UI", -16),
                              highlightthickness=1, highlightbackground="#b5caca", highlightcolor=ACCENT)
        self.entry.pack(side="left", fill="both", expand=True, padx=(0, 8), ipadx=7)
        self.entry.bind("<Return>", lambda _: self.start())
        self.entry.focus_set()

        demos = row(9)
        _label(demos, "오프라인 예시", 13).pack(side="left", padx=(0, 10))
        self.buttons = [self.submit, self.sizes]
        for name, label in (("library", "도서관"), ("trail", "산책로"), ("museum", "박물관")):
            button = _button(demos, label, lambda name=name: self.example(name))
            button.pack(side="left", padx=(0, 6))
            self.buttons.append(button)
        self.reopen = _button(demos, "최근 저장본", self.replay)
        self.reopen.pack(side="right")
        self.reopen.config(state="disabled")

        screen = row(14)
        screen.config(width=568, height=1)
        self.lens = Lens(screen)
        self.lens.pack()
        nav = row(8)
        self.status = _label(nav, "", 13, ACCENT, True)
        self.status.pack(side="left")
        self.next = _button(nav, "›", lambda: self.select(self.index + 1))
        self.prev = _button(nav, "‹", lambda: self.select(self.index - 1))
        self.source_count = _label(nav, "", 13, INK, True)
        self.forward = _button(nav, "›", lambda: self.turn(1))
        self.back = _button(nav, "‹", lambda: self.turn(-1))
        self.page_count = _label(nav, "", 13, INK, True)
        for widget in (self.next, self.source_count, self.prev, self.forward, self.page_count, self.back):
            widget.pack(side="right", padx=4 if isinstance(widget, tk.Label) else 0)
        self.forward.pack_configure(padx=(0, 12))
        self.bind_navigation(root)

        self.links = []
        self.copy_buttons = []
        for name in ("페이지", "출처 원문"):
            link = row(8)
            _label(link, name, 13, bold=True).pack(side="left")
            address = tk.StringVar(root)
            button = _button(link, "복사", lambda i=len(self.links): self.copy_link(i))
            button.config(font=(FACE, -12, "bold"), padx=6, pady=2)
            button.pack(side="right")
            self.copy_buttons.append(button)
            field = tk.Entry(link, textvariable=address, state="readonly", readonlybackground=PAPER,
                             relief="flat", fg=INK, font=("Segoe UI", -14), width=51)
            field.pack(side="right", padx=(0, 6))
            field.bind("<FocusIn>", lambda event: event.widget.select_range(0, "end"))
            self.links.append(address)

        tools = row(12)
        self.float_button = _button(tools, "반투명 창", self.toggle_overlay)
        self.float_button.pack(side="right")
        self.overview_button = _button(tools, "페이지 요약", self.toggle_overview)
        self.speak = _button(tools, "화면 낭독", self.voice)
        self.listen = _button(tools, "음성 명령 · 마이크 1회", lambda: self.voice(listen=True))
        if sys.platform == "win32":
            self.speak.pack(side="left", padx=(0, 6))
            self.listen.pack(side="left")
        self.hint = _label(row(6), "", 12)
        self.hint.pack(side="left")
        self.example("library")

    def bind_navigation(self, window):
        window.bind("<Prior>", lambda _: self.turn(-1))
        window.bind("<Next>", lambda _: self.turn(1))
        window.bind("<Alt-Left>", lambda _: self.select(self.index - 1))
        window.bind("<Alt-Right>", lambda _: self.select(self.index + 1))
        window.bind("<Escape>", lambda _: self.hide_overlay())

    def copy_link(self, index):
        self.root.clipboard_clear()
        self.root.clipboard_append(self.links[index].get())
        self.copy_buttons[index].config(text="완료")

    def turn(self, delta):
        page = self.position + delta
        if 0 <= page < len(self.book):
            self.position = page
            self.select(self.index)

    def select(self, index, *, anchor=None):
        books = (self.overview,) if self.in_overview else self.sources
        if not 0 <= index < len(books):
            return
        self.stop_voice()
        self.index = index
        if not self.in_overview:
            self.source_index = index
        self.book = books[index]
        # Repeated resizes keep the original offset until the reader navigates.
        self._reading_anchor = anchor
        if anchor is None:
            self.position = min(self.position, len(self.book) - 1)
        else:
            self.position = bisect_right(page_starts(self.book), anchor) - 1
        self.pages = tuple(book[min(self.position, len(book) - 1)] for book in books)
        frame = self.pages[index]
        self.lens.present(frame)
        for i, url in enumerate((frame.page_url, frame.source_url)):
            self.links[i].set(url or "—")
            self.copy_buttons[i].config(text="복사", state="normal" if url else "disabled")
        self.prev.config(state="normal" if index else "disabled")
        self.next.config(state="normal" if index + 1 < len(self.pages) else "disabled")
        self.back.config(state="normal" if self.position else "disabled")
        self.forward.config(state="normal" if self.position + 1 < len(self.book) else "disabled")
        self.page_count.config(text=f"요약 {frame.page}/{frame.page_count}" if frame.page_url else "요약 —")
        if not frame.page_url:
            count = "출처 —"
        elif not self.sources:
            count = "출처 없음"
        elif self.in_overview:
            count = f"출처 {len(self.sources)}개"
        else:
            count = f"출처 {index+1}/{len(self.sources)}"
        self.source_count.config(text=count)
        self.status.config(text=self.mode)
        self.hint.config(text="Page Up / Down  요약 이동     Alt + ← / →  출처 이동     Esc  반투명 창 닫기")
        if self.overlay:
            self.render_overlay()

    def _open_section(self, overview):
        self.in_overview = overview or not self.sources
        if self.overview and self.sources:
            self.overview_button.config(text="출처 보기" if self.in_overview else "페이지 요약")
            self.overview_button.pack(side="right", padx=6)
        else:
            self.overview_button.pack_forget()
        self.position = 0
        self.select(0 if self.in_overview else self.source_index)

    def toggle_overview(self):
        if self.overview and self.sources:
            self._open_section(not self.in_overview)

    def display(self, pages, mode):
        self.brief = None
        self.mode = mode
        self.source_index = 0
        self.overview = tuple(frame for frame in pages if not frame.source_url)
        self.sources = tuple((frame,) for frame in pages if frame.source_url)
        self._open_section(False)

    def show_brief(self, brief, mode, index=0, *, overview=False):
        self.brief = brief
        self.mode = mode
        self.overview, self.sources = reading(brief, size=self.size.get())
        self.source_index = index
        self._open_section(overview)

    def resize(self, size):
        self.size.set(size)
        if self.brief:
            anchor = self._reading_anchor
            if anchor is None:
                anchor = page_starts(self.book)[self.position]
            self.overview, self.sources = reading(self.brief, size=size)
            self.select(self.index, anchor=anchor)
        elif self.pages[0].issue:
            self.display((error_frame(self.pages[0].issue, size),), self.mode)

    def example(self, name):
        sample = sample_for(name)
        self.entry.delete(0, "end")
        self.show_brief(read_brief(sample.page, sample.request), "오프라인 예시")

    def replay(self):
        if self.saved and not self.busy:
            brief, saved_at = self.saved
            self.entry.delete(0, "end")
            self.entry.insert(0, brief.page_url)
            self.show_brief(brief, f"저장본 · 조회 {saved_at:%m/%d %H:%M}")

    def start(self):
        if self.busy:
            return
        url = self.entry.get().strip()
        self.busy = True
        for widget in [self.entry, self.reopen, self.speak, self.listen, *self.buttons]:
            widget.config(state="disabled")
        columns, rows = SCREENS[self.size.get()]
        self.display((Frame(("브리프 찾는 중…",) + ("",) * (rows - 1), columns=columns),), "페이지 읽는 중")
        result = Future()
        started = perf_counter()

        def read():
            try:
                brief = read_brief(url)
                result.set_result((brief, round((perf_counter() - started) * 1000)))
            except Exception as exc:
                result.set_exception(exc)

        Thread(target=read, daemon=True).start()
        self.poll(result)

    def poll(self, result):
        if not result.done():
            self.root.after(40, self.poll, result)
            return
        self.busy = False
        for widget in [self.entry, self.speak, self.listen, *self.buttons]:
            widget.config(state="normal")
        try:
            brief, elapsed = result.result()
            self.saved = (brief, datetime.now())
            self.show_brief(brief, f"사이트 제공 · {elapsed} ms")
        except BriefError as exc:
            self.display((error_frame(exc.code, self.size.get()),), "읽기 실패")
        self.reopen.config(state="normal" if self.saved else "disabled")


    def toggle_overlay(self):
        if self.overlay:
            self.hide_overlay()
            return
        self.overlay = tk.Toplevel(self.root)
        self.overlay.resizable(False, False)
        self.overlay.protocol("WM_DELETE_WINDOW", self.hide_overlay)
        self.overlay.attributes("-alpha", 0.86)
        self.overlay.attributes("-topmost", True)
        self.overlay_lens = Lens(self.overlay)
        self.overlay_lens.pack()
        self.bind_navigation(self.overlay)
        self.float_button.config(text="창 닫기")
        self.render_overlay()

    def render_overlay(self):
        self.overlay.title(f"{self.mode}    {self.page_count['text']}    {self.source_count['text']}")
        self.overlay_lens.present(self.pages[self.index])

    def hide_overlay(self):
        if self.overlay:
            self.overlay.destroy()
            self.overlay = None
            self.float_button.config(text="반투명 창")

    def voice(self, listen=False):
        if self.speech_timer is not None:
            self.stop_voice()
            self.hint.config(text="음성 중지")
            return
        frame = self.pages[self.index]
        try:
            self.speech.start(text="\n".join(frame.lines), listen=listen)
        except OSError:
            self.hint.config(text=MESSAGES[1])
            return
        if listen:
            self.listen.config(text="마이크 중지")
            self.hint.config(text="한 번만 듣습니다  ·  다음 / 이전 / 다음 출처 / 이전 출처 / 읽어 줘")
        else:
            self.speak.config(text="낭독 중지")
            self.hint.config(text="현재 화면을 읽고 있습니다")
        self.poll_voice()

    def poll_voice(self):
        self.speech_timer = None
        result = self.speech.poll()
        if result is None:
            self.speech_timer = self.root.after(100, self.poll_voice)
            return
        self.stop_voice()
        actions = dict(zip(COMMANDS, (self.forward, self.back, self.next, self.prev, self.speak)))
        if result in actions:
            self.hint.config(text="더 이동할 수 없습니다")
            actions[result].invoke()
        else:
            self.hint.config(text=result or "낭독 완료")

    def stop_voice(self):
        if self.speech_timer is not None:
            self.root.after_cancel(self.speech_timer)
            self.speech_timer = None
        self.speech.stop()
        self.speak.config(text="화면 낭독")
        self.listen.config(text="음성 명령 · 마이크 1회")

    def close(self):
        self.stop_voice()
        self.hide_overlay()
        self.root.destroy()


def run(size=DEFAULT_SIZE):
    try:
        root = tk.Tk()
    except tk.TclError:
        print("화면을 열 수 없습니다. 콘솔에서 --demo library 또는 URL을 사용하세요.", file=sys.stderr)
        return 2
    Simulator(root, size)
    root.mainloop()
    return 0
