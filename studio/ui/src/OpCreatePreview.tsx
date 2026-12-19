import { useRef, useState, type CSSProperties, type KeyboardEvent } from 'react';
import { buildMenu, matches, type Layout, type MenuItem, type Platform } from './opCreate';
import type { FamilyValues, Operator } from './studio';
import './opCreate.css';

interface Props {
  operators: Operator[];
  draft: Layout & { values: FamilyValues; info: { summary?: string } };
  platform: Platform;
  organize: boolean;
  sourcesChanged: boolean;
}

function familyColors(values: FamilyValues) {
  const [r, g, b] = [values.Colorr, values.Colorg, values.Colorb].map(c => Math.round(c * 255));
  return {
    '--op-key': 'rgb(' + [r, g, b].join(',') + ')',
    '--op-ink': (r * .299 + g * .587 + b * .114) > 148 ? '#101014' : '#fff',
  } as CSSProperties;
}

/** Based on website-redesign's OP Create dialog. Stay on this family, even when searching.
 * Everything here uses the unsaved settings and the currently installed operators. */
export function OpCreatePreview({ operators, draft, platform: initial, organize, sourcesChanged }: Props) {
  const [platform, setPlatform] = useState(initial);
  const [query, setQuery] = useState('');
  const [showHidden, setShowHidden] = useState(false);
  const [hover, setHover] = useState('');
  const [selected, select] = useState('');
  const field = useRef<HTMLInputElement>(null);
  const panel = useRef<HTMLDivElement>(null);
  const family = draft.values.Family.trim() || 'Family';
  const menu = buildMenu(operators, draft, platform);
  const searching = !!query.trim();
  const columns = menu.columns.map(col => ({ ...col, items: col.items.filter(item => matches(item, query, family)) }))
    .filter(col => col.items.length || (organize && col.configured && !searching));
  const visible = columns.flatMap(col => col.items);
  const hidden = showHidden ? menu.hidden.filter(item => matches(item, query, family)) : [];
  const all = [...visible, ...hidden];
  const chosen = all.find(item => item.op.id === selected);
  const current = all.find(item => item.op.id === hover) || chosen || (searching ? all[0] : undefined);
  const active = chosen ?? all[0];

  function keyDown(e: KeyboardEvent) {
    if (e.nativeEvent.isComposing || e.ctrlKey || e.altKey || e.metaKey) return;
    if (e.key === 'Escape') {
      e.preventDefault();
      if (query) { setQuery(''); field.current?.focus(); }
      else { select(''); setHover(''); }
      return;
    }
    const target = e.target as HTMLElement;
    const search = target === field.current;
    if (!search && !target.dataset.opId) return;
    const buttons = Array.from(panel.current?.querySelectorAll<HTMLButtonElement>('[data-op-id]') ?? []);
    if (!buttons.length) return;
    const at = buttons.indexOf(target as HTMLButtonElement);
    if (e.key === 'ArrowDown' || e.key === 'ArrowUp') {
      e.preventDefault();
      const next = e.key === 'ArrowDown' ? at + 1 : Math.max(0, at) - 1;
      buttons[(next + buttons.length) % buttons.length].focus();
    } else if (search && e.key === 'Enter') {
      e.preventDefault();
      buttons[0].focus();
      buttons[0].click();
    } else if (!search && (e.key === 'ArrowLeft' || e.key === 'ArrowRight')) {
      e.preventDefault();
      const sign = e.key === 'ArrowLeft' ? -1 : 1;
      const rect = target.getBoundingClientRect();
      let nearest = Infinity, best: HTMLButtonElement | undefined;
      for (const other of buttons) {
        const pos = other.getBoundingClientRect();
        const dx = (pos.left - rect.left) * sign;
        const distance = dx + Math.abs(pos.top - rect.top);
        if (dx > 0 && distance < nearest) { nearest = distance; best = other; }
      }
      best?.focus();
    } else if (!search && e.key.length === 1 && e.key !== ' ') {
      e.preventDefault();
      field.current?.focus();
      setQuery(query + e.key);
    }
  }

  const entry = (item: MenuItem) => {
    const { op, label, disabled, hidden } = item;
    const detail = [label, op.type, hidden || disabled, op.summary].filter(Boolean).join(' · ');
    return <button key={op.id} type="button" className={'op-entry' + (disabled || hidden ? ' op-muted' : '')}
      title={detail} aria-label={'Select ' + op.type} aria-pressed={chosen === item}
      data-op-id={op.id} tabIndex={active === item ? 0 : -1}
      onPointerEnter={() => setHover(op.id)} onPointerLeave={() => setHover('')}
      onFocus={() => setHover(op.id)} onBlur={() => setHover('')}
      onClick={() => select(chosen === item ? '' : op.id)}>
      {label || op.type}
    </button>;
  };

  return <section className="op-create" aria-label="OP Create preview" style={familyColors(draft.values)} onKeyDown={keyDown}>
    <div className="op-title">
      <h3>OP Create Dialog</h3><span>Preview</span>
      <div className="op-platform" role="group" aria-label="Preview platform">
        {(['windows', 'mac'] as const).map(p => <button key={p} type="button"
          aria-pressed={platform === p} onClick={() => setPlatform(p)}>{p === 'mac' ? 'Mac' : 'Windows'}</button>)}
      </div>
    </div>
    <div className="op-tools">
      <input type="search" ref={field} placeholder="Search operators" aria-label="Search OP Create"
        value={query} autoComplete="off" spellCheck={false} onChange={e => setQuery(e.target.value)} />
      <span className="push" role="status">{visible.length} {visible.length === 1 ? 'operator' : 'operators'}</span>
      {!!menu.hidden.length && <button className="op-hidden" type="button" aria-pressed={showHidden}
        onClick={() => setShowHidden(!showHidden)}>{menu.hidden.length} hidden</button>}
    </div>
    <div className="op-strip">
      <strong title={family}>{family}</strong>
      {sourcesChanged && <span>Showing current sources until you save.</span>}
    </div>
    <div className="op-results" ref={panel}>
      {columns.map(col => <div key={col.name} className="op-column" data-group={col.name}>
        {col.name && <div className="op-group" title={col.name}>{col.name}</div>}
        {col.items.map(entry)}
        {!col.items.length && <div className="op-vacant">Empty group</div>}
      </div>)}
      {!!hidden.length && <div className="op-column op-hidden-items">
        <div className="op-group">Hidden</div>{hidden.map(entry)}
      </div>}
      {!columns.length && !hidden.length && <p className="op-empty">{searching ? 'No matching operators. Try a shorter name.' :
        menu.hidden.length ? 'All operators are hidden. Show the hidden items to inspect them.' :
          'No operators yet. Add an operator to preview it here.'}</p>}
    </div>
    <div className="op-help">
      <strong>{current ? (current.label || current.op.type) + ' ' + family : family}</strong>
      <span>{current ? [current.hidden || current.disabled, current.op.summary || current.op.type].filter(Boolean).join(' · ') :
        draft.info.summary || 'Point to an operator to see its summary.'}</span>
    </div>
  </section>;
}
