"""SQLite-backed casebook. Changes and evidence are recorded as events."""

from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime, timezone
from hashlib import sha256
from pathlib import Path
import sqlite3
import unicodedata

RISKS = ("critical", "high", "medium", "low", "info")
STATES = ("open", "reopened", "fixed")
CHANGES = ("new", "fixed", "reopened", "unresolved", "unchanged")
ORDERS = ("risk", "id", "asset", "owner")

SCHEMA = """
CREATE TABLE projects (
    id INTEGER PRIMARY KEY, name TEXT NOT NULL UNIQUE COLLATE NOCASE,
    scope TEXT NOT NULL, created TEXT NOT NULL
);
CREATE TABLE preferences (id INTEGER PRIMARY KEY CHECK(id=1), active INTEGER REFERENCES projects);
CREATE TABLE findings (
    id INTEGER PRIMARY KEY, project INTEGER NOT NULL REFERENCES projects, num INTEGER NOT NULL,
    title TEXT NOT NULL, risk TEXT NOT NULL, asset TEXT NOT NULL, impact TEXT NOT NULL,
    remedy TEXT NOT NULL, owner TEXT NOT NULL, UNIQUE(project, num)
);
CREATE TABLE events (
    id INTEGER PRIMARY KEY, finding INTEGER NOT NULL REFERENCES findings,
    kind TEXT NOT NULL, state TEXT NOT NULL, note TEXT NOT NULL,
    digest TEXT NOT NULL, size INTEGER NOT NULL, at TEXT NOT NULL
);
CREATE INDEX event_order ON events(finding, id);
CREATE TABLE marks (
    project INTEGER NOT NULL REFERENCES projects, name TEXT NOT NULL COLLATE NOCASE,
    seq INTEGER NOT NULL, at TEXT NOT NULL, UNIQUE(project, name)
);
PRAGMA user_version=1;
"""


class Problem(ValueError):
    """An expected input error, suitable for the user interface."""


def clean(value):
    """Never send pasted control codes or bidi overrides to a terminal."""
    return "".join(" " if unicodedata.category(c) in {"Cc", "Cf", "Cs", "Zl", "Zp"}
                   else c for c in str(value)).strip()


def field(value, name, limit=160, required=True):
    value = clean(value)
    if required and not value:
        raise Problem(f"{name} is required")
    if len(value) > limit:
        raise Problem(f"{name} exceeds {limit} characters")
    return value


def now():
    return datetime.now(timezone.utc).isoformat(timespec="seconds").replace("+00:00", "Z")


def fingerprint(filename):
    """Read in bounded chunks. Never retain paths or bytes."""
    path = Path(filename).expanduser()
    if not path.is_file():
        raise Problem("Choose a regular, readable file")
    h = sha256()
    size = 0
    with path.open("rb") as stream:
        while chunk := stream.read(1024 * 1024):
            h.update(chunk)
            size += len(chunk)
    return h.hexdigest(), size


@dataclass(frozen=True)
class Finding:
    num: int
    title: str
    risk: str
    asset: str
    impact: str
    remedy: str
    owner: str
    state: str
    evidence: int
    updated: str
    change: str = ""
    before: str = ""

    @property
    def ref(self):
        return f"RB-{self.num:03d}"


def compare(before, after):
    if not before:
        return "new"
    if before == "fixed":
        return "unchanged" if after == "fixed" else "reopened"
    return "fixed" if after == "fixed" else "unresolved"


