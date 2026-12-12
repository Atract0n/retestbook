"""Responsive layouts shared by the interactive desk and plain-text previews."""

from collections import Counter
import textwrap

from .terminal import RISK_COLOR, STATE_COLOR, Screen, fit, width
from . import __version__


def line(s, y, left, right, style="rule"):
    s.put(y, left, "─" * max(0, right - left), style)


def hints(s, y, pairs, start=1):
    x = start
    for key, text in pairs:
        if x + width(key + text) + 1 > s.cols:
            break
        s.put(y, x, key, "key")
        s.put(y, x + width(key) + 1, text, "faint")
        x += width(key + text) + 3


def header(s, d):
    w = s.cols
    narrow = w < 75
    s.put(0, 1, " /// ", "badge")
    s.put(0, 7, "RETESTBOOK", "bold")
    if not narrow:
        s.put(0, 19, "v" + __version__, "faint")
    badge = " DEMO " if d.book.memory else " LOCAL "
    s.put(0, w-len(badge)-1, badge, "badge" if d.book.memory else "good")
    name_x = 20 if narrow else 30
    s.put(0, name_x, d.book.project["name"], "blue", w-name_x-len(badge)-3)
    line(s, 1, 1, w-1)
    if d.view and d.baseline:
        counts = Counter(i.change for i in d.all)
        entries = [("NEW", counts["new"], "blue"), ("FIXED", counts["fixed"], "good"),
                   ("REOPENED", counts["reopened"], "orange"), ("STILL OPEN", counts["unresolved"], "warn")]
    else:
        counts = Counter(i.state for i in d.all)
        entries = [("TOTAL", len(d.all), "bold"), ("OPEN", counts["open"], "warn"),
                   ("REOPENED", counts["reopened"], "orange"), ("FIXED", counts["fixed"], "good")]
    ends = w-2 if w < 96 else w - 32
    for n, (title, value, color) in enumerate(entries):
        x = 1 + ends*n//4
        s.put(2, x, str(value), color)
        s.put(2, x+len(str(value))+1, title, "faint", ends//4-len(str(value))-1)
    if w >= 96:
        fixed = sum(i.state == "fixed" for i in d.all)
        percent = fixed * 100 // max(1, len(d.all))
        size = round(16 * percent / 100)
        s.put(2, w-29, "━" * size, "good")
        s.put(2, w-29+size, "━" * (16-size), "rule")
        s.put(2, w-12, f"{percent:3d}% fixed", "good")
    line(s, 3, 1, w-1)
    s.put(4, 1, " 1 Findings ", "tab" if not d.view else "faint")
    s.put(4, 14, " 2 Compare ", "tab" if d.view else "faint")
    if d.view:
        label = "vs " + (d.baseline or "no baseline")
        if d.change:
            label = "d " + d.change + " · " + label
        s.put(4, 27, label, "orange" if d.change else "blue", w-40)
    elif w >= 67:
        s.put(4, 27, "o sort by " + d.order, "faint")
    s.put(4, w-13, f"{len(d.items)}/{len(d.all)} rows", "faint")
    q = d.query + ("▎" if d.mode == "search" else "")
    s.put(5, 1, "/ " + (q or "search"), "orange" if q else "faint", w-35)
    s.put(5, w-33, "r " + (d.risk or "all risks"), "key" if d.risk else "faint", 14)
    s.put(5, w-17, "s " + (d.state or "all states"), "key" if d.state else "faint", 15)
    line(s, 6, 1, w-1)


def wrapped(text, length):
    """Wrap by terminal columns, including full-width text."""
    lines = []
    for value in textwrap.wrap(text, max(4, length)) or [""]:
        run, used = "", 0
        for c in value:
            n = width(c)
            if used+n > length:
                lines.append(run)
                run, used = "", 0
            run += c
            used += n
        lines.append(run)
    return lines


def inspector(s, d, left, top, bottom, compact=False):
    i = d.current
    if not i:
        return
    space = s.cols-left-2
    lines = []

    def write(text, style="text"):
        lines.extend((t, style) for t in wrapped(text, space))

    write(f"{i.ref}  /  {i.risk.upper()}  /  {i.state.upper()}", RISK_COLOR[i.risk])
    write(i.title, "bold")
    write(f"{i.asset}  ·  {i.owner or 'unassigned'}", "blue")
    if d.baseline:
        write(f"{d.baseline}   {i.before or '—'} → {i.state}", "faint")
    if compact:
        write("")
        write("TIMELINE", "orange")
    else:
        for label, value in [("Impact", i.impact), ("Recommended fix", i.remedy)]:
            if value:
                write("")
                write(label.upper(), "orange")
                write(value)
        write("")
        write(f"TIMELINE   /   {i.evidence} fingerprints", "orange")
    for e in d.book.history(i.num):
        write(f"#{e['id']}   {e['kind'].upper()}   {e['at'][:16].replace('T',' ')} UTC", "faint")
        if e["note"]:
            write(e["note"])
        if e["digest"]:
            write(f"SHA-256   {e['size']} bytes", "blue")
            write(e["digest"] if not compact else e["digest"][:18] + "…", "blue")
        if not compact:
            write("")
    if compact:
        start = 0
    else:
        d.max_offset = max(0, len(lines) - (bottom-top))
        start = min(d.max_offset, d.offset)
    for y, (text, style) in enumerate(lines[start:start+bottom-top], top):
        s.put(y, left, text, style, space)


def table(s, d, bottom):
    w = s.cols
    split = w >= 108 and bottom >= 14
    end = min(w-39, int(w*.64)) if split else w-1
    if split:
        for y in range(7, bottom):
            s.put(y, end+1, "│", "rule")
        inspector(s, d, end+3, 7, bottom, compact=True)
    state_x = end - 12
    title_x = 21 if end >= 62 else 11
    s.put(7, 3, "ID", "faint")
    if title_x == 21:
        s.put(7, 11, "RISK", "faint")
    s.put(7, title_x, "FINDING", "faint")
    s.put(7, state_x, "CHANGE" if d.view else "STATE", "faint")
    if not d.items:
        s.put(9, 2, "No matches · c clears filters" if d.all else "Empty notebook · press a to add a finding", "warn")
        return
    count = max(1, bottom-8)
    two = count >= 2*min(len(d.items), 6) and w >= 68
    if two:
        count //= 2
    start = max(0, min(d.index - count//2, len(d.items)-count))
    for j, item in enumerate(d.items[start:start+count]):
        y = 8 + j * (2 if two else 1)
        active = start+j == d.index
        if active:
            s.put(y, 1, "›", "orange")
        state = item.change if d.view else item.state
        s.put(y, 3, item.ref, "orange" if active else "faint", 7)
        if title_x == 21:
            s.put(y, 11, item.risk.upper(), RISK_COLOR[item.risk], 9)
        s.put(y, title_x, fit(item.title, state_x-title_x-1, True),
              "focus" if active else "text")
        s.put(y, state_x, (state or "—").upper(), STATE_COLOR.get(state,"faint"))
        if two:
            label = f"{item.asset}  /  {item.owner or 'unassigned'}"
            if item.evidence:
                label += f"  ·  {item.evidence} files"
            s.put(y+1, title_x, label, "faint", end-title_x)


HELP = [
    (": Ctrl+K", "Search actions by name"),
    ("↑ ↓  j k", "Select finding    g / G   first / last"),
    ("Enter", "Inspect full timeline · scroll with j / k"),
    ("Tab  1 2", "Switch between findings and comparison"),
    ("/", "Filter live by title, ID, area, owner, risk or state"),
    ("r s d c o", "Risk / state / change / clear / sort"),
    ("a  n", "Add a finding / private note"),
    ("e  v", "Fingerprint a file / verify latest evidence"),
    ("t", "Retest · pass fixes, fail keeps open or reopens"),
    ("m  b", "Save baseline / cycle baselines"),
    ("x", "Export full project · HTML, Markdown or JSON"),
    ("p  P", "Switch project / create project"),
]


def draw(d, cols, rows):
    s = Screen(cols, rows)
    if cols < 51 or rows < 15:
        s.put(0, 0, "Retestbook · resize to 52 × 15", "orange")
        s.put(1, 0, "Ctrl+C exits", "faint")
        return s
    header(s, d)
    if d.mode == "palette":
        for y in range(2, 7):
            s.lines[y] = []
        s.put(2, 2, "COMMANDS", "orange")
        s.put(2, 13, "› " + d.buffer + "▎", "bold", cols-15)
        line(s, 3, 1, cols-1)
        choices = d.choices()
        count = rows - 6
        start = max(0, min(d.cursor-count//2, len(choices)-count))
        if not choices:
            s.put(5, 2, "No actions found · Backspace to edit", "warn")
        for i, (key, label) in enumerate(choices[start:start+count]):
            active = i + start == d.cursor
            if active:
                s.put(4+i, 1, "›", "orange")
            s.put(4+i, 4, key, "key")
            s.put(4+i, 12, fit(label, min(cols-14, 56), True), "focus" if active else "text")
        hints(s, rows-1, [("↑↓", "choose"), ("Enter", "run"), ("Esc", "close")])
        return s
    if d.mode == "help":
        for y, (key, desc) in enumerate(HELP, 2):
            if y >= rows-1:
                break
            s.lines[y] = []
            s.put(y, 2, key, "key")
            s.put(y, 14, desc)
        for y in range(2+len(HELP), rows-1):
            s.lines[y] = []
        s.put(rows-1, 2, "q quits the desk · any key closes help", "faint")
        return s
    if d.mode == "detail":
        for y in range(2, 7):
            s.lines[y] = []
        inspector(s, d, 2, 2, rows-2)
        hints(s, rows-1, [("↑↓", "scroll"), ("Esc", "back")])
        return s
    if d.mode == "form":
        label, required, options = d.steps[len(d.answers)]
        for y in range(2, 7):
            s.lines[y] = []
        s.put(3, 2, f"{d.action}   /   {len(d.answers)+1} of {len(d.steps)}", "orange")
        s.put(5, 2, label + ("" if required else "  (optional)"), "bold")
        value = d.buffer
        if width(value) > cols-7:
            value = "…" + value[-((cols-9)//2):]
        s.put(7, 2, "› " + value + "▎", "blue")
        if options:
            s.put(9, 2, "Tab   " + " / ".join(options), "key")
        if d.message:
            s.put(rows-3, 2, d.message, "red")
        hints(s, rows-1, [("Enter","continue"),("Esc","cancel")], 2)
        return s
    table(s, d, rows-4)
    line(s, rows-4, 1, cols-1)
    msg = d.message or ("In-memory demo · changes disappear on exit" if d.book.memory
                        else d.book.project["scope"])
    s.put(rows-3, 1, msg, "red" if d.is_error else "faint", cols-2)
    hints(s, rows-2, [("↑↓","move"), ("Enter","detail"), (":","actions"), ("/","find"), ("?","keys"),
                       ("q","quit"), ("Tab","compare"), ("c","clear"), ("d","change"), ("o","sort"), ("p","project")])
    hints(s, rows-1, [("a","add"), ("t","retest"), ("m","mark"), ("x","export"),
                       ("e","evidence"), ("v","verify"), ("n","note"), ("b","baseline")])
    return s
