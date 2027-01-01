#!/usr/bin/env python3
"""Build the impossibility-results frontier map.

Reads the atlas, derivations and mathematical proofs in data/ and writes:
  index.html                    the interactive map (drawn by assets/map.js)
  problems/index.html           every result, grouped by branch
  problems/<branch>/index.html  one branch and its results
  problems/<branch>/<id>.html   one page per result, readable without JavaScript

Run:  python3 build.py
"""
import argparse
import html
import json
import re
import shutil
from datetime import date
from pathlib import Path
from string import Template

ROOT = Path(__file__).resolve().parent
OUT = ROOT / "problems"
DATA = json.loads((ROOT / "data" / "impossibilities.json").read_text(encoding="utf-8"))

NAME = "Quantum impossibilities"

esc = html.escape
# The maths setting of quantumresearch.center, with the copy of MathJax in assets/.
MATHJAX = ('<script defer src="https://quantumresearch.center/assets/mathjax-config.js"></script>'
           '<script defer src="{base}assets/mathjax/tex-svg.js"></script>')


# ---------------------------------------------------------------- maths
# Strings in data/ hold maths as TeX in \( \), and MathJax sets it on every page.
TEX = re.compile(r"\\\(.*?\\\)")
BARE = re.compile(r"[√∑∏∫⊗⊕≤≥≠≈≅≡∈∞±×→∀∃∧∨⊢⊄▷ℕℤℝℂΑ-ω¼½¾²³¹⁰-₟⟨⟩|^]|[<>]=|<:|->|\$|\b\d/\d|(?<![\w’'.-])[b-gj-ln-rt-z](?!\.?[\w’'-])")
SIGNS = {"alpha": "α", "beta": "β", "eta": "η", "lambda": "λ", "pi": "π", "psi": "ψ", "Pi": "Π", "Sigma": "Σ", "Omega": "Ω",
         "forall": "∀", "exists": "∃", "to": "→", "infty": "∞", "pm": "±", "cong": "≅", "le": "≤", "ge": "≥", "approx": "≈",
         "triangleright": "▷", "ast": "*", "rangle": "⟩"}
SCRIPTS = {"^": str.maketrans("0123456789-", "⁰¹²³⁴⁵⁶⁷⁸⁹⁻"), "_": str.maketrans("0123456789-", "₀₁₂₃₄₅₆₇₈₉₋")}


def plain(text):
    r"""Text form of a string with TeX, where HTML cannot go: \(2\sqrt{2}\) -> 2√2. assets/map.js has the same function."""
    def maths(m):
        t = m[0][2:-2].replace(r"\mathbb{N}", "ℕ").replace(r"\mathbb{Z}", "ℤ").replace(r"\not\subset", "⊄")
        t = re.sub(r"\\(?:mathrm|mathsf)\{(\w+)\}", r"\1", t)
        t = re.sub(r"\\sqrt\{(\w+)\}", r"√\1", t)
        t = re.sub(r"\\t?frac\{(.*?)\}\{(.*?)\}", lambda f: f"({f[1]})/{f[2]}" if "+" in f[1] else f"{f[1]}/{f[2]}", t)
        t = re.sub(r"\\([A-Za-z]+) ?", lambda n: SIGNS.get(n[1], n[1]), t)
        t = re.sub(r"([_^])\{?(-|\d+)\}?", lambda s: s[2].translate(SCRIPTS[s[1]]), t)
        return re.sub(r"[\\{}_^]", "", re.sub(r"\\[,;]", " ", t)).replace("-", "−")
    return TEX.sub(maths, text)


