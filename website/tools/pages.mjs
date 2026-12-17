// Every page of the site. Structure and copy only; looks live in static/site.css.
const esc = (s) => String(s ?? '').replace(/[&<>"]/g, (c) => ({ '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;' }[c]));
const ext = (url, label, cls = '') => `<a${cls ? ` class="${cls}"` : ''} href="${esc(url)}" rel="noopener">${label}</a>`;
const each = (list, fn) => list.map(fn).join('');
// Choose the higher WCAG contrast ratio for labels on author colours.
function tint(f) {
  const channels = f.color.slice(1).match(/../g).map(hex => parseInt(hex, 16) / 255);
  const [r, g, b] = channels.map(c => c <= .04045 ? c / 12.92 : ((c + .055) / 1.055) ** 2.4);
  const luminance = .2126 * r + .7152 * g + .0722 * b;
  // Near-black family colours get a lighter edge, or they vanish into the page.
  return `style="--family:${esc(f.color)};--ink:${luminance > .179 ? '#000' : '#fff'};--edge:${luminance < .04 ? '#85898e' : esc(f.color)}"`;
}

// Line art behind a video's play button and inside the node drawing. Never used
// in place of a family's own images: it would read as a screenshot of its output.
function study(f) {
  const wave = f.tags.includes('audio');
  const lines = Array.from({ length: 60 }, (_, i) => {
    const t = i / 59;
    if (wave) return `<path d="M-5 ${40+i} C80 ${-170+380*t} 110 ${300-400*t} 185 70 S270 ${200-300*t} 330 ${130-i}"/>`;
    return `<ellipse rx="108" ry="43" transform="translate(${50+220*t} ${90+26*Math.sin(t*6.28)}) rotate(${195*t})"/>`;
  });
  return `<svg class="study" viewBox="0 0 320 180" preserveAspectRatio="xMidYMid slice" aria-hidden="true" fill="none" stroke="currentColor" stroke-width=".8">${lines.join('')}</svg>`;
}
const opCount = (f) => f.op_count_note || (f.count ? `${f.count} operators` : '');

function layout({ site, title, description, url, body, bodyClass = '' }) {
  const nav = [['/families/', 'Families'], ['/build/', 'Build your own'], ['/docs/', 'Docs'], ['/propose/', 'Propose a family']];
  const full = url === '/' ? `${site.name}: ${site.tagline}` : `${title} · ${site.name}`;
  return `<!doctype html>
<html lang="en">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>${esc(full)}</title>
<meta name="description" content="${esc(description || site.description)}">
<meta property="og:title" content="${esc(full)}">
<meta property="og:description" content="${esc(description || site.description)}">
<link rel="icon" href="/favicon.svg" type="image/svg+xml">
<link rel="stylesheet" href="/site.css">
<script src="/site.js" defer></script>
</head>
<body class="${bodyClass}">
<a class="skip" href="#main">Skip to content</a>
<header class="site-header">
  <a class="brand" href="/"><img src="/favicon.svg" width="30" height="30" alt="">${site.name}</a>
  <nav class="site-nav" aria-label="Main">${each(nav, ([href, label]) => `<a href="${href}"${url.startsWith(href) ? ' aria-current="page"' : ''}>${label}</a>`)}${ext(site.repo, 'GitHub')}</nav>
</header>
<main id="main">
${body}
</main>
<footer class="site-footer">
  <p>${site.name} is open source under Apache-2.0, by ${ext('https://dotsimulate.com', 'Lyell Hintz / dotsimulate')} and ${ext('https://www.functionstore.xyz/link-in-bio', 'Dan Molnar / function.str')}. It was called TDFam up to version 1.0.1.</p>
  <p>TouchDesigner is a product of Derivative Inc. ${site.name} is not affiliated with or endorsed by Derivative. Families belong to their authors.</p>
</footer>
</body>
</html>
`;
}

// ---- shared pieces

function mediaItem(f, item, { eager = false } = {}) {
  const base = `/families/${f.slug}/`;
  const caption = item.caption ? `<figcaption>${esc(item.caption)}</figcaption>` : '';
  if (item.type === 'video') return `<figure class="media media-video"><video src="${base}${item.src}" poster="${base}${item.poster}" muted loop playsinline controls preload="none" aria-label="${esc(item.alt)}"></video>${caption}</figure>`;
  // A plain link until clicked: nothing is loaded from YouTube before that.
  if (item.type === 'youtube') return `<figure class="media media-youtube"><a class="yt" href="https://www.youtube.com/watch?v=${esc(item.id)}" data-youtube="${esc(item.id)}" rel="noopener">${study(f)}<span class="play" aria-hidden="true"></span><span class="yt-label">Play video: ${esc(item.caption || item.alt)}</span><span class="yt-note">Loads from YouTube</span></a>${caption}</figure>`;
  return `<figure class="media media-image"><img src="${base}${item.src}" alt="${esc(item.alt)}"${eager ? '' : ' loading="lazy"'}>${caption}</figure>`;
}

function familyPreview(f) {
  const item = f.media.find((m) => m.type !== 'youtube');
  if (!item) return '';
  return `<div class="preview"><img src="/families/${f.slug}/${item.poster || item.src}" alt="" loading="lazy"></div>`;
}

function familyRow(f) {
  const words = [f.name, f.tab, f.creator.name, f.tagline, ...f.tags, ...f.groups.flatMap((g) => [g.name, ...g.ops.map((o) => o.label)])];
  return `<li class="family-row" ${tint(f)} data-family data-tags="${esc(f.tags.join('|').toLowerCase())}" data-search="${esc(words.join(' ').toLowerCase())}">
  <a href="/families/${f.slug}/">
    <span class="rail" aria-hidden="true">${esc(f.tab)}</span>
    <div class="family-row-text">
      <h3>${esc(f.name)}${f.draft ? ' <span class="draft">Draft</span>' : ''}</h3>
      <p class="tagline">${esc(f.tagline)}</p>
      <p class="meta"><span>${esc(f.creator.name)}</span> ${opCount(f) ? `<span>${esc(opCount(f))}</span> ` : ''}<span>${esc(f.access.label)}</span></p>
      ${familyPreview(f)}
    </div>
  </a>
</li>`;
}

// The OP Create dialog, redrawn from the index data. Tabs and search work.
function opMenu(families) {
  const shown = families.filter((f) => f.groups.some((g) => g.ops.length));
  return `<div class="opmenu" data-opmenu>
  <div class="opmenu-bar">
    <div class="opmenu-tabs" role="tablist" aria-label="Families">${each(shown, (f, i) => `<button type="button" role="tab" id="omt-${f.slug}" aria-controls="omp-${f.slug}" aria-selected="${i === 0}"${i ? ' tabindex="-1"' : ''} ${tint(f)}>${esc(f.tab)}</button>`)}</div>
    <label class="opmenu-search"><span class="visually-hidden">Search operators</span> <input type="search" data-opmenu-search placeholder="Search operators" autocomplete="off"></label>
  </div>
  ${each(shown, (f, i) => `<div class="opmenu-panel" role="tabpanel" id="omp-${f.slug}" aria-labelledby="omt-${f.slug}"${i ? ' hidden' : ''} ${tint(f)}>
    ${each(f.groups.filter((g) => g.ops.length), (g) => `<div class="opmenu-group"><h3>${esc(g.name)}</h3><ul>${each(g.ops, (o) => `<li><button type="button" class="opmenu-op" data-op data-summary="${esc(o.summary || 'See the docs for this operator.')}">${esc(o.label)}</button></li>`)}</ul></div>`)}
  </div>`)}
  <p class="opmenu-help" data-opmenu-help aria-live="polite">Pick an operator to see its summary.</p>
</div>`;
}

const tabs = (id, label, items) => `<div class="tabs" data-tabs>
  <div class="tabs-list" role="tablist" aria-label="${esc(label)}">${each(items, (t, i) => `<button type="button" role="tab" id="${id}-t${i}" aria-controls="${id}-p${i}" aria-selected="${i === 0}"${i ? ' tabindex="-1"' : ''}>${t.label}</button>`)}</div>
  ${each(items, (t, i) => `<div class="tabs-panel" role="tabpanel" id="${id}-p${i}" aria-labelledby="${id}-t${i}"${i ? ' hidden' : ''}>${t.html}</div>`)}
</div>`;

// ---- pages

export function home({ site, families }) {
  return layout({ site, url: '/', title: site.name, bodyClass: 'page-home', body: `
<div class="opening"><section class="hero">
  <h1>Operator families for TouchDesigner</h1>
  <p class="lead">A family is a set of custom operators with its own tab in the OP Create dialog. Find one to use, or build your own with ${site.name}.</p>
  <p class="actions"><a class="button primary" href="/families/">Browse families</a> <a class="button" href="/build/">Build your own</a></p>
</section>

<section class="section-menu" aria-labelledby="menu-title">
  ${opMenu(families)}
  <div class="menu-caption"><h2 id="menu-title">Press Tab, and they're there</h2>
  <p>Installed families sit beside TOP, CHOP and the rest. This is a drawing of the dialog with real operators in it: try the tabs and the search.</p></div>
</section></div>

<section class="section-index" aria-labelledby="index-title">
  <h2 id="index-title">Families in the index</h2>
  <ul class="family-list">${each(families, familyRow)}</ul>
</section>

<section class="section-use" aria-labelledby="use-title">
  <h2 id="use-title">Using a family</h2>
  <dl class="facts">
    <div><dt>Install it</dt><dd>Drag the family's component into your project, and its tab appears. <a href="/docs/install-a-family/">Install a family</a></dd></div>
    <div><dt>Mix several</dt><dd>Families from different authors work in the same project and share one registry.</dd></div>
    <div><dt>Update in place</dt><dd>Move placed operators to a new version and keep your values and wires. <a href="/docs/stubs-and-updates/#update-placed-operators">Update operators</a></dd></div>
    <div><dt>Share the project</dt><dd>Turn operators into stubs before you send a file, so paid or private ones stay with you. <a href="/docs/stubs-and-updates/">Use stubs</a></dd></div>
  </dl>
</section>

<section class="section-build" aria-labelledby="build-title">
  <h2 id="build-title">Have a folder of .tox files you keep reusing?</h2>
  <p>That is most of a family already. Point ${site.name} at the folder, give it a name and a color, and turn on Install. It is free and open source, and your operators keep whatever license you choose.</p>
  <p class="actions"><a class="button primary" href="/docs/first-family/">Build your first family</a> <a class="button" href="/build/">See how it works</a></p>
</section>

<section class="section-propose" aria-labelledby="propose-title">
  <h2 id="propose-title">Made a family?</h2>
  <p>Get it listed here, with its own page and links to your site, docs and Patreon.</p>
  <p class="actions"><a class="button" href="/propose/">Propose your family</a></p>
</section>` });
}

export function familyIndex({ site, families }) {
  const tags = [...new Set(families.flatMap((f) => f.tags))];
  return layout({ site, url: '/families/', title: 'Families', description: 'Operator families for TouchDesigner built with TDXFam.', bodyClass: 'page-families', body: `
<header class="page-head">
  <h1>Families</h1>
  <p class="lead">Operator families built with ${site.name}. Each page shows what is inside, what it needs and where to get it.</p>
</header>
<form class="filters" data-family-filter role="search">
  <label>Search families and operators <input type="search" name="q" autocomplete="off"></label>
  <label>Kind <select name="tag"><option value="">All</option>${each(tags, (t) => `<option value="${esc(t.toLowerCase())}">${esc(t)}</option>`)}</select></label>
  <p data-filter-count aria-live="polite">${families.length} families</p>
</form>
<h2 class="visually-hidden">Results</h2>
<ul class="family-list">${each(families, familyRow)}</ul>
<p class="empty" data-filter-empty hidden>No family matches that. <button type="button" class="button" data-filter-reset>Clear the search</button></p>
<aside class="callout"><p>Not listed? <a href="/propose/">Propose your family</a>.</p></aside>` });
}

export function familyPage({ site, families }, f) {
  const next = families[(families.indexOf(f) + 1) % families.length];
  const links = [['website', 'Website'], ['docs', 'Documentation'], ['patreon', 'Patreon'], ['source', 'Source code'], ['video', 'Watch a video']].filter(([k]) => f.links[k]);
  const [lead, ...rest] = f.media;
  const noOps = f.groups.every((g) => !g.ops.length);
  return layout({ site, url: `/families/${f.slug}/`, title: f.name, description: f.tagline, bodyClass: 'page-family', body: `
<article class="family" ${tint(f)}>
  <nav class="crumbs" aria-label="Breadcrumb"><a href="/families/">Families</a> / <span>${esc(f.name)}</span></nav>
  ${f.draft ? `<p class="draft-note">Draft, not in the public build. ${esc(f.draft_reason)}</p>` : ''}
  <header class="family-head">
    <p class="family-tab" aria-hidden="true">${esc(f.tab)}</p>
    <h1>${esc(f.name)}</h1>
    <p class="lead">${esc(f.tagline)}</p>
    <p class="by">By ${ext(f.creator.url, esc(f.creator.name))}</p>
    <p class="actions">${links.map(([k, label], i) => ext(f.links[k], label, i ? 'button' : 'button primary')).join(' ')}</p>
  </header>
  ${lead ? `<div class="family-lead">${mediaItem(f, lead, { eager: true })}</div>` : `<p class="media-missing">No images yet. Is this your family? <a href="/propose/">Send us some</a>.</p>`}
  <div class="family-body">
    <section class="family-about prose" aria-labelledby="about"><h2 id="about">About</h2>${f.about}</section>
    <section class="family-facts" aria-labelledby="facts"><h2 id="facts">At a glance</h2>
      <dl>
        <dt>Tab in OP Create</dt><dd>${esc(f.tab)}</dd>
        ${opCount(f) ? `<dt>Contents</dt><dd>${esc(opCount(f))}</dd>` : ''}
        ${f.requires.td ? `<dt>Needs</dt><dd>${esc(f.requires.td)}</dd>` : ''}
        ${f.requires.os ? `<dt>Runs on</dt><dd>${esc(f.requires.os)}</dd>` : ''}
        <dt>Getting it</dt><dd>${esc(f.access.note)}</dd>
        ${f.source_note ? `<dt>How it's built</dt><dd>${esc(f.source_note[0].toUpperCase() + f.source_note.slice(1))}</dd>` : ''}
      </dl>
    </section>
  </div>
  ${rest.length ? `<section class="family-gallery" aria-labelledby="gallery"><h2 id="gallery">More from ${esc(f.name)}</h2><div class="gallery">${each(rest, (m) => mediaItem(f, m))}</div></section>` : ''}
  <section class="family-ops" aria-labelledby="operators"><h2 id="operators">Operators</h2>
    ${f.op_list_note ? `<p>${esc(f.op_list_note)}</p>` : ''}
    ${noOps
      ? `<p>${f.groups.length ? `Grouped into ${f.groups.map((g) => esc(g.name)).join(', ')}. ` : ''}${f.links.docs ? `${ext(f.links.docs, 'See the documentation')} for each operator.` : `${ext(f.links.website || f.links.patreon, "See the author's page")} for what's inside.`}</p>`
      : each(f.groups, (g) => `<section class="op-group"><h3>${esc(g.name)} <span class="count">${g.ops.length}</span></h3><dl>${each(g.ops, (o) => `<div class="op"><dt>${o.url ? ext(o.url, esc(o.label)) : esc(o.label)}</dt>${o.summary ? `<dd>${esc(o.summary)}</dd>` : ''}</div>`)}</dl></section>`)}
  </section>
  <nav class="family-next" aria-label="More"><a href="/families/${next.slug}/" ${tint(next)}>Next family: ${esc(next.name)}</a> <a href="/docs/install-a-family/">How to install a family</a></nav>
</article>` });
}

const MANIFEST = [
  ['op_label', '"Noise Generator"', 'The name people see in the menu.'],
  ['op_group', '"Generators"', 'The group it is listed under.'],
  ['summary', '"Band-limited procedural noise source."', 'The help text in the dialog.'],
  ['search_words', '["random", "grain"]', 'Extra words that find it in search.'],
  ['doc_url', '"https://example.com/docs/noise_gen"', 'Where Documentation goes in the right-click menu.'],
  ['op_type', '"noise_gen"', 'What the operator is. Stubs and updates look it up by this.'],
  ['op_version', '"1.2.0"', 'Compared between sources, so the newest one is used.'],
];

export function build({ site }) {
  const node = (state, name) => `<div class="node-figure" data-state="${state}" aria-hidden="true"><span class="node-in"></span><span class="node">${study({tags: ["audio"]})}${name}</span><span class="node-out"></span></div>`;
  return layout({ site, url: '/build/', title: 'Build your own', description: 'Turn your .tox files into a TouchDesigner operator family with its own tab, manifests, stubs and updates.', bodyClass: 'page-build', body: `
<header class="page-head">
  <h1>Build your own operator family</h1>
  <p class="lead">${site.name} is one component you drop in a project. It puts your operators in the OP Create dialog and looks after them once they are placed.</p>
  <p class="actions"><a class="button primary" href="/docs/first-family/">Build your first family</a> ${ext(`${site.repo}/releases/latest`, 'Download the latest release', 'button')}</p>
</header>

<section aria-labelledby="start">
  <h2 id="start">Five steps to a tab of your own</h2>
  <ol class="steps">
    <li>Drop <code>TDXFam_create.tox</code> into a project.</li>
    <li>Set the family name, color and version.</li>
    <li>Point <code>Opfolder</code> at your <code>.tox</code> files, or put COMPs in <code>Opcomp</code>.</li>
    <li>Pulse <code>Ensuremanifests</code>.</li>
    <li>Turn on <code>Install</code>, and press Tab.</li>
  </ol>
  <p><a href="/docs/first-family/">Follow the full walkthrough</a></p>
</section>

<section aria-labelledby="sources">
  <h2 id="sources">Keep operators where you work on them</h2>
  <p>Use a folder, embed them, or do both. When an operator is in both places, the higher version is used.</p>
  ${tabs('src', 'Operator sources', [
    { label: 'Folder of .tox files', html: `<pre><code>my_operators/
  Generators/                group in the menu
    noise_gen_v1.2.0.tox
    noise_gen_v1.2.0.json    optional manifest
  Filters/
    blur_v0.3.0.tox</code></pre><p>Each operator is its own file, so you can version and replace them one at a time.</p>` },
    { label: 'Embedded COMPs', html: `<pre><code>TDXFam_create
  custom_operators/          set as Opcomp
    noise_gen
    blur</code></pre><p>Everything is in one <code>.tox</code>, so people install your family by dragging in a single file.</p>` },
  ])}
</section>

<section aria-labelledby="manifest">
  <h2 id="manifest">One manifest describes each operator</h2>
  <p>Write down what an operator is once. The menu, search, stubs and updates all read it.</p>
  <dl class="manifest-explainer">${each(MANIFEST, ([key, value, note]) => `<div><dt><code><b>"${key}"</b>: ${esc(value)}</code></dt><dd>${note}</dd></div>`)}</dl>
  <p><a href="/docs/operator-manifests/">Write a manifest</a>, or see <a href="/docs/manifest-reference/">every field</a>.</p>
</section>

<section aria-labelledby="life">
  <h2 id="life">Look after operators once they're placed</h2>
  <p>A plain .tox is on its own once someone drops it in. Operators placed from a family can be stubbed, restored and updated.</p>
  ${tabs('life', 'Operator lifecycle', [
    { label: 'Placed', html: `${node('placed', 'noise_gen1')}<p>The full operator, tagged with its family and carrying its manifest.</p>` },
    { label: 'Stubbed', html: `${node('stub', 'noise_gen1')}<p>A placeholder. Position, wires, parameter values and the state you chose are kept. The operator's insides are gone, so the project can be shared.</p>` },
    { label: 'Replaced', html: `${node('placed', 'noise_gen1')}<p>With the family installed, the stub becomes the full operator again and gets its wires and values back.</p>` },
    { label: 'Updated', html: `${node('updated', 'noise_gen1')}<p>The new version takes the old one's place. Your <code>ParRetain</code> and <code>StateRetain</code> rules decide what carries over.</p>` },
  ])}
  <p><a href="/docs/stubs-and-updates/">Stubs and updates</a></p>
</section>

<section aria-labelledby="callbacks">
  <h2 id="callbacks">Add your own behavior</h2>
  <p>Callbacks run when an operator is placed, stubbed, replaced or updated. This one turns on the viewer of everything placed from your tab:</p>
  <pre><code>def onPostPlaceOp(info):
    info['clone'].viewer = True</code></pre>
  <p>You can also script the same actions with methods such as <code>PlaceOp</code>, <code>FindOps</code>, <code>StubOp</code> and <code>UpdateOp</code>. See <a href="/docs/callbacks-and-api/">Callbacks and API</a>.</p>
</section>

<section class="questions" aria-labelledby="questions">
  <h2 id="questions">Questions</h2>
  <details><summary>Can I sell a family?</summary><p>Yes. ${site.name} is Apache-2.0, and your operators can use any license. Keep the ${site.name} license and NOTICE file in what you ship. <a href="/docs/licensing/">Licensing and attribution</a></p></details>
  <details><summary>What happens when people install several families?</summary><p>They share one registry. Each family brings a copy, and the newest compatible one is used.</p></details>
  <details><summary>Can it hold C++ operators?</summary><p>Yes, with some work of your own. MCX places its compiled CHOPs from a family tab. <a href="/families/mcx/">See MCX</a></p></details>
  <details><summary>Which TouchDesigner versions does it support?</summary><p>2023 and newer.</p></details>
</section>

<aside class="callout"><h2>Finished one?</h2><p>Add it to the index so people can find it.</p><p class="actions"><a class="button primary" href="/propose/">Propose your family</a></p></aside>` });
}

const docsNav = ({ site, docs }, current) => `<nav class="docs-nav" aria-label="Docs">${each(site.docs, (s) => `<p class="docs-nav-title">${s.title}</p><ul>${each(s.pages, (p) => {
  const d = docs.find((x) => x.slug === p.slug);
  return `<li><a href="/docs/${d.slug}/"${d.slug === current ? ' aria-current="page"' : ''}>${esc(d.title)}</a></li>`;
})}</ul>`)}</nav>`;

export function docsIndex(ctx) {
  const { site, docs } = ctx;
  return layout({ site, url: '/docs/', title: 'Docs', description: 'Guides and reference for using and building TDXFam operator families.', bodyClass: 'page-docs', body: `
<div class="docs">${docsNav(ctx)}
<div class="docs-main"><h1>Docs</h1>
${each(site.docs, (s) => `<section class="docs-section"><h2>${s.title}</h2><dl>${each(s.pages, (p) => {
    const d = docs.find((x) => x.slug === p.slug);
    return `<div><dt><a href="/docs/${d.slug}/">${esc(d.title)}</a></dt><dd>${esc(d.summary)}</dd></div>`;
  })}</dl></section>`)}
</div></div>` });
}

export function docPage(ctx, doc) {
  const { site, docs } = ctx, i = docs.indexOf(doc), prev = docs[i - 1], next = docs[i + 1];
  const toc = doc.headings.filter((h) => h.level === 2 || h.level === 3);
  const source = `${site.repo}/blob/main/${doc.repo_file || `website/content/${doc.file}`}`;
  return layout({ site, url: `/docs/${doc.slug}/`, title: doc.title, description: doc.summary, bodyClass: 'page-docs', body: `
<div class="docs">${docsNav(ctx, doc.slug)}
<article class="docs-main prose"><p class="docs-section-name">${esc(doc.section)}</p><h1>${esc(doc.title)}</h1><p class="lead">${esc(doc.summary)}</p>
${doc.html}
<nav class="docs-pager" aria-label="Previous and next">${prev ? `<a rel="prev" href="/docs/${prev.slug}/">Previous: ${esc(prev.title)}</a>` : ''}${next ? `<a rel="next" href="/docs/${next.slug}/">Next: ${esc(next.title)}</a>` : ''}</nav>
<p class="docs-edit">${ext(source, 'See this page on GitHub')}</p></article>
${toc.length > 2 ? `<nav class="docs-toc" aria-label="On this page"><p>On this page</p><ul>${each(toc, (h) => `<li class="toc-${h.level}"><a href="#${h.id}">${esc(h.text)}</a></li>`)}</ul></nav>` : ''}
</div>` });
}

export function propose({ site }) {
  const field = (name, label, { hint = '', required = false, type = 'text', max, area = false } = {}) => {
    const attrs = `id="f-${name}" name="${name}" maxlength="${max}" aria-describedby="${hint ? `h-${name} ` : ''}e-${name}"${required ? ' required' : ''}`;
    return `<div class="field"><label for="f-${name}">${label}${required ? '' : ' <span class="optional">(optional)</span>'}</label>${hint ? `<p class="hint" id="h-${name}">${hint}</p>` : ''}${area ? `<textarea ${attrs} rows="4"></textarea>` : `<input ${attrs} type="${type}">`}<p class="error" id="e-${name}" hidden></p></div>`;
  };
  return layout({ site, url: '/propose/', title: 'Propose a family', description: 'Propose your TouchDesigner operator family for the TDXFam index.', bodyClass: 'page-propose', body: `
<header class="page-head"><h1>Propose your family</h1>
<p class="lead">Tell us about it and we'll write back by email. Families can be free or paid, as long as they are built with ${site.name} and people can get them.</p></header>
<form class="propose" data-propose data-endpoint="/api/propose" data-issues="${esc(site.repo)}/issues/new" novalidate>
  <fieldset><legend>The family</legend>
    ${field('family', 'Family name', { required: true, max: 60 })}
    ${field('tagline', 'What it does, in one line', { required: true, max: 160, hint: 'For example: Game components for vehicles, physics and quests.' })}
    ${field('about', 'Anything else people should know', { area: true, max: 1500 })}
    ${field('requires', 'TouchDesigner version and OS', { max: 120, hint: 'For example: 2025 or newer, Windows and macOS.' })}
    <div class="field"><label for="f-access">How people get it</label><select id="f-access" name="access"><option>Free</option><option>Paid</option><option>Free and paid</option><option>On request</option></select></div>
  </fieldset>
  <fieldset><legend>Links</legend>
    ${field('website', 'Website or download page', { required: true, type: 'url', max: 300 })}
    ${field('docs', 'Documentation', { type: 'url', max: 300 })}
    ${field('support', 'Patreon or store', { type: 'url', max: 300 })}
    ${field('media', 'Images and videos', { area: true, max: 600, hint: 'Links to a few images or a short video we may show on the family page.' })}
  </fieldset>
  <fieldset><legend>You</legend>
    ${field('creator', 'Name to credit', { required: true, max: 80 })}
    ${field('email', 'Email', { required: true, type: 'email', max: 160, hint: 'Only used to write back about this proposal. Never shown on the site.' })}
  </fieldset>
  <div class="field check"><input type="checkbox" id="f-built_with" name="built_with" required aria-describedby="e-built_with"><label for="f-built_with">This family is built with ${site.name}, and I made it or speak for the people who did.</label><p class="error" id="e-built_with" hidden></p></div>
  <div class="trap" aria-hidden="true"><label>Company <input name="company" tabindex="-1" autocomplete="off"></label></div>
  <p class="actions"><button class="button primary" type="submit">Send proposal</button></p>
  <div class="form-status" data-form-status role="status"></div>
  <noscript><p>This form needs JavaScript. You can ${ext(`${site.repo}/issues/new`, 'open a GitHub issue')} instead.</p></noscript>
</form>` });
}

export function notFound({ site }) {
  return layout({ site, url: '/404.html', title: 'Page not found', body: `<header class="page-head"><h1>Page not found</h1><p class="lead">There is nothing at this address.</p><p class="actions"><a class="button primary" href="/families/">Browse families</a> <a class="button" href="/docs/">Read the docs</a></p></header>` });
}
