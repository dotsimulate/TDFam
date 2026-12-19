import { useEffect, useRef, useState } from 'react';
import { Modal } from './Editors';
import type { ManifestState } from './OperatorManifest';
import { OperatorPage, type Tab } from './OperatorPage';
import type { Layout, Menu } from './opCreate';
import type { Studio } from './studio';

export interface PreviewSession {
  id: string;
  tab: Tab;
  /** Keep the sequence the user opened even when a label edit changes sorting or search results. */
  order: string[];
}

interface Props {
  studio: Studio;
  menu: Menu;
  session: PreviewSession;
  familyDirty: boolean;
  draft?: Layout;
  onStep: (id: string) => void;
  onClose: () => void;
}

/** Keep Settings and the preview mounted. Operator writes go through the same
 * editor as the Operators page and never submit the family settings draft. */
export function PreviewEditor({ studio, menu, session, familyDirty, draft, onStep, onClose }: Props) {
  const dialog = useRef<HTMLDialogElement>(null);
  const [tab, setTab] = useState(session.tab);
  const [manifest, setManifest] = useState<ManifestState>('clean');
  const [leaving, setLeaving] = useState<number | null>(null);
  const item = menu.items.find(entry => entry.op.id === session.id);
  const present = new Set(menu.items.map(entry => entry.op.id));
  const order = session.order.filter(id => present.has(id));
  const index = order.indexOf(session.id);
  const groups = menu.columns.filter(col => !col.automatic && col.name).map(col => col.name);

  useEffect(() => {
    const node = dialog.current;
    node?.showModal();
    return () => node?.close();
  }, []);
  useEffect(() => {
    if (dialog.current) dialog.current.scrollTop = 0;
  }, [session.id]);

  function leave(by: number, discard = false) {
    if (manifest === 'saving' && item) return;
    if (manifest === 'dirty' && !discard && item) { setLeaving(by); return; }
    setLeaving(null);
    if (!by || !item || index < 0) { onClose(); return; }
    if (order.length < 2) return;
    setManifest('clean');
    studio.clearNotice();
    onStep(order[(index + by + order.length) % order.length]);
  }

  return <dialog ref={dialog} className="studio-dialog op-editor"
    aria-label={item ? 'Operator ' + item.op.type : 'Operator unavailable'}
    onCancel={e => {
      if (e.target !== e.currentTarget) return;
      e.preventDefault();
      leave(0);
    }}>
    {studio.link !== 'open' && <p className="warning" role="status">Reconnect to TouchDesigner to edit this operator.</p>}
    {/* Keep Previous and Next focused across steps. Operator-specific fields are keyed inside OperatorPage. */}
    {item ? <OperatorPage studio={studio} operator={item.op}
      tab={tab} setTab={setTab} onStep={leave} onBack={() => leave(0)}
      preview={{ groups, inherited: item.mapped || item.category, dirty: familyDirty, draft, position: index + 1,
        count: order.length, saving: manifest === 'saving', onManifestState: setManifest }} /> : <>
      <p role="status">This operator is no longer in the family.</p>
      <button className="btn" type="button" onClick={onClose}>Back to preview</button>
    </>}
    {leaving !== null && item && <Modal title="Discard unsaved shortcut and state changes?" onClose={() => setLeaving(null)}>
      <p>The changes to <strong>{item.op.type}</strong> in Shortcuts &amp; state have not been saved.</p>
      <div className="actions">
        <button type="button" className="btn" onClick={() => { setTab('manifest'); setLeaving(null); }}>Keep editing</button>
        <button type="button" className="btn danger push" onClick={() => leave(leaving, true)}>Discard changes and continue</button>
      </div>
    </Modal>}
  </dialog>;
}