def bare_maths(data, place=""):
    """(where, the words around it) for maths that is not TeX."""
    if isinstance(data, str):
        found = BARE.search(TEX.sub(lambda m: " " * len(m[0]), data))
        if found:
            yield place, data[max(0, found.start() - 25):found.end() + 25]
    elif isinstance(data, dict):
        for k, v in data.items():
            if k not in ("url", "authors"):
                yield from bare_maths(v, f"{place}/{k}")
    elif isinstance(data, list):
        for i, v in enumerate(data):
            # An array inside the steps of a proof is a block of equations, already TeX.
            if not (isinstance(v, list) and place.endswith("/steps")):
                yield from bare_maths(v, f"{place}/{v['id'] if isinstance(v, dict) and 'id' in v else i}")


def check_maths(**files):
    faults = [f"{name}{where}: {text!r}" for name, data in files.items() for where, text in bare_maths(data)]
    assert not faults, "maths outside \\( \\):\n" + "\n".join(faults)



# ---------------------------------------------------------------- addresses
def is_topic(n):
    return n.get("kind") == "topic"


def branch_of(d, node_id):
    """The branch (topic with a folder) that a result belongs to."""
    by_id = {n["id"]: n for n in d["nodes"]}
    n = by_id[node_id]
    while not is_topic(n):
        n = by_id[n["parent"]]
    return n


def page_path(d, node_id):
    """Path of a node's page, relative to problems/."""
    branch = branch_of(d, node_id)
    if branch["id"] != node_id:
        return f'{branch["folder"]}/{node_id}.html'
    return f'{branch["folder"]}/index.html' if branch.get("parent") else "index.html"


# ---------------------------------------------------------------- validation
def validate(d):
    ids = [n["id"] for n in d["nodes"]]
    assert len(ids) == len(set(ids)), "duplicate node ids"
    known = set(ids)
    for n in d["nodes"]:
        if n.get("parent"):
            assert n["parent"] in known, f"{n['id']}: unknown parent {n['parent']}"
        if n.get("kind") != "topic":
            assert n.get("status") in d["statuses"], f"{n['id']}: bad status"
        for s in n.get("sources", []):
            assert s in d["papers"], f"{n['id']}: unknown paper {s}"
        for link in n.get("links", []):
            assert link["to"] in known, f"{n['id']}: link to unknown {link['to']}"
            assert link["rel"] in d["relations"], f"{n['id']}: unknown relation {link['rel']}"
    topics = [n["id"] for n in d["nodes"] if n.get("kind") == "topic" and n.get("parent")]
    folders = [n.get("folder") for n in d["nodes"] if n["id"] in topics]
    assert all(folders) and len(set(folders)) == len(folders), "every branch needs its own folder"
    placed = d["layout"]["left"] + d["layout"]["right"]
    assert sorted(placed) == sorted(topics), "layout must list every branch exactly once"


def result_children(d):
    children = {}
    for n in d["nodes"]:
        if n.get("kind") != "topic":
            children.setdefault(n["parent"], []).append(n)
    return children


# ---------------------------------------------------------------- glyphs
def glyph(status):
    """Status mark; the ones in the accent colour are the frontier."""
    return {
        "established": '<circle class="g-fill" r="5"/>',
        "partial": '<circle class="g-ring" r="5"/><path class="g-half" d="M0-5A5 5 0 0 1 0 5Z"/>',
        "conjectured": '<circle class="g-ring g-dash" r="5"/>',
        "open": '<circle class="g-ring g-strong" r="5"/>',
        "claimed": '<path class="g-ring" d="M0-6 6 0 0 6-6 0Z"/>',
        "refuted": '<path class="g-cross" d="M-4-4 4 4M4-4-4 4"/>',
    }[status]


def mark(status):
    return f'<svg width="16" height="16" viewBox="-8 -8 16 16" aria-hidden="true">{glyph(status)}</svg>'


def branch_order(d):
    """Branches clockwise around the map, starting at the top."""
    return d["layout"]["right"] + d["layout"]["left"]


