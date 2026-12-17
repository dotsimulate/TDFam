// Tabs, the OP Create drawing, the family filter, YouTube on click, the proposal form.
const $$ = (sel, root = document) => [...root.querySelectorAll(sel)];

// Every typed word must start a word in the text: "ndi" finds NDI, not "blending".
const matcher = (query) => {
  const words = query.trim().split(/\s+/).filter(Boolean)
    .map((w) => new RegExp(`(^|[^\\p{L}\\p{N}])${w.replace(/[.*+?^${}()|[\]\\]/g, '\\$&')}`, 'iu'));
  return (text) => words.every((re) => re.test(text));
};

function wireTabs(root, onChange) {
  const tabs = $$('[role=tab]', root);
  const select = (tab, focus) => {
    for (const t of tabs) {
      const on = t === tab;
      t.setAttribute('aria-selected', on);
      t.tabIndex = on ? 0 : -1;
      document.getElementById(t.getAttribute('aria-controls')).hidden = !on;
    }
    if (focus) tab.focus();
    onChange?.();
  };
  tabs.forEach((tab, i) => {
    tab.addEventListener('click', () => select(tab));
    tab.addEventListener('keydown', (e) => {
      const to = { ArrowRight: i + 1, ArrowLeft: i - 1, Home: 0, End: tabs.length - 1 }[e.key];
      if (to === undefined) return;
      e.preventDefault();
      select(tabs[(to + tabs.length) % tabs.length], true);
    });
  });
  return { tabs, select };
}
$$('[data-tabs]').forEach((root) => wireTabs(root));

$$('[data-opmenu]').forEach((root) => {
  const help = root.querySelector('[data-opmenu-help]'), idle = help.textContent;
  const search = root.querySelector('[data-opmenu-search]');
  const { tabs, select } = wireTabs(root, () => { help.textContent = idle; });
  const filter = () => {
    const q = search.value.trim(), matches = matcher(q);
    const hits = tabs.map((tab) => {
      const panel = document.getElementById(tab.getAttribute('aria-controls'));
      let n = 0;
      for (const group of $$('.opmenu-group', panel)) {
        let inGroup = 0;
        for (const op of $$('[data-op]', group)) {
          const hit = matches(`${op.textContent} ${op.dataset.summary}`);
          op.parentElement.hidden = !hit;
          if (hit) inGroup += 1;
        }
        group.hidden = !inGroup;
        n += inGroup;
      }
      tab.classList.toggle('no-hits', !n);
      return n;
    });
    const current = tabs.findIndex((t) => t.getAttribute('aria-selected') === 'true');
    const first = hits.findIndex(Boolean);
    if (q && !hits[current] && first >= 0) select(tabs[first]);
    help.textContent = first < 0 ? 'No operator matches that.' : idle;
  };
  search.addEventListener('input', filter);
  const describe = (e) => {
    const op = e.target.closest('[data-op]');
    if (op) help.textContent = op.dataset.summary;
  };
  for (const type of ['pointerover', 'focusin', 'click']) root.addEventListener(type, describe);
});

$$('[data-family-filter]').forEach((form) => {
  const rows = $$('[data-family]'), count = form.querySelector('[data-filter-count]');
  const empty = document.querySelector('[data-filter-empty]');
  const apply = () => {
    const matches = matcher(form.elements.q.value), tag = form.elements.tag.value;
    let n = 0;
    for (const row of rows) {
      const hit = matches(row.dataset.search) && (!tag || row.dataset.tags.split('|').includes(tag));
      row.hidden = !hit;
      if (hit) n += 1;
    }
    count.textContent = n === 1 ? '1 family' : `${n} families`;
    empty.hidden = n > 0;
  };
  form.addEventListener('input', apply);
  form.addEventListener('submit', (e) => { e.preventDefault(); apply(); });
  empty.querySelector('[data-filter-reset]').addEventListener('click', () => {
    form.reset();
    apply();
    form.elements.q.focus();
  });
});

$$('[data-youtube]').forEach((link) => link.addEventListener('click', (e) => {
  if (e.metaKey || e.ctrlKey || e.shiftKey) return;
  e.preventDefault();
  const frame = document.createElement('iframe');
  frame.src = `https://www.youtube-nocookie.com/embed/${link.dataset.youtube}?autoplay=1`;
  frame.title = link.querySelector('.yt-label').textContent;
  frame.allow = 'autoplay; encrypted-media; picture-in-picture; fullscreen';
  frame.referrerPolicy = 'strict-origin-when-cross-origin';
  link.replaceWith(frame);
  frame.focus();
}));

$$('[data-propose]').forEach((form) => {
  const status = form.querySelector('[data-form-status]'), button = form.querySelector('[type=submit]');
  const showErrors = (errors) => {
    for (const p of $$('.error', form)) {
      const name = p.id.slice(2), message = errors[name] || '';
      p.textContent = message;
      p.hidden = !message;
      const el = form.elements[name];
      if (message) el?.setAttribute('aria-invalid', 'true');
      else el?.removeAttribute('aria-invalid');
    }
    [...form.elements].find((el) => errors[el.name])?.focus();
  };
  const localErrors = () => {
    const errors = {};
    for (const el of form.elements) {
      if (!el.name || el.validity.valid) continue;
      if (el.name === 'built_with') errors[el.name] = 'The index only lists families built with TDXFam.';
      else if (el.validity.valueMissing) errors[el.name] = 'This is required.';
      else if (el.type === 'email') errors[el.name] = 'Enter a valid email address.';
      else if (el.type === 'url') errors[el.name] = 'Enter a full link, starting with https://';
      else errors[el.name] = el.validationMessage;
    }
    return errors;
  };
  // Sending failed: offer a way on that keeps what was typed.
  const offerFallback = (data) => {
    const lines = Object.entries(data)
      .filter(([k, v]) => v && !['email', 'company', 'built_with'].includes(k))
      .map(([k, v]) => `**${k}**: ${v}`);
    const query = new URLSearchParams({ title: `Family proposal: ${data.family}`, body: lines.join('\n\n') });
    const p = document.createElement('p');
    p.textContent = "Your proposal wasn't sent. What you typed is still here. Try again, or open it as a public GitHub issue, which leaves out your email.";
    const a = Object.assign(document.createElement('a'), {
      href: `${form.dataset.issues}?${query}`, className: 'button', textContent: 'Open as a GitHub issue', rel: 'noopener', target: '_blank',
    });
    status.replaceChildren(p, a);
  };
  form.addEventListener('submit', async (e) => {
    e.preventDefault();
    status.textContent = '';
    const errors = localErrors();
    showErrors(errors);
    if (Object.keys(errors).length) return;
    const data = { ...Object.fromEntries(new FormData(form)), built_with: form.elements.built_with.checked };
    button.disabled = true;
    status.textContent = 'Sending…';
    try {
      const res = await fetch(form.dataset.endpoint, {
        method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify(data),
      });
      const out = await res.json().catch(() => ({}));
      if (res.ok && out.ok) {
        form.reset();
        status.textContent = "Thanks, your proposal is in. We'll write back by email.";
      } else if (out.errors) {
        status.textContent = '';
        showErrors(out.errors);
      } else offerFallback(data);
    } catch {
      offerFallback(data);
    }
    button.disabled = false;
  });
});
