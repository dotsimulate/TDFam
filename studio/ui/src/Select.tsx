import { useEffect, useLayoutEffect, useRef, useState, type CSSProperties, type KeyboardEvent } from 'react';

export interface Choice {
  value: string;
  label: string;
  disabled?: boolean;
}

interface SelectProps {
  value: string;
  choices: Choice[];
  onChange: (value: string) => void;
  'aria-label': string;
  /** shown when the value is none of the choices */
  placeholder?: string;
  className?: string;
  disabled?: boolean;
  title?: string;
}

/**
 * A drop-down drawn by the page. TouchDesigner's browser renders off screen and does not
 * show the popup of a native <select>, so the list is an element like everything else.
 */
export function Select(p: SelectProps) {
  const [open, setOpen] = useState<{ style: CSSProperties; index: number } | null>(null);
  const button = useRef<HTMLButtonElement>(null);
  const list = useRef<HTMLUListElement>(null);
  const current = p.choices.find(c => c.value === p.value);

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
      if (e.type === 'scroll' && (e.target as HTMLElement).closest?.('.choices')) return;
      setOpen(null);
    };
    window.addEventListener('scroll', close, true);
    window.addEventListener('resize', close);
    return () => {
      window.removeEventListener('scroll', close, true);
      window.removeEventListener('resize', close);
    };
  }, [open]);

  const show = () => {
    const box = button.current!.getBoundingClientRect();
    const index = p.choices.findIndex(c => c.value === p.value);
    const below = window.innerHeight - box.bottom - 10;
    const above = box.top - 10;
    const up = below < 240 && above > below;
    const right = box.left + box.width / 2 > window.innerWidth / 2;
    setOpen({ index, style: {
      ...(up ? { bottom: window.innerHeight - box.top + 2 } : { top: box.bottom + 2 }),
      ...(right ? { right: window.innerWidth - box.right } : { left: box.left }),
      maxHeight: Math.min(240, up ? above : below), minWidth: box.width,
      maxWidth: (right ? box.right : window.innerWidth - box.left) - 8, overflowWrap: 'anywhere',
    } });
  };

  const pick = (choice: Choice) => {
    if (choice.disabled) return;
    setOpen(null);
    if (choice.value !== p.value) p.onChange(choice.value);
  };

  const step = (from: number, by: number) => {
    const n = p.choices.length;
    for (let i = 1; i <= n; i++) {
      const index = (from + by * i + n * 2) % n;
      if (!p.choices[index].disabled) return index;
    }
    return from;
  };

  const onKeyDown = (e: KeyboardEvent<HTMLButtonElement>) => {
    if (e.key === 'ArrowDown' || e.key === 'ArrowUp') {
      e.preventDefault();
      if (!open) show();
      else setOpen({ ...open, index: step(open.index, e.key === 'ArrowDown' ? 1 : -1) });
    } else if ((e.key === 'Enter' || e.key === ' ') && open) {
      e.preventDefault();
      const choice = p.choices[open.index];
      if (choice) pick(choice);
      else setOpen(null);
    } else if (e.key === 'Escape' && open) {
      e.preventDefault();
      setOpen(null);
    } else if (e.key === 'Tab') setOpen(null);
  };

  return (
    <>
      <button ref={button} type="button" className={`select ${p.className ?? ''}`} disabled={p.disabled}
        title={p.title} aria-label={p['aria-label']} aria-haspopup="listbox" aria-expanded={!!open}
        onClick={() => open ? setOpen(null) : show()} onBlur={() => setOpen(null)} onKeyDown={onKeyDown}>
        <span>{current?.label ?? p.placeholder ?? p.value}</span>
        <span className="chevron" aria-hidden>▾</span>
      </button>
      {open && (
        <ul className="suggestions choices" role="listbox" ref={list} style={open.style}>
          {p.choices.map((c, i) => (
            <li key={c.value} role="option" aria-selected={c.value === p.value} aria-disabled={c.disabled || undefined}
              className={[i === open.index && 'active', c.value === p.value && 'chosen', c.disabled && 'disabled']
                .filter(Boolean).join(' ')}
              onMouseDown={e => { e.preventDefault(); pick(c); }}>{c.label}</li>
          ))}
        </ul>
      )}
    </>
  );
}