def listing(d, parent, prefix, *, on_map=False):
    """Nested list of the results under a node; prefix leads from the page to problems/."""
    rows = []
    for n in result_children(d).get(parent, []):
        node_id = n["id"]
        url = f"{prefix}{page_path(d, node_id)}"
        status = d["statuses"][n["status"]][0]
        nested = listing(d, node_id, prefix, on_map=on_map)
        if on_map:
            rows.append(f'<li><a href="{url}" data-node="{node_id}" title="{esc(status)}">{mark(n["status"])}'
                        f'<span>{esc(n["title"])}</span></a>{nested}</li>')
        else:
            rows.append(f'<li><a href="{url}">{esc(n["title"])}</a> '
                        f'<small>{esc(status)}</small>{nested}</li>')
    return f'<ul>{"".join(rows)}</ul>' if rows else ""


def directory(d, *, on_map=True):
    groups = []
    by_id = {n["id"]: n for n in d["nodes"]}
    for topic in branch_order(d):
        n = by_id[topic]
        if on_map:
            count = sum(1 for m in d["nodes"] if not is_topic(m) and branch_of(d, m["id"]) is n)
            groups.append(f'<div><h4><a href="problems/{page_path(d, topic)}">{esc(n["label"])}</a> · {count}</h4>'
                          f'{listing(d, topic, "problems/", on_map=True)}</div>')
        else:
            groups.append(f'<section><h2><a href="{page_path(d, topic)}">{esc(n["title"])}</a></h2>{listing(d, topic, "")}</section>')
    return "".join(groups)


# ---------------------------------------------------------------- pages
# The center's logo, a link to its home page, as on the other project sites.
LOGO = ('<a class="site-logo" href="https://quantumresearch.center/">'
        '<svg class="logo-mark" viewBox="0 0 100 100" aria-hidden="true" focusable="false"><rect x="10" y="41" width="2.4" height="18" rx="1.2" opacity=".35"/><rect x="19.5" y="35" width="4" height="30" rx="2" opacity=".6"/><rect x="31" y="28" width="6.5" height="44" rx="3.25"/>'
        '<rect x="45" y="20" width="10" height="60" rx="5" class="logo-peak"/><rect x="62.5" y="28" width="6.5" height="44" rx="3.25"/><rect x="76.5" y="35" width="4" height="30" rx="2" opacity=".6"/><rect x="87.6" y="41" width="2.4" height="18" rx="1.2" opacity=".35"/></svg>'
        '<span class="logo-word"><span class="logo-name">Quantum</span> <span class="logo-sub">Research Center</span></span></a>')

HEAD = """<!doctype html>
<html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width, initial-scale=1">
<title>{title}</title><meta name="description" content="{desc}">
<link rel="icon" href="{base}assets/qrc-icon.svg" type="image/svg+xml">
<script>try{{const t=localStorage.getItem('imp-theme');if(t)document.documentElement.dataset.theme=t}}catch(e){{}}</script>
<link rel="preconnect" href="https://fonts.googleapis.com">
<link rel="stylesheet" href="https://fonts.googleapis.com/css2?family=Literata:opsz,wght@7..72,400;7..72,600&amp;family=Inter:wght@400;500;600&amp;family=JetBrains+Mono:wght@400;500&amp;display=swap">
<link rel="stylesheet" href="{base}assets/logo.css">
{styles}{mathjax}</head><body>
<a class="skip" href="#main">Skip to content</a>
"""

THEME_BUTTON = '<button id="theme" type="button" aria-label="Toggle colour theme">◐</button>'


def page_head(title, desc, base, extra=""):
    """Head and top bar of a page under problems/."""
    styles = f'<link rel="stylesheet" href="{base}assets/page.css">{extra}'
    return (HEAD.format(title=esc(plain(title)), desc=esc(plain(desc)), base=base, styles=styles, mathjax=MATHJAX.format(base=base)) +
            f'<header class="bar">{LOGO}<a class="brand" href="{base}index.html">{NAME}</a>{THEME_BUTTON}</header>\n')


