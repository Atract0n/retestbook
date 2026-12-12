"""Small terminal adapter. No shell commands, subprocesses or network access."""

from contextlib import contextmanager
import os
import shutil
import sys
import unicodedata

from .book import clean

PALETTE = {
    "orange": "1;38;5;209", "blue": "38;5;117", "text": "38;5;253",
    "faint": "38;5;246", "rule": "38;5;240", "good": "38;5;79",
    "bold": "1;38;5;255", "warn": "38;5;221", "red": "1;38;5;203",
    "badge": "1;38;5;232;48;5;209", "focus": "1;38;5;255;48;5;237",
    "key": "1;38;5;215", "tab": "1;38;5;232;48;5;252",
}
RISK_COLOR = dict(critical="red", high="orange", medium="warn", low="blue", info="faint")
STATE_COLOR = dict(fixed="good", open="text", reopened="orange", new="blue", unresolved="warn")


def cells(c):
    if unicodedata.combining(c):
        return 0
    return 2 if unicodedata.east_asian_width(c) in "WF" else 1


def width(s):
    return sum(map(cells, s))


def fit(s, size, pad=False):
    if size <= 0:
        return ""
    occupied = width(s)
    if occupied > size:
        chars, occupied = [], 0
        for c in s:
            if occupied + cells(c) >= size:
                break
            chars.append(c)
            occupied += cells(c)
        s = "".join(chars) + "…"
        occupied += 1
    return s + (" " * (size - occupied) if pad else "")


class Screen:
    """A frame of styled text spans. Views have no terminal side effects."""

    def __init__(self, cols, rows):
        self.cols, self.rows = cols, rows
        self.lines = [[] for _ in range(rows)]

    def put(self, y, x, text, style="text", limit=None):
        if not (0 <= x < self.cols and 0 <= y < self.rows):
            return
        size = min(self.cols - x, self.cols if limit is None else limit)
        # Keep layout spaces while discarding control characters in user text.
        safe = clean("." + str(text) + ".")[1:-1]
        value = fit(safe, size)
        if value:
            self.lines[y].append((x, value, style))

    def row(self, y, color=True):
        line, col = "", 0
        for x, value, style in sorted(self.lines[y], key=lambda s: s[0]):
            if x < col:
                continue
            line += " " * (x - col)
            line += (f"\033[{PALETTE[style]}m{value}\033[0m" if color else value)
            col = x + width(value)
        return line

    def paint(self, color=True):
        return "\033[H" + "\r\n".join(self.row(i, color) + "\033[K" for i in range(self.rows))


def dimensions():
    size = shutil.get_terminal_size((96, 28))
    return max(1, size.columns - 1), max(1, size.lines)


def interactive():
    return (sys.stdin.isatty() and sys.stdout.isatty()
            and os.environ.get("TERM") != "dumb")


def colors():
    return sys.stdout.isatty() and "NO_COLOR" not in os.environ


@contextmanager
def terminal():
    """Always restore input and the main screen, including on Ctrl+C."""
    if os.name == "nt":
        import ctypes
        from ctypes import wintypes
        kernel = ctypes.windll.kernel32
        kernel.GetStdHandle.restype = wintypes.HANDLE
        handle = wintypes.HANDLE(kernel.GetStdHandle(-11))
        old = wintypes.DWORD()
        if not kernel.GetConsoleMode(handle, ctypes.byref(old)) or not kernel.SetConsoleMode(handle, old.value | 4):
            raise OSError("Please open Windows Terminal or use a non-interactive command")
    else:
        import termios
        import tty
        fd = sys.stdin.fileno()
        old = termios.tcgetattr(fd)
        tty.setcbreak(fd)
    try:
        sys.stdout.write("\033[?1049h\033[?25l\033[2J")
        yield
    finally:
        try:
            sys.stdout.write("\033[0m\033[?25h\033[?1049l")
            sys.stdout.flush()
        finally:
            if os.name == "nt":
                kernel.SetConsoleMode(handle, old)
            else:
                termios.tcsetattr(fd, termios.TCSADRAIN, old)


def read_key():
    if os.name == "nt":
        import msvcrt
        import time
        if not msvcrt.kbhit():
            time.sleep(.05)
            return None
        c = msvcrt.getwch()
        if c in ("\x00", "\xe0"):
            return {"H": "up", "P": "down", "K": "left", "M": "right",
                    "I": "pgup", "Q": "pgdown", "G": "home", "O": "end"}.get(msvcrt.getwch())
    else:
        from select import select
        fd = sys.stdin.fileno()
        if not select([fd], [], [], .2)[0]:
            return None
        data = os.read(fd, 1)
        if not data:
            return "quit"
        if data == b"\x1b":
            seq = b""
            while len(seq) < 12 and select([fd], [], [], .035)[0]:
                ch = os.read(fd, 1)
                if not ch:
                    break
                seq += ch
                if ch in b"ABCDHF~":
                    break
            if not seq:
                return "esc"
            return {b"[A": "up", b"[B": "down", b"[C": "right", b"[D": "left",
                    b"OA": "up", b"OB": "down", b"[H": "home", b"[F": "end",
                    b"[5~": "pgup", b"[6~": "pgdown"}.get(seq, "esc")
        expected = 4 if data[0] >= 240 else 3 if data[0] >= 224 else 2 if data[0] >= 192 else 1
        while len(data) < expected and select([fd], [], [], .1)[0]:
            part = os.read(fd, 1)
            if not part:
                break
            data += part
        c = data.decode("utf-8", "replace")
    return {"\x03": "quit", "\x04": "quit", "\t": "tab", "\n": "enter", "\r": "enter",
            "\x1b": "esc", "\x08": "backspace", "\x7f": "backspace"}.get(c, c)
