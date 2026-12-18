// Keep the reading position visible without changing the URL as the reader scrolls.
const contents = document.querySelector('.contents');
const links = [...contents.querySelectorAll('a')];
const sections = links.map(link => document.querySelector(link.hash));
function markSection() {
  const atEnd = window.scrollY + innerHeight >= document.documentElement.scrollHeight - 2;
  let current = 0;
  sections.forEach((section, i) => {
    if (atEnd || section.getBoundingClientRect().top <= 120) current = i;
  });
  links.forEach((link, i) => {
    if (i === current) link.setAttribute('aria-current', 'location');
    else link.removeAttribute('aria-current');
  });
}
addEventListener('scroll', markSection, {passive: true});
addEventListener('resize', markSection);
addEventListener('load', markSection);
markSection();

// Open the result before fragment navigation, including repeat visits to the same link.
function revealTheory(hash) {
  const entry = document.getElementById(hash.slice(1));
  if (entry?.matches('details.theory')) entry.open = true;
}
document.querySelector('#landscape').addEventListener('click', event => {
  const link = event.target.closest('a[href^="#"]');
  if (link && !event.ctrlKey && !event.metaKey && !event.shiftKey) revealTheory(link.getAttribute('href'));
});
addEventListener('hashchange', () => revealTheory(location.hash));
revealTheory(location.hash);

// The two coordinates specify the entire correlation matrix on this slice.
function enableBellExplorer(figure) {
  const plot = figure.querySelector('.bell-plot');
  const sliders = [...figure.querySelectorAll('input')];
  const marker = plot.querySelector('.marker');
  const guides = plot.querySelector('.guides');
  const examples = {
    local: [0.5, 0.5],
    quantum: [Math.SQRT1_2, Math.SQRT1_2],
    pr: [1, 1],
    noise: [0, 0]
  };

  function update() {
    const [u, v] = sliders.map(input => input.valueAsNumber);
    const x = 150 * (1 + u), y = 150 * (1 - v);
    marker.setAttribute('transform', `translate(${x} ${y})`);
    guides.setAttribute('d', `M150 ${y}H${x}V150`);
    sliders.forEach(input => { input.nextElementSibling.value = input.valueAsNumber.toFixed(3); });

    // Include boundary points despite rounding of the exact quantum preset.
    const tolerance = 1e-12;
    const limit = 1 + tolerance;
    const sum = Math.abs(u) + Math.abs(v);
    figure.querySelector('.bell-score b').textContent = (2 * sum).toFixed(3);
    figure.querySelector('.bell-score strong').textContent =
      sum <= limit ? 'Local, quantum and no-signalling' :
      u * u + v * v <= limit ? 'Quantum, beyond local' : 'No-signalling, beyond quantum';
    for (const button of figure.querySelectorAll('[data-point]')) {
      const [a, b] = examples[button.dataset.point];
      button.setAttribute('aria-pressed', Math.abs(u - a) <= tolerance && Math.abs(v - b) <= tolerance);
    }
  }

  function setPoint(u, v) {
    sliders[0].value = u;
    sliders[1].value = v;
    update();
  }

  function move(event) {
    const point = new DOMPoint(event.clientX, event.clientY).matrixTransform(plot.getScreenCTM().inverse());
    // Round pointer input so it is easy to select the axes and diamond edges.
    setPoint(Math.round((point.x - 150) / 1.5) / 100, Math.round((150 - point.y) / 1.5) / 100);
  }

  plot.addEventListener('pointerdown', event => {
    if (!event.isPrimary || event.button !== 0) return;
    plot.setPointerCapture(event.pointerId);
    move(event);
  });
  plot.addEventListener('pointermove', event => {
    if (plot.hasPointerCapture(event.pointerId)) move(event);
  });
  for (const button of figure.querySelectorAll('[data-point]')) {
    button.addEventListener('click', () => setPoint(...examples[button.dataset.point]));
  }
  sliders.forEach(input => input.addEventListener('input', update));
  for (const control of figure.querySelectorAll('.plot-hint, .bell-controls, .examples')) control.hidden = false;
  update();
}
document.querySelectorAll('.bell-figure').forEach(enableBellExplorer);