THEME_JS = """<script>document.getElementById('theme').addEventListener('click',()=>{const r=document.documentElement;const dark=r.dataset.theme?r.dataset.theme==='dark':matchMedia('(prefers-color-scheme: dark)').matches;r.dataset.theme=dark?'light':'dark';try{localStorage.setItem('imp-theme',r.dataset.theme)}catch(e){}});</script>"""


def view_options(d):
    options = [("all", "Everything"), ("frontier", "Only the frontier"), ("unexplored", "Only what I haven’t explored")]
    options += [(f"status:{k}", f"Status: {name}") for k, (name, _) in d["statuses"].items()]
    return "".join(f'<option value="{k}">{esc(v)}</option>' for k, v in options)


def index_page(d, derived):
    """The map page. assets/map.js draws both maps; the lists of nodes and publications work without it."""
    results = [n for n in d["nodes"] if not is_topic(n)]
    on_frontier = sum(1 for n in results if n["status"] in d["frontier"])
    papers = sorted(d["papers"].items(), key=lambda kv: (kv[1]["year"], kv[1]["title"]))
    data = {k: d[k] for k in ("id", "title", "papers", "statuses", "frontier", "relations")}
    data["branches"] = branch_order(d)
    data["nodes"] = [{**{k: v for k, v in n.items() if k != "trajectory"},
                      "page": f'problems/{page_path(d, n["id"])}', "derived": n["id"] in derived} for n in d["nodes"]]
    data_json = json.dumps(data, ensure_ascii=False).replace("</", "<\\/")

    legend = "".join(
        f'<li><button type="button" aria-pressed="true" data-status="{k}">{mark(k)}<span><b>{esc(name)} '
        f'<span class="counts">{sum(1 for n in results if n["status"] == k)}</span></b><span>{esc(desc)}</span></span></button></li>'
        for k, (name, desc) in d["statuses"].items())
    used = {k: sum(1 for n in results if k in n.get("sources", [])) for k in d["papers"]}
    sources = '<option value="">All sources</option>' + "".join(
        f'<option value="{k}">{p["year"]} · {esc(plain(p["title"]))}</option>' for k, p in papers if used[k])
    timeline = "".join(
        f'<li><div class="yr">{p["year"]}</div><div><div class="t">{esc(p["title"])}</div><div class="a">{esc(p["authors"])}</div>'
        '<div class="acts">'
        + (f'<button type="button" class="chip" data-paper="{k}">Show its {used[k]} result{"s" if used[k] > 1 else ""} on the map</button>'
           if used[k] else "")
        + f'<a href="{esc(p["url"])}" target="_blank" rel="noopener">Source</a></div></div></li>' for k, p in papers)
    fields = "".join(f'<span><i style="background:var(--c-{n["id"]})"></i>{esc(n["label"])}</span>'
                     for n in d["nodes"] if n.get("folder"))
    views = view_options(d)
    checked = date.fromisoformat(d["checked"])
    head = HEAD.format(title=f"{NAME} — frontier map", desc=esc(d["subtitle"]), base="",
                       styles='<link rel="stylesheet" href="assets/map.css"><script defer src="assets/map.js"></script>', mathjax=MATHJAX.format(base=""))
    return f"""{head}<header class="mast wrap">
<nav class="home">{LOGO}{THEME_BUTTON}</nav>
<div class="eyebrow">Frontier map · No-go theorems</div>
<h1>{NAME}</h1>
<p class="sub">{esc(d["subtitle"])}</p>
<div class="meta-row"><span class="hint">Literature reviewed {checked.day} {checked:%B %Y}.</span>
<a href="problems/index.html">All result pages</a>
<span class="counts">{len(results)} results and questions · {on_frontier} on the frontier · {len(papers)} publications</span></div>
</header>
<main id="main" class="wrap" tabindex="-1">
<noscript><p>The maps need JavaScript. Every result is listed under <a href="#nodes">Browse every node</a>.</p></noscript>
<div class="rmap">
<div class="rmap-tools">
<label for="q">Find on the map</label><input type="search" id="q" placeholder="Cloning, PR box, Eastin…" autocomplete="off">
<button type="button" id="zin" aria-label="Zoom in">+</button><button type="button" id="zout" aria-label="Zoom out">−</button><button type="button" id="fit">Whole map</button>
<select id="view" aria-label="Which nodes to show">{views}</select>
<select id="source" aria-label="Source">{sources}</select>
<span class="hint" id="shown" role="status"></span>
</div>
<ul id="hits" hidden></ul>
<div class="rmap-view">
<svg id="rmap" viewBox="-500 -500 1000 1000" role="group" aria-label="Results and open questions, coloured by branch. The oldest are at the centre and the newest at the rim. The same nodes are listed below under Browse every node."></svg>
<p class="rmap-key"><span><i></i>Result or question, coloured by branch</span><span><i class="k-big"></i>Larger when it connects to more of the others</span><span><i class="k-open"></i>On the frontier: not fully settled</span></p>
<p class="rmap-key rmap-fields">{fields}</p>
</div>
<section id="panel" aria-label="Selected node" tabindex="0"></section>
<div class="rmap-foot">
<p>The further from the centre, the later a node’s earliest source. Each ring marks the end of the year written on it; the rings are evenly spaced, the years between them are not. Dark lines join the selected node to the ones it connects to; thin lines follow the earlier ones further back. The connections are our own reading of the literature, not citations.</p>
<div class="trail" id="trail" hidden></div>
<details class="log"><summary>Save or restore my notes</summary>
<p>Notes, progress and trail live only in this browser. Back them up to keep them.</p>
<button id="log" type="button">Download research log</button><button id="backup" type="button">Download backup</button>
<label for="restore">Restore from backup</label> <input id="restore" type="file" accept="application/json">
<p id="log-status" role="status"></p></details>
</div>
</div>

<section class="idx" id="nodes">
<h2>Browse every node</h2>
<p class="hint" style="margin:0">The status of every result at a glance, grouped by branch. Select a name on this map or in the list below it to read the details. Each node also has <a href="problems/index.html">its own page</a>; {len(derived)} of them include mathematical derivations.</p>
<div class="smap">
<div class="smap-rail">
<div><label for="sq">Find a node</label><input type="search" id="sq" placeholder="Cloning, PR box, Eastin…" autocomplete="off"></div>
<div><label for="sview">Show</label><select id="sview">{views}</select></div>
<div><label for="ssource">Source</label><select id="ssource">{sources}</select></div>
<div><h3>What the field knows</h3><ul class="legend" id="legend">{legend}</ul>
<p class="hint" style="margin:10px 0 0">Marks in colour are the frontier. Click a status to hide or show it.</p></div>
</div>
<div class="stage" id="stage">
<div class="zoom"><button type="button" id="szin" aria-label="Zoom in">+</button><button type="button" id="szout" aria-label="Zoom out">−</button><button type="button" id="sfit">Fit map</button></div>
<svg id="smap" role="group" aria-label="Status map: every node, grouped by branch and marked by status"></svg>
<section id="sheet" aria-label="Details of the selected node" hidden></section>
</div>
</div>
<div class="cols" id="cols">{directory(d)}</div>
</section>

<section class="idx" style="border-top:1px solid var(--line)">
<h2>Key literature</h2>
<p class="hint" style="margin:0">The publications behind the map, oldest first. Each one can be picked out on the map.</p>
<ul class="timeline" id="timeline">{timeline}</ul>
</section>

<footer>Statuses summarise the cited sources as of the review date; they are not re-derivations of the proofs. Each no-go theorem holds under its stated assumptions, so read the source before relying on a one-line summary. The map is a growing selection: a missing result means it has not been mapped yet.</footer>
</main>
<script id="map-data" type="application/json">{data_json}</script>
{THEME_JS}
</body></html>
"""


