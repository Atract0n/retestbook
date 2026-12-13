import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

from retestbook.book import demo
from retestbook.terminal import width
from retestbook.ui import Desk
from retestbook.view import draw


class DeskTests(unittest.TestCase):
    def setUp(self):
        self.b = demo()
        self.addCleanup(self.b.close)
        self.d = Desk(self.b)

    def keys(self, *keys):
        for key in keys:
            self.d.handle(key)

    def type_lines(self, *values):
        for text in values:
            self.keys(*text, "enter")

    def test_command_search(self):
        self.keys(":", *"report")
        self.assertIn("Export full project", draw(self.d, 90, 24).row(4, False))
        self.keys("enter")
        self.assertEqual(self.d.action, "Export full project")
        self.keys("esc", "\x0b", *"new project", "enter")
        self.assertEqual(self.d.action, "New project")
        self.type_lines("Scratch")
        self.keys("backspace")
        self.assertEqual(self.d.buffer, "Scratch")
        self.keys("esc", ":", *"zzzzzz", "enter")
        self.assertEqual(self.d.mode, "palette")
        self.keys("esc")
        self.assertEqual(self.d.mode, "list")

    def test_search_keyboard(self):
        self.keys("/", *"biLLing")
        self.assertEqual(self.d.current.num, 2)
        self.keys("enter", "s")
        self.assertIsNone(self.d.current)
        self.keys("c", "r", "r")
        self.assertEqual(len(self.d.items), 2)
        self.keys("j")
        self.assertEqual(self.d.current.num, 5)
        self.keys("k", "enter")
        self.assertEqual(self.d.mode, "detail")
        self.keys("esc", "tab")
        self.assertEqual(self.d.view, 1)
        self.keys("c", "G")
        self.assertEqual(self.d.index, 5)
        self.keys("g", "/", "X", "esc")
        self.assertEqual(self.d.query, "")

    def test_change_filter_and_sort(self):
        self.keys("d")
        self.assertEqual([i.num for i in self.d.items], [5, 6])
        self.keys("d", "d")
        self.assertEqual([i.num for i in self.d.items], [1])
        self.assertEqual(self.d.view, 1)
        self.assertIn("d reopened", draw(self.d, 86, 22).row(4, False))
        self.keys("tab", "o")
        self.assertEqual([i.num for i in self.d.items], [1, 2, 3, 4, 5, 6])
        self.keys("o")
        self.assertEqual(self.d.current.asset, "Billing")
        self.keys("o")
        self.assertEqual(self.d.current.owner, "Dani")
        self.keys("s", "d", "d")
        self.assertFalse(self.d.items)
        self.keys("c")
        self.assertEqual(len(self.d.items), 6)

    def test_form_validates_before_advancing(self):
        self.keys("a")
        self.type_lines("x" * 161)
        self.assertTrue(self.d.is_error)
        self.assertFalse(self.d.answers)
        self.keys("backspace", "enter")
        self.assertEqual(len(self.d.answers), 1)

    def test_wizard_and_retest(self):
        self.keys("a")
        self.type_lines("Release review", "Desk")
        self.keys("tab", "enter")
        self.type_lines("", "", "Nora")
        self.assertEqual(self.d.current.num, 7)
        self.keys("m")
        self.type_lines("second")
        self.keys("t")
        self.type_lines("pass", "confirmed")
        self.assertEqual(self.d.current.change, "fixed")
        self.keys("t")
        self.type_lines("fail", "back again")
        self.assertEqual(self.d.current.state, "reopened")
        self.keys("b")
        self.assertEqual(self.d.baseline, "round-1")

    def test_cancel_and_validation(self):
        self.keys("a", "enter")
        self.assertTrue(self.d.is_error)
        self.keys("esc", "t")
        self.type_lines("bad")
        self.assertTrue(self.d.is_error)
        self.keys("esc", "n", "q", "esc")
        self.assertEqual(len(self.b.history()), 12)
        self.keys("q")
        self.assertFalse(self.d.alive)

    def test_new_and_switch_projects(self):
        self.keys("P")
        self.type_lines("Other", "Local")
        self.assertEqual(len(self.d.all), 0)
        self.keys("p")
        self.assertEqual(len(self.d.all), 6)

    def test_files_and_report(self):
        with tempfile.TemporaryDirectory() as d:
            f = Path(d) / "my evidence.txt"
            f.write_text("alpha")
            self.keys("e")
            self.type_lines(str(f))
            self.assertEqual(self.d.current.evidence, 1)
            self.keys("v")
            self.type_lines(str(f))
            self.assertIn("MATCH", self.d.message)
            self.keys("s", "x")
            path = Path(d) / "report.json"
            self.type_lines(str(path), "pt")
            self.assertEqual(len(json.loads(path.read_text(encoding="utf-8"))["findings"]), 6)

    def test_desktop_and_compact_layout(self):
        for w, h in [(35, 10), (51, 15), (68, 20), (80, 24), (108, 22), (145, 40)]:
            for key in ["1", "tab", "enter", "esc", "?", "esc", "a", "esc", "/", "esc"]:
                self.keys(key)
                frame = draw(self.d, w, h)
                for y in range(h):
                    self.assertLessEqual(width(frame.row(y, False)), w)
                    self.assertNotIn("\033", frame.row(y, False))
        self.keys("enter")
        screen = draw(self.d, 108, 26)
        self.assertIn("Access review", screen.row(3, False))


