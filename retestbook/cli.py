"""Command-line entry point. The CLI and the desk share the same operations."""

import argparse
import json
from pathlib import Path
import sqlite3
import sys

from . import __version__
from .book import Book, CHANGES, ORDERS, Problem, RISKS, STATES, clean, demo, select
from .reports import export, public_data
from .terminal import interactive


def finding_id(value):
    try:
        num = int(value.upper().removeprefix("RB-"))
        if 0 < num < 2**63:
            return num
    except ValueError:
        pass
    raise argparse.ArgumentTypeError("Enter an ID such as 1 or RB-001")


def parser():
    p = argparse.ArgumentParser(prog="retestbook", description="Offline notebook for evidence and retests.",
                                epilog="Start with 'retestbook demo'. Run without a subcommand to open the desk.")
    p.add_argument("--version", action="version", version=f"%(prog)s {__version__}")
    p.add_argument("--dir", type=Path, default=Path.cwd(), help="parent of the .retestbook directory")
    p.add_argument("-p", "--project", help="select a project for one command")
    p.add_argument("--lang", default="en", choices=["en", "pt"], help="report language")
    commands = p.add_subparsers(dest="command", metavar="COMMAND")

    def cmd(name, description):
        return commands.add_parser(name, help=description, description=description)

    init = cmd("init", "Create and select a project")
    init.add_argument("name")
    init.add_argument("--scope", required=True)
    cmd("projects", "List local projects")
    cmd("use", "Select the default project").add_argument("name")
    cmd("desk", "Open the interactive workbench")
    example = cmd("demo", "Try a fictional project in memory")
    example.add_argument("--plain", action="store_true", help="print the comparison and exit")
    example.add_argument("--export", type=Path, help="write a sample .html, .md or .json report")
    example.add_argument("--json", action="store_true", help="print demo data as JSON")
    add = cmd("add", "Record a finding")
    add.add_argument("title")
    add.add_argument("--risk", choices=RISKS, required=True)
    add.add_argument("--asset", required=True)
    add.add_argument("--owner", default="")
    add.add_argument("--impact", default="")
    add.add_argument("--fix", default="")
    for name, desc in [("list", "List and search findings"), ("diff", "Compare against a baseline")]:
        pr = cmd(name, desc)
        if name == "diff":
            pr.add_argument("baseline")
            pr.add_argument("--change", choices=CHANGES)
        pr.add_argument("--order", choices=ORDERS, default="risk")
        pr.add_argument("--search", default="")
        pr.add_argument("--risk", choices=RISKS + ("",), default="", metavar="LEVEL")
        pr.add_argument("--state", choices=STATES + ("",), default="", metavar="STATE")
        pr.add_argument("--json", action="store_true")
    for name, desc in [("show", "Display details including private notes"),
                       ("note", "Add a private observation"),
                       ("attach", "Record the SHA-256 and size of a local file"),
                       ("verify", "Compare a local file to a saved fingerprint"),
                       ("retest", "Record a pass or fail and update the finding state")]:
        pr = cmd(name, desc)
        pr.add_argument("id", type=finding_id)
        if name == "note":
            pr.add_argument("text")
        elif name in ("attach", "verify"):
            pr.add_argument("file", type=Path)
            if name == "verify":
                pr.add_argument("--event", type=int, help="select an earlier evidence event")
        elif name == "retest":
            pr.add_argument("result", choices=["pass", "fail"])
            pr.add_argument("--note", required=True)
            pr.add_argument("--file", type=Path)
    cmd("mark", "Name a baseline for future comparison").add_argument("name")
    cmd("marks", "List available baselines")
    exp = cmd("export", "Write a new HTML, Markdown or JSON report for the full project")
    exp.add_argument("file", type=Path)
    exp.add_argument("--since", help="baseline name")
    return p


def listing(b, since=None, query="", risk="", state="", as_json=False, change="", order="risk"):
    if as_json:
        data = public_data(b, since, (query, risk, state, change, order))
        print(json.dumps(data["findings"],
                         ensure_ascii=False, indent=2))
        return
    items = select(b.findings(since), query, risk, state, change, order)
    print("/// RETESTBOOK   " + clean(b.project["name"])
          + ("   /   vs " + clean(since) if since else "") + ("   [DEMO]" if b.memory else ""))
    if not items:
        print("No matching findings.")
    for item in items:
        status = (item.change or item.state).upper()
        print(clean(f"{item.ref}  {item.risk.upper():8}  {status:11}  {item.title}  ·  {item.asset}"))


def dispatch(b, a):
    op = a.command
    if op == "init":
        b.init(a.name, a.scope)
        print("Selected " + b.project["name"])
    elif op == "use":
        b.use(a.name)
        print("Selected " + b.project["name"])
    elif op == "projects":
        for item in b.projects():
            print("*" if item["id"] == b.pid else " ", clean(item["name"]), f"({item['total']})")
    elif op == "demo" and a.export:
        print(clean(export(b, a.export, "round-1", a.lang)))
    elif op in (None, "demo", "desk"):
        if not interactive() or (op == "demo" and (a.plain or a.json)):
            listing(b, "round-1" if b.memory else None, as_json=getattr(a, "json", False))
        else:
            from .ui import run
            run(b, a.lang)
    elif op == "add":
        print(f"RB-{b.add(a.title, a.risk, a.asset, a.impact, a.fix, a.owner):03d}")
    elif op in ("list", "diff"):
        listing(b, getattr(a, "baseline", None), a.search, a.risk, a.state, a.json,
                getattr(a, "change", ""), a.order)
    elif op == "show":
        i = b.one(a.id)
        print(f"{i.ref}   {i.risk.upper()} / {i.state.upper()}   {i.title}")
        print(i.asset, "·", i.owner or "unassigned")
        print("Impact   ", i.impact)
        print("Next step", i.remedy)
        for e in b.history(a.id):
            print(f"#{e['id']}  {e['at']}  {e['kind']}  {e['note']}")
            if e["digest"]:
                print(f"   SHA-256 {e['digest']}   {e['size']} bytes")
    elif op == "attach":
        b.record(a.id, file=a.file)
        event = b.history(a.id)[0]
        print(f"#{event['id']}  {event['digest']}  {event['size']} bytes")
    elif op == "verify":
        match, event = b.verify(a.id, a.file, a.event)
        print("MATCH" if match else "MISMATCH", f"event #{event}")
        return 0 if match else 1
    elif op == "note":
        b.record(a.id, note=a.text)
        print("Private note recorded")
    elif op == "retest":
        print(b.record(a.id, a.result, a.note, a.file))
    elif op == "mark":
        b.mark(a.name)
        print("Baseline saved · " + clean(a.name))
    elif op == "marks":
        for name in b.marks():
            print(clean(name))
    elif op == "export":
        print(clean(export(b, a.file, a.since, a.lang)))
    return 0


def main(argv=None):
    p = parser()
    a = p.parse_args(argv)
    if a.project and a.command in ("init", "use", "demo"):
        p.error("Do not combine --project with init, use or demo")
    try:
        if a.command is None and not (a.dir / ".retestbook" / "book.sqlite3").exists():
            p.print_help()
            return 0
        b = demo() if a.command == "demo" else Book(a.dir, create=a.command == "init", project=a.project)
        try:
            return dispatch(b, a)
        finally:
            b.close()
    except KeyboardInterrupt:
        return 130
    except (Problem, OSError, sqlite3.Error, UnicodeError) as exc:
        print("retestbook:", clean(exc), file=sys.stderr)
        return 2
