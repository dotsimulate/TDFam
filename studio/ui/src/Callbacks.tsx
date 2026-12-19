import type { Studio } from './studio';

/** Both menu items and operator shortcuts dispatch to the selected family's Callback DAT. */
export function CallbackHeading({ studio, title }: { studio: Studio; title: string }) {
  const { snap, send, link } = studio;
  const callbacks = snap?.callbacks;
  if (!callbacks) return <h3>{title}</h3>;
  const disabled = link !== 'open';
  return <div className="callback-heading">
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
  </div>;
}
