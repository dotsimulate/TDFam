import MarkdownIt from 'markdown-it';
import hljs from 'highlight.js';

// The repo docs still say TDFam until the rename lands there. This is a no-op
// once it has. URLs are left alone: GitHub redirects the old repo address.
export const renameProduct = (text) => text.replace(/(https?:\/\/\S+)|TDFam/g, (match, url) => url || 'TDXFam');

// docs/*.md link to each other as files; on the site each is a directory. One that
// `onSite` says has no page here is linked on GitHub, in `repo`.
export const rewriteDocLinks = (text, { onSite = () => true, repo = '' } = {}) =>
  text.replace(/\]\((?:\.\/|docs\/)?([a-z-]+)\.md(#[^)]*)?\)/g, (_, slug, hash = '') =>
    `](${onSite(slug) ? `/docs/${slug}/` : `${repo}/blob/main/docs/${slug}.md`}${hash})`);

export function parseFrontmatter(text) {
  const match = /^---\r?\n([\s\S]*?)\r?\n---\r?\n/.exec(text);
  if (!match) return { meta: {}, body: text };
  const meta = Object.fromEntries(match[1].split(/\r?\n/).map((line) => {
    const i = line.indexOf(':');
    return [line.slice(0, i).trim(), line.slice(i + 1).trim()];
  }));
  return { meta, body: text.slice(match[0].length) };
}

// The ids GitHub gives headings, so anchors work in both places.
export const slugify = (text) => text.toLowerCase().replace(/[^\p{L}\p{N}\s_-]/gu, '').trim().replace(/\s/g, '-');

export function createMarkdown() {
  const md = new MarkdownIt({
    html: false,
    linkify: true,
    highlight: (code, lang) => (lang && hljs.getLanguage(lang) ? hljs.highlight(code, { language: lang }).value : ''),
  });
  md.linkify.set({ fuzzyLink: false, fuzzyEmail: false }); // "manifest.json" is not a website
  // Wide tables scroll on their own. Each one is a landmark, so each needs its own name.
  md.renderer.rules.table_open = (tokens, i) => {
    const before = tokens.slice(0, i), n = before.filter((t) => t.type === 'table_open').length + 1;
    const heading = before[before.findLastIndex((t) => t.type === 'heading_open') + 1]?.content.replace(/[`*_[\]]/g, '');
    return `<div class="table-scroll" tabindex="0" role="region" aria-label="${md.utils.escapeHtml(`Table ${n}${heading ? `, ${heading}` : ''}`)}"><table>`;
  };
  md.renderer.rules.table_close = () => '</table></div>';
  return {
    render(source) {
      const env = {}, tokens = md.parse(source, env), headings = [], seen = new Map();
      tokens.forEach((token, i) => {
        if (token.type !== 'heading_open') return;
        const text = tokens[i + 1].children.filter((c) => c.type === 'text' || c.type === 'code_inline').map((c) => c.content).join('');
        const base = slugify(text), n = seen.get(base) || 0;
        seen.set(base, n + 1);
        const id = n ? `${base}-${n}` : base;
        token.attrSet('id', id);
        headings.push({ id, text, level: Number(token.tag[1]) });
      });
      return { html: md.renderer.render(tokens, md.options, env), headings };
    },
  };
}
