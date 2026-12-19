import { useState } from 'react';
import { Modal } from './Editors';
import type { CallbackKind, CallbackTarget, Studio } from './studio';

/** Both menu items and operator shortcuts dispatch to the selected family's Callback DAT. */
export function CallbackHeading({ studio, title }: { studio: Studio; title: string }) {
  const { snap, send, link } = studio;
  const callbacks = snap?.callbacks;
  if (!callbacks) return <h3>{title}</h3>;
  const disabled = link !== 'open';
  return <><div className="callback-heading">
    <h3>{title}</h3>
    {'problem' in callbacks ? <>
      <span className="note">{callbacks.problem}</span>
      <button type="button" className="btn push" disabled={disabled}
        onClick={() => send({ type: 'locate', path: snap.path })}>Show family</button>
    </> : <>
      <button type="button" className="link mono dim callback-path" disabled={disabled}
        title={'Show ' + callbacks.path + ' in TouchDesigner'}
        onClick={() => send({ type: 'locate', path: callbacks.path })}>{callbacks.path}</button>
      <button type="button" className="btn push" disabled={disabled}
        title={'Open ' + callbacks.path + ' in the text editor configured in TouchDesigner'}
        onClick={() => {
          studio.clearNotice();
          send({ type: 'editcallbacks', path: snap.path, target: callbacks.target });
        }}>Edit callbacks</button>
    </>}
  </div>
    {'issue' in callbacks && callbacks.issue && <p className="warning">{callbacks.issue}</p>}
  </>;
}

interface FieldProps {
  studio: Studio;
  kind: CallbackKind;
  label: string;
  value: string;
  onChange: (value: string) => void;
}

function CallbackPreview({ source }: { source: string }) {
  const lines = source.split('\n');
  return <pre className="callback-preview">{lines.map((line, i) =>
    <span key={i} className={line.trimStart().startsWith('#') ? 'comment' : undefined}>
      {line}{i < lines.length - 1 && '\n'}
    </span>)}</pre>;
}

/** Editing a name changes only the draft. Adding Python is a separate, reviewed action. */
export function CallbackField({ studio, kind, label, value, onChange }: FieldProps) {
  const [review, setReview] = useState<{ dat: CallbackTarget; name: string; path: string; kind: CallbackKind } | null>(null);
  const { snap, send, link } = studio;
  const dat = snap?.callbacks && 'target' in snap.callbacks ? snap.callbacks : null;
  const valid = typeof value === 'string' && /^on[\p{ID_Continue}]+$/u.test(value) && value.normalize('NFKC') === value;
  const missing = valid && dat?.stamp && !dat.issue && !dat.names.includes(value);
  const stale = review && (review.dat.stamp !== dat?.stamp || review.path !== snap?.path ||
    value !== review.name || kind !== review.kind);
  const template = review?.dat.templates?.[review.kind];
  const example = kind === 'menu' ? 'onAction' : 'onRender';
  return <div className="callback-field">
    <input className="field mono" aria-label={label} value={value} placeholder={example} autoComplete="off" spellCheck={false}
      onChange={e => onChange(e.target.value)} />
    {!!value && !valid && <span className="warning" title="Use a Python function name starting with on, without parentheses.">
      e.g. {example}</span>}
    {missing && <button className="link" type="button" disabled={link !== 'open'}
      aria-label={(dat.manual ? 'Copy definition for ' : 'Add definition for ') + value}
      onClick={() => setReview({ dat, name: value, path: snap!.path, kind })}>
      {dat.manual ? 'Copy definition…' : 'Add definition…'}</button>}
    {review && <Modal title={review.dat.manual ? 'Copy callback definition?' : 'Add callback definition?'}
      onClose={() => setReview(null)}>
      <p>{review.dat.manual ? 'This DAT is linked to a file or open in an editor. Copy the function and paste it into ' :
        'Append this function to '}<span className="mono">{review.dat.path}</span>{review.dat.manual ? '.' : ' and open it for editing.'}</p>
      <CallbackPreview source={template?.replace('{name}', review.name) ?? `def ${review.name}(info):\n    pass`} />
      {!template && <p className="note">{kind === 'menu'
        ? <>Use <code>info['item']</code> for the clicked label and <code>info['opType']</code> for the operator type.</>
        : <>Use <code>info['op']</code> for the selected operator and <code>info['shortcut']</code> for the keys.</>}</p>}
      <p className="note">Save the {kind === 'menu' ? 'family settings' : 'manifest'} separately to apply the assignment.</p>
      {stale && <p role="alert" className="warning">The callbacks changed. Close this preview and check the new target.</p>}
      <button className="btn main" type="button" disabled={!!stale || link !== 'open'} onClick={() => {
        studio.clearNotice();
        if (send({ type: 'definecallback', path: review.path, target: review.dat.target,
          name: review.name, stamp: review.dat.stamp, copy: review.dat.manual,
          ...(template && { kind: review.kind }) })) setReview(null);
      }}>{review.dat.manual ? 'Copy and edit' : 'Add and edit'}</button>
    </Modal>}
  </div>;
}
