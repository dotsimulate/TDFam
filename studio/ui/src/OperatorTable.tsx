import { useState } from 'react';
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
  shown: Operator[];
  onOpen: (id: string) => void;
  query: string;
  setQuery: (value: string) => void;
  filter: string;
  setFilter: (value: string) => void;
}

export function OperatorTable({ studio, shown, onOpen, query, setQuery, filter, setFilter }: Props) {
  const { snap, edit, answers } = studio;
  const [selected, setSelected] = useState<Set<string>>(new Set());
  const [bulkGroup, setBulkGroup] = useState('');
  const [bulkWords, setBulkWords] = useState('');
  const editable = shown.filter(o => !o.locked);
  const picked = editable.filter(o => selected.has(o.id));

  const toggle = (id: string) => setSelected(old => {
    const next = new Set(old);
    if (!next.delete(id)) next.add(id);
    return next;
  });

  const applyBulk = () => {
    const edits: Edit[] = [];
    const group = bulkGroup.trim();
    const added = bulkWords.split(',').map(w => w.trim()).filter(Boolean);
    for (const o of picked) {
      if (group) edits.push({ id: o.id, field: 'group', value: group, expected: o.group });
      if (added.length) {
        const words = o.words.split(',').map(w => w.trim()).filter(Boolean);
        const value = [...words, ...added.filter(w => !words.includes(w))].join(', ');
        edits.push({ id: o.id, field: 'words', value, expected: o.words });
      }
    }
    if (!edits.length) return;
    edit(edits);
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
          <Status studio={studio} />
        </div>
      ) : (
        <div className="bar">
          <strong>{picked.length} selected</strong>
          <Cell name="Set group" className="" derived value={bulkGroup} placeholder="Set group"
            suggestions={snap!.groups} answers={answers} onSave={setBulkGroup} />
          <input type="text" value={bulkWords} onChange={e => setBulkWords(e.target.value)}
            placeholder="Add search words" aria-label="Add search words" />
          <button className="btn main" onClick={applyBulk}>Apply</button>
          <button className="btn" onClick={() => setSelected(new Set())}>Clear selection</button>
        </div>
      )}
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
              <th className="c-group">Group</th>
              <th>Summary</th>
              <th className="c-words">Search words</th>
              <th className="c-help num">Help</th>
              <th className="c-version num">Version</th>
              <th className="c-problems">To do</th>
            </tr>
          </thead>
          <tbody>
            {shown.map(o => (
              <tr key={o.id} className={selected.has(o.id) ? 'selected' : ''}>
                <td className="c-check">
                  <input type="checkbox" aria-label={`Select ${o.type}`} disabled={!!o.locked}
                    checked={selected.has(o.id)} onChange={() => toggle(o.id)} />
                </td>
                <td>
                  {o.locked ? <div>{o.label || o.derivedLabel}</div> : cell(o, 'label', 'Label', o.derivedLabel, true)}
                  <button className="link mono" onClick={() => onOpen(o.id)}>{o.type}</button>
                </td>
                <td><FileLamp status={o.fileStatus} />{SOURCE[o.source]}{o.source === 'patched' && <div className="dim">patched by file</div>}</td>
                <td>{o.locked ? <span className="dim">{o.derivedGroup || 'None'}</span>
                  : cell(o, 'group', 'Group', o.derivedGroup || 'None', true)}</td>
                <td>{o.locked ? <span className="dim">{o.locked}</span> : cell(o, 'summary', 'Summary', 'Add a summary')}</td>
                <td>{!o.locked && cell(o, 'words', 'Search words', 'Add words')}</td>
                <td className={`num help-count ${o.help && o.help.written < o.help.total ? 'short' : ''}`}>
                  {o.help?.total ? `${o.help.written}/${o.help.total}` : '–'}
                </td>
                <td className="num">{o.version || '–'}</td>
                <td className="todo"><ToDo operator={o} /></td>
              </tr>
            ))}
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
      {embedded && <p className="note">
        Drop a family or package here to open it. Drop a placed operator to compare it, or one from another family to open it or adopt a copy.
        Drop any other COMP to add it.
        Drop a parameter to describe it and to choose if placed operators keep its value.
        The studio button in the main menu bar takes both too.
      </p>}
      <p className="note">
        Enter saves and moves down, Escape puts the old value back. Pasting several lines fills the rows below.
        Labels and groups in <span className="derived-sample">italic</span> are not set on the operator. TDXFam derives
        them from its name, the group table or the folder.
      </p>
    </section>
  );
}
