import { useEffect, useState } from 'react';
import { CallbackField, CallbackHeading } from './Callbacks';
import { JsonEditor, Modal, Rows, object, unique, useDraft } from './Editors';
import { Select } from './Select';
import type { Manifest, RulesDocument, Shortcut, StateRules, Studio } from './studio';

type Binding = [string, Shortcut];
type Extension = [string, string];
interface Path {
  name: string;
  storage: string;
  dats: string;
  extensions: Extension[];
  original: StateRules;
}

// Keep unknown fields on callback actions, paths and empty rule sets from earlier versions.
function form({ document }: Manifest) {
  return {
    shortcuts: Object.entries(document.Shortcuts),
    paths: Object.entries(document.StateRetain).map(([name, rules]): Path => ({
      name, original: rules,
      storage: (rules.storage ?? []).join('\n'), dats: (rules.dats ?? []).join('\n'),
      extensions: Object.entries(rules.extensions ?? {}).map(([key, values]) => [key, values.join('\n')]),
    })),
  };
}

function documentOf(data: ReturnType<typeof form>): RulesDocument {
  const lines = (text: string) => text.split(/\r?\n/).filter(value => value.trim());
  const Shortcuts = unique(data.shortcuts.map(([key, value]) => [key.trim(), value]), 'shortcuts');
  for (const [key, action] of Object.entries(Shortcuts)) {
    if (!(typeof action === 'string' ? action : action.callback)?.trim()) throw Error('Give ' + key + ' a parameter or callback.');
  }
  const StateRetain = unique<StateRules>(data.paths.map(path => {
    const rules = { ...path.original };
    if (path.storage || rules.storage) rules.storage = lines(path.storage);
    if (path.dats || rules.dats) rules.dats = lines(path.dats);
    if (path.extensions.length || rules.extensions)
      rules.extensions = unique(path.extensions.map(([key, text]) => [key.trim(), lines(text)]), 'extensions');
    return [path.name.trim(), rules];
  }), 'component paths');
  return { Shortcuts, StateRetain };
}

function imported(input: Record<string, unknown>, previous: RulesDocument) {
  const { Shortcuts = previous.Shortcuts, StateRetain = previous.StateRetain } = input;
  if (!('Shortcuts' in input || 'StateRetain' in input) || !object(Shortcuts) || !object(StateRetain))
    throw Error('Include a Shortcuts or StateRetain object.');
  if (Object.values(Shortcuts).some(action => typeof action !== 'string' && !(object(action) && typeof action.callback === 'string')))
    throw Error('Use a parameter name or an object with a callback name for each shortcut.');
  const patterns = (list: unknown) => Array.isArray(list) && list.every(s => typeof s === 'string' && s.trim());
  for (const [name, value] of Object.entries(StateRetain)) {
    if (!object(value) || ('storage' in value && !patterns(value.storage)) || ('dats' in value && !patterns(value.dats)) ||
        ('extensions' in value && (!object(value.extensions) || !Object.values(value.extensions).every(patterns))))
      throw Error('Check the storage, DAT and extension rule lists for ' + name + '.');
  }
  return { Shortcuts, StateRetain } as RulesDocument;
}

function changesPacked(base: Manifest, next: RulesDocument) {
  return (['Shortcuts', 'StateRetain'] as const).some(section => base.packed[section]?.some(key =>
    JSON.stringify(base.document[section][key]) !== JSON.stringify(next[section][key])));
}

export type ManifestState = 'clean' | 'dirty' | 'saving';

