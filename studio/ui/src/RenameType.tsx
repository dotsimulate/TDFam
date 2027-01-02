import { useEffect, useRef, useState } from 'react';
import { Modal } from './Editors';
import { usesType, type Layout } from './opCreate';
import type { Operator, RenamePlan, Studio } from './studio';
import { typeProblem } from './typeName';

interface Props {
  studio: Studio;
  operator: Operator;
  draft?: Layout;
  onClose: () => void;
}

let serial = 0;

/** Review first. A confirmation always names the same family, row, type and review stamp. */
export function RenameType({ studio, operator, draft, onClose }: Props) {
  const { snap, send, link, renamePlan, answeredRequest, notice } = studio;
  const [name, setName] = useState(operator.type);
  const [request, setRequest] = useState('');
  const [error, setError] = useState('');
  const input = useRef<HTMLInputElement>(null);
  const back = useRef<HTMLButtonElement>(null);
  const to = name.trim();
  const from = operator.type;
  const taken = snap!.operators.map(op => op.type.toLowerCase());
  const problem = to === from ? '' : typeProblem(to, taken, snap!.family) ||
    (draft && usesType(draft, to) ? 'This type is already in your group or compatibility draft.' : '');
  const review = request && renamePlan?.request === request && renamePlan.path === snap!.path &&
    renamePlan.id === operator.id && renamePlan.from === from && renamePlan.to === to ? renamePlan : null;
  const connected = link === 'open';
  const busy = !!request && !review && connected && request !== answeredRequest;
  const [confirming, setConfirming] = useState(false);

  useEffect(() => {
    if (review) back.current?.focus();
    else if (!busy) { input.current?.focus(); input.current?.select(); }
  }, [review, busy]);
  useEffect(() => {
    if (!request) return;
    if (!connected) { setRequest(''); setConfirming(false); return; }
    if (answeredRequest === request) {
      if (notice?.ok) onClose();
      else {
        setError(notice?.text || 'Review the rename again.');
        setConfirming(false);
        setRequest('');
      }
    }
  }, [answeredRequest, request, connected, notice]);

  function submit() {
    if (busy || !connected || problem || !to || to === from) return;
    const id = 'rename-' + Date.now() + '-' + ++serial;
    const sent = send({ type: 'rename', request: id, path: snap!.path, id: operator.id, from, to,
      ...(review && { confirmed: true, stamp: review.stamp }) });
    if (!sent) { setError('Reconnect to TouchDesigner and review the rename again.'); return; }
    setConfirming(!!review);
    setError('');
    setRequest(id);
  }

  return <Modal title={review || confirming ? 'Review type rename' : 'Rename operator type'} onClose={onClose} busy={busy}>
    <div className="rename-type">
      <div className="rename-pair">
        <span className="dim">{snap!.family}</span>
        <strong className="mono">{from}</strong>
        {(review || confirming) && <><span aria-hidden>→</span><strong className="mono">{to}</strong></>}
      </div>
      {review ? <Impact plan={review} /> : confirming ? <p role="status">Renaming operator…</p> :
        <form onSubmit={event => { event.preventDefault(); submit(); }}>
          <label>New type
            <input ref={input} className="field mono" autoComplete="off" spellCheck={false} autoCapitalize="none"
              disabled={busy} value={name} onChange={event => { setName(event.target.value); setError(''); }}
              aria-invalid={!!problem} />
          </label>
          {problem ? <p className="warning" role="alert">{problem}</p> :
            <p className="note">This ID is used to create and update operators. To change only the display text, edit Label in Details.</p>}
          <div className="actions">
            <button type="submit" className="btn main push" disabled={busy || !connected || !to || to === from || !!problem}>
              {busy ? 'Checking references…' : 'Review rename'}
            </button>
          </div>
        </form>}
      {!connected && <p className="warning" role="alert">Reconnect to TouchDesigner to review this rename.</p>}
      {error && <p className="error" role="alert">{error}</p>}
      {review && draft && <p className="note">Your unsaved groups and rules will follow this rename. Other family edits will stay in your draft.</p>}
      {review && <div className="actions">
        <button ref={back} type="button" className="btn" onClick={() => setRequest('')}>Back</button>
        <button type="button" className="btn main push" disabled={!connected || !!problem} onClick={submit}>Rename type</button>
      </div>}
    </div>
  </Modal>;
}

function Impact({ plan }: { plan: RenamePlan }) {
  const { masters, copies, stubs, files, repack, groups, rules, shortcuts } = plan;
  const counts = [[groups, 'group entry', 'group entries'], [rules, 'compatibility rule', 'compatibility rules'],
    [shortcuts, 'shortcut', 'shortcuts']] as const;
  const references = counts.filter(([n]) => n).map(([n, one, many]) => n + ' ' + (n === 1 ? one : many));
  return <>
    <div className="rename-impact">
      {masters.map(({ path, name }) => <div key={path}>Master <span className="mono">{path}</span>
        {path.split('/').pop() !== name && <> → <span className="mono">{name}</span></>}
      </div>)}
      {plan.previous && <div>Previous master kept for Restore</div>}
      {!!references.length && <div>{references.join(' · ')}</div>}
      {!!files.length && <details open={files.length <= 4 && !matchMedia('(max-width: 520px), (max-height: 640px)').matches}>
        <summary>{files.length === 1 ? '1 file' : files.length + ' files'}</summary>
        {files.map(({ path, target }) => <div key={path} className="mono">
          {path}{path !== target && <> → {target.split('/').pop()}</>}{repack.includes(path) && ' (repack)'}
        </div>)}
      </details>}
      {(copies.length > 0 || stubs.length > 0) && <details>
        <summary>{[copies.length > 0 && (copies.length === 1 ? '1 placed copy' : copies.length + ' placed copies'),
          stubs.length > 0 && (stubs.length === 1 ? '1 stub' : stubs.length + ' stubs')].filter(Boolean).join(' · ')}</summary>
        {[...copies, ...stubs].map(path => <div className="mono" key={path}>{path}{stubs.includes(path) && ' (stub)'}</div>)}
      </details>}
    </div>
    <p className="note">Placed node names and custom labels stay the same.</p>
    {!!repack.length && <p className="warning">This build will repack {repack.length === 1 ? 'one file' : repack.length + ' files'}. Older versions of TouchDesigner may be unable to open {repack.length === 1 ? 'it' : 'them'}.</p>}
    <p className="warning">Update scripts and other projects that use <strong className="mono">{plan.from}</strong>.
      Past releases keep that ID. Studio compares <strong className="mono">{plan.to}</strong> as a separate type.</p>
  </>;
}
