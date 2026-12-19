import { Modal } from './Editors';
import type { Foreign, Studio } from './studio';

export function ForeignDrop({ studio, drop }: { studio: Studio; drop: Foreign }) {
  const close = () => studio.setForeign(null);
  const choose = (choice: 'open' | 'adopt') => {
    const { path, sourceId, family, origin } = drop;
    if (studio.send({ type: 'dropchoice', choice, path, sourceId, family, origin })) close();
  };
  return <Modal title={drop.name + ' belongs to ' + drop.source} onClose={close}>
    <p className="mono">{drop.path}</p>
    <p>Open the operator in its original family, or review a copy for {drop.destination}.
      Adopting keeps the original operator and its family unchanged.</p>
    <div className="actions">
      <button className="btn" disabled={studio.link !== 'open'} onClick={() => choose('open')}>Open in {drop.source}</button>
      <button className="btn main" disabled={studio.link !== 'open'} onClick={() => choose('adopt')}>Adopt into {drop.destination}…</button>
    </div>
  </Modal>;
}
