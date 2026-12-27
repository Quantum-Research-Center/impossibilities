// Quantum impossibilities: interaction for the static SVG map built by build.py.
(() => {
  const data = JSON.parse(document.getElementById('map-data').textContent);
  const byId = Object.fromEntries(data.nodes.map(n => [n.id, n]));
  const svg = document.getElementById('map');
  const detail = document.getElementById('detail');
  const $ = id => document.getElementById(id);
  const nodeEls = Object.fromEntries([...svg.querySelectorAll('.node')].map(el => [el.dataset.id, el]));
  const statusName = n => (n.status ? data.statuses[n.status][0] : 'Branch');
  const depth = {skimmed: 1, studied: 2, mastered: 3};

  // ---- per-browser state: trail, progress, notes
  const key = `nogo-atlas-${data.id}`;
  const blank = () => ({trail: [], progress: {}, notes: {}});
  let store = blank();
  try { store = {...store, ...JSON.parse(localStorage.getItem(key) || '{}')}; } catch {}
  const save = () => { try { localStorage.setItem(key, JSON.stringify(store)); } catch {} };
  let current = null;

  const el = (tag, props = {}, ...kids) => {
    const node = Object.assign(document.createElement(tag), props);
    node.append(...kids);
    return node;
  };

  const connections = id => {
    const n = byId[id], rows = [];
    if (n.parent) rows.push(['Part of', n.parent]);
    for (const l of n.links || []) rows.push([data.relations[l.rel][0], l.to]);
    for (const o of data.nodes) {
      if (o.parent === id) rows.push(['Includes', o.id]);
      for (const l of o.links || []) if (l.to === id) rows.push([data.relations[l.rel][1], o.id]);
    }
    return rows;
  };

  function renderPips(id) {
    const g = nodeEls[id].querySelector('.pips');
    g.replaceChildren();
    for (let i = 0; i < (depth[store.progress[id]] || 0); i++) {
      const r = document.createElementNS('http://www.w3.org/2000/svg', 'rect');
      r.setAttribute('x', i * 4.5); r.setAttribute('width', 3); r.setAttribute('height', 3);
      g.append(r);
    }
  }

  function renderDetail(id) {
    const n = byId[id];
    const parts = [
      el('p', {className: 'note'}, el('a', {href: `nodes/${id}.html`, textContent: 'Open as a page'})),
      el('p', {className: 'kicker', textContent: statusName(n)}),
      el('h2', {textContent: n.title}),
      el('p', {textContent: n.statement}),
    ];
    if (n.unknown) parts.push(el('h3', {textContent: 'Still unknown'}), el('p', {className: 'unknown', textContent: n.unknown}));

    parts.push(el('h3', {textContent: 'Connections'}));
    const conns = el('ul');
    for (const [word, to] of connections(id)) {
      const b = el('button', {type: 'button', className: 'jump', textContent: byId[to].title});
      b.addEventListener('click', () => { location.hash = to; });
      conns.append(el('li', {}, el('small', {textContent: word}), b));
    }
    parts.push(conns);

    parts.push(el('h3', {textContent: 'Sources'}));
    const papers = el('ul');
    for (const s of n.sources || []) {
      const p = data.papers[s];
      papers.append(el('li', {}, el('a', {href: p.url, textContent: p.title, target: '_blank', rel: 'noopener'}),
        el('small', {textContent: `${p.authors}, ${p.year}`})));
    }
    parts.push(papers);

    parts.push(el('h3', {textContent: 'My progress'}));
    const prog = el('select', {id: 'progress'});
    for (const [v, t] of [['', 'Unexplored'], ['skimmed', 'Skimmed'], ['studied', 'Studied the proof'], ['mastered', 'Could teach it']]) prog.append(el('option', {value: v, textContent: t}));
    prog.value = store.progress[id] || '';
    prog.addEventListener('change', () => {
      if (prog.value) store.progress[id] = prog.value; else delete store.progress[id];
      save(); renderPips(id); applyView();
    });
    const notes = el('textarea', {id: 'notes', value: store.notes[id] || '', placeholder: 'Key idea of the proof? Which assumption does the work? What to read next?'});
    notes.addEventListener('input', () => {
      if (notes.value) store.notes[id] = notes.value; else delete store.notes[id];
      save();
    });
    parts.push(el('label', {htmlFor: 'progress', textContent: 'How far I’ve got'}), prog,
      el('label', {htmlFor: 'notes', textContent: 'My notes, saved in this browser'}), notes);
    detail.replaceChildren(...parts);
    detail.scrollTop = 0;
  }

  function renderTrail() {
    const ids = store.trail.filter(id => byId[id]).slice(-60).reverse();
    $('trail').replaceChildren(...ids.map(id => {
      const b = el('button', {type: 'button', textContent: byId[id].label});
      b.addEventListener('click', () => { location.hash = id; });
      return el('li', {}, b);
    }));
    $('trail-empty').hidden = ids.length > 0;
  }

  function select(id) {
    current = id;
    const linked = new Set(connections(id).map(r => r[1]));
    for (const [nid, node] of Object.entries(nodeEls)) {
      node.classList.toggle('selected', nid === id);
      node.classList.toggle('connected', linked.has(nid));
    }
    for (const p of svg.querySelectorAll('.cross')) p.toggleAttribute('hidden', p.dataset.a !== id && p.dataset.b !== id);
    renderDetail(id);
    reveal(id);
    if (store.trail[store.trail.length - 1] !== id) {
      store.trail = [...store.trail, id].slice(-500);
      save(); renderTrail();
    }
  }

  function applyView() {
    const view = $('view').value;
    const q = $('search').value.trim().toLowerCase();
    let shown = 0;
    for (const n of data.nodes) {
      const topic = n.kind === 'topic';
      const visible = topic ? !q : (
        (view === 'all' || (view === 'frontier' && data.frontier.includes(n.status)) || (view === 'unexplored' && !store.progress[n.id]))
        && (!q || `${n.title} ${n.label} ${n.statement}`.toLowerCase().includes(q)));
      nodeEls[n.id].classList.toggle('dim', !visible);
      if (!topic && visible) shown++;
    }
    for (const e of svg.querySelectorAll('.edge')) e.classList.toggle('dim', nodeEls[e.dataset.to].classList.contains('dim'));
    $('view-status').textContent = view === 'all' && !q ? '' : `${shown} shown`;
  }

  // ---- pan and zoom by moving the viewBox, so text stays sharp
  const full = {w: +svg.dataset.width, h: +svg.dataset.height};
  let box = {x: 0, y: 0, ...full};
  const paint = () => svg.setAttribute('viewBox', `${box.x} ${box.y} ${box.w} ${box.h}`);
  const position = id => { const m = nodeEls[id].transform.baseVal.getItem(0).matrix; return [m.e, m.f]; };
  const reveal = id => {
    const [x, y] = position(id);
    const inside = x > box.x + box.w * .1 && x < box.x + box.w * .9 && y > box.y + box.h * .1 && y < box.y + box.h * .9;
    if (!inside) { box.x = x - box.w / 2; box.y = y - box.h / 2; paint(); }
  };
  const closeUp = id => {
    const [x, y] = position(id), w = 560, h = w * svg.clientHeight / svg.clientWidth;
    box = {x: x - w / 2, y: y - h / 2, w, h};
    paint();
  };
  const zoom = (f, cx = box.x + box.w / 2, cy = box.y + box.h / 2) => {
    const w = Math.min(full.w * 2, Math.max(full.w / 8, box.w * f)), s = w / box.w;
    box = {x: cx - (cx - box.x) * s, y: cy - (cy - box.y) * s, w, h: box.h * s};
    paint();
  };
  const toMap = e => {
    const p = new DOMPoint(e.clientX, e.clientY).matrixTransform(svg.getScreenCTM().inverse());
    return [p.x, p.y];
  };
  svg.addEventListener('wheel', e => { e.preventDefault(); zoom(e.deltaY > 0 ? 1.12 : 1 / 1.12, ...toMap(e)); }, {passive: false});
  let drag = null, moved = false;
  svg.addEventListener('pointerdown', e => { if (e.button === 0) { drag = {start: toMap(e), id: e.pointerId, x: e.clientX, y: e.clientY}; moved = false; } });
  svg.addEventListener('pointermove', e => {
    if (!drag) return;
    if (!moved && Math.hypot(e.clientX - drag.x, e.clientY - drag.y) < 5) return;
    if (!moved) { moved = true; svg.setPointerCapture(drag.id); svg.classList.add('dragging'); }
    const [x, y] = toMap(e);
    box.x -= x - drag.start[0]; box.y -= y - drag.start[1];
    paint();
  });
  const endDrag = () => { drag = null; svg.classList.remove('dragging'); };
  svg.addEventListener('pointerup', endDrag);
  svg.addEventListener('pointercancel', endDrag);
  svg.addEventListener('click', e => {
    const node = e.target.closest('.node');
    if (!node) return;
    e.preventDefault();
    if (moved) { moved = false; return; }
    if (location.hash === `#${node.dataset.id}`) select(node.dataset.id); else location.hash = node.dataset.id;
  });
  $('zoom-in').addEventListener('click', () => zoom(1 / 1.3));
  $('zoom-out').addEventListener('click', () => zoom(1.3));
  $('fit').addEventListener('click', () => { box = {x: 0, y: 0, ...full}; paint(); });

  // ---- tools
  for (const a of document.querySelectorAll('[data-node]')) a.addEventListener('click', e => { e.preventDefault(); location.hash = a.dataset.node; });
  $('view').addEventListener('change', applyView);
  $('search').addEventListener('input', applyView);
  $('search').addEventListener('keydown', e => {
    if (e.key !== 'Enter') return;
    const first = data.nodes.find(n => n.kind !== 'topic' && !nodeEls[n.id].classList.contains('dim'));
    if (first) location.hash = first.id;
  });
  const fromHash = () => { const id = decodeURIComponent(location.hash.slice(1)); if (byId[id] && id !== current) select(id); };
  addEventListener('hashchange', fromHash);

  const download = (name, type, text) => {
    const url = URL.createObjectURL(new Blob([text], {type}));
    el('a', {href: url, download: name}).click();
    setTimeout(() => URL.revokeObjectURL(url), 1000);
  };
  $('backup').addEventListener('click', () => download(`${data.id}-notes.json`, 'application/json', JSON.stringify(store, null, 2)));
  $('log').addEventListener('click', () => {
    const lines = [`# ${data.title}: research log`, '', '## Trail', ''];
    store.trail.forEach((id, i) => { if (byId[id]) lines.push(`${i + 1}. ${byId[id].title}`); });
    lines.push('', '## Notes', '');
    for (const id of Object.keys(store.notes)) {
      const n = byId[id];
      if (!n) continue;
      lines.push(`### ${n.title}`, '', `Field: ${statusName(n)}. Me: ${store.progress[id] || 'unexplored'}.`, '', store.notes[id], '');
    }
    download(`${data.id}-research-log.md`, 'text/markdown', lines.join('\n'));
  });
  $('restore').addEventListener('change', async e => {
    const status = $('log-status');
    try {
      const parsed = JSON.parse(await e.target.files[0].text());
      const ok = Array.isArray(parsed.trail) && parsed.progress && typeof parsed.progress === 'object' && parsed.notes && typeof parsed.notes === 'object';
      if (!ok) throw new Error('bad backup');
      store = {...blank(), ...parsed};
      save();
      Object.keys(byId).forEach(renderPips);
      renderTrail(); applyView();
      if (current) renderDetail(current);
      status.textContent = 'Notes restored.';
    } catch {
      status.textContent = 'That file is not a backup from this map. Nothing changed.';
    }
  });

  Object.keys(byId).forEach(renderPips);
  renderTrail();
  applyView();
  if (svg.clientWidth < 620) closeUp(byId[location.hash.slice(1)] ? location.hash.slice(1) : data.nodes[0].id);
  fromHash();
})();
