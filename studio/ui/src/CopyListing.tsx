import { useState } from 'react';
import { listingOf, missingFrom } from './listing';
import type { Studio } from './studio';

/** Puts the website listing on the clipboard and says what to do with it. */
export function CopyListing({ studio, family }: { studio: Studio; family: Parameters<typeof listingOf>[1] }) {
  const text = JSON.stringify(listingOf(studio.snap!, family), null, 2);
  // Compared with the text, so a later edit takes the confirmation away
  const [copied, setCopied] = useState('');
  const missing = missingFrom(family);
  return (
    <div className="bar copy-listing">
      <button type="button" className="btn" disabled={studio.link !== 'open'}
        onClick={() => { if (studio.send({ type: 'copy', text })) setCopied(text); }}>Copy listing</button>
      {copied === text && <button type="button" className="btn main" disabled={studio.link !== 'open'}
        onClick={() => studio.send({ type: 'list' })}>Open the website</button>}
      <span className="dim" role="status">
        {copied === text ? 'Copied. The form on the website is filled in from it. ' : ''}
        {!!missing.length && `Still empty: ${missing.join(', ')}.`}
      </span>
    </div>
  );
}
