import { useCallback, useEffect, useLayoutEffect, useRef, useState } from 'react';
import { Cell } from './Cell';
import { Copies } from './Copies';
import { FileLamp } from './FileLamp';
import { OperatorManifest, type ManifestState } from './OperatorManifest';
import { RenameType } from './RenameType';
import { PLATFORMS, type Layout } from './opCreate';
import { Select } from './Select';
import { Status } from './Status';
import type { Field, Kept, Operator, Parameter, Studio } from './studio';

const SOURCE = {
  embedded: 'Embedded in the family',
  folder: 'In the folder',
  patched: 'Embedded, patched by a newer file in the folder',
};

export const KEPT: Record<Kept, string> = {
  both: 'Kept',
  update: 'Only on updates',
  stub: 'Only on stubs',
  none: 'Not kept',
};

const keyOf = (p: Parameter) => `${p.child}:${p.name}`;

export type Tab = 'details' | 'copies' | 'parameters' | 'others' | 'manifest';

interface Props {
  studio: Studio;
  operator: Operator;
  onBack: () => void;
  onStep: (step: number) => void;
  /** Kept by the app, so Previous and Next stay on the same tab */
  tab: Tab;
  setTab: (tab: Tab) => void;
  preview?: {
    groups: string[];
    inherited: string;
    dirty: boolean;
    draft?: Layout;
    position: number;
    count: number;
    saving: boolean;
    onManifestState: (state: ManifestState) => void;
  };
}

