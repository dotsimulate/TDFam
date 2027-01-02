// The listing form: three steps on one page, a preview of the family's tab and
// node in its own color, a draft kept in this browser, and Send, which opens a
// prefilled GitHub issue. A family page links here with ?family=<slug>, which
// turns the form into an update of that page.
import { glow, parseColor } from './color.js';
import { draw } from './elastic.js';
import { setAccent } from './accent.js';
import { fromStudio, listingIssue, issueLink, parseOps } from './listing-data.js';

const BLANK = '#4d4d4d';
const MESSAGES = {
  built_with: 'The index only lists families built with TDXFam.',
  color: 'Use a hex code like #7fd1ff, or three values like 0.5 0.82 1.',
};

export default function listing(form) {
  const $ = (sel, root = document) => root.querySelector(sel);
  const $$ = (sel, root = form) => [...root.querySelectorAll(sel)];
  const f = form.elements;
  const status = $('[data-form-status]', form), pick = $('#f-color-pick', form);
  const tabs = $$('[role=tab]'), steps = $$('[role=tabpanel]');
  const side = $('[data-preview]'), tab = $('[data-preview-tab]', side), node = $('.node', side);
  const letters = $('svg[data-elastic]', node);
  const show = {
    name: $('[data-preview-name]', side), line: $('[data-preview-line]', side),
    by: $('[data-preview-by]', side), access: $('[data-preview-access]', side), label: $('.node-name', node),
  };

  // ---- what an update starts from
  const known = JSON.parse($('[data-known]').textContent);
  const listed = known.find((k) => k.slug === new URLSearchParams(location.search).get('family'));
  const KEY = `tdxfam-listing:${listed ? listed.slug : 'new'}`;
  if (listed) {
    $('[data-list-title]').textContent = `Update ${listed.title}`;
    $('[data-list-lead]').textContent = 'Change anything below and send it, with any new work. We check every update before your page changes.';
    $('[data-ops-hint]').textContent = 'Leave this empty to keep the operators already on your page.';
    document.title = `Update ${listed.title}, TDXFam`;
  }

  // ---- the fields as one plain object, and back
  const values = () => {
    const out = {};
    for (const el of f) {
      if (!el.name || el.name === 'company') continue;
      if (el.type === 'checkbox' && el.name === 'os') out.os = [...(out.os ? [out.os] : []), ...(el.checked ? [el.value] : [])].join(' and ');
      else if (el.type === 'checkbox' && el.name === 'tags') out.tags = [...(out.tags || []), ...(el.checked ? [el.value] : [])];
      else if (el.type === 'checkbox') out[el.name] = el.checked;
      else if (el.type === 'radio') { if (el.checked) out[el.name] = el.value; else out[el.name] ??= ''; }
      else out[el.name] = el.value.trim();
    }
    return out;
  };
  const fill = (data) => {
    for (const el of f) {
      if (!el.name || !(el.name in data)) continue;
      const v = data[el.name];
      if (el.name === 'os') el.checked = (el.value === 'macOS' ? /mac/i : /windows/i).test(v || '');
      else if (el.name === 'tags') el.checked = Array.isArray(v) && v.includes(el.value);
      else if (el.type === 'checkbox') el.checked = v === true;
      else if (el.type === 'radio') el.checked = el.value === v;
      else el.value = v ?? '';
    }
    const hex = parseColor(f.color.value);
    if (hex) pick.value = hex;
  };
  const fresh = () => (listed ? { ...listed, update: listed.slug } : {});
  // The tab is the family's name unless it has a longer one.
  const nameOf = () => f.family.value.trim() || f.tab.value.trim();

  // ---- the draft: kept as you type, until you start over
  let saved = null;
  try { saved = JSON.parse(localStorage.getItem(KEY)); } catch { /* none */ }
  let pasted = saved?.pasted || ''; // which listing from the Studio the draft started with
  const savedLine = $('[data-saved]', form);
  let timer = 0;
  const keep = () => {
    clearTimeout(timer);
    timer = setTimeout(() => {
      try { localStorage.setItem(KEY, JSON.stringify({ data: values(), step: at, pasted })); savedLine.textContent = 'Saved in this browser.'; } catch { savedLine.textContent = "This browser isn't keeping a draft."; }
    }, 250);
  };
  $('[data-start-over]', form).addEventListener('click', () => {
    try { localStorage.removeItem(KEY); } catch { /* fine */ }
    form.reset();
    fill(fresh());
    showErrors({});
    status.textContent = '';
    pasted = '';
    tell('');
    savedLine.textContent = 'Started over.';
    go(0);
    paint();
  });

  // ---- the preview
  function paint() {
    const hex = parseColor(f.color.value), code = f.tab.value.trim() || 'ABC', name = nameOf();
    tab.textContent = code;
    tab.style.setProperty('--key', hex || BLANK);
    node.classList.toggle('is-empty', !hex);
    node.style.setProperty('--tc', hex || '#6e6f75');
    node.style.setProperty('--c', hex ? glow(hex) : '#9a9ba1');
    side.style.setProperty('--c', hex ? glow(hex) : '#f1f1f2');
    if (letters.dataset.elastic !== code) { letters.dataset.elastic = code; draw(letters); }
    show.label.textContent = name || 'your_family';
    show.name.textContent = name || 'Your family';
    show.line.textContent = f.tagline.value.trim() || 'What it does, in one line.';
    show.by.textContent = f.creator.value.trim() || 'Your name';
    show.access.textContent = $$('[name=access]').find((r) => r.checked)?.value || '';
    // Their color while they're here, not kept for the rest of the visit.
    if (hex) setAccent(glow(hex), null, { keep: false });
  }

  // ---- steps
  let at = 0;
  function go(i, focus = false) {
    at = Math.max(0, Math.min(steps.length - 1, i));
    tabs.forEach((t, n) => { t.setAttribute('aria-selected', n === at); t.tabIndex = n === at ? 0 : -1; });
    steps.forEach((s, n) => { s.hidden = n !== at; });
    if (focus) tabs[at].focus();
    const top = form.getBoundingClientRect().top;
    if (top < 0) form.scrollIntoView({ block: 'start' });
  }
  tabs.forEach((t, i) => t.addEventListener('click', () => { go(i); keep(); }));
  form.querySelector('[role=tablist]').addEventListener('keydown', (e) => {
    const d = { ArrowRight: 1, ArrowLeft: -1 }[e.key];
    if (d) { e.preventDefault(); go(at + d, true); }
  });
  $$('[data-next]').forEach((b) => b.addEventListener('click', () => {
    const errors = check(steps[at]);
    showErrors(errors);
    if (!Object.keys(errors).length) { go(at + 1); keep(); tabs[at].focus(); }
  }));
  $$('[data-back]').forEach((b) => b.addEventListener('click', () => { go(at - 1); keep(); tabs[at].focus(); }));

  // ---- checking
  function check(root) {
    const errors = {};
    for (const el of $$('input, textarea', root)) {
      if (!el.name || el.type === 'radio' || el.type === 'hidden' || el.id === 'f-color-pick') continue;
      if (el.name === 'color' && el.value.trim() && !parseColor(el.value)) { errors.color = MESSAGES.color; continue; }
      if (el.validity.valid) continue;
      if (el.name === 'built_with') errors[el.name] = MESSAGES.built_with;
      else if (el.validity.valueMissing) errors[el.name] = 'This is required.';
      else if (el.type === 'url') errors[el.name] = 'Enter a full link, starting with https://';
      else errors[el.name] = el.validationMessage;
    }
    return errors;
  }
  function showErrors(errors) {
    for (const p of $$('.error')) {
      const name = p.id.slice(2), message = errors[name] || '', el = f[name];
      p.textContent = message;
      p.hidden = !message;
      if (!(el instanceof HTMLElement)) continue;
      if (message) el.setAttribute('aria-invalid', 'true');
      else el.removeAttribute('aria-invalid');
    }
    const first = [...f].find((el) => errors[el.name]);
    if (first) {
      const step = steps.findIndex((s) => s.contains(first));
      if (step !== at) go(step);
      first.focus();
    }
  }
  // A message goes away as soon as what it asks for is there.
  form.addEventListener('input', (e) => {
    const { name } = e.target, p = name && form.querySelector(`#e-${name}`);
    if (!p || p.hidden) return;
    if (name === 'color' ? parseColor(e.target.value) : e.target.validity.valid) {
      p.hidden = true; p.textContent = ''; e.target.removeAttribute('aria-invalid');
    }
  });

  // ---- a listing copied in the Studio: by itself at /get-listed/studio/, by button, or Ctrl+V anywhere
  const studioStatus = $('[data-studio-status]'), studioButton = $('[data-from-studio]');
  /** `asks` makes the button stand out, for when the next step is theirs. */
  const tell = (text, asks = false) => { studioStatus.textContent = text; studioButton.classList.toggle('primary', asks); };
  const stamp = (text) => { let h = 5381; for (const c of text.trim()) h = (h * 33 + c.codePointAt(0)) >>> 0; return h.toString(36); };
  const labelOf = (name) => $(`label[for="f-${name}"]`, form)?.textContent.trim().toLowerCase();
  function take(clipboard) {
    const data = fromStudio(clipboard);
    if (!data) return false;
    if (data.tags) {
      const kinds = $$('[name=tags]').map((el) => el.value), same = (a, b) => a.toLowerCase() === b.toLowerCase();
      const tags = data.tags;
      data.tags = kinds.filter((k) => tags.some((t) => same(t, k)));
      data.tags_other = tags.filter((t) => !kinds.some((k) => same(t, k))).join(', ');
    }
    fill(data);
    showErrors({});
    paint();
    pasted = stamp(clipboard);
    keep();
    go(0);
    const count = parseOps(data.ops).reduce((n, g) => n + g.ops.length, 0);
    const left = Object.keys(check(form)).filter((name) => name !== 'built_with').map(labelOf);
    tell(`Filled in ${data.tab || 'your family'}${count ? ` with ${count} operator${count === 1 ? '' : 's'}` : ''}. `
      + (left.length ? `Still needed: ${left.join(', ')}.` : 'Look it over, then send it from the last step.'));
    const page = !listed && known.find((k) => k.tab === data.tab);
    if (page) {
      // Same tab, so perhaps the same family. Their draft goes along to the update form.
      const update = Object.assign(document.createElement('button'), { type: 'button', className: 'linkish', textContent: `Update ${page.title} instead` });
      update.addEventListener('click', () => {
        try { localStorage.setItem(`tdxfam-listing:${page.slug}`, JSON.stringify({ data: { ...values(), update: page.slug }, step: 0 })); } catch { /* they can paste again there */ }
        location.href = `/get-listed/?family=${page.slug}`;
      });
      studioStatus.append(` ${page.title} is already listed. `, update);
    }
    return true;
  }
  const clipboard = async () => { try { return await navigator.clipboard.readText(); } catch { return null; } };
  const paste = /Mac|iP(hone|ad)/.test(navigator.platform) ? 'Cmd+V' : 'Ctrl+V';
  studioButton.addEventListener('click', async (e) => {
    if (e.ctrlKey || e.metaKey || e.shiftKey) return; // a new tab: the link does the same there
    e.preventDefault();
    const text = await clipboard();
    if (text === null) tell(`Your browser keeps the clipboard to itself. Press ${paste} instead.`);
    else if (!take(text)) tell("That isn't a listing. In the Studio, open Settings, then Website, and press Copy listing.");
  });
  document.addEventListener('paste', (e) => { if (take(e.clipboardData?.getData('text') || '')) e.preventDefault(); });

  /** At /get-listed/studio/ the clipboard fills the form without asking for anything, where the
   *  browser allows that. Until it has, coming back to the page tries again. */
  async function fromClipboard() {
    const state = await navigator.permissions?.query({ name: 'clipboard-read' }).then((p) => p.state, () => '');
    if (state === 'prompt') tell(`Allow the clipboard to fill in the form, or press ${paste}.`);
    const text = await clipboard();
    // Already in this draft, perhaps with changes since. Only the button or Ctrl+V does it over.
    if (text && pasted === stamp(text)) tell('');
    else if (text && take(text)) { /* it said so */ }
    else {
      if (text === null) tell(`Press ${paste} to fill in the form.`, true);
      else tell('No listing on your clipboard yet. In the Studio, press Copy listing, then come back here.');
      window.addEventListener('focus', fromClipboard, { once: true });
    }
  }

  // ---- color: the swatch and the text agree
  pick.addEventListener('input', () => { f.color.value = pick.value; f.color.dispatchEvent(new Event('input', { bubbles: true })); });
  f.color.addEventListener('input', () => { const hex = parseColor(f.color.value); if (hex) pick.value = hex; });
  f.color.addEventListener('change', () => { const hex = parseColor(f.color.value); if (hex && f.color.value !== hex) { f.color.value = hex; keep(); } });
  form.addEventListener('input', () => { paint(); keep(); });
  form.addEventListener('change', keep);

  // ---- send: a prefilled issue on GitHub
  form.addEventListener('submit', async (e) => {
    e.preventDefault();
    status.textContent = '';
    const errors = check(form);
    showErrors(errors);
    if (Object.keys(errors).length) return;
    const data = { ...values(), family: nameOf(), color: parseColor(f.color.value) };
    const issue = listingIssue(data);
    const { href, whole } = issueLink(form.dataset.issues, issue);
    if (!whole) {
      try { await navigator.clipboard.writeText(issue.body); } catch { /* shown below */ }
    }
    window.open(href, '_blank', 'noopener');
    const p = document.createElement('p');
    p.textContent = whole
      ? 'GitHub opened in a new tab with your listing filled in. Press Submit new issue there to send it. Your draft stays here until you start over.'
      : 'Your listing is long, so it went to your clipboard: paste it into the issue that opened in a new tab, then submit it there.';
    const again = Object.assign(document.createElement('a'), { href, target: '_blank', rel: 'noopener', textContent: 'Open the issue again' });
    status.replaceChildren(p, again);
  });

  // ---- start
  fill(fresh());
  if (saved?.data) fill(saved.data);
  if (listed) f.update.value = listed.slug;
  go(saved?.step || 0);
  paint();
  if (form.dataset.listing === 'studio' && !listed) fromClipboard();
}
