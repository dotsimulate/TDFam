import { useEffect, useRef, useState, type MouseEvent, type PointerEvent } from 'react';
import type { Menu, MenuItem } from './opCreate';

interface Drag {
  pointer: number;
  startX: number;
  startY: number;
  source: string;
  header: boolean;
  moving: boolean;
}
interface Target { name: string; position?: number; before?: string; column?: 'left' | 'right' }

/** TouchDesigner's embedded browser can hand native HTML drag events to the network.
 * Capture a pointer instead. Only commit the final drop, never the intermediate hovers. */
export function useMenuDrag(enabled: boolean, menu: Menu, custom: boolean,
  move: (item: MenuItem, group: string, index?: number) => void, reorder: (from: string, to: string) => void) {
  const pointer = useRef<Drag | null>(null);
  const suppressClick = useRef(false);
  const [drag, show] = useState<{ source: string; header: boolean; target?: Target } | null>(null);
  const cancel = () => { pointer.current = null; show(null); };
  const moving = !!drag;
  useEffect(() => {
    if (!enabled) cancel();
  }, [enabled]);
  // A column handle need not have keyboard focus while it holds the pointer.
  useEffect(() => {
    if (!moving) return;
    const escape = (e: KeyboardEvent) => {
      if (e.key !== 'Escape') return;
      e.preventDefault();
      e.stopPropagation();
      cancel();
    };
    window.addEventListener('keydown', escape, true);
    window.addEventListener('blur', cancel);
    return () => {
      window.removeEventListener('keydown', escape, true);
      window.removeEventListener('blur', cancel);
    };
  }, [moving]);

  function down(e: PointerEvent<HTMLDivElement>) {
    suppressClick.current = false;
    if (!enabled || e.button !== 0 || !e.isPrimary || e.pointerType === 'touch') return;
    const handle = (e.target as HTMLElement).closest<HTMLElement>('[data-op-id],[data-group-handle]');
    if (!handle) return;
    const header = handle.dataset.groupHandle !== undefined;
    const source = header ? handle.dataset.groupHandle : handle.dataset.opId;
    if (!source) return;
    handle.setPointerCapture(e.pointerId);
    pointer.current = { pointer: e.pointerId, startX: e.clientX, startY: e.clientY, source, header, moving: false };
  }

  function destination(e: PointerEvent<HTMLDivElement>, from: Drag): Target | undefined {
    const col = document.elementFromPoint(e.clientX, e.clientY)?.closest<HTMLElement>('[data-group]');
    if (!col || !e.currentTarget.contains(col)) return;
    const name = col.dataset.group!;
    if (from.header) {
      if (!name || name === from.source) return;
      const at = (key: string) => menu.columns.findIndex(c => c.name === key);
      return { name, column: at(from.source) < at(name) ? 'right' : 'left' };
    }
    const item = menu.items.find(i => i.op.id === from.source);
    if (!item || (item.op.group && item.group !== name)) return;
    const automatic = menu.columns.find(c => c.name === name)?.automatic;
    if (!name || ((!custom || automatic) && item.group !== name)) return { name };
    const entries = Array.from(col.querySelectorAll<HTMLElement>('[data-op-id]'))
      .filter(el => el.dataset.opId !== from.source);
    const before = entries.findIndex(el => {
      const rect = el.getBoundingClientRect();
      return e.clientY < rect.top + rect.height / 2;
    });
    return before < 0 ? { name, position: entries.length } :
      { name, position: before, before: entries[before].dataset.opId };
  }

  function motion(e: PointerEvent<HTMLDivElement>) {
    const from = pointer.current;
    if (!from || e.pointerId !== from.pointer) return;
    if (!from.moving && Math.hypot(e.clientX - from.startX, e.clientY - from.startY) < 5) return;
    from.moving = suppressClick.current = true;
    const panel = e.currentTarget;
    const rect = panel.getBoundingClientRect();
    const step = (x: number, start: number, end: number) => x < start + 24 ? -12 : x > end - 24 ? 12 : 0;
    panel.scrollBy(step(e.clientX, rect.left, rect.right), step(e.clientY, rect.top, rect.bottom));
    show({ source: from.source, header: from.header, target: destination(e, from) });
  }

  function up(e: PointerEvent<HTMLDivElement>) {
    const from = pointer.current;
    if (!from || e.pointerId !== from.pointer) return;
    cancel();
    if (!from.moving || !enabled) return;
    const target = destination(e, from);
    if (!target) return;
    if (from.header) reorder(from.source, target.name);
    else {
      const item = menu.items.find(i => i.op.id === from.source);
      if (item) move(item, target.name, target.position);
    }
  }

  function click(e: MouseEvent) {
    if (suppressClick.current && e.detail) e.stopPropagation();
    suppressClick.current = false;
  }

  return { drag, events: { onPointerDown: down, onPointerMove: motion, onPointerUp: up,
    onPointerCancel: cancel, onLostPointerCapture: cancel, onClickCapture: click } };
}
