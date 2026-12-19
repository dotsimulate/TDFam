// The site's one accent is always a family's colour: the tab picked in OP Create,
// the family page you're on, or the one picked for this visit. A small script in
// each page's <head> applies the stored one before anything is drawn.
import { vivid } from './color.js';

const KEY = 'tdxfam-accent';

export function storedAccent() {
  try { return JSON.parse(sessionStorage.getItem(KEY)); } catch { return null; }
}

/** Repaint the accent. keep: remember it for the rest of the visit. Greys are ignored. */
export function setAccent(hex, id, { keep = true } = {}) {
  if (!vivid(hex)) return false;
  document.documentElement.style.setProperty('--a', hex);
  if (keep) try { sessionStorage.setItem(KEY, JSON.stringify({ c: hex, id })); } catch { /* private mode */ }
  return true;
}
