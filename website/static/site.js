// Starts the finder and wires up the page. Everything here is an extra: the
// pages work without it.
import { startFinder } from './js/finder.js';
import { dress } from './js/page.js';

const ctx = {};
startFinder(ctx);
dress(ctx);
