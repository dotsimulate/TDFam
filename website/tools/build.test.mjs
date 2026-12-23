import test from 'node:test';
import { build, docPage, familyPage, home, listing } from './pages.mjs';
import assert from 'node:assert/strict';
import { renameProduct, rewriteDocLinks, slugify, createMarkdown } from './markdown.mjs';
import { draftFamily, fromStudio, parseOps, listingIssue, issueLink, tagsOf, LINK_LIMIT } from '../static/js/listing-data.js';
import { glow, rgb, parseColor, vivid } from '../static/js/color.js';
import { canDraw, letter, pathData } from '../static/js/glyphs.js';
import { linkProblems, loadLinks, redirectsFile, vercelRedirects } from './links.mjs';

test('rename covers component names and leaves URLs alone', () => {
  assert.equal(renameProduct('TDFam uses TDFam_create and TDFamRegistry'), 'TDXFam uses TDXFam_create and TDXFamRegistry');
  assert.equal(renameProduct('see https://github.com/dotsimulate/TDFam'), 'see https://github.com/dotsimulate/TDFam');
  assert.equal(renameProduct('TDXFam'), 'TDXFam');
});

test('doc links become site links', () => {
  assert.equal(rewriteDocLinks('[a](concepts.md) [b](docs/manifest-reference.md#opinfo)'), '[a](/docs/concepts/) [b](/docs/manifest-reference/#opinfo)');
  // A doc without a page on the site is linked on GitHub
  assert.equal(rewriteDocLinks('[a](concepts.md) [b](other.md#x)', { onSite: (slug) => slug === 'concepts', repo: 'https://example.org/r' }),
    '[a](/docs/concepts/) [b](https://example.org/r/blob/main/docs/other.md#x)');
});

test('heading ids match GitHub, repeats are numbered', () => {
  assert.equal(slugify('Callbacks & API'), 'callbacks--api');
  assert.deepEqual(createMarkdown().render('## A\n\n## A').headings.map((h) => h.id), ['a', 'a-1']);
});

const good = { family: 'Noise Lab', tab: 'NLAB', color: '#7fd1ff', tagline: 'Noise for TOPs.', creator: 'Z', website: 'https://x.dev', built_with: true };

test('colors paste in as hex or as TouchDesigner shows them', () => {
  assert.equal(parseColor('#7FD1FF'), '#7fd1ff');
  assert.equal(parseColor('7fd1ff'), '#7fd1ff');
  assert.equal(parseColor('#fa0'), '#ffaa00');
  assert.equal(parseColor('1 0.5 0'), '#ff8000');
  assert.equal(parseColor('(1.0, 0.5, 0.0)'), '#ff8000');
  assert.equal(parseColor('255, 128, 0'), '#ff8000');
  for (const bad of ['', 'red', '1 0.5', '1 2 300', '-1 0 0']) assert.equal(parseColor(bad), '', bad);
  assert.equal(vivid('#ff8b00'), true);
  assert.equal(vivid('#b8b8b8'), false);
});

test('a listing becomes a family.json draft, operators grouped', () => {
  assert.deepEqual(parseOps('Generators:\n- Noise Gen\n\n2. Color Ramp\nFilters:\nBlur\nEmpty:'), [
    { name: 'Generators', ops: [{ label: 'Noise Gen' }, { label: 'Color Ramp' }] },
    { name: 'Filters', ops: [{ label: 'Blur' }] },
  ]);
  assert.deepEqual(parseOps('Solo'), [{ name: 'Operators', ops: [{ label: 'Solo' }] }]);
  const draft = draftFamily({ ...good, access: 'Free and paid', support: 'https://patreon.com/x', os: 'Windows and macOS' });
  assert.deepEqual(draft.access, { type: 'mixed', label: 'Free + paid', note: '' });
  assert.deepEqual(draft.links, { website: 'https://x.dev', patreon: 'https://patreon.com/x' });
  assert.deepEqual(draft.requires, { os: 'Windows and macOS' });
  assert.equal(draftFamily({ ...good, support: 'https://shop.example.com' }).links.store, 'https://shop.example.com');
  for (const key of ['name', 'tab', 'creator', 'tagline', 'color', 'requires', 'access', 'links', 'tags', 'groups', 'media']) assert.ok(key in draft, key);
  assert.deepEqual(draft.tags, []);
});

