import { useEffect, useState } from 'react';
import { CopyListing } from './CopyListing';
import { form } from './FamilySettings';
import { Status } from './Status';
import { FileLamp } from './FileLamp';
import { Steps, neighbour, type Step } from './Steps';
import { fixMessage, type Finding, type Plan, type ReleaseRecord, type Studio } from './studio';

const CHANGE = { first: 'First release', new: 'New', changed: 'Changed', same: 'No change', unknown: 'Not known' };
const size = (bytes: number) => bytes > 1e6 ? `${(bytes / 1e6).toFixed(1)} MB` : `${Math.ceil(bytes / 1e3)} kB`;
/** How a warning is named when it is accepted. The same as `described` in FamilyRelease.py. */
const named = (f: Finding) => f.where ? `${f.where}: ${f.text}` : f.text;

type Ask = (message: object, text?: string) => void;

export function Release({ studio }: { studio: Studio }) {
  const { release, plan, answers, send, link, clearNotice } = studio;
  const [busy, setBusy] = useState('');
  useEffect(() => setBusy(''), [plan, answers, link]);
  useEffect(() => { if (link === 'open') send({ type: 'release' }); }, [link, send, studio.snap?.path]);

  const ask: Ask = (message, text = '') => {
    clearNotice();
    if (text) setBusy(text);
    // TouchDesigner is busy until it is done, so give the page time to say so
    setTimeout(() => { if (!send(message)) setBusy(''); }, 60);
  };
  // Records are newest first. An older draft cannot be published over a newer release.
  const newest = release?.records[0];
  const pending = newest?.state === 'written' ? newest : undefined;

  return (
    <section>
      {release ? <>
        <div className="title">
          <h2>Release</h2>
          <button className="link mono" onClick={() => ask({ type: 'locate', path: release.package })}>{release.package}</button>
        </div>
        <p className="note release-what">
          A {studio.snap?.legacy ? 'TDFam' : 'TDXFam'} package. It ships as <span className="mono">{release.file}</span>
          {release.external && <> with <span className="mono">{release.external}/</span> in the receiving project folder</>}.
        </p>
      </> : <Status studio={studio} />}
      {release && <Flow key={`${studio.snap?.family}:${pending?.version}:${pending?.written}`} studio={studio} plan={plan} pending={pending}
        folder={release.folder} busy={busy} ask={ask} />}
      {!!release?.records.length && <Records records={release.records} pending={pending} busy={!!busy} ask={ask} />}
      {release && (
        <p className="note hooks">
          {release.hooks ? <>Your own steps are in <button className="link mono" onClick={() => ask({ type: 'locate', path: release.hooks })}>{release.hooks}</button>.</>
            : <>You can add your own checks, changes or an upload to the steps of a release.{' '}
              <button className="link" onClick={() => ask({ type: 'createhooks' })}>Create release hooks</button></>}
        </p>
      )}
      {release && studio.snap?.settings && <>
        <h3>On the website</h3>
        <p className="note">To list this family, or to update its page after a release, copy its listing and paste it into the form.
          Credit and links are under Settings → Website.</p>
        <CopyListing studio={studio} family={form(studio.snap.settings)} />
      </>}
    </section>
  );
}

interface FlowProps {
  studio: Studio;
  plan: Plan | null;
  /** the release that is written and not released yet */
  pending?: ReleaseRecord;
  folder: string;
  busy: string;
  ask: Ask;
}

/** A write or publication starts a new flow. Rechecking resets the form but keeps Check open. */
function Flow(props: FlowProps) {
  const [step, setStep] = useState(props.pending ? 'try' : 'check');
  return <ReleaseForm key={props.plan?.id ?? 0} {...props} step={step} setStep={setStep} />;
}

