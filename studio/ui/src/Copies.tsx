import { useEffect, useRef, useState } from 'react';
import { Select } from './Select';
import type { Comparison, Difference, Operator, Studio } from './studio';

const PART: Record<Difference['part'], string> = {
  operator: 'Operator',
  wires: 'Wires',
  definition: 'Parameter definition',
  parameter: 'Value',
  text: 'Text',
  flags: 'Flag',
  storage: 'Storage',
  manifest: 'Manifest',
  help: 'Help',
};

const empty = <span className="dim">empty</span>;

/** The placed copies of an operator. One of them can be compared with the master, or its file, and promoted to it. */
export function Copies({ studio, operator }: { studio: Studio; operator: Operator }) {
  const { copies, comparison, setComparison, clearNotice, send, dropped, setDropped, parameters } = studio;
  const paths = copies?.id === operator.id ? copies.paths : undefined;

  const link = copies?.id === operator.id ? copies.link : null;
  const shown = comparison && paths?.includes(comparison.copy) ? comparison : null;
  const heading = useRef<HTMLHeadingElement>(null);
  const scrollTo = useRef('');

  useEffect(() => setComparison(null), [setComparison]);

  useEffect(() => {
    if (dropped?.id !== operator.id) return;
    if (!dropped.path) {
      setDropped(null);
      return;
    }
    scrollTo.current = dropped.path;
    clearNotice();
    send({ type: 'compare', path: dropped.path });
    setDropped(null);
  }, [dropped, operator.id, send, setDropped, clearNotice]);

  // Once everything is there, else the page is still too short to scroll
  useEffect(() => {
    if (shown?.copy === scrollTo.current && parameters?.id === operator.id) {
      scrollTo.current = '';
      heading.current?.scrollIntoView();
    }
  }, [shown, parameters, operator.id]);

  if (!paths) return null;
  const master = operator.source === 'embedded' ? 'master' : 'file';
  const ask = (message: object) => { clearNotice(); send(message); };

  return (
    <>
      <Workflow paths={paths} live={link?.live ?? ''} chosen={shown?.copy ?? ''} master={master}
        follow={(path, force) => ask({ type: 'follow', id: operator.id, path, force })}
        unlink={() => ask({ type: 'unlink', id: operator.id, name: operator.type })} />
      <h3 ref={heading} className="anchor">Placed copies <span className="dim">{paths.length ? `Pick one to compare it with the ${master}` : 'None in this project'}</span></h3>
      <div className="copies">
        {paths.map(path => (
          <span key={path}>
            <button className={`link mono ${shown?.copy === path ? 'current' : ''}`}
              onClick={() => ask({ type: 'compare', path })}>{path}</button>
            {link?.live === path && <strong className="live"> live</strong>}
            {link?.following.includes(path) && <span className="dim"> follows</span>}
          </span>
        ))}
      </div>
      {!!link?.live && <p>
        What you change inside <span className="mono">{link.live}</span> shows in {link.following.length === 1 ? 'the copy that follows' : `the ${link.following.length} copies that follow`} it.
        The {master} gets it when you {master === 'file' ? 'save' : 'promote'}.
      </p>}
      {!!link?.broken.length && <p className="warning">
        The live copy is gone. {link.broken.length === 1 ? '1 copy was' : `${link.broken.length} copies were`} following it.
      </p>}
      <div className="actions">
        <button className="btn" title="Place a copy in the network that is open in TouchDesigner"
          onClick={() => ask({ type: 'editcopy', id: operator.id, name: operator.type })}>Edit a copy</button>
        {!!link && (!!link.live || !!link.broken.length) && (
          <button className="btn" title="The copies stay as they are now and do not follow any more"
            onClick={() => ask({ type: 'unlink', id: operator.id, name: operator.type })}>Unlink the copies</button>
        )}
        {operator.previous && (
          <button className="btn" title={`Swap the ${master} with the one before the last ${master === 'file' ? 'save' : 'Promote'}. Press again to swap back.`}
            onClick={() => { setComparison(null); ask({ type: 'previous', name: operator.type }); }}>Go back to the previous {master}</button>
        )}
      </div>
      {shown && <>
        {!!link?.live && link.live !== shown.copy && (
          <LiveLink key={shown.copy} path={shown.copy} others={paths.length - 1}
            send={force => ask({ type: 'link', id: operator.id, path: shown.copy, force })} />
        )}
        {paths.length > 1 && !link?.following.includes(shown.copy) && (
          <UpdateOthers key={`update ${shown.copy}`} others={paths.length - 1 - (link?.following.length ?? 0)} master={master}
            send={force => ask({ type: 'update', id: operator.id, path: shown.copy, force })} />
        )}
        {link?.following.includes(shown.copy) ? <p className="note">This copy follows <span className="mono">{link.live}</span>. {master === 'file' ? 'Save' : 'Promote'} that one.</p>
          : <Differences key={shown.copy + shown.stamp} shown={shown} ask={ask} />}
      </>}
    </>
  );
}

