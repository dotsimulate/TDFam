import { useEffect, useState } from 'react';
import { OperatorPage, type Tab } from './OperatorPage';
import { NewFamily } from './NewFamily';
import { NewOperator } from './NewOperator';
import { FILTERS, OperatorTable } from './OperatorTable';
import { Release } from './Release';
import { Select } from './Select';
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
  const [query, setQuery] = useState('');
  const [filter, setFilter] = useState('all');
  const [tab, setTab] = useState<Tab>('details');
  const [creating, setCreating] = useState(false);
  // A family that was made is shown, which ends the steps
  useEffect(() => setCreating(false), [studio.familiesMade]);

  // The browser's Back button leaves an operator
  useEffect(() => {
    const onPop = (e: PopStateEvent) => {
      setOpenId(e.state?.open ?? null);
      setReleasing(e.state?.releasing ?? false);
    };
    window.addEventListener('popstate', onPop);
    return () => window.removeEventListener('popstate', onPop);
  }, []);

  useEffect(() => {
    if (snap?.family) document.title = `${snap.family} - TDXFam studio`;
  }, [snap?.family]);

  const open = (id: string | null, replace = false) => {
    history[replace ? 'replaceState' : 'pushState']({ open: id }, '');
    setOpenId(id);
    setReleasing(false);
    clearNotice();
    window.scrollTo(0, 0);
  };

  const openRelease = () => {
    if (releasing) return;
    history.pushState({ releasing: true }, '');
    setOpenId(null);
    setReleasing(true);
    clearNotice();
    window.scrollTo(0, 0);
  };

  // What is dropped on the panel opens its operator, or the steps for a new one
  useEffect(() => {
    if (dropped && dropped.id !== openId) open(dropped.id);
  }, [dropped]);
  useEffect(() => {
    if (marked && marked.id !== openId) open(marked.id);
  }, [marked]);
  useEffect(() => {
    if (candidate && (openId || releasing)) open(null);
  }, [candidate]);

  if (link === 'denied') {
    return <main><p>{LINK.denied}. Pulse Open on the TDXFam_studio component in TouchDesigner to get a new one.</p></main>;
  }
  if (!snap) return <main><p className="dim">{LINK[link]}…</p></main>;

  const text = query.trim().toLowerCase();
  const shown = snap.operators.filter(o => FILTERS[filter][1](o) && (!text ||
    [o.type, o.label || o.derivedLabel, o.group || o.derivedGroup, o.words, o.summary].join(' ').toLowerCase().includes(text)));
  const current = snap.operators.find(o => o.id === openId);

  const step = (by: number) => {
    const list = shown.length ? shown : snap.operators;
    const index = list.findIndex(o => o.id === openId);
    open(list[(index + by + list.length) % list.length].id, true);
  };

  return (
    <main>
      <header>
        <h1>
          <Select aria-label="Family" className="plain" value={creating ? NEW : snap.family} placeholder="Choose a family"
            choices={[...snap.families.map(name => ({ value: name, label: name })), { value: NEW, label: 'New family…' }]}
            onChange={name => {
              clearNotice();
              setCreating(name === NEW);
              if (name === NEW) return;
              if (!releasing) open(null, true);
              send({ type: 'family', name });
            }} />
        </h1>
        {snap.version && <span className="dim">version {snap.version}</span>}
        {snap.family && !creating && (
          <nav>
            <button aria-current={!releasing || undefined} onClick={() => open(null)}>Operators</button>
            <button aria-current={releasing || undefined} onClick={openRelease}>Release</button>
          </nav>
        )}
        <span className={`connection ${link}`}>
          <span className="dot" />
          {link === 'open' ? <><span className="mono">{snap.path}</span> in TouchDesigner {snap.build}</> : LINK[link]}
        </span>
      </header>
      {snap.warning && <p className="error">{snap.warning}</p>}
      {creating || (!snap.family && !snap.families.length) ? <NewFamily studio={studio} onClose={snap.family ? () => setCreating(false) : undefined} />
        : snap.problem ? <p>{snap.problem}{snap.fix && <button className="btn fix" onClick={() => send(fixMessage(snap.fix!))}>{snap.fix.label}</button>}</p>
        : releasing ? <Release key={snap.family} studio={studio} />
        : current ? <OperatorPage studio={studio} operator={current} onBack={() => open(null)} onStep={step}
            tab={tab} setTab={setTab} />
          : candidate ? <NewOperator key={candidate.path} studio={studio} candidate={candidate} />
          : <OperatorTable key={snap.family} studio={studio} shown={shown} onOpen={open}
              query={query} setQuery={setQuery} filter={filter} setFilter={setFilter} />}
    </main>
  );
}
