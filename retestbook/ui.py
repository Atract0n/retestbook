"""Keyboard-driven workbench. The state machine is also used in replay tests."""

from __future__ import annotations

import sqlite3
import sys
from pathlib import Path

from .book import CHANGES, ORDERS, Problem, RISKS, STATES, clean, select
from .terminal import terminal, read_key, colors, dimensions


def cycle(options, current):
    return options[(options.index(current) + 1) % len(options)]


COMMANDS = (
    ("a", "Add a finding"), ("t", "Retest selected finding"),
    ("enter", "Inspect selected finding and history"), ("n", "Add a private note"),
    ("e", "Fingerprint a local evidence file"), ("v", "Verify a file against the latest fingerprint"),
    ("m", "Mark a baseline"), ("2", "Compare with baseline"), ("b", "Cycle baselines"),
    ("1", "Return to findings"), ("/", "Search and filter"), ("r", "Cycle risk filter"),
    ("s", "Cycle status filter"), ("d", "Filter by change since baseline"),
    ("o", "Sort by risk, ID, area or owner"), ("c", "Clear all filters"),
    ("x", "Export full project report"), ("p", "Switch project"), ("P", "Create new project"),
    ("R", "Reload the notebook"), ("?", "Keyboard help"),
)


class Desk:
    def __init__(self, book, lang="en"):
        self.book = book
        self.lang = lang
        self.view = 0
        self.index = self.offset = 0
        self.query = self.risk = self.state = self.change = ""
        self.order = "risk"
        self.mode = "list"
        self.message = ""
        self.is_error = False
        self.alive = True
        self.refresh()

    def refresh(self, keep=None):
        self.baselines = self.book.marks()
        self.baseline = getattr(self, "baseline", None)
        if self.baseline not in self.baselines:
            self.baseline = self.baselines[0] if self.baselines else None
        self.all = self.book.findings(self.baseline)
        self.filtered(keep)

    def filtered(self, keep=None):
        self.items = select(self.all, self.query, self.risk, self.state, self.change, self.order)
        if keep is not None:
            self.index = next((i for i, f in enumerate(self.items) if f.num == keep), 0)
        self.index = max(0, min(self.index, len(self.items) - 1))
        self.offset = 0

    @property
    def current(self):
        return self.items[self.index] if self.items else None

    def start(self, action, steps):
        self.action, self.steps, self.answers = action, steps, []
        self.buffer = ""
        self.mode = "form"
        self.target = self.current.num if self.current else None

    def finish(self):
        from .reports import export
        args = self.answers + [self.buffer.strip()]
        b, n = self.book, self.target
        keep = n
        if self.action == "New finding":
            title, asset, risk, impact, remedy, owner = args
            keep = b.add(title, risk.lower(), asset, impact, remedy, owner)
            self.query = self.risk = self.state = self.change = ""
            self.message = f"RB-{keep:03d} added"
        elif self.action == "Retest":
            state = b.record(n, args[0].lower(), note=args[1])
            self.message = f"RB-{n:03d} → {state}"
        elif self.action == "Private note":
            b.record(n, note=args[0])
            self.message = "Private note saved locally"
        elif self.action == "Fingerprint file":
            b.record(n, file=args[0])
            self.message = "SHA-256 recorded · file contents and path not saved"
        elif self.action == "Verify file":
            match, event = b.verify(n, args[0])
            self.is_error = not match
            self.message = f"Evidence #{event} · " + ("MATCH" if match else "MISMATCH")
        elif self.action == "Save baseline":
            b.mark(args[0])
            self.baseline = args[0]
            self.view = 1
            self.message = f"Baseline saved · {args[0]}"
        elif self.action == "Export full project":
            path, lang = args
            export(b, Path(path).expanduser(), self.baseline, lang.lower() or self.lang)
            self.message = "Report saved · " + path
        elif self.action == "New project":
            b.init(*args)
            self.__init__(b, self.lang)
            return
        self.mode = "list"
        self.refresh(keep)

    def prompt_key(self, key):
        search = self.mode == "search"
        if key == "esc":
            if search:
                self.query = self.original_query
                self.filtered()
            self.mode = "list"
            return
        if key == "enter":
            if search:
                self.mode = "list"
                return
            label, required, options = self.steps[len(self.answers)]
            value = clean(self.buffer)
            if not value and required:
                raise Problem("Enter a value or press Esc to cancel")
            limits = {"Title": 160, "Asset or area": 160, "Project name": 80,
                      "Owner": 80, "Authorized scope": 500, "Baseline name": 60}
            if len(value) > limits.get(label, 2000):
                raise Problem(f"{label} exceeds {limits[label]} characters")
            if value and options and value.lower() not in options:
                raise Problem("Choose " + " / ".join(options))
            if len(self.answers) + 1 < len(self.steps):
                self.answers.append(value)
                self.buffer = ""
            else:
                self.finish()
            return
        if key == "backspace":
            if not search and not self.buffer and self.answers:
                self.buffer = self.answers.pop()
            else:
                self.buffer = self.buffer[:-1]
        elif key == "tab" and not search:
            options = self.steps[len(self.answers)][2]
            if options:
                self.buffer = cycle(options, self.buffer) if self.buffer in options else options[0]
        elif len(key) == 1 and key.isprintable() and len(self.buffer) < 2000:
            self.buffer += key
        if search:
            self.query = self.buffer
            self.index = 0
            self.filtered()

    def choices(self):
        return [(key, label) for key, label in COMMANDS
                if all(term in label.lower() for term in self.buffer.lower().split())]

    def palette_key(self, key):
        if key == "esc":
            self.mode = "list"
        elif key in ("up", "down", "tab"):
            delta = -1 if key == "up" else 1
            self.cursor = (self.cursor + delta) % max(1, len(self.choices()))
        elif key == "enter":
            options = self.choices()
            if options:
                action = options[self.cursor][0]
                self.mode = "list"
                self.list_key(action)
        elif key == "backspace":
            self.buffer = self.buffer[:-1]
            self.cursor = 0
        elif len(key) == 1 and key.isprintable() and len(self.buffer) < 80:
            self.buffer += key
            self.cursor = 0

    def handle(self, key):
        self.message = ""
        self.is_error = False
        try:
            if key == "quit":
                self.alive = False
            elif self.mode == "palette":
                self.palette_key(key)
            elif self.mode in ("search", "form"):
                self.prompt_key(key)
            elif self.mode == "help":
                self.mode = "list"
            elif self.mode == "detail":
                if key in ("esc", "enter", "q", "left"):
                    self.mode = "list"
                    self.offset = 0
                elif key in ("down", "j", "pgdown"):
                    self.offset = min(self.offset + (8 if key == "pgdown" else 1),
                                      getattr(self, "max_offset", 0))
                elif key in ("up", "k", "pgup"):
                    self.offset = max(0, self.offset - (8 if key == "pgup" else 1))
            else:
                self.list_key(key)
        except (ValueError, OSError, sqlite3.Error) as exc:
            self.message, self.is_error = clean(str(exc)), True

    def list_key(self, key):
        if key == "q":
            self.alive = False
        elif key in ("down", "j", "up", "k", "home", "end", "pgup", "pgdown", "g", "G"):
            jump = {"down": 1, "j": 1, "up": -1, "k": -1, "pgup": -8, "pgdown": 8}
            pos = self.index + jump[key] if key in jump else (0 if key in ("home", "g") else len(self.items)-1)
            self.index = max(0, min(pos, len(self.items) - 1))
        elif key in ("tab", "1", "2", "left", "right"):
            self.view = int(key)-1 if key in ("1", "2") else 1-self.view
            if not self.view and self.change:
                keep = self.current.num if self.current else None
                self.change = ""
                self.filtered(keep)
            if self.view and not self.baseline:
                self.message = "Press m to mark the starting point of your next round"
        elif key in (":", "\x0b"):
            self.mode, self.cursor, self.buffer = "palette", 0, ""
        elif key == "?":
            self.mode = "help"
        elif key == "/":
            self.mode = "search"
            self.buffer = self.original_query = self.query
        elif key in ("r", "s", "d", "o", "esc", "c"):
            if key == "r":
                self.risk = cycle(("", *RISKS), self.risk)
            elif key == "s":
                self.state = cycle(("", *STATES), self.state)
            elif key == "d":
                if not self.baseline:
                    self.message = "Mark a baseline with m before filtering changes"
                    return
                self.view = 1
                self.change = cycle(("", *CHANGES), self.change)
            elif key == "o":
                self.order = cycle(ORDERS, self.order)
                self.message = f"Sorted by {self.order} · o changes order"
            else:
                self.query = self.risk = self.state = self.change = ""
            self.index = 0
            self.filtered()
        elif key == "b" and self.baselines:
            self.baseline = cycle(self.baselines, self.baseline)
            self.view = 1
            self.refresh()
        elif key == "m":
            self.start("Save baseline", [("Baseline name", True, ())])
        elif key == "x":
            self.start("Export full project", [
                ("New file · .html / .md / .json", True, ()),
                (f"Language · default {self.lang}", False, ("en", "pt"))])
        elif key == "a":
            self.start("New finding", [
                ("Title", True, ()), ("Asset or area", True, ()), ("Severity", True, RISKS),
                ("Impact", False, ()), ("Recommended fix", False, ()), ("Owner", False, ())])
        elif key == "P":
            self.start("New project", [("Project name", True, ()), ("Authorized scope", True, ())])
        elif key == "p":
            projects = [p["name"] for p in self.book.projects()]
            if len(projects) == 1:
                self.message = "One project · Shift+P to create another"
            else:
                self.book.use(cycle(projects, self.book.project["name"]), persist=False)
                self.__init__(self.book, self.lang)
        elif key == "R":
            self.refresh()
            self.message = "Reloaded"
        elif not self.current and key in ("enter", "e", "t", "n", "v"):
            self.message = "Select a finding first · a to add / c to clear filters"
        elif self.current:
            if key == "enter":
                self.mode = "detail"
            elif key == "t":
                self.start("Retest", [("Result · pass = fixed", True, ("pass", "fail")),
                                      ("Private observation", True, ())])
            elif key == "e":
                self.start("Fingerprint file", [("Local file path", True, ())])
            elif key == "v":
                self.start("Verify file", [("Compare with latest fingerprint", True, ())])
            elif key == "n":
                self.start("Private note", [("Note · excluded from reports", True, ())])


def run(book, lang):
    from .view import draw
    desk = Desk(book, lang)
    with terminal():
        repaint = True
        size = None
        while desk.alive:
            current = dimensions()
            if repaint or current != size:
                size = current
                screen = draw(desk, *size)
                sys.stdout.write(screen.paint(colors()))
                sys.stdout.flush()
                repaint = False
            key = read_key()
            if key is not None:
                if size[0] >= 51 and size[1] >= 15 or key in ("quit", "q"):
                    desk.handle(key)
                repaint = True