export function OperatorManifest({ studio, live, onState }: {
  studio: Studio; live: Manifest; onState?: (state: ManifestState) => void;
}) {
  const edit = useDraft(studio, live, form);
  useEffect(() => {
    onState?.(edit.busy ? 'saving' : edit.dirty ? 'dirty' : 'clean');
  }, [edit.busy, edit.dirty, onState]);
  const { value, base } = edit;
  const [json, setJson] = useState<{ base: Manifest; document: RulesDocument } | null>(null);
  const [confirm, setConfirm] = useState<RulesDocument | null>(null);
  const path = studio.snap!.path;
  const submit = (document: RulesDocument, confirmed = false) => {
    if (!confirmed && changesPacked(base, document)) return setConfirm(document);
    setConfirm(null);
    edit.submit({ type: 'savemanifest', id: live.id, path, document, confirmed });
  };
  return <section className="manifest-editor">
    <div className="title">
      <span className="dim">Saved {live.location}</span>
      <button className="link" disabled={edit.busy} onClick={() => studio.send({ type: 'manifest', id: live.id, path })}>Refresh</button>
      <button className="btn push" disabled={edit.busy} onClick={() => {
        try { setJson({ base, document: documentOf(value) }); } catch (e) { edit.setError((e as Error).message); }
      }}>Import / export JSON</button>
    </div>
    {!!Object.keys(live.packed).length && <p className="warning">Some rules are stored inside the .tox. Studio will ask before rewriting it.</p>}
    <fieldset disabled={edit.busy}>
      <CallbackHeading title="Shortcuts" studio={studio} />
      <p className="note">Use a key combination like <code>ctrl.shift.r</code> to pulse or toggle a parameter, or call a function in the family callbacks DAT.</p>
      <Rows<Binding> label="shortcut" items={value.shortcuts} blank={() => ['', '']}
        onChange={shortcuts => edit.change({ ...value, shortcuts })}>
        {([keys, action], set, i) => {
          const callback = typeof action !== 'string';
          return <>
            <input className="field mono pair-name" aria-label={'Keys ' + (i + 1)} placeholder="ctrl.shift.r" value={keys}
              onChange={e => set([e.target.value, action])} />
            <Select aria-label={'Action ' + (i + 1)} value={callback ? 'callback' : 'parameter'}
              choices={[{ value: 'parameter', label: 'Parameter' }, { value: 'callback', label: 'Callback' }]}
              onChange={kind => set([keys, kind === 'callback' ? { callback: '' } : ''])} />
            {callback ? <CallbackField studio={studio} kind="shortcut" label={'Target ' + (i + 1)} value={action.callback}
              onChange={name => set([keys, { ...action, callback: name }])} /> :
              <input className="field mono" aria-label={'Target ' + (i + 1)} placeholder="Render"
                value={action} onChange={e => set([keys, e.target.value])} />}
          </>;
        }}
      </Rows>
      <h3>State retain</h3>
      <p className="note">Keep storage, DAT contents and extension values through updates and stubs.
        Use <code>.</code> for this COMP or a path inside it. Put one name or pattern per line.
        For example, <code>state*</code> keeps matching keys, <code>!cache</code> excludes one,
        and <code>config:update</code> or <code>config:stub</code> limits when it applies.</p>
      <div className="state-paths">
        <Rows<Path> label="path" items={value.paths} onChange={paths => edit.change({ ...value, paths })}
          blank={() => ({ name: value.paths.length ? '' : '.', storage: '', dats: '', extensions: [], original: {} })}>
          {(entry, set, i) => <div className="state-path">
            <label>COMP path
              <input className="field mono" aria-label={'COMP path ' + (i + 1)} value={entry.name} placeholder="base1"
                onChange={e => set({ ...entry, name: e.target.value })} />
            </label>
            <div className="state-lists">
              {(['storage', 'dats'] as const).map(key => {
                const label = key === 'storage' ? 'Storage keys' : 'DATs';
                return <label key={key}>{label}
                  <textarea rows={3} className="field mono" aria-label={label + ' ' + (i + 1)} spellCheck={false}
                    placeholder={key === 'storage' ? 'savedState' : 'presets'} value={entry[key]}
                    onChange={e => set({ ...entry, [key]: e.target.value })} />
                </label>;
              })}
            </div>
            <Rows<Extension> label="extension" items={entry.extensions} blank={() => ['', '']}
              onChange={extensions => set({ ...entry, extensions })}>
              {([name, text], update, j) => <>
                <input className="field mono" aria-label={'Class ' + (i + 1) + '.' + (j + 1)} value={name}
                  placeholder="Extension class" onChange={e => update([e.target.value, text])} />
                <textarea rows={2} className="field mono" aria-label={'Extension keys ' + (i + 1) + '.' + (j + 1)}
                  value={text} placeholder="Stored keys" spellCheck={false} onChange={e => update([name, e.target.value])} />
              </>}
            </Rows>
          </div>}
        </Rows>
      </div>
    </fieldset>
    {edit.actions('Save manifest', () => submit(documentOf(value)))}
    {json && <JsonEditor studio={studio} title="Manifest rules JSON" value={json.document} onClose={() => setJson(null)}
      onImport={input => edit.change(form({ ...json.base, document: imported(input, json.document) }), json.base)} />}
    {confirm && <Modal title="Update the .tox file?" onClose={() => setConfirm(null)}>
      <p>You changed a rule stored inside the .tox. Studio will verify the rewritten file and keep its last version beside it as <code>.tox.previous</code>.</p>
      {base.warning && <p className="warning">{base.warning}</p>}
      <button className="btn main" onClick={() => submit(confirm, true)}>Update file and save</button>
    </Modal>}
  </section>;
}
