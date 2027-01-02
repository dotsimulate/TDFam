const svg = (tag, cls) => { const n = document.createElementNS('http://www.w3.org/2000/svg', tag); if (cls) n.setAttribute('class', cls); return n; };

export function rope(wires, a, b) {
  const line = svg('path', 'wire'), flow = svg('path', 'wire-flow');
  wires.append(line, flow);
  return { a, b, line, flow, points: Array.from({ length: 15 }, () => ({ x: 0, y: 0, px: 0, py: 0 })), long: 100 };
}

export function pull(r, dt, ends) {
  const pts = r.points, [a, b] = ends(r), seg = r.long / (pts.length - 1), g = 1500 * dt * dt;
  for (let i = 1; i < pts.length - 1; i++) { const p = pts[i], vx = (p.x - p.px) * 0.982, vy = (p.y - p.py) * 0.982; p.px = p.x; p.py = p.y; p.x += vx; p.y += vy + g; }
  for (let k = 0; k < 14; k++) {
    Object.assign(pts[0], a); Object.assign(pts[pts.length - 1], b);
    for (let i = 1; i < pts.length; i++) {
      const p = pts[i - 1], q = pts[i], dx = q.x - p.x, dy = q.y - p.y, d = Math.hypot(dx, dy) || 1, off = (d - seg) / d / 2;
      p.x += dx * off; p.y += dy * off; q.x -= dx * off; q.y -= dy * off;
    }
  }
  Object.assign(pts[0], a); Object.assign(pts[pts.length - 1], b);
}
export function drawRope(r, clock, alive) {
  const p = r.points;
  let d = `M${p[0].x.toFixed(1)} ${p[0].y.toFixed(1)}`;
  for (let k = 1; k < p.length - 1; k++) d += `Q${p[k].x.toFixed(1)} ${p[k].y.toFixed(1)} ${((p[k].x + p[k + 1].x) / 2).toFixed(1)} ${((p[k].y + p[k + 1].y) / 2).toFixed(1)}`;
  d += `L${p[p.length - 1].x.toFixed(1)} ${p[p.length - 1].y.toFixed(1)}`;
  r.line.setAttribute('d', d); r.flow.setAttribute('d', d);
  r.flow.style.strokeDashoffset = `${-clock * 70}`;
  r.flow.style.opacity = alive ? 1 : 0;
}