test('a listing from the Studio fills the form, and ends up as the same family.json', () => {
  const copied = {
    tdxfam_listing: 1, name: 'Noise Lab', tab: 'NLAB', color: '#7fd1ff', tagline: 'Noise for TOPs.', about: 'One.\n\nTwo.',
    creator: { name: 'Z', url: 'https://z.dev' }, requires: { td: 'TouchDesigner 2023.12370 or newer', os: 'Windows and macOS' }, access: { type: 'mixed' },
    links: { website: 'https://x.dev', patreon: 'https://patreon.com/x' }, tags: ['TOP', 'noise'],
    groups: [{ name: 'Generators', ops: [{ label: 'Noise Gen', summary: 'Makes noise: lots of it.' }, { label: 'Ramp' }] }, { name: 'Filters', ops: [{ label: 'Blur' }] }],
  };
  const data = fromStudio(JSON.stringify(copied));
  assert.equal(data.ops, 'Generators:\nNoise Gen: Makes noise: lots of it.\nRamp\nFilters:\nBlur');
  assert.equal(data.access, 'Free and paid');
  const draft = draftFamily(data);
  for (const key of ['name', 'tab', 'color', 'tagline', 'creator', 'requires', 'links', 'tags', 'groups']) assert.deepEqual(draft[key], copied[key], key);
  const { body } = listingIssue(data);
  assert.match(body, /\{ "label": "Noise Gen", "summary": "Makes noise: lots of it\." \}/);
  assert.deepEqual(JSON.parse(body.match(/```json\n([\s\S]+?)\n```/)[1]), draft);
});

test('an operator that runs on one platform says so, from the Studio to its page', () => {
  const groups = [{ name: 'IO', ops: [{ label: 'Spout Out', os: 'Windows', summary: 'Shares: a texture.' }, { label: 'Syphon', os: 'macOS' }, { label: 'NDI [beta]' }] }];
  const data = fromStudio(JSON.stringify({ tdxfam_listing: 1, tab: 'NLAB', groups }));
  assert.equal(data.ops, 'IO:\nSpout Out [Windows]: Shares: a texture.\nSyphon [macOS]\nNDI [beta]');
  assert.deepEqual(parseOps(data.ops), groups);
  assert.deepEqual(parseOps('A[mac]\nB [WINDOWS]')[0].ops, [{ label: 'A', os: 'macOS' }, { label: 'B', os: 'Windows' }]);
  assert.match(listingIssue({ ...good, ...data }).body, /\{ "label": "Spout Out", "os": "Windows", "summary": "Shares: a texture\." \}/);
  const { page } = samplePages([], groups);
  assert.match(page, /Spout Out <span class="op-os">Windows only<\/span><\/dt>/);
  assert.match(page, /NDI \[beta\]<\/dt>/);
  // A family for one platform says it once, under Runs on
  assert.doesNotMatch(samplePages([], groups, { os: 'Windows' }).page, /Windows only/);
});

test('only a listing from the Studio is taken, and it never empties a field', () => {
  for (const other of ['', 'Noise', '{}', 'null', '[1]', '{"name":"Noise"}', '{"tdxfam_listing":']) assert.equal(fromStudio(other), null, other);
  assert.deepEqual(fromStudio('{"tdxfam_listing":1,"tab":"NLAB","name":"NLAB","links":{"docs":""},"groups":[]}'), { tab: 'NLAB' });
  assert.deepEqual(fromStudio('{"tdxfam_listing":1,"tab":5,"tags":"x","groups":[null,{"ops":[null,{"label":"A: b:"}]}],"creator":null,"access":null}'), { ops: 'Operators:\nOperators:\nA b' });
});

test('categories ticked and typed become the draft tags, each once', () => {
  assert.deepEqual(tagsOf({ tags: ['audio', 'TOP'], tags_other: ' Shaders, Audio,, generative ' }), ['audio', 'TOP', 'Shaders', 'generative']);
  const data = { ...good, tags: ['3D'], tags_other: 'volumes' };
  assert.deepEqual(draftFamily(data).tags, ['3D', 'volumes']);
  assert.match(listingIssue(data).body, /\| Categories \| 3D, volumes \|/);
});