/** The two ways to work on an operator, always shown, with what each needs. */
function Workflow({ paths, live, chosen, master, follow, unlink }: {
  paths: string[]; live: string; chosen: string; master: string;
  follow: (path: string, force: boolean) => void; unlink: () => void;
}) {
  const save = master === 'file' ? 'Save to file' : 'Promote to master';
  const worked = live || chosen || paths[0] || '';
  const mode = live ? 'follow' : 'one';
  return (
    <div className="workflow">
      <h3>How to work on it</h3>
      <label className={mode === 'one' ? 'current' : ''}>
        <input type="radio" name="workflow" checked={mode === 'one'} disabled={!paths.length}
          onChange={unlink} />
        <span><strong>Edit one copy</strong> Change a placed copy, then <em>{save}</em> picks what goes in.
          The other copies get it with <em>Update</em>.</span>
      </label>
      <label className={mode === 'follow' ? 'current' : ''}>
        <input type="radio" name="workflow" checked={mode === 'follow'} disabled={!paths.length}
          onChange={() => follow(worked, false)} />
        <span><strong>Copies follow one</strong> The other copies become live clones of the one you work on, so you
          see every change in all of them. They keep their own parameter values. {save} when you are done.
          {paths.length === 1 && ' A second copy is placed beside it.'}</span>
      </label>
      {!paths.length && <p className="dim">Both start from a copy in your network: press <em>Edit a copy</em> below.</p>}
      {!!paths.length && !live && worked && <p className="dim">Works on <span className="mono">{worked}</span>{chosen ? '' : ', pick another copy below to change that'}.</p>}
    </div>
  );
}

/** Makes the shown copy the one the others follow. If that replaces work in them, the answer offers to go on. */
function LiveLink({ path, others, send }: { path: string; others: number; send: (force: boolean) => void }) {
  return (
    <div className="promote">
      <button className="btn" onClick={() => send(false)}>Let the others follow this copy</button>
      <span className="dim">
        {others === 1 ? 'The other copy becomes' : `The other ${others} copies become`} a live clone of <span className="mono">{path}</span> while you work on it.
        {others === 1 ? ' It keeps its' : ' They keep their'} own parameter values.
      </span>
    </div>
  );
}

/** Brings the other copies to what is in the master or file. If that replaces work in them, the answer offers to go on. */
function UpdateOthers({ others, master, send }: { others: number; master: string; send: (force: boolean) => void }) {
  if (others < 1) return null;
  return (
    <div className="promote">
      <button className="btn" onClick={() => send(false)}>
        {others === 1 ? 'Update the other copy' : `Update the other ${others} copies`}</button>
      <span className="dim">
        Replaces what is inside {others === 1 ? 'it' : 'them'} with the {master}. {others === 1 ? 'It keeps its' : 'They keep their'} parameter values and wires.
      </span>
    </div>
  );
}

