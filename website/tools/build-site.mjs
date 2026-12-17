// Builds dist/ from content/, static/ and the repo's own docs/.
// Fails on a broken internal link, a missing media file or a bad family.json.
import fs from 'node:fs';
import path from 'node:path';
import { fileURLToPath } from 'node:url';
import { createMarkdown, renameProduct, parseFrontmatter, rewriteDocLinks } from './markdown.mjs';
import * as pages from './pages.mjs';

const ROOT = path.join(path.dirname(fileURLToPath(import.meta.url)), '..');
const REPO = path.join(ROOT, '..');
const DIST = path.join(ROOT, 'dist');
const DRAFTS = process.argv.includes('--drafts');
const NEUTRAL = '#8a8f98';
const problems = [];
const read = (...p) => fs.readFileSync(path.join(...p), 'utf8');

const site = JSON.parse(read(ROOT, 'content', 'site.json'));
const md = createMarkdown();

function loadFamily(slug) {
  const dir = path.join(ROOT, 'content', 'families', slug);
  const family = { slug, ...JSON.parse(read(dir, 'family.json')) };
  for (const key of ['name', 'tab', 'creator', 'tagline', 'color', 'requires', 'access', 'links', 'tags', 'groups', 'media']) {
    if (family[key] === undefined) problems.push(`families/${slug}: family.json has no "${key}"`);
  }
  // null means the author hasn't told us the color on their tab.
  family.color ??= NEUTRAL;
  if (!/^#[0-9a-f]{6}$/i.test(family.color)) problems.push(`families/${slug}: color must be #rrggbb or null`);
  if (!Object.keys(family.links || {}).length) problems.push(`families/${slug}: needs at least one link`);
  for (const item of family.media || []) {
    if (!item.alt) problems.push(`families/${slug}: media without alt text`);
    for (const file of [item.src, item.poster].filter(Boolean)) {
      if (!fs.existsSync(path.join(dir, file))) problems.push(`families/${slug}: missing media ${file}`);
    }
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

const docs = site.docs.flatMap((section) => section.pages.map((page) => {
  let source, meta = {};
  if (page.repo_file) {
    // The page template prints the title, so the file's own "# Title" goes.
    source = rewriteDocLinks(renameProduct(read(REPO, page.repo_file)).replace(/^# .*\r?\n/, ''));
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
    if (fs.existsSync(from)) fs.copyFileSync(from, path.join(DIST, 'families', family.slug, file));
  }
}
write('/build/', pages.build(ctx));
write('/docs/', pages.docsIndex(ctx));
for (const doc of docs) write(`/docs/${doc.slug}/`, pages.docPage(ctx, doc));
write('/propose/', pages.propose(ctx));
write('/404.html', pages.notFound(ctx));

// ---- check internal links, anchors, and leftovers of the old name
for (const [url, html] of written) {
  for (const [, href] of html.matchAll(/(?:href|src|poster)="(\/[^"]*|#[^"]*)"/g)) {
    const [target, hash] = href.split('#');
    const pageUrl = target || url;
    const page = written.get(pageUrl);
    if (!page && !fs.existsSync(path.join(DIST, pageUrl))) problems.push(`${url}: broken link ${href}`);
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
