// Elastic letters: the lettering on every family's tab.
//
// A letter is a few centre lines in a box of any width and height, drawn with
// one stroke weight and one corner radius. Stretch the box and the letter
// stretches; the stroke and the corners never do. That is what lets a tab's
// name fill the tab, whatever shape the tab is.
//
// Runs in the browser and in Node, so the build draws the same letters as
// inline SVG that the page later draws on the canvas. Nothing here touches the DOM.

// A point is [x, y, r]: r is how much of the corner radius it gets.
// 0 (or nothing) is a sharp corner, 1 is the full radius.
//
// Every glyph gets (w, h, s): the size of its centre-line box and the stroke.
// Coordinates run from 0,0 at the top left to w,h at the bottom right.
const mid = (h) => h * 0.5;
// How far a terminal comes back down from the top arm of C, G, S, 2, 3.
const tip = (w, h, s) => Math.min(h * 0.27, Math.max(w * 0.62, s * 1.15));
// The slanted part of V, X, Y, K and W. Tall letters keep upright sides and
// only slant where the strokes meet.
const slant = (w, h) => Math.min(h * 0.5, w * 0.95);

const G = {
  A: (w, h) => [[[0, h], [0, 0, 1], [w, 0, 1], [w, h]], [[0, h * 0.56], [w, h * 0.56]]],
  B: (w, h) => [
    [[0, mid(h)], [0, 0], [w, 0, 1], [w, mid(h), 1], [0, mid(h)]],
    [[0, mid(h)], [w, mid(h), 1], [w, h, 1], [0, h], [0, mid(h)]],
  ],
  C: (w, h, s) => [[[w, tip(w, h, s)], [w, 0, 1], [0, 0, 1], [0, h, 1], [w, h, 1], [w, h - tip(w, h, s)]]],
  D: (w, h) => [[[0, mid(h)], [0, 0], [w, 0, 1], [w, h, 1], [0, h], [0, mid(h)]]],
  E: (w, h) => [[[w, 0], [0, 0], [0, h], [w, h]], [[0, mid(h)], [w * 0.86, mid(h)]]],
  F: (w, h) => [[[w, 0], [0, 0], [0, h]], [[0, h * 0.48], [w * 0.86, h * 0.48]]],
  G: (w, h, s) => [[[w, tip(w, h, s)], [w, 0, 1], [0, 0, 1], [0, h, 1], [w, h, 1], [w, h * 0.54], [w * 0.5, h * 0.54]]],
  H: (w, h) => [[[0, 0], [0, h]], [[w, 0], [w, h]], [[0, mid(h)], [w, mid(h)]]],
  I: (w, h) => [[[0, 0], [w, 0]], [[0, h], [w, h]], [[w / 2, 0], [w / 2, h]]],
  J: (w, h, s) => [[[w * 0.25, 0], [w, 0], [w, h, 1], [0, h, 1], [0, h - tip(w, h, s)]]],
  K: (w, h) => {
    const k = slant(w, h);
    return [[[0, 0], [0, h]], [[w, 0], [w, mid(h) - k * 0.72, 0.5], [w * 0.06, mid(h)], [w, mid(h) + k * 0.72, 0.5], [w, h]]];
  },
  L: (w, h) => [[[0, 0], [0, h], [w, h]]],
  // The middle stem of M and W stops inside the bar it hangs from, or its corners
  // would show where that bar curves away.
  M: (w, h) => [[[0, h], [0, 0, 1], [w, 0, 1], [w, h]], [[w / 2, 0.01], [w / 2, h * 0.62]]],
  N: (w, h) => [[[0, h], [0, 0], [w, 0, 1], [w, h]]],
  O: (w, h) => [[[w / 2, 0], [w, 0, 1], [w, h, 1], [0, h, 1], [0, 0, 1], [w / 2, 0]]],
  P: (w, h) => [[[0, h], [0, 0], [w, 0, 1], [w, h * 0.56, 1], [0, h * 0.56]]],
  Q: (w, h, s) => [[[w / 2, 0], [w, 0, 1], [w, h, 1], [0, h, 1], [0, 0, 1], [w / 2, 0]], [[w * 0.55, h - tip(w, h, s)], [w * 0.55, h + s * 0.5]]],
  R: (w, h) => [[[0, h], [0, 0], [w, 0, 1], [w, h * 0.53, 1], [0, h * 0.53]], [[w * 0.3, h * 0.53], [w, h * 0.53, 1], [w, h]]],
  S: (w, h, s) => [[[w, tip(w, h, s)], [w, 0, 1], [0, 0, 1], [0, mid(h), 1], [w, mid(h), 1], [w, h, 1], [0, h, 1], [0, h - tip(w, h, s)]]],
  T: (w, h) => [[[0, 0], [w, 0]], [[w / 2, 0], [w / 2, h]]],
  U: (w, h) => [[[0, 0], [0, h, 1], [w, h, 1], [w, 0]]],
  V: (w, h, s) => [[[0, 0], [0, h - slant(w, h), 0.6], [w / 2, h - s * 0.22], [w, h - slant(w, h), 0.6], [w, 0]]],
  W: (w, h) => [[[0, 0], [0, h, 1], [w, h, 1], [w, 0]], [[w / 2, h * 0.38], [w / 2, h - 0.01]]],
  X: (w, h) => {
    const k = slant(w, h) * 0.62;
    return [
      [[0, 0], [0, mid(h) - k, 0.6], [w, mid(h) + k, 0.6], [w, h]],
      [[w, 0], [w, mid(h) - k, 0.6], [0, mid(h) + k, 0.6], [0, h]],
    ];
  },
  Y: (w, h) => [[[0, 0], [0, h * 0.54, 1], [w, h * 0.54, 1], [w, 0]], [[w / 2, h * 0.54], [w / 2, h]]],
  Z: (w, h) => {
    const k = slant(w, h) * 0.62;
    return [[[0, 0], [w, 0], [w, mid(h) - k, 0.6], [0, mid(h) + k, 0.6], [0, h], [w, h]]];
  },
  0: (w, h) => [[[w / 2, 0], [w, 0, 1], [w, h, 1], [0, h, 1], [0, 0, 1], [w / 2, 0]], [[w / 2, h * 0.4], [w / 2, h * 0.6]]],
  1: (w, h) => [[[0, 0], [w / 2, 0], [w / 2, h]], [[0, h], [w, h]]],
  2: (w, h, s) => [[[0, tip(w, h, s)], [0, 0, 1], [w, 0, 1], [w, mid(h), 1], [0, mid(h), 1], [0, h], [w, h]]],
  3: (w, h, s) => [
    [[0, tip(w, h, s)], [0, 0, 1], [w, 0, 1], [w, mid(h), 1], [w * 0.22, mid(h)]],
    [[w * 0.22, mid(h)], [w, mid(h), 1], [w, h, 1], [0, h, 1], [0, h - tip(w, h, s)]],
  ],
  4: (w, h) => [[[0, 0], [0, h * 0.58], [w, h * 0.58]], [[w, 0], [w, h]]],
  5: (w, h, s) => [[[w, 0], [0, 0], [0, h * 0.46], [w, h * 0.46, 1], [w, h, 1], [0, h, 1], [0, h - tip(w, h, s)]]],
  6: (w, h, s) => [[[w, tip(w, h, s)], [w, 0, 1], [0, 0, 1], [0, h, 1], [w, h, 1], [w, h * 0.48, 1], [0, h * 0.48]]],
  7: (w, h) => [[[0, 0], [w, 0], [w, h * 0.36, 0.6], [w / 2, h * 0.36 + slant(w, h) * 0.6, 0.6], [w / 2, h]]],
  8: (w, h) => [
    [[w / 2, 0], [w, 0, 1], [w, mid(h), 1], [0, mid(h), 1], [0, 0, 1], [w / 2, 0]],
    [[w / 2, mid(h)], [w, mid(h), 1], [w, h, 1], [0, h, 1], [0, mid(h), 1], [w / 2, mid(h)]],
  ],
  9: (w, h, s) => [[[w, h * 0.52], [0, h * 0.52, 1], [0, 0, 1], [w, 0, 1], [w, h, 1], [0, h, 1], [0, h - tip(w, h, s)]]],
  '+': (w, h) => {
    const a = Math.min(w, h) / 2;
    return [[[w / 2 - a, h / 2], [w / 2 + a, h / 2]], [[w / 2, h / 2 - a], [w / 2, h / 2 + a]]];
  },
};

