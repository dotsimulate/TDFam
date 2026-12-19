import { useEffect, useId, useRef, useState, type ReactNode } from 'react';
import { Status } from './Status';
import type { Studio } from './studio';

/** The built-in browser needs a popup inside the document. Escape returns focus to the opener. */
export function Modal({ title, children, onClose, busy = false }: {
  title: string; children: ReactNode; onClose: () => void; busy?: boolean;
}) {
  const ref = useRef<HTMLDialogElement>(null);
  const titleId = useId();
  useEffect(() => {
    const dialog = ref.current;
    dialog?.showModal();
    return () => dialog?.close();
  }, []);
  return <dialog className="studio-dialog" ref={ref} aria-labelledby={titleId}
    onCancel={e => { e.preventDefault(); if (!busy) onClose(); }}>
    <div className="title">
      <h2 id={titleId}>{title}</h2>
      <button type="button" className="link push" disabled={busy} onClick={onClose}>Cancel</button>
    </div>
    {children}
  </dialog>;
}

export function Rows<T>({ label, items, onChange, blank, children, ordered = false }: {
  label: string; items: T[]; onChange: (items: T[]) => void; blank: () => T; ordered?: boolean;
  children: (item: T, set: (item: T) => void, index: number) => ReactNode;
}) {
  const move = (from: number, by: number) => {
    const next = [...items];
    next.splice(from + by, 0, ...next.splice(from, 1));
    onChange(next);
  };
  return <div className="editor-rows">
    {items.map((item, index) => {
      const row = `${label} ${index + 1}`;
      return <div key={index} className="editor-row">
        {children(item, value => onChange(items.map((old, i) => i === index ? value : old)), index)}
        <div className="row-tools">
          {ordered && <>
            <button type="button" aria-label={`Move ${row} up`} disabled={index === 0} onClick={() => move(index, -1)}>↑</button>
            <button type="button" aria-label={`Move ${row} down`} disabled={index === items.length - 1} onClick={() => move(index, 1)}>↓</button>
          </>}
          <button type="button" aria-label={`Remove ${row}`} title={`Remove ${label}`}
            onClick={() => onChange(items.filter((_, i) => i !== index))}>×</button>
        </div>
      </div>;
    })}
    <button className="btn" type="button" onClick={() => onChange([...items, blank()])}>Add {label}</button>
  </div>;
}

export function unique<T>(items: [string, T][], section: string): Record<string, T> {
  const names = items.map(([name]) => name);
  if (names.some(name => !name.trim())) throw Error(`Fill in the empty name in ${section} or remove that row.`);
  const duplicate = names.find((name, i) => names.indexOf(name) !== i);
  if (duplicate) throw Error(`“${duplicate}” occurs twice in ${section}.`);
  return Object.fromEntries(items);
}

export const object = (value: unknown): value is Record<string, unknown> =>
  !!value && typeof value === 'object' && !Array.isArray(value);

export function JsonEditor({ title, value, onImport, onClose, studio }: {
  title: string; value: object; onImport: (value: Record<string, unknown>) => void;
  onClose: () => void; studio: Studio;
}) {
  const [text, setText] = useState(() => JSON.stringify(value, null, 2));
  const [error, setError] = useState('');
  const [copied, setCopied] = useState(false);
  const load = () => {
    try {
      const data = JSON.parse(text);
      if (!object(data)) throw Error('Enter a JSON object.');
      onImport(data);
      onClose();
    } catch (e) { setError((e as Error).message); }
  };
  return <Modal title={title} onClose={onClose}>
    <p className="note">Copy this JSON or paste a config here. Import updates the form. Save the form to apply it in TouchDesigner.</p>
    <textarea className="field mono json-editor" aria-label={title} spellCheck={false} rows={16} value={text}
      onChange={e => { setText(e.target.value); setError(''); setCopied(false); }} />
    {error && <p className="error" role="alert">{error}</p>}
    <div className="actions">
      <button type="button" className="btn" onClick={() => setCopied(studio.send({ type: 'copy', text }))}>
        {copied ? 'Copied' : 'Copy JSON'}</button>
      <button type="button" className="btn main push" onClick={load}>Import into form</button>
    </div>
  </Modal>;
}

/** Follow a fresh snapshot until typing starts. A changed stamp then requires an explicit reload. */
export function useDraft<T extends { stamp: string }, D>(studio: Studio, live: T, convert: (data: T) => D) {
  const [draft, setDraft] = useState<{ base: T; value: D } | null>(null);
  const [request, setRequest] = useState('');
  const [error, setError] = useState('');
  const base = draft?.base ?? live;
  const stale = base.stamp !== live.stamp;
  const busy = !!request && studio.link === 'open';
  const reset = () => { setDraft(null); setError(''); };
  useEffect(() => {
    if (studio.link !== 'open') setRequest('');
    if (request && studio.answeredRequest === request) {
      if (studio.notice?.ok) reset();
      setRequest('');
    }
  }, [studio.link, studio.answeredRequest, request, studio.notice]);

  const rebase = (value: D, origin: T) => setDraft({ base: origin, value });
  const change = (value: D, origin = base) => { rebase(value, origin); setError(''); studio.clearNotice(); };
  const submit = (message: object) => {
    if (busy || stale || !draft) return;
    const id = `${Date.now()}-${base.stamp}`;
    if (studio.send({ ...message, stamp: base.stamp, request: id })) setRequest(id);
    else setError('Reconnect to TouchDesigner to save your changes.');
  };
  const actions = (label: string, save: () => void) => <div className="editor-actions">
    {stale && !busy && <p className="warning" role="alert">This data changed in TouchDesigner. Reload to see the new values. Your draft is still here.</p>}
    {error && <p className="error" role="alert">{error}</p>}
    <div className="bar">
      <button type="button" className="btn main" disabled={!draft || busy || stale || studio.link !== 'open'}
        onClick={() => { try { save(); } catch (e) { setError((e as Error).message); } }}>
        {busy ? 'Saving…' : label}</button>
      {draft && <button type="button" className="btn" disabled={busy}
        onClick={() => { reset(); studio.clearNotice(); }}>{stale ? 'Reload' : 'Discard changes'}</button>}
      <Status studio={studio} />
    </div>
  </div>;
  return { value: draft?.value ?? convert(base), base, change, rebase, reset, submit, actions, busy, dirty: !!draft, setError };
}
