import { useEffect, useState } from 'react';
import type { Studio } from './studio';

let nextRequest = 0;

/** Tie the confirmation to this form, this connection and the exact review returned by TD. */
export function useReview<T extends { request: string; stamp: string }>(studio: Studio, plan: T | null, message: object) {
  const [review, setReview] = useState<{ request: string; key: string; writing: boolean } | null>(null);
  const key = JSON.stringify(message);
  const active = review && review.key === key && studio.link === 'open' && studio.answeredRequest !== review.request ? review : null;
  const checked = active && plan?.request === active.request ? plan : null;
  useEffect(() => { setReview(null); }, [studio.link, key]);

  const submit = (write: boolean) => {
    if (write && !checked) return;
    studio.clearNotice();
    const request = write ? checked!.request : `${Date.now()}-${++nextRequest}`;
    if (studio.send({ ...message, dry: !write, stamp: checked?.stamp, request })) {
      setReview({ request, key, writing: write });
    }
  };
  return {
    checked, busy: !!active && (!checked || active.writing), back: () => { setReview(null); studio.clearNotice(); },
    review: () => submit(false), confirm: () => submit(true),
  };
}

const size = (bytes: number) => `${Math.ceil(bytes / 1e3)} kB`;

/** Which TDXFam_create a flow uses: the downloaded releases, newest first, and a file chosen by hand. */
export function useTemplate(studio: Studio) {
  const { source, send, link } = studio;
  const [picked, setPicked] = useState<string | null>(null);
  useEffect(() => { if (link === 'open') send({ type: 'source' }); }, [link, send]);

  useEffect(() => { if (source?.chosen) setPicked(source.chosen); }, [source?.chosen]);
  const release = source?.release;
  const files = source ? [...Object.keys(source.downloaded).sort((a, b) => b.localeCompare(a, undefined, { numeric: true })), ...(source.chosen ? [source.chosen] : [])] : [];
  const fallback = source?.chosen || (release && source!.downloaded[release.version] ? release.version : files[0]) || '';
  const from = picked && files.includes(picked) ? picked : fallback;
  return { files, from, setPicked, answer: from && (source?.downloaded[from] ? from : 'A file of your own') };
}

export function TemplateChoice({ studio, template }: { studio: Studio; template: ReturnType<typeof useTemplate> }) {
  const choice = <TemplateStep studio={studio} template={template} choose="Template file"
    lead="Choose a trusted TDXFam_create .tox from this computer or download a release." />;
  if (!template.from) return <div className="template">{choice}</div>;
  return <details className="template">
    <summary>Template · <span className="mono">{studio.source?.downloaded[template.from] ? template.from : template.from.split('/').pop()}</span></summary>
    {choice}
  </details>;
}

/** The step that gets TDXFam_create from GitHub, or a file of this computer. Loads nothing into the project. */
export function TemplateStep({ studio, template, lead, choose }: {
  studio: Studio;
  template: ReturnType<typeof useTemplate>;
  lead: string;
  /** heading of the list when there is more than one file */
  choose: string;
}) {
  const { source, send, clearNotice } = studio;
  const { files, from, setPicked } = template;
  const release = source?.release;
  const downloading = !!release && !!source?.downloading.includes(release.version);
  const ask = (message: object) => { clearNotice(); send(message); };

  return <>
    <p className="lead">{lead}</p>
    {!source || source.known === 'asking' ? <p className="dim" role="status">{source ? 'Checking GitHub…' : 'Looking for templates…'}</p>
      : source.known === 'no' ? <p><button type="button" className="btn" onClick={() => ask({ type: 'source', ask: true })}>Check GitHub for updates</button></p>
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
      <h3>{choose}</h3>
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
      <button type="button" className="link" onClick={() => { setPicked(null); ask({ type: 'choosefile' }); }}>Choose a TDXFam_create .tox</button>.
      The file dialog opens in TouchDesigner.
    </p>
  </>;
}