function Differences({ shown, ask }: { shown: Comparison; ask: (message: object) => void }) {
  // Rows that were switched to the side they would not take by themselves
  const [switched, setSwitched] = useState<Set<string>>(new Set());
  const { file } = shown;
  const master = file ? 'file' : 'master';
  // Empty: replace the file
  const [version, setVersion] = useState('');
  const pick = (keep: Difference['keep']) => shown.differences.filter(d => d.keep === keep);
  const goes = (d: Difference) => (d.keep === 'copy') !== switched.has(d.id);
  const ids = (keep: boolean) => shown.differences.filter(d => switched.has(d.id) && (d.keep === 'copy') === keep).map(d => d.id);

  const toggle = (id: string) => setSwitched(old => {
    const next = new Set(old);
    if (!next.delete(id)) next.add(id);
    return next;
  });

  const table = (list: Difference[], title?: string, hint?: string) => !!list.length && (
    <table className="compare">
      {title && <caption>{title} <span className="dim">{hint}</span></caption>}
      <thead><tr><th>Where</th><th>{file ? 'File' : 'Master'}</th><th>This copy</th><th className="c-promote">{file ? 'Save' : 'Promote'}</th></tr></thead>
      <tbody>{list.map(d => (
        <tr key={d.id}>
          <td>
            {d.path && d.copy !== '(none)' ? (
              <button className="link mono" title="Show in TouchDesigner"
                onClick={() => ask({ type: 'locate', path: `${shown.copy}/${d.path}` })}>{d.path}</button>
            ) : <span className="mono">{d.path}</span>}
            {d.path && d.name && ' '}<span className="mono">{d.name}</span>
            <div className="dim">{PART[d.part]}</div>
            {d.warning && <div className="warning">{d.warning}</div>}
          </td>
          <td className="mono">{d.master === "''" ? empty : d.master}</td>
          <td className="mono">{d.copy === "''" ? empty : d.copy}{d.lines && <pre>{d.lines.join('\n')}</pre>}</td>
          <td className="c-promote">
            <input type="checkbox" aria-label={`Promote ${[PART[d.part], d.path, d.name].filter(Boolean).join(' ')}`}
              title={d.fixed ? 'This cannot be chosen on its own' : undefined}
              disabled={d.fixed} checked={goes(d)} onChange={() => toggle(d.id)} />
          </td>
        </tr>
      ))}</tbody>
    </table>
  );

  const changed = shown.masterChanged === 'yes';
  return (
    <>
      {!pick('copy').length && !pick('ask').length && <p>Nothing inside this copy was changed.</p>}
      {table(pick('copy'), 'Changed in this copy', `Work that is not in the ${master}`)}
      {table(pick('ask'), 'Not clear', 'This can be work or a leftover')}
      {!!pick('master').length && (
        <details>
          <summary>Set up for this copy <span className="dim">{pick('master').length}, expected in any placed copy</span></summary>
          {table(pick('master'))}
        </details>
      )}
      {shown.notes.map(note => <p key={note} className="note">{note}</p>)}
      {shown.differences.some(goes) && (
        <div className="promote">
          {changed && <p className="warning">The {master} was changed since this copy was taken. {file ? 'Saving' : 'Promoting'} drops those changes.</p>}
          {shown.masterChanged === 'unknown' && (
            <p className="dim">It is not known if the {master} was changed since this copy was taken. {file ? 'Saving' : 'Promoting'} would drop such changes.</p>
          )}
          {file?.warning && <p className="warning">{file.warning}</p>}
          {file && (
            <div className="saveas">
              <Select aria-label="Save as" value={version ? 'new' : 'same'}
                choices={[{ value: 'same', label: `Replace ${file.name}` }, { value: 'new', label: 'New file with version' }]}
                onChange={value => setVersion(value === 'new' ? file.suggested : '')} />
              {!!version && <input aria-label="New version" className="field mono short" value={version}
                onChange={e => setVersion(e.target.value.trim() || ' ')} />}
            </div>
          )}
          <button className="btn main" onClick={() => ask({
            type: 'promote', path: shown.copy, stamp: shown.stamp, take: ids(false), leave: ids(true), force: changed,
            version: version.trim(), file: !!file,
          })} disabled={version === ' '}>{(file ? 'Save to file' : 'Promote to master') + (changed ? ' anyway' : '')}</button>
          <span className="dim">The checked rows go into the {master}. {!file ? 'The old master is kept until the next Promote.'
            : version ? `${file.name} stays as it is.` : `The old file is kept beside it as ${file.name}.previous.`}</span>
        </div>
      )}
    </>
  );
}
