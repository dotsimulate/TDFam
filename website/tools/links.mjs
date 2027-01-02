// content/links.json, turned into the _redirects that Netlify and our own preview read.
import fs from 'node:fs';
import path from 'node:path';

export function loadLinks(root, site) {
  const { links } = JSON.parse(fs.readFileSync(path.join(root, 'content', 'links.json'), 'utf8'));
  return links.map((l) => (l.to ? { ...l, to: l.to.replace('{repo}', site.repo) } : l));
}

/** Temporary redirects, so a browser asks again after "to" changes. */
export const redirectsFile = (links) => links.filter((l) => l.to).map((l) => `${l.from} ${l.to} 302\n`).join('');

/** What is wrong with the list. `has` says whether the site has a page at an address. */
export function linkProblems(links, has) {
  const out = [], seen = new Set();
  for (const { from, to, what } of links) {
    if (seen.has(from)) out.push(`links.json: ${from} is there twice`);
    seen.add(from);
    if (!what) out.push(`links.json: ${from} needs a "what"`);
    if (!to) { if (!has(from)) out.push(`links.json: no page at ${from}`); continue; }
    if (!/^\/[a-z0-9/-]*[a-z0-9]$/.test(from)) out.push(`links.json: ${from} should be lowercase, without a slash at the end`);
    if (has(`${from}/`) || has(from)) out.push(`links.json: ${from} hides a page`);
    if (to.startsWith('/') ? !has(to.split('#')[0]) : !/^https:\/\/[^\s{}]+$/.test(to)) out.push(`links.json: ${from} leads nowhere (${to})`);
  }
  return out;
}