function ReleaseForm({ studio, plan, pending, folder, busy, ask, step, setStep }:
  FlowProps & { step: string; setStep: (id: string) => void }) {
  const [version, setVersion] = useState(plan?.suggested ?? '');
  const [versions, setVersions] = useState<Record<string, string>>({});
  const [accepted, setAccepted] = useState<Set<string>>(new Set());
  const [notes, setNotes] = useState('');

  const level = (name: Finding['level']) => plan?.findings.filter(f => f.level === name) ?? [];
  const errors = level('error'), warnings = level('warning'), fixed = level('fixed'), hints = level('note');
  const open = warnings.filter(f => !accepted.has(named(f))).length;
  const blocked = !plan || !!errors.length || !!open;
  const operators = plan?.operators ?? [];
  const same = operators.filter(o => o.change === 'same');
  const others = operators.filter(o => o.change !== 'same');
  const newVersions = Object.fromEntries(operators.filter(o => o.editable)
    .map(o => [o.type, (versions[o.type] ?? o.suggested).trim()] as const)
    .filter(([type, value]) => value !== operators.find(o => o.type === type)!.version));

  const steps: Step[] = [
    { id: 'check', title: 'Check', answer: errors.length ? `${errors.length} to fix` : open ? `${open} to look at`
      : warnings.length ? `${warnings.length} accepted` : 'Nothing in the way' },
    { id: 'plan', title: 'Plan', locked: blocked, answer: version.trim() },
    { id: 'write', title: 'Write', locked: blocked },
    { id: 'try', title: 'Try and publish', locked: !pending, answer: 'By hand' },
    { id: 'finish', title: 'Finish', locked: !pending },
  ];
  const go = (id: string) => { studio.clearNotice(); setStep(id); window.scrollTo(0, 0); };
  const next = neighbour(steps, step, 1);
  const back = neighbour(steps, step, -1);

  const toggle = (name: string) => setAccepted(old => {
    const changed = new Set(old);
    if (!changed.delete(name)) changed.add(name);
    return changed;
  });

  const table = (list: Plan['operators']) => (
    <table className="release">
      <thead><tr><th>Operator</th><th>{plan!.last ? `Since ${plan!.last}` : 'Change'}</th><th>Last version</th><th>New version</th></tr></thead>
      <tbody>{list.map(o => (
        <tr key={o.type}>
          <td className="mono">{o.type}</td>
          <td className={o.change === 'same' ? 'dim' : undefined}><FileLamp status={o.fileStatus} />{CHANGE[o.change]}</td>
          <td className="mono dim">{o.last || '–'}</td>
          <td>{o.editable ? (
            <input className="field mono" aria-label={`Version of ${o.type}`} value={versions[o.type] ?? o.suggested}
              onChange={e => setVersions(old => ({ ...old, [o.type]: e.target.value }))} />
          ) : <span className="mono" title="The version of a file is in its name">{o.version}{o.source === 'folder' && <span className="dim"> file</span>}</span>}</td>
        </tr>
      ))}</tbody>
    </table>
  );

  const text = (f: Finding) => <>{f.where && <span className="mono">{f.where} </span>}{f.text}
    {f.fix && <button className="btn fix" disabled={!!busy} onClick={e => { e.preventDefault(); ask(fixMessage(f.fix!)); }}>{f.fix.label}</button>}</>;

  const prepare = (
    <button className={`btn ${plan ? '' : 'main'}`} disabled={!!busy}
      onClick={() => ask({ type: 'prepare' }, 'Preparing')}>{plan ? 'Check again' : 'Check the family'}</button>
  );

  return (
    <div className="flow wide">
      <Steps steps={steps} current={step} onOpen={go} />

      {step === 'check' && <>
        {!plan && <>
          <p className="lead">
            Makes a clean copy of the family, compares it with the last release and checks it.
            TouchDesigner stands still while it works. Your project does not change and nothing is written yet.
          </p>
          {pending && <p className="dim">
            {pending.version} is written and not released yet.{' '}
            <button className="link" onClick={() => go('try')}>Go on with {pending.version}</button>
          </p>}
        </>}
        {!!errors.length && <>
          <h3 className="first">Fix these first</h3>
          <ul className="findings">{errors.map(f => <li key={named(f)} className="error">{text(f)}</li>)}</ul>
        </>}
        {!!warnings.length && <>
          <h3 className={errors.length ? undefined : 'first'}>Look at these <span className="dim">Check the ones that are fine. They are kept in the record.</span></h3>
          <ul className="findings">{warnings.map(f => (
            <li key={named(f)}><label>
              <input type="checkbox" checked={accepted.has(named(f))} onChange={() => toggle(named(f))} /> <span>{text(f)}</span>
            </label></li>
          ))}</ul>
        </>}
        {plan && !errors.length && !warnings.length && <p className="lead">Nothing stands in the way of a release.</p>}
        {!!fixed.length && (
          <details><summary>Put right in the copy <span className="dim">{fixed.length}, your project stays as it is</span></summary>
            <ul className="findings">{fixed.map(f => <li key={named(f)}>{text(f)}</li>)}</ul></details>
        )}
        {!!hints.length && <p className="note">{hints.map(f => f.text).join(' ')}</p>}
      </>}

      {step === 'plan' && plan && <>
        <h3 className="first">Operators {!plan.last && <span className="dim">There is no earlier release to compare with</span>}</h3>
        {others.length ? table(others) : <p className="dim">No operator was changed since {plan.last}.</p>}
        {!!same.length && <details><summary>No change <span className="dim">{same.length}</span></summary>{table(same)}</details>}
        <h3>Release</h3>
        <div className="form">
          <label className="name" htmlFor="version">Version</label>
          <input id="version" className="field mono short" value={version} onChange={e => setVersion(e.target.value)} />
          <label className="name" htmlFor="notes">Release notes</label>
          <textarea id="notes" className="field" rows={4} value={notes} placeholder="What changed for users. Kept in the record."
            onChange={e => setNotes(e.target.value)} />
        </div>
      </>}

      {step === 'write' && plan && <>
        <p className="lead">Studio reloads and checks the packed files before writing them.</p>
        <dl className="summary">
          <dt>Version</dt>
          <dd><span className="mono">{version.trim()}</span>{plan.last && <span className="dim">, after {plan.last}</span>}</dd>
          <dt>Files</dt>
          <dd><span className="mono">{folder}/{version.trim()}/{studio.release?.file}</span>
            {studio.release?.external && <> and <span className="mono">{studio.release.external}/</span></>}, plus the release record</dd>
          <dt>Operators</dt>
          <dd>{Object.keys(newVersions).length ? Object.entries(newVersions).map(([type, value]) => `${type} ${value}`).join(', ')
            : 'no operator gets a new version'}</dd>
          {!!warnings.length && <><dt>Accepted</dt><dd>{warnings.length} {warnings.length === 1 ? 'warning' : 'warnings'}, kept in the record</dd></>}
          <dt>Notes</dt>
          <dd>{notes.trim() || <span className="dim">None</span>}</dd>
          <dt>Opens in</dt>
          <dd>TouchDesigner {plan.build} and newer</dd>
        </dl>
        <p className="dim">The family in this project keeps its versions until the last step.</p>
      </>}

      {step === 'try' && pending && <>
        <p className="lead">
          <span className="mono">{pending.version}</span> is written.{' '}
          <button className="link" title={pending.folder} onClick={() => ask({ type: 'showrelease', version: pending.version })}>Show the files</button>
        </p>
        <p className="lead">These two are done by hand for now. The studio does not check them.</p>
        <ol className="byhand">
          <li><strong>Try the files.</strong> Open an empty project in a second TouchDesigner, drop the family in, place the
            operators, and update a project made with the last release. Your own project has your files and shortcuts
            loaded, so it cannot show what a new user gets.</li>
          <li><strong>Publish them</strong> where your users get the family.</li>
        </ol>
      </>}

      {step === 'finish' && pending && <>
        <p className="lead">
          Once <span className="mono">{pending.version}</span> is out, mark it as released. That writes the versions
          into the family of this project and makes this release the one the next is compared with.
        </p>
        <p className="dim">If the files turned out wrong, do not mark them. Fix the family and start again at Check.</p>
      </>}

      <div className="bar foot">
        {back && !steps.find(s => s.id === back)!.locked && <button className="btn" disabled={!!busy} onClick={() => go(back)}>Back</button>}
        {step === 'check' && prepare}
        {step === 'write' ? (
          <button className="btn main" disabled={!!busy || blocked} onClick={() => ask({
            type: 'write', version: version.trim(), notes: notes.trim(), accepted: [...accepted], versions: newVersions,
          }, 'Packing and checking')}>Write release files</button>
        ) : step === 'finish' && pending ? (
          <button className="btn main" disabled={!!busy} onClick={() => ask({ type: 'released', version: pending.version }, 'Saving')}>
            Mark {pending.version} as released</button>
        ) : (plan || step !== 'check') && next && (
          <button className="btn main" disabled={!!busy || steps.find(s => s.id === next)!.locked} onClick={() => go(next)}>Next</button>
        )}
        {busy ? <span className="dim push" role="status">{busy}…</span> : <Status studio={studio} />}
        {step === 'check' && plan && blocked && !busy && <span className="dim">
          {errors.length ? 'Not possible before the errors are fixed.' : `${open} to look at first.`}
        </span>}
      </div>
    </div>
  );
}

