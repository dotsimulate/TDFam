import { Status } from './Status';
import type { Studio } from './studio';

/** What this is, which version, and who makes it. TouchDesigner opens the links in the default browser. */
export function About({ studio }: { studio: Studio }) {
  const { about, family, version } = studio.snap!;
  const link = (to: string | number, label: string) => <li key={to}>
    <button type="button" className="link" onClick={() => studio.send({ type: 'visit', to })}>{label}</button>
  </li>;
  return (
    <section className="about">
      <div className="title"><h2>About TDXFam</h2><Status studio={studio} /></div>
      <ul>
        {link('website', 'Website')}
        {link('docs', 'Documentation')}
        {link('github', 'GitHub')}
      </ul>
      <h3>Versions</h3>
      <dl>
        {about.version && <><dt>TDXFam Studio</dt><dd className="mono">{about.version}</dd></>}
        <dt>{family}</dt><dd className="mono">{version || 'not set'}</dd>
      </dl>
      <p className="note">To update the Studio, use the About page of the TDXFam_studio component in TouchDesigner.</p>
      <h3>Made by</h3>
      <ul>{about.creators.map((name, i) => link(i, name))}</ul>
    </section>
  );
}
