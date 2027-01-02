import { fixMessage, type Studio } from './studio';

/** The answer to the last edit. */
export function Status({ studio }: { studio: Studio }) {
  const { notice, send, clearNotice } = studio;
  const fix = notice?.fix;
  return (
    <span className={`status push ${notice?.ok === false ? 'error' : 'dim'}`} role="status">
      {notice?.text}
      {notice?.undo && <button className="link" onClick={() => send({ type: 'undo' })}>Undo</button>}
      {fix && <button className="btn" onClick={() => { clearNotice(); send(fixMessage(fix)); }}>{fix.label}</button>}
    </span>
  );
}
