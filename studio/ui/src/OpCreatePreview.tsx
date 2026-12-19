import { useEffect, useMemo, useRef, useState, type CSSProperties, type KeyboardEvent } from 'react';
import { buildMenu, matches, menuSort, moveColumn, moveItem, type Layout, type MenuItem, type Platform } from './opCreate';
import { Select } from './Select';
import { useMenuDrag } from './useMenuDrag';
import type { FamilyValues, Operator } from './studio';
import './opCreate.css';

interface Props {
  operators: Operator[];
  draft: Layout & { values: FamilyValues; info: { summary?: string } };
  platform: Platform;
  organize: boolean;
  onOrganize: () => void;
  onChange: (patch: Partial<Layout>) => void;
  onUndo?: () => void;
  onDetails?: (id: string) => void;
  onRule?: (name: string, index: number) => void;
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
export function OpCreatePreview({ operators, draft, platform: initial, organize, onOrganize, onChange, onUndo, onDetails, onRule, sourcesChanged }: Props) {
  const [platform, setPlatform] = useState(initial);
  const [query, setQuery] = useState('');
  const [showHidden, setShowHidden] = useState(false);
  const [hover, setHover] = useState('');
  const [selected, select] = useState('');
  const field = useRef<HTMLInputElement>(null);
  const panel = useRef<HTMLDivElement>(null);
  const family = draft.values.Family.trim() || 'Family';
  const menu = useMemo(() => buildMenu(operators, draft, platform), [operators, draft, platform]);
  const searching = !!query.trim();
  const columns = menu.columns.map(col => searching ? { ...col, items: col.items.filter(item => matches(item, query, family)) } : col)
    .filter(col => col.items.length || (organize && col.configured && !searching));
  const visible = columns.flatMap(col => col.items);
  const hidden = showHidden ? menu.hidden.filter(item => matches(item, query, family)) : [];
  const all = [...visible, ...hidden];
  const chosen = all.find(item => item.op.id === selected);
  const rule = chosen ? menu.ruleIndex(chosen.name) : -1;
  const typeRule = chosen ? menu.ruleIndex(chosen.key) : -1;
  const current = all.find(item => item.op.id === hover) || chosen || (searching ? all[0] : undefined);
  const active = chosen ?? all[0];
  const sort = draft.settings.sort_within_group ?? 'alphabetical';
  const named = menu.columns.filter(col => col.name);
  const selectedColumn = chosen && !chosen.hidden && chosen.group ? named.find(col => col.name === chosen.group) : undefined;
  const siblings = selectedColumn?.items ?? [];
  const position = chosen ? siblings.indexOf(chosen) : -1;
  const arrange = organize && !menu.issue && !searching;

  useEffect(() => {
    if (showHidden) panel.current?.querySelector('.op-hidden-items')?.scrollIntoView({ block: 'nearest', inline: 'nearest' });
  }, [showHidden]);

  useEffect(() => {
    if (selected) panel.current?.querySelector('.op-entry[aria-pressed=true]')?.scrollIntoView({ block: 'nearest', inline: 'nearest' });
  }, [selected, chosen?.group, position]);

  function move(item: MenuItem, group: string, index?: number) {
    const patch = moveItem(draft, menu, item, group, index);
    if (!patch) return;
    onChange(patch);
    select(item.op.id);
    setHover('');
  }

  function reorder(from: string, to: string) {
    const groups = moveColumn(draft.groups, menu, from, to);
    if (groups !== draft.groups) onChange({ groups });
  }

  const { drag, events } = useMenuDrag(arrange, menu, sort === 'custom', move, reorder);

  function indicator(name: string) {
    if (drag?.header && drag.source === name) return 'op-moving';
    const target = drag?.target;
    if (!target || target.name !== name) return '';
    if (target.column) return 'op-drop-' + target.column;
    if (target.position === undefined) return 'op-drop-group';
    return target.before ? '' : 'op-drop-last';
  }

  function header(name: string) {
    const i = named.findIndex(col => col.name === name);
    return <div className="op-group">
      <span data-group-handle={arrange ? name : undefined} title={arrange ? 'Drag to move ' + name : name}>{name}</span>
      {arrange && named.length > 1 && <div className="op-arrows">
        <button type="button" aria-label={'Move ' + name + ' left'} disabled={i <= 0}
          onClick={() => reorder(name, named[i - 1].name)}>←</button>
        <button type="button" aria-label={'Move ' + name + ' right'} disabled={i === named.length - 1}
          onClick={() => reorder(name, named[i + 1].name)}>→</button>
      </div>}
    </div>;
  }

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
    const detail = [label, op.type, hidden || disabled, op.group && 'Group set in Operator Details', op.summary].filter(Boolean).join(' · ');
    const classes = ['op-entry', (disabled || hidden) && 'op-muted',
      drag?.source === op.id && 'op-moving', drag?.target?.before === op.id && 'op-drop-before'];
    return <button key={op.id} type="button" className={classes.filter(Boolean).join(' ')}
      title={detail} aria-label={'Select ' + op.type} aria-pressed={chosen === item}
      data-op-id={op.id} tabIndex={active === item ? 0 : -1}
      onPointerEnter={() => setHover(op.id)} onPointerLeave={() => setHover('')}
      onFocus={() => setHover(op.id)} onBlur={() => setHover('')}
      onClick={() => select(chosen === item ? '' : op.id)}>
      {label || op.type}
    </button>;
  };

