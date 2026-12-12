"""Report rendering from an explicit set of publishable fields."""

from collections import Counter
from html import escape
import json
from pathlib import Path
import re

from .book import Problem, now, select, STATES, CHANGES


PT = {
    "Review report": "Relatório de revisão", "Scope": "Escopo", "Baseline": "Referência",
    "Findings": "Achados", "open": "aberto", "reopened": "reaberto", "fixed": "corrigido",
    "new": "novo", "unresolved": "pendente", "unchanged": "continua corrigido",
    "new findings": "novos", "fixed findings": "corrigidos", "reopened findings": "reabertos",
    "unresolved findings": "pendentes", "unchanged findings": "continuam corrigidos",
    "open findings": "abertos",
    "critical": "crítica", "high": "alta", "medium": "média", "low": "baixa", "info": "informativa",
    "Asset": "Área", "Owner": "Responsável", "Impact": "Impacto", "Next step": "Ação recomendada",
    "Evidence records": "Registros de evidência", "Updated": "Atualizado em",
    "Change": "Mudança", "Severity": "Severidade", "State": "Estado",
    "Total": "Total", "Open": "Abertos", "Reopened": "Reabertos", "Fixed": "Corrigidos",
    "Change since": "Mudanças desde", "Index": "Índice",
    "Demo · fictional data": "Demonstração · dados fictícios",
    "No findings recorded.": "Nenhum achado registrado.",
    "Private notes and file contents are excluded.": "Notas privadas e conteúdo dos arquivos foram omitidos.",
}


def public_data(book, since=None, filters=()):
    with book.db:
        book.db.execute("BEGIN")
        project = book.project
        items = book.findings(since)
        if filters:
            items = select(items, *filters)
        fields = [
            dict(id=i.ref, title=i.title, asset=i.asset, severity=i.risk, state=i.state,
                 owner=i.owner, impact=i.impact, remedy=i.remedy, evidence_count=i.evidence,
                 updated=i.updated, previous=i.before or None, change=i.change or None)
            for i in items
        ]
    states = Counter(i.state for i in items)
    changes = Counter(i.change for i in items)
    return dict(schema=1, project=project["name"], scope=project["scope"], generated=now(),
                demo=book.memory, baseline=since, totals={s: states[s] for s in STATES},
                changes={c: changes[c] for c in CHANGES} if since else {}, findings=fields)


def translate(lang):
    return lambda text: PT.get(text, text) if lang == "pt" else text


def metrics(data):
    return [("Total", len(data["findings"]))] + [
        (state if data["totals"][state] == 1 else state + " findings", data["totals"][state])
        for state in STATES
    ]


def changed(data, tr):
    for change, count in data["changes"].items():
        yield count, tr(change if count == 1 else change + " findings")


def brief(i, tr):
    fields = [("Asset", i["asset"]), ("Owner", i["owner"]), ("Impact", i["impact"]),
              ("Next step", i["remedy"]), ("Evidence records", str(i["evidence_count"])),
              ("Updated", i["updated"])]
    if i["change"]:
        change = tr(i["change"])
        if i["previous"]:
            change += f" ({tr(i['previous'])} → {tr(i['state'])})"
        fields.insert(0, ("Change", change))
    return [(tr(k), v) for k, v in fields if v]


def md(text):
    return re.sub(r"([\\\x60*_{}\[\]()#+.!|~>-])", r"\\\1", escape(str(text), quote=False))


def markdown(data, tr):
    out = ["# " + md(data["project"]), f"{tr('Review report')} · {data['generated']}"]
    if data["demo"]:
        out.append("**" + tr("Demo · fictional data") + "**")
    out += [f"**{tr('Scope')}**  {md(data['scope'])}",
            " · ".join(f"**{n}** {tr(k)}" for k, n in metrics(data))]
    if data["baseline"]:
        out += [f"## {tr('Change since')} {md(data['baseline'])}",
                " · ".join(f"**{n}** {label}" for n, label in changed(data, tr))]
    out.append("## " + tr("Findings"))
    if not data["findings"]:
        out.append(tr("No findings recorded."))
    for i in data["findings"]:
        out.append(f"### {i['id']} · {md(i['title'])}")
        out.append(" · ".join(tr(i[k]).upper() for k in ("severity", "state")))
        out.append("\n".join(f"- **{label}**  {md(text)}" for label, text in brief(i, tr)))
    out.extend(["---", "Retestbook · " + tr("Private notes and file contents are excluded.")])
    return "\n\n".join(out) + "\n"


