#!/usr/bin/env python3
"""Build the impossibility-results frontier map.

Reads the atlas, derivations and mathematical proofs in data/ and writes:
  index.html             the interactive map (static SVG + assets/map.js)
  nodes/<id>.html        one plain page per node, readable without JavaScript
  no-go-theorems/        theorem directory and individual result pages

Run:  python3 build.py
"""
import html
import json
import re
from pathlib import Path
from string import Template

ROOT = Path(__file__).resolve().parent
DATA = json.loads((ROOT / "data" / "impossibilities.json").read_text(encoding="utf-8"))

ROW = 25           # vertical spacing between leaves
GAP = 34           # extra space between topic groups
TOPIC_DX = 175     # root -> topic horizontal distance
LEAF_DX = 345      # root -> leaf horizontal distance
CHILD_DX = 40      # indent for a result nested under another result
TEXT_ROOM = 270    # space reserved for leaf labels
MARGIN_Y = 46

esc = html.escape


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
    placed = d["layout"]["left"] + d["layout"]["right"]
    assert sorted(placed) == sorted(topics), "layout must list every branch exactly once"


def result_children(d):
    children = {}
    for n in d["nodes"]:
        if n.get("kind") != "topic":
            children.setdefault(n["parent"], []).append(n)
    return children


# ---------------------------------------------------------------- layout
def layout(d):
    root = next(n["id"] for n in d["nodes"] if n.get("kind") == "topic" and not n.get("parent"))
    children = result_children(d)

    def rows(parent, depth=0):
        for n in children.get(parent, []):
            yield n["id"], depth
            yield from rows(n["id"], depth + 1)

    branches = {t: list(rows(t)) for t in d["layout"]["left"] + d["layout"]["right"]}

    def side_height(topics):
        return sum(len(branches[t]) * ROW for t in topics) + GAP * (len(topics) - 1)

    H = max(side_height(d["layout"]["left"]), side_height(d["layout"]["right"])) + 2 * MARGIN_Y
    W = 2 * (LEAF_DX + TEXT_ROOM + 20)
    cx, cy = W / 2, H / 2
    pos = {root: (cx, cy, 0)}
    for side, sign in (("right", 1), ("left", -1)):
        topics = d["layout"][side]
        y = cy - side_height(topics) / 2 + ROW / 2
        for t in topics:
            ys = []
            for node_id, depth in branches[t]:
                pos[node_id] = (cx + sign * (LEAF_DX + depth * CHILD_DX), y, sign)
                ys.append(y)
                y += ROW
            y += GAP
            pos[t] = (cx + sign * TOPIC_DX, sum(ys) / len(ys), sign)
    assert len(pos) == len(d["nodes"]), "every result must descend from a mapped branch"
    return root, pos, W, H


def curve(a, b):
    (x1, y1), (x2, y2) = a, b
    if abs(x2 - x1) == CHILD_DX:
        # Leave the parent vertically to keep the line clear of its label.
        return f"M{x1:.1f} {y1:.1f}Q{x1:.1f} {y2:.1f} {x2:.1f} {y2:.1f}"
    mx = (x1 + x2) / 2
    return f"M{x1:.1f} {y1:.1f}C{mx:.1f} {y1:.1f} {mx:.1f} {y2:.1f} {x2:.1f} {y2:.1f}"


def arc(a, b, centre):
    """A cross-link that bows towards the centre of the map."""
    (x1, y1), (x2, y2) = a, b
    mx, my = (x1 + x2) / 2, (y1 + y2) / 2
    k = 0.35 if abs(x1 - x2) < 1 else 0.15
    qx, qy = mx + (centre[0] - mx) * k, my + (centre[1] - my) * k
    return f"M{x1:.1f} {y1:.1f}Q{qx:.1f} {qy:.1f} {x2:.1f} {y2:.1f}"


