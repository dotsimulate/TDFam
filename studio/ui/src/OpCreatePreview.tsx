import { useEffect, useLayoutEffect, useRef, useState, type CSSProperties, type KeyboardEvent } from 'react';
import { matches, menuSort, moveColumn, moveItem, type Layout, type Menu, type MenuItem, type Platform } from './opCreate';
import { PreviewActions, type ActionTarget } from './PreviewActions';
import { PreviewEditor, type PreviewSession } from './PreviewEditor';
import { RenameType } from './RenameType';
import { Select } from './Select';
import { useMenuDrag } from './useMenuDrag';
import type { FamilyValues, Studio } from './studio';
import './opCreate.css';

interface Props {
  studio: Studio;
  familyDirty: boolean;
  menu: Menu;
  draft: Layout & { values: FamilyValues; info: { summary?: string } };
  platform: Platform;
  onPlatform: (platform: Platform) => void;
  organize: boolean;
  onOrganize: () => void;
  onChange: (patch: Partial<Layout>) => void;
  onUndo?: () => void;
  compatibility: boolean;
  onRule: (name: string, index: number) => void;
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
export function OpCreatePreview({ studio, familyDirty, menu, draft, platform, onPlatform, organize, onOrganize,
  onChange, onUndo, compatibility, onRule, sourcesChanged }: Props) {
  const [query, changeQuery] = useState('');
  const returning = useRef<MenuItem>();
  const setQuery = (text: string) => { returning.current = undefined; changeQuery(text); };
  const [showHidden, setShowHidden] = useState(false);
  const [hover, setHover] = useState('');
  const [selected, select] = useState('');
  const [popup, setPopup] = useState<ActionTarget | null>(null);
  const [editor, setEditor] = useState<PreviewSession | null>(null);
  const [renaming, setRenaming] = useState(false);
  const restoreFocus = useRef(false);
  const field = useRef<HTMLInputElement>(null);
  const panel = useRef<HTMLDivElement>(null);
  const family = draft.values.Family.trim() || 'Family';
  const searching = !!query.trim();
  const columns = menu.columns.map(col => searching ? { ...col, items: col.items.filter(item => matches(item, query, family)) } : col)
    .filter(col => col.items.length || (organize && col.configured && !searching));
  const visible = columns.flatMap(col => col.items);
  const hidden = showHidden ? menu.hidden.filter(item => matches(item, query, family)) : [];
  const all = [...visible, ...hidden];
  const chosen = all.find(item => item.op.id === selected);
  const rule = chosen ? menu.ruleIndex(chosen.name) : -1;
  const typeRule = chosen ? menu.ruleIndex(chosen.key) : -1;
  const current = chosen ?? all.find(item => item.op.id === hover) ?? (searching ? all[0] : undefined);
  const active = chosen ?? all[0];
  const sort = draft.settings.sort_within_group ?? 'alphabetical';
  const named = menu.columns.filter(col => col.name);
  const selectedColumn = chosen && !chosen.hidden && chosen.group ? named.find(col => col.name === chosen.group) : undefined;
  const siblings = selectedColumn?.items ?? [];
  const position = chosen ? siblings.indexOf(chosen) : -1;
  const arrange = organize && !menu.issue && !searching;
  const connected = studio.link === 'open';
  const editLabel = chosen?.op.locked ? 'View operator' : 'Edit operator';
  const locateLabel = chosen?.op.source === 'embedded' ? 'Show in TouchDesigner' : 'Show the file';
  const locate = () => chosen && studio.send({ type: 'locate', id: chosen.op.id });

  const renamed = studio.snap?.renamed;
  useLayoutEffect(() => {
    if (!renamed) return;
    const follow = (id: string) => id === renamed.oldId ? renamed.id : id;
    setEditor(value => value && ({ ...value, id: follow(value.id), order: value.order.map(follow) }));
    if (selected !== renamed.oldId) return;
    const item = menu.items.find(entry => entry.op.id === renamed.id);
    setRenaming(false);
    setPopup(null);
    setHover('');
    select(renamed.id);
    if (item?.hidden) setShowHidden(true);
    if (item && searching && !matches(item, query, family)) setQuery('');
    returning.current = item;
    restoreFocus.current = !editor && (renaming || document.activeElement === document.body);
  }, [renamed]);

  function actionsFor(id: string, opener: HTMLElement, point?: ActionTarget['point']) {
    select(id);
    setHover('');
    setPopup({ id, opener, point });
  }

  function edit(item: MenuItem, tab: PreviewSession['tab'] = 'details') {
    if (!connected) return;
    studio.clearNotice();
    select(item.op.id);
    setHover('');
    setEditor({ id: item.op.id, tab, order: all.map(entry => entry.op.id) });
  }

  function closeEditor() {
    const item = menu.items.find(entry => entry.op.id === editor?.id);
    if (item?.hidden) setShowHidden(true);
    returning.current = item;
    select(item?.op.id ?? '');
    setHover('');
    restoreFocus.current = true;
    setEditor(null);
  }

  useEffect(() => {
    if (showHidden) panel.current?.querySelector('.op-hidden-items')?.scrollIntoView({ block: 'nearest', inline: 'nearest' });
  }, [showHidden]);

  useEffect(() => {
    if (popup) {
      if (popup.id !== chosen?.op.id) setPopup(null);
      return;
    }
    // Wait for selection to catch up with a renamed row before restoring keyboard focus.
    if (editor || renaming || (renamed?.oldId === selected && renamed.id !== selected) ||
      document.activeElement?.closest('.group-editor')) return;
    // Clicking Back can blur a field before its edit reaches TouchDesigner.
    // Follow this operator through that reply until the user types a new query.
    if (selected && selected === returning.current?.op.id && !chosen) {
      const item = menu.items.find(entry => entry.op.id === selected);
      const filtered = item && searching && !matches(item, query, family);
      const nowHidden = item?.hidden && item.op.group !== returning.current.op.group;
      if (filtered || nowHidden) {
        restoreFocus.current ||= document.activeElement === document.body;
        if (nowHidden) setShowHidden(true);
        if (filtered) setQuery('');
        returning.current = undefined;
        return;
      }
    }
    const entry = panel.current?.querySelector<HTMLButtonElement>('.op-entry[aria-pressed=true]');
    if (restoreFocus.current) {
      restoreFocus.current = false;
      (entry ?? field.current)?.focus({ preventScroll: true });
    }
    if (selected) entry?.scrollIntoView({ block: 'nearest', inline: 'nearest' });
  }, [editor, renaming, selected, chosen?.group, position, query, showHidden, renamed]);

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
    if (drag?.source.header && drag.source.id === name) return 'op-moving';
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
    if (target.dataset.opId && (e.key === 'ContextMenu' || (e.key === 'F10' && e.shiftKey))) {
      e.preventDefault();
      actionsFor(target.dataset.opId, target);
    } else if (!search && (e.key === 'F2' || (e.key === 'Enter' && chosen?.op.id === target.dataset.opId))) {
      e.preventDefault();
      const item = all.find(entry => entry.op.id === target.dataset.opId);
      if (item) edit(item);
    } else if (e.key === 'ArrowDown' || e.key === 'ArrowUp') {
      e.preventDefault();
      const next = e.key === 'ArrowDown' ? at + 1 : Math.max(0, at) - 1;
      buttons[(next + buttons.length) % buttons.length].focus();
    } else if (search && e.key === 'Enter') {
      e.preventDefault();
      buttons[0].focus();
      select(buttons[0].dataset.opId!);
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
      drag?.source.id === op.id && 'op-moving', drag?.target?.before === op.id && 'op-drop-before'];
    return <button key={op.id} type="button" className={classes.filter(Boolean).join(' ')}
      title={detail + (connected ? ' · Double-click for details' : '')} aria-label={'Select ' + op.type} aria-pressed={chosen === item}
      aria-keyshortcuts="F2 Shift+F10" onDoubleClick={() => edit(item)}
      onContextMenu={e => {
        e.preventDefault();
        actionsFor(op.id, e.currentTarget, e.clientX || e.clientY ? { x: e.clientX, y: e.clientY } : undefined);
      }}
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
          aria-pressed={platform === p} onClick={() => onPlatform(p)}>{p === 'mac' ? 'Mac' : 'Windows'}</button>)}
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
      <div className="op-summary">
        <strong>{current ? (current.label || current.op.type) + ' ' + family : family}</strong>
        <span>{current ? [current.hidden || current.disabled, current.op.summary || current.op.type].filter(Boolean).join(' · ') :
          draft.info.summary || 'Point to an operator to see its summary.'}</span>
      </div>
      {chosen && <div className="op-selection">
        <button type="button" className="op-edit" disabled={!connected} title={'Open ' + chosen.op.type + ' · F2'}
          onClick={() => edit(chosen)}>{editLabel}</button>
        <button type="button" className="op-locate" disabled={!connected} onClick={locate}>{locateLabel}</button>
        <button type="button" className="op-more" aria-haspopup="menu" aria-expanded={!!popup}
          aria-label={'More actions for ' + chosen.op.type}
          onClick={e => popup ? setPopup(null) : actionsFor(chosen.op.id, e.currentTarget)}>More <span aria-hidden>▾</span></button>
        <button type="button" className="op-done" onClick={() => { select(''); setHover(''); }}>Done</button>
      </div>}
    </div>
  </section>
  {popup && chosen && popup.id === chosen.op.id && <PreviewActions target={popup} type={chosen.op.type}
    onClose={() => setPopup(null)} actions={[
      { label: editLabel, run: () => edit(chosen), shortcut: 'F2', disabled: !connected },
      { label: 'Parameters', run: () => edit(chosen, 'parameters'), disabled: !connected },
      { label: 'Shortcuts & state', run: () => edit(chosen, 'manifest'), disabled: !connected },
      { label: 'Copies', run: () => edit(chosen, 'copies'), disabled: !connected },
      ...(studio.snap?.canRename ? [{ label: 'Rename type…', run: () => setRenaming(true), disabled: !connected }] : []),
      { label: locateLabel, run: locate, disabled: !connected, divider: true },
      { label: 'Copy operator type', run: () => studio.send({ type: 'copy', text: chosen.op.type }), disabled: !connected },
      { label: rule < 0 ? 'Add compatibility rule' : 'Edit compatibility rule', run: () => onRule(chosen.name, rule), divider: true },
      ...(typeRule >= 0 && typeRule !== rule ? [{ label: 'Edit rule for ' + chosen.key, run: () => onRule(chosen.key, typeRule) }] : []),
      ...(!organize ? [{ label: 'Arrange groups', run: onOrganize }] : []),
    ]} />}
  {compatibility && chosen && <div className="op-controls op-organize">
    <button className="btn" type="button" onClick={() => onRule(chosen.name, rule)}>
      {rule < 0 ? 'Add rule for ' : 'Edit rule for '}{chosen.name}
    </button>
    {typeRule >= 0 && typeRule !== rule &&
      <button className="link" type="button" onClick={() => onRule(chosen.key, typeRule)}>Edit rule for {chosen.key}</button>}
    {chosen.key.toLowerCase() !== chosen.name.toLowerCase() &&
      <span className="note">Platform rules use the internal name <code>{chosen.name}</code>.</span>}
  </div>}
  {organize && <div className="op-organize">
    <div className="op-controls">
      <div className="op-pair">
        <span className="dim">Sort</span>
        <Select aria-label="Sort within groups" value={sort} choices={menuSort.map(([value, label]) => ({ value, label }))}
          onChange={sort_within_group => onChange({ settings: { ...draft.settings, sort_within_group } })} />
      </div>
      {menu.issue ? null : chosen ? <>
        <strong className="mono" title={chosen.op.type}>{chosen.op.type}</strong>
        {chosen.op.group ? <span className="note">
          Group set in <button type="button" className="link" disabled={!connected}
            onClick={() => edit(chosen)}>Operator Details</button>.
        </span> : <GroupPicker key={chosen.op.id} item={chosen}
          names={named.filter(col => !col.automatic || chosen.category).map(col => col.name)}
          onChoose={group => move(chosen, group)} />}
        {position >= 0 && siblings.length > 1 && <div className="op-pair">
          <button className="btn" type="button" disabled={!arrange || position === 0} title="Move up in manual order"
            aria-label={'Move ' + chosen.op.type + ' up'} onClick={() => move(chosen, chosen.group, position - 1)}>↑</button>
          <button className="btn" type="button" disabled={!arrange || position === siblings.length - 1} title="Move down in manual order"
            aria-label={'Move ' + chosen.op.type + ' down'} onClick={() => move(chosen, chosen.group, position + 1)}>↓</button>
        </div>}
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
  {renaming && chosen && <RenameType studio={studio} operator={chosen.op} draft={familyDirty ? draft : undefined}
    onClose={() => setRenaming(false)} />}
  {editor && <PreviewEditor studio={studio} menu={menu} familyDirty={familyDirty} draft={familyDirty ? draft : undefined} session={editor}
    onStep={id => { select(id); setEditor({ ...editor, id }); }} onClose={closeEditor} />}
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
