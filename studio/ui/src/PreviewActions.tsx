import { useEffect, useLayoutEffect, useRef, type KeyboardEvent } from 'react';

export interface ActionTarget {
  id: string;
  opener: HTMLElement;
  point?: { x: number; y: number };
}

interface Props {
  target: ActionTarget;
  type: string;
  actions: { label: string; run: () => void; disabled?: boolean; shortcut?: string; divider?: boolean }[];
  onClose: () => void;
}

/** The Web Render TOP needs a menu drawn by the page. Anchor it to the
 * pointer, or to the focused button for keyboard and More invocations. */
export function PreviewActions({ target, type, actions, onClose }: Props) {
  const panel = useRef<HTMLDivElement>(null);
  useLayoutEffect(() => {
    const node = panel.current;
    if (!node) return;
    const rect = target.opener.getBoundingClientRect();
    const x = target.point?.x ?? rect.left;
    const y = target.point?.y ?? rect.bottom + 4;
    const above = target.point?.y ?? rect.top - 4;
    const right = document.documentElement.clientWidth - node.offsetWidth - 8;
    const bottom = window.innerHeight - node.offsetHeight - 8;
    node.style.left = Math.max(8, Math.min(x, right)) + 'px';
    node.style.top = Math.max(8, y <= bottom ? y : Math.min(bottom, above - node.offsetHeight)) + 'px';
    node.querySelector<HTMLButtonElement>('button:enabled')?.focus({ preventScroll: true });
  }, [target]);

  useEffect(() => {
    const closeOutside = (e: Event) => {
      if (e.target instanceof Node && panel.current?.contains(e.target)) return;
      if (e.type === 'pointerdown' && e.target instanceof Element && e.target.closest('.op-more')) return;
      onClose();
    };
    window.addEventListener('pointerdown', closeOutside, true);
    window.addEventListener('scroll', closeOutside, true);
    window.addEventListener('resize', onClose);
    return () => {
      window.removeEventListener('pointerdown', closeOutside, true);
      window.removeEventListener('scroll', closeOutside, true);
      window.removeEventListener('resize', onClose);
    };
  }, [onClose]);

  function dismiss() {
    onClose();
    target.opener.focus({ preventScroll: true });
  }

  function keyDown(e: KeyboardEvent<HTMLDivElement>) {
    if (e.key === 'Escape' || e.key === 'Tab') {
      if (e.key === 'Escape') e.preventDefault();
      dismiss();
      return;
    }
    const items = Array.from(e.currentTarget.querySelectorAll<HTMLButtonElement>('button:enabled'));
    const at = items.indexOf(e.target as HTMLButtonElement);
    const index = e.key === 'Home' ? 0 : e.key === 'End' ? items.length - 1 :
      e.key === 'ArrowDown' ? at + 1 : e.key === 'ArrowUp' ? at - 1 : undefined;
    if (index === undefined || !items.length) return;
    e.preventDefault();
    items[(index + items.length) % items.length].focus();
  }

  return <div ref={panel} className="op-action-menu" role="menu" aria-label={'Actions for ' + type}
    onKeyDown={keyDown} onContextMenu={e => e.preventDefault()}>
    <div className="mono" aria-hidden>{type}</div>
    {actions.map(action => <button key={action.label} role="menuitem" type="button" tabIndex={-1}
      className={action.divider ? 'start-group' : undefined} disabled={action.disabled}
      onClick={() => { dismiss(); action.run(); }}>
      {action.label}{action.shortcut && <span aria-hidden>{action.shortcut}</span>}
    </button>)}
  </div>;
}