# ---------------------------------------------------------------- glyphs
def glyph(status):
    return {
        "topic": '<circle class="g-topic" r="8"/>',
        "established": '<circle class="g-fill" r="5"/>',
        "partial": '<circle class="g-ring" r="6"/><path class="g-half" d="M0-6A6 6 0 0 0 0 6Z"/>',
        "conjectured": '<circle class="g-ring g-dash" r="6.5"/>',
        "open": '<circle class="g-ring g-strong" r="6.5"/>',
        "claimed": '<path class="g-ring" d="M0-7 7 0 0 7-7 0Z"/>',
        "refuted": '<path class="g-cross" d="M-4.5-4.5 4.5 4.5M4.5-4.5-4.5 4.5"/>',
    }[status]


def legend(d):
    items = []
    for key, (name, desc) in d["statuses"].items():
        items.append(
            f'<li><svg viewBox="-10 -10 20 20" aria-hidden="true">{glyph(key)}</svg>'
            f"<span><b>{esc(name)}</b> {esc(desc)}</span></li>"
        )
    return '<ul class="legend">' + "".join(items) + "</ul>"


# ---------------------------------------------------------------- map svg
def svg_map(d):
    root, pos, W, H = layout(d)
    parts = [f'<svg id="map" viewBox="0 0 {W:.0f} {H:.0f}" data-width="{W:.0f}" data-height="{H:.0f}" '
             f'role="group" aria-label="Map of {esc(d["title"])}. Every node links to its own page; '
             f'the directory lists them all.">']
    for n in d["nodes"]:
        if n.get("parent"):
            a, b = pos[n["parent"]][:2], pos[n["id"]][:2]
            parts.append(f'<path class="edge" data-to="{n["id"]}" d="{curve(a, b)}"/>')
    centre = pos[root][:2]
    for n in d["nodes"]:
        for link in n.get("links", []):
            a, b = pos[n["id"]][:2], pos[link["to"]][:2]
            parts.append(f'<path class="cross" hidden data-a="{n["id"]}" data-b="{link["to"]}" d="{arc(a, b, centre)}"/>')
    for n in d["nodes"]:
        x, y, sign = pos[n["id"]]
        topic = n.get("kind") == "topic"
        status = "topic" if topic else n["status"]
        frontier = (not topic) and status in d["frontier"]
        cls = ["node", f"n-{status}"] + (["frontier"] if frontier else [])
        if topic:
            ty = 26 if not n.get("parent") else -15
            text = f'<text y="{ty}" text-anchor="middle">{esc(n["label"])}</text>'
            hit = '<circle class="hit" r="13"/>'
        else:
            anchor, tx = ("start", 13) if sign > 0 else ("end", -13)
            text = f'<text x="{tx}" y="4" text-anchor="{anchor}">{esc(n["label"])}</text>'
            hit = '<circle class="hit" r="11"/>'
        tip = n["title"] + ("" if topic else f' ({d["statuses"][status][0]})')
        pip_x = -5 if topic else (13 if sign > 0 else -27)
        parts.append(
            f'<a class="{" ".join(cls)}" href="nodes/{n["id"]}.html" data-id="{n["id"]}" '
            f'transform="translate({x:.1f} {y:.1f})"><title>{esc(tip)}</title>{hit}{glyph(status)}{text}'
            f'<g class="pips" transform="translate({pip_x} {9 if not topic else 12})"></g></a>'
        )
    parts.append("</svg>")
    return "".join(parts)


def directory(d, *, on_map=True):
    children = result_children(d)
    prefix = "nodes/" if on_map else ""

    def listing(parent):
        rows = []
        for n in children.get(parent, []):
            node_id = n["id"]
            attr = f' data-node="{node_id}"' if on_map else ""
            title = esc(n["title"]) if on_map else page_text(d, n["id"], n["title"])
            rows.append(
                f'<li><a href="{prefix}{node_id}.html"{attr}>{title}</a> '
                f'<small>{esc(d["statuses"][n["status"]][0])}</small>{listing(node_id)}</li>'
            )
        return f'<ul>{"".join(rows)}</ul>' if rows else ""

    groups = []
    by_id = {n["id"]: n for n in d["nodes"]}
    for topic in d["layout"]["right"] + d["layout"]["left"]:
        title = esc(by_id[topic]["title"])
        if on_map:
            groups.append(f'<details><summary>{title}</summary>{listing(topic)}</details>')
        else:
            groups.append(f'<section><h2>{title}</h2>{listing(topic)}</section>')
    return "".join(groups)