export const canDraw = (ch) => Object.hasOwn(G, ch);

/** The letters of a tab's name that the set can draw, upper case. */
export const spell = (text, max = 8) => [...String(text).toUpperCase()].filter(canDraw).slice(0, max);

/**
 * One letter's centre lines inside the box x, y, w, h (outer edges).
 * Returns an array of lines; a line is an array of { x, y, r } with r in px.
 */
export function letter(ch, x, y, w, h, s, r) {
  const iw = Math.max(0, w - s), ih = Math.max(0, h - s);
  return (G[ch] || G['+'])(iw, ih, s).map((line) => {
    const pts = line.map(([px, py, k = 0]) => ({ x: px, y: py, r: r * k }));
    // An open end that sits on the edge of the centre-line box runs on by half
    // a stroke, so every letter fills its box to the same outer edge.
    if (!(pts.length > 2 && same(pts[0], pts[pts.length - 1]))) {
      reach(pts[0], pts[1], iw, ih, s);
      reach(pts[pts.length - 1], pts[pts.length - 2], iw, ih, s);
    }
    for (const p of pts) { p.x += x + s / 2; p.y += y + s / 2; }
    return pts;
  });
}
function reach(end, from, w, h, s) {
  const dx = Math.sign(end.x - from.x), dy = Math.sign(end.y - from.y);
  if (dy === 0 && ((dx < 0 && end.x === 0) || (dx > 0 && end.x === w))) end.x += (dx * s) / 2;
  if (dx === 0 && ((dy < 0 && end.y === 0) || (dy > 0 && end.y === h))) end.y += (dy * s) / 2;
}

