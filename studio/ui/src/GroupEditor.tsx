import { useId, useLayoutEffect, useRef, useState, type KeyboardEvent } from 'react';
import { Rows } from './Editors';
import { groupChoices, groupMembers, moveItem, removeMember,
  type GroupRows, type Layout, type Menu, type MenuItem } from './opCreate';
import { useMemberDrag, type MemberDrag } from './useMemberDrag';
import './groupEditor.css';

interface Props {
  draft: Layout;
  menu: Menu;
  family: string;
  onChange: (groups: GroupRows) => void;
  onArrange: (patch: Partial<Layout>) => void;
  onUndo?: () => void;
  /** Let this layout decide for an operator that names its own group. Without a group it stays where it is. */
  onRelease: (item: MenuItem, group?: string) => void;
}

export function GroupEditor({ draft, menu, family, onChange, onArrange, onUndo, onRelease }: Props) {
  const [textMode, setTextMode] = useState(false);
  const { panel, events, drag, keyDown } = useMemberDrag(!textMode && !menu.issue, draft, menu, onArrange);
  return <div className="group-editor" ref={panel} data-dragging={!!drag} {...events}>
    <div className="group-toolbar">
      {menu.issue ? <span className="warning" role="status">{menu.issue}</span> :
        <span className="note">{textMode ? 'Separate operator types with commas.' :
          'Drag to move or reorder. Search by label, type or keyword.'}
          {menu.items.some(item => item.op.group) && ' A lock means the operator names its own group. Click the lock to arrange it here instead.'}</span>}
      {onUndo && <button type="button" className="link" onClick={onUndo}>Undo move</button>}
      <button type="button" className="link" onClick={() => setTextMode(!textMode)}>
        {textMode ? 'Use picker' : 'Edit as text'}
      </button>
    </div>
    <Rows<[string, string]> label="group" items={draft.groups} ordered blank={() => ['', '']} onChange={onChange}>
      {([name, text], update, i) => <>
        <input className="field pair-name" value={name} aria-label={'Group ' + (i + 1)} placeholder="Group name"
          autoFocus={!name} onChange={e => update([e.target.value, text])}
          onKeyDown={e => {
            if (e.key === 'Enter' && !e.nativeEvent.isComposing && !menu.issue && !textMode) {
              e.preventDefault();
              e.currentTarget.parentElement?.querySelector<HTMLInputElement>('[role=combobox]')?.focus();
            }
          }} />
        {textMode ? <input className="field" value={text} aria-label={'Operator types ' + (i + 1)}
          placeholder="Operator types" onChange={e => update([name, e.target.value])} /> :
          <GroupOperators index={i} draft={draft} menu={menu} family={family} onArrange={onArrange}
            drag={drag} onChipKey={keyDown} onRelease={onRelease} />}
      </>}
    </Rows>
    {drag && <span className="group-drag-label" aria-hidden="true" style={{
      left: drag.x, top: drag.y,
      transform: `translate(clamp(${8 - drag.x}px, -50%, calc(100vw - ${drag.x + 8}px - 100%)), ${drag.y < 48 ? '14px' : 'calc(-100% - 14px)'})`,
    }}>
      {drag.source.label}{drag.source.fixed && !drag.target ? ' · Group locked' : ''}
    </span>}
  </div>;
}

function status(item: MenuItem) {
  if (item.op.group) return 'Operator Details · ' + item.op.group;
  if (item.mapped) return 'Move from ' + item.mapped;
  if (item.category) return 'Folder · ' + item.category;
  return 'Ungrouped';
}

interface RowProps extends Omit<Props, 'onChange' | 'onUndo'> {
  index: number;
  drag: MemberDrag['drag'];
  onChipKey: MemberDrag['keyDown'];
}

/** TouchDesigner's offscreen browser needs a list drawn inside the page.
 * The search text stays local and is never part of the saved mapping. */
