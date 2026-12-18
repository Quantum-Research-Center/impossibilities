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
