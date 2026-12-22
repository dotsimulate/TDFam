import { Fragment, useState } from 'react';
import { Cell } from './Cell';
import { FileLamp } from './FileLamp';
import { Select } from './Select';
import { Status } from './Status';
import { embedded } from './touchdesigner';
import type { Edit, Field, Operator, Studio } from './studio';

const SOURCE = { embedded: 'Embedded', folder: 'Folder', patched: 'Embedded' };

export const FILTERS: Record<string, [string, (o: Operator) => boolean]> = {
  all: ['All operators', () => true],
  problems: ['With problems', o => o.problems.length > 0 || o.fileStatus?.state === 'error'],
  changed: ['Changed files', o => o.fileStatus?.state === 'changed'],
  summary: ['No summary', o => !o.summary && !o.locked],
  words: ['No search words', o => !o.words && !o.locked],
  help: ['Help missing', o => !!o.help && o.help.written < o.help.total],
  embedded: ['Embedded', o => o.source !== 'folder'],
  folder: ['In the folder', o => o.source !== 'embedded'],
};

/** What is left to do on an operator, as a quiet list. Errors still read as errors. */
function ToDo({ operator }: { operator: Operator }) {
  if (!operator.problems.length) return <span className="done" aria-label="Nothing to do">✓</span>;
  return <ul>{operator.problems.map(([level, text]) => <li key={text} className={level}>{text}</li>)}</ul>;
}

interface Props {
  studio: Studio;
  /** The Settings page has a draft. A group changed here would make it out of date. */
  unsaved?: boolean;
  shown: Operator[];
  onOpen: (id: string) => void;
  query: string;
  setQuery: (value: string) => void;
  filter: string;
  setFilter: (value: string) => void;
}

