import { useEffect, useRef, useState, type MouseEvent, type PointerEvent } from 'react';

export interface Point { panel: HTMLDivElement; x: number; y: number }
interface Gestures<S, T> {
  start: (event: PointerEvent<HTMLDivElement>) => { handle: HTMLElement; source: S } | undefined;
  locate: (point: Point, source: S) => T | undefined;
  drop: (source: S, target: T) => void;
  scroll: (point: Point) => void;
}

/** Native HTML drags can escape the Web Render TOP into the TD network.
 * Capture one pointer, keep clicks intact and commit only at release. */
export function usePointerDrag<S, T>(enabled: boolean, { start, locate, drop, scroll }: Gestures<S, T>) {
  const pointer = useRef<{ id: number; startX: number; startY: number; source: S; point?: Point } | null>(null);
  const suppressClick = useRef(false);
  const [drag, show] = useState<{ source: S; target?: T; x: number; y: number } | null>(null);
  const cancel = () => { pointer.current = null; show(null); };
  const moving = !!drag;
  useEffect(() => {
    if (!enabled) cancel();
  }, [enabled]);

  function draw(point: Point, source: S) {
    show({ source, target: locate(point, source), x: point.x, y: point.y });
  }

  useEffect(() => {
    if (!moving) return;
    const escape = (e: KeyboardEvent) => {
      if (e.key !== 'Escape') return;
      e.preventDefault();
      e.stopPropagation();
      cancel();
    };
    // A held pointer at the edge should keep scrolling. Recompute the drop
    // target even if the pointer stays still or the user spins the wheel.
    const scrolled = () => {
      const current = pointer.current;
      if (current?.point) draw(current.point, current.source);
    };
    let frame: number;
    const tick = () => {
      if (!pointer.current?.point) return;
      scroll(pointer.current.point);
      frame = requestAnimationFrame(tick);
    };
    frame = requestAnimationFrame(tick);
    window.addEventListener('keydown', escape, true);
    window.addEventListener('blur', cancel);
    window.addEventListener('scroll', scrolled, true);
    return () => {
      cancelAnimationFrame(frame);
      window.removeEventListener('keydown', escape, true);
      window.removeEventListener('blur', cancel);
      window.removeEventListener('scroll', scrolled, true);
    };
  }, [moving]);

  function down(e: PointerEvent<HTMLDivElement>) {
    if (!e.isPrimary || e.button !== 0) return;
    suppressClick.current = false;
    if (!enabled) return;
    const hit = start(e);
    if (!hit) return;
    hit.handle.setPointerCapture(e.pointerId);
    pointer.current = { id: e.pointerId, startX: e.clientX, startY: e.clientY, source: hit.source };
  }

  function motion(e: PointerEvent<HTMLDivElement>) {
    const from = pointer.current;
    if (!from || e.pointerId !== from.id) return;
    if (!from.point && Math.hypot(e.clientX - from.startX, e.clientY - from.startY) < 5) return;
    suppressClick.current = true;
    from.point = { panel: e.currentTarget, x: e.clientX, y: e.clientY };
    draw(from.point, from.source);
  }

  function up(e: PointerEvent<HTMLDivElement>) {
    const from = pointer.current;
    if (!from || e.pointerId !== from.id) return;
    cancel();
    if (!from.point || !enabled) return;
    const target = locate({ panel: e.currentTarget, x: e.clientX, y: e.clientY }, from.source);
    if (target !== undefined) drop(from.source, target);
  }

  function lost(e: PointerEvent<HTMLDivElement>) {
    if (pointer.current?.id === e.pointerId) cancel();
  }

  function click(e: MouseEvent) {
    if (suppressClick.current && e.detail) e.stopPropagation();
    suppressClick.current = false;
  }

  return { drag, events: { onPointerDown: down, onPointerMove: motion, onPointerUp: up,
    onPointerCancel: lost, onLostPointerCapture: lost, onClickCapture: click } };
}
