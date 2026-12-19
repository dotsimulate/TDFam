import type { Menu, MenuItem } from './opCreate';
import { usePointerDrag } from './usePointerDrag';

interface Source { id: string; header: boolean }
interface Target { name: string; position?: number; before?: string; column?: 'left' | 'right' }

export function useMenuDrag(enabled: boolean, menu: Menu, custom: boolean,
  move: (item: MenuItem, group: string, index?: number) => void, reorder: (from: string, to: string) => void) {
  return usePointerDrag<Source, Target>(enabled, {
    start(e) {
      if (e.pointerType === 'touch') return;
      const handle = (e.target as HTMLElement).closest<HTMLElement>('[data-op-id],[data-group-handle]');
      if (!handle) return;
      const header = handle.dataset.groupHandle !== undefined;
      const id = header ? handle.dataset.groupHandle : handle.dataset.opId;
      if (id) return { handle, source: { id, header } };
    },
    locate({ panel, x, y }, from) {
      const col = document.elementFromPoint(x, y)?.closest<HTMLElement>('[data-group]');
      if (!col || !panel.contains(col)) return;
      const name = col.dataset.group!;
      if (from.header) {
        if (!name || name === from.id) return;
        const at = (key: string) => menu.columns.findIndex(c => c.name === key);
        return { name, column: at(from.id) < at(name) ? 'right' : 'left' };
      }
      const item = menu.items.find(i => i.op.id === from.id);
      if (!item || (item.op.group && item.group !== name)) return;
      const automatic = menu.columns.find(c => c.name === name)?.automatic;
      if (!name || ((!custom || automatic) && item.group !== name)) return { name };
      const entries = Array.from(col.querySelectorAll<HTMLElement>('[data-op-id]'))
        .filter(el => el.dataset.opId !== from.id);
      const before = entries.findIndex(el => {
        const rect = el.getBoundingClientRect();
        return y < rect.top + rect.height / 2;
      });
      return before < 0 ? { name, position: entries.length } :
        { name, position: before, before: entries[before].dataset.opId };
    },
    scroll({ panel, x, y }) {
      const rect = panel.getBoundingClientRect();
      const step = (x: number, start: number, end: number) => x < start + 24 ? -12 : x > end - 24 ? 12 : 0;
      panel.scrollBy(step(x, rect.left, rect.right), step(y, rect.top, rect.bottom));
    },
    drop(from, target) {
      if (from.header) reorder(from.id, target.name);
      else {
        const item = menu.items.find(i => i.op.id === from.id);
        if (item) move(item, target.name, target.position);
      }
    },
  });
}