def connections(d, node_id):
    by_id = {n["id"]: n for n in d["nodes"]}
    n = by_id[node_id]
    rows = []
    if n.get("parent"):
        rows.append(("Part of", n["parent"]))
    for link in n.get("links", []):
        rows.append((d["relations"][link["rel"]][0], link["to"]))
    for other in d["nodes"]:
        if other.get("parent") == node_id:
            rows.append(("Includes", other["id"]))
        for link in other.get("links", []):
            if link["to"] == node_id:
                rows.append((d["relations"][link["rel"]][1], other["id"]))
    return rows


def equation(lines):
    tex = r" \\[.35em] ".join(lines)
    if len(lines) > 1:
        env = "aligned" if "&" in tex else "gathered"
        tex = rf"\begin{{{env}}}{tex}\end{{{env}}}"
    return rf'<div class="equation">\[{esc(tex)}\]</div>'


def proof_sections(d, graph, proofs):
    """Follow directed proof edges only. Each path gives an independent argument."""
    results = {n["id"]: n for n in d["nodes"] if n.get("status") == "established"}
    incoming = {}
    edges = {}
    for edge in graph["edges"]:
        a, b = edge["from"], edge["to"]
        assert a in results and b in results, f"{a} → {b}: expected established results"
        assert (a, b) not in edges, f"duplicate derivation {a} → {b}"
        edges[a, b] = edge
        incoming.setdefault(a, [])
        incoming.setdefault(b, []).append(a)

    def paths(node, trail=()):
        assert node not in trail, f"cyclic derivation at {node}"
        if not incoming[node]:
            yield (node,) + trail
        for parent in incoming[node]:
            yield from paths(parent, (node,) + trail)

    def argument(key, sources, scope):
        proof = proofs[key]
        assert scope.strip() and proof["steps"] and sources, f"incomplete derivation {key}"
        parts = [f'<h3>{esc(proof["title"])}</h3>', f'<p class="scope">{esc(scope)}</p>']
        for step in proof["steps"]:
            if isinstance(step, str):
                parts.append(f'<p>{esc(step)}</p>')
            else:
                assert isinstance(step, list) and step, f"empty equation block in {key}"
                parts.append(equation(step))
        refs = [f'<a href="{esc(p["url"])}">{esc(p["title"])} ({p["year"]})</a>'
                for p in (d["papers"][s] for s in sources)]
        parts.append(f'<p class="note">References · {" · ".join(refs)}</p>')
        return "\n".join(parts)

    arguments = {}
    for node, parents in incoming.items():
        if not parents:
            arguments[node] = argument(node, results[node]["sources"], proofs[node]["scope"])
    for (a, b), edge in edges.items():
        key = f"{a}--{b}"
        arguments[key] = argument(key, edge["sources"], edge["scope"])
    assert arguments.keys() == proofs.keys(), "orphaned mathematical proof"

    sections = {}
    for node in incoming:
        routes = []
        for path in paths(node):
            links = [f'<a href="../{page_path(d, k)}#derivations">{esc(results[k]["label"])}</a>' for k in path[:-1]]
            chain = " → ".join(links + [esc(results[node]["label"])])
            keys = [path[0]] + [f"{a}--{b}" for a, b in zip(path, path[1:])]
            earlier = ""
            if links:
                steps = "".join(arguments[k] for k in keys[:-1])
                earlier = (f'<p class="proof-path">{chain}</p><details><summary>Derive the premise · '
                           f'{esc(results[path[-2]]["label"])}</summary>{steps}</details>')
            routes.append(f'<article>{earlier}{arguments[keys[-1]]}</article>')
        title = "Mathematical derivation" if len(routes) == 1 else "Mathematical derivations"
        sections[node] = f'<section id="derivations"><h2>{title}</h2>{"".join(routes)}</section>\n'
    return sections


