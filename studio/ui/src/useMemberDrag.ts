import { useLayoutEffect, useRef, type KeyboardEvent } from 'react';
import { groupMembers, moveMember, type Layout, type Menu } from './opCreate';
import { usePointerDrag } from './usePointerDrag';

interface Source { row: number; key: string; label: string; fixed: boolean }
interface Gap { slot: number; after: boolean }
interface Target extends Gap { row: number }
type Box = Pick<DOMRect, 'top' | 'left' | 'width' | 'height'>;

/** Two visual gaps can mean the same insertion at a line break. Keep the
 * marker on the line under the pointer, even when the last chip wraps. */
export function chipGap(boxes: Box[], x: number, y: number): Gap {
  let line = 0;
  for (const box of boxes) {
    const center = box.top + box.height / 2;
    if (box === boxes[0] || Math.abs(y - center) < Math.abs(y - line)) line = center;
  }
  let end = 0;
  for (const [index, box] of boxes.entries()) {
    if (line < box.top || line > box.top + box.height) continue;
    if (x < box.left + box.width / 2) return { slot: index, after: false };
    end = index + 1;
  }
  return { slot: end, after: end > 0 };
}

export function useMemberDrag(enabled: boolean, draft: Layout, menu: Menu, onArrange: (patch: Partial<Layout>) => void) {
  const panel = useRef<HTMLDivElement>(null);
  const focus = useRef<{ row: number; key: string; keyboard: boolean } | null>(null);
  useLayoutEffect(() => {
    const dest = focus.current;
    if (!dest) return;
    focus.current = null;
    const field = panel.current?.querySelector('[data-member-row="' + dest.row + '"]');
    const chip = Array.from(field?.querySelectorAll<HTMLElement>('[data-chip]') ?? [])
      .find(el => el.dataset.chip === dest.key);
    chip?.focus({ preventScroll: true });
    if (dest.keyboard) chip?.scrollIntoView({ block: 'nearest' });
  }, [draft.groups]);

  function place(from: number, key: string, to: number, slot: number, keyboard = false) {
    if (!enabled || panel.current?.closest('fieldset:disabled')) return;
    const patch = moveMember(draft, menu, from, key, to, slot);
    if (!patch) return;
    focus.current = { row: to, key, keyboard };
    onArrange(patch);
  }

  function keyDown(e: KeyboardEvent, row: number, key: string, index: number) {
    if (e.target !== e.currentTarget || !e.altKey || e.ctrlKey || e.metaKey || e.nativeEvent.isComposing) return;
    if (!['ArrowLeft', 'ArrowRight', 'ArrowUp', 'ArrowDown'].includes(e.key)) return;
    e.preventDefault();
    e.stopPropagation();
    if (e.key === 'ArrowLeft' || e.key === 'ArrowRight') {
      place(row, key, row, index + (e.key === 'ArrowLeft' ? -1 : 2), true);
    } else {
      const to = row + (e.key === 'ArrowUp' ? -1 : 1);
      const target = draft.groups[to];
      if (target) place(row, key, to, groupMembers(target[1], menu).length, true);
    }
  }

  const { drag, events } = usePointerDrag<Source, Target>(enabled, {
    start(e) {
      const el = e.target as Element;
      if (el.closest('button,fieldset:disabled')) return;
      const handle = el.closest<HTMLElement>('[data-chip]');
      const field = handle?.closest<HTMLElement>('[data-member-row]');
      if (!field || !handle) return;
      handle.focus({ preventScroll: true });
      const key = handle.dataset.chip!;
      return { handle, source: { row: Number(field.dataset.memberRow), key,
        label: handle.querySelector('span')?.textContent || key, fixed: handle.dataset.fixed === 'true' } };
    },
    locate({ panel, x, y }, source) {
      const hit = document.elementFromPoint(x, y);
      if (!hit || !panel.contains(hit) || hit.closest('.row-tools,.group-options')) return;
      const field = hit.closest('.editor-row')?.querySelector<HTMLElement>('[data-member-row]');
      if (!field) return;
      const row = Number(field.dataset.memberRow);
      if (source.fixed && source.row !== row) return;
      const chips = field.querySelectorAll<HTMLElement>('[data-chip]');
      if (!field.contains(hit) || hit.closest('.group-search')) return { row, slot: chips.length, after: true };
      return { row, ...chipGap(Array.from(chips, el => el.getBoundingClientRect()), x, y) };
    },
    scroll({ panel, y }) {
      // The sticky Save bar occupies the lower edge of Studio's viewport.
      const bounds = panel.getBoundingClientRect();
      const footer = panel.closest('.settings-editor')?.querySelector('.editor-actions');
      const bottom = Math.min(window.innerHeight, footer?.getBoundingClientRect().top ?? Infinity);
      if (y < 32 && bounds.top < 0) window.scrollBy(0, -10);
      else if (y > bottom - 32 && bounds.bottom > bottom) window.scrollBy(0, 10);
    },
    drop(source, target) {
      place(source.row, source.key, target.row, target.slot);
    },
  });
  return { panel, drag, events, keyDown };
}

export type MemberDrag = ReturnType<typeof useMemberDrag>;