test('the form offers the categories the Families page filters by', () => {
  const fam = (slug, tags) => ({
    slug, tab: slug.toUpperCase(), name: slug.toUpperCase(), tagline: '', tags, groups: [], media: [], glow: '#dddddd', tabColor: '#333366',
    creator: { name: 'Z' }, links: {}, requires: {}, access: { type: 'free', label: 'Free' },
  });
  const families = [fam('aaa', ['audio', 'TOP', 'rare']), fam('bbb', ['audio', 'TOP'])];
  const html = listing({ families, site: { name: 'TDXFam', repo: 'https://github.com/example/repo' } });
  const boxes = [...html.matchAll(/<input type="checkbox" name="tags" value="([^"]+)"><span>([^<]+)<\/span>/g)].map((m) => [m[1], m[2]]);
  assert.deepEqual(boxes, [['audio', 'Audio'], ['TOP', 'TOP']]);
  assert.match(html, /name="tags_other"/);
  const known = JSON.parse(html.match(/<script type="application\/json" data-known>(.+?)<\/script>/)[1]);
  assert.deepEqual([known[0].tags, known[0].tags_other], [['audio', 'TOP'], 'rare']);
});

test('the Studio address is the same form, and stays out of search', () => {
  const ctx = { families: [], site: { name: 'TDXFam', repo: 'https://github.com/example/repo' } };
  const plain = listing(ctx), studio = listing(ctx, { studio: true });
  const fields = (html) => [...html.matchAll(/ name="([a-z_]+)"/g)].map((m) => m[1]).filter((n) => n !== 'robots');
  assert.deepEqual(fields(studio), fields(plain));
  assert.match(studio, /data-listing="studio"/);
  assert.match(studio, /noindex/);
  assert.doesNotMatch(plain, /noindex|data-listing="studio"/);
  assert.match(plain, /href="\/get-listed\/studio\/"[^>]*>Paste from Studio</);
});

test('links that never change follow the repo and reach both hosts', () => {
  const links = loadLinks(process.cwd(), { repo: 'https://github.com/example/new-name' });
  const studio = links.find((l) => l.from === '/download/studio');
  assert.equal(studio.to, 'https://github.com/example/new-name/releases/latest/download/TDXFam_studio.tox');
  assert.ok(redirectsFile(links).includes(`/download/studio ${studio.to} 302\n`));
  assert.doesNotMatch(redirectsFile(links), /get-listed/);
  assert.deepEqual(vercelRedirects([studio]).map((r) => r.source), ['/download/studio', '/download/studio/']);
});

test('a link that is doubled, hides a page or leads nowhere stops the build', () => {
  const has = (at) => ['/docs/', '/families/'].includes(at);
  const of = (...links) => linkProblems(links.map((l) => ({ what: 'x', ...l })), has);
  assert.deepEqual(of({ from: '/docs/' }, { from: '/new', to: '/docs/' }, { from: '/gh', to: 'https://example.org' }), []);
  assert.match(of({ from: '/new', to: '/docs/' }, { from: '/new', to: '/docs/' })[0], /twice/);
  assert.match(of({ from: '/gone/' })[0], /no page/);
  assert.match(of({ from: '/docs', to: '/families/' })[0], /hides a page/);
  assert.match(of({ from: '/new', to: '/gone/' })[0], /leads nowhere/);
  assert.match(of({ from: '/gh', to: '{repo}/issues' })[0], /leads nowhere/);
});

