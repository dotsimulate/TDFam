// The OP Create dialog on the front page: one tab per family, each operator
// linking to its place on the family's page.
import { wordmark } from './elastic.js';
import { isCalm } from './spring.js';
import { setAccent, storedAccent } from './accent.js';

const element = (tag, text, cls) => {
  const el = document.createElement(tag);
  if (text) el.textContent = text;
  if (cls) el.className = cls;
  return el;
};

const compact = (s) => s.toLowerCase().replace(/[\s_\-/]+/g, '');

export default function opCreate(root) {
  const box = root.querySelector('.op-create');
  const { tabs } = JSON.parse(root.querySelector('script').textContent);
  const find = (s) => box.querySelector(s);
  const field = find('input'), panel = find('.op-results'), owner = find('[data-owner]');
  const strip = find('.op-tabs'), buttons = [...strip.children];
  const title = find('[data-title]'), summary = find('[data-summary]'), symbol = find('.op-symbol');
  const status = find('[role=status]');
  let at = -1, matches, links = [], active = null, pointed = null;

  for (const tab of tabs) {
    tab.count = 0;
    for (const group of tab.groups) for (const op of group.ops) {
      op.key = compact(op.label);
      op.url = `/families/${tab.slug}/#${op.id}`;
      tab.count += 1;
    }
  }

  function describe(link) {
    const tab = tabs[at];
    if (link) {
      title.textContent = `${link.textContent} ${tab.tab}`;
      summary.textContent = link.dataset.summary || `Part of ${tab.name} by ${tab.creator}.`;
    } else {
      title.textContent = `${tab.name} by ${tab.creator}`;
      summary.textContent = tab.tagline;
    }
  }

  function pick(link) {
    if (active) { active.tabIndex = -1; active.classList.remove('is-match'); }
    active = link;
    if (link) { link.tabIndex = 0; link.classList.toggle('is-match', !!field.value.trim()); }
    describe(link);
  }

  function display(index) {
    const tab = tabs[index], groups = matches[index], query = compact(field.value);
    const changed = at !== index;
    at = index;
    buttons.forEach((btn, i) => {
      btn.tabIndex = i === at ? 0 : -1;
      btn.setAttribute('aria-selected', i === at);
      btn.classList.toggle('is-muted', !!query && !matches[i].length);
    });
    box.style.setProperty('--key', tab.color);
    panel.setAttribute('aria-labelledby', buttons[at].id);
    if (changed) {
      symbol.replaceChildren(wordmark(tab.tab, 92, 30));
      symbol.style.color = tab.glow || '';
      const family = element('a', `View ${tab.name}`);
      family.href = `/families/${tab.slug}/`;
      owner.replaceChildren(`${tab.name} by ${tab.creator} · `, family);
    }
    links = [];
    pointed = null;
    if (groups.length) {
      const grid = element('div', '', 'op-columns');
      for (const g of groups) {
        if (g.name) grid.append(element('h3', g.name));
        for (const op of g.ops) {
          const link = element('a', op.label);
          link.href = op.url;
          link.tabIndex = -1;
          if (op.summary) link.dataset.summary = op.summary;
          grid.append(link);
          links.push(link);
        }
      }
      panel.replaceChildren(grid);
      if (changed && !isCalm()) grid.animate([{ opacity: 0.5 }, { opacity: 1 }], { duration: 140 });
    } else if (query && matches.every((m) => !m.length)) {
      panel.replaceChildren(element('p', 'No matching operators. Try a shorter name.', 'op-empty'));
    } else if (query && tab.count) {
      panel.replaceChildren(element('p', `No matches in ${tab.tab}. Try a highlighted tab.`, 'op-empty'));
    } else {
      const note = element('p', tab.note || '', 'op-empty');
      const more = element('a', `See ${tab.name}`);
      more.href = `/families/${tab.slug}/`;
      note.append(' ', more);
      panel.replaceChildren(note);
    }
    panel.scrollTop = 0;
    status.textContent = `${links.length} ${links.length === 1 ? 'operator' : 'operators'} in ${tab.tab}`;
    pick(links.find((l) => compact(l.textContent) === query) || links[0] || null);
    if (!query) describe(null);
  }

  function search(index) {
    const q = compact(field.value);
    matches = tabs.map((tab) => (q ? tab.groups.map((g) => ({
      name: g.name, ops: g.ops.filter((op) => op.key.includes(q) || op.key + compact(tab.tab) === q),
    })).filter((g) => g.ops.length) : tab.groups));
    const first = matches.findIndex((groups) => groups.length);
    display(!q || matches[index].length || first < 0 ? index : first);
  }

  // Picking a tab hands its color to the rest of the site, for the rest of the visit.
  const switchTo = (i, focus = true) => {
    display((i + tabs.length) % tabs.length);
    setAccent(tabs[at].glow, tabs[at].slug);
    if (focus) buttons[at].focus();
  };

  // As many tabs to a row as fit, then the rows evened out so none is left on its own.
  const even = () => {
    const css = getComputedStyle(strip);
    const room = strip.clientWidth - parseFloat(css.paddingLeft) - parseFloat(css.paddingRight);
    const fit = Math.max(1, Math.floor((room + 1) / (Number(css.getPropertyValue('--tab-min')) + 1)));
    strip.style.setProperty('--cols', Math.ceil(tabs.length / Math.ceil(tabs.length / fit)));
  };
  new ResizeObserver(even).observe(strip);

  buttons.forEach((btn, i) => { btn.onclick = () => switchTo(i, false); });
  field.oninput = () => search(at);
  panel.onpointermove = (e) => {
    if (e.pointerType === 'touch') return;
    const link = e.target.closest('a');
    if (link === pointed || !links.includes(link)) return;
    pointed?.classList.remove('is-pointed');
    pointed = link;
    link?.classList.add('is-pointed');
    describe(link);
  };
  panel.onpointerleave = () => {
    pointed?.classList.remove('is-pointed');
    pointed = null;
    describe(panel.contains(document.activeElement) || field.value ? active : null);
  };
  panel.addEventListener('focusin', (e) => { if (links.includes(e.target)) pick(e.target); });
  box.addEventListener('keydown', (e) => {
    if (e.isComposing || e.altKey || e.ctrlKey || e.metaKey) return;
    const key = e.key, onTab = e.target.parentElement === strip;
    if (key === 'Escape' && field.value) {
      e.preventDefault();
      field.value = '';
      search(at);
      field.focus();
    } else if (e.target === field && key === 'Enter') {
      e.preventDefault();
      active?.click();
    } else if (onTab && (key === 'Home' || key === 'End')) {
      e.preventDefault();
      switchTo(key === 'Home' ? 0 : tabs.length - 1);
    } else if ((onTab || (e.target === field && !field.value)) && (key === 'ArrowLeft' || key === 'ArrowRight')) {
      e.preventDefault();
      switchTo(at + (key === 'ArrowLeft' ? -1 : 1));
    } else if (links.length && (key === 'ArrowDown' || key === 'ArrowUp') && (onTab || e.target === field || panel.contains(e.target))) {
      e.preventDefault();
      const down = key === 'ArrowDown';
      const i = links.includes(e.target) ? links.indexOf(e.target) + (down ? 1 : -1) : down ? 0 : -1;
      links[(i + links.length) % links.length].focus();
    } else if (links.includes(e.target) && (key === 'ArrowLeft' || key === 'ArrowRight')) {
      // Across the columns, to the nearest operator on that side.
      e.preventDefault();
      const sign = key === 'ArrowLeft' ? -1 : 1, x = e.target.offsetLeft, y = e.target.offsetTop;
      let best = null, distance = Infinity;
      for (const l of links) {
        const dx = sign * (l.offsetLeft - x);
        const d = dx + Math.abs(l.offsetTop - y);
        if (dx > 0 && d < distance) { best = l; distance = d; }
      }
      if (best) best.focus();
    } else if (e.target !== field && key.length === 1 && key !== ' ' && !e.target.matches('a[href^="/docs/"]')) {
      e.preventDefault();
      field.focus();
      field.value += key;
      search(at);
    }
  });

  // Opens on the tab whose color the site is wearing, or else on a family with
  // operators to show, a different one most visits.
  const listed = tabs.map((t, i) => (t.count ? i : -1)).filter((i) => i >= 0);
  const worn = storedAccent()?.id, kept = tabs.findIndex((t) => worn && t.slug === worn);
  const start = kept >= 0 ? kept : listed.length ? listed[Math.floor(Math.random() * listed.length)] : 0;
  matches = tabs.map((t) => t.groups);
  display(start);
  setAccent(tabs[start].glow, tabs[start].slug);
  root.classList.add('is-ready');
  return null;
}
