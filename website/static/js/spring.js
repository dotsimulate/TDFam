// Damped springs. Everything that moves on the site moves on one of these, so
// it can be interrupted half way and carry on from where it is.
const calm = typeof matchMedia === 'function' ? matchMedia('(prefers-reduced-motion: reduce)') : { matches: false };
export const isCalm = () => calm.matches;

export class Spring {
  /** hz: how quick. damp: 1 settles without overshoot, less than 1 bounces a little. */
  constructor(x = 0, hz = 2.6, damp = 0.86) {
    this.x = this.to = x; this.v = 0;
    const w = 2 * Math.PI * hz;
    this.k = w * w; this.c = 2 * damp * w;
  }
  step(dt) {
    if (calm.matches) { this.x = this.to; this.v = 0; return this.x; }
    for (let left = Math.min(dt, 0.1); left > 1e-6;) {
      const h = Math.min(left, 1 / 120);
      this.v += ((this.to - this.x) * this.k - this.v * this.c) * h;
      this.x += this.v * h;
      left -= h;
    }
    if (Math.abs(this.to - this.x) < this.rest && Math.abs(this.v) < this.rest * 10) { this.x = this.to; this.v = 0; }
    return this.x;
  }
  jump(x) { this.x = this.to = x; this.v = 0; return this; }
  get still() { return this.x === this.to && this.v === 0; }
}
Spring.prototype.rest = 0.0005;

export const px = (x, hz, damp) => Object.assign(new Spring(x, hz, damp), { rest: 0.04 });
export const clamp = (v, a, b) => Math.min(b, Math.max(a, v));
export const mix = (a, b, t) => a + (b - a) * t;
