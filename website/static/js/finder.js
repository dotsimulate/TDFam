// Finds families, operators and guides. On the list of families, what doesn't
// match folds away.
import { matcher } from './match.js';
import { wordmark } from './elastic.js';

const MAX = 40;

export function startFinder(ctx) {
  const box = document.querySelector('[data-find]'), input = box.querySelector('.find-input');
  const panel = box.querySelector('.find-panel'), list = box.querySelector('[role=listbox]'), none = box.querySelector('.find-none');
  let data = null, hits = [], at = -1;

  const fetchIndex = () => { data ??= fetch('/find.json').then((r) => r.json()).catch(() => { data = null; return null; }); return data; };

  function search(index, query) {
    const ok = matcher(query), q = query.trim().toLowerCase(), out = [], counts = new Map();
    index.families.forEach(([slug, name, code, color, line, words]) => {
      if (ok(`${name} ${code} ${line} ${words}`)) {
        counts.set(slug, (counts.get(slug) || 0) + 1);
        out.push({ code, color, name, line, url: `/families/${slug}/`, score: name.toLowerCase().startsWith(q) || code.toLowerCase().startsWith(q) ? 0 : 4 });
      }
    });
    index.ops.forEach(([label, i, line, id]) => {
      const named = ok(label);
      if (!named && !ok(`${label} ${line}`)) return;
      const [slug, , code, color] = index.families[i];
      counts.set(slug, (counts.get(slug) || 0) + 1);
      out.push({ code, color, name: label, line, url: `/families/${slug}/#${id}`, score: label.toLowerCase().startsWith(q) ? 1 : named ? 2 : 5 });
    });
    index.docs.forEach(([name, url, line]) => { if (ok(`${name} ${line}`)) out.push({ code: 'DOCS', name, line, url, score: ok(name) ? 3 : 6 }); });
    return { found: out.sort((a, b) => a.score - b.score), counts };
  }

  function pick(i) {
    at = i;
    [...list.children].forEach((li, k) => li.setAttribute('aria-selected', k === i));
    if (i >= 0) { input.setAttribute('aria-activedescendant', `find-${i}`); list.children[i].scrollIntoView({ block: 'nearest' }); } else input.removeAttribute('aria-activedescendant');
  }

  const answer = (counts) => ctx.sift?.(counts);

  function show(on) {
    panel.hidden = !on;
    input.setAttribute('aria-expanded', on);
  }

  async function update() {
    const query = input.value;
    if (!query.trim()) { show(false); hits = []; pick(-1); answer(null); return; }
    const index = await fetchIndex();
    if (!index || query !== input.value) return;
    const { found, counts } = search(index, query);
    hits = found.slice(0, MAX);
    const ok = new RegExp(`(^|[^\\p{L}\\p{N}])(${query.trim().split(/\s+/).map((w) => w.replace(/[.*+?^${}()|[\]\\]/g, '\\$&')).join('|')})`, 'giu');
    list.replaceChildren(...hits.map((h, i) => {
      const li = document.createElement('li'), b = document.createElement('b'), small = document.createElement('small');
      li.className = 'find-hit'; li.id = `find-${i}`; li.setAttribute('role', 'option'); li.dataset.url = h.url;
      if (h.color) li.style.setProperty('--c', h.color);
      let from = 0;
      for (const m of h.name.matchAll(ok)) {
        const start = m.index + m[1].length, mark = document.createElement('mark');
        b.append(h.name.slice(from, start)); mark.textContent = m[2]; b.append(mark); from = start + m[2].length;
      }
      b.append(h.name.slice(from));
      small.textContent = h.line;
      li.append(wordmark(h.code, 54, 20, 0.22), b, small);
      return li;
    }));
    none.textContent = hits.length ? (found.length > MAX ? `${found.length - MAX} more. Keep typing to narrow it down.` : '') : 'Nothing by that name. Try what it does instead.';
    show(true);
    pick(hits.length ? 0 : -1);
    answer(counts);
  }

  const close = ({ clear = true } = {}) => {
    if (clear) input.value = '';
    show(false); pick(-1);
    box.classList.remove('is-open');
    answer(null);
  };
  const choose = (i) => { const h = hits[i]; if (!h) return; close(); input.blur(); location.assign(h.url); };

  input.addEventListener('focus', () => { fetchIndex(); if (input.value.trim()) update(); });
  input.addEventListener('input', update);
  input.addEventListener('keydown', (e) => {
    if (e.key === 'ArrowDown' || e.key === 'ArrowUp') {
      if (!hits.length) return;
      e.preventDefault(); pick((at + (e.key === 'ArrowDown' ? 1 : -1) + hits.length) % hits.length);
    } else if (e.key === 'Enter') { e.preventDefault(); choose(at); } else if (e.key === 'Escape') { e.preventDefault(); close(); input.blur(); }
  });
  list.addEventListener('pointermove', (e) => { const li = e.target.closest('.find-hit'); if (li) { const i = [...list.children].indexOf(li); if (i !== at) pick(i); } });
  list.addEventListener('click', (e) => { const li = e.target.closest('.find-hit'); if (li) choose([...list.children].indexOf(li)); });
  box.querySelector('.find-toggle').addEventListener('click', () => { box.classList.add('is-open'); input.focus(); });
  document.addEventListener('pointerdown', (e) => { if (!box.contains(e.target) && (!panel.hidden || box.classList.contains('is-open'))) close(); });
  document.addEventListener('keydown', (e) => {
    const typing = e.target.closest?.('input, textarea, select, [contenteditable]');
    if ((e.key === '/' && !typing) || (e.key.toLowerCase() === 'k' && (e.metaKey || e.ctrlKey))) {
      e.preventDefault(); box.classList.add('is-open'); input.focus(); input.select();
    }
  });
  return { close };
}
