// Every page of the site. Structure and copy only; looks live in static/site.css.
import { wordPath } from '../static/js/glyphs.js';
import { vivid } from '../static/js/color.js';

const esc = (s) => String(s ?? '').replace(/[&<>"]/g, (c) => ({ '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;' }[c]));
// Anything off the site opens in a new tab.
const ext = (url, label, cls = '') => `<a${cls ? ` class="${cls}"` : ''} href="${esc(url)}" target="_blank" rel="noopener">${label}</a>`;
const each = (list, fn) => list.map(fn).join('');
const opId = (o) => `op-${o.label.toLowerCase().replace(/[^\p{L}\p{N}]+/gu, '-').replace(/^-|-$/g, '')}`;
const sentence = (s) => (s ? `${s[0].toUpperCase()}${s.slice(1)}${/[.!?]$/.test(s) ? '' : '.'}` : '');
const NUMBERS = ['No', 'One', 'Two', 'Three', 'Four', 'Five', 'Six', 'Seven', 'Eight', 'Nine', 'Ten', 'Eleven', 'Twelve'];
const number = (n) => NUMBERS[n] || String(n);
const opCount = (f) => f.op_count_note || (f.count ? `${f.count} operators` : '');
// Tags are written as they read in a sentence ("audio"); as a button they start with a capital.
const tagLabel = (t) => `${t[0].toUpperCase()}${t.slice(1)}`;
/** A tag is a category once two families share it. The finder covers the rest. */
function categories(families) {
  const every = families.flatMap((f) => f.tags);
  return [...new Set(every.filter((t, i) => every.indexOf(t) !== i))].sort((a, b) => a.localeCompare(b, 'en', { sensitivity: 'base' }));
}
const ARROW = '<svg class="arrow" width="18" height="18" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" aria-hidden="true"><path d="M3 12h17m-7-7 7 7-7 7"/></svg>';

/**
 * A name in the elastic lettering. stretch: it fills whatever box it is given,
 * and the browser redraws it there so the corners stay true (js/elastic.js).
 */
function letters(text, w, h, { weight = 0.2, stretch = false, cls = 'letters' } = {}) {
  const { d, s } = wordPath(text, w, h, { weight });
  const size = stretch ? ` data-elastic="${esc(text)}" data-weight="${weight}" preserveAspectRatio="none"` : ` width="${w}" height="${h}"`;
  return `<svg class="${cls}" viewBox="0 0 ${w} ${h}"${size} aria-hidden="true" focusable="false"><path d="${d}" fill="none" stroke="currentColor" stroke-width="${s}" pathLength="1"${stretch ? ' vector-effect="non-scaling-stroke"' : ''}/></svg>`;
}

/** Everything the first screen needs, asked for at once instead of one import at a time. */
const MODULES = ['/site.js', ...['finder', 'match', 'elastic', 'glyphs', 'page', 'spring'].map((m) => `/js/${m}.js`)];

// Only local media goes in a node's viewer. Remote players stay in the gallery.
const cover = (f) => f.media.find((m) => m.type === 'image' || m.type === 'video');
const still = (f) => {
  const film = cover(f);
  return film && `/families/${f.slug}/${encodeURIComponent(film.type === 'video' ? film.poster : film.src)}`;
};

// ---- the node: how a family shows up in a network, and on this site

// Families that haven't told us their color get a quiet frame.
const NEUTRAL_EDGE = '#6e6f75';

const FLAGS = `<span class="node-flags" aria-hidden="true">${each([
  '<circle cx="6" cy="6" r="3.6"/><circle cx="6" cy="6" r="1.2" fill="currentColor" stroke="none"/>',
  '<path d="M2.5 9.5 5 4.5l2 3.2L9.5 2.5"/>',
  '<path d="M3.2 3.2l5.6 5.6M8.8 3.2 3.2 8.8"/>',
  '<rect x="3" y="5.6" width="6" height="4.4" rx=".8"/><path d="M4.4 5.6V4.3a1.6 1.6 0 0 1 3.2 0v1.3"/>',
], (p) => `<svg viewBox="0 0 12 12" fill="none" stroke="currentColor" stroke-width="1.3">${p}</svg>`)}</span>`;

/**
 * A family as a COMP in a network: its tab color around the viewer, its letters
 * (or its own picture) inside, its name underneath.
 */
function node(f, { tag = 'div', href = '', name = f.name, code = f.tab, empty = false } = {}) {
  const pic = !empty && still(f);
  const view = pic ? `<img src="${pic}" alt="" loading="lazy" decoding="async">` : letters(code, 160, 70, { weight: 0.2, stretch: true, cls: 'node-letters' });
  const inner = `<span class="node-top"></span><span class="node-body">${FLAGS}<span class="node-view${pic ? ' has-still' : ''}">${view}</span><span class="node-outs" aria-hidden="true"><i></i><i></i></span></span><span class="node-bar"><span class="node-name">${esc(name)}</span><span class="node-plus" aria-hidden="true"></span></span>`;
  const el = href ? 'a' : tag;
  return `<${el} class="node${empty ? ' is-empty' : ''}"${href ? ` href="${href}"` : ''} style="--c:${f.glow};--tc:${f.tabColor || NEUTRAL_EDGE}"${pic ? ` data-still="${pic}"` : ''}>${inner}</${el}>`;
}

function card(f) {
  return `<li class="card" data-slug="${f.slug}" style="--c:${f.glow}"><a href="/families/${f.slug}/">
  ${node(f, { tag: 'span' })}
  <span class="card-line"><strong>${esc(f.name)}</strong>${f.draft ? ' <span class="draft">Draft</span>' : ''} ${esc(f.tagline)}</span>
  <span class="card-by">${esc(f.creator.name)}<span>${esc([opCount(f), f.access.label].filter(Boolean).join(' · '))}</span></span>
</a></li>`;
}

const YOURS = { slug: 'yours', name: 'your_family', tab: '+', glow: '#8d8d8d', tabColor: '#4a4a4a', media: [] };
const yoursCard = () => `<li class="card card-yours"><a href="/get-listed/">
  ${node(YOURS, { tag: 'span', empty: true })}
  <span class="card-line"><strong>Yours</strong> Built a family with TDXFam? List it here.</span>
</a></li>`;

// ---- the frame every page shares

const MENU = [['/families/', 'Families'], ['/build/', 'Build'], ['/docs/', 'Docs'], ['/get-listed/', 'Get listed']];

/**
 * The accent, set before first paint. A page that belongs to a family wears its
 * colour; anywhere else keeps the one from earlier in the visit, or picks a
 * family that has operators to show. js/accent.js changes it after that.
 */
function accentScript(families = [], own) {
  const pool = families.filter((f) => f.tabColor && vivid(f.glow) && f.groups.some((g) => g.ops.length)).map((f) => ({ c: f.glow, id: f.slug }));
  const js = `(function(d,k,p,o){var a;try{a=JSON.parse(sessionStorage.getItem(k))}catch(e){}if(o)a=o;else if(!a||!/^#[0-9a-f]{6}$/i.test(a.c))a=p[Math.floor(Math.random()*p.length)];if(!a)return;d.style.setProperty('--a',a.c);try{sessionStorage.setItem(k,JSON.stringify(a))}catch(e){}})(document.documentElement,'tdxfam-accent',${JSON.stringify(pool)},${own ? JSON.stringify(own) : 'null'})`;
  return `<script>${js.replace(/</g, '\\u003c')}</script>`;
}

function layout({ site, families, title, description, url, page, body, accent, unlisted = false }) {
  const full = url === '/' ? `${site.name}: ${site.tagline}` : `${title}, ${site.name}`;
  return `<!doctype html>
<html lang="en">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
${accentScript(families, accent)}
<title>${esc(full)}</title>
<meta name="description" content="${esc(description || site.description)}">
<meta property="og:title" content="${esc(full)}">
<meta property="og:description" content="${esc(description || site.description)}">
<meta property="og:type" content="website">${site.url ? `\n<meta property="og:image" content="${esc(site.url)}/share.jpg">\n<meta name="twitter:card" content="summary_large_image">` : ''}
<meta name="theme-color" content="#111214">${unlisted ? '\n<meta name="robots" content="noindex">' : ''}
<link rel="icon" href="/favicon.svg" type="image/svg+xml">
<link rel="preload" href="/fonts/familjen-grotesk-latin.woff2" as="font" type="font/woff2" crossorigin>
<link rel="stylesheet" href="/site.css">
${each(MODULES, (m) => `<link rel="modulepreload" href="${m}">`)}
<script type="module" src="/site.js"></script>
</head>
<body data-page="${page}">
<a class="skip" href="#main">Skip to content</a>
<header class="bar"><div class="bar-in">
  <a class="mark" href="/" aria-label="${site.name}, home">${letters('TDXFAM', 132, 19, { weight: 0.21 })}</a>
  <div class="find" role="search" data-find>
    <button class="find-toggle" type="button" aria-label="Find an operator"><svg viewBox="0 0 20 20" width="20" height="20" aria-hidden="true"><path d="M8.5 14a5.5 5.5 0 1 0 0-11 5.5 5.5 0 0 0 0 11ZM12.6 12.6 17.5 17.5" fill="none" stroke="currentColor" stroke-width="2"/></svg></button>
    <input class="find-input" type="search" role="combobox" aria-label="Find an operator, a family or a guide" aria-expanded="false" aria-controls="find-list" aria-autocomplete="list" placeholder="Find an operator" autocomplete="off" spellcheck="false">
    <kbd class="find-key" aria-hidden="true">/</kbd>
    <div class="find-panel" hidden><ul id="find-list" role="listbox" aria-label="Results"></ul><p class="find-none" role="status"></p></div>
  </div>
  <nav class="menu" aria-label="Main">${each(MENU, ([href, label]) => `<a href="${href}"${url.startsWith(href) ? ' aria-current="page"' : ''}>${label}</a>`)}${ext(site.repo, 'GitHub<span aria-hidden="true"> ↗</span>', 'menu-out')}</nav>
</div></header>
<main id="main" tabindex="-1">${body}</main>
<footer class="foot"><div class="foot-in">
  <p>${site.name} is free and open source under Apache-2.0, by ${ext('https://dotsimulate.com', 'Lyell Hintz / dotsimulate')} and ${ext('https://www.functionstore.xyz/link-in-bio', 'Dan Molnar / function.str')}. It was called TDFam up to version 1.0.1.</p>
  <p>Families belong to their authors. TouchDesigner is a product of Derivative Inc., who are not affiliated with ${site.name}.</p>
  <nav class="foot-links" aria-label="More">${ext(site.repo, 'GitHub')} <a href="/get-listed/">List your family</a> <a href="/docs/">Docs</a></nav>
</div></footer>
</body>
</html>
`;
}

// ---- pieces

function mediaItem(f, item) {
  const base = `/families/${f.slug}/`;
  const caption = item.caption ? `<figcaption>${esc(item.caption)}</figcaption>` : '';
  if (item.type === 'video') return `<figure class="media"><video src="${base}${encodeURIComponent(item.src)}" poster="${base}${encodeURIComponent(item.poster)}" muted loop playsinline controls preload="none" aria-label="${esc(item.alt)}"></video>${caption}</figure>`;
  // A plain link until clicked: nothing is loaded from YouTube before that.
  if (item.type === 'youtube') return `<figure class="media media-youtube"><a class="yt" href="https://www.youtube.com/watch?v=${esc(item.id)}" data-youtube="${esc(item.id)}" target="_blank" rel="noopener">${letters(item.caption || 'PLAY', 640, 360, { weight: 0.16, stretch: true })}<span class="yt-label">Play ${esc(item.caption || item.alt)}</span><span class="yt-note">Loads from YouTube when you press it</span></a></figure>`;
  return `<figure class="media"><a class="shot" href="${base}${encodeURIComponent(item.src)}" data-shot data-caption="${esc(item.caption || item.alt)}"><img src="${base}${encodeURIComponent(item.src)}" alt="${esc(item.alt)}" loading="lazy"></a>${caption}</figure>`;
}

function row(f) {
  return `<li class="row" data-row data-slug="${f.slug}" data-tags="${esc(f.tags.join('|').toLowerCase())}">
  <a href="/families/${f.slug}/">
    ${node(f, { tag: 'span', name: f.tab })}
    <span class="row-text"><strong>${esc(f.name)}</strong>${f.draft ? ' <span class="draft">Draft</span>' : ''}<span class="row-line">${esc(f.tagline)}</span></span>
    <span class="row-facts"><span>${esc(f.creator.name)}</span>${opCount(f) ? `<span>${esc(opCount(f))}</span>` : ''}<span>${esc(f.access.label)}</span></span>
    ${ARROW}
  </a>
</li>`;
}

// ---- OP Create, drawn like the one in TouchDesigner, holding only the families

function opCreate({ families }) {
  const tabs = families.map((f) => {
    const groups = f.groups.filter((g) => g.ops.length).map((g) => ({
      name: g.name, ops: g.ops.map((o) => ({ label: o.label, summary: o.summary, id: opId(o) })),
    }));
    return {
      tab: f.tab, color: f.tabColor || '#4d4d4d', glow: f.glow, slug: f.slug, name: f.name, creator: f.creator.name, tagline: f.tagline, groups,
      note: groups.length ? '' : `${f.name} by ${f.creator.name}${opCount(f) ? ` has ${opCount(f)}` : ''}. Its operators aren't listed on this site yet.`,
    };
  });
  if (!tabs.length) return '';
  return `<div class="net" data-create>
  <div class="op-create" role="group" aria-labelledby="create-title">
    <div class="op-title">
      <h2 id="create-title">OP Create Dialog</h2>
      <a href="/docs/install-a-family/" aria-label="How to install a family" title="How to install a family">?</a>
    </div>
    <div class="op-tools">
      <input type="search" placeholder="Search" aria-label="Search operators" autocomplete="off" spellcheck="false" enterkeyhint="search">
      <span data-owner></span>
    </div>
    <div role="tablist" aria-label="Operator families" class="op-tabs">
      ${each(tabs, (t, i) => `<button type="button" id="create-tab-${i}" role="tab" aria-controls="create-ops" aria-selected="false" tabindex="-1" style="--key:${t.color}">${esc(t.tab)}</button>`)}
    </div>
    <div class="op-results" role="tabpanel" id="create-ops" tabindex="-1"></div>
    <div class="op-help">
      <div class="op-symbol" aria-hidden="true"></div>
      <div><p data-title></p><p data-summary></p></div>
    </div>
    <span role="status" class="hide"></span>
  </div>
  <noscript><p class="fine">The dialog above needs JavaScript. The <a href="/families/">list of families</a> has every listed operator.</p></noscript>
  <script type="application/json">${JSON.stringify({ tabs }).replace(/</g, '\\u003c')}</script>
</div>`;
}

/** The Studio, on the home page and at the top of Build. */
const STUDIO = '<a class="button primary" href="/download/studio">Download the Studio</a>';
const studioPicture = '<img class="studio-pic" src="/studio.webp" width="1760" height="1466" loading="lazy" decoding="async" alt="TDXFam Studio arranging a family: a preview of its tab in the OP Create dialog, and below it the groups with their operators">';
const studioSteps = `<ol class="steps steps-wide">
    <li><b>Drop in <code>TDXFam_studio.tox</code></b><span>Press <code>Open</code> on it.</span></li>
    <li><b>Name your family</b><span>Pick a color, and whether its operators are files or embedded. The Studio makes it and installs it.</span></li>
    <li><b>Add your operators</b><span>Select a COMP and press Add operator. It keeps its values and gets a manifest.</span></li>
    <li><b>Release it</b><span>The Studio checks the family and packs the .tox you send out.</span></li>
  </ol>`;

// ---- pages

export function home(ctx) {
  const { site, families } = ctx;
  return layout({ ...ctx, url: '/', title: site.name, page: 'home', body: `
<section class="hero wrap" aria-labelledby="hero-title">
  <div class="hero-words">
    <h1 id="hero-title">Operator <span class="tint">families</span> for TouchDesigner.</h1>
    <div class="hero-side">
      <p>A family is a set of custom operators with its own tab in the OP Create dialog. Find one to use, or build your own with ${site.name}.</p>
      <p class="actions"><a class="button primary" href="/families/">Browse families</a> <a class="button" href="/build/">Build your own</a></p>
    </div>
  </div>
  ${opCreate(ctx)}
</section>

<section class="fams wrap" aria-labelledby="fams-title">
  <div class="head">
    <div class="say"><h2 id="fams-title">${number(families.length)} ${families.length === 1 ? 'family' : 'families'} by the community.</h2> <p>Open one to see what is inside, what it needs and where to get it.</p></div>
    <a class="more" href="/families/">All families ${ARROW}</a>
  </div>
  <ul class="cards">${each(families, card)}${yoursCard()}</ul>
</section>

<section class="use wrap" aria-labelledby="use-title">
  <div class="say"><h2 id="use-title">Using a family.</h2></div>
  <dl class="four">
    <div><dt>Install it</dt><dd>Drag the family's component into your project, and its tab appears.<a class="more" href="/docs/install-a-family/">Install a family ${ARROW}</a></dd></div>
    <div><dt>Mix several</dt><dd>Families from different authors work in the same project and share one registry.</dd></div>
    <div><dt>Update in place</dt><dd>Move placed operators to a new version and keep your values and wires.<a class="more" href="/docs/stubs-and-updates/#update-placed-operators">Update operators ${ARROW}</a></dd></div>
    <div><dt>Share the project</dt><dd>Turn operators into stubs before you send a file, so paid or private ones stay with you.<a class="more" href="/docs/stubs-and-updates/#share-a-project-with-stubs">Use stubs ${ARROW}</a></dd></div>
  </dl>
</section>

<section class="make wrap" aria-labelledby="make-title"><div class="make-in">
  <div class="make-words">
    <div class="say"><h2 id="make-title">Make a family in the Studio.</h2></div>
    <p>Have .tox files you keep reusing? That is most of a family already. ${site.name} Studio runs inside TouchDesigner and does the rest: it makes the family, writes the manifests, shows your tab while you arrange it, and packs the release.</p>
    <p>It is free and open source, and your operators keep whatever license you choose.</p>
    <p class="actions">${STUDIO} <a class="button" href="/build/">See how it works</a></p>
  </div>
  ${studioPicture}
</div></section>

<section class="ask wrap" aria-labelledby="ask-title">
  <div class="say"><h2 id="ask-title">Made a family?</h2> <p>Get it listed here, with its own page, its tab in the dialog above and links to your site, docs and Patreon.</p></div>
  <p class="actions"><a class="button primary" href="/get-listed/">List your family</a></p>
</section>` });
}

export function familyIndex(ctx) {
  const { site, families } = ctx;
  const tags = categories(families);
  return layout({ ...ctx, url: '/families/', title: 'Families', description: 'Operator families for TouchDesigner built with TDXFam.', page: 'families',
    body: `
<header class="page-head wrap">
  <h1>Families</h1>
  <p class="lead">Operator families built with ${site.name}. Each page shows what is inside, what it needs and where to get it.</p>
</header>
<form class="sift wrap" data-sift>
  <fieldset class="sift-tags"><legend class="hide">Category</legend>${each(['', ...tags], (t) => `<label><input type="radio" name="tag" value="${esc(t.toLowerCase())}"${t ? '' : ' checked'}><span>${esc(t ? tagLabel(t) : 'All')}</span></label>`)}</fieldset>
  <p class="sift-count" data-sift-count role="status">${families.length} families</p>
</form>
<ul class="rows wrap">${each(families, row)}</ul>
<p class="callout wrap">Not listed? <a href="/get-listed/">List your family</a>.</p>` });
}

export function familyPage(ctx, f) {
  const { families } = ctx;
  const next = families[(families.indexOf(f) + 1) % families.length];
  const links = [['website', 'Website'], ['patreon', 'Patreon'], ['store', 'Shop'], ['docs', 'Documentation'], ['source', 'Source code'], ['video', 'Video']].filter(([k]) => f.links[k]);
  const own = cover(f);
  const noOps = f.groups.every((g) => !g.ops.length);
  const total = f.groups.reduce((n, g) => n + g.ops.length, 0);
  const bare = f.groups.every((g) => g.ops.every((o) => !o.summary));
  const facts = [
    ['Tab', esc(f.tab)],
    ['Getting it', esc(f.access.note)],
    ['Needs', f.requires.td && esc(f.requires.td)],
    ['Runs on', f.requires.os && esc(f.requires.os)],
    ['Contents', opCount(f) && esc(opCount(f)) + (noOps && f.groups.length ? ` in ${f.groups.map((g) => esc(g.name)).join(', ').replace(/, ([^,]*)$/, ' and $1')}` : '')],
    ['Built as', f.source_note && esc(sentence(f.source_note).replace(/\.$/, ''))],
  ].filter(([, v]) => v);
  return layout({ ...ctx, url: `/families/${f.slug}/`, title: f.name, description: f.tagline, page: 'family',
    accent: f.tabColor && vivid(f.glow) ? { c: f.glow, id: f.slug } : null,
    body: `
<article class="family" style="--c:${f.glow}">
  <nav class="crumbs wrap" aria-label="Breadcrumb"><a href="/families/">Families</a> <span aria-hidden="true">/</span> <span>${esc(f.name)}</span></nav>
  ${f.draft ? `<p class="draft-note wrap">Draft, not in the public build. ${esc(f.draft_reason)}</p>` : ''}
  <header class="fam-head wrap">
    <figure class="fam-node">${node(f)}${own?.caption ? `<figcaption>${esc(own.caption)}</figcaption>` : ''}</figure>
    <div class="fam-words">
      <h1>${esc(f.name)}</h1>
      <p class="credit">by ${ext(f.creator.url, esc(f.creator.name))}</p>
      <p class="lead">${esc(f.tagline)}</p>
      <p class="actions">${links.map(([k, label], i) => ext(f.links[k], label, i ? 'button' : 'button primary')).join(' ')}</p>
    </div>
  </header>
  <div class="family-top wrap">
    <section class="family-about prose" aria-labelledby="about"><h2 class="hide" id="about">About ${esc(f.name)}</h2>${f.about}</section>
    <section class="family-facts" aria-labelledby="facts"><h2 class="hide" id="facts">At a glance</h2>
      <dl>${each(facts, ([k, v]) => `<div><dt>${k}</dt><dd>${v}</dd></div>`)}</dl>
      <p class="fine contribute">Is this your family? <a href="/get-listed/?family=${f.slug}">Update this page or send ${own ? 'new work' : 'photos and video'}</a></p>
    </section>
  </div>
  ${f.media.length ? `<section class="family-media wrap" aria-labelledby="media"><div class="say"><h2 id="media">${own ? `From ${esc(f.name)}.` : 'Watch it.'}</h2></div><div class="gallery" data-count="${f.media.length}">${each(f.media, (m) => mediaItem(f, m))}</div></section>` : ''}
  ${noOps ? '' : `<section class="family-ops wrap" aria-labelledby="operators"><div class="say"><h2 id="operators">${f.op_list_note ? 'Some of its operators.' : `${total} operators.`}</h2>${f.op_list_note ? ` <p>${esc(f.op_list_note)}</p>` : ''}</div>
    ${total > 24 ? `<label class="ops-find"><span class="hide">Filter operators</span><input type="search" data-ops-filter placeholder="Filter ${total} operators" autocomplete="off"></label>` : ''}
    <div class="ops${bare ? ' ops-bare' : ''}" data-ops>${each(f.groups, (g) => `<section class="ops-group"><h3>${esc(g.name)}</h3><dl>${each(g.ops, (o) => `<div class="op" id="${opId(o)}"><dt>${o.url ? ext(o.url, esc(o.label)) : esc(o.label)}${o.os && o.os !== f.requires.os ? ` <span class="op-os">${esc(o.os)} only</span>` : ''}</dt>${o.summary ? `<dd>${esc(o.summary)}</dd>` : ''}</div>`)}</dl></section>`)}</div>
  </section>`}
  <nav class="next wrap" aria-label="Family navigation">
    <a href="/families/${next.slug}/" style="--c:${next.glow}">
      <span>Next family</span>
      <span class="next-name"><strong>${esc(next.name)}</strong> by ${esc(next.creator.name)}</span>
      ${ARROW}
    </a>
  </nav>
</article>` });
}

const MANIFEST = [
  ['op_label', '"Noise Generator"', 'The name people see in the menu.'],
  ['op_group', '"Generators"', 'The group it is listed under.'],
  ['summary', '"Band-limited procedural noise source."', 'The help text in the dialog.'],
  ['search_words', '["random", "grain"]', 'Extra words that find it in search.'],
  ['doc_url', '"https://example.com/docs/noise_gen"', 'Where Documentation goes in the right-click menu.'],
  ['os_compatible', '{"windows": 1, "mac": 0}', 'Where it runs. It is greyed out in the dialog on a platform that is 0, and both are on if you leave this out.'],
  ['op_type', '"noise_gen"', 'What the operator is. Stubs and updates look it up by this, so it never changes.'],
  ['op_version', '"1.2.0"', 'Compared between sources, so the newest one is used.'],
];

export function build(ctx) {
  const { site } = ctx;
  return layout({ ...ctx, url: '/build/', title: 'Build your own', description: 'Turn your .tox files into a TouchDesigner operator family with its own tab, manifests, stubs and updates.', page: 'build',
    body: `
<header class="page-head wrap">
  <h1>Build your own</h1>
  <p class="lead">Turn the .tox files you keep reusing into a family: your own tab in the OP Create dialog, with search, stubs and updates.</p>
  <p class="actions">${STUDIO} <a class="button" href="/docs/first-family/">Build your first family</a></p>
</header>

<section class="studio wrap" aria-labelledby="studio">
  <div class="say"><h2 id="studio">In the Studio.</h2> <p>It runs inside TouchDesigner and takes you from a COMP to a release.</p></div>
  ${studioSteps}
  <div class="studio-in">
    ${studioPicture}
    <ul class="studio-does">
      <li><b>See your tab while you work</b><span>Drag groups and operators around in a preview of the OP Create dialog.</span></li>
      <li><b>Know what is left to do</b><span>Each operator shows whether it still needs a summary, search words or help.</span></li>
      <li><b>Open families you already have</b><span>Choose one and keep working on it there. Families made with version 1.0.1 and earlier work too.</span></li>
      <li><b>Get listed</b><span>It fills in <a href="/get-listed/">the form on this site</a> from your family.</span></li>
    </ul>
  </div>
</section>

<section class="by-hand wrap" aria-labelledby="start">
  <div class="say"><h2 id="start">Or by hand.</h2> <p>The same works with parameters and files, starting from <a href="/download/create">TDXFam_create.tox</a>.</p></div>
  <ol class="steps steps-wide">
    <li><b>Drop in <code>TDXFam_create.tox</code></b><span>One component makes one family, and the shared registry is already inside it.</span></li>
    <li><b>Name it</b><span>On the Family page, set the name on your tab, its color and a version.</span></li>
    <li><b>Point it at your operators</b><span>Set <code>Opfolder</code> to a folder of .tox files, or put COMPs in <code>Opcomp</code>.</span></li>
    <li><b>Turn on <code>Install</code></b><span>Press Tab in a network. Your family has its own tab.</span></li>
  </ol>
</section>

<section class="split wrap" aria-labelledby="where">
  <div class="say"><h2 id="where">Files, COMPs or both.</h2></div>
  <p>With a folder, each operator is its own file, so you can replace them one at a time. Embedded, everything is one .tox, so people install your family by dragging in a single file. If an operator is in both places, the higher version is used.</p>
</section>

<section class="manifest wrap" aria-labelledby="manifest">
  <div class="say"><h2 id="manifest">Describe each operator once.</h2> <p>The menu, search, stubs and updates all read the same manifest.</p></div>
  <div class="manifest-in">
    <table>
      <thead><tr><th scope="col">Field</th><th scope="col">Example</th><th scope="col">What it does</th></tr></thead>
      <tbody>${each(MANIFEST, ([key, value, note]) => `<tr><th scope="row"><code>${key}</code></th><td><code>${esc(value)}</code></td><td>${note}</td></tr>`)}</tbody>
    </table>
  </div>
  <p class="actions"><a class="button" href="/docs/operator-manifests/">Write a manifest</a> <a class="button" href="/docs/manifest-reference/">Every field</a></p>
</section>

<section class="split wrap" aria-labelledby="callbacks">
  <div>
    <div class="say"><h2 id="callbacks">Add your own behavior.</h2> <p>Callbacks run when an operator is placed, stubbed, replaced or updated. This one turns on the viewer of everything placed from your tab.</p></div>
    <pre><code>def onPostPlaceOp(info):
    info['clone'].viewer = True</code></pre>
    <p class="actions"><a class="button" href="/docs/callbacks-and-api/">Callbacks and API</a></p>
  </div>
  <div class="questions">
    <div class="say"><h2>Questions.</h2></div>
    <details><summary>Can I sell a family?</summary><p>Yes. ${site.name} is Apache-2.0, and your operators can use any license. Keep the ${site.name} license and NOTICE file in what you ship. <a href="/docs/licensing/">Licensing and attribution</a></p></details>
    <details><summary>What if people install several families?</summary><p>They share one registry. Each family brings a copy, and the newest compatible one is used.</p></details>
    <details><summary>Can it hold C++ operators?</summary><p>Yes, with some work of your own. MCX places its compiled CHOPs from a family tab. <a href="/families/mcx/">See MCX</a></p></details>
    <details><summary>Which TouchDesigner versions does it support?</summary><p>2023 and newer.</p></details>
    <details><summary>How do people find mine?</summary><p>Once it is out, <a href="/get-listed/">list it here</a>. It gets its own page, a tab in the dialog on the front page, and a place in search.</p></details>
  </div>
</section>` });
}

const docsNav = ({ site, docs }, current) => `<nav class="docs-nav" aria-label="Docs"><div>${each(site.docs, (s) => `<p>${s.title}</p><ul>${each(s.pages, (p) => {
  const d = docs.find((x) => x.slug === p.slug);
  return `<li><a href="/docs/${d.slug}/"${d.slug === current ? ' aria-current="page"' : ''}>${esc(d.title)}</a></li>`;
})}</ul>`)}</div></nav>`;

export function docsIndex(ctx) {
  const { site, docs } = ctx;
  return layout({ ...ctx, url: '/docs/', title: 'Docs', description: 'Guides and reference for using and building TDXFam operator families.', page: 'docs', body: `
<div class="docs docs-index">${docsNav(ctx)}
<div class="docs-main"><h1>Docs</h1>
${each(site.docs, (s) => `<section class="docs-list"><h2>${s.title}</h2><ul>${each(s.pages, (p) => {
    const d = docs.find((x) => x.slug === p.slug);
    return `<li><a href="/docs/${d.slug}/"><strong>${esc(d.title)}</strong> <span>${esc(d.summary)}</span></a></li>`;
  })}</ul></section>`)}
</div></div>` });
}

export function docPage(ctx, doc) {
  const { site, docs } = ctx, i = docs.indexOf(doc), prev = docs[i - 1], next = docs[i + 1];
  const toc = doc.headings.filter((h) => h.level === 2 || h.level === 3);
  const source = `${site.repo}/blob/main/${doc.repo_file || `website/content/${doc.file}`}`;
  return layout({ ...ctx, url: `/docs/${doc.slug}/`, title: doc.title, description: doc.summary, page: 'docs', body: `
<div class="docs">${docsNav(ctx, doc.slug)}
<article class="docs-main prose"><p class="docs-kicker">${esc(doc.section)}</p><h1>${esc(doc.title)}</h1><p class="lead">${esc(doc.summary)}</p>
${doc.html}
${doc.slug === 'stubs-and-updates' ? `<section class="stub-example" hidden>
  <h2>Try a stub and an update</h2>
  <p class="fine">This browser illustration uses a sample operator. Change its controls and compare the two operations.</p>
  <div class="patch" data-patch></div>
</section>` : ''}
<nav class="docs-pager" aria-label="Previous and next">${prev ? `<a rel="prev" href="/docs/${prev.slug}/"><span>Previous</span> ${esc(prev.title)}</a>` : ''}${next ? `<a rel="next" href="/docs/${next.slug}/"><span>Next</span> ${esc(next.title)}</a>` : ''}</nav>
<p class="fine">${ext(source, 'See this page on GitHub')}</p></article>
${toc.length > 2 ? `<nav class="docs-toc" aria-label="On this page" data-toc><p>On this page</p><ul>${each(toc, (h) => `<li class="toc-${h.level}"><a href="#${h.id}">${esc(h.text)}</a></li>`)}</ul></nav>` : ''}
</div>` });
}

// A listing asks for what family.json needs, in three steps on one page, and is
// sent as a GitHub issue with a family.json draft in it (js/listing-data.js).
const ACCESS = { free: 'Free', paid: 'Paid', mixed: 'Free and paid', contact: 'On request' };

/** `studio` is the same form at its own address: it fills itself in from the clipboard. */
export function listing(ctx, { studio = false } = {}) {
  const { site, families } = ctx;
  const kinds = categories(families), isKind = (t) => kinds.includes(t);
  // Hints sit under their input, so inputs side by side line up whatever the hint's length.
  const field = (name, label, { hint = '', required = false, type = 'text', max, area = false, rows = 3, placeholder = '', cls = '' } = {}) => {
    const attrs = `id="f-${name}" name="${name}" maxlength="${max}" aria-describedby="${hint ? `h-${name} ` : ''}e-${name}"${required ? ' required' : ''}${placeholder ? ` placeholder="${esc(placeholder)}"` : ''}${cls ? ` class="${cls}"` : ''}`;
    const input = area ? `<textarea ${attrs} rows="${rows}"></textarea>` : `<input ${attrs} type="${type}"${type === 'url' ? ' inputmode="url"' : ''}>`;
    return `<div class="field"><label for="f-${name}">${label}${required ? '' : ' <span class="optional">optional</span>'}</label>${input}${hint ? `<p class="hint" id="h-${name}">${hint}</p>` : ''}<p class="error" id="e-${name}" hidden></p></div>`;
  };
  const link = (name, label, hint = '') => field(name, label, { type: 'url', max: 300, placeholder: 'https://', hint });
  const choices = (name, legend, options, type = 'radio', { label = (o) => o, extra = '', hint = '' } = {}) => `<fieldset class="field choices"${hint ? ` aria-describedby="h-${name}"` : ''}><legend>${legend} <span class="optional">optional</span></legend><div>${each(options, (o) => `<label><input type="${type}" name="${name}" value="${esc(o)}"><span>${esc(label(o))}</span></label>`)}${extra}</div>${hint ? `<p class="hint" id="h-${name}">${hint}</p>` : ''}</fieldset>`;
  const known = families.map((f) => ({
    slug: f.slug, title: f.name, family: f.name !== f.tab ? f.name : '', tab: f.tab, color: f.tabColor || '', tagline: f.tagline,
    tags: f.tags.filter(isKind), tags_other: f.tags.filter((t) => !isKind(t)).join(', '),
    creator: f.creator.name, creator_url: f.creator.url || '', website: f.links.website || '', docs: f.links.docs || '',
    support: f.links.patreon || f.links.store || '', source: f.links.source || '', video: f.links.video || '',
    access: ACCESS[f.access.type] || '', td: f.requires.td || '', os: f.requires.os || '',
  }));
  const sample = { slug: 'yours', name: 'your_family', tab: 'ABC', glow: '#9a9ba1', tabColor: null, media: [] };
  const STEPS = [['family', 'The family'], ['links', 'Links'], ['send', 'Send']];
  const nav = (i) => `<div class="step-nav">${i ? '<button type="button" class="button" data-back>Back</button>' : ''}${i < STEPS.length - 1 ? `<button type="button" class="button primary" data-next>Next: ${STEPS[i + 1][1]}</button>` : `<button class="button primary" type="submit" data-send>Send on GitHub ${ARROW}</button>`}</div>`;
  const panel = (i, inner) => `<section class="step" role="tabpanel" id="step-${STEPS[i][0]}" aria-labelledby="tab-${STEPS[i][0]}"${i ? ' hidden' : ''}>${inner}${nav(i)}</section>`;
  return layout({ ...ctx, url: studio ? '/get-listed/studio/' : '/get-listed/', unlisted: studio, title: 'List your family', description: 'Get your TDXFam operator family listed: its own page, its tab in the OP Create dialog, and a place in search.', page: 'listing',
    body: `
<header class="page-head wrap list-head">
  <div><h1 data-list-title>List your family</h1>
  <p class="lead" data-list-lead>Built with ${site.name}, free or paid? It gets its own page, a tab in the OP Create dialog on the front page, and a place in search.</p></div>
  <div class="from-studio"><p data-studio-status role="status"></p>
    <a class="button small" href="/get-listed/studio/" data-from-studio title="Press Copy listing in the ${site.name} Studio first. This fills in the whole form.">Paste from Studio</a></div>
</header>

<div class="listing wrap">
<form class="list-form" data-listing${studio ? '="studio"' : ''} data-issues="${esc(site.repo)}/issues/new" novalidate>
  <input type="hidden" name="update">
  <div class="step-tabs" role="tablist" aria-label="Steps">${each(STEPS, ([id, label], i) => `<button type="button" role="tab" id="tab-${id}" aria-controls="step-${id}" aria-selected="${i === 0}"${i ? ' tabindex="-1"' : ''}><span class="num">${i + 1}</span> ${label}</button>`)}</div>

  ${panel(0, `
    <div class="pair pair-tab">
      <div class="field"><label for="f-tab">Tab</label><input id="f-tab" name="tab" maxlength="10" required placeholder="NLAB" class="mono" aria-describedby="h-tab e-tab" type="text" autocomplete="off" spellcheck="false"><p class="error" id="e-tab" hidden></p></div>
      <div class="field"><label for="f-color">Tab color</label>
        <div class="color-in"><input type="color" id="f-color-pick" value="#4d4d4d" aria-label="Choose the tab color" tabindex="-1"><input type="text" id="f-color" name="color" class="mono" maxlength="40" required placeholder="#7fd1ff or 0.5 0.82 1" aria-describedby="h-tab e-color" autocomplete="off" spellcheck="false"></div>
        <p class="error" id="e-color" hidden></p></div>
      <p class="hint pair-hint" id="h-tab">Both are on your component's Family page: the Family parameter, and its Color as a hex code or three 0–1 values.</p>
    </div>
    ${field('family', 'Longer name', { max: 60, placeholder: 'Noise Lab', hint: 'Only if people know it by more than the tab, like LOPs for the LOP tab.' })}
    ${field('tagline', 'What it does, in one line', { required: true, max: 160, placeholder: 'Procedural noise generators and filters for TOPs.' })}
    ${choices('tags', 'Categories', kinds, 'checkbox', {
    label: tagLabel,
    extra: '<input type="text" id="f-tags_other" name="tags_other" class="tags-other" maxlength="120" placeholder="Others, separated by commas" aria-label="Other categories" autocomplete="off">',
    hint: 'A category becomes a filter on the Families page once two families share it.',
  })}
    <div class="pair">
      ${field('about', 'About it', { area: true, rows: 5, max: 1500, hint: 'A paragraph or two for your page.' })}
      ${field('ops', 'Operator names', { area: true, rows: 5, max: 20000, cls: 'mono', placeholder: 'Generators:\nNoise Gen\nColor Ramp\nFilters:\nBlur', hint: '<span data-ops-hint>One per line. A line ending in a colon starts a group. <code>Blur: What it does</code> adds a summary, and <code>Blur [Windows]</code> or <code>[macOS]</code> says it only runs there.</span>' })}
    </div>`)}

  ${panel(1, `
    ${field('website', 'Download or store link', { required: true, type: 'url', max: 300, placeholder: 'https://', hint: 'Where someone goes to get your family.' })}
    ${choices('access', 'How people get it', Object.values(ACCESS))}
    <div class="pair even">${link('docs', 'Docs link')}${link('support', 'Patreon or shop link')}</div>
    <div class="pair even">${link('source', 'Source code link')}${link('video', 'Video link')}</div>
    <div class="pair even">
      ${field('td', 'TouchDesigner version', { max: 80, placeholder: '2025.32820 or newer' })}
      ${choices('os', 'Runs on', ['Windows', 'macOS'], 'checkbox')}
    </div>
    ${field('media', 'Links to pictures or video', { area: true, max: 600, placeholder: 'https://', hint: 'The first one becomes the picture on your node. Add any credits.' })}`)}

  ${panel(2, `
    <div class="pair even">
      ${field('creator', 'Name to credit', { required: true, max: 80 })}
      ${link('creator_url', 'Your site or profile')}
    </div>
    <div class="field check"><input type="checkbox" id="f-built_with" name="built_with" required aria-describedby="e-built_with"><label for="f-built_with">This family is built with ${site.name}, and I made it or speak for the people who did.</label><p class="error" id="e-built_with" hidden></p></div>
    <ol class="list-next">
      <li><b>Send</b> opens a new issue on GitHub with everything filled in, including a <code>family.json</code> draft. Submit it there. You need a GitHub account.</li>
      <li>We check every listing and reply on the issue. Nothing is published automatically.</li>
      <li>Once it's up, your page links back here to send changes the same way.</li>
    </ol>
`)}
  <div class="form-status" data-form-status role="status"></div>
  <p class="draft-line"><span data-saved>Saved in this browser as you type.</span> <button type="button" class="linkish" data-start-over>Start over</button></p>
  <noscript><p>This form needs JavaScript. You can ${ext(`${site.repo}/issues/new`, 'open a GitHub issue')} instead.</p></noscript>
</form>

<aside class="list-side" aria-label="Preview of your listing">
  <div class="list-preview" data-preview>
    <p class="list-label">Your tab in OP Create</p>
    <div class="mini-tabs" aria-hidden="true"><span style="--key:#935c80">DAT</span><span class="is-yours" data-preview-tab style="--key:#4d4d4d">ABC</span><span style="--key:#35604f">Custom</span></div>
    <p class="list-label">Your node</p>
    <div class="card list-card">
      ${node(sample, { tag: 'div', empty: true })}
      <span class="card-line"><strong data-preview-name>Your family</strong> <span data-preview-line>What it does, in one line.</span></span>
      <span class="card-by"><span data-preview-by>Your name</span><span data-preview-access></span></span>
    </div>
  </div>
</aside>
</div>
<script type="application/json" data-known>${JSON.stringify(known).replace(/</g, '\\u003c')}</script>` });
}

export function notFound(ctx) {
  return layout({ ...ctx, url: '/404.html', title: 'Page not found', page: 'lost', body: `
<header class="page-head wrap lost">
  ${node({ slug: 'lost', name: 'null1', tab: '404', glow: '#8d8d8d', tabColor: '#4a4a4a', media: [] }, { empty: true })}
  <div><h1>Nothing at this address.</h1>
  <p class="lead">It may have moved, or the link was mistyped.</p>
  <p class="actions"><a class="button primary" href="/families/">See the families</a> <a class="button" href="/docs/">Read the docs</a></p></div>
</header>` });
}

/** What the finder searches: families, every named operator, and the guides. */
export function findIndex({ families, docs }) {
  return {
    families: families.map((f) => [f.slug, f.name, f.tab, f.glow, f.tagline, [f.creator.name, ...f.tags].join(' ')]),
    ops: families.flatMap((f, i) => f.groups.flatMap((g) => g.ops.map((o) => [o.label, i, o.summary || g.name, opId(o)]))),
    docs: docs.flatMap((d) => [[d.title, `/docs/${d.slug}/`, d.summary], ...d.headings.filter((h) => h.level === 2).map((h) => [h.text, `/docs/${d.slug}/#${h.id}`, d.title])]),
  };
}
