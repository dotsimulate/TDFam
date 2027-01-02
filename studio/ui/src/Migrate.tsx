import { useState } from 'react';
import { Modal } from './Editors';
import { Status } from './Status';
import { TemplateChoice, useReview, useTemplate } from './TemplateStep';
import type { Studio } from './studio';

/** The family remains editable on its existing runtime until the author confirms this upgrade. */
export function Migrate({ studio, path, onClose }: { studio: Studio; path: string; onClose: () => void }) {
  const template = useTemplate(studio);
  const { wrapProblem, package: currentPackage } = studio.snap!;
  const [packageWanted, setPackageWanted] = useState(true);
  const wrap = !wrapProblem && currentPackage === path && packageWanted;
  const review = useReview(studio, studio.migrationPlan, { type: 'migrate', path, source: template.from, wrap });
  const planned = review.checked;
  const name = studio.snap!.choices.find(f => f.path === path)?.name ?? path;
  return (
    <Modal title={'Migrate ' + name + ' to TDXFam'} onClose={onClose} busy={review.busy}>
      <section className="flow">
      {planned ? <>
        <dl className="summary">
          <dt>Replace</dt><dd><span className="mono">{planned.path}</span> · TDFam {planned.from}</dd>
          <dt>With</dt><dd className="mono">{planned.tox}</dd>
          <dt>Backup</dt><dd className="mono">{planned.backup}</dd>
          <dt>{planned.wrap ? 'New package' : 'Package'}</dt><dd className="mono">{planned.package}</dd>
          <dt>Family path</dt><dd className="mono">{planned.destination}</dd>
          <dt>Family data</dt><dd>{planned.info ? <span className="mono">{planned.info}</span> : 'Inside the family'}</dd>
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
        <p className="lead">Migration backs up <span className="mono">{path}</span> before replacing its runtime.
          You can review the new paths and the backup location before making any changes.</p>
        {currentPackage !== path ? <p>Keep the current package <span className="mono">{currentPackage}</span>.</p>
          : wrapProblem ? <p className="warning">{wrapProblem}</p>
          : <div className="workflow">
            <label className={wrap ? 'current' : undefined}>
              <input type="checkbox" checked={wrap} disabled={review.busy} onChange={e => setPackageWanted(e.target.checked)} />
              <span>
                <strong>Create a Package COMP <span className="dim">· Recommended</span></strong>
                <span className="dim">Put this family and its new TDXFam_Info beside each other inside a parent COMP.
                  The family moves one level deeper. Clear this option to keep its current path and internal data.</span>
              </span>
            </label>
          </div>}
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
    </Modal>
  );
}