class Book:
    def __init__(self, folder=None, *, create=False, project=None, memory=False):
        self.memory = memory
        if memory:
            self.db = sqlite3.connect(":memory:")
            self.db.executescript(SCHEMA)
        else:
            root = Path(folder or ".").expanduser() / ".retestbook"
            path = root / "book.sqlite3"
            fresh = not path.exists()
            if fresh and not create:
                raise Problem("No notebook here. Run 'retestbook init NAME --scope SCOPE' or 'retestbook demo'.")
            if fresh:
                root.mkdir(parents=True, mode=0o700, exist_ok=True)
                path.touch(mode=0o600, exist_ok=False)
                try:
                    with (root / ".gitignore").open("x", encoding="utf-8") as f:
                        f.write("*\n")
                except FileExistsError:
                    pass
            self.db = sqlite3.connect(path, isolation_level="IMMEDIATE")
            if fresh:
                self.db.executescript(SCHEMA)
        self.db.row_factory = sqlite3.Row
        self.db.execute("PRAGMA foreign_keys=ON")
        if self.db.execute("PRAGMA user_version").fetchone()[0] != 1:
            self.db.close()
            raise Problem("Unsupported notebook version")
        active = self.db.execute("SELECT active FROM preferences WHERE id=1").fetchone()
        self.pid = active[0] if active else None
        if project:
            self.use(project, persist=False)

    def close(self):
        self.db.close()

    def init(self, name, scope):
        name = field(name, "Project", 80)
        scope = field(scope, "Scope", 500)
        with self.db:
            try:
                pid = self.db.execute("INSERT INTO projects(name,scope,created) VALUES(?,?,?)",
                                      (name, scope, now())).lastrowid
            except sqlite3.IntegrityError:
                raise Problem("Project already exists") from None
            self.db.execute("INSERT OR REPLACE INTO preferences VALUES(1,?)", (pid,))
        self.pid = pid

    def use(self, name, persist=True):
        row = self.db.execute("SELECT id FROM projects WHERE name=?", (name,)).fetchone()
        if not row:
            raise Problem("Unknown project. Use 'projects' to list names.")
        if persist:
            with self.db:
                self.db.execute("INSERT OR REPLACE INTO preferences VALUES(1,?)", (row[0],))
        self.pid = row[0]

    def projects(self):
        return self.db.execute("""SELECT p.*,COUNT(f.id) AS total FROM projects p
                               LEFT JOIN findings f ON f.project=p.id GROUP BY p.id ORDER BY p.name""").fetchall()

    @property
    def project(self):
        row = self.db.execute("SELECT * FROM projects WHERE id=?", (self.pid,)).fetchone()
        if not row:
            raise Problem("Initialize a project first")
        return row

    def _event(self, fid, kind, state, note="", proof=("", 0)):
        return self.db.execute(
            "INSERT INTO events(finding,kind,state,note,digest,size,at) VALUES(?,?,?,?,?,?,?)",
            (fid, kind, state, note, *proof, now())).lastrowid

    def add(self, title, risk, asset, impact="", remedy="", owner=""):
        if risk not in RISKS:
            raise Problem("Choose " + ", ".join(RISKS))
        values = (field(title, "Title"), risk, field(asset, "Asset"),
                  field(impact, "Impact", 2000, False), field(remedy, "Remedy", 2000, False),
                  field(owner, "Owner", 80, False))
        with self.db:
            self.db.execute("BEGIN IMMEDIATE")
            num = self.db.execute("SELECT COALESCE(MAX(num),0)+1 FROM findings WHERE project=?",
                                  (self.pid,)).fetchone()[0]
            fid = self.db.execute("""INSERT INTO findings(project,num,title,risk,asset,impact,remedy,owner)
                                  VALUES(?,?,?,?,?,?,?,?)""", (self.pid, num, *values)).lastrowid
            self._event(fid, "created", "open")
        return num

    def record(self, num, result=None, note="", file=None):
        """Append one atomic observation. A failed retest can reopen a fixed finding."""
        if result not in (None, "pass", "fail"):
            raise Problem("Retest result must be pass or fail")
        proof = fingerprint(file) if file else ("", 0)
        note = field(note, "Note", 2000, required=bool(result) or not file)
        with self.db:
            self.db.execute("BEGIN IMMEDIATE")
            item = self.db.execute("""SELECT f.id, e.state FROM findings f JOIN events e ON f.id=e.finding
                                   WHERE f.project=? AND f.num=? ORDER BY e.id DESC LIMIT 1""",
                                   (self.pid, num)).fetchone()
            if not item:
                raise Problem("Finding not found in this project")
            state = item["state"]
            kind = "evidence" if file else "note"
            if result:
                kind = result
                state = "fixed" if result == "pass" else ("open" if state == "open" else "reopened")
            self._event(item["id"], kind, state, note, proof)
        return state

    def verify(self, num, file, event=None):
        rows = [e for e in self.history(num) if e["digest"] and (event is None or e["id"] == event)]
        if not rows:
            raise Problem("No matching evidence record")
        expected = rows[0]
        return fingerprint(file) == (expected["digest"], expected["size"]), expected["id"]

    def history(self, num=None):
        return self.db.execute("""SELECT e.*, f.num, f.title, f.asset FROM events e
            JOIN findings f ON e.finding=f.id WHERE f.project=? AND (? IS NULL OR f.num=?)
            ORDER BY e.id DESC""", (self.pid, num, num)).fetchall()

    def mark(self, name):
        name = field(name, "Baseline", 60)
        try:
            with self.db:
                self.db.execute("""INSERT INTO marks(project,name,seq,at)
                    SELECT ?,?,COALESCE(MAX(e.id),0),? FROM events e
                    JOIN findings f ON f.id=e.finding WHERE f.project=?""", (self.pid, name, now(), self.pid))
        except sqlite3.IntegrityError:
            raise Problem("Baseline already exists. Choose a new name.") from None

    def marks(self):
        return [r[0] for r in self.db.execute(
            "SELECT name FROM marks WHERE project=? ORDER BY rowid DESC", (self.pid,))]

    def findings(self, since=None):
        seq = None
        if since is not None:
            mark = self.db.execute("SELECT seq FROM marks WHERE project=? AND name=?",
                                   (self.pid, since)).fetchone()
            if not mark:
                raise Problem("Unknown baseline. See 'marks'.")
            seq = mark[0]
        rows = self.db.execute("""
            SELECT f.num,f.title,f.risk,f.asset,f.impact,f.remedy,f.owner,e.state,
                   (SELECT COUNT(*) FROM events a WHERE a.finding=f.id AND a.digest!='') proofs,
                   e.at, (SELECT b.state FROM events b WHERE b.finding=f.id AND b.id<=?
                          ORDER BY b.id DESC LIMIT 1) previous
            FROM findings f JOIN events e ON e.id=(SELECT MAX(c.id) FROM events c WHERE c.finding=f.id)
            WHERE f.project=? ORDER BY f.num""", (seq, self.pid))
        items = [Finding(*tuple(r)[:-1], compare(r["previous"], r["state"]) if since else "",
                         r["previous"] or "") for r in rows]
        return sorted(items, key=lambda i: (i.state == "fixed", RISKS.index(i.risk), i.num))

    def one(self, num):
        for f in self.findings():
            if f.num == num:
                return f
        raise Problem("Finding not found in this project")


