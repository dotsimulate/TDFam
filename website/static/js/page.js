// Wires up whatever the current page contains.
import { stretch } from './elastic.js';
import { matcher } from './match.js';
import { clamp, isCalm } from './spring.js';

const $$ = (sel, root = document) => [...root.querySelectorAll(sel)];

export function dress(ctx) {
  const body = document.querySelector('main');
  const later = (sel, load) => {
    const el = body.querySelector(sel);
    if (el) load().then((m) => m.default(el, ctx));
  };
  stretch(document);
  drawIn(body);
  sift(body, ctx);
  operators(body);
  $$('[data-youtube]', body).forEach(youtube);
  reach(body);
  shots(body);
  contents(body);
  later('[data-create]', () => import('./op-create.js'));
  later('[data-patch]', () => import('./patch.js'));
  later('[data-listing]', () => import('./listing.js'));
}

/** The letters in each node draw themselves in, one node after another, as they come into view. */
function drawIn(body) {
  const nodes = $$('.node', body).filter((n) => n.querySelector('.node-letters'));
  if (!nodes.length || isCalm() || !('IntersectionObserver' in window)) return;
  let order = 0, timer = 0;
  const seen = new IntersectionObserver((entries) => {
    for (const e of entries) {
      if (!e.isIntersecting) continue;
      seen.unobserve(e.target);
      e.target.style.setProperty('--i', order++);
      e.target.classList.add('is-drawing');
    }
    clearTimeout(timer);
    timer = setTimeout(() => { order = 0; }, 400);
  }, { rootMargin: '0px 0px -8% 0px' });
  nodes.forEach((n) => { n.classList.add('is-waiting'); seen.observe(n); });
}

/** Long lines of code scroll sideways, so a keyboard has to be able to get to them. */
function reach(body) {
  const check = () => $$('pre', body).forEach((pre) => { if (pre.scrollWidth > pre.clientWidth) pre.tabIndex = 0; else pre.removeAttribute('tabindex'); });
  check();
  document.fonts.ready.then(check); // the real font is wider than the one it stands in for
  addEventListener('resize', check);
}

/** The kinds above the list, and the finder in the top bar. What doesn't match folds away. */
function sift(body, ctx) {
  const form = body.querySelector('[data-sift]');
  if (!form) return;
  const rows = [...body.querySelectorAll('[data-row]')], count = form.querySelector('[data-sift-count]');
  let found = null;
  const apply = () => {
    const tag = form.elements.tag.value;
    let n = 0;
    for (const row of rows) {
      const hit = row.dataset.slug === 'yours' || ((!found || found.has(row.dataset.slug)) && (!tag || row.dataset.tags.split('|').includes(tag)));
      row.classList.toggle('is-out', !hit);
      if (hit && row.dataset.slug !== 'yours') n += 1;
    }
    count.textContent = n === 1 ? '1 family' : `${n} families`;
  };
  ctx.sift = (counts) => { found = counts; apply(); };
  form.addEventListener('input', apply);
  form.addEventListener('submit', (e) => e.preventDefault());
}

function operators(body) {
  const input = body.querySelector('[data-ops-filter]');
  if (!input) return;
  const ops = $$('.op', body).map((el) => [el, el.textContent]);
  input.addEventListener('input', () => {
    const ok = matcher(input.value);
    for (const [el, text] of ops) el.classList.toggle('is-dim', !ok(text));
  });
}

/** Nothing is asked of YouTube until someone presses play. */
function youtube(link) {
  link.addEventListener('click', (e) => {
    if (e.metaKey || e.ctrlKey || e.shiftKey) return;
    e.preventDefault(); e.stopPropagation();
    const frame = document.createElement('iframe');
    frame.src = `https://www.youtube-nocookie.com/embed/${link.dataset.youtube}?autoplay=1`;
    frame.title = link.querySelector('.yt-label').textContent;
    frame.allow = 'autoplay; encrypted-media; picture-in-picture; fullscreen';
    frame.referrerPolicy = 'strict-origin-when-cross-origin';
    link.replaceWith(frame);
    frame.focus();
  });
}

/** Pictures open large. A click anywhere, or Escape, closes them. */
function shots(body) {
  const links = $$('[data-shot]', body);
  if (!links.length) return;
  body.addEventListener('click', (e) => {
    const link = e.target.closest('[data-shot]');
    if (!link || e.metaKey || e.ctrlKey || e.shiftKey) return;
    e.preventDefault(); e.stopPropagation();
    let at = links.indexOf(link);
    const box = document.createElement('dialog'), img = document.createElement('img'), line = document.createElement('p');
    box.className = 'viewer';
    box.append(img, line);
    const show = (i) => {
      at = (i + links.length) % links.length;
      const a = links[at];
      img.src = a.href; img.alt = a.querySelector('img').alt; line.textContent = a.dataset.caption;
    };
    show(at);
    document.body.append(box);
    box.addEventListener('click', () => box.close());
    box.addEventListener('close', () => { box.remove(); links[at].focus({ preventScroll: true }); });
    box.addEventListener('keydown', (k) => { const d = { ArrowRight: 1, ArrowLeft: -1 }[k.key]; if (d) { k.preventDefault(); show(at + d); } });
    box.showModal();
    if (!isCalm()) img.animate([{ opacity: 0, transform: 'scale(.97)' }, { opacity: 1, transform: 'none' }], { duration: 320, easing: 'cubic-bezier(.2,.7,0,1)' });
  });
}

/** Marks where you are in a long guide. */
function contents(body) {
  const toc = body.querySelector('[data-toc]');
  if (!toc) return;
  const links = $$('a', toc), heads = links.map((a) => document.getElementById(decodeURIComponent(a.hash.slice(1))));
  const update = () => {
    let at = 0;
    heads.forEach((h, i) => { if (h && h.getBoundingClientRect().top < 140) at = i; });
    links.forEach((a, i) => a.classList.toggle('is-here', i === at));
    const here = links[at], r = here.offsetTop - toc.clientHeight / 2;
    if (toc.scrollHeight > toc.clientHeight) toc.scrollTop = clamp(r, 0, toc.scrollHeight);
  };
  addEventListener('scroll', update, { passive: true });
  update();
}