test('the issue reads well and its draft parses back to the same family', () => {
  const data = { ...good, about: 'Line | with a pipe', ops: 'FX:\nWave "Lift"', update: '' };
  const { title, body, slug } = listingIssue(data);
  assert.equal(title, 'Listing: Noise Lab');
  assert.equal(slug, 'noise-lab');
  assert.match(body, /\| Tab \| `NLAB` in `#7fd1ff` \|/);
  assert.match(body, /### About\n\nLine \| with a pipe/);
  const json = body.match(/```json\n([\s\S]+?)\n```/)[1];
  assert.deepEqual(JSON.parse(json), draftFamily(data));
  assert.match(json, /\{ "label": "Wave \\"Lift\\"" \}/);
  assert.equal(listingIssue({ ...data, update: 'tdxgtb' }).title, 'Listing update: Noise Lab');
  // With no long name, the tab is the name.
  const bare = listingIssue({ ...data, family: '' });
  assert.equal(bare.title, 'Listing: NLAB');
  assert.equal(bare.slug, 'nlab');
  assert.equal(JSON.parse(bare.body.match(/```json\n([\s\S]+?)\n```/)[1]).name, 'NLAB');
});

test('a listing too long for a link goes by clipboard instead', () => {
  const base = 'https://github.com/example/repo/issues/new';
  const short = issueLink(base, listingIssue(good));
  assert.equal(short.whole, true);
  assert.equal(new URL(short.href).searchParams.get('title'), 'Listing: Noise Lab');
  const long = issueLink(base, listingIssue({ ...good, about: 'a'.repeat(1500), ops: 'Operator name\n'.repeat(280) }));
  assert.equal(long.whole, false);
  assert.ok(long.href.length <= LINK_LIMIT);
});

test('tab colors are lifted until they read on black, and bright ones are left alone', () => {
  const light = (hex) => rgb(hex).map((v) => v ** 2.2).reduce((s, v, i) => s + v * [0.2126, 0.7152, 0.0722][i], 0);
  for (const hex of ['#260040', '#00805d', '#591a1a', '#122d2d', '#733d3d', '#000000', '#0000ff']) assert.ok((light(glow(hex)) + 0.05) / 0.0537 > 4.5, hex);
  assert.equal(glow('#ffd62e'), '#ffd62e');
});

test('every letter and digit can be drawn at any shape', () => {
  for (const ch of 'ABCDEFGHIJKLMNOPQRSTUVWXYZ0123456789+') {
    assert.ok(canDraw(ch), ch);
    for (const [w, h] of [[20, 600], [300, 14], [60, 60]]) assert.doesNotMatch(pathData(letter(ch, 0, 0, w, h, Math.min(w, h) * 0.22, 8)), /NaN|Infinity/, `${ch} ${w}x${h}`);
  }
});

function samplePages(media, groups = [], requires = {}) {
  const family = {
    slug: 'sample', tab: 'ABC', name: 'Sample', glow: '#dddddd', tabColor: '#333366', media,
    creator: { name: 'Example Studio', url: 'https://example.com' },
    access: { label: 'Free', type: 'free' }, links: { website: 'https://example.com' },
    groups, requires, tagline: 'A sample family.', about: '', tags: ['TOP'],
  };
  const ctx = { families: [family], site: { name: 'TDXFam', repo: 'https://github.com/example/repo' } };
  return { home: home(ctx), page: familyPage(ctx, family) };
}

test('a family without media is drawn in its own letters, with credit and submission link', () => {
  const { home, page } = samplePages([]);
  assert.match(home, /class="node"[^>]*style="--c:#dddddd;--tc:#333366"/);
  assert.match(home, /data-elastic="ABC"/);
  assert.doesNotMatch(home + page, /data-still|family-media|stand-in/);
  assert.match(page, /by <a [^>]*>Example Studio<\/a>/);
  assert.match(page, /class="next-name"><strong>Sample<\/strong> by Example Studio/);
  assert.match(page, /href="\/get-listed\/\?family=sample"/);
});

test('the first local photo fills the node and stays available uncropped in the gallery', () => {
  const remote = { type: 'youtube', id: 'example', alt: 'Demonstration' };
  const photo = { type: 'image', src: 'Photo #1.jpg', alt: 'Opening night', caption: 'Photo by A & B' };
  assert.doesNotMatch(samplePages([remote]).home, /data-still/);
  const { home, page } = samplePages([remote, photo]);
  assert.ok(home.includes('data-still="/families/sample/Photo%20%231.jpg"'));
  assert.match(page, /<img [^>]*alt="Opening night"/);
  assert.match(page, /<figcaption>Photo by A &amp; B<\/figcaption>/);
  assert.match(page, /data-youtube="example"/);
});

test('a video cover shows its poster in the node and plays with controls on the page', () => {
  const { home, page } = samplePages([{ type: 'video', src: 'demo.mp4', poster: 'poster.jpg', alt: 'Demo' }]);
  assert.ok(home.includes('data-still="/families/sample/poster.jpg"'));
  assert.doesNotMatch(home, /demo\.mp4/);
  assert.match(page, /<video [^>]*controls[^>]*aria-label="Demo"/);
});

test('links off the site open in a new tab', () => {
  const { home, page } = samplePages([]);
  for (const html of [home, page]) {
    for (const [a] of html.matchAll(/<a [^>]*href="https?:[^"]*"[^>]*>/g)) assert.match(a, /target="_blank"/, a);
  }
  assert.match(home, /href="https:\/\/github.com\/example\/repo" target="_blank"/);
});

test('Build explains the steps without asking for a folder', () => {
  const html = build({ families: [], site: { name: 'TDXFam', repo: 'https://example.org' } });
  assert.doesNotMatch(html, /webkitdirectory|data-maker|Choose a folder/);
  assert.match(html, /<table>/);
  // The Studio first, then the same by hand
  assert.ok(html.indexOf('TDXFam_studio.tox') > 0 && html.indexOf('TDXFam_studio.tox') < html.indexOf('TDXFam_create.tox'));
});

test('home and Build offer the Studio as the download, and describe its picture', () => {
  const { home: front } = samplePages([]);
  for (const html of [front, build({ families: [], site: { name: 'TDXFam', repo: 'https://example.org' } })]) {
    assert.match(html, /<a class="button primary" href="\/download\/studio">/);
    const [picture] = html.match(/<img class="studio-pic"[^>]*>/);
    assert.match(picture, /alt="[^"]{20,}"/);
    assert.match(picture, /width="1760" height="1466"/);
  }
  assert.ok(loadLinks(process.cwd(), { repo: 'https://example.org' }).some((l) => l.from === '/download/studio'));
});

test('home shows OP Create in the page and the stubs guide keeps its own interactive example', () => {
  const { home } = samplePages([], [{ name: 'FX', ops: [{ label: 'Wave Lift' }] }]);
  assert.match(home, /<div class="op-create"/);
  assert.doesNotMatch(home, /<dialog|data-pick|op-launch/);
  assert.match(home, /"id":"op-wave-lift"/);
  assert.doesNotMatch(home, /data-patch/);
  const doc = { slug: 'stubs-and-updates', title: 'Stubs and updates', file: 'guides/stubs-and-updates.md', headings: [], html: '' };
  const guide = docPage({ site: { name: 'TDXFam', docs: [], repo: 'https://example.org' }, families: [], docs: [doc] }, doc);
  assert.match(guide, /data-patch/);
  assert.doesNotMatch(guide, /data-create/);
});

test('OP Create holds only the families, not the built-in tabs', () => {
  const summary = 'Text with </script> & <markup>';
  const { home, page } = samplePages([], [
    { name: 'Unused', ops: [] }, { name: 'FX', ops: [{ label: 'Light FX', summary }] },
  ]);
  const { tabs } = JSON.parse(home.match(/<script type="application\/json">(.+?)<\/script>/)[1]);
  assert.deepEqual(tabs.map((t) => t.tab), ['ABC']);
  const [family] = tabs;
  assert.equal(family.color, '#333366');
  assert.equal(family.groups.length, 1);
  assert.equal(family.groups[0].ops[0].summary, summary);
  assert.ok(page.includes(`id="${family.groups[0].ops[0].id}"`));
});

test('home credits the community and skips the note under the dialog', () => {
  const { home } = samplePages([]);
  assert.match(home, /One family by the community\./);
  assert.doesNotMatch(home, /makers|of these tabs|net-note/);
});

test('a family whose operators are not listed still gets its tab, and says so', () => {
  const { tabs } = JSON.parse(samplePages([]).home.match(/<script type="application\/json">(.+?)<\/script>/)[1]);
  const family = tabs.find((t) => t.tab === 'ABC');
  assert.deepEqual(family.groups, []);
  assert.match(family.note, /aren't listed on this site yet/);
});
