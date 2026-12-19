import { rope, pull, drawRope } from './wires.js';
import { clamp, isCalm } from './spring.js';

const N = 120;
const SAY = {
  placed: 'Drag the nodes or change Size and Mix. The middle COMP smooths the incoming signal.',
  stub: 'Same COMP, cooking off. The input, output and FamManifest remain. The processing network is gone. Replacement needs a matching source.',
  available: 'With a matching master, the family can rebuild the operator. Replace the stub to create a new COMP and reconnect the wires.',
  back: 'This example restores the saved controls on a new COMP. The family manifest determines what carries over.',
  updated: 'This example keeps Size, resets Mix to 0.50 and adds Falloff. Its ParRetain rule excludes Mix on update only.',
};

const el = (tag, cls, ...kids) => { const n = document.createElement(tag); if (cls) n.className = cls; n.append(...kids); return n; };
export default function patch(root) {
  let state = 'placed', alive = true, built = false, running = false, last = 0, clock = 3, W = 0, H = 0, view = 96;
  root.closest('.stub-example').hidden = false;
  const defaults = { Size: 0.46, Mix: 0.9, Falloff: 0.5 };
  const value = { ...defaults }, controls = {};
  let snapshot, updated = false;

  const node = (name, color, extra = []) => {
    const canvas = el('canvas'), title = el('p', 'node-name', el('b', '', name));
    const box = el('div', 'node', el('i', 'node-band'), el('div', 'node-view', canvas), title, ...extra);
    box.style.setProperty('--c', color);
    root.append(box);
    return { box, canvas, title, pen: canvas.getContext('2d'), color, x: 0, y: 0, w: 0, h: 0, wave: new Float32Array(N), shown: 1 };
  };
  const par = (name) => {
    const out = el('b', '', value[name].toFixed(2)), row = el('div', 'node-par', el('span', '', name), out);
    row.setAttribute('role', 'slider'); row.tabIndex = 0;
    row.setAttribute('aria-label', name); row.setAttribute('aria-valuemin', 0); row.setAttribute('aria-valuemax', 1);
    const set = (v) => {
      value[name] = clamp(v, 0, 1);
      out.textContent = value[name].toFixed(2);
      row.setAttribute('aria-valuenow', value[name].toFixed(2));
      row.style.setProperty('--v', value[name]);
      if (built && isCalm()) tick(0);
    };
    controls[name] = set;
    set(value[name]);
    row.addEventListener('pointerdown', (e) => {
      if (e.button || !alive) return;
      e.preventDefault(); e.stopPropagation(); row.focus({ preventScroll: true });
      row.setPointerCapture(e.pointerId);
      const from = e.clientX, start = value[name];
      const move = (m) => set(start + (m.clientX - from) / 170);
      const up = () => { row.removeEventListener('pointermove', move); row.removeEventListener('pointerup', up); row.removeEventListener('pointercancel', up); };
      row.addEventListener('pointermove', move); row.addEventListener('pointerup', up); row.addEventListener('pointercancel', up);
    });
    row.addEventListener('keydown', (e) => {
      const d = { ArrowRight: 0.02, ArrowUp: 0.02, ArrowLeft: -0.02, ArrowDown: -0.02 }[e.key];
      if (d && alive) { e.preventDefault(); set(value[name] + d); }
    });
    return row;
  };
  const source = node('noise1', '#8a8a8a');
  const pars = el('div', 'node-pars', par('Size'), par('Mix'));
  const added = el('div', 'node-added', par('Falloff'));
  const op = node('smooth1', '#86a8ff', [pars, added]);
  const inner = el('div', 'node-inner');
  op.title.after(inner);
  const status = el('span', 'node-status');
  op.canvas.after(status);
  const version = el('span');
  op.title.append(version);
  op.box.classList.add('node-ours');
  const end = node('out1', '#8a8a8a');
  const nodes = [source, op, end];
  const silent = el('span', 'node-status');
  end.canvas.after(silent);

  const wires = document.createElementNS('http://www.w3.org/2000/svg', 'svg');
  wires.setAttribute('class', 'patch-wires');
  root.prepend(wires);
  const ropes = [rope(wires, source, op), rope(wires, op, end)];
  const ends = (r) => [{ x: r.a.x + r.a.w, y: r.a.y + 4 + view / 2 }, { x: r.b.x, y: r.b.y + 4 + view / 2 }];

  const say = el('p'); say.setAttribute('aria-live', 'polite');
  const button = (text, act, primary) => { const b = el('button', `button${primary ? ' primary' : ''}`, text); b.type = 'button'; b.addEventListener('click', act); return b; };
  const actions = el('div', 'actions');
  root.append(el('div', 'patch-say', say, actions));

  function go(next, { quiet = false } = {}) {
    state = next;
    alive = state !== 'stub' && state !== 'available';
    if (state === 'stub') snapshot = { ...value };
    if (state === 'back') {
      for (const key of Object.keys(snapshot)) controls[key](snapshot[key]);
    }
    if (state === 'updated') {
      updated = true;
      controls.Mix(0.5);
      controls.Falloff(defaults.Falloff);
    }
    if (state === 'placed' && !quiet) {
      updated = false;
      for (const key of Object.keys(defaults)) controls[key](defaults[key]);
    }
    root.dataset.state = state;
    say.textContent = SAY[next];
    op.box.classList.toggle('is-stub', !alive);
    version.textContent = !alive ? '<STUB>' : updated ? 'Updated' : 'COMP';
    inner.textContent = alive ? 'in1 / smooth / out1 + FamManifest' : 'in1 / out1 + FamManifest';
    status.textContent = alive ? '' : 'Cooking off';
    silent.textContent = alive ? '' : 'No signal';
    pars.inert = !alive;
    added.inert = !alive || !updated;
    added.classList.toggle('is-in', updated);
    const focus = actions.contains(document.activeElement);
    if (!alive) {
      actions.replaceChildren(state === 'stub'
        ? button('Use example master', () => go('available'), true)
        : button('Replace stub', () => go('back'), true));
    } else {
      actions.replaceChildren(button('Create stub', () => go('stub'), true),
        updated ? button('Reset example', () => go('placed')) : button('Update', () => go('updated')));
    }
    if (focus) actions.firstChild.focus({ preventScroll: true });
    if (!quiet && !isCalm()) {
      if (state === 'updated' || state === 'back') {

        op.canvas.parentElement.animate([{ transform: 'translateY(-101%)' }, { transform: 'none' }], { duration: 560, easing: 'cubic-bezier(.2,.7,0,1)' });
        version.animate([{ transform: 'translateY(-120%)' }, { transform: 'none' }], { duration: 560, easing: 'cubic-bezier(.2,.7,0,1)' });
      }
      const kick = next === 'stub' ? 5 : -7;
      ropes.forEach((r) => r.points.forEach((p, i) => { p.py += kick * Math.sin((Math.PI * i) / (r.points.length - 1)); }));
    }
    requestAnimationFrame(() => { size(); if (isCalm()) settle(); });
    wake();
  }

  function arrange() {
    W = root.clientWidth; H = root.clientHeight;
    size();
    const room = H - Math.max(W > 760 ? 130 : 235, root.querySelector('.patch-say').offsetHeight);
    if (W > 640) {
      const gap = (W - source.w - op.w - end.w) / 4;
      source.x = gap; op.x = gap * 2 + source.w; end.x = W - gap - end.w;
      source.y = room * 0.22; op.y = room * 0.13; end.y = room * 0.4;
    } else {
      const gap = Math.max(8, (room - source.h - op.h - end.h - 38) / 4);
      source.x = 16; op.x = W / 2 - op.w / 2; end.x = W - end.w - 16;
      source.y = gap; op.y = source.y + source.h + gap; end.y = op.y + op.h + 38 + gap;
    }
    nodes.forEach(put);
    ropes.forEach((r) => {
      const [a, b] = ends(r);
      r.long = Math.hypot(b.x - a.x, b.y - a.y) * 1.06 + 22;
      r.points.forEach((p, i) => { const t = i / (r.points.length - 1); p.x = p.px = a.x + (b.x - a.x) * t; p.y = p.py = a.y + (b.y - a.y) * t + Math.sin(Math.PI * t) * 20; });
    });
    wires.setAttribute('viewBox', `0 0 ${W} ${H}`);
    settle();
  }
  function size() {
    view = source.canvas.parentElement.offsetHeight || view;
    for (const n of nodes) {
      n.w = n.box.offsetWidth; n.h = n.box.offsetHeight;
      const r = Math.min(2, devicePixelRatio || 1), w = Math.round(n.w * r), h = Math.round(view * r);
      if (n.canvas.width !== w || n.canvas.height !== h) { n.canvas.width = w; n.canvas.height = h; }
    }
  }
  const put = (n) => { n.box.style.transform = `translate(${n.x.toFixed(1)}px, ${n.y.toFixed(1)}px)`; };
  for (const n of nodes) {
    n.box.addEventListener('pointerdown', (e) => {
      if (e.button || (e.pointerType === 'touch' && e.target.closest('.node-par'))) return;
      e.preventDefault();
      n.box.setPointerCapture(e.pointerId); n.box.classList.add('is-held');
      const dx = e.clientX - n.x, dy = e.clientY - n.y, floor = H - root.querySelector('.patch-say').offsetHeight;
      const move = (m) => {
        n.x = clamp(m.clientX - dx, 6, W - n.w - 6); n.y = clamp(m.clientY - dy, 6, Math.max(6, floor - n.h));
        put(n);
        ropes.forEach((r) => { if (r.a === n || r.b === n) { const [a, b] = ends(r); r.long = Math.hypot(b.x - a.x, b.y - a.y) * 1.06 + 22; } });
        if (isCalm()) settle(); else wake();
      };
      const up = () => { n.box.classList.remove('is-held'); for (const k of ['pointerup', 'pointercancel']) n.box.removeEventListener(k, up); n.box.removeEventListener('pointermove', move); };
      n.box.addEventListener('pointermove', move);
      for (const k of ['pointerup', 'pointercancel']) n.box.addEventListener(k, up);
    });
  }

  function waves() {
    for (let i = 0; i < N; i++) {
      const x = i / N, t = clock;
      source.wave[i] = 0.5 * Math.sin(x * 7 + t * 0.9) + 0.26 * Math.sin(x * 17 - t * 1.3 + 1) + 0.2 * Math.sin(x * 43 + t * 2.1) + 0.15 * Math.sin(x * 71 - t * 2.7);
    }
    if (!alive) return;
    const r = Math.round(value.Size * 22), fall = added.classList.contains('is-in') ? value.Falloff * 1.8 : 0;
    for (let i = 0; i < N; i++) {
      let sum = 0, n = 0;
      for (let k = -r; k <= r; k++) { const w = 1 - Math.abs(k) / (r + 1), j = clamp(i + k, 0, N - 1); sum += source.wave[j] * w; n += w; }
      const soft = sum / n, shape = Math.sin((Math.PI * (i + 0.5)) / N) ** fall;
      op.wave[i] = (source.wave[i] + (soft - source.wave[i]) * value.Mix) * shape;
    }
    end.wave.set(op.wave);
  }
  function drawNode(n, dt) {
    const on = n === source || alive ? 1 : 0;
    n.shown += (on - n.shown) * (isCalm() ? 1 : 1 - Math.exp(-dt * 9));
    const { pen, canvas } = n, { width: w, height: h } = canvas, s = w / Math.max(1, n.w);
    pen.clearRect(0, 0, w, h);
    if (!on) return;
    pen.beginPath();
    for (let i = 0; i < N; i++) pen[i ? 'lineTo' : 'moveTo']((i / (N - 1)) * w, h / 2 - n.wave[i] * h * 0.4 * n.shown);
    pen.strokeStyle = n.color === '#8a8a8a' ? '#c9c9c9' : n.color; pen.lineWidth = 2 * s; pen.lineJoin = 'round';
    pen.globalAlpha = 0.25 + 0.75 * n.shown;
    pen.stroke(); pen.globalAlpha = 1;
  }
  function tick(dt) {
    clock += dt;
    waves();
    nodes.forEach((n) => drawNode(n, dt || 1));
    for (let left = dt; left > 1e-5; left -= 1 / 120) ropes.forEach((r) => pull(r, 1 / 120, ends));
    ropes.forEach((r) => drawRope(r, clock, alive));
  }
  function settle() { for (let i = 0; i < 260; i++) ropes.forEach((r) => pull(r, 1 / 120, ends)); tick(0); }

  let seen = false, left = false;
  function frame(now) {
    if (!running) return;
    tick(last ? Math.min(0.05, (now - last) / 1000) : 0);
    last = now;
    requestAnimationFrame(frame);
  }
  function wake() { if (running || !seen || left || isCalm() || document.hidden) return; running = true; last = 0; requestAnimationFrame(frame); }
  const eye = new IntersectionObserver(([e]) => { seen = e.isIntersecting; if (seen) wake(); else running = false; });
  const shape = new ResizeObserver(() => { if (Math.abs(root.clientWidth - W) > 1) arrange(); });
  const tab = () => { if (document.hidden) running = false; else wake(); };
  built = true;
  go('placed', { quiet: true });
  arrange();
  document.fonts?.ready.then(() => { if (!left) arrange(); });
  eye.observe(root); shape.observe(root); document.addEventListener('visibilitychange', tab);
  return () => { left = true; running = false; eye.disconnect(); shape.disconnect(); document.removeEventListener('visibilitychange', tab); };
}