# ---------------------------------------------------------------- pages
HEAD = """<!doctype html>
<html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width, initial-scale=1">
<title>{title}</title><meta name="description" content="{desc}">
<link rel="icon" href="{base}assets/icon.svg" type="image/svg+xml">
<script>try{{const t=localStorage.getItem('imp-theme');if(t)document.documentElement.dataset.theme=t}}catch(e){{}}</script>
<link rel="stylesheet" href="{base}assets/map.css">{extra}</head><body>
<a class="skip" href="#main">Skip to content</a>
<header class="bar"><a class="brand" href="{base}index.html"><svg viewBox="-12 -12 24 24" aria-hidden="true"><circle r="9" class="b-ring"/><path d="M-6.4-6.4 6.4 6.4" class="b-slash"/></svg><span>Quantum impossibilities</span></a>
<button id="theme" type="button" aria-label="Toggle colour theme">◐</button></header>
"""

THEME_JS = """<script>document.getElementById('theme').addEventListener('click',()=>{const r=document.documentElement;const dark=r.dataset.theme?r.dataset.theme==='dark':matchMedia('(prefers-color-scheme: dark)').matches;r.dataset.theme=dark?'light':'dark';try{localStorage.setItem('imp-theme',r.dataset.theme)}catch(e){}});</script>"""


