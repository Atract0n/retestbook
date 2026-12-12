import hashlib
import json
import os
from pathlib import Path
import tempfile
import unittest

from retestbook.book import Book, Problem, clean, demo, fingerprint, select
from retestbook.reports import export, public_data


class ProjectTests(unittest.TestCase):
    def setUp(self):
        directory = tempfile.TemporaryDirectory()
        self.addCleanup(directory.cleanup)
        self.path = Path(directory.name)
        self.b = Book(self.path, create=True)
        self.addCleanup(self.b.close)
        self.b.init("Lab", "Fictional assets")
        self.n = self.b.add("Demo finding", "high", "Portal", owner="Jo")

    def test_projects_isolate_ids_and_timeline(self):
        self.b.mark("start")
        self.b.init("Second", "Other workspace")
        self.assertEqual(self.b.findings(), [])
        self.assertEqual(self.b.marks(), [])
        self.assertEqual(self.b.add("Other", "low", "Test"), 1)
        self.b.record(1, "pass", "private")
        self.b.use("lab")
        self.assertEqual(self.b.one(1).state, "open")
        self.assertEqual(len(self.b.history()), 1)
        self.assertEqual(len(self.b.projects()), 2)

    def test_one_shot_project_selection(self):
        self.b.init("Next", "Lab")
        other = Book(self.path, project="Lab")
        self.addCleanup(other.close)
        self.assertEqual(other.project["name"], "Lab")
        fresh = Book(self.path)
        self.addCleanup(fresh.close)
        self.assertEqual(fresh.project["name"], "Next")

    def test_duplicates_and_unknowns(self):
        self.b.mark("v1")
        with self.assertRaises(Problem):
            self.b.mark("V1")
        with self.assertRaises(Problem):
            self.b.init("lab", "Duplicate")
        with self.assertRaises(Problem):
            self.b.use("unknown")
        with self.assertRaises(Problem):
            self.b.findings("no such mark")
        self.assertEqual(self.b.project["name"], "Lab")

    def test_failed_pass_failed(self):
        for result, state in [("fail", "open"), ("pass", "fixed"),
                              ("fail", "reopened"), ("fail", "reopened"), ("pass", "fixed")]:
            self.assertEqual(self.b.record(1, result, "Checked"), state)
            self.assertEqual(self.b.one(1).state, state)
        self.assertEqual(len(self.b.history(1)), 6)

    def test_invalid_action_no_change(self):
        for result, note in [("wrong", "test"), ("pass", " "), (None, "")]:
            with self.assertRaises(Problem):
                self.b.record(1, result, note)
        with self.assertRaises(Problem):
            self.b.record(1, "pass", "Test", self.path / "missing")
        with self.assertRaises(Problem):
            self.b.record(99, "pass", "Test")
        self.assertEqual(len(self.b.history()), 1)
        self.assertEqual(self.b.one(1).state, "open")

    def test_control_characters_and_size(self):
        self.assertEqual(clean("ok\x1b[32m\nz\u202e"), "ok [32m z")
        with self.assertRaises(Problem):
            self.b.add("  ", "high", "Area")
        with self.assertRaises(Problem):
            self.b.add("Test", "invalid", "Area")
        with self.assertRaises(Problem):
            self.b.add("A" * 200, "low", "Area")

    def test_baseline_before_any_findings(self):
        self.b.init("empty", "Demo")
        self.b.mark("first")
        self.b.add("First", "low", "A")
        self.assertEqual(self.b.findings("first")[0].change, "new")

    def test_baseline_in_same_second(self):
        self.b.mark("A")
        self.b.record(1, "pass", "done")
        self.b.mark("B")
        self.b.record(1, note="more")
        self.assertEqual(self.b.findings("A")[0].change, "fixed")
        self.assertEqual(self.b.findings("B")[0].change, "unchanged")
        self.b.record(1, "fail", "again")
        self.assertEqual(self.b.findings("B")[0].change, "reopened")

    def test_local_files(self):
        root = self.path / ".retestbook"
        self.assertEqual((root / ".gitignore").read_text().strip(), "*")
        if os.name == "posix":
            self.assertEqual((root / "book.sqlite3").stat().st_mode & 0o077, 0)

    def test_fingerprint_history(self):
        file = self.path / "private-file-name.log"
        content = b"DO_NOT_STORE" * 110000
        file.write_bytes(content)
        self.assertEqual(fingerprint(file), (hashlib.sha256(content).hexdigest(), len(content)))
        self.b.record(1, file=file)
        first = self.b.history(1)[0]["id"]
        self.assertTrue(self.b.verify(1, file)[0])
        file.write_bytes(b"changed")
        self.assertFalse(self.b.verify(1, file)[0])
        self.b.record(1, "pass", "verified", file)
        self.assertTrue(self.b.verify(1, file)[0])
        self.assertFalse(self.b.verify(1, file, first)[0])
        self.assertEqual(self.b.one(1).evidence, 2)
        db = (self.path / ".retestbook" / "book.sqlite3").read_bytes()
        self.assertNotIn(b"DO_NOT_STORE", db)
        self.assertNotIn(file.name.encode(), db)

    def test_verify_without_evidence(self):
        with self.assertRaises(Problem):
            self.b.verify(1, self.path / "x")
        with self.assertRaises(Problem):
            fingerprint(self.path)

    def test_multiword_filter(self):
        self.assertEqual(len(select(self.b.findings(), "portal jo")), 1)
        self.assertEqual(select(self.b.findings(), risk="low"), [])
        self.assertEqual(select(self.b.findings(), state="fixed"), [])

    def test_report_privacy_and_escaping(self):
        self.b.add("<strong>Review & test</strong>", "medium", "[demo](hidden)")
        f = self.path / "evidence.txt"
        f.write_bytes(b"private")
        self.b.record(1, "pass", "PRIVATE_NOTE_SENTINEL", f)
        for ext in ("md", "html", "json"):
            path = export(self.b, self.path / ("result." + ext), lang="pt")
            output = path.read_text(encoding="utf-8")
            for secret in ("PRIVATE_NOTE_SENTINEL", str(self.path), f.name, fingerprint(f)[0]):
                self.assertNotIn(secret, output)
            if ext == "json":
                self.assertEqual(json.loads(output)["totals"]["fixed"], 1)
            else:
                self.assertIn("Achados", output)
                self.assertNotIn("<strong>Review & test", output)
            if ext == "md":
                self.assertNotIn("[demo](hidden)", output)
            with self.assertRaises(Problem):
                export(self.b, path)
            self.assertEqual(path.read_text(encoding="utf-8"), output)

    def test_demo_summary(self):
        b = demo()
        self.addCleanup(b.close)
        report = public_data(b, "round-1")
        self.assertTrue(report["demo"])
        self.assertEqual(report["changes"], dict(new=2, reopened=1, fixed=2, unresolved=1, unchanged=0))
        self.assertEqual(sum(report["totals"].values()), 6)
        self.assertEqual(self.b.one(1).title, "Demo finding")

    def test_unsupported_report(self):
        for ext in ("txt", "pdf"):
            with self.assertRaises(Problem):
                export(self.b, self.path / ("report." + ext))
