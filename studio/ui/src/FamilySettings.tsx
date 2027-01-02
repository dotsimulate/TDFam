import { useEffect, useLayoutEffect, useMemo, useRef, useState } from 'react';
import { CallbackField, CallbackHeading } from './Callbacks';
import { ColorField } from './ColorField';
import { CopyListing } from './CopyListing';
import { parseColor } from './color';
import { JsonEditor, Modal, Rows, object, unique, useDraft } from './Editors';
import { GroupEditor } from './GroupEditor';
import { ACCESS, LISTING, listedGroups, shopOf, systemsOf } from './listing';
import { nameProblem, rgb } from './NewFamily';
import { OpCreatePreview } from './OpCreatePreview';
import { PLATFORMS, buildMenu, menuSort, moveItem, renamedLayout, splitTypes, usesType, type MenuItem, type Platform } from './opCreate';
import { Select } from './Select';
import type { Compatibility, FamilyConfig, FamilyValues, Listing, MenuEntry, Settings, Studio } from './studio';

const knownSettings = ['sort_within_group', 'show_ungrouped', 'ungrouped_label', 'exclude_behavior'];
const tabs = ['Family', 'Menu', 'Groups', 'Labels', 'Compatibility', 'Website'] as const;
const hex = (values: FamilyValues) => '#' + [values.Colorr, values.Colorg, values.Colorb]
  .map(v => Math.round(v * 255).toString(16).padStart(2, '0')).join('');

export function form(data: Settings) {
  const { config, values } = data;
  return {
    values, color: hex(values), info: config.family_info,
    mode: values.Opcomp ? values.Opfolder ? 'both' : 'embedded' : values.Opfolder ? 'folder' : '',
    settings: Object.fromEntries(Object.entries(config.settings).filter(([key]) => knownSettings.includes(key))),
    custom: Object.entries(config.settings).filter(([key]) => !knownSettings.includes(key)),
    groups: Object.entries(config.tables.group_mapping).map(([name, ops]): [string, string] => [name, ops.join(', ')]),
    labels: Object.entries(config.tables.label_replacements),
    systems: Object.entries(config.tables.os_incompatible),
    /** Operators that named their own group and follow this layout from the next save on */
    released: [] as { id: string; group: string }[],
  };
}
type Form = ReturnType<typeof form>;

function documentOf(data: Form): FamilyConfig {
  if (data.custom.some(([key]) => knownSettings.includes(key))) throw Error('Use the menu controls for built-in settings.');
  if (data.info.PopMenu?.some(entry => !entry.label?.trim())) throw Error('Each menu item needs a label.');
  return {
    family_info: data.info, settings: { ...data.settings, ...unique(data.custom, 'custom settings') },
    tables: {
      group_mapping: unique(data.groups.map(([key, text]) => [key, splitTypes(text)]), 'groups'),
      label_replacements: unique(data.labels, 'label replacements'),
      os_incompatible: unique(data.systems, 'compatibility'),
    },
  };
}

/** Match ImportConfig's section replacement, including the old replace_index name. */
function imported(current: FamilyConfig, input: Record<string, unknown>): FamilyConfig {
  const tables = input.tables ?? {};
  if (!object(tables)) throw Error('Tables must be a JSON object.');
  const result = {
    settings: input.settings ?? current.settings,
    family_info: input.family_info ?? current.family_info,
    tables: {
      group_mapping: tables.group_mapping ?? current.tables.group_mapping,
      label_replacements: tables.label_replacements ?? tables.replace_index ?? current.tables.label_replacements,
      os_incompatible: tables.os_incompatible ?? current.tables.os_incompatible,
    },
  };
  if (!['settings', 'tables', 'family_info'].some(key => key in input)) throw Error('Expected family_info, settings or tables.');
  if (!object(result.settings) || !object(result.family_info) || !Object.values(result.tables).every(object))
    throw Error('Each config section needs a JSON object.');
  if (Object.values(result.tables.group_mapping).some(ops => !Array.isArray(ops) || ops.some(v => typeof v !== 'string')))
    throw Error('Each group needs a list of operator names.');
  if (Object.values(result.tables.os_incompatible).some(flags => !object(flags)))
    throw Error('Each compatibility rule needs Windows, Mac or exclude flags.');
  const entries = result.family_info.PopMenu;
  if (entries !== undefined && (!Array.isArray(entries) || entries.some(v => !object(v) || typeof v.label !== 'string')))
    throw Error('PopMenu needs a list of items with labels.');
  const info = result.family_info;
  if (['summary', 'doc_url', 'support_url'].some(k => k in info && typeof info[k] !== 'string'))
    throw Error('Summary, documentation and support must be text.');
  if ('os_compatible' in info && (!object(info.os_compatible) || Object.entries(info.os_compatible).some(([key, flag]) =>
      !['windows', 'mac'].includes(key) || ![0, 1].includes(flag as number))))
    throw Error('os_compatible takes windows and mac flags of 0 or 1.');
  if ([...Object.values(result.settings), ...Object.values(result.tables.label_replacements)].some(v =>
      typeof v !== 'string' && typeof v !== 'number')) throw Error('Settings and replacement values must be text or numbers.');
  return result as FamilyConfig;
}