def index_page(d):
    leaves = [n for n in d["nodes"] if n.get("kind") != "topic"]
    n_frontier = sum(1 for n in leaves if n["status"] in d["frontier"])
    data_json = json.dumps({k: d[k] for k in ("id", "title", "nodes", "papers", "statuses", "frontier", "relations")},
                           ensure_ascii=False).replace("</", "<\\/")
    head = HEAD.format(title=f'{esc(d["title"])} — frontier map', desc=esc(d["subtitle"]), base="",
                       extra='<script defer src="assets/map.js"></script>')
    return f"""{head}<main id="main" tabindex="-1">
<header class="intro"><div><p class="kicker">Frontier map</p><h1>{esc(d["title"])}</h1><p>{esc(d["subtitle"])}</p></div>
<p class="count">{len(leaves)} results and questions · {n_frontier} on the frontier · compiled {esc(d["checked"])}</p></header>
<div class="workspace">
<aside class="tools" aria-label="Explore the map">
<label for="search">Find a node</label><input id="search" type="search" placeholder="Try cloning, PR box, Eastin…" autocomplete="off">
<label for="view">Show</label><select id="view"><option value="all">Everything</option><option value="frontier">Only the frontier</option><option value="unexplored">Only what I haven’t explored</option></select>
<p id="view-status" role="status"></p>
<h2>What the field knows</h2>{legend(d)}
<h2>My trail</h2><ol id="trail" class="trail"></ol><p id="trail-empty" class="note">Your path appears here as you jump between nodes.</p>
<details class="log"><summary>Save or restore my notes</summary><div>
<p class="note">Notes, progress and trail live only in this browser. Back them up to keep them.</p>
<button id="log" type="button">Download research log</button><button id="backup" type="button">Download backup</button>
<label class="restore" for="restore">Restore from backup</label><input id="restore" type="file" accept="application/json">
<p id="log-status" class="note" role="status"></p></div></details>
<details class="directory"><summary>Browse every node</summary><div>{directory(d)}</div></details>
</aside>
<section class="canvas" aria-label="Frontier map">{svg_map(d)}
<div class="controls"><button id="zoom-in" type="button" aria-label="Zoom in">+</button><button id="zoom-out" type="button" aria-label="Zoom out">−</button><button id="fit" type="button">Fit map</button></div></section>
<aside id="detail" class="detail" aria-label="Selected node" aria-live="polite"><p class="kicker">Start anywhere</p><h2>Pick a node</h2>
<p>Filled dots are proved. Hollow rings, half-filled rings and diamonds are the frontier; crossed-out labels are statements shown to be false.</p>
<p>Selecting a node shows what is known, what is still open, what it connects to, and where to read more.</p></aside>
</div>
<p class="footnote">Statuses summarise the cited sources as of the compilation date; they are not re-derivations of the proofs. Each no-go theorem holds under its stated assumptions, so read the source before relying on a one-line summary. The map is a growing selection: a missing result means it has not been mapped yet. Edit <code>data/impossibilities.json</code> and run <code>python3 build.py</code> to extend it.</p>
<p class="footnote"><a href="no-go-theorems/index.html">Browse individual theorem and result pages</a>.</p>
<noscript><p class="footnote">Without JavaScript, every node still opens as its own page. Notes and the trail need JavaScript.</p></noscript>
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


def page_text(d, node_id, text):
    """Typeset shared atlas text without putting TeX into map labels or search."""
    notation = d.get("notation", {}).get(node_id)
    if notation:
        symbols = sorted(notation, key=len, reverse=True)
        pattern = r"(?<!\w)(?:" + "|".join(map(re.escape, symbols)) + r")(?!\w)"
        text = re.sub(pattern, lambda m: r"\(" + notation[m[0]] + r"\)", text)
    return esc(text)


def with_mathjax(page):
    if r"\(" not in page and r"\[" not in page:
        return page
    script = '<script defer src="../assets/mathjax/tex-svg.js"></script>'
    return page.replace("</head>", script + "</head>", 1)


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
            links = [f'<a href="{k}.html#derivations">{esc(results[k]["label"])}</a>' for k in path[:-1]]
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
    head = HEAD.format(title=f'{esc(n["title"])} — Quantum impossibilities', desc=esc(n["statement"]),
                       base="../", extra='<link rel="stylesheet" href="../assets/guide.css">'
                                        '<script defer src="../assets/guide.js"></script>')
    return with_mathjax(f'{head}<main id="main" tabindex="-1" class="guide">{guide}</main>\n'
                        f'{THEME_JS}\n</body></html>\n')


def node_page(d, n, *, page_dir="", collection_name=None, derivation=""):
    by_id = {m["id"]: m for m in d["nodes"]}
    topic = n.get("kind") == "topic"
    status = "Branch" if topic else d["statuses"][n["status"]][0]
    intro_path = ROOT / "data" / "introductions" / f'{n["id"]}.html'
    if topic and intro_path.is_file():
        return topic_guide(d, n, intro_path)
    status_note = "" if topic else f'<p class="note">{esc(d["statuses"][n["status"]][1])}</p>'
    unknown = f'<h2>Still unknown</h2><p class="unknown">{page_text(d, n["id"], n["unknown"])}</p>' if n.get("unknown") else ""
    conns = "".join(
        f'<li>{esc(word)}: <a href="{("../nodes/" if collection_name and by_id[to].get("kind") == "topic" else page_dir)}{to}.html">'
        f'{page_text(d, to, by_id[to]["title"])}</a></li>'
                    for word, to in connections(d, n["id"]))
    trajectory = ""
    if n.get("trajectory"):
        milestones = sorted((d["papers"][s] for s in n.get("sources", [])), key=lambda p: p["year"])
        timeline = "".join(
            f'<li><time>{paper["year"]}</time> — <a href="{esc(paper["url"])}">{page_text(d, n["id"], paper["title"])}</a>. '
            f'{esc(paper["authors"].rstrip("."))}.</li>' for paper in milestones)
        trajectory = (f'<h2>Research trajectory</h2><p>{page_text(d, n["id"], n["trajectory"])}</p>'
                      f'<p class="note">Milestones represented in this map’s references, in chronological order; not a complete literature survey.</p>'
                      f'<ol class="trajectory">{timeline}</ol>')
    srcs = "".join(
        f'<li><a href="{esc(d["papers"][s]["url"])}">{page_text(d, n["id"], d["papers"][s]["title"])}</a>. '
        f'{esc(d["papers"][s]["authors"])}, {d["papers"][s]["year"]}.</li>' for s in n.get("sources", []))
    sources = f'<h2>Sources</h2><ul>{srcs}</ul>' if not n.get("trajectory") else ""
    crumb = f' · <a href="../no-go-theorems/index.html">{esc(collection_name)}</a>' if collection_name else ""
    head = HEAD.format(title=f'{esc(n["title"])} — {esc(d["title"])}', desc=esc(n["statement"][:160]),
                       base="../", extra="")
    return with_mathjax(f"""{head}<main id="main" tabindex="-1" class="page">