CSS = """
*{box-sizing:border-box}body{background:#f5f5f1;color:#1b2426;font:16px/1.55 system-ui,sans-serif;margin:0}
main{max-width:950px;margin:auto;padding:3vw 24px 40px;overflow-wrap:anywhere}
header{background:#12191f;color:white;padding:32px;border-radius:14px;position:relative}
header b{color:#ff7549;font:700 14px monospace;letter-spacing:.13em}
time{float:right;font:13px monospace;color:#b7c6cd}
h1{font-size:clamp(29px,4vw,50px);margin:28px 0 4px;line-height:1.1;letter-spacing:-.035em}
header p{margin:6px 0;color:#cbd3dc}h2{font-size:22px;margin:32px 0 12px}
.summary{margin:18px 0;display:grid;grid-template-columns:repeat(4,1fr);gap:12px}
.summary div,article,nav{border:1px solid #d9dedc;background:#fff;border-radius:10px;padding:18px}
.summary strong{display:block;font-size:30px;line-height:1.2}
.summary div:last-child,.fixed{color:#067256}.reopened,.critical,.high{color:#b23b1b}
section{border-left:4px solid #f45b31;padding:4px 16px;margin:24px 0}section h2{margin:0}
nav a{display:block;padding:5px 2px;text-decoration:none;color:#284e5f}
nav a:hover{text-decoration:underline}article{margin:14px 0;padding:24px;break-inside:avoid}
small{font:bold 13px monospace;letter-spacing:.05em}article h3{margin:8px 0 16px;font-size:21px}
dl{display:grid;grid-template-columns:170px 1fr;gap:6px;margin:0}
dt{font-weight:600;color:#47585d}dd{margin:0}footer{margin-top:28px;color:#4d5d60;font-size:14px}
@media(max-width:640px){main{padding:12px}header,article{padding:17px}time{display:block;float:none;margin-top:7px}
.summary{grid-template-columns:repeat(2,1fr)}dl{grid-template-columns:1fr;gap:1px}dd{padding-bottom:9px}}
@media print{body{background:white;font-size:11pt}main{padding:0}header{background:white;color:black;padding:0}
header p,header b,time{color:#333}nav{display:none}article{padding:12px}h2,h3{break-after:avoid}}
"""


def html(data, tr, lang):
    esc = escape
    project = esc(data["project"])
    out = [
        '<!doctype html>', f'<html lang="{"pt-BR" if lang == "pt" else "en"}"><head>',
        '<meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">',
        """<meta http-equiv="Content-Security-Policy" content="default-src 'none'; style-src 'unsafe-inline'">""",
        f'<title>{project} · Retestbook</title><style>{CSS}</style></head><body><main>',
        f'<header><b>/// RETESTBOOK</b><time>{data["generated"]}</time>',
        f'<h1>{project}</h1><p>{tr("Review report")} · {esc(data["scope"])}</p>',
    ]
    if data["demo"]:
        out.append(f'<b>{tr("Demo · fictional data")}</b>')
    out.append('</header><div class="summary">')
    out.extend(f'<div><strong>{v}</strong>{tr(k)}</div>' for k, v in metrics(data))
    out.append('</div>')
    if data["baseline"]:
        out.append(f'<section><h2>{tr("Change since")} {esc(data["baseline"])}</h2>')
        out.append(" &nbsp; · &nbsp; ".join(f'<strong>{n}</strong> {label}'
                                         for n, label in changed(data, tr)))
        out.append('</section>')
    out.append(f'<h2>{tr("Findings")}</h2>')
    if not data["findings"]:
        out.append(f'<p>{tr("No findings recorded.")}</p>')
    else:
        out.append(f'<nav aria-label="{tr("Index")}">')
        for i in data["findings"]:
            out.append(f'<a href="#{i["id"]}">{i["id"]} &nbsp; {esc(i["title"])}</a>')
        out.append('</nav>')
    for i in data["findings"]:
        out.append(f'<article id="{i["id"]}"><small>{i["id"]}')
        for k in ("severity", "state"):
            color = i[k] if i[k] in ("high", "critical", "reopened", "fixed") else ""
            out.append(f' &nbsp; / &nbsp; <span class="{color}">{esc(tr(i[k]).upper())}</span>')
        out.append(f'</small><h3>{esc(i["title"])}</h3><dl>')
        out.extend(f'<dt>{label}</dt><dd>{esc(value)}</dd>' for label, value in brief(i, tr))
        out.append('</dl></article>')
    out.append(f'<footer>Retestbook · {tr("Private notes and file contents are excluded.")}</footer>')
    out.append('</main></body></html>')
    return "\n".join(out) + "\n"


def export(book, path, since=None, lang="en"):
    path = Path(path)
    if lang not in ("en", "pt"):
        raise Problem("Language must be en or pt")
    data = public_data(book, since)
    tr = translate(lang)
    suffix = path.suffix.lower()
    if suffix == ".json":
        result = json.dumps(data, indent=2, ensure_ascii=False) + "\n"
    elif suffix == ".md":
        result = markdown(data, tr)
    elif suffix == ".html":
        result = html(data, tr, lang)
    else:
        raise Problem("Use a .html, .md or .json filename")
    try:
        with path.open("x", encoding="utf-8", newline="\n") as f:
            f.write(result)
    except FileExistsError:
        raise Problem(f"File already exists: {path}") from None
    return path
