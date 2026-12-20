"""Local Tk simulator. The drawing surface is the only device-specific adapter."""

import sys
import tkinter as tk
from concurrent.futures import Future
from threading import Thread
from tkinter import font

from .brief import read_brief
from .display import COLUMNS, ROWS, Frame, error_frame, frames
from .samples import SAMPLES
from .transport import BriefError

PAPER = "#f1f5f5"
INK = "#112d33"
MUTED = "#45646a"
ACCENT = "#00685d"
SCREEN = "#091b21"
MINT = "#78f2d0"
AMBER = "#ffc987"
FACE = "Malgun Gothic"
WIDTH = 472


class Lens(tk.Canvas):
    def __init__(self, parent):
        super().__init__(parent, width=WIDTH, height=296, bg=SCREEN, highlightthickness=0)
        self.fonts = {}

    def present(self, frame: Frame) -> None:
        self.delete("all")
        self.create_line(23, 180, WIDTH - 23, 180, fill="#2c444a")
        for i, line in enumerate(frame.lines):
            if not line:
                continue
            bold = i < frame.title_rows
            color = "#f2ffff" if bold else "#d3e3e7"
            if (bold and frame.issue) or (i == 7 and frame.warning):
                color = AMBER
            elif i >= 5:
                color = MINT
            # Cell width is the device contract. Also fit this desktop's fonts.
            size = 23 if bold else 19 if i < 5 else 17
            y = 20 + i * 31 if i < 5 else 193 + (i - 5) * 29
            while True:
                key = size, bold
                if key not in self.fonts:
                    self.fonts[key] = font.Font(self, family=FACE, size=-size,
                                                weight="bold" if bold else "normal")
                face = self.fonts[key]
                if face.measure(line) <= WIDTH - 52 or size <= 10:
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
                     disabledforeground="#7c9295", cursor="hand2", bd=0, padx=12, pady=5)


class Simulator:
    def __init__(self, root):
        self.root = root
        root.title("Glasses Search  ·  로컬 시뮬레이터")
        root.resizable(False, False)
        panel = tk.Frame(root, bg=PAPER, padx=26, pady=22)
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
        _label(header, f"시뮬레이터   {COLUMNS} × {ROWS}", 13).pack(side="right")
        _label(row(20), "페이지 URL  ·  HTTPS", 13, bold=True).pack(side="left")
        address = row(6)
        self.submit = _button(address, "읽기", self.start, True)
        self.submit.pack(side="right", ipady=3, ipadx=5)
        self.entry = tk.Entry(address, relief="flat", fg=INK, font=("Segoe UI", -16),
                              highlightthickness=1, highlightbackground="#b5caca", highlightcolor=ACCENT)
        self.entry.pack(side="left", fill="both", expand=True, padx=(0, 8), ipadx=7)
        self.entry.bind("<Return>", lambda _: self.start())
        self.entry.focus_set()

        demos = row(10)
        _label(demos, "오프라인 예시", 13).pack(side="left", padx=(0, 10))
        self.buttons = [self.submit]
        for name, label in (("library", "도서관"), ("trail", "산책로")):
            button = _button(demos, label, lambda name=name: self.example(name))
            button.pack(side="left", padx=(0, 6))
            self.buttons.append(button)

        self.lens = Lens(panel)
        self.lens.pack(pady=(18, 0))
        nav = row(10)
        self.status = _label(nav, "", 14, ACCENT, True)
        self.status.pack(side="left")
        self.next = _button(nav, "다음 ›", lambda: self.select(self.index + 1))
        self.prev = _button(nav, "‹ 이전", lambda: self.select(self.index - 1))
        self.next.pack(side="right")
        self.prev.pack(side="right", padx=6)

        self.links = []
        self.copy_buttons = []
        for name in ("페이지", "출처 원문"):
            link = row(12)
            _label(link, name, 13, bold=True).pack(side="left")
            address = tk.StringVar(root)
            button = _button(link, "복사", lambda i=len(self.links): self.copy_link(i))
            button.config(font=(FACE, -12, "bold"), padx=6, pady=2)
            button.pack(side="right")
            self.copy_buttons.append(button)
            field = tk.Entry(link, textvariable=address, state="readonly", readonlybackground=PAPER,
                             relief="flat", fg=INK, font=("Segoe UI", -14), width=43)
            field.pack(side="right", padx=(0, 6))
            field.bind("<FocusIn>", lambda event: event.widget.select_range(0, "end"))
            self.links.append(address)

        self.busy = False
        self.example("library")

    def copy_link(self, index):
        self.root.clipboard_clear()
        self.root.clipboard_append(self.links[index].get())
        self.copy_buttons[index].config(text="완료")

    def select(self, index):
        self.index = index
        frame = self.pages[index]
        self.lens.present(frame)
        for i, url in enumerate((frame.page_url, frame.source_url)):
            self.links[i].set(url or "—")
            self.copy_buttons[i].config(text="복사", state="normal" if url else "disabled")
        self.prev.config(state="normal" if index else "disabled")
        self.next.config(state="normal" if index + 1 < len(self.pages) else "disabled")
        counter = f"   ·   출처 {index+1} / {len(self.pages)}" if len(self.pages) > 1 else ""
        self.status.config(text=self.mode + counter)

    def display(self, pages, mode):
        self.mode = mode
        self.pages = pages
        self.select(0)

    def example(self, name):
        sample = SAMPLES[name]
        self.entry.delete(0, "end")
        self.display(frames(read_brief(sample.page, sample.request)), "오프라인 예시")

    def start(self):
        if self.busy:
            return
        url = self.entry.get().strip()
        self.busy = True
        for widget in [self.entry, *self.buttons]:
            widget.config(state="disabled")
        self.display((Frame(("브리프 찾는 중…",) + ("",) * (ROWS - 1)),), "페이지 읽는 중")
        result = Future()

        def read():
            try:
                result.set_result(read_brief(url))
            except Exception as exc:
                result.set_exception(exc)

        Thread(target=read, daemon=True).start()
        self.poll(result)

    def poll(self, result):
        if not result.done():
            self.root.after(40, self.poll, result)
            return
        self.busy = False
        for widget in [self.entry, *self.buttons]:
            widget.config(state="normal")
        try:
            self.display(frames(result.result()), "사이트 제공")
        except BriefError as exc:
            self.display((error_frame(exc.code),), "읽기 실패")


def run():
    try:
        root = tk.Tk()
    except tk.TclError:
        print("화면을 열 수 없습니다. 콘솔에서 --demo library 또는 URL을 사용하세요.", file=sys.stderr)
        return 2
    Simulator(root)
    root.mainloop()
    return 0