export function OperatorTable({ studio, unsaved, shown: listed, onOpen, query, setQuery, filter, setFilter }: Props) {
  const { snap, edit, answers } = studio;
  // Sections follow the menu. The rows below one another on screen are also the rows a paste fills.
  // As buildMenu does: the groups of the Groups page first, then the rest by name.
  const arranged = Object.keys(snap!.settings?.config.tables.group_mapping ?? {});
  const names = [...arranged, ...snap!.groups.filter(name => !arranged.includes(name)).sort(), ''];
  const of = (o: Operator) => o.group || o.derivedGroup || '';
  const sections = names.map(name => ({ name, rows: listed.filter(o => of(o) === name || (!name && !names.includes(of(o)))) }))
    .filter(section => section.rows.length);
  const [closed, setClosed] = useState<Set<string>>(new Set());
  const fold = (name: string) => setClosed(old => { const next = new Set(old); if (!next.delete(name)) next.add(name); return next; });
  const shown = sections.flatMap(section => section.rows);
  const [selected, setSelected] = useState<Set<string>>(new Set());
  const [bulkGroup, setBulkGroup] = useState('');
  const [bulkWords, setBulkWords] = useState('');
  const [tips, setTips] = useState(false);
  const editable = shown.filter(o => !o.locked);
  const picked = editable.filter(o => selected.has(o.id));

  const toggle = (id: string) => setSelected(old => {
    const next = new Set(old);
    if (!next.delete(id)) next.add(id);
    return next;
  });

  const applyBulk = () => {
    const edits: Edit[] = [];
    const group = unsaved ? '' : bulkGroup.trim();
    const added = bulkWords.split(',').map(w => w.trim()).filter(Boolean);
    for (const o of picked) {
      // A group on the operator itself would win over the Groups page
      if (group && o.group) edits.push({ id: o.id, field: 'group', value: '', expected: o.group });
      if (added.length) {
        const words = o.words.split(',').map(w => w.trim()).filter(Boolean);
        const value = [...words, ...added.filter(w => !words.includes(w))].join(', ');
        edits.push({ id: o.id, field: 'words', value, expected: o.words });
      }
    }
    if (!edits.length && !group) return;
    edit(edits, group ? { group, ids: picked.map(o => o.id) } : undefined);
    setSelected(new Set());
    setBulkGroup('');
    setBulkWords('');
  };

  const cell = (o: Operator, field: Field, name: string, placeholder: string, derived = false) => (
    <Cell
      name={`${name} of ${o.type}`}
      column={field}
      suggestions={field === 'group' ? snap!.groups : undefined}
      value={o[field]}
      placeholder={placeholder}
      derived={derived}
      answers={answers}
      onSave={value => edit([{ id: o.id, field, value, expected: o[field] }])}
      onPasteLines={lines => {
        const start = editable.indexOf(o);
        edit(lines.slice(0, editable.length - start).map((value, i) => (
          { id: editable[start + i].id, field, value, expected: editable[start + i][field] })));
      }}
    />
  );

  return (
    <section>
      {picked.length === 0 ? (
        <div className="bar">
          <input type="text" value={query} onChange={e => setQuery(e.target.value)}
            placeholder="Filter operators" aria-label="Filter operators" />
          <Select aria-label="Show" value={filter} onChange={setFilter}
            choices={Object.entries(FILTERS).map(([value, [label]]) => ({ value, label }))} />
          <span className="dim">
            {shown.length === snap!.operators.length ? `${shown.length} operators` : `${shown.length} of ${snap!.operators.length}`}
          </span>
          <button className="btn main" title="Make the COMP that is selected in the network editor a new operator of the family"
            onClick={() => { studio.clearNotice(); studio.send({ type: 'candidate' }); }}>Add operator</button>
          <button type="button" className="btn" aria-expanded={tips} onClick={() => setTips(!tips)}>Tips</button>
          <Status studio={studio} />
        </div>
      ) : (
        <div className="bar">
          <strong>{picked.length} selected</strong>
          {unsaved ? <span className="dim">Save or discard your settings to set a group.</span>
            : <Cell name="Set group" className="" derived value={bulkGroup} placeholder="Set group"
                suggestions={snap!.groups} answers={answers} onSave={setBulkGroup} />}
          <input type="text" value={bulkWords} onChange={e => setBulkWords(e.target.value)}
            placeholder="Add search words" aria-label="Add search words" />
          <button className="btn main" onClick={applyBulk}>Apply</button>
          <button className="btn" onClick={() => setSelected(new Set())}>Clear selection</button>
        </div>
      )}
      {tips && <div className="tips">
        {embedded && <p className="note">
          Drop a family or package here to open it. Drop a placed operator to compare it, or one from another family to open it or adopt a copy.
          Drop any other COMP to add it.
          Drop a parameter to describe it and to choose if placed operators keep its value.
          The studio button in the main menu bar takes both too.
        </p>}
        <p className="note">
          Enter saves and moves down, Escape puts the old value back. Pasting several lines fills the rows below.
          Labels in <span className="derived-sample">italic</span> are not set on the operator. TDXFam derives them from its name.
          Tick operators to put them in a group. Groups are kept under Settings, where you can also arrange them.
        </p>
        {snap!.operators.some(o => o.fileStatus) && <p className="note">
          Beside a file, <b className="warning">⚠</b> means it changed since the last release, or since you opened Studio if there is none, or that
          it can’t be read. <b>●</b> means it did not change, <b>○</b> that there is nothing to compare it with yet.
        </p>}
      </div>}
      <div className="scroll">
        <table className="operators">
          <thead>
            <tr>
              <th className="c-check">
                <input type="checkbox" aria-label="Select all shown"
                  checked={editable.length > 0 && picked.length === editable.length}
                  onChange={e => setSelected(new Set(e.target.checked ? editable.map(o => o.id) : []))} />
              </th>
              <th className="c-label">Operator</th>
              <th className="c-source">Source</th>
              <th>Summary</th>
              <th className="c-words">Search words</th>
              <th className="c-help num">Help</th>
              <th className="c-version num">Version</th>
              <th className="c-problems">To do</th>
              <th className="c-open"><span className="sr">Open</span></th>
            </tr>
          </thead>
          <tbody>
            {sections.map(({ name: section, rows }) => <Fragment key={section}>
            <tr className="section-row"><th colSpan={9} scope="rowgroup">
              <button type="button" aria-expanded={!closed.has(section)} onClick={() => fold(section)}>
                <span className="fold" aria-hidden="true">{closed.has(section) ? '▸' : '▾'}</span>{section || 'No group'}
                <span className="dim">{rows.length}</span>
                {rows.some(o => o.problems.length) && <span className="left">{rows.filter(o => o.problems.length).length} to do</span>}
              </button>
            </th></tr>
            {!closed.has(section) && rows.map(o => (
              <tr key={o.id} className={selected.has(o.id) ? 'selected' : ''}>
                <td className="c-check">
                  <input type="checkbox" aria-label={`Select ${o.type}`} disabled={!!o.locked}
                    checked={selected.has(o.id)} onChange={() => toggle(o.id)} />
                </td>
                <td>
                  {o.locked ? <div>{o.label || o.derivedLabel}</div> : cell(o, 'label', 'Label', o.derivedLabel, true)}
                  <div className="type-name mono">{o.type}</div>
                </td>
                <td><FileLamp status={o.fileStatus} />{SOURCE[o.source]}{o.source === 'patched' && <div className="dim">patched by file</div>}</td>
                <td>{o.locked ? <span className="dim">{o.locked}</span> : cell(o, 'summary', 'Summary', 'Add a summary')}</td>
                <td>{!o.locked && cell(o, 'words', 'Search words', 'Add words')}</td>
                <td className={`num help-count ${o.help && o.help.written < o.help.total ? 'short' : ''}`}>
                  {o.help?.total ? `${o.help.written}/${o.help.total}` : '–'}
                </td>
                <td className="num">{o.version || '–'}</td>
                <td className="todo"><ToDo operator={o} /></td>
                <td className="c-open"><button type="button" className="btn small" aria-label={'Open ' + (o.label || o.type)} onClick={() => onOpen(o.id)}>Open</button></td>
              </tr>
            ))}
            </Fragment>)}
            {shown.length === 0 && (
              <tr><td /><td colSpan={8} className="dim">
                {snap!.operators.length ? 'No operators match this filter.' : <>
                  Select a COMP outside the package and press Add operator{embedded && ', or drop it here'}.{' '}
                  <button className="link" onClick={() => { studio.clearNotice(); studio.send({ type: 'newcomp' }); }}>
                    Start with an empty COMP
                  </button></>}
              </td></tr>
            )}
          </tbody>
        </table>
      </div>
    </section>
  );
}
