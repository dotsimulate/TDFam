// The page's one accent is the open family's tab color, as on the website
// (website/static/js/color.js on website-redesign). Tab colors sit behind white text in
// TouchDesigner, so many are too dark to draw with on a dark page: glow() keeps the hue
// and lifts the rest, in OKLCH.
import type { RGB } from './studio';

/** The accent when no family is open: the website's default. */
export const NEUTRAL = '#9175dc';

const toLinear = (v: number) => (v <= 0.04045 ? v / 12.92 : ((v + 0.055) / 1.055) ** 2.4);
const toScreen = (v: number) => (v <= 0.0031308 ? v * 12.92 : 1.055 * v ** (1 / 2.4) - 0.055);
const clamp = (v: number) => Math.min(1, Math.max(0, v));

export const hexOf = (c: number[]) => '#' + c.map(v => Math.round(clamp(v) * 255).toString(16).padStart(2, '0')).join('');
const channels = (hex: string) => (hex.slice(1).match(/../g) ?? []).map(h => parseInt(h, 16) / 255);

/** A color as people paste it, or empty: #rrggbb, #rgb, or the three numbers of a Color parameter
 * (0 to 1, or 0 to 255). The same rules as the website's listing form. */
export function parseColor(text: string) {
  const t = text.trim();
  const full = /^#?([0-9a-f]{6})$/i.exec(t);
  if (full) return '#' + full[1].toLowerCase();
  const short = /^#([0-9a-f])([0-9a-f])([0-9a-f])$/i.exec(t);
  if (short) return '#' + short.slice(1).map(c => c + c).join('').toLowerCase();
  const numbers = t.replace(/^[([]\s*|\s*[)\]]$/g, '').split(/[\s,;]+/).filter(Boolean).map(Number);
  if (numbers.length !== 3 || numbers.some(n => !Number.isFinite(n) || n < 0)) return '';
  const top = numbers.some(n => n > 1) ? 255 : 1;
  return numbers.some(n => n > top) ? '' : hexOf(numbers.map(n => n / top));
}

export type HSV = [hue: number, saturation: number, value: number];

/** Hue in degrees, saturation and value from 0 to 1 */
export function toHsv(hex: string): HSV {
  const [r, g, b] = channels(hex);
  const v = Math.max(r, g, b), d = v - Math.min(r, g, b);
  const h = !d ? 0 : v === r ? ((g - b) / d + 6) % 6 : v === g ? (b - r) / d + 2 : (r - g) / d + 4;
  return [h * 60, v && d / v, v];
}

export function fromHsv([h, s, v]: HSV) {
  return hexOf([5, 3, 1].map(n => {
    const k = (n + h / 60) % 6;
    return v - v * s * Math.max(0, Math.min(k, 4 - k, 1));
  }));
}

function toLch(hex: string): [number, number, number] {
  const [r, g, b] = channels(hex).map(toLinear);
  const l = Math.cbrt(0.4122214708 * r + 0.5363325363 * g + 0.0514459929 * b);
  const m = Math.cbrt(0.2119034982 * r + 0.6806995451 * g + 0.1073969566 * b);
  const s = Math.cbrt(0.0883024619 * r + 0.2817188376 * g + 0.6299787005 * b);
  const L = 0.2104542553 * l + 0.793617785 * m - 0.0040720468 * s;
  const A = 1.9779984951 * l - 2.428592205 * m + 0.4505937099 * s;
  const B = 0.0259040371 * l + 0.7827717662 * m - 0.808675766 * s;
  return [L, Math.hypot(A, B), Math.atan2(B, A)];
}

function fromLch(L: number, C: number, h: number) {
  const A = C * Math.cos(h), B = C * Math.sin(h);
  const l = (L + 0.3963377774 * A + 0.2158037573 * B) ** 3;
  const m = (L - 0.1055613458 * A - 0.0638541728 * B) ** 3;
  const s = (L - 0.0894841775 * A - 1.291485548 * B) ** 3;
  return [
    4.0767416621 * l - 3.3077115913 * m + 0.2309699292 * s,
    -1.2684380046 * l + 2.6097574011 * m - 0.3413193965 * s,
    -0.0041960863 * l - 0.7034186147 * m + 1.707614701 * s,
  ];
}

/** The nearest screen color: gives up chroma before it gives up lightness. */
function lch(L: number, C: number, h: number) {
  let c = C;
  for (let i = 0; i < 40; i++) {
    const out = fromLch(L, c, h);
    if (out.every(v => v > -0.002 && v < 1.002)) return hexOf(out.map(v => toScreen(clamp(v))));
    c *= 0.95;
  }
  return hexOf(fromLch(L, 0, h).map(toScreen));
}

/** A tab color you can read on a near-black page. Black and grey tabs read as white. */
export function glow(hex: string) {
  const [L, C, h] = toLch(hex);
  if (C < 0.02) return L < 0.7 ? '#f0f0f0' : hex;
  const violet = Math.max(0, Math.cos(h - 5.2));        // blues and violets hold more color lower down
  const floor = 0.735 - 0.1 * violet;
  if (L >= floor) return hex;
  return lch(floor, Math.min(0.21, Math.max(0.1, C * 1.75)), h);
}

/** Black or white, whichever reads better on this color. */
export function inkOn(hex: string) {
  const [r, g, b] = channels(hex).map(toLinear);
  return 0.2126 * r + 0.7152 * g + 0.0722 * b > 0.179 ? '#0c0c0c' : '#ffffff';
}

/** Paint the page in a family's color: --tab is the color itself, --a the readable accent. */
export function applyAccent(color: RGB | null | undefined) {
  const style = document.documentElement?.style;
  if (!style) return;
  const tab = color ? hexOf(color) : NEUTRAL;
  const accent = color ? glow(tab) : NEUTRAL;
  const dark = inkOn(tab) !== '#ffffff';
  style.setProperty('--tab', tab);
  // TouchDesigner draws light text on every tab. Pale tabs get dark text here, so the name reads.
  style.setProperty('--tab-text', dark ? '#111113' : '#f4f4f6');
  style.setProperty('--tab-shadow', dark ? 'none' : '0 1px 2px #0008');
  style.setProperty('--a', accent);
  style.setProperty('--a-ink', inkOn(accent));
}