<p class="kicker"><a href="../index.html#{n["id"]}">{esc(d["title"])} map</a>{crumb} · {esc(status)}</p>
<h1>{page_text(d, n["id"], n["title"])}</h1>{status_note}
<p>{page_text(d, n["id"], n["statement"])}</p>{unknown}
{derivation}<h2>Connections</h2><ul>{conns}</ul>
{trajectory}{sources}
<p class="note">Compiled {esc(d["checked"])}.</p></main>
{THEME_JS}
</body></html>
""")


def theorem_directory(d):
    """A standalone directory of all mapped results, grouped by atlas branch."""
    head = HEAD.format(title=f'No-go theorems — {esc(d["title"])}',
                       desc="Individual pages for the results and open questions about quantum impossibilities.",
                       base="../", extra="")
    count = sum(1 for n in d["nodes"] if n.get("kind") != "topic")
    return with_mathjax(f"""{head}<main id="main" tabindex="-1" class="page">
<p class="kicker"><a href="../index.html">{esc(d["title"])} map</a> · theorem directory</p>
<h1>No-go theorems and related results</h1>
<p>Browse {count} individual pages from the map, grouped by topic. Each page states the result, its status, known limitations or open parts, connections, and sources. Some entries are questions, conjectures, or refuted claims rather than established no-go theorems; their status is shown on the page.</p>
{directory(d, on_map=False)}
</main>
{THEME_JS}
</body></html>
""")


def main():
    validate(DATA)
    graph = json.loads((ROOT / "data" / "derivations.json").read_text(encoding="utf-8"))
    proofs = json.loads((ROOT / "data" / "proofs.json").read_text(encoding="utf-8"))
    sections = proof_sections(DATA, graph, proofs)
    (ROOT / "index.html").write_text(index_page(DATA), encoding="utf-8")
    out = ROOT / "nodes"
    out.mkdir(exist_ok=True)
    for old in out.glob("*.html"):
        old.unlink()
    for n in DATA["nodes"]:
        (out / f'{n["id"]}.html').write_text(
            node_page(DATA, n, derivation=sections.get(n["id"], "")), encoding="utf-8")
    leaves = sum(1 for n in DATA["nodes"] if n.get("kind") != "topic")
    theorem_out = ROOT / "no-go-theorems"
    theorem_out.mkdir(exist_ok=True)
    for old in theorem_out.glob("*.html"):
        old.unlink()
    (theorem_out / "index.html").write_text(theorem_directory(DATA), encoding="utf-8")
    for n in DATA["nodes"]:
        if n.get("kind") != "topic":
            (theorem_out / f'{n["id"]}.html').write_text(
                node_page(DATA, n, collection_name="theorem directory",
                          derivation=sections.get(n["id"], "")), encoding="utf-8")
    print(f"Built index.html, {len(DATA['nodes'])} node pages, and {leaves} theorem pages.")


if __name__ == "__main__":
    main()