  return <><section className="op-create" aria-label="OP Create preview" style={familyColors(draft.values)} onKeyDown={keyDown}>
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
      {organize && onUndo && <button className="link push" type="button" onClick={onUndo}>Undo move</button>}
      {!organize && <button className="link push" type="button" onClick={onOrganize}>Arrange groups</button>}
    </div>
    <div className="op-results" ref={panel} data-arrange={arrange} data-dragging={!!drag} {...events}>
      {columns.map(col => <div key={col.name} className={'op-column ' + indicator(col.name)} data-group={col.name}>
        {col.name ? header(col.name) : organize && !!named.length && <div className="op-group">Ungrouped</div>}
        {col.items.map(entry)}
        {!col.items.length && <div className="op-vacant">{arrange ? 'Drop here' : 'Empty group'}</div>}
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
  </section>
  {onRule && chosen && <div className="op-controls op-organize">
    <button className="btn" type="button" onClick={() => onRule(chosen.name, rule)}>
      {rule < 0 ? 'Add rule for ' : 'Edit rule for '}{chosen.name}
    </button>
    {typeRule >= 0 && typeRule !== rule &&
      <button className="link" type="button" onClick={() => onRule(chosen.key, typeRule)}>Edit rule for {chosen.key}</button>}
    {chosen.key.toLowerCase() !== chosen.name.toLowerCase() &&
      <span className="note">Platform rules use the internal name <code>{chosen.name}</code>.</span>}
    <button type="button" className="link push" onClick={() => select('')}>Done</button>
  </div>}
  {organize && <div className="op-organize">
    <div className="op-controls">
      <div className="op-pair">
        <span className="dim">Sort</span>
        <Select aria-label="Sort within groups" value={sort} choices={menuSort.map(([value, label]) => ({ value, label }))}
          onChange={sort_within_group => onChange({ settings: { ...draft.settings, sort_within_group } })} />
      </div>
      {menu.issue ? <span className="warning">{menu.issue}</span> : chosen ? <>
        <strong className="mono" title={chosen.op.type}>{chosen.op.type}</strong>
        {chosen.op.group ? <span className="note">
          {onDetails ? <>Group set in <button type="button" className="link" onClick={() => onDetails(chosen.op.id)}>Operator Details</button>.</>
            : 'Group set in Operator Details. Save or discard changes to open it.'}
        </span> : <GroupPicker key={chosen.op.id} item={chosen}
          names={named.filter(col => !col.automatic || chosen.category).map(col => col.name)}
          onChoose={group => move(chosen, group)} />}
        {position >= 0 && siblings.length > 1 && <div className="op-pair">
          <button className="btn" type="button" disabled={!arrange || position === 0} title="Move up in manual order"
            aria-label={'Move ' + chosen.op.type + ' up'} onClick={() => move(chosen, chosen.group, position - 1)}>↑</button>
          <button className="btn" type="button" disabled={!arrange || position === siblings.length - 1} title="Move down in manual order"
            aria-label={'Move ' + chosen.op.type + ' down'} onClick={() => move(chosen, chosen.group, position + 1)}>↓</button>
        </div>}
        <button type="button" className="link push" onClick={() => select('')}>Done</button>
      </> : <span className="note">{named.length ? 'Drag headers or operators, or select an operator to change its group.' :
        'Select an operator to start a new group or add a group below.'}</span>}
    </div>
    {searching && <p className="note">Clear the search to reorder operators or groups.</p>}
    {selectedColumn?.automatic && siblings.length > 1 &&
      <p className="note">Reordering this column saves “{selectedColumn.name}” as a named group.</p>}
    {chosen && sort === 'custom' && chosen.key.toLowerCase() !== chosen.name.toLowerCase() &&
      <p className="note">TouchDesigner uses <code>{chosen.key}</code> for grouping and <code>{chosen.name}</code> for sorting.</p>}
    {!searching && !menu.issue && sort !== 'custom' && named.some(col => col.items.length > 1) &&
      <p className="note">Moving a row switches sorting to Order in Groups for the whole family.</p>}
  </div>}
  </>;
}

function GroupPicker({ item, names, onChoose }: { item: MenuItem; names: string[]; onChoose: (name: string) => void }) {
  const [creating, setCreating] = useState(false);
  const [name, setName] = useState('');
  const trimmed = name.trim();
  const duplicate = names.includes(trimmed);
  // Use indices for the picker so an author's group can have any name, even "Automatic".
  if (!creating) return <div className="op-pair">
    <span className="dim">Group</span>
    <Select aria-label={'Group for ' + item.op.type} value={String(names.indexOf(item.mapped))}
      choices={[{ value: '-1', label: item.category ? 'Automatic · ' + item.category : 'Automatic' },
        ...names.map((label, index) => ({ value: String(index), label })), { value: 'new', label: 'New group…' }]}
      onChange={key => key === 'new' ? setCreating(true) : onChoose(names[Number(key)] ?? '')} />
  </div>;
  const close = () => { setCreating(false); setName(''); };
  const create = () => { if (trimmed && !duplicate) { onChoose(trimmed); close(); } };
  return <div className="op-pair">
    <input className="field" placeholder="New group" aria-label="New group name" autoFocus value={name}
      onChange={e => setName(e.target.value)} onKeyDown={e => {
        if (e.nativeEvent.isComposing) return;
        if (e.key === 'Enter') { e.preventDefault(); create(); }
        if (e.key === 'Escape') { e.preventDefault(); close(); }
      }} />
    <button className="btn" type="button" disabled={!trimmed || duplicate} onClick={create}>Create</button>
    <button className="link" type="button" onClick={close}>Cancel</button>
    {duplicate && <span className="warning" role="alert">Group already exists.</span>}
  </div>;
}
