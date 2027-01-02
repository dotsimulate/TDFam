import { useEffect, useLayoutEffect, useRef, useState, type CSSProperties } from 'react';

/** Position Studio's in-page dropdowns inside the visible Web Render area.
 * Scrolling the list itself must leave it open, including during keyboard navigation. */
export function useChoiceList() {
  const [open, setOpen] = useState<{ style: CSSProperties; index: number } | null>(null);
  const list = useRef<HTMLUListElement>(null);

  useLayoutEffect(() => {
    const menu = list.current;
    if (!menu || !open) return;
    const entry = menu.children[open.index] as HTMLElement | undefined;
    if (!entry) return;
    const end = entry.offsetTop + entry.offsetHeight;
    if (entry.offsetTop < menu.scrollTop) menu.scrollTop = entry.offsetTop;
    else if (end > menu.scrollTop + menu.clientHeight) menu.scrollTop = end - menu.clientHeight;
  }, [open]);

  useEffect(() => {
    if (!open) return;
    const close = (e: Event) => {
      if (e.target === list.current) return;
      setOpen(null);
    };
    window.addEventListener('scroll', close, true);
    window.addEventListener('resize', close);
    return () => {
      window.removeEventListener('scroll', close, true);
      window.removeEventListener('resize', close);
    };
  }, [open]);

  function show(element: HTMLElement, index = -1, matchWidth = true) {
    const box = element.getBoundingClientRect();
    const below = window.innerHeight - box.bottom - 10;
    const above = box.top - 10;
    const up = below < 240 && above > below;
    const width = document.documentElement.clientWidth;
    const right = matchWidth ? box.left + box.width / 2 > width / 2 : width - box.left < 180 && box.right > width / 2;
    const available = (right ? box.right : width - box.left) - 8;
    setOpen({ index, style: {
      ...(up ? { bottom: window.innerHeight - box.top + 2 } : { top: box.bottom + 2 }),
      ...(right ? { right: window.innerWidth - box.right } : { left: box.left }),
      maxHeight: Math.min(240, up ? above : below), minWidth: Math.min(available, matchWidth ? box.width : 140),
      maxWidth: available, overflowWrap: 'anywhere',
    } });
  }

  return { open, setOpen, list, show };
}