function Records({ records, pending, busy, ask }: { records: ReleaseRecord[]; pending?: ReleaseRecord; busy: boolean; ask: Ask }) {
  const last = records.findIndex(r => r.state === 'released');
  return (
    <>
      <h3>Releases</h3>
      <table className="release records">
        <thead><tr><th>Version</th><th>Written</th><th>Files</th><th>State</th></tr></thead>
        <tbody>{records.map((r, index) => (
          <tr key={r.version}>
            <td className="mono">{r.version}</td>
            <td>{r.written.replace('T', ' ').slice(0, 16)}<div className="dim">TouchDesigner {r.build}</div></td>
            <td>
              <button className="link" title={r.folder} onClick={() => ask({ type: 'showrelease', version: r.version })}>
                {r.files.length === 1 ? r.files[0].name : `${r.files.length} files`}</button>
              <div className="dim">{size(r.files.reduce((sum, f) => sum + f.bytes, 0))}</div>
            </td>
            <td>{r.state === 'released' ? 'Released' : last >= 0 && index > last ? 'Superseded'
              : r === pending ? <>Written<div className="dim">Not released yet, see the steps above.</div></> : <>
              Written
              <div><button className="link" disabled={busy} onClick={() => ask({ type: 'released', version: r.version }, 'Saving')}>Mark as released</button></div>
            </>}</td>
          </tr>
        ))}</tbody>
      </table>
    </>
  );
}