const WIDE = '(min-width: 1080px)';

export function FamilySettings({ studio, live, onDirty }: { studio: Studio; live: Settings; onDirty?: (dirty: boolean) => void }) {
  const edit = useDraft(studio, live, form);
  useEffect(() => onDirty?.(edit.dirty), [edit.dirty]);
  const [wide, setWide] = useState(() => matchMedia(WIDE).matches);
  useEffect(() => {
    const query = matchMedia(WIDE), follow = () => setWide(query.matches);
    query.addEventListener('change', follow);
    return () => query.removeEventListener('change', follow);
  }, []);
  const { value: data, base } = edit;
  const [tab, setTab] = useState<typeof tabs[number]>('Family');
  const [preview, setPreview] = useState<boolean>();
  const [moves, setMoves] = useState<{ before: Form | null; after: Form }[]>([]);
  const [focusRule, setFocusRule] = useState<number>();
  const fields = useRef<HTMLFieldSetElement>(null);
  const side = wide && tab !== 'Groups';
  const showPreview = side || (preview ?? (tab === 'Groups' || tab === 'Labels' || tab === 'Compatibility'));
  const [platform, setPlatform] = useState<Platform>(studio.snap?.platform ?? 'windows');
  const released = data.released.filter(r => studio.snap?.operators.some(o => o.id === r.id && o.group === r.group));
  const operators = useMemo(() => !data.released.length ? studio.snap?.operators
    : studio.snap?.operators.map(o => data.released.some(r => r.id === o.id && r.group === o.group) ? { ...o, group: '' } : o),
    [studio.snap?.operators, data.released]);
  const needsMenu = showPreview || tab === 'Groups';
  const menu = useMemo(() => needsMenu ? buildMenu(operators ?? [], data, platform) : null,
    [needsMenu, operators, data, platform]);
  const [move, setMove] = useState<Settings | null>(null);
  const [json, setJson] = useState<{ config: FamilyConfig; base: Settings; form: Form } | null>(null);
  const { values, settings, info } = data;
  const locked = (...names: (keyof FamilyValues)[]) => names.some(key => base.locked.includes(key));
  const change = (patch: Partial<Form>) => edit.change({ ...data, ...patch });
  const editRule = (name: string, index: number) => {
    setTab('Compatibility');
    if (index < 0) change({ systems: [...data.systems, [name, { windows: 1, mac: 1, exclude: 0 }]] });
    setFocusRule(index < 0 ? data.systems.length : index);
  };
  useLayoutEffect(() => {
    if (focusRule === undefined) return;
    const input = fields.current?.querySelector<HTMLInputElement>('[data-rule="' + focusRule + '"]');
    input?.scrollIntoView({ block: 'nearest' });
    input?.focus();
    setFocusRule(undefined);
  }, [focusRule]);
  // Only consecutive group and preview gestures are undoable here. A raw edit, reload,
  // JSON import or successful save replaces the draft and invalidates the stack.
  const canUndo = moves.length > 0 && moves[moves.length - 1].after === data;
  const renamed = studio.snap?.renamed;
  useLayoutEffect(() => {
    if (!renamed || !edit.dirty || renamed.settingsBefore !== base.stamp) return;
    // A rename made elsewhere may target a name already in this draft. Keep the conflict visible.
    if (usesType(data, renamed.to)) return;
    const updated = new Map<Form, Form>();
    const follow = (value: Form) => {
      if (!updated.has(value)) updated.set(value, renamedLayout(value, renamed.from, renamed.to));
      return updated.get(value)!;
    };
    edit.rebase(follow(data), live);
    // The local Undo button uses reference equality to recognize consecutive drag operations.
    if (canUndo) setMoves(moves.map(({ before, after }) => ({ before: before && follow(before), after: follow(after) })));
  }, [renamed]);
  const arrange = (patch: Partial<Form>) => {
    const after = { ...data, ...patch };
    setMoves([...(canUndo ? moves.slice(-19) : []), { before: edit.dirty ? data : null, after }]);
    edit.change(after);
  };
  /** Open the lock: the operator's own group goes when this draft is saved, and the layout keeps it in `group`. */
  const release = (item: MenuItem, group = item.op.group) => arrange({
    ...moveItem(data, menu!, { ...item, op: { ...item.op, group: '' } }, group),
    released: [...data.released, { id: item.op.id, group: item.op.group }],
  });
  const undo = () => {
    const { before } = moves[moves.length - 1];
    setMoves(moves.slice(0, -1));
    if (before) edit.change(before);
    else edit.reset();
  };
  const set = (patch: Partial<FamilyValues>) => change({ values: { ...values, ...patch } });
  const setInfo = (patch: Partial<FamilyConfig['family_info']>) => change({ info: { ...info, ...patch } });
  const setListing = (key: keyof Listing, value: string) => setInfo({ listing: { ...info.listing, [key]: value } });
  // The family's own platforms. Both on is the default and is not written.
  const runsOn = (key: Platform) => Number(info.os_compatible?.[key] ?? 1) === 1;
  const setRunsOn = (key: Platform, on: boolean) => {
    const flags = { windows: +runsOn('windows'), mac: +runsOn('mac'), [key]: +on };
    const { os_compatible, ...rest } = info;
    change({ info: flags.windows && flags.mac ? rest : { ...rest, os_compatible: flags } });
  };
  const setting = (key: string, value: string) => change({ settings: { ...settings, [key]: value } });
  const pick = (key: string, title: string, choices: [string, string][]) =>
    <Select aria-label={title} value={String(settings[key] ?? choices[0][0])} onChange={v => setting(key, v)}
      choices={choices.map(([value, label]) => ({ value, label }))} />;
  const setColor = (color: string) => {
    const valid = parseColor(color);
    const [Colorr, Colorg, Colorb] = rgb(valid);
    change({ color, values: valid ? { ...values, Colorr, Colorg, Colorb } : values });
  };
  const problem = values.Family === base.values.Family ? '' : nameProblem(values.Family.trim(),
    studio.snap!.families.filter(name => name !== base.values.Family));
  const mode = data.mode;
  const save = () => {
    if (problem) throw Error(problem);
    if (!parseColor(data.color)) throw Error('Enter a color like #3e63dd.');
    if (['both', 'folder'].includes(mode) && !values.Opfolder.trim()) throw Error('Enter an operator folder inside the project.');
    edit.submit({ type: 'savesettings', path: studio.snap!.path, values, config: documentOf(data),
      ...(released.length && { released }) });
  };
  const colorLocked = locked('Colorr', 'Colorg', 'Colorb');
  const flags = [['Installonstart', 'Install on start'], ['Colorfileops', 'Color file operators'],
    ['Enforceopcolors', 'Enforce operator colors']] as const;

  return <section className={'settings-editor' + (side ? ' with-side' : '')}>
    <div className="title">
      <h2>Family settings</h2>
      <button className="link mono" onClick={() => studio.send({ type: 'locate', path: live.info })}>{live.info}</button>
      <button className="btn push" disabled={edit.busy} onClick={() => {
        try { setJson({ config: documentOf(data), base, form: data }); } catch (e) { edit.setError((e as Error).message); }
      }}>Import / export JSON</button>
    </div>
    <div className="tabs" aria-label="Family settings">
      {tabs.map(name => <button key={name} aria-selected={tab === name} onClick={() => setTab(name)}>{name}</button>)}
      {!side && <button type="button" className="push" aria-expanded={showPreview}
        onClick={() => setPreview(!showPreview)}>{showPreview ? 'Hide preview' : 'OP Create preview'}</button>}
    </div>
    <fieldset disabled={edit.busy} ref={fields}>
      {showPreview && menu && <div className="preview-slot"><OpCreatePreview studio={studio} familyDirty={edit.dirty}
        draft={data} menu={menu} platform={platform} onPlatform={setPlatform}
        organize={tab === 'Groups'} onOrganize={() => setTab('Groups')}
        onChange={arrange} onUndo={canUndo ? undo : undefined}
        compatibility={tab === 'Compatibility'} onRule={editRule}
        sourcesChanged={values.Opcomp !== base.values.Opcomp || values.Opfolder !== base.values.Opfolder} /></div>}
      {tab === 'Family' && <>
        {live.moveTo && <div className="bar">
          <button type="button" className="btn" disabled={edit.dirty || studio.link !== 'open'}
            onClick={() => setMove(live)}>Move data to TDXFam_Info…</button>
          <span className="note">{edit.dirty ? 'Save or discard this draft first.' : 'This package still stores data inside the family.'}</span>
        </div>}
        <div className="form">
          <label className="name" htmlFor="edit-family-name">Name</label>
          <div>
            <input id="edit-family-name" className="field" disabled={locked('Family')} value={values.Family}
              onChange={e => set({ Family: e.target.value })} />
            {problem ? <p className="warning">{problem}</p> : values.Family !== base.values.Family && <p className="note">
              The registry updates operator tags and shortcuts. The package path and old release folders keep their names.</p>}
          </div>
          <label className="name" htmlFor="edit-family-version">Version</label>
          <input id="edit-family-version" className="field mono short" disabled={locked('Version')} value={values.Version}
            onChange={e => set({ Version: e.target.value })} />
          <span className="name">Color</span>
          <ColorField value={data.color} onChange={setColor} disabled={colorLocked || edit.busy} />
          <span className="name">Operators</span>
          <div className="source-options">
            {([['embedded', 'Embedded'], ['folder', 'Files in a folder'], ['both', 'Both']] as const).map(([key, label]) =>
              <label key={key}><input type="radio" name="source" disabled={locked('Opcomp', 'Opfolder')}
                checked={mode === key} onChange={() => change({ mode: key, values: { ...values,
                  Opcomp: key === 'folder' ? '' : values.Opcomp || base.values.Opcomp || '@new',
                  Opfolder: key === 'embedded' ? '' : values.Opfolder || base.values.Opfolder || 'operators/' + values.Family.toLowerCase(),
                } })} /> {label}</label>)}
          </div>
          {!!values.Opcomp && <>
            <label className="name" htmlFor="masters">Masters COMP</label>
            <input id="masters" className="field mono" disabled={locked('Opcomp')} placeholder="Create custom_operators in this package"
              value={values.Opcomp === '@new' ? '' : values.Opcomp} onChange={e => set({ Opcomp: e.target.value || '@new' })} />
          </>}
          {['both', 'folder'].includes(mode) && <>
            <label className="name" htmlFor="edit-folder">Folder</label>
            <input id="edit-folder" className="field mono" disabled={locked('Opfolder')} value={values.Opfolder}
              onChange={e => set({ Opfolder: e.target.value })} />
          </>}
          <span /><p className="note">Changing sources leaves existing masters and files in place. Studio creates a missing project folder when you save.</p>
          {values.Index !== undefined && <>
            <label className="name" htmlFor="tab-index">Tab index</label>
            <div><input id="tab-index" className="field short mono" type="number" min="-1" value={values.Index} disabled={locked('Index')}
              onChange={e => set({ Index: Number(e.target.value) })} /> <span className="dim">−1 for automatic ordering</span></div>
          </>}
          {values.Compatibletypes !== undefined && <>
            <label className="name" htmlFor="compatible-types">Compatible types</label>
            <input id="compatible-types" className="field mono" disabled={locked('Compatibletypes')} value={values.Compatibletypes}
              onChange={e => set({ Compatibletypes: e.target.value })} />
          </>}
          <span /><div className="checks">{flags.map(([key, label]) => values[key] !== undefined &&
            <label key={key}><input type="checkbox" checked={values[key]} disabled={locked(key)}
              onChange={e => set({ [key]: e.target.checked })} /> {label}</label>)}</div>
        </div>
        {!!base.locked.length && <p className="note">Driven by TouchDesigner and read-only here · {base.locked.join(', ')}</p>}
      </>}
      {tab === 'Menu' && <>
        <div className="form">
          {([['summary', 'Summary'], ['doc_url', 'Documentation'], ['support_url', 'Support']] as const).map(([key, label]) =>
            <div className="form-row" key={key}>
              <label className="name" htmlFor={key}>{label}</label>
              <input id={key} className="field" value={info[key] ?? ''} placeholder={key === 'summary' ? 'What this family does' : 'https://'}
                onChange={e => setInfo({ [key]: e.target.value })} />
            </div>)}
          <span className="name">Sort each group</span>
          {pick('sort_within_group', 'Sort within groups', menuSort)}
          <label className="name" htmlFor="ungrouped_label">Ungrouped label</label>
          <input id="ungrouped_label" className="field" placeholder="Other" value={settings.ungrouped_label ?? ''}
            onChange={e => setting('ungrouped_label', e.target.value)} />
          <span /><label><input type="checkbox" checked={String(settings.show_ungrouped ?? '1') === '1'}
            onChange={e => setting('show_ungrouped', e.target.checked ? '1' : '0')} /> Show ungrouped operators</label>
          <span className="name">Excluded items</span>
          {pick('exclude_behavior', 'Excluded items', [['hide', 'Hide'], ['disable', 'Show disabled']])}
        </div>
        <CallbackHeading title="Right-click menu" studio={studio} />
        <Rows<MenuEntry> label="menu item" ordered items={info.PopMenu ?? []} blank={() => ({ label: '', callback: '' })}
          onChange={PopMenu => setInfo({ PopMenu })}>
          {(item, update, i) => <>
            <input className="field" aria-label={'Menu label ' + (i + 1)} value={item.label} placeholder="Label"
              onChange={e => update({ ...item, label: e.target.value })} />
            <CallbackField studio={studio} kind="menu" label={'Callback ' + (i + 1)} value={item.callback ?? ''}
              onChange={callback => update({ ...item, callback })} />
            <label><input type="checkbox" checked={!!item.disabled}
              onChange={e => update({ ...item, disabled: e.target.checked })} /> Disabled</label>
          </>}
        </Rows>
        <h3>Custom settings</h3>
        <p className="note callback-hint">In a menu callback, get the family with <code>family = op.FAMREGISTRY.GetFamilyOwner(info['family'])</code>.
          Read a saved value with <code>family.Config['settings'].get('key')</code>.</p>
        <Pairs items={data.custom} label="setting" names={['Key', 'Value']} onChange={custom => change({ custom })} />
      </>}
      {tab === 'Groups' && menu && <GroupEditor draft={data} family={values.Family} menu={menu}
        onChange={groups => change({ groups })} onArrange={arrange}
        onRelease={release}
        onUndo={!showPreview && canUndo ? undo : undefined} />}
      {tab === 'Website' && <>
        <p className="note">
          What the TDXFam website shows about this family. The tab, color, summary, documentation link and{' '}
          {listedGroups(studio.snap!, data).reduce((sum, group) => sum + group.ops.length, 0)} operators with their summaries
          come from the family. Fill in the rest once and save it, then copy the listing and open the website. Its form is filled in from that.
        </p>
        <CopyListing studio={studio} family={data} />
        <div className="form">
          {LISTING.map(([key, label, placeholder]) => {
            const value = info.listing?.[key] ?? '';
            const choices = key === 'access' ? ACCESS : key === 'os' ? systemsOf(info) : null;
            const id = 'listing-' + key;
            return <div className="form-row" key={key}>
              {choices ? <span className="name">{label}</span> : <label className="name" htmlFor={id}>{label}</label>}
              {choices ? <Select aria-label={label} value={value} onChange={v => setListing(key, v)}
                  choices={choices.map(([value, label]) => ({ value, label }))} />
                : key === 'about' ? <textarea id={id} className="field" rows={4} value={value} placeholder={placeholder}
                  onChange={e => setListing(key, e.target.value)} />
                : <input id={id} type="text" className="field" value={value} onChange={e => setListing(key, e.target.value)}
                  placeholder={key === 'support' && shopOf({ support_url: info.support_url }) || placeholder} />}
            </div>;
          })}
        </div>
      </>}
      {tab === 'Labels' && <>
        <p className="note">Studio applies replacements from top to bottom. Leave the replacement empty to remove text.</p>
        <Pairs items={data.labels} label="replacement" names={['Find', 'Replace with']} ordered onChange={labels => change({ labels })} />
      </>}
      {tab === 'Compatibility' && <>
        <div className="runs-on">
          <span>The family runs on</span>
          {PLATFORMS.map(([key, label]) => <label key={key}><input type="checkbox" aria-label={'Family runs on ' + label} checked={runsOn(key)}
            onChange={e => setRunsOn(key, e.target.checked)} /> {label}</label>)}
        </div>
        <p className="note">Both platforms are on by default. A platform that is off for the family disables all of its operators there.
          One operator is limited on its own page, under Details, or by a rule here.</p>
        <h3>Rules</h3>
        <p className="note">{showPreview && 'Select an operator above to add or edit its rule. '}
          Exclude hides or disables an operator on both platforms according to the Menu setting.</p>
        <Rows<[string, Compatibility]> label="rule" items={data.systems} onChange={systems => change({ systems })}
          blank={() => ['', { windows: 1, mac: 1, exclude: 0 }]}>
          {([name, rule], update, i) => <>
            <input className="field mono" data-rule={i} aria-label={'Operator name ' + (i + 1)} value={name} placeholder="Operator name"
              onChange={e => update([e.target.value, rule])} />
            {([['windows', 'Windows'], ['mac', 'Mac'], ['exclude', 'Exclude']] as const).map(([key, label]) =>
              <label key={key}><input type="checkbox" checked={Number(rule[key] ?? (key === 'exclude' ? 0 : 1)) === 1}
                onChange={e => update([name, { ...rule, [key]: e.target.checked ? 1 : 0 }])} /> {label}</label>)}
          </>}
        </Rows>
      </>}
    </fieldset>
    {edit.actions('Save family settings', save)}
    {move && <Modal title="Move family data to TDXFam_Info?" onClose={() => setMove(null)}>
      <p>Studio will create <span className="mono">{move.moveTo}</span>, link the five settings DATs
        and update the stock config reader and DAT Execute callback.</p>
      <p>The existing DATs stay inside the family as compatibility copies. Save the whole package to keep the new layout.</p>
      <button className="btn main" type="button" disabled={studio.link !== 'open'} onClick={() => {
        if (studio.send({ type: 'moveinfo', path: studio.snap!.path, stamp: move.stamp })) setMove(null);
      }}>Move and verify data</button>
    </Modal>}
    {json && <JsonEditor studio={studio} title="Family config JSON" value={json.config} onClose={() => setJson(null)}
      onImport={input => edit.change({ ...form({ ...json.base, config: imported(json.config, input) }),
        values: json.form.values, mode: json.form.mode, color: json.form.color }, json.base)} />}
  </section>;
}

function Pairs({ items, label, names, ordered, onChange }: {
  items: [string, string][]; label: string; names: [string, string]; ordered?: boolean;
  onChange: (items: [string, string][]) => void;
}) {
  return <Rows<[string, string]> label={label} items={items} blank={() => ['', '']} onChange={onChange} ordered={ordered}>
    {([name, value], update, index) => <>
      <input className="field pair-name" value={name} aria-label={names[0] + ' ' + (index + 1)} placeholder={names[0]}
        onChange={e => update([e.target.value, value])} />
      <input className="field" value={value} aria-label={names[1] + ' ' + (index + 1)} placeholder={names[1]}
        onChange={e => update([name, e.target.value])} />
    </>}
  </Rows>;
}
