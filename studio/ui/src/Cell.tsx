import { useEffect, useRef, useState, type ClipboardEvent, type FocusEvent, type KeyboardEvent } from 'react';

interface CellProps {
  name: string;
  value: string;
  placeholder: string;
  /** the placeholder is the value in use (shown in italic) instead of a gap */
  derived?: boolean;
  disabled?: boolean;
  /** names to choose from while typing, any other text is fine too */
  suggestions?: string[];
  /** changes whenever TouchDesigner answered an edit */
  answers: number;
  className?: string;
  /** cells with the same column are connected by Enter and multi-line paste */
  column?: string;
  onSave: (value: string) => void;
  onPasteLines?: (lines: string[]) => void;
}

const neighbour = (element: HTMLElement, step: number) => {
  const cells = [...document.querySelectorAll<HTMLTextAreaElement>(`[data-column="${element.dataset.column}"]:not(:disabled)`)];
  return cells[cells.indexOf(element as HTMLTextAreaElement) + step];
};

/** A text field that saves when you leave it. */
export function Cell(p: CellProps) {
  const [draft, setDraft] = useState<string | null>(null);
  const cancelled = useRef(false);
  const focused = useRef(false);
  // The browser in TouchDesigner does not show a <datalist>, so the page draws its own
  const [menu, setMenu] = useState<{ left: number; top: number; index: number } | null>(null);
  const typed = (draft ?? '').trim().toLowerCase();
  const options = menu ? (p.suggestions ?? []).filter(s => s.toLowerCase().includes(typed)) : [];

  useEffect(() => {
    if (!focused.current) setDraft(null);
  }, [p.answers, p.value]);

  useEffect(() => {
    if (!menu) return;
    const close = () => setMenu(null);
    window.addEventListener('scroll', close, true);
    return () => window.removeEventListener('scroll', close, true);
  }, [menu]);

  const pick = (value: string) => {
    cancelled.current = true;
    setMenu(null);
    if (value !== p.value) p.onSave(value);
    (document.activeElement as HTMLElement).blur();
  };

  const openMenu = (element: HTMLElement) => {
    const box = element.getBoundingClientRect();
    setMenu({ left: box.left, top: box.bottom + 2, index: -1 });
  };

  const save = () => {
    focused.current = false;
    setMenu(null);
    if (cancelled.current || draft === null || draft.trim() === p.value.trim()) setDraft(null);
    else p.onSave(draft.trim());
    cancelled.current = false;
  };

  const onKeyDown = (e: KeyboardEvent<HTMLElement>) => {
    if (p.suggestions && (e.key === 'ArrowDown' || e.key === 'ArrowUp')) {
      e.preventDefault();
      if (!menu) openMenu(e.currentTarget);
      else if (options.length) {
        const index = menu.index + (e.key === 'ArrowDown' ? 1 : -1);
        setMenu({ ...menu, index: (index + options.length) % options.length });
      }
    } else if (e.key === 'Enter' && menu && options[menu.index]) {
      e.preventDefault();
      pick(options[menu.index]);
    } else if (e.key === 'Enter' && !e.nativeEvent.isComposing) {
      e.preventDefault();
      const next = p.column ? neighbour(e.currentTarget, e.shiftKey ? -1 : 1) : undefined;
      if (next) {
        next.focus();
        next.select();
      } else e.currentTarget.blur();
    } else if (e.key === 'Escape') {
      // Discard the active field before Escape can close a containing dialog.
      if (draft !== null || menu) e.preventDefault();
      cancelled.current = true;
      e.currentTarget.blur();
    }
  };

  const onPaste = (e: ClipboardEvent<HTMLElement>) => {
    const lines = e.clipboardData.getData('text').replace(/\r/g, '').replace(/\n+$/, '').split('\n');
    if (!p.onPasteLines || lines.length < 2) return;
    e.preventDefault();
    cancelled.current = true;
    p.onPasteLines(lines.map(line => line.trim()));
    e.currentTarget.blur();
  };

  const shared = {
    'aria-label': p.name,
    'data-column': p.column,
    className: `${p.className ?? 'cell'} ${p.derived ? 'derived' : 'gap'}`,
    value: draft ?? p.value,
    placeholder: p.placeholder,
    disabled: p.disabled,
    spellCheck: false,
    onFocus: (e: FocusEvent<HTMLElement>) => {
      focused.current = true;
      if (p.suggestions?.length) openMenu(e.currentTarget);
    },
    onBlur: save,
    onKeyDown,
    onPaste,
  };
  if (p.suggestions) {
    return (
      <>
        <input type="text" autoComplete="off" {...shared} onChange={e => {
          setDraft(e.target.value);
          openMenu(e.currentTarget);
        }} />
        {menu && options.length > 0 && (
          <ul className="suggestions" style={{ left: menu.left, top: menu.top }}>
            {options.map((option, i) => (
              <li key={option} className={i === menu.index ? 'active' : ''}
                onMouseDown={e => { e.preventDefault(); pick(option); }}>{option}</li>
            ))}
          </ul>
        )}
      </>
    );
  }
  // The hidden copy of the text gives the textarea its height
  return (
    <span className="grow">
      <span className={shared.className} aria-hidden>{shared.value || p.placeholder} </span>
      <textarea rows={1} {...shared} onChange={e => setDraft(e.target.value.replace(/\n/g, ' '))} />
    </span>
  );
}
