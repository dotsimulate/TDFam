import { useEffect, useLayoutEffect, useState } from 'react';
import { OperatorPage, type Tab } from './OperatorPage';
import { FamilySettings } from './FamilySettings';
import { ForeignDrop } from './ForeignDrop';
import { Migrate } from './Migrate';
import { NewFamily } from './NewFamily';
import { NewOperator } from './NewOperator';
import { FILTERS, OperatorTable } from './OperatorTable';
import { Release } from './Release';
import { Select } from './Select';
import { Status } from './Status';
import { applyAccent, hexOf } from './color';
import { Modal } from './Editors';
import { fixMessage, useStudio, type Link } from './studio';

/** The entry of the family list that starts a new one */
const NEW = '\0new';
const LINK: Record<Link, string> = {
  connecting: 'Connecting to TouchDesigner',
  open: 'Connected',
  lost: 'Connection lost, trying again',
  denied: 'This page is from an earlier session',
};

export function App() {
  const studio = useStudio();
  const { link, snap, send, clearNotice, dropped, marked, candidate } = studio;
  const [openId, setOpenId] = useState<string | null>(history.state?.open ?? null);
  const [releasing, setReleasing] = useState<boolean>(history.state?.releasing ?? false);
  const [settings, setSettings] = useState<boolean>(history.state?.settings ?? false);
  const [query, setQuery] = useState('');
  const [filter, setFilter] = useState('all');
  const [tab, setTab] = useState<Tab>('details');
  const [creating, setCreating] = useState(false);
  // Settings stay mounted once opened, so a draft survives a look at another page
  const [visited, setVisited] = useState(false);
  const [unsaved, setUnsaved] = useState(false);
  const [leaving, setLeaving] = useState<string | null>(null);
  useEffect(() => { if (settings) setVisited(true); }, [settings]);
  // The path of the older family being migrated
  const [migrating, setMigrating] = useState<string | null>(null);
  useEffect(() => {
    if (!studio.selections) return;
    history.replaceState({}, '');
    setOpenId(null);
    setReleasing(false);
    setSettings(false);
    setCreating(false);
    setMigrating(null);
    setFilter('all');
    setQuery('');
  }, [studio.selections]);

  const renamed = snap?.renamed;
  useLayoutEffect(() => {
    if (!renamed || openId !== renamed.oldId) return;
    history.replaceState({ ...history.state, open: renamed.id }, '');
    setOpenId(renamed.id);
  }, [renamed]);

  // The browser's Back button leaves an operator
  useEffect(() => {
    const onPop = (e: PopStateEvent) => {
      setOpenId(e.state?.open ?? null);
      setReleasing(e.state?.releasing ?? false);
      setSettings(e.state?.settings ?? false);
    };
    window.addEventListener('popstate', onPop);
    return () => window.removeEventListener('popstate', onPop);
  }, []);

  useEffect(() => {
    if (snap?.family) document.title = `${snap.family} - TDXFam studio`;
  }, [snap?.family]);

  // The page takes the open family's tab color. A new family brings its own (NewFamily.tsx).
  const color = creating ? null : snap?.color;
  useEffect(() => applyAccent(color), [color?.join(',')]);

  const open = (id: string | null, replace = false) => {
    history[replace ? 'replaceState' : 'pushState']({ open: id }, '');
    setOpenId(id);
    setReleasing(false);
    setSettings(false);
    clearNotice();
    window.scrollTo(0, 0);
  };

  const page = (name: 'releasing' | 'settings') => {
    if (name === 'releasing' ? releasing : settings) return;
    history.pushState({ [name]: true }, '');
    setOpenId(null);
    setReleasing(name === 'releasing');
    setSettings(name === 'settings');
    studio.setCandidate(null);
    clearNotice();
    window.scrollTo(0, 0);
  };

  // What is dropped on the panel opens its operator, or the steps for a new one
  useEffect(() => {
    if (!dropped) return;
    setCreating(false);
    setMigrating(null);
    if (dropped.id !== openId) open(dropped.id);
  }, [dropped]);
  useEffect(() => {
    if (!marked) return;
    setCreating(false);
    setMigrating(null);
    if (marked.id !== openId) open(marked.id);
  }, [marked]);
  useEffect(() => {
    if (!candidate) return;
    setCreating(false);
    setMigrating(null);
    if (openId || releasing || settings) open(null);
  }, [candidate]);

  if (link === 'denied') {
    return <main><p>{LINK.denied}. Pulse Open on the TDXFam_studio component in TouchDesigner to get a new one.</p></main>;
  }
  if (!snap) return <main><p className="dim">{LINK[link]}…</p></main>;

  const newFamily = creating || (!snap.target && !snap.choices.length);
  const migration = !newFamily && snap.legacy && migrating === snap.path;
  const text = query.trim().toLowerCase();
  const shown = snap.operators.filter(o => FILTERS[filter][1](o) && (!text ||
    [o.type, o.label || o.derivedLabel, o.group || o.derivedGroup, o.words, o.summary].join(' ').toLowerCase().includes(text)));
  const current = snap.operators.find(o => o.id === (renamed?.oldId === openId ? renamed.id : openId));

  const step = (by: number) => {
    const list = shown.length ? shown : snap.operators;
    const index = list.findIndex(o => o.id === openId);
    open(list[(index + by + list.length) % list.length].id, true);
  };

  return (
    <main>
      <header>
        <span className="brand">TDXFam <b>Studio</b></span>
        <h1>
          <Select aria-label="Family" className="plain" placeholder="Choose a family"
            value={newFamily ? NEW : snap.path}
            choices={[...snap.choices.map(f => ({
              value: f.path,
              swatch: f.color ? hexOf(f.color) : undefined,
              label: [f.name, f.legacy && 'TDFam', !f.installed && 'not installed',
                snap.families.filter(name => name === f.name).length > 1 && f.path].filter(Boolean).join(' · '),
            })), { value: NEW, label: 'New family…' }]}
            onChange={path => {
              if (unsaved && path !== snap.path) { setLeaving(path); return; }
              clearNotice();
              setCreating(path === NEW);
              setMigrating(null);
              studio.setCandidate(null);
              if (path !== NEW) send({ type: 'family', path });
            }} />
        </h1>
        {snap.version && !newFamily && <span className="version">v{snap.version}</span>}
        {snap.family && !newFamily && (
          <nav>
            <button aria-current={(!releasing && !settings) || undefined} onClick={() => { studio.setCandidate(null); open(null); }}>Operators</button>
            <button aria-current={settings || undefined} onClick={() => page('settings')}>Settings{unsaved && <span className="unsaved" role="img" aria-label="Unsaved changes" title="Unsaved changes" />}</button>
            <button aria-current={releasing || undefined} onClick={() => page('releasing')}>Release</button>
          </nav>
        )}
        <span className={`connection ${link}`}>
          <span className="dot" />
          {link === 'open' ? <><span className="mono">{snap.path}</span> in TouchDesigner {snap.build}</> : LINK[link]}
        </span>
      </header>
      {snap.legacy && !newFamily && <aside className="migration-offer">
        <div>
          <strong>This family uses TDFam</strong>
          <div className="dim">Keep working here or review a backed-up migration to TDXFam.</div>
        </div>
        <button type="button" className="btn main push" onClick={() => { clearNotice(); setMigrating(snap.path); }}>
          Migrate to TDXFam…
        </button>
      </aside>}
      {snap.warning && !newFamily && <p className="error">{snap.warning}</p>}
      {newFamily ? <NewFamily studio={studio} onClose={snap.target || snap.choices.length ? () => { clearNotice(); setCreating(false); } : undefined} />
        : snap.problem ? <div className="bar">{snap.problem}
            {snap.fix && <button className="btn fix" onClick={() => send(fixMessage(snap.fix!))}>{snap.fix.label}</button>}
            <Status studio={studio} />
          </div>
        : releasing ? <Release key={snap.path} studio={studio} />
        : settings ? (snap.settings ? null : <p className="warning">{snap.settingsProblem || 'Update Studio to enable the family editor.'}</p>)
        : current ? <OperatorPage studio={studio} operator={current} onBack={() => open(null)} onStep={step}
            tab={tab} setTab={setTab} />
          : candidate ? <NewOperator key={candidate.path + (candidate.origin?.stamp ?? candidate.sourceId)} studio={studio} unsaved={unsaved} candidate={candidate} />
          : <OperatorTable key={snap.path} studio={studio} unsaved={unsaved} shown={shown} onOpen={open}
              query={query} setQuery={setQuery} filter={filter} setFilter={setFilter} />}
      {(visited || settings) && snap.settings && !snap.problem && <div hidden={!settings || newFamily}>
        <FamilySettings key={snap.path} studio={studio} live={snap.settings} onDirty={setUnsaved} />
      </div>}
      {leaving && <Modal title={`Leave ${snap.family} with unsaved settings?`} onClose={() => setLeaving(null)}>
        <p>Your changes to the settings of {snap.family} have not been saved to TouchDesigner.</p>
        <div className="actions">
          <button type="button" className="btn" onClick={() => {
            const path = leaving;
            setLeaving(null); setUnsaved(false); setVisited(false); clearNotice();
            setCreating(path === NEW); setMigrating(null); studio.setCandidate(null);
            if (path !== NEW) send({ type: 'family', path });
          }}>Discard changes</button>
          <button type="button" className="btn main push" onClick={() => { setLeaving(null); setCreating(false); page('settings'); }}>Go to Settings</button>
        </div>
      </Modal>}
      {migration && <Migrate key={snap.path} studio={studio} path={snap.path} onClose={() => { clearNotice(); setMigrating(null); }} />}
      {studio.foreign && <ForeignDrop studio={studio} drop={studio.foreign} />}
    </main>
  );
}