/** Lay a name out in a box: stacked when the box is tall, in a row when it is wide. */
export function layout(chars, x, y, w, h, gap, across = w > h) {
  const n = chars.length;
  return chars.map((ch, i) => across
    ? { ch, x: x + (i * (w + gap)) / n, y, w: (w - gap * (n - 1)) / n, h }
    : { ch, x, y: y + (i * (h + gap)) / n, w, h: (h - gap * (n - 1)) / n });
}

// ---- flattening -----------------------------------------------------------

/** Round a line's corners and return plain points. Used for SVG and canvas strokes. */
export function flatten(line, steps = 9) {
  const out = [];
  const closed = line.length > 2 && same(line[0], line[line.length - 1]);
  line.forEach((p, i) => {
    const a = line[i - 1], b = line[i + 1];
    if (!a || !b || !p.r) { out.push([p.x, p.y]); return; }
    const la = Math.hypot(a.x - p.x, a.y - p.y), lb = Math.hypot(b.x - p.x, b.y - p.y);
    const ux = (a.x - p.x) / la, uy = (a.y - p.y) / la, vx = (b.x - p.x) / lb, vy = (b.y - p.y) / lb;
    const turn = Math.acos(Math.max(-1, Math.min(1, ux * vx + uy * vy)));
    if (!la || !lb || turn > Math.PI - 0.01) { out.push([p.x, p.y]); return; }
    // Distance from the corner to where the arc starts, kept inside both sides.
    const d = Math.min(p.r / Math.tan(turn / 2), la * (a.r ? 0.5 : 1), lb * (b.r ? 0.5 : 1));
    const sx = p.x + ux * d, sy = p.y + uy * d, ex = p.x + vx * d, ey = p.y + vy * d;
    const rr = d * Math.tan(turn / 2);
    const bis = Math.hypot(ux + vx, uy + vy) || 1, cd = rr / Math.sin(turn / 2);
    const cx = p.x + ((ux + vx) / bis) * cd, cy = p.y + ((uy + vy) / bis) * cd;
    let a0 = Math.atan2(sy - cy, sx - cx), a1 = Math.atan2(ey - cy, ex - cx);
    while (a1 - a0 > Math.PI) a1 -= 2 * Math.PI;
    while (a1 - a0 < -Math.PI) a1 += 2 * Math.PI;
    for (let k = 0; k <= steps; k++) {
      const t = a0 + ((a1 - a0) * k) / steps;
      out.push([cx + Math.cos(t) * rr, cy + Math.sin(t) * rr]);
    }
  });
  out.closed = closed;
  return out;
}
const same = (a, b) => Math.abs(a.x - b.x) < 1e-6 && Math.abs(a.y - b.y) < 1e-6;

// ---- SVG ------------------------------------------------------------------

const f = (n) => String(Math.round(n * 100) / 100);

/** The d attribute for one letter's lines: draw it with stroke-width s, no fill. */
export function pathData(lines) {
  return lines.map((line) => {
    const pts = flatten(line, Math.round(Math.min(26, Math.max(6, Math.max(...line.map((p) => p.r)) / 3.5))));
    const closed = line.length > 2 && same(line[0], line[line.length - 1]);
    const body = (closed ? pts.slice(0, -1) : pts).map((p, i) => `${i ? 'L' : 'M'}${f(p[0])} ${f(p[1])}`).join('');
    return body + (closed ? 'Z' : '');
  }).join('');
}

/** A name as one SVG path in a w by h box. */
export function wordPath(text, w, h, { weight = 0.2, gap, radius, across = w > h } = {}) {
  const chars = spell(text, 12);
  const cell = across ? (w / chars.length) : w;
  const s = Math.max(1, Math.min(cell, across ? h : h / chars.length) * weight);
  const g = gap ?? s * 0.62, r = radius ?? s * 1.15;
  const d = layout(chars, 0, 0, w, h, g, across).map((b) => pathData(letter(b.ch, b.x, b.y, b.w, b.h, s, r))).join('');
  return { d, s: Math.round(s * 100) / 100 };
}