def topic_guide(d, n, path):
    """Render a long-form branch guide with current atlas links and references."""
    results = []
    for child in d["nodes"]:
        if child.get("parent") != n["id"]:
            continue
        status = child["status"]
        results.append(
            f'<li><a href="{child["id"]}.html">{esc(child["label"])}'
            f'<small class="{status}">{esc(d["statuses"][status][0])}</small></a></li>')
    references = "".join(
        f'<li><a href="{esc(p["url"])}">{esc(p["title"])}</a>'
        f'<span>{esc(p["authors"])} · {p["year"]}</span></li>'
        for p in (d["papers"][key] for key in n["sources"]))
    guide = Template(path.read_text(encoding="utf-8")).substitute(
        title=esc(n["title"]), results="\n".join(results), references=references)
    head = page_head(f'{n["title"]} — {NAME}', n["statement"], "../../",
                     '<link rel="stylesheet" href="../../assets/guide.css"><script defer src="../../assets/guide.js"></script>')
    return (f'{head}<main id="main" tabindex="-1" class="guide">{guide}</main>\n'
            f'{THEME_JS}\n</body></html>\n')


def page_shell(d, *, title, desc, base, body):
    head = page_head(f'{title} — {NAME}', plain(desc)[:160], base)
    return f"""{head}<main id="main" tabindex="-1" class="page">
{body}
<p class="note">Compiled {esc(d["checked"])}.</p></main>
{THEME_JS}
</body></html>
"""


