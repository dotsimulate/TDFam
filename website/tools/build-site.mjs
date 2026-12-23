// Builds dist/ from content/, static/ and the repo's own docs/.
// Fails on a broken internal link, a missing media file or a bad family.json.
import fs from 'node:fs';
import path from 'node:path';
import { fileURLToPath } from 'node:url';
import { createMarkdown, renameProduct, parseFrontmatter, rewriteDocLinks } from './markdown.mjs';
import * as pages from './pages.mjs';
import { linkProblems, loadLinks, redirectsFile, vercelRedirects } from './links.mjs';
import { glow } from '../static/js/color.js';

const ROOT = path.join(path.dirname(fileURLToPath(import.meta.url)), '..');
const REPO = path.join(ROOT, '..');
const DIST = path.join(ROOT, 'dist');
const DRAFTS = process.argv.includes('--drafts');
const NEUTRAL = '#b8b8b8';
const problems = [];
const read = (...p) => fs.readFileSync(path.join(...p), 'utf8');

const site = JSON.parse(read(ROOT, 'content', 'site.json'));
const links = loadLinks(ROOT, site);
const md = createMarkdown();

function loadFamily(slug) {
  const dir = path.join(ROOT, 'content', 'families', slug);
  const family = { slug, ...JSON.parse(read(dir, 'family.json')) };
  for (const key of ['name', 'tab', 'creator', 'tagline', 'color', 'requires', 'access', 'links', 'tags', 'groups', 'media']) {
    if (family[key] === undefined) problems.push(`families/${slug}: family.json has no "${key}"`);
  }
  // null means the author hasn't told us the color on their tab.
  family.tabColor = family.color ?? null;
  family.color ??= NEUTRAL;
  if (!/^#[0-9a-f]{6}$/i.test(family.color)) problems.push(`families/${slug}: color must be #rrggbb or null`);
  // Tab colors are made to sit behind white text. This is the one to draw with.
  else family.glow = glow(family.color);
  if (!Object.keys(family.links || {}).length) problems.push(`families/${slug}: needs at least one link`);
  for (const item of family.media || []) {
    if (!['image', 'video', 'youtube'].includes(item.type)) problems.push(`families/${slug}: unknown media type`);
    if (item.type === 'youtube' ? !item.id : !item.src) problems.push(`families/${slug}: missing media source`);
    if (item.type === 'video' && !item.poster) problems.push(`families/${slug}: video needs a poster`);
    if (!item.alt?.trim()) problems.push(`families/${slug}: media without alt text`);
    for (const file of [item.src, item.poster].filter(Boolean)) {
      if (path.basename(file) !== file || file === '.' || file === '..') problems.push(`families/${slug}: put media beside family.json`);
      else if (!fs.statSync(path.join(dir, file), { throwIfNoEntry: false })?.isFile()) problems.push(`families/${slug}: missing media ${file}`);
    }
  }
  for (const op of (family.groups || []).flatMap((g) => g.ops)) {
    if (op.os !== undefined && !['Windows', 'macOS'].includes(op.os)) problems.push(`families/${slug}: ${op.label}: os is Windows or macOS, or left out for both`);
  }
  const listed = (family.groups || []).reduce((n, g) => n + g.ops.length, 0);
  family.count = family.op_count ?? (family.op_list_note ? null : listed);
  family.about = md.render(read(dir, 'about.md')).html;
  family.dir = dir;
  return family;
}

const all = fs.readdirSync(path.join(ROOT, 'content', 'families')).map(loadFamily)
  .sort((a, b) => a.name.localeCompare(b.name, 'en'));
const families = all.filter((f) => DRAFTS || !f.draft);

const slugs = new Set(site.docs.flatMap((section) => section.pages.map((page) => page.slug)));
const docs = site.docs.flatMap((section) => section.pages.map((page) => {
  let source, meta = {};
  if (page.repo_file) {
    // The page template prints the title, so the file's own "# Title" goes.
    source = rewriteDocLinks(renameProduct(read(REPO, page.repo_file)).replace(/^# .*\r?\n/, ''), { onSite: (slug) => slugs.has(slug), repo: site.repo });
  } else {
    ({ meta, body: source } = parseFrontmatter(read(ROOT, 'content', page.file)));
  }
  const { html, headings } = md.render(source);
  return { ...page, title: page.title || meta.title, summary: page.summary || meta.summary, section: section.title, html, headings };
}));

// ---- write
fs.rmSync(DIST, { recursive: true, force: true });
fs.cpSync(path.join(ROOT, 'static'), DIST, { recursive: true });
const written = new Map();
const write = (url, html) => {
  const file = url.endsWith('/') ? path.join(DIST, url, 'index.html') : path.join(DIST, url);
  fs.mkdirSync(path.dirname(file), { recursive: true });
  fs.writeFileSync(file, html);
  written.set(url, html);
};
const ctx = { site, families, docs };
write('/', pages.home(ctx));
write('/families/', pages.familyIndex(ctx));
for (const family of families) {
  write(`/families/${family.slug}/`, pages.familyPage(ctx, family));
  for (const item of family.media) for (const file of [item.src, item.poster].filter(Boolean)) {
    const from = path.join(family.dir, file);
    if (path.basename(file) === file && fs.statSync(from, { throwIfNoEntry: false })?.isFile()) fs.copyFileSync(from, path.join(DIST, 'families', family.slug, file));
  }
}
write('/build/', pages.build(ctx));
write('/docs/', pages.docsIndex(ctx));
for (const doc of docs) write(`/docs/${doc.slug}/`, pages.docPage(ctx, doc));
write('/get-listed/', pages.listing(ctx));
write('/get-listed/studio/', pages.listing(ctx, { studio: true }));
write('/404.html', pages.notFound(ctx));
fs.writeFileSync(path.join(DIST, 'find.json'), JSON.stringify(pages.findIndex(ctx)));

// ---- the addresses that never change
problems.push(...linkProblems(links, (url) => written.has(url)));
fs.writeFileSync(path.join(DIST, '_redirects'), redirectsFile(links));
const vercelFile = path.join(ROOT, 'vercel.json'), vercel = JSON.parse(read(vercelFile));
if (JSON.stringify(vercel.redirects) !== JSON.stringify(vercelRedirects(links))) {
  fs.writeFileSync(vercelFile, `${JSON.stringify({ ...vercel, redirects: vercelRedirects(links) }, null, 2)}\n`);
  console.log('Updated vercel.json from content/links.json. Commit both.');
}

// ---- check internal links, anchors, and leftovers of the old name
for (const [url, html] of written) {
  for (const [, href] of html.matchAll(/(?:href|src|poster|data-still|data-video)="(\/[^"]*|#[^"]*)"/g)) {
    const [target, hash] = href.split('#');
    const pageUrl = target.split('?')[0] || url;
    if (links.some((l) => l.to && l.from === pageUrl)) continue;
    const page = written.get(pageUrl);
    if (!page && !fs.existsSync(path.join(DIST, decodeURIComponent(pageUrl)))) problems.push(`${url}: broken link ${href}`);
    else if (page && hash && !page.includes(`id="${hash}"`)) problems.push(`${url}: no such heading ${href}`);
  }
  const text = html.replace(/https?:\/\/[^\s"<)]+/g, '').replace('was called TDFam up to', '');
  if (text.includes('TDFam')) problems.push(`${url}: still says TDFam`);
}

if (problems.length) {
  console.error(`Build failed:\n- ${[...new Set(problems)].join('\n- ')}`);
  process.exit(1);
}
console.log(`Built ${written.size} pages, ${families.length} families.`);
for (const f of all.filter((x) => x.draft)) console.log(`${DRAFTS ? 'Draft shown' : 'Draft left out'}: ${f.name}. ${f.draft_reason}`);