export function OperatorPage({ studio, operator: o, onBack, onStep, tab: chosen, setTab, preview }: Props) {
  const { parameters, answers, edit, send, link, marked, setMarked, copies, dropped } = studio;
  const [renaming, setRenaming] = useState(false);
  const [rules, setRules] = useState<ManifestState>('clean');
  const reportRules = useCallback((state: ManifestState) => {
    setRules(state);
    preview?.onManifestState(state);
  }, [preview?.onManifestState]);
  useLayoutEffect(() => {
    setRenaming(false);
    reportRules('clean');
  }, [o.id, o.type, reportRules]);

  // Also after every answer, because an undo can change anything on this page
  useEffect(() => {
    if (link === 'open') send({ type: 'open', id: o.id });
  }, [o.id, link, send, answers]);

  // The mark on dropped parameters goes away with this page
  useEffect(() => () => setMarked(old => (old?.id === o.id ? null : old)), [o.id, setMarked]);
  const keys = marked?.id === o.id ? marked.keys : [];
  const firstMarked = useRef<HTMLTableRowElement>(null);

  const found = parameters?.id === o.id ? parameters.found : undefined;
  const list = found && found.custom;

  // A dropped copy is compared on the Copies tab, dropped parameters are marked on theirs
  useEffect(() => {
    if (dropped?.id === o.id) setTab(dropped.path ? 'copies' : 'details');
  }, [dropped, o.id, setTab]);
  useEffect(() => {
    if (!found || !keys.length) return;
    setTab(list?.some(p => keys.includes(keyOf(p))) ? 'parameters' : 'others');
    // After the tab is shown, a hidden row does not scroll
    requestAnimationFrame(() => firstMarked.current?.scrollIntoView({ block: 'center' }));
  }, [marked, !!found]);
  const pages = [...new Set(list?.map(p => p.page))];

  const field = (key: Field, text: string, placeholder: string, derived = false) => (
    <>
      <span className="name">{text}</span>
      <Cell key={o.id + key} name={text} className="field" value={o[key]} placeholder={placeholder} derived={derived}
        suggestions={key === 'group' ? preview?.groups ?? studio.snap!.groups : undefined}
        disabled={!!o.locked || link !== 'open'} answers={answers}
        onSave={value => edit([{ id: o.id, field: key, value, expected: o[key] }])} />
    </>
  );

  const mark = (p: Parameter) => ({
    ref: keyOf(p) === keys[0] ? firstMarked : undefined,
    className: keys.includes(keyOf(p)) ? 'marked' : undefined,
  });

  const kept = (p: Parameter) => p.fixed ? <span className="dim" title={p.fixed}>{p.fixed}</span> : (
    <Select aria-label={`Keep ${[p.child, p.name].filter(Boolean).join(' ')}`} value={p.kept}
      className={`${p.kept === (p.child ? 'none' : 'both') ? 'dim' : ''}`} disabled={!!found?.problem}
      placeholder={p.kept === 'mixed' ? 'Differs per part' : undefined}
      choices={Object.entries(KEPT).map(([value, label]) => ({ value, label }))}
      onChange={value => edit([{ id: o.id, field: 'kept', child: p.child, parameter: p.name, value, expected: p.kept }])} />
  );

  const helpRow = (p: Parameter) => (
    <tr key={p.name} {...mark(p)}>
      <td>{p.label}<div className="mono dim">{p.name}</div></td>
      <td className="dim">{p.style}</td>
      <td>{kept(p)}</td>
      <td>
        <Cell key={o.id + p.name} name={`Help for ${p.name}`} column="help" value={p.help} placeholder="Missing"
          answers={answers}
          onSave={value => edit([{ id: o.id, field: 'help', parameter: p.name, value, expected: p.help }])}
          onPasteLines={lines => {
            const start = list!.indexOf(p);
            edit(lines.slice(0, list!.length - start).map((value, i) => ({
              id: o.id, field: 'help', parameter: list![start + i].name, value, expected: list![start + i].help,
            })));
          }} />
      </td>
    </tr>
  );

  const paths = copies?.id === o.id ? copies.paths : undefined;
  const missingHelp = o.help ? o.help.total - o.help.written : 0;
  const exceptions = found ? found.others.length + found.rules.length : 0;
  const tabs: [Tab, string, number | undefined, string?][] = [
    ['details', 'Details', !o.locked && !o.summary ? 1 : undefined, 'No summary'],
    ['copies', 'Copies', paths?.length, 'Placed copies in this project'],
    ['parameters', 'Parameters', missingHelp || undefined, `${missingHelp} without help`],
    ['manifest', 'Shortcuts & state', undefined],
    ...(found ? [['others', 'Built-in and inside', exceptions || undefined, 'Exceptions to what is kept'] as [Tab, string, number | undefined, string]] : []),
  ];
  const tab = tabs.some(([id]) => id === chosen) ? chosen : 'details';
  const path = studio.snap!.path;
  const manifest = studio.manifest?.id === o.id ? studio.manifest : null;
  useEffect(() => {
    if (link === 'open' && tab === 'manifest') send({ type: 'manifest', id: o.id, path });
  }, [tab, path, o.id, link, send, answers]);
  const warn = (id: Tab) => id === 'details' || id === 'parameters';

  // Arrow keys move between tabs, as in any tab list
  const onTabKey = (e: React.KeyboardEvent) => {
    const by = e.key === 'ArrowRight' ? 1 : e.key === 'ArrowLeft' ? -1 : 0;
    if (!by) return;
    const index = tabs.findIndex(([id]) => id === tab);
    const next = tabs[(index + by + tabs.length) % tabs.length][0];
    setTab(next);
    document.getElementById(`tab-${next}`)?.focus();
  };

  const panel = (id: Tab) => ({ id: `panel-${id}`, role: 'tabpanel', 'aria-labelledby': `tab-${id}`, hidden: tab !== id });

  return (
    <section>
      <div className="crumb">
        <button className="link" onClick={onBack} disabled={preview?.saving}>
          {preview ? '← Back to preview' : '← All operators'}
        </button>
        <Status studio={studio} />
        <div className="operator-steps">
          {preview && <span className="dim">{preview.position} of {preview.count}</span>}
          {(!preview || preview.count > 1) && <>
            <button className="btn" onClick={() => onStep(-1)} disabled={preview?.saving}>Previous</button>
            <button className="btn" onClick={() => onStep(1)} disabled={preview?.saving}>Next</button>
          </>}
        </div>
      </div>
      <div className="title">
        <h2>{o.label || o.derivedLabel}</h2>
        <span className="mono dim">{o.type}</span>
        {studio.snap!.canRename && <button className="link" type="button" disabled={link !== 'open' || rules !== 'clean'}
          onClick={() => setRenaming(true)}>Rename type…</button>}
        <span className="dim">{SOURCE[o.source]}{o.version && `, version ${o.version}`}</span>
        <button className="link" disabled={link !== 'open'} onClick={() => send({ type: 'locate', id: o.id })}>
          {o.source === 'embedded' ? 'Show in TouchDesigner' : 'Show the file'}
        </button>
      </div>
      {renaming && <RenameType studio={studio} operator={o} draft={preview?.draft} onClose={() => setRenaming(false)} />}
      {studio.snap!.canRename && rules === 'dirty' && <p className="note">
        Save or discard your Shortcuts &amp; state changes before renaming this type.
      </p>}
      {studio.snap!.canRename === false && <p className="note">
        Update Studio to enable type renaming.
      </p>}
      {o.locked && <p className="warning">{o.locked}</p>}
      {o.fileStatus && <p className="note"><FileLamp status={o.fileStatus} detail /></p>}
      {o.problems.filter(([level]) => level === 'error').map(([level, text]) => <p key={text} className={level}>{text}</p>)}
      {o.details.map(text => <p key={text} className="mono dim">{text}</p>)}

      <div className="tabs" role="tablist" aria-label="Sections" onKeyDown={onTabKey}>
        {tabs.map(([id, text, count, hint]) => (
          <button key={id} id={`tab-${id}`} role="tab" aria-selected={tab === id} aria-controls={`panel-${id}`}
            tabIndex={tab === id ? 0 : -1} onClick={() => setTab(id)}>
            {text}
            {count !== undefined && <span className={`pill ${warn(id) ? 'warning' : ''}`} title={hint}>{count}</span>}
          </button>
        ))}
      </div>

      {/* Every tab stays mounted, so a comparison or a half-typed help text survives switching */}
      <div {...panel('details')}>
      {preview && !o.locked && <p className="note">
        Leaving a field saves it to the operator. {preview.dirty && 'Your family settings are still a draft.'}
      </p>}
      <div className="form">
        {field('label', 'Label', o.derivedLabel, true)}
        {field('summary', 'Summary', 'One sentence, shown in the operator menu')}
        {field('group', 'Group', (preview?.inherited ?? o.derivedGroup) || 'None', true)}
        {preview && !o.locked && <span className="note op-group-note">
          This field overrides the family mapping. Clear it to {preview.inherited ?
            <>use <strong>{preview.inherited}</strong> in the preview.</> : 'let the family choose the group.'}
        </span>}
        {field('words', 'Search words', 'Words people might type to find it, separated by commas')}
        {field('link', 'Documentation', 'Web address that Documentation in the operator menu opens')}
        <span className="name">Runs on</span>
        <div className="runs-on">
          {PLATFORMS.map(([key, label]) => <label key={key}><input type="checkbox" aria-label={'Runs on ' + label} checked={o[key] !== '0'}
            disabled={!!o.locked || link !== 'open'}
            onChange={e => edit([{ id: o.id, field: key, value: e.target.checked ? '1' : '0', expected: o[key] === '0' ? '0' : '1' }])} /> {label}</label>)}
          <span className="dim">Off disables it in OP Create on that platform.</span>
        </div>
      </div>
      {!o.locked && <p className="note">Saved {o.storedIn}.{o.file && <> The operator is <span className="mono">{o.file}</span>.</>}</p>}
      </div>

      <div {...panel('manifest')}>
        {!manifest ? <p className="dim">Reading the manifest…</p>
          : 'problem' in manifest ? <p className="error">{manifest.problem}</p>
          : <OperatorManifest key={o.id} studio={studio} live={manifest} onState={reportRules} />}
      </div>

      <div {...panel('copies')}>
        <Copies key={o.id} studio={studio} operator={o} />
        {!paths && <p className="dim">Looking for placed copies…</p>}
      </div>

      <div {...panel('parameters')}>
      {!!o.help?.total && <p className="dim">{o.help.written} of {o.help.total} have help.</p>}
      {list === undefined && o.help !== null && <p className="dim">Reading the parameters…</p>}
      {list === null && <p className="dim">
        {o.source === 'embedded' ? 'This operator has no custom parameters to describe.'
          : 'The parameters are inside the .tox file. Edit their help in TouchDesigner.'}
      </p>}
      {list?.length === 0 && <p className="dim">This operator has no custom parameters.</p>}
      {found?.problem && <p className="error">{found.problem}</p>}
      {!!found && <p className="note">
        Kept: a placed operator keeps its value when it is turned into a stub or updated. Not kept: it gets the value of the master.
      </p>}
      {pages.map(page => (
        <table key={page} className="help">
          <thead><tr><th>{page}</th><th>Style</th><th>On stub and update</th><th>Help</th></tr></thead>
          <tbody>{list!.filter(p => p.page === page).map(helpRow)}</tbody>
        </table>
      ))}
      </div>

      {!!found && <div {...panel('others')}>
        {!found.others.length && !found.rules.length && <p className="dim">No exceptions.</p>}
        {!!found.others.length && (
          <table className="help">
            <thead><tr><th>Parameter</th><th>Style</th><th>On stub and update</th><th>Operator</th></tr></thead>
            <tbody>{found.others.map(p => (
              <tr key={keyOf(p)} {...mark(p)}>
                <td>{p.label}<div className="mono dim">{p.name}</div></td>
                <td className="dim">{p.style}</td>
                <td>{kept(p)}</td>
                <td className="mono">{p.child || <span className="dim">{o.type} itself</span>}</td>
              </tr>
            ))}</tbody>
          </table>
        )}
        {!!found.rules.length && <p className="rules">
          Rules for several parameters, from <span className="mono">FamManifest/ParRetain</span>:{' '}
          {found.rules.map(r => (
            <span key={r.path + r.rule} className={r.unused ? 'warning' : ''}>
              <span className="mono">{r.rule}</span>{r.path !== '.' && <> in <span className="mono">{r.path}</span></>}
              {r.unused && ', matches nothing'}
            </span>
          ))}
        </p>}
        <p className="note">
          Built-in parameters are kept, parameters of operators inside are not. Only exceptions are listed.
          To add one, drop the parameter from a parameter window on this window or on the studio button in the main menu bar.
        </p>
      </div>}
      {!preview && <Remove studio={studio} operator={o} />}
    </section>
  );
}