def source_list(d, n):
    items = "".join(
        f'<li><a href="{esc(p["url"])}">{esc(p["title"])}</a>. '
        f'{esc(p["authors"])}, {p["year"]}.</li>' for p in (d["papers"][s] for s in n.get("sources", [])))
    return f"<h2>Sources</h2><ul>{items}</ul>" if items else ""


def result_page(d, n, derivation=""):
    """problems/<branch>/<id>.html"""
    by_id = {m["id"]: m for m in d["nodes"]}
    branch = branch_of(d, n["id"])
    name, meaning = d["statuses"][n["status"]]
    unknown = f'<h2>Still unknown</h2><p class="unknown">{esc(n["unknown"])}</p>' if n.get("unknown") else ""
    conns = "".join(
        f'<li>{esc(word)}: <a href="../{page_path(d, to)}">{esc(by_id[to]["title"])}</a></li>'
        for word, to in connections(d, n["id"]))
    if n.get("trajectory"):
        milestones = sorted((d["papers"][s] for s in n.get("sources", [])), key=lambda p: p["year"])
        timeline = "".join(
            f'<li><time>{paper["year"]}</time> — <a href="{esc(paper["url"])}">{esc(paper["title"])}</a>. '
            f'{esc(paper["authors"].rstrip("."))}.</li>' for paper in milestones)
        sources = (f'<h2>Research trajectory</h2><p>{esc(n["trajectory"])}</p>'
                   f'<p class="note">Milestones represented in this map’s references, in chronological order; not a complete literature survey.</p>'
                   f'<ol class="trajectory">{timeline}</ol>')
    else:
        sources = source_list(d, n)
    return page_shell(d, title=n["title"], desc=n["statement"], base="../../", body=f"""\
<p class="kicker"><a href="../../index.html#{n["id"]}">Show on the map</a> · <a href="../index.html">All results</a> · <a href="index.html">{esc(branch["label"])}</a> · {esc(name)}</p>
<h1>{esc(n["title"])}</h1><p class="note">{esc(meaning)}</p>
<p>{esc(n["statement"])}</p>{unknown}
{derivation}<h2>Connections</h2><ul>{conns}</ul>
{sources}""")


def branch_page(d, n):
    """problems/<branch>/index.html, or the long-form guide if data/introductions/ has one."""
    intro_path = ROOT / "data" / "introductions" / f'{n["id"]}.html'
    if intro_path.is_file():
        return topic_guide(d, n, intro_path)
    return page_shell(d, title=n["title"], desc=n["statement"], base="../../", body=f"""\
<p class="kicker"><a href="../../index.html#{n["id"]}">Show on the map</a> · <a href="../index.html">All results</a> · Branch</p>
<h1>{esc(n["title"])}</h1>
<p>{esc(n["statement"])}</p>
<h2>Results</h2>{listing(d, n["id"], "../")}
{source_list(d, n)}""")


