import { useEffect, useState } from 'react';
import { Status } from './Status';
import { Steps, neighbour, type Step } from './Steps';
import type { Studio } from './studio';

const COLORS = ['#e5484d', '#f76b15', '#ffc53d', '#46a758', '#12a594', '#3e63dd', '#8e4ec6', '#d6409f', '#8b8d98'];
const size = (bytes: number) => `${Math.ceil(bytes / 1e3)} kB`;
const rgb = (hex: string) => [1, 3, 5].map(i => parseInt(hex.slice(i, i + 2), 16) / 255);

/** Why a family name cannot be used, or empty. TouchDesigner checks again before it makes the family. */
function nameProblem(name: string, taken: string[]) {
  if (!name) return 'The name on the tab of the family in the OP Create dialog, like WAVE.';
  if (!/^[A-Za-z][A-Za-z0-9_]*$/.test(name)) return 'Use letters, numbers and _, starting with a letter.';
  return taken.includes(name) ? `This project already has a family ${name}.` : '';
}

/** Step by step from the release of TDXFam_create on GitHub to a new family in the project. */
export function NewFamily({ studio, onClose }: { studio: Studio; onClose?: () => void }) {
  const { snap, source, familyPlan, send, clearNotice, link } = studio;
  const [step, setStep] = useState('get');
  const [picked, setPicked] = useState<string | null>(null);
  const [name, setName] = useState('');
  const [version, setVersion] = useState('0.1.0');
  const [color, setColor] = useState('');
  const [operators, setOperators] = useState<'embedded' | 'folder'>('embedded');
  const [folder, setFolder] = useState<string | null>(null);
  const [making, setMaking] = useState(false);

  useEffect(() => { if (link === 'open') send({ type: 'source' }); }, [link, send]);
  // Whatever TouchDesigner answers, it is not busy making the family any more
  useEffect(() => setMaking(false), [studio.answers]);

  const release = source?.release;
  // What a family can be made from: the downloaded releases, newest first, and a file chosen by hand
  const files = source ? [...Object.keys(source.downloaded).sort().reverse(), ...(source.chosen ? [source.chosen] : [])] : [];
  const fallback = source?.chosen || (release && source!.downloaded[release.version] ? release.version : files[0]) || '';
  const from = picked && files.includes(picked) ? picked : fallback;
  const downloading = !!release && !!source?.downloading.includes(release.version);

  const family = name.trim();
  const problem = nameProblem(family, snap!.families);
  const where = operators === 'folder' ? (folder ?? `operators/${family.toLowerCase()}`).trim() : '';
  const answers = { name: family, source: from, version: version.trim(), color: color ? rgb(color) : null, operators, folder: where };
  const planned = familyPlan && familyPlan.name === family && familyPlan.tox && familyPlan.operators === operators
    && familyPlan.folder === where ? familyPlan : null;

  const steps: Step[] = [
    { id: 'get', title: 'Get TDXFam_create', answer: from && (source?.downloaded[from] ? from : 'A file of your own') },
    { id: 'name', title: 'Name', locked: !from, answer: family },
    { id: 'make', title: 'Make the family', locked: !from || !!problem },
  ];
  const next = neighbour(steps, step, 1);
  const back = neighbour(steps, step, -1);
  const go = (id: string) => {
    clearNotice();
    setStep(id);
    if (id === 'make') send({ type: 'newfamily', dry: true, ...answers });
    window.scrollTo(0, 0);
  };
  const ask = (message: object) => { clearNotice(); send(message); };

  return (
    <section className="flow">
      <div className="title">
        <h2>New family</h2>
        {onClose && <button className="link" onClick={onClose}>Back to {snap!.family}</button>}
      </div>
      <Steps steps={steps} current={step} onOpen={go} />
      <form onSubmit={e => { e.preventDefault(); if (step !== 'make' && next && !steps.find(s => s.id === next)!.locked) go(next); }}>
        {step === 'get' && <>
          <p className="lead">
            A family starts as a copy of TDXFam_create. The studio gets its newest release from GitHub and keeps it on
            this computer. Nothing is loaded into your project in this step.
          </p>
          {!source || source.known === 'asking' || source.known === 'no' ? <p className="dim" role="status">Asking GitHub…</p>
            : source.known === 'failed' ? <p>
              <span className="warning">{source.problem}</span>{' '}
              <button type="button" className="btn fix" onClick={() => ask({ type: 'source', ask: true })}>Ask again</button>
            </p>
            : release && <>
              <dl className="summary">
                <dt>Newest release</dt>
                <dd><span className="mono">{release.version}</span> of <span className="mono">{source.repository}</span>
                  {release.published && <span className="dim">, published {release.published.slice(0, 10)}</span>}</dd>
                <dt>File</dt>
                <dd><span className="mono">{source.fileName}</span><span className="dim">, {size(release.bytes)}</span></dd>
                <dt>On this computer</dt>
                <dd>{source.downloaded[release.version] ? <span className="mono">{source.downloaded[release.version]}</span>
                  : downloading ? <span className="dim" role="status">Downloading…</span> : <>
                    <button type="button" className="btn main" onClick={() => ask({ type: 'download' })}>Download {release.version}</button>
                    <div className="dim hint">Goes to <span className="mono">{source.folder}</span>. A .tox runs code when it is loaded, so
                      download only from a repository you trust.</div>
                  </>}
                  {source.problem && <div className="warning hint">{source.problem}</div>}</dd>
              </dl>
              {release.notes && <details><summary>What is new in {release.version}</summary><pre className="notes">{release.notes}</pre></details>}
            </>}
          {files.length > 1 && <>
            <h3>Make the family from</h3>
            <div className="workflow">
              {files.map(file => (
                <label key={file} className={from === file ? 'current' : undefined}>
                  <input type="radio" name="from" checked={from === file} onChange={() => setPicked(file)} />
                  <span><strong className="mono">{source!.downloaded[file] ? file : 'Your file'}</strong>
                    <span className="dim mono">{source!.downloaded[file] ?? file}</span></span>
                </label>
              ))}
            </div>
          </>}
          {files.length === 1 && source?.chosen && <p>Using <span className="mono">{source.chosen}</span>.</p>}
          <p className="dim">
            Without a network, or to use another version:{' '}
            <button type="button" className="link" onClick={() => ask({ type: 'choosefile' })}>Choose a TDXFam_create .tox</button>.
            The file dialog opens in TouchDesigner.
          </p>
        </>}

        {step === 'name' && <div className="form">
          <label className="name" htmlFor="family-name">Name</label>
          <div>
            <input id="family-name" type="text" className="field" value={name} autoFocus aria-invalid={!!problem}
              aria-describedby="family-name-note" onChange={e => setName(e.target.value)} />
            <div id="family-name-note" className={problem && family ? 'warning hint' : 'dim hint'}>
              {problem || 'Shown on the tab of the family in the OP Create dialog.'}
            </div>
          </div>
          <label className="name" htmlFor="family-version">Version</label>
          <input id="family-version" type="text" className="field mono short" value={version} onChange={e => setVersion(e.target.value)} />
          <span className="name">Color</span>
          <div className="swatches" role="radiogroup" aria-label="Color">
            <button type="button" role="radio" aria-checked={!color} className="swatch none" title="The color the file comes with"
              onClick={() => setColor('')}>As it comes</button>
            {COLORS.map(hex => (
              <button key={hex} type="button" role="radio" aria-checked={color === hex} aria-label={hex} title={hex}
                className="swatch" style={{ background: hex }} onClick={() => setColor(hex)} />
            ))}
          </div>
          <span className="name">Operators</span>
          <div className="workflow">
            {([['embedded', 'Embedded in the family', 'A COMP beside the family holds the masters. Users get one .tox.'],
              ['folder', 'Files in a folder', 'Every operator is a .tox with a JSON beside it, in a folder of the project.']] as const).map(([value, title, note]) => (
              <label key={value} className={operators === value ? 'current' : undefined}>
                <input type="radio" name="operators" checked={operators === value} onChange={() => setOperators(value)} />
                <span><strong>{title}</strong><span className="dim">{note}</span></span>
              </label>
            ))}
            {operators === 'folder' && <p>
              <input type="text" className="field mono" aria-label="Operator folder" value={folder ?? `operators/${family.toLowerCase()}`}
                onChange={e => setFolder(e.target.value)} />
            </p>}
          </div>
        </div>}

        {step === 'make' && <>
          <p className="lead">Nothing was changed so far. Make the family does this:</p>
          <dl className="summary">
            <dt>Loads</dt>
            <dd><span className="mono">{planned?.tox ?? from}</span></dd>
            <dt>Into</dt>
            <dd>{planned ? <><span className="mono">{planned.network}</span>, as <span className="mono">{planned.comp}</span></>
              : <span className="dim">Checking…</span>}
              <div className="dim hint">The network that is open in TouchDesigner.{' '}
                <button type="button" className="link" onClick={() => go('make')}>Look again</button></div></dd>
            <dt>Family</dt>
            <dd>{family}, version <span className="mono">{version.trim() || '0.1.0'}</span>
              {color && <>, <span className="swatch small" style={{ background: color }} /> on its tab</>}</dd>
            <dt>Operators</dt>
            <dd>{operators === 'folder' ? <>.tox files in <span className="mono">{where}</span>, which is made if it is not there</>
              : 'a COMP for the masters beside the family'}</dd>
            <dt>Then</dt>
            <dd>makes a callbacks DAT beside it, installs the family and opens it here</dd>
          </dl>
        </>}

        <div className="bar foot">
          {back && <button type="button" className="btn" onClick={() => go(back)}>Back</button>}
          {step === 'make' ? (
            <button type="button" className="btn main" disabled={!planned || making} onClick={() => {
              clearNotice();
              setMaking(true);
              send({ type: 'newfamily', ...answers });
            }}>Make the family</button>
          ) : <button className="btn main" disabled={!next || steps.find(s => s.id === next)!.locked}>Next</button>}
          {making ? <span className="dim push" role="status">Loading TDXFam_create…</span> : <Status studio={studio} />}
        </div>
      </form>
    </section>
  );
}