/** Takes the operator out of the family, after showing what that does. */
function Remove({ studio, operator: o }: { studio: Studio; operator: Operator }) {
  const { removal, setRemoval, send, clearNotice } = studio;
  const [asked, setAsked] = useState(false);
  const shown = asked && removal?.id === o.id ? removal : null;
  const ask = (confirm: boolean) => { clearNotice(); send({ type: 'remove', id: o.id, name: o.type, confirm }); };
  const close = () => { setAsked(false); setRemoval(null); };
  useEffect(() => close, [o.id]);
  return (
    <div className="remove">
      <h3>Remove from the family</h3>
      {!shown ? (
        <p><button className="btn" onClick={() => { setAsked(true); ask(false); }}>Remove {o.label || o.derivedLabel}…</button>
          {' '}<span className="dim">Shows what would happen first.</span></p>
      ) : (
        <div className="confirm" role="alertdialog" aria-label={`Remove ${o.type}`}>
          <p><strong>Remove {shown.name} from the family?</strong></p>
          <ul>
            {shown.masters.map(path => <li key={path}>The master <span className="mono">{path}</span> is deleted.</li>)}
            {shown.files.map(path => <li key={path}><span className="mono">{path}</span> is renamed to <span className="mono">{path.split('/').pop()}.removed</span>, so the family does not see it any more.</li>)}
            <li>{shown.copies.length
              ? <>{shown.copies.length === 1 ? 'The placed copy' : `The ${shown.copies.length} placed copies`} <span className="mono">{shown.copies.slice(0, 4).join(', ')}{shown.copies.length > 4 ? ', …' : ''}</span> {shown.copies.length === 1 ? 'stays' : 'stay'} in your project, without a master to update from.</>
              : 'No placed copies in this project.'}</li>
          </ul>
          <p className="dim">Ctrl+Z in TouchDesigner brings it back.</p>
          <p>
            <button className="btn danger" onClick={() => { close(); ask(true); }}>Remove {shown.name}</button>{' '}
            <button className="btn" onClick={close}>Cancel</button>
          </p>
        </div>
      )}
    </div>
  );
}