def problems_index(d):
    """problems/index.html: every result, grouped by branch."""
    root = next(n for n in d["nodes"] if is_topic(n) and not n.get("parent"))
    count = sum(1 for n in d["nodes"] if not is_topic(n))
    return page_shell(d, title="All results", base="../",
                      desc="Individual pages for the results and open questions about quantum impossibilities.", body=f"""\
<p class="kicker"><a href="../index.html#{root["id"]}">Show on the map</a> · All results</p>
<h1>No-go theorems and related results</h1>
<p>{esc(root["statement"])}</p>
<p>Browse {count} individual pages from the map, grouped by branch. Each page states the result, its status, known limitations or open parts, connections, and sources. Some entries are questions, conjectures, or refuted claims rather than established no-go theorems; their status is shown on the page.</p>
{directory(d, on_map=False)}
{source_list(d, root)}""")


def redirect_page(title, url):
    return (f'<!doctype html>\n<html lang="en"><head><meta charset="utf-8"><title>{esc(plain(title))}</title>'
            f'<link rel="canonical" href="{url}"><meta http-equiv="refresh" content="1; url={url}">'
            f'<script>location.replace("{url}" + location.hash)</script></head>'
            f'<body><p>This page moved to <a href="{url}">{url}</a>.</p></body></html>\n')


def write_redirects(d, site):
    """Stubs at the addresses used before problems/ existed: nodes/<id>.html and no-go-theorems/<id>.html."""
    for folder in ("nodes", "no-go-theorems"):
        out = site / folder
        out.mkdir(parents=True, exist_ok=True)
        (out / "index.html").write_text(redirect_page("All results", "../problems/index.html"), encoding="utf-8")
        for n in d["nodes"]:
            if folder == "nodes" or not is_topic(n):
                (out / f'{n["id"]}.html').write_text(
                    redirect_page(n["title"], f'../problems/{page_path(d, n["id"])}'), encoding="utf-8")


def main():
    parser = argparse.ArgumentParser(description="Build the map and its pages.")
    parser.add_argument("--redirects", type=Path, metavar="SITE",
                        help="also write redirects from the old page addresses into this site folder")
    args = parser.parse_args()

    validate(DATA)
    graph = json.loads((ROOT / "data" / "derivations.json").read_text(encoding="utf-8"))
    proofs = json.loads((ROOT / "data" / "proofs.json").read_text(encoding="utf-8"))
    check_maths(atlas=DATA, derivations=graph, proofs=proofs)
    sections = proof_sections(DATA, graph, proofs)
    (ROOT / "index.html").write_text(index_page(DATA, sections), encoding="utf-8")

    # Rebuild problems/ from scratch so renamed or removed nodes leave no stale pages.
    if OUT.exists():
        shutil.rmtree(OUT)
    OUT.mkdir()
    (OUT / "index.html").write_text(problems_index(DATA), encoding="utf-8")
    branches = [n for n in DATA["nodes"] if n.get("folder")]
    results = [n for n in DATA["nodes"] if not is_topic(n)]
    for n in branches:
        (OUT / n["folder"]).mkdir()
        (OUT / page_path(DATA, n["id"])).write_text(branch_page(DATA, n), encoding="utf-8")
    for n in results:
        (OUT / page_path(DATA, n["id"])).write_text(
            result_page(DATA, n, sections.get(n["id"], "")), encoding="utf-8")
    if args.redirects:
        write_redirects(DATA, args.redirects)
    print(f"Built index.html and {len(results)} result pages in {len(branches)} branch folders.")


if __name__ == "__main__":
    main()