function GroupOperators({ index, draft, menu, family, onArrange, drag, onChipKey, onRelease }: RowProps) {
  const [name, text] = draft.groups[index];
  const members = groupMembers(text, menu);
  const target = drag?.target?.row === index ? drag.target : undefined;
  const [query, setQuery] = useState<string | null>(null);
  const [cursor, setCursor] = useState('');
  const input = useRef<HTMLInputElement>(null);
  const list = useRef<HTMLUListElement>(null);
  const listId = useId();
  const open = query !== null && !menu.issue;
  const options = open ? groupChoices(menu, members, query, family) : [];
  const active = cursor ? options.findIndex(item => item.op.id === cursor)
    : query?.trim() && options.length ? 0 : -1;
  const close = () => { setQuery(null); setCursor(''); };
  const search = (value: string) => { setQuery(value); setCursor(''); };
  const choose = (item: MenuItem) => {
    if (item.op.group) onRelease(item, name);
    else {
      const patch = moveItem(draft, menu, item, name);
      if (!patch) return;
      onArrange(patch);
    }
    search('');
  };

  // Keep the entire field visible after wrapping chips. For very tall rows
  // the search input itself must stay visible even if some chips are covered.
  useLayoutEffect(() => {
    const field = input.current, popup = list.current;
    if (!open || !field || !popup) return;
    const position = (e?: Event) => {
      if (e?.target === popup) return;
      const box = field.getBoundingClientRect();
      const bounds = field.closest('.group-members')!.getBoundingClientRect();
      if (box.bottom < 0 || box.top > window.innerHeight) { close(); return; }
      const top = bounds.top < 150 && window.innerHeight - bounds.bottom < 150 ? box.top : bounds.top;
      const above = top - 12, below = window.innerHeight - bounds.bottom - 12;
      const up = below < 240 && above > below;
      const viewport = document.documentElement.clientWidth;
      const width = Math.min(viewport - 16, Math.max(310, bounds.width));
      const left = Math.max(8, Math.min(bounds.left, viewport - width - 8));
      Object.assign(popup.style, {
        left: left + 'px', width: width + 'px', maxHeight: Math.min(240, up ? above : below) + 'px',
        top: up ? 'auto' : bounds.bottom + 4 + 'px', bottom: up ? window.innerHeight - top + 4 + 'px' : 'auto',
      });
    };
    position();
    window.addEventListener('resize', position);
    window.addEventListener('scroll', position, true);
    return () => {
      window.removeEventListener('resize', position);
      window.removeEventListener('scroll', position, true);
    };
  }, [open, menu]);

  useLayoutEffect(() => {
    const popup = list.current;
    if (!popup) return;
    const row = popup.children[active] as HTMLElement | undefined;
    if (!row) { if (query) popup.scrollTop = 0; return; }
    const end = row.offsetTop + row.offsetHeight;
    if (row.offsetTop < popup.scrollTop) popup.scrollTop = row.offsetTop;
    else if (end > popup.scrollTop + popup.clientHeight) popup.scrollTop = end - popup.clientHeight;
  }, [active, query]);

  function keyDown(e: KeyboardEvent<HTMLInputElement>) {
    if (e.nativeEvent.isComposing || e.ctrlKey || e.metaKey || e.altKey) return;
    if (e.key === 'Escape' && open) {
      e.preventDefault();
      e.stopPropagation();
      close();
    } else if (e.key === 'ArrowDown' || e.key === 'ArrowUp') {
      e.preventDefault();
      const choices = open ? options : groupChoices(menu, members, '', family);
      if (!open) search('');
      const at = choices.indexOf(options[active]);
      const next = e.key === 'ArrowDown' ? at + 1 : (at < 0 ? 0 : at) - 1;
      const n = choices.length;
      if (n) setCursor(choices[(next + n) % n].op.id);
    } else if (e.key === 'Enter') {
      e.preventDefault();
      if (!open) search('');
      else if (active >= 0) choose(options[active]);
    }
  }

  return <div className="group-members" data-member-row={index} data-drop={!!target} onMouseDown={e => {
    if (!menu.issue && e.target === e.currentTarget) { e.preventDefault(); input.current?.focus(); search(''); }
  }}>
    {members.map((member, i) => {
      const { item, key } = member;
      const fixed = item?.op.group;
      const reason = !item ? 'Not loaded' : fixed ? 'Group set in Operator Details · ' + fixed :
        item.hidden || item.disabled;
      const label = item?.label || key;
      const moving = drag?.source.row === index && drag.source.key === key;
      const edge = target && target.slot === i + Number(target.after) ? (target.after ? 'after' : 'before') : undefined;
      const hint = menu.issue ? '' : fixed ? 'Drag to reorder · Alt + ← or →' :
        'Drag or use Alt + ← → to reorder, Alt + ↑ ↓ to move between groups';
      return <span className={'group-chip' + (reason ? ' flagged' : '')} key={key}
        role="group" aria-label={label + ' in ' + name} tabIndex={menu.issue ? undefined : 0}
        aria-keyshortcuts={menu.issue ? undefined : fixed ? 'Alt+ArrowLeft Alt+ArrowRight' :
          'Alt+ArrowLeft Alt+ArrowRight Alt+ArrowUp Alt+ArrowDown'}
        data-chip={key} data-fixed={!!fixed} data-moving={moving} data-insert={edge}
        onKeyDown={e => onChipKey(e, index, key, i)}
        title={[label, ...member.keys, reason, hint].filter(Boolean).join(' · ')}>
        <span>{label}</span>
        {item && fixed && fixed === name ?
          <button type="button" className="release" aria-label={'Arrange ' + key + ' here'} title={'Arrange ' + label + ' here instead of on the operator'}
            onClick={() => onRelease(item)}>
            <svg width="12" height="12" viewBox="0 0 16 16" fill="none" stroke="currentColor" strokeWidth="1.5" aria-hidden="true">
              <rect x="3" y="7" width="10" height="7" rx="1.5" /><path d="M5 7V5a3 3 0 0 1 6 0v2" />
            </svg>
          </button> :
          <button type="button" aria-label={'Remove ' + key + ' from ' + name} title="Remove mapping"
            onClick={() => onArrange({ groups: removeMember(draft.groups, index, member) })}>×</button>}
      </span>;
    })}
    <label className="group-search">
      <span aria-hidden="true">+</span>
      <input ref={input} type="text" role="combobox" aria-label={'Add operator to ' + (name || 'group ' + (index + 1))}
        placeholder={open ? 'Search…' : target && !members.length ? 'Drop here' : 'Add operator'}
        autoComplete="off" spellCheck={false} disabled={!!menu.issue}
        aria-expanded={open} aria-controls={open ? listId : undefined} aria-autocomplete="list"
        aria-activedescendant={active >= 0 ? listId + '-' + active : undefined}
        value={query ?? ''} onChange={e => search(e.target.value)} onKeyDown={keyDown}
        onFocus={() => search('')} onClick={() => { if (!open) search(''); }} onBlur={close} />
    </label>
    {open && <ul className="suggestions group-options" ref={list} id={listId} role="listbox"
      aria-label={'Operators for ' + name} onMouseDown={e => e.preventDefault()}>
      {options.map((item, i) => {
        const label = item.label || item.key;
        const reason = item.hidden === 'Ungrouped' ? 'Hidden' : item.hidden || item.disabled;
        return <li key={item.op.id} id={listId + '-' + i} role="option" aria-selected={i === active}
          className={i === active ? 'active' : undefined}
          title={item.op.group ? 'It names its own group now. Adding it here makes this page decide.' : item.op.summary}
          onClick={() => choose(item)}>
          <span className="group-option-name">{label}
            {label.toLowerCase() !== item.key.toLowerCase() && <span className="mono dim">{item.key}</span>}</span>
          <span className="group-option-state">{[reason, status(item)].filter(Boolean).join(' · ')}</span>
        </li>;
      })}
      {!options.length && <li className="group-empty" role="presentation">
        {!menu.items.length ? 'No operators loaded. Use Edit as text to enter a type.' :
          query.trim() ? 'No matching operators to add.' : 'All operators are already in this group.'}
      </li>}
    </ul>}
  </div>;
}
