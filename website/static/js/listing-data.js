// What a listing becomes when it is sent: a GitHub issue that reads well and
// carries a family.json draft, so whoever accepts it can make
// content/families/<slug>/ without asking again. Pure functions: the form uses
// them in the browser, the tests in Node.

export const ACCESS = { Free: ['free', 'Free'], Paid: ['paid', 'Paid'], 'Free and paid': ['mixed', 'Free + paid'], 'On request': ['contact', 'From the author'] };

export const slugOf = (name) => String(name || '').toLowerCase().normalize('NFKD').replace(/[^a-z0-9]+/g, '-').replace(/^-|-$/g, '') || 'family';

/**
 * "Group:" on its own line starts a group; every other line is an operator, with a summary after "Name: ".
 * "Name [Windows]" or "Name [macOS]" is an operator that only runs there.
 */
export function parseOps(text) {
  const groups = [];
  let group = null;
  for (const raw of String(text || '').split(/\r?\n/)) {
    const line = raw.replace(/^\s*(?:[-*•]|\d+[.)])\s+/, '').trim();
    if (!line) continue;
    if (line.endsWith(':')) { group = { name: line.slice(0, -1).trim(), ops: [] }; groups.push(group); continue; }
    if (!group) { group = { name: 'Operators', ops: [] }; groups.push(group); }
    const [, name, summary] = /^(.+?):\s+(.+)$/.exec(line) || [, line];
    const [, label, os] = /^(.+?)\s*\[(windows|mac(?:os)?)\]$/i.exec(name) || [, name];
    group.ops.push({ label: label.slice(0, 60), ...(os ? { os: /^w/i.test(os) ? 'Windows' : 'macOS' } : {}), ...(summary ? { summary: summary.slice(0, 300) } : {}) });
  }
  return groups.filter((g) => g.ops.length);
}

const text = (v) => (typeof v === 'string' ? v.trim() : '');
const list = (v) => (Array.isArray(v) ? v : []);
// What parseOps reads back: one line, and no colon where it would end or split a name.
const oneLine = (v) => text(v).replace(/\s+/g, ' ').replace(/:$/, '');
const opLine = (op) => {
  const label = oneLine(op?.label).replace(/:\s/g, ' ');
  return [label && ['Windows', 'macOS'].includes(op.os) ? `${label} [${op.os}]` : label, oneLine(op?.summary)].filter(Boolean).join(': ');
};

/**
 * What Copy listing in the TDXFam Studio puts on the clipboard (studio/ui/src/listing.ts in
 * the repo), as the fields of the form. Only what it has, so it never empties a field.
 * Null for any other text.
 */
export function fromStudio(clipboard) {
  let d = null;
  try { d = JSON.parse(clipboard); } catch { /* something else */ }
  if (!d || typeof d !== 'object' || !d.tdxfam_listing) return null;
  const links = d.links || {}, access = Object.entries(ACCESS).find(([, [type]]) => type === d.access?.type);
  const fields = {
    tab: text(d.tab), family: text(d.name) === text(d.tab) ? '' : text(d.name), color: text(d.color), tagline: text(d.tagline), about: text(d.about),
    tags: list(d.tags).map(text).filter(Boolean),
    ops: list(d.groups).flatMap((g) => [`${oneLine(g?.name) || 'Operators'}:`, ...list(g?.ops).map(opLine).filter(Boolean)]).join('\n'),
    website: text(links.website), docs: text(links.docs), support: text(links.patreon) || text(links.store), source: text(links.source), video: text(links.video),
    access: access ? access[0] : '', td: text(d.requires?.td), os: text(d.requires?.os),
    creator: text(d.creator?.name), creator_url: text(d.creator?.url),
  };
  return Object.fromEntries(Object.entries(fields).filter(([, v]) => v.length));
}

/** The categories ticked, then any typed in, each once whatever its case. */
export function tagsOf(d) {
  const all = [...(Array.isArray(d.tags) ? d.tags : []), ...String(d.tags_other || '').split(',')].map((t) => t.trim().slice(0, 30)).filter(Boolean);
  return all.filter((t, i) => all.findIndex((u) => u.toLowerCase() === t.toLowerCase()) === i);
}

/** The listing as content/families/<slug>/family.json, for a reviewer to finish. */
export function draftFamily(d) {
  const [type, label] = ACCESS[d.access] || ['unknown', ''];
  const support = d.support && (/patreon\.com/i.test(d.support) ? 'patreon' : 'store');
  const links = [['website', d.website], ['docs', d.docs], [support, d.support], ['source', d.source], ['video', d.video]].filter(([k, v]) => k && v);
  return {
    name: d.family || d.tab,
    tab: d.tab,
    creator: { name: d.creator, url: d.creator_url || d.website },
    tagline: d.tagline,
    color: String(d.color || '').toLowerCase(),
    requires: Object.fromEntries([['td', d.td], ['os', d.os]].filter(([, v]) => v)),
    access: { type, label, note: '' },
    links: Object.fromEntries(links),
    tags: tagsOf(d),
    groups: parseOps(d.ops),
    media: [],
  };
}

// One operator per line keeps a long list short enough for an issue link.
const familyJson = (f) => JSON.stringify(f, null, 2)
  .replace(/\{\s+("label": "(?:[^"\\]|\\.)*"(?:,\s+"(?:os|summary)": "(?:[^"\\]|\\.)*")*)\s+\}/g, (_, fields) => `{ ${fields.replace(/\n\s+/g, ' ')} }`);

const quote = (text) => String(text).split(/\r?\n/).map((l) => `> ${l}`).join('\n');

/** The issue: a title, then what a person reads first, then the draft. */
export function listingIssue(d) {
  const name = d.family || d.tab;
  const slug = d.update || slugOf(name);
  const rows = [
    ['Tab', `\`${d.tab}\` in \`${d.color}\``],
    ['By', d.creator_url ? `[${d.creator}](${d.creator_url})` : d.creator],
    ['Get it', `${d.website}${d.access ? ` (${d.access})` : ''}`],
    ['Docs', d.docs], ['Patreon or shop', d.support], ['Source', d.source], ['Video', d.video],
    ['Needs', [d.td, d.os].filter(Boolean).join(', ')],
    ['Categories', tagsOf(d).join(', ')],
  ].filter(([, v]) => v);
  const body = [
    `<!-- tdxfam-listing ${d.update ? 'update' : 'new'} ${slug} -->`,
    quote(d.tagline),
    '',
    '| | |\n|---|---|',
    ...rows.map(([k, v]) => `| ${k} | ${String(v).replace(/\|/g, '\\|')} |`),
    ...(d.about ? ['', '### About', '', d.about] : []),
    ...(d.media ? ['', '### Pictures and video', '', d.media] : []),
    '',
    `### Draft \`content/families/${slug}/family.json\``,
    '',
    '```json',
    familyJson(draftFamily(d)),
    '```',
  ].join('\n');
  return { title: `${d.update ? 'Listing update' : 'Listing'}: ${name}`, body, slug };
}

// Past this, browsers and GitHub start refusing the link; the body goes by clipboard instead.
export const LINK_LIMIT = 7600;

export function issueLink(base, issue) {
  const full = `${base}?${new URLSearchParams({ title: issue.title, labels: 'listing', body: issue.body })}`;
  if (full.length <= LINK_LIMIT) return { href: full, whole: true };
  const note = 'The listing was too long for a link and is on your clipboard. Paste it here, replacing this line.';
  return { href: `${base}?${new URLSearchParams({ title: issue.title, labels: 'listing', body: note })}`, whole: false };
}
