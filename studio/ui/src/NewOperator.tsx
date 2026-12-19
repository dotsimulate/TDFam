import { useState } from 'react';
import { Cell } from './Cell';
import { Modal } from './Editors';
import { KEPT } from './OperatorPage';
import { Select } from './Select';
import { Status } from './Status';
import { Steps, neighbour, type Step } from './Steps';
import type { Candidate, Kept, Studio } from './studio';

const FIELDS = ['label', 'group', 'summary', 'words'] as const;

/** Why a type name cannot be used, or empty. TouchDesigner checks again when the operator is added. */
function typeProblem(name: string, taken: string[], family: string) {
  if (!name) return 'The type is the name the operator has in the family, like noise or audio_filter.';
  if (!/^[a-z][a-z0-9_]*$/.test(name) || /\d$/.test(name)) {
    return 'Use lowercase letters, numbers and _. Start with a letter and do not end with a number.';
  }
  return taken.includes(name) ? `${family} already has an operator ${name}.` : '';
}

/** Step by step from a COMP to a new operator of the family. Nothing is written before Add. */
export function NewOperator({ studio, candidate }: { studio: Studio; candidate: Candidate }) {
  const { snap, send, clearNotice } = studio;
  const adopted = candidate.adopted;
  const [step, setStep] = useState('name');
  const [name, setName] = useState(candidate.name);
  const [fields, setFields] = useState(candidate.fields);
  const [ships, setShips] = useState<'embedded' | 'file'>(candidate.folder && (!candidate.masters || adopted?.ships === 'file') ? 'file' : 'embedded');
  const [kept, setKept] = useState<Partial<Record<string, Kept>>>({});
  const [help, setHelp] = useState<Record<string, string>>({});

  const type = name.trim();
  const taken = snap!.operators.map(o => o.type.toLowerCase());
  const duplicate = taken.includes(type);
  const problem = typeProblem(type, taken, snap!.family);
  const review = studio.replacement;
  const source = { path: candidate.path, family: candidate.family, sourceId: candidate.sourceId, name: type,
    ...(candidate.origin && { origin: candidate.origin }) };
  const closeReview = () => studio.setReplacement(null);
  const choosable = candidate.parameters.filter(p => !p.fixed);
  const keptOf = (p: { name: string; kept: Kept | 'mixed' }) => kept[p.name] ?? p.kept;
  const helpOf = (p: { name: string; help: string }) => help[p.name] ?? p.help;
  const changedKept = choosable.filter(p => keptOf(p) !== p.kept);
  const changedHelp = candidate.parameters.filter(p => helpOf(p).trim() !== p.help);
  const reset = choosable.filter(p => keptOf(p) !== 'both');
  const missing = candidate.parameters.filter(p => !helpOf(p).trim());

  const steps: Step[] = [
    { id: 'comp', title: 'The COMP', answer: candidate.path },
    { id: 'name', title: 'Name', answer: type },
    { id: 'lives', title: 'Where it lives', skipped: !candidate.folder || !candidate.masters, locked: !!problem,
      answer: ships === 'file' ? candidate.folder : 'Embedded' },
    { id: 'kept', title: 'What survives an update', skipped: !choosable.length, locked: !!problem,
      answer: !choosable.length ? 'No parameters to choose for' : reset.length ? `${reset.length} not always kept` : 'Everything is kept' },
    { id: 'help', title: 'Help', skipped: !candidate.parameters.length, locked: !!problem,
      answer: !candidate.parameters.length ? 'No custom parameters' : missing.length ? `${missing.length} without help` : 'All written' },
    { id: 'add', title: candidate.origin ? 'Adopt' : 'Add', locked: !!problem },
  ];
  const next = neighbour(steps, step, 1);
  const back = neighbour(steps, step, -1);
  const go = (id: string) => { clearNotice(); setStep(id); window.scrollTo(0, 0); };
  const cancel = () => { clearNotice(); closeReview(); studio.setCandidate(null); };

  const add = () => {
    if (problem) return;
    const manifest: Record<string, unknown> = {};
    for (const field of FIELDS) {
      if (fields[field].trim() !== candidate.fields[field]) manifest[field] = fields[field].trim();
    }
    if (changedKept.length) manifest.kept = Object.fromEntries(changedKept.map(p => [p.name, keptOf(p)]));
    if (changedHelp.length) manifest.help = Object.fromEntries(changedHelp.map(p => [p.name, helpOf(p).trim()]));
    clearNotice();
    send({ type: 'add', ...source, ships, manifest });
  };

  const text = (field: typeof FIELDS[number], label: string, placeholder: string) => (
    <>
      <label className="name" htmlFor={`new-${field}`}>{label}</label>
      <input id={`new-${field}`} type="text" className="field" value={fields[field]} placeholder={placeholder}
        onChange={e => setFields({ ...fields, [field]: e.target.value })} />
    </>
  );

  return (
    <section className="flow">
      <div className="title">
        <h2>{candidate.origin ? 'Adopt into ' + snap!.family : 'New operator'}</h2>
        <span className="mono dim">{candidate.path}</span>
      </div>
      {candidate.origin && <p className="note">
        Studio will copy this operator from {candidate.origin.name}. The original and its placed copies stay unchanged.
        Check that {snap!.family} provides any callbacks used by the manifest.
      </p>}
      <Steps steps={steps} current={step} onOpen={go} />
      <form onSubmit={e => { e.preventDefault(); if (step === 'add') add(); else if (next && (step === 'comp' || !problem)) go(next); }}>
        {step === 'comp' && <>
          {!candidate.origin && <p>
            <span className="mono">{candidate.path}</span> becomes the master of the new operator. The values it has now
            become the starting values. It stays where it is, as the first placed copy.
          </p>}
          {adopted && <p>
            {candidate.origin ? <>Copy <span className="mono">{adopted.type}</span> from {candidate.origin.name}. </>
              : <>This copy’s type <span className="mono">{adopted.type}</span> is no longer in the family. </>}
            Its manifest is kept{adopted.kept.length ? `, with ${adopted.kept.join(' and ')}` : ''}.
            {!!adopted.dropped.length && <> Studio will leave out {adopted.dropped.join(' and ')}.</>}
          </p>}
          <p className="dim">
            To use another COMP, select it in the network editor.{' '}
            <button type="button" className="link" onClick={() => { clearNotice(); send({ type: 'candidate' }); }}>Use the selected COMP</button>
          </p>
        </>}

        {step === 'name' && <div className="form">
          <label className="name" htmlFor="new-type">Type</label>
          <div>
            <input id="new-type" type="text" className="field mono" value={name} autoFocus
              aria-invalid={!!problem} aria-describedby="new-type-note" onChange={e => { closeReview(); setName(e.target.value); }} />
            <div id="new-type-note" className={problem && type ? 'warning hint' : 'dim hint'}>
              {problem || 'How the family knows the operator. It cannot be changed later without breaking placed copies.'}
              {duplicate && <> Choose another type or review the existing master.</>}
            </div>
            {duplicate && <button className="btn review-overwrite" type="button" disabled={studio.link !== 'open'}
              onClick={() => { clearNotice(); send({ type: 'replacement', ...source }); }}>Review overwrite…</button>}
          </div>
          {text('label', 'Label', 'From the type')}
          <span className="name">Group</span>
          <Cell name="Group" className="field" derived value={fields.group} placeholder="None" suggestions={snap!.groups}
            answers={studio.answers} onSave={group => setFields(old => ({ ...old, group }))} />
          {text('summary', 'Summary', 'One sentence on what it does, shown in the menu')}
          {text('words', 'Search words', 'Other words people may search for, separated by commas')}
        </div>}

        {step === 'lives' && <div className="workflow">
          {([['embedded', 'Embedded in the family', `The master goes in ${candidate.masters} and ships with the family.`],
            ['file', `A file in ${candidate.folder}`, 'A .tox with a JSON beside it. It can be released on its own.']] as const).map(([value, title, note]) => (
            <label key={value} className={ships === value ? 'current' : undefined}>
              <input type="radio" name="ships" checked={ships === value} onChange={() => setShips(value)} />
              <span><strong>{title}</strong><span className="dim">{note}</span></span>
            </label>
          ))}
        </div>}

        {step === 'kept' && <>
          <p className="lead">
            When a placed operator is updated or made a stub, it keeps the values its user set. Choose the parameters
            that should take the value of the new version instead.
          </p>
          <table className="help">
            <thead><tr><th>Parameter</th><th>Style</th><th>Value of the user</th><th /></tr></thead>
            <tbody>
              {candidate.parameters.map(p => (
                <tr key={p.name}>
                  <td>{p.label}<div className="mono dim">{p.name}</div></td>
                  <td className="dim">{p.style}</td>
                  <td>{p.fixed ? <span className="dim">{p.fixed}</span> : (
                    <Select aria-label={`Keep ${p.name}`} value={keptOf(p)} className={keptOf(p) === 'both' ? 'dim' : ''}
                      placeholder={keptOf(p) === 'mixed' ? 'Differs per part' : undefined}
                      choices={Object.entries(KEPT).map(([value, label]) => ({ value, label }))}
                      onChange={value => setKept({ ...kept, [p.name]: value as Kept })} />
                  )}</td>
                  <td className="dim">{p.page}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </>}

        {step === 'help' && <>
          <p className="lead">
            The help of a parameter is its tooltip. Say what it does, its unit and what its ends mean. It can be
            written later on the page of the operator too.
          </p>
          <table className="help">
            <thead><tr><th>Parameter</th><th>Style</th><th className="wide">Help</th></tr></thead>
            <tbody>
              {candidate.parameters.map(p => (
                <tr key={p.name}>
                  <td>{p.label}<div className="mono dim">{p.name}</div></td>
                  <td className="dim">{p.style}</td>
                  <td>
                    <textarea className="field" rows={2} aria-label={`Help for ${p.name}`} value={helpOf(p)} placeholder="Missing"
                      onChange={e => setHelp({ ...help, [p.name]: e.target.value })} />
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </>}

        {step === 'add' && <>
          <p className="lead">Review the operator before adding it to {snap!.family}.</p>
          {!!adopted?.dropped.length && <p className="warning">Studio will leave out {adopted.dropped.join(' and ')}.</p>}
          <dl className="summary">
            <dt>Operator</dt>
            <dd><span className="mono">{type}</span>{fields.label.trim() && `, shown as ${fields.label.trim()}`}
              {fields.group.trim() && `, in the group ${fields.group.trim()}`}</dd>
            <dt>Lives</dt>
            <dd>{ships === 'file' ? <>as a .tox and a JSON in <span className="mono">{candidate.folder}</span></>
              : <>embedded in <span className="mono">{candidate.masters}</span></>}</dd>
            <dt>Summary</dt>
            <dd>{fields.summary.trim() || <span className="warning">Missing</span>}</dd>
            <dt>Search words</dt>
            <dd>{fields.words.trim() || <span className="warning">Missing</span>}</dd>
            {!!choosable.length && <>
              <dt>On an update</dt>
              <dd>{reset.length ? reset.map(p => `${p.name}: ${KEPT[keptOf(p) as Kept]?.toLowerCase() ?? 'differs per part'}`).join(', ')
                : 'every parameter keeps the value of the user'}</dd>
            </>}
            {!!candidate.parameters.length && <>
              <dt>Help</dt>
              <dd>{changedHelp.length ? `${changedHelp.length} written here` : 'unchanged'}
                {!!missing.length && <span className="warning">, {missing.length} of {candidate.parameters.length} still missing</span>}</dd>
            </>}
            <dt>This COMP</dt>
            <dd><span className="mono">{candidate.path}</span> {candidate.origin
              ? 'stays in ' + candidate.origin.name + ' unchanged' : 'stays as a placed copy and gets a FamManifest'}</dd>
          </dl>
        </>}

        <div className="bar foot">
          {back && <button type="button" className="btn" onClick={() => go(back)}>Back</button>}
          {step === 'add' ? <button className="btn main" disabled={!!problem}>{candidate.origin ? 'Adopt a copy' : 'Add operator'}</button>
            : <button className="btn main" disabled={!!problem && step !== 'comp'}>Next</button>}
          <button type="button" className="btn" onClick={cancel}>Cancel</button>
          <Status studio={studio} />
        </div>
      </form>
      {review && review.path === candidate.path && review.family === candidate.family && review.name === type &&
        <Modal title={`Overwrite the ${type} master?`} onClose={closeReview}>
          <dl className="summary">
            <dt>Incoming COMP</dt><dd className="mono">{candidate.path}</dd>
            <dt>Replace</dt><dd className="mono">{review.target}</dd>
          </dl>
          <p>Copy the incoming network, parameters and starting values into this {review.file ? 'file' : 'master'}.
            The destination keeps its manifest, including its type, shortcuts and retain rules.
            The fields for a new operator won’t be applied.</p>
          <p>The incoming COMP and existing placed copies stay unchanged. Restore the current version from Copies
            {review.file && <> or from <span className="mono">.tox.previous</span></>}.</p>
          {review.previous && <p className="warning">This replaces the older backup with the current master.</p>}
          {review.warning && <p className="warning">{review.warning}</p>}
          {review.outside && <p className="warning">{review.outside} outside the incoming COMP.</p>}
          <button type="button" className="btn danger" disabled={studio.link !== 'open'} onClick={() => {
            if (send({ type: 'overwrite', ...source, stamp: review.stamp })) closeReview();
          }}>Overwrite master</button>
        </Modal>}
    </section>
  );
}