class CliTests(unittest.TestCase):
    def test_noninteractive(self):
        with tempfile.TemporaryDirectory() as tmp:
            def run(*args, status=0):
                p = subprocess.run([sys.executable, "-m", "retestbook", "--dir", tmp, *args],
                                   text=True, capture_output=True, timeout=10)
                self.assertEqual(p.returncode, status, p.stderr)
                return p.stdout

            self.assertIn("DEMO", run("demo"))
            self.assertFalse((Path(tmp) / ".retestbook").exists())
            run("list", status=2)
            run("init", "Test", "--scope", "Local")
            run("add", "Review", "--asset", "Portal", "--risk", "low")
            run("mark", "before")
            run("retest", "RB-001", "pass", "--note", "private")
            data = json.loads(run("diff", "before", "--json"))
            self.assertEqual(data[0]["change"], "fixed")
            self.assertEqual(json.loads(run("diff", "before", "--change", "new", "--json")), [])
            run("add", "Other", "--asset", "Area", "--risk", "medium")
            self.assertEqual(json.loads(run("list", "--order", "id", "--json"))[0]["id"], "RB-001")
            self.assertIn("private", run("show", "1"))
            output = Path(tmp) / "test.md"
            run("export", str(output))
            run("attach", "1", str(output))
            run("verify", "1", str(output))
            output.write_text("changed")
            run("verify", "1", str(output), status=1)
            run("export", str(output), status=2)

    @unittest.skipUnless(os.name == "posix", "PTY test requires POSIX")
    def test_real_terminal(self):
        import pty
        import select
        import time
        import termios

        master, slave = pty.openpty()
        before = termios.tcgetattr(slave)
        env = dict(os.environ, TERM="xterm-256color", COLUMNS="122", LINES="27", NO_COLOR="1")
        p = subprocess.Popen([sys.executable, "-m", "retestbook", "demo"],
                             stdin=slave, stdout=slave, stderr=slave, env=env)
        def expect(text):
            deadline = time.monotonic()+5
            seen = b""
            while time.monotonic() < deadline:
                if select.select([master], [], [], .2)[0]:
                    seen += os.read(master, 32768)
                    if text in seen:
                        return
            self.fail(f"{text!r} missing: {seen[-400:]}")
        try:
            expect(b"TIMELINE")
            input_flags = termios.ICANON | termios.ECHO
            self.assertEqual(termios.tcgetattr(slave)[3] & input_flags, 0)
            os.write(master, b"/billing\r")
            expect(b"/ billing")
            os.write(master, b"\r")
            expect(b"RECOMMENDED FIX")
            os.write(master, b"q2")
            expect(b"vs round-1")
            os.write(master, b"q")
            # Keep draining the PTY until the program leaves its alternate
            # screen. TCSADRAIN can block on macOS while bytes are unread.
            expect(b"\x1b[?25h\x1b[?1049l")
            self.assertEqual(p.wait(timeout=4), 0)
            after = termios.tcgetattr(slave)
            if sys.platform == "darwin":
                # Darwin can set PENDIN when restoring canonical input.
                # It is transient kernel state, not a terminal setting.
                for attrs in (before, after):
                    attrs[3] &= ~termios.PENDIN
            self.assertEqual(after, before)
        finally:
            if p.poll() is None:
                p.kill()
                p.wait()
            os.close(master)
            os.close(slave)
