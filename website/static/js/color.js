// Tab colours come from TouchDesigner, where they sit behind white text, so many
// are far too dark to draw with on a dark page. glow() keeps the hue and lifts
// the rest. Works in OKLCH, in the browser and in the build.

const toLinear = (v) => (v <= 0.04045 ? v / 12.92 : ((v + 0.055) / 1.055) ** 2.4);
const toScreen = (v) => (v <= 0.0031308 ? v * 12.92 : 1.055 * v ** (1 / 2.4) - 0.055);

export const isHex = (s) => /^#[0-9a-f]{6}$/i.test(s || '');
export const rgb = (hex) => hex.slice(1).match(/../g).map((h) => parseInt(h, 16) / 255);
const hexOf = (c) => `#${c.map((v) => Math.round(Math.min(1, Math.max(0, v)) * 255).toString(16).padStart(2, '0')).join('')}`;

export function toLch(hex) {
  const [r, g, b] = rgb(hex).map(toLinear);
  const l = Math.cbrt(0.4122214708 * r + 0.5363325363 * g + 0.0514459929 * b);
  const m = Math.cbrt(0.2119034982 * r + 0.6806995451 * g + 0.1073969566 * b);
  const s = Math.cbrt(0.0883024619 * r + 0.2817188376 * g + 0.6299787005 * b);
  const L = 0.2104542553 * l + 0.793617785 * m - 0.0040720468 * s;
  const A = 1.9779984951 * l - 2.428592205 * m + 0.4505937099 * s;
  const B = 0.0259040371 * l + 0.7827717662 * m - 0.8086757660 * s;
  return [L, Math.hypot(A, B), Math.atan2(B, A)];
}

const fromLch = ([L, C, h]) => {
  const A = C * Math.cos(h), B = C * Math.sin(h);
  const l = (L + 0.3963377774 * A + 0.2158037573 * B) ** 3;
  const m = (L - 0.1055613458 * A - 0.0638541728 * B) ** 3;
  const s = (L - 0.0894841775 * A - 1.291485548 * B) ** 3;
  return [
    4.0767416621 * l - 3.3077115913 * m + 0.2309699292 * s,
    -1.2684380046 * l + 2.6097574011 * m - 0.3413193965 * s,
    -0.0041960863 * l - 0.7034186147 * m + 1.707614701 * s,
  ];
};

/** The nearest screen colour: gives up chroma before it gives up lightness. */
export function lch(L, C, h) {
  let c = C;
  for (let i = 0; i < 40; i++) {
    const out = fromLch([L, c, h]);
    if (out.every((v) => v > -0.002 && v < 1.002)) return hexOf(out.map((v) => toScreen(Math.min(1, Math.max(0, v)))));
    c *= 0.95;
  }
  return hexOf(fromLch([L, 0, h]).map(toScreen));
}

/** A tab colour you can read on a near-black page. */
export function glow(hex) {
  const [L, C, h] = toLch(hex);
  if (C < 0.02) return L < 0.7 ? '#f0f0f0' : hex;         // black and dark grey tabs read as white
  const violet = Math.max(0, Math.cos(h - 5.2));           // blues and violets hold more colour lower down
  const floor = 0.735 - 0.1 * violet;
  if (L >= floor) return hex;
  return lch(floor, Math.min(0.21, Math.max(0.1, C * 1.75)), h);
}

/** Black or white, whichever reads better on this colour. */
export function inkOn(hex) {
  const [r, g, b] = rgb(hex).map(toLinear);
  return 0.2126 * r + 0.7152 * g + 0.0722 * b > 0.179 ? '#0c0c0c' : '#ffffff';
}

/** Colourful enough to be the site's accent. Greys and near-whites are not. */
export const vivid = (hex) => isHex(hex) && toLch(hex)[1] >= 0.05;

/**
 * A colour as people paste it: #rrggbb, #rgb, or three numbers as TouchDesigner
 * shows a Color parameter (0 to 1), or as 0 to 255. Empty when it isn't one.
 */
export function parseColor(text) {
  const t = String(text ?? '').trim();
  let m = /^#?([0-9a-f]{6})$/i.exec(t);
  if (m) return `#${m[1].toLowerCase()}`;
  m = /^#([0-9a-f])([0-9a-f])([0-9a-f])$/i.exec(t);
  if (m) return `#${m.slice(1).map((c) => c + c).join('').toLowerCase()}`;
  const nums = t.replace(/^[([]\s*|\s*[)\]]$/g, '').split(/[\s,;]+/).filter(Boolean).map(Number);
  if (nums.length !== 3 || nums.some((n) => !Number.isFinite(n) || n < 0)) return '';
  const top = nums.some((n) => n > 1) ? 255 : 1;
  if (nums.some((n) => n > top)) return '';
  return hexOf(nums.map((n) => n / top));
}
