import { useEffect, useState, type CSSProperties } from 'react';
import { applyAccent } from './color';
import { Status } from './Status';
import { TemplateChoice, useReview, useTemplate } from './TemplateStep';
import type { RGB, Studio } from './studio';

export const COLORS = ['#e5484d', '#f76b15', '#ffc53d', '#46a758', '#12a594', '#3e63dd', '#8e4ec6', '#d6409f', '#8b8d98'];
export const rgb = (hex: string) => [1, 3, 5].map(i => parseInt(hex.slice(i, i + 2), 16) / 255) as RGB;

/** Tabs either side of the new one, as TouchDesigner draws them when another tab is current */
const NEIGHBOURS = [['DAT', '#6b4a63'], ['Custom', '#2a4b3f']];
/** The preview's color while the template keeps its own */
const TEMPLATE_GREY = '#606167';

/** The new family as it will look: its tab in OP Create and its package in the network. */
function Preview({ name, color, version, where, operators, comp }: {
  name: string; color: string; version: string; where: string; operators: 'embedded' | 'folder'; comp: string;
}) {
  const tab = name || 'NAME';
  return (
    <aside className="new-preview" aria-label="Preview" style={{ '--key': color || TEMPLATE_GREY } as CSSProperties}>
      <p className="list-label">Your tab in OP Create</p>
      <div className="mini-tabs" aria-hidden>
        <span style={{ '--key': NEIGHBOURS[0][1] } as CSSProperties}>{NEIGHBOURS[0][0]}</span>
        <span className="is-yours">{tab}</span>
        <span style={{ '--key': NEIGHBOURS[1][1] } as CSSProperties}>{NEIGHBOURS[1][0]}</span>
      </div>
      {!color && <p className="hint">The template's color until you pick one.</p>}
      <p className="list-label">Your package in the network</p>
      <div className="node" aria-hidden>
        <span className="node-top" />
        <span className="node-body">
          <span className="node-flags"><i /><i /><i /><i /></span>
          <span className="node-view"><span className="node-letters">{tab}</span></span>
          <span className="node-outs"><i /></span>
        </span>
        <span className="node-bar"><span className="node-name">{comp || 'package'}</span><span className="node-plus" /></span>
      </div>
      <p className="preview-line"><strong>{name || 'Your family'}</strong> <span className="mono dim">{version || '0.1.0'}</span></p>
      <p className="dim preview-hint">{operators === 'folder'
        ? <>Operators as <span className="mono">.tox</span> files in <span className="mono">{where || 'a folder'}</span></>
        : 'Operators embedded in the package'}</p>
    </aside>
  );
}

/** Why a family name cannot be used, or empty. TouchDesigner checks again before it makes the family. */
export function nameProblem(name: string, taken: string[]) {
  if (!name) return 'Use letters, numbers and underscores. Start with a letter.';
  if (!/^[A-Za-z][A-Za-z0-9_]*$/.test(name)) return 'Use letters, numbers and _, starting with a letter.';
  if (['COMP', 'TOP', 'CHOP', 'SOP', 'POP', 'MAT', 'DAT', 'CUSTOM'].includes(name.toUpperCase())) return 'TouchDesigner already has that tab.';
  return taken.includes(name) ? `This project already has a family ${name}.` : '';
}

/** Choose the family and operator source first. Any installed template can be changed here. */
export function NewFamily({ studio, onClose }: { studio: Studio; onClose?: () => void }) {
  const { snap, familyPlan } = studio;
  const template = useTemplate(studio);
  const [name, setName] = useState('');
  const [version, setVersion] = useState('0.1.0');
  const [color, setColor] = useState('');
  const [operators, setOperators] = useState<'embedded' | 'folder'>('embedded');
  const [folder, setFolder] = useState<string | null>(null);
  const family = name.trim();
  const problem = nameProblem(family, snap!.families);
  const where = operators === 'folder' ? (folder ?? `operators/${family.toLowerCase()}`).trim() : '';
  const review = useReview(studio, familyPlan, {
    type: 'newfamily', source: template.from, name: family, version: version.trim(),
    color: color ? rgb(color) : null, operators, folder: where,
  });
  const planned = review.checked;
  const ready = studio.link === 'open' && template.from && !problem && (operators === 'embedded' || where);
  const destination = planned && `${planned.network.replace(/\/$/, '')}/${planned.package}`;
  // The page takes the new family's color as it is picked
  useEffect(() => applyAccent(color ? rgb(color) : null), [color]);

  return (
    <section className="flow new-family">
      <div className="new-main">
      <div className="title">
        <h2>{planned ? `Create ${planned.name}?` : 'New family'}</h2>
        {onClose && <button className="link" disabled={review.busy} onClick={onClose}>Cancel</button>}
      </div>
      {!planned && <p className="lead">A family is one tab in the OP Create dialog. Name it, give it a color and choose where its operators live.</p>}
      <form onSubmit={e => { e.preventDefault(); if (!planned && ready && !review.busy) review.review(); }}>
        {planned ? <dl className="summary">
          <dt>Package</dt>
          <dd><span className="mono">{destination}</span>
            <div className="dim hint">Contains {planned.comp}, TDXFam_Info, callbacks{planned.operators === 'embedded' && ' and the operator masters'}.</div></dd>
          <dt>Family</dt>
          <dd>{color && <span className="swatch small" style={{ background: color }} />} {planned.name} · {planned.version}</dd>
          <dt>Operators</dt>
          <dd>{planned.operators === 'folder' ? <>Files in <span className="mono">{planned.folder}</span>. Studio creates the folder if needed.</>
            : <>Embedded in <span className="mono">{destination}/custom_operators</span></>}</dd>
          <dt>Release</dt>
          <dd><span className="mono">{planned.package}.tox</span>{planned.folder && <> plus the <span className="mono">{planned.folder}/</span> folder</>}</dd>
          <dt>Template</dt><dd className="mono">{planned.tox}</dd>
        </dl> : <>
          <div className="form">
            <label className="name" htmlFor="family-name">Name</label>
            <div>
              <input id="family-name" type="text" className="field" placeholder="WAVE" value={name} autoFocus
                aria-invalid={!!family && !!problem} aria-describedby="family-name-note" onChange={e => setName(e.target.value)} />
              <div id="family-name-note" className={problem && family ? 'warning hint' : 'dim hint'}>
                {problem || 'Shown on the family tab in the OP Create dialog.'}
              </div>
            </div>
            <span className="name">Color</span>
            <div className="swatches" role="group" aria-label="Family color">
              <button type="button" aria-pressed={!color} className="swatch none" onClick={() => setColor('')}>Template</button>
              {COLORS.map(hex => (
                <button key={hex} type="button" aria-pressed={color === hex} aria-label={hex} title={hex}
                  className="swatch" style={{ background: hex }} onClick={() => setColor(hex)} />
              ))}
            </div>
            <label className="name" htmlFor="family-version">Version</label>
            <input id="family-version" type="text" className="field mono short" value={version} onChange={e => setVersion(e.target.value)} />
            <span className="name" id="operator-source">Operators</span>
            <div className="workflow sources" role="radiogroup" aria-labelledby="operator-source">
              {([['embedded', 'Embedded', 'Keep the masters in the package. Distribute one .tox.'],
                ['folder', 'Files in a folder', 'Keep a .tox and JSON per operator. Distribute the package and its operators folder.']] as const).map(([value, title, note]) => (
                <label key={value} className={operators === value ? 'current' : undefined}>
                  <input type="radio" name="operators" checked={operators === value} onChange={() => setOperators(value)} />
                  <span><strong>{title}</strong><span className="dim">{note}</span></span>
                </label>
              ))}
              {operators === 'folder' && <input type="text" className="field mono" aria-label="Operator folder in this project"
                value={folder ?? `operators/${family.toLowerCase()}`} onChange={e => setFolder(e.target.value)} />}
            </div>
          </div>
          <TemplateChoice studio={studio} template={template} />
        </>}

        <div className="bar foot">
          {planned ? <>
            <button type="button" className="btn" disabled={review.busy} onClick={review.back}>Back</button>
            <button type="button" className="btn main" disabled={review.busy} onClick={review.confirm}>Create and install</button>
          </> : <button className="btn main" disabled={!ready || review.busy}>Review package</button>}
          {review.busy ? <span className="dim push" role="status">{planned ? 'Creating the family…' : 'Checking the package…'}</span>
            : <Status studio={studio} />}
        </div>
      </form>
      </div>
      <Preview name={family} color={color} version={version.trim()} where={where} operators={operators}
        comp={planned ? planned.package : family} />
    </section>
  );
}
