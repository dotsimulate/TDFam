import { Status } from './Status';
import { TemplateChoice, useReview, useTemplate } from './TemplateStep';
import type { Studio } from './studio';

/** The family remains editable on its existing runtime until the author confirms this upgrade. */
export function Migrate({ studio, path, onClose }: { studio: Studio; path: string; onClose: () => void }) {
  const template = useTemplate(studio);
  const review = useReview(studio, studio.migrationPlan, { type: 'migrate', path, source: template.from });
  const planned = review.checked;
  const name = studio.snap!.choices.find(f => f.path === path)?.name ?? path;
  return (
    <section className="flow">
      <div className="title">
        <h2>Migrate {name} to TDXFam</h2>
        <button type="button" className="link" disabled={review.busy} onClick={onClose}>Cancel</button>
      </div>
      {planned ? <>
        <dl className="summary">
          <dt>Replace</dt><dd><span className="mono">{planned.path}</span> · TDFam {planned.from}</dd>
          <dt>With</dt><dd className="mono">{planned.tox}</dd>
          <dt>Backup</dt><dd className="mono">{planned.backup}</dd>
          <dt>Package</dt><dd className="mono">{planned.package}</dd>
          <dt>Operators</dt><dd>
            {planned.operators && <div className="mono">{planned.operators}</div>}
            {planned.folder && <div>Files in <span className="mono">{planned.folder}</span></div>}
            {!planned.folder && !planned.operators && 'No source configured'}
          </dd>
          <dt>Callbacks</dt><dd className="mono">{planned.callbacks || 'None'}</dd>
          <dt>After migration</dt><dd>{planned.name} {planned.version} {planned.installed ? 'stays installed' : 'stays uninstalled'}.</dd>
        </dl>
        {planned.notes.map(note => <p key={note} className="note">{note}</p>)}
        <details className="template">
          <summary>What Studio will copy</summary>
          <dl className="summary">
            <dt>Parameters</dt><dd>{planned.parameters.join(', ')}</dd>
            {Object.entries(planned.references).map(([name, target]) => (
              <div className="reference" key={name}><dt>{name}</dt><dd className="mono">{target}</dd></div>
            ))}
            {!!planned.tables.length && <><dt>DATs</dt><dd>{planned.tables.join(', ')}</dd></>}
            {!!planned.inside.length && <><dt>Other operators</dt><dd>{planned.inside.join(', ')}</dd></>}
          </dl>
        </details>
      </> : <>
        <p className="lead">You can edit and release <span className="mono">{path}</span> on TDFam.
          Migration replaces the family COMP in place and keeps a backup of the original.
          Review the replacement before changing the project.</p>
        <TemplateChoice studio={studio} template={template} />
      </>}
      <div className="bar foot">
        {planned ? <>
          <button type="button" className="btn" disabled={review.busy} onClick={review.back}>Back</button>
          <button type="button" className="btn main" disabled={review.busy} onClick={review.confirm}>Back up and migrate {planned.name}</button>
        </> : <button type="button" className="btn main" disabled={!template.from || review.busy || studio.link !== 'open'}
          onClick={review.review}>Review migration</button>}
        {review.busy ? <span className="dim push" role="status">{planned ? 'Migrating the family…' : 'Checking the replacement…'}</span>
          : <Status studio={studio} />}
      </div>
    </section>
  );
}
