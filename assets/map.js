// Quantum impossibilities: the round map, the status map and the details of the selected node.
// The page itself, with its lists of nodes and publications, is written by build.py.
(() => {
const data = JSON.parse(document.getElementById('map-data').textContent);
const $ = id => document.getElementById(id);
const byId = Object.fromEntries(data.nodes.map(n => [n.id, n]));
const papers = data.papers, statuses = data.statuses, frontier = new Set(data.frontier);
const root = data.nodes.find(n => n.kind === 'topic' && !n.parent);
const branches = data.branches.map(id => byId[id]);
const results = data.nodes.filter(n => n.kind !== 'topic');
const branchOf = n => { while (n.kind !== 'topic') n = byId[n.parent]; return n; };
const inBranch = Object.fromEntries(branches.map(b => [b.id, results.filter(n => branchOf(n) === b)]));
const yearOf = n => Math.min(...n.sources.map(s => papers[s].year));
const colour = n => `var(--c-${branchOf(n).id})`;
const esc = s => String(s ?? '').replace(/[&<>"]/g, c => ({'&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;'}[c]));
const markSvg = s => document.querySelector(`#legend [data-status="${s}"] svg`).outerHTML;
const NS = 'http://www.w3.org/2000/svg';
const make = (tag, attrs, parent) => { const e = document.createElementNS(NS, tag); for (const k in attrs) e.setAttribute(k, attrs[k]); parent.append(e); return e; };

// ---- maths: strings in the data hold TeX in \( \)
const SIGNS = {alpha: 'α', beta: 'β', eta: 'η', lambda: 'λ', pi: 'π', psi: 'ψ', Pi: 'Π', Sigma: 'Σ', Omega: 'Ω', forall: '∀', exists: '∃', to: '→',
  infty: '∞', pm: '±', cong: '≅', le: '≤', ge: '≥', approx: '≈', triangleright: '▷', ast: '*', rangle: '⟩'};
const script = (mark, t) => [...t].map(c => (mark === '^' ? '⁰¹²³⁴⁵⁶⁷⁸⁹⁻' : '₀₁₂₃₄₅₆₇₈₉₋')['0123456789-'.indexOf(c)]).join('');
// Text form, for search, labels and downloads; build.py has the same function.
const plain = s => String(s ?? '').replace(/\\\((.*?)\\\)/g, (_, t) => t.replaceAll('\\mathbb{N}', 'ℕ').replaceAll('\\mathbb{Z}', 'ℤ').replaceAll('\\not\\subset', '⊄')
  .replace(/\\(?:mathrm|mathsf)\{(\w+)\}/g, '$1').replace(/\\sqrt\{(\w+)\}/g, '√$1')
  .replace(/\\t?frac\{(.*?)\}\{(.*?)\}/g, (_, a, b) => a.includes('+') ? `(${a})/${b}` : `${a}/${b}`)
  .replace(/\\([A-Za-z]+) ?/g, (_, n) => SIGNS[n] ?? n).replace(/([_^])\{?(-|\d+)\}?/g, (_, mark, n) => script(mark, n))
  .replace(/\\[,;]/g, ' ').replace(/[\\{}_^]/g, '').replace(/-/g, '−'));
// Typesets an element whose content changed after MathJax's first pass.
function tex(el) {
  const M = window.MathJax;
  if (!M?.typesetPromise || !el.textContent.includes('\\(')) return;
  M.startup.promise = M.startup.promise.then(() => M.typesetPromise([el])).catch(e => console.error(e));
}
// SVG text cannot hold MathJax's output. A label with maths shows in its place a group of the words as text and the formulas as shapes.
const loaded = new Promise(r => document.readyState === 'complete' ? r() : addEventListener('load', r, {once: true})), formulas = {};
async function setLabel(el, s) {
  const turn = el.turn = (el.turn || 0) + 1;
  el.textContent = plain(s); el.style.visibility = ''; el.group?.remove(); el.group = null;
  if (!s.includes('\\(')) return;
  await loaded;
  if (!window.MathJax?.tex2svgPromise) return;
  await MathJax.startup.promise;
  const parts = [];
  for (const t of s.split(/(\\\(.*?\\\))/).filter(Boolean)) parts.push(t.startsWith('\\(')
    ? (formulas[t] ??= (await MathJax.tex2svgPromise(t.slice(2, -2), {display: false})).querySelector('svg')).cloneNode(true) : t);
  if (turn !== el.turn) return;
  const look = getComputedStyle(el), px = parseFloat(look.fontSize), num = k => +(el.getAttribute(k) || 0), g = make('g', {}, el.parentNode);
  let w = 0;
  for (const p of parts) {
    if (typeof p === 'string') {
      const t = make('text', {x: w, y: 0, 'text-anchor': 'start', class: el.getAttribute('class') || '', style: `white-space:pre;font-size:${px}px`}, g);
      t.textContent = p; w += t.getComputedTextLength(); continue;
    }
    const m = make('g', {class: 'maths', transform: `translate(${w} 0) scale(${px / 1000})`}, g);
    m.append(...p.childNodes);
    m.querySelectorAll('[fill="currentColor"]').forEach(x => ['fill', 'stroke', 'stroke-width'].forEach(k => x.removeAttribute(k)));
    if (look.stroke !== 'none') {                               // the halo lies behind the whole formula, not behind each sign
      const halo = m.cloneNode(true); halo.removeAttribute('class');
      halo.style.cssText = `fill:${look.stroke};stroke:${look.stroke};stroke-width:${parseFloat(look.strokeWidth) * 1000 / px};stroke-linejoin:round`;
      g.insertBefore(halo, m);
    }
    w += p.viewBox.baseVal.width * px / 1000;
  }
  const back = {middle: w / 2, end: w}[el.getAttribute('text-anchor')] || 0;
  g.setAttribute('transform', `${el.getAttribute('transform') || ''} translate(${num('x') - back} ${num('y') + (el.hasAttribute('dy') ? .34 * px : 0)})`);
  g.style.pointerEvents = look.pointerEvents; el.group = g; el.style.visibility = 'hidden';
}

// ---- per-browser state: trail, progress, notes
const key = `nogo-atlas-${data.id}`, depth = {skimmed: 1, studied: 2, mastered: 3};
const blank = () => ({trail: [], progress: {}, notes: {}});
let store = blank();
try { store = {...store, ...JSON.parse(localStorage.getItem(key) || '{}')}; } catch {}
const save = () => { try { localStorage.setItem(key, JSON.stringify(store)); } catch {} };

// ---- connections in both directions, each with the word that describes it
const joined = Object.fromEntries(results.map(n => [n.id, new Map()]));
const join = (a, word, b) => { if (joined[a] && joined[b] && !joined[a].has(b)) joined[a].set(b, word); };
for (const n of results) {
  for (const l of n.links || []) { const [there, back] = data.relations[l.rel]; join(n.id, there, l.to); join(l.to, back, n.id); }
  join(n.id, 'Part of', n.parent); join(n.parent, 'Includes', n.id);
}
const near = id => [...joined[id].keys()];

// ---- the round map: years from the centre outwards, branches around it
const R = 460, FULL = [-500, -500, 1000, 1000];
const svg = $('rmap'), panel = $('panel');
const small = svg.clientWidth < 480 ? 1.6 : svg.clientWidth < 700 ? 1.2 : 1;   // dots stay visible when the map is drawn small
const size = n => small * (4.6 + Math.sqrt(joined[n.id].size) * 1.7);
const Y0 = Math.min(...results.map(yearOf)), Y1 = Math.max(...results.map(yearOf));
const rings = [1969, 1989, 1999]; while (rings.at(-1) + 5 < Y1) rings.push(rings.at(-1) + 5); rings.push(Y1);
const rim = i => R * (i + 1.3) / (rings.length + .3);           // outer edge of band i; the rings are evenly spaced, not the years
const GAP = .06, sectors = [];
{ const weight = b => Math.max(inBranch[b.id].length, 7), all = branches.reduce((a, b) => a + weight(b), 0);
  let t = 0; for (const b of branches) { const w = (2 * Math.PI - GAP * branches.length) * weight(b) / all; sectors.push([b, t, t + w]); t += w + GAP; } }
// Each dot stays in its branch's sector and its band of years; dots that touch push each other apart.
const pos = {};
const place = p => { p.x = p.r * Math.sin(p.t); p.y = -p.r * Math.cos(p.t); };
for (const [b, t0, t1] of sectors) for (let i = 0; i < rings.length; i++) {
  const from = i ? rings[i - 1] + 1 : Y0, to = rings[i];
  const mine = inBranch[b.id].filter(n => yearOf(n) >= from && yearOf(n) <= to);
  mine.forEach((n, j) => {
    const lo = i ? rim(i - 1) + 8 : 10, hi = rim(i) - 8;
    pos[n.id] = {t: t0 + (t1 - t0) * (j + .5) / mine.length, r: lo + (hi - lo) * (yearOf(n) - from + .5) / (to - from + 1), a: t0, b: t1, lo, hi};
    place(pos[n.id]);
  });
}
for (let step = 0; step < 300; step++) for (let i = 0; i < results.length; i++) for (let j = i + 1; j < results.length; j++) {
  const p = pos[results[i].id], q = pos[results[j].id], dx = q.x - p.x, dy = q.y - p.y, d = Math.hypot(dx, dy) || .01;
  const push = (size(results[i]) + size(results[j]) + 9 - d) / 2; if (push <= 0) continue;
  for (const [o, sign] of [[p, -1], [q, 1]]) {
    o.x += sign * push * dx / d; o.y += sign * push * dy / d;
    const r = Math.min(o.hi, Math.max(o.lo, Math.hypot(o.x, o.y))), mid = (o.a + o.b) / 2, pad = Math.min((o.b - o.a) / 2, 10 / r);
    let t = Math.atan2(o.x, -o.y); while (t < mid - Math.PI) t += 2 * Math.PI; while (t > mid + Math.PI) t -= 2 * Math.PI;
    o.r = r; o.t = Math.min(o.b - pad, Math.max(o.a + pad, t)); place(o);
  }
}

rings.forEach((y, i) => {
  make('circle', {r: rim(i), class: 'ring'}, svg);
  make('text', {x: 0, y: -rim(i) - 3, class: 'year'}, svg).textContent = y;
});
const defs = make('defs', {}, svg);
for (const [b, t0, t1] of sectors) {                             // branch names along the outside; the lower half reads left to right
  const mid = (t0 + t1) / 2, low = Math.cos(mid) < 0, rr = R * 1.035 + (low ? 13 : 0), pad = Math.max(0, .42 - (t1 - t0) / 2), from = t0 - pad, to = t1 + pad;
  const p = t => `${rr * Math.sin(t)} ${-rr * Math.cos(t)}`, big = to - from > Math.PI ? 1 : 0;
  make('path', {id: 'arc-' + b.id, d: low ? `M${p(to)}A${rr} ${rr} 0 ${big} 0 ${p(from)}` : `M${p(from)}A${rr} ${rr} 0 ${big} 1 ${p(to)}`}, defs);
  const link = make('a', {href: b.page, 'data-node': b.id}, svg);
  make('textPath', {href: '#arc-' + b.id, startOffset: '50%'}, make('text', {class: 'field', style: `fill:${colour(b)}`}, link)).textContent = b.label;
}
const line = (a, b) => { const p = pos[a], q = pos[b];            // bend each line a little toward the centre
  return `M${p.x.toFixed(1)} ${p.y.toFixed(1)}Q${((p.x + q.x) * .45).toFixed(1)} ${((p.y + q.y) * .45).toFixed(1)} ${q.x.toFixed(1)} ${q.y.toFixed(1)}`; };
make('path', {class: 'web', d: results.flatMap(n => near(n.id).filter(r => r > n.id).map(r => line(n.id, r))).join('')}, svg);
const farLines = make('path', {class: 'far'}, svg), nearLines = make('path', {class: 'near'}, svg);
const dots = {}, ticks = {};
for (const n of results) {
  const p = pos[n.id], s = size(n);
  dots[n.id] = make('circle', {cx: p.x, cy: p.y, r: s, class: 'dot', style: `fill:${colour(n)}`}, svg);
  if (frontier.has(n.status)) { const r = p.r + s + 3.5 * small; ticks[n.id] = make('circle', {cx: r * Math.sin(p.t), cy: -r * Math.cos(p.t), r: 2.8 * small, class: 'open'}, svg); }
}
const halo = make('circle', {class: 'halo', r: 0}, svg), nameTag = make('text', {class: 'name'}, svg);
let current = null, view = [...FULL];
function showName(id = current) {                                // the short name of the dot under the pointer, or of the selected one
  if (!pos[id]) { setLabel(nameTag, ''); return; }
  const p = pos[id], left = p.x > view[0] + view[2] * .55, k = view[2] / FULL[2];
  nameTag.style.fontSize = `${16 * small * k}px`;
  nameTag.setAttribute('text-anchor', left ? 'end' : 'start');
  nameTag.setAttribute('x', p.x + (left ? -1 : 1) * (size(byId[id]) + 8)); nameTag.setAttribute('y', p.y + 5 * k);
  setLabel(nameTag, byId[id].label);
}

// ---- the status map: branches around the centre, one named mark per node
const smap = $('smap'), sheet = $('sheet'), SR = 420, HUB = SR * .45, SFULL = [-730, -730, 1460, 1460];
let sview = [...SFULL];
const at = (t, r) => [r * Math.sin(t), -r * Math.cos(t)], xy = p => p.map(v => v.toFixed(1)).join(' ');
const slinks = {}, snodes = {}, sang = {}, pips = {};
const linkLayer = make('g', {}, smap), smark = make('path', {class: 'rel'}, smap), nodeLayer = make('g', {}, smap);
{
  const GAPS = 1.6, unit = 2 * Math.PI / (results.length + (GAPS - 1) * branches.length);
  let t = 0; const hubs = [];
  for (const b of branches) {
    const mine = inBranch[b.id];
    mine.forEach((n, j) => { sang[n.id] = t; t += unit * (j === mine.length - 1 ? GAPS : 1); });
    const mid = (sang[mine[0].id] + sang[mine.at(-1).id]) / 2; hubs.push([b, mid]);
    const trunk = make('path', {class: 'link', d: `M0 0L${xy(at(mid, HUB))}`}, linkLayer), m = (HUB + SR) / 2;
    for (const n of mine) slinks[n.id] = [trunk, make('path', {class: 'link', d: `M${xy(at(mid, HUB))}C${xy(at(mid, m))} ${xy(at(sang[n.id], m))} ${xy(at(sang[n.id], SR))}`}, linkLayer)];
  }
  for (const n of results) {
    const a = sang[n.id], left = a > Math.PI, deg = a * 180 / Math.PI - 90;
    const g = snodes[n.id] = make('a', {href: n.page, 'data-node': n.id, class: `leaf ${n.status} ${frontier.has(n.status) ? 'frontier' : ''}`, transform: `translate(${xy(at(a, SR))})`, 'aria-label': `${plain(n.title)} (${statuses[n.status][0]})`}, nodeLayer);
    g.innerHTML = document.querySelector(`#legend [data-status="${n.status}"] svg`).innerHTML;
    setLabel(make('text', {dy: '.34em', x: left ? -12 : 12, 'text-anchor': left ? 'end' : 'start', transform: `rotate(${(left ? deg + 180 : deg).toFixed(2)})`}, g), n.label);
    pips[n.id] = make('g', {class: 'pips', transform: `rotate(${deg.toFixed(2)})`}, g);
  }
  for (const [b, mid] of [...hubs, [root, null]]) {
    const h = make('a', {href: b.page, 'data-node': b.id, class: 'hub', transform: `translate(${xy(b === root ? [0, 0] : at(mid, HUB))})`}, nodeLayer);
    make('circle', {r: b === root ? 8 : 6, style: 'fill:var(--ink)'}, h);
    make('text', {y: b === root ? 30 : -14, 'text-anchor': b === root ? 'middle' : mid > Math.PI ? 'end' : 'start'}, h).textContent = b.label;
  }
}
function drawPips(id) {                                          // one to three small dots: how far the reader has got
  pips[id].replaceChildren();
  for (let i = 0; i < (depth[store.progress[id]] || 0); i++) make('circle', {cx: -13 - i * 6, r: 2}, pips[id]);
}

// ---- details
/* What a node leads back to: all its connections, then from the earlier ones on to still earlier ones. */
function trace(id) {
  const lit = new Set([id, ...near(id)]), back = [], done = new Set([id]), queue = near(id).filter(r => yearOf(byId[r]) < yearOf(byId[id]));
  while (queue.length) {
    const a = queue.shift(); if (done.has(a)) continue; done.add(a);
    for (const b of near(a)) if (yearOf(byId[b]) < yearOf(byId[a])) { back.push([a, b]); lit.add(b); queue.push(b); }
  }
  return [lit, back];
}
const row = (id, word) => `<li><a href="${esc(byId[id].page)}" data-node="${id}"><span class="yr">${yearOf(byId[id])}</span><span>${word ? `<small>${esc(word)}</small> ` : ''}${esc(byId[id].title)}</span></a></li>`;
const rows = (title, ids, words) => ids.length ? `<h3>${title}</h3><ul>${ids.map(i => row(i, words?.get(i))).join('')}</ul>` : '';
const sourceList = n => `<h3>${n.sources.length > 1 ? 'Sources' : 'Source'}</h3>${n.sources.map(s => papers[s]).map(p => `<p>${esc(p.authors)} (${p.year}). <a href="${esc(p.url)}" target="_blank" rel="noopener">${esc(p.title)}</a>.</p>`).join('')}`;

function light(lit, id) {
  for (const k in dots) { dots[k].classList.toggle('lit', lit.has(k)); ticks[k]?.classList.toggle('lit', lit.has(k)); }
  svg.classList.add('traced');
  for (const k in snodes) { snodes[k].classList.toggle('sel', k === id); slinks[k].forEach(l => l.classList.remove('hl')); }
}

function openBranch(b) {
  const mine = b === root ? results : inBranch[b.id];
  light(new Set(mine.map(n => n.id)), null);
  nearLines.setAttribute('d', ''); farLines.setAttribute('d', ''); smark.setAttribute('d', ''); halo.setAttribute('r', 0); showName();
  if (b !== root) mine.forEach(n => slinks[n.id].forEach(l => l.classList.add('hl')));
  const body = `<header><p class="kind">${b === root ? '' : `<i style="background:${colour(b)}"></i>`}Branch · ${mine.length} results</p><h2>${esc(b.title)}</h2></header>
   <div class="pages"><a href="${esc(b.page)}">Open as a page →</a></div><p>${esc(b.statement)}</p>`;
  const list = b === root
    ? `<h3>Branches</h3><ul>${branches.map(c => `<li><a href="${esc(c.page)}" data-node="${c.id}"><span class="yr">${inBranch[c.id].length}</span><span>${esc(c.title)}</span></a></li>`).join('')}</ul>`
    : rows('Results', mine.map(n => n.id));
  panel.innerHTML = body + list + sourceList(b); tex(panel);
  fillSheet(body + list);
}

function openResult(n) {
  const id = n.id, [lit, back] = trace(id);
  light(lit, id);
  nearLines.setAttribute('d', near(id).map(r => line(id, r)).join(''));
  farLines.setAttribute('d', back.map(l => line(...l)).join(''));
  halo.setAttribute('cx', pos[id].x); halo.setAttribute('cy', pos[id].y); halo.setAttribute('r', size(n) + 4); showName();
  slinks[id].forEach(l => l.classList.add('hl'));
  smark.setAttribute('d', near(id).map(r => { const p = at(sang[id], SR), q = at(sang[r], SR); return `M${xy(p)}Q${xy([(p[0] + q[0]) * .15, (p[1] + q[1]) * .15])} ${xy(q)}`; }).join(''));

  const [name, meaning] = statuses[n.status], y = yearOf(n), newest = (a, b) => yearOf(byId[b]) - yearOf(byId[a]);
  const earlier = near(id).filter(r => yearOf(byId[r]) < y).sort(newest), later = near(id).filter(r => yearOf(byId[r]) >= y).sort(newest);
  const body = `<header><p class="kind"><i style="background:${colour(n)}"></i>${esc(branchOf(n).label)}</p>
    <h2>${esc(n.title)}</h2><p>${markSvg(n.status)} <b>${esc(name)}.</b> ${esc(meaning)}</p></header>
   <div class="pages"><a href="${esc(n.page)}">${n.derived ? 'Result page with derivation' : 'Result page'} →</a></div>
   <h3>${frontier.has(n.status) ? 'The statement' : 'What is known'}</h3><p>${esc(n.statement)}</p>
   ${n.unknown ? `<div class="still"><h3>Still unknown</h3><p>${esc(n.unknown)}</p></div>` : ''}
   ${sourceList(n)}
   ${rows('Connects to earlier work', earlier, joined[id])}
   ${rows(earlier.length ? 'Connects to work of the same year or later' : 'Connects to', later, joined[id])}`;
  panel.innerHTML = `${body}
   <h3>My progress</h3><label for="progress">How far I’ve got</label>
   <select id="progress"><option value="">Unexplored</option><option value="skimmed">Skimmed</option><option value="studied">Studied the proof</option><option value="mastered">Could teach it</option></select>
   <label for="notes">My notes, saved in this browser</label>
   <textarea id="notes" placeholder="Key idea of the proof? Which assumption does the work? What to read next?"></textarea>`;
  tex(panel);
  const prog = $('progress'), notes = $('notes');
  prog.value = store.progress[id] || ''; notes.value = store.notes[id] || '';
  prog.onchange = () => { if (prog.value) store.progress[id] = prog.value; else delete store.progress[id]; save(); drawPips(id); applyFilter(true); filterStatus(); };
  notes.oninput = () => { if (notes.value) store.notes[id] = notes.value; else delete store.notes[id]; save(); };
  fillSheet(body);
}

function fillSheet(body) {
  sheet.innerHTML = `<button type="button" class="close" aria-label="Close">×</button>${body}`;
  sheet.scrollTop = 0; tex(sheet);
  sheet.querySelector('.close').onclick = () => { sheet.hidden = true; snodes[current]?.focus({preventScroll: true}); };
}
function open(id, quiet) {                                       // quiet: the node shown on arrival is not added to the trail
  const n = byId[id]; if (!n) return; current = id;
  if (!quiet && store.trail.at(-1) !== id) { store.trail = [...store.trail, id].slice(-500); save(); renderTrail(); }
  if (n.kind === 'topic') openBranch(n); else openResult(n);
  panel.scrollTop = 0;
  applyFilter(true); filterStatus();
}
const go = id => { if (location.hash === `#${id}`) open(id); else location.hash = id; };
const hashId = () => { try { return decodeURIComponent(location.hash.slice(1)); } catch { return ''; } };
addEventListener('hashchange', () => { if (byId[hashId()]) open(hashId()); });

// Every link that carries data-node opens the node here; with a modifier key it opens the node's page as usual.
document.addEventListener('click', e => {
  const a = e.target.closest?.('[data-node]');
  if (!a || e.defaultPrevented || e.ctrlKey || e.metaKey || e.shiftKey || e.button) return;
  e.preventDefault();
  const id = a.getAttribute('data-node');
  if (smap.contains(a) || $('cols').contains(a)) sheet.hidden = false;
  if ($('cols').contains(a)) $('stage').scrollIntoView({behavior: 'smooth', block: 'center'});
  if (a.closest('#hits')) { $('hits').hidden = true; $('q').value = ''; }
  go(id);
});
for (const type of ['mouseover', 'focusin']) panel.addEventListener(type, e => { const a = e.target.closest('[data-node]'); showName(a && pos[a.dataset.node] ? a.dataset.node : current); });
panel.addEventListener('mouseleave', () => showName());

function renderTrail() {
  const ids = [...new Set(store.trail.filter(id => byId[id]).reverse())].slice(0, 10).reverse();
  $('trail').hidden = !ids.length;
  $('trail').innerHTML = `<span>My trail:</span>${ids.map(id => `<a href="${esc(byId[id].page)}" data-node="${id}">${esc(byId[id].label)}</a>`).join('')}<button type="button" id="clear">clear</button>`;
  tex($('trail'));
  $('clear').onclick = () => { store.trail = []; save(); renderTrail(); };
}

// ---- filters and search
const outside = (n, view, source) => (view === 'frontier' && !frontier.has(n.status)) || (view === 'unexplored' && !!store.progress[n.id])
  || (view.startsWith('status:') && view !== `status:${n.status}`) || (!!source && !n.sources.includes(source));
const faded = new Set();
function applyFilter(keepTrace) {                                // choosing a filter shows its nodes alone; opening one draws the lines again
  const v = $('view').value, source = $('source').value, on = v !== 'all' || !!source;
  faded.clear();
  for (const n of results) if (outside(n, v, source)) faded.add(n.id);
  for (const k in dots) { dots[k].classList.toggle('dim', faded.has(k)); ticks[k]?.classList.toggle('dim', faded.has(k)); }
  if (on && keepTrace !== true) { svg.classList.remove('traced'); nearLines.setAttribute('d', ''); farLines.setAttribute('d', ''); }
  else if (!on && keepTrace !== true && current) open(current, true);
  $('shown').textContent = on ? `${results.length - faded.size} of ${results.length} shown` : '';
}
const terms = input => input.value.toLowerCase().split(/\s+/).filter(Boolean);
const text = n => plain(`${n.title} ${n.label} ${n.statement} ${n.unknown || ''} ${n.sources.map(s => `${papers[s].authors} ${papers[s].title}`).join(' ')}`).toLowerCase();
const hiddenStatus = new Set();
function filterStatus() {
  const words = terms($('sq'));
  for (const n of results) { const t = text(n);
    snodes[n.id].classList.toggle('dim', hiddenStatus.has(n.status) || outside(n, $('sview').value, $('ssource').value) || !words.every(w => t.includes(w))); }
}
$('view').addEventListener('change', () => applyFilter());
$('source').addEventListener('change', () => applyFilter());
for (const id of ['sq', 'sview', 'ssource']) $(id).addEventListener('input', filterStatus);
for (const b of document.querySelectorAll('#legend button')) b.onclick = () => {
  const on = hiddenStatus.delete(b.dataset.status); if (!on) hiddenStatus.add(b.dataset.status);
  b.setAttribute('aria-pressed', on); filterStatus();
};
$('q').addEventListener('input', () => {
  const words = terms($('q')), named = n => words.every(w => plain(`${n.title} ${n.label}`).toLowerCase().includes(w));
  const found = results.filter(n => { const t = text(n); return words.every(w => t.includes(w)); }).sort((a, b) => named(b) - named(a));
  $('hits').innerHTML = found.length
    ? found.slice(0, 8).map(n => `<li><a href="${esc(n.page)}" data-node="${n.id}">${esc(n.title)} (${yearOf(n)})</a></li>`).join('') + (found.length > 8 ? `<li class="hint">${found.length - 8} more. Add a word to narrow the search.</li>` : '')
    : '<li class="hint">Nothing on the map matches.</li>';
  $('hits').hidden = !words.length; tex($('hits'));
});
$('q').addEventListener('keydown', e => { if (e.key === 'Enter') $('hits').querySelector('a')?.click(); });
for (const b of document.querySelectorAll('#timeline button')) b.onclick = () => { $('view').value = 'all'; $('source').value = b.dataset.paper; applyFilter(); document.querySelector('.rmap').scrollIntoView({behavior: 'smooth'}); };

// ---- zoom with the buttons or ctrl + wheel, and drag a zoomed map
function zoomable(el, full, least, get, set) {
  let from = null, moved = false;
  const point = e => new DOMPoint(e.clientX, e.clientY).matrixTransform(el.getScreenCTM().inverse());
  const show = box => { set(box); el.setAttribute('viewBox', box.join(' ')); el.classList.toggle('zoomed', box[2] < full[2]); };
  const zoom = (by, x, y) => {
    const v = get(), w = Math.min(full[2], Math.max(least, v[2] * by)), k = w / v[2];
    x ??= v[0] + v[2] / 2; y ??= v[1] + v[3] / 2;
    show(w === full[2] ? [...full] : [x - (x - v[0]) * k, y - (y - v[1]) * k, w, w]);
  };
  el.addEventListener('wheel', e => { if (!e.ctrlKey) return; e.preventDefault(); const p = point(e); zoom(e.deltaY > 0 ? 1.2 : .83, p.x, p.y); }, {passive: false});
  el.addEventListener('dragstart', e => e.preventDefault());
  el.addEventListener('pointerdown', e => { from = [e.clientX, e.clientY, ...get()]; moved = false; });
  el.addEventListener('pointermove', e => {
    if (!from) return;
    const dx = e.clientX - from[0], dy = e.clientY - from[1];
    if (Math.hypot(dx, dy) > 5) moved = true;
    if (moved && get()[2] < full[2]) { const k = 1 / el.getScreenCTM().a; show([from[2] - dx * k, from[3] - dy * k, from[4], from[5]]); }
  });
  for (const type of ['pointerup', 'pointercancel', 'pointerleave']) el.addEventListener(type, () => { from = null; });
  el.addEventListener('click', e => { if (moved) { e.preventDefault(); e.stopPropagation(); moved = false; } }, true);
  show([...full]);
  return {zoom, point, reset: () => show([...full]), dragging: () => !!from};
}
const round = zoomable(svg, FULL, 200, () => view, v => { view = v; showName(); });
$('zin').onclick = () => round.zoom(.62, ...(pos[current] && view[2] === FULL[2] ? [pos[current].x, pos[current].y] : []));
$('zout').onclick = () => round.zoom(1.6);
$('fit').onclick = round.reset;
const wheel = zoomable(smap, SFULL, 300, () => sview, v => { sview = v; });
$('szin').onclick = () => wheel.zoom(.7);
$('szout').onclick = () => wheel.zoom(1.43);
$('sfit').onclick = wheel.reset;

/* Selecting takes the nearest dot, so that small dots are easy to hit. */
function nearest(e) {
  const p = round.point(e); let best = null, least = 16 / svg.getScreenCTM().a;
  for (const n of results) { if (faded.has(n.id)) continue; const d = Math.hypot(pos[n.id].x - p.x, pos[n.id].y - p.y) - size(n) * .5; if (d < least) { least = d; best = n.id; } }
  return best;
}
svg.addEventListener('pointermove', e => { if (round.dragging()) return; const id = nearest(e); svg.style.cursor = id ? 'pointer' : ''; showName(id || current); });
svg.addEventListener('pointerleave', () => showName());
svg.addEventListener('click', e => { if (e.target.closest('[data-node]')) return; const id = nearest(e); if (id) go(id); });

// ---- save and restore
const download = (name, type, content) => {
  const url = URL.createObjectURL(new Blob([content], {type}));
  Object.assign(document.createElement('a'), {href: url, download: name}).click();
  setTimeout(() => URL.revokeObjectURL(url), 1000);
};
$('backup').onclick = () => download(`${data.id}-notes.json`, 'application/json', JSON.stringify(store, null, 2));
$('log').onclick = () => {
  const lines = [`# ${data.title}: research log`, '', '## Trail', ''];
  store.trail.forEach((id, i) => { if (byId[id]) lines.push(`${i + 1}. ${plain(byId[id].title)}`); });
  lines.push('', '## Notes', '');
  for (const id of Object.keys(store.notes)) {
    const n = byId[id]; if (!n) continue;
    lines.push(`### ${plain(n.title)}`, '', `Field: ${n.status ? statuses[n.status][0] : 'Branch'}. Me: ${store.progress[id] || 'unexplored'}.`, '', store.notes[id], '');
  }
  download(`${data.id}-research-log.md`, 'text/markdown', lines.join('\n'));
};
$('restore').onchange = async e => {
  try {
    const parsed = JSON.parse(await e.target.files[0].text());
    const ok = Array.isArray(parsed.trail) && parsed.progress && typeof parsed.progress === 'object' && parsed.notes && typeof parsed.notes === 'object';
    if (!ok) throw new Error('bad backup');
    store = {...blank(), ...parsed}; save();
    results.forEach(n => drawPips(n.id)); renderTrail(); open(current, true);
    $('log-status').textContent = 'Notes restored.';
  } catch { $('log-status').textContent = 'That file is not a backup from this map. Nothing changed.'; }
};

results.forEach(n => drawPips(n.id));
renderTrail();
// Open the node named in the address, else the one with the most connections, so the page shows at once what selecting does.
if (byId[hashId()]) open(hashId()); else open([...results].sort((a, b) => joined[b.id].size - joined[a.id].size)[0].id, true);
})();