def select(items, query="", risk="", state="", change="", order="risk"):
    terms = query.casefold().split()
    matches = []
    for item in items:
        if (risk and item.risk != risk) or (state and item.state != state) or (change and item.change != change):
            continue
        if terms:
            text = " ".join((item.ref, item.title, item.asset, item.risk, item.state,
                             item.owner, item.change)).casefold()
            if not all(term in text for term in terms):
                continue
        matches.append(item)
    if order == "id":
        matches.sort(key=lambda item: item.num)
    elif order in ("asset", "owner"):
        matches.sort(key=lambda item: (not getattr(item, order), getattr(item, order).casefold(), item.num))
    return matches


def demo():
    """Synthetic data only. Never opens a project on disk."""
    b = Book(memory=True)
    b.init("Northwind Studio", "Fictional training workspace · billing, identity and support")
    samples = [
        ("Access review missing for former staff", "high", "Identity", "Jules",
         "Reviewers cannot confirm access has ended.", "Record an access review for every departure."),
        ("Archive retention exceeds policy", "medium", "Billing", "Sam",
         "Old statements remain available beyond the retention window.", "Apply the approved retention policy."),
        ("Missing owner on support exports", "low", "Support", "Dani",
         "Review requests can stall.", "Assign a team to exported cases."),
        ("Recovery drill has no sign-off", "medium", "Operations", "Lee",
         "The team lacks a record of restoration approval.", "Record the approver and drill date."),
        ("Audit events missing timestamps", "high", "Portal", "Imani",
         "Reviewers cannot reconstruct the timeline.", "Record UTC timestamps on every audit event."),
        ("Help page references old policy", "info", "Docs", "Sol",
         "Staff may reference prior guidance.", "Link to the current policy."),
    ]
    def create(index):
        title, risk, asset, owner, impact, remedy = samples[index]
        return b.add(title, risk, asset, impact, remedy, owner)
    for i in range(4):
        create(i)
    b.record(1, "pass", "Review complete for the first sample.")
    b.mark("round-1")
    b.record(1, "fail", "Two new sample records have no reviewer.")
    b.record(2, "pass", "Updated schedule confirmed.")
    b.record(3, "pass", "A support owner is now visible.")
    b.record(4, "fail", "Approval is still missing.")
    create(4)
    create(5)
    b.record(5, note="Check a second sample after the next release.")
    return b
