// The same lettering outside the wall, as SVG. Any <svg data-elastic="NAME"> is
// redrawn to its own box whenever the box changes, so the name stretches while
// the stroke and the corners hold.
import { letter, pathData, spell } from './glyphs.js';

const boxes = new ResizeObserver((entries) => { for (const e of entries) draw(e.target, e.contentRect.width, e.contentRect.height); });

export function draw(svg, w = svg.clientWidth, h = svg.clientHeight) {
  const chars = spell(svg.dataset.elastic, 14), path = svg.firstElementChild;
  if (w < 2 || h < 2 || !chars.length) { if (!chars.length) path.setAttribute('d', ''); return; }
  const across = w > h, n = chars.length, cell = across ? w / n : h / n;
  const s = Math.max(1.5, Math.min(cell, across ? h : w) * (Number(svg.dataset.weight) || 0.2));
  const gap = Math.min(s * 0.62, 18), r = s * 1.1;
  const cw = across ? (w - gap * (n - 1)) / n : w, ch = across ? h : (h - gap * (n - 1)) / n;
  const st = Math.min(s, ch * 0.42, cw * 0.42);
  svg.setAttribute('viewBox', `0 0 ${w} ${h}`);
  path.setAttribute('d', chars.map((c, i) => pathData(letter(c, across ? i * (cw + gap) : 0, across ? 0 : i * (ch + gap), cw, ch, st, r))).join(''));
  path.setAttribute('stroke-width', st.toFixed(2));
}

/** Draw every elastic name under root, and again when its box changes. */
export function stretch(root) {
  const all = [...root.querySelectorAll('svg[data-elastic]')];
  all.forEach((svg) => { svg.style.display = 'block'; boxes.observe(svg); });
  return () => all.forEach((svg) => boxes.unobserve(svg));
}

/** One small static name, for lists built in the browser. */
export function wordmark(text, w, h, weight = 0.2) {
  const svg = document.createElementNS('http://www.w3.org/2000/svg', 'svg');
  svg.setAttribute('viewBox', `0 0 ${w} ${h}`);
  svg.setAttribute('aria-hidden', 'true');
  const path = document.createElementNS('http://www.w3.org/2000/svg', 'path');
  path.setAttribute('fill', 'none'); path.setAttribute('stroke', 'currentColor');
  svg.append(path);
  svg.dataset.elastic = text; svg.dataset.weight = weight;
  draw(svg, w, h);
  return svg;
}
