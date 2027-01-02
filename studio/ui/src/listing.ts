// The family as the website lists it. Copy listing puts this on the clipboard and the form on
// /get-listed/ reads it (website/static/js/listing-data.js, fromStudio). The shape is that of
// content/families/<slug>/family.json there, so nothing is typed twice. Raise `tdxfam_listing`
// when a change would make the form read it wrong.
import { parseColor } from './color';
import { buildMenu, type Layout } from './opCreate';
import type { FamilyConfig, Listing, Platform, Snap } from './studio';

/** What TouchDesigner can't know, in the order of the website's form. Kept in family_info.listing. */
export const LISTING: [keyof Listing, string, string][] = [
  ['creator', 'Name to credit', ''],
  ['creator_url', 'Your site or profile', 'https://'],
  ['website', 'Download or store link', 'https://'],
  ['access', 'How people get it', ''],
  ['support', 'Patreon or shop link', 'https://'],
  ['source', 'Source code link', 'https://'],
  ['video', 'Video link', 'https://'],
  ['tags', 'Categories', 'TOP, audio, generative'],
  ['os', 'Runs on', ''],
  ['name', 'Longer name', 'Only if people know it by more than the tab'],
  ['about', 'About it', 'A paragraph or two for its page'],
];
export const ACCESS = [['', 'Not set'], ['free', 'Free'], ['paid', 'Paid'], ['mixed', 'Free and paid'], ['contact', 'On request']];
export const SYSTEMS = [['', 'Not set'], ['Windows and macOS', 'Windows and macOS'], ['Windows', 'Windows'], ['macOS', 'macOS']];

interface Family extends Layout { values: { Family: string }; color: string; info: FamilyConfig['family_info'] }

/** The one platform left by the family's own flags (Compatibility tab), or nothing. Both on is the default and no claim. */
export const runsOn = (info: FamilyConfig['family_info']) => {
  const on = (key: Platform) => Number(info.os_compatible?.[key] ?? 1) === 1;
  return only(on('windows'), on('mac'));
};
const only = (windows: boolean, mac: boolean) => windows === mac ? '' : windows ? 'Windows' : 'macOS';
/** Choices for Runs on. Not set follows the family's own flags. */
export const systemsOf = (info: FamilyConfig['family_info']) => {
  const own = runsOn(info);
  return own ? SYSTEMS.map(([value, label]) => [value, value ? label : own + ', from Compatibility']) : SYSTEMS;
};

const PATREON = /^https?:\/\/([\w-]+\.)*patreon\.com\//i;
const line = (text = '') => text.replace(/\s+/g, ' ').trim();
const filled = <T extends object>(fields: T) =>
  Object.fromEntries(Object.entries(fields).filter(([, v]) => (Array.isArray(v) ? v.length : v))) as Partial<T>;

/** The Support item of the menu can be any help page. Only a Patreon link is surely the one for the shop. */
export const shopOf = (info: FamilyConfig['family_info']) =>
  info.listing?.support?.trim() || (PATREON.test(info.support_url ?? '') ? info.support_url!.trim() : '');

/** Operators as a user finds them in OP Create: the same groups, order and labels, without excluded ones.
 * `os` is on an operator that runs on one platform while its family runs on both. */
export function listedGroups(snap: Pick<Snap, 'operators' | 'platform'>, family: Layout) {
  const [windows, mac] = (['windows', 'mac'] as const).map(platform =>
    new Set(buildMenu(snap.operators, family, platform).items.filter(item => !item.disabled).map(item => item.op)));
  const familyOs = runsOn(family.info ?? {});
  return buildMenu(snap.operators, family, snap.platform ?? 'windows').columns
    .map(column => ({
      name: line(column.name) || 'Operators',
      ops: column.items.filter(item => item.disabled !== 'Excluded')
        .map(item => ({ label: line(item.label), ...filled({
          os: familyOs ? '' : only(windows.has(item.op), mac.has(item.op)), summary: line(item.op.summary) }) })),
    }))
    .filter(group => group.ops.length);
}

export function listingOf(snap: Pick<Snap, 'operators' | 'platform' | 'build'>, family: Family) {
  const { info } = family, own = info.listing ?? {}, tab = family.values.Family.trim();
  const text = (key: keyof Listing) => (own[key] ?? '').trim();
  const shop = shopOf(info);
  return {
    tdxfam_listing: 1,
    name: line(own.name) || tab,
    tab,
    ...filled({ tagline: line(info.summary), color: parseColor(family.color), about: text('about') }),
    creator: filled({ name: line(own.creator), url: text('creator_url') }),
    requires: filled({ td: snap.build && `TouchDesigner ${snap.build} or newer`, os: text('os') || runsOn(info) }),
    access: filled({ type: text('access') }),
    links: filled({ website: text('website'), docs: (info.doc_url ?? '').trim(), [PATREON.test(shop) ? 'patreon' : 'store']: shop,
      source: text('source'), video: text('video') }),
    tags: (own.tags ?? '').split(',').map(line).filter(Boolean),
    groups: listedGroups(snap, family),
  };
}

/** What the website's form can't be sent without */
export const missingFrom = ({ info }: Pick<Family, 'info'>) => [
  !info.summary?.trim() && 'the summary (Menu tab)',
  !info.listing?.creator?.trim() && 'a name to credit',
  !info.listing?.website?.trim() && 'a download or store link',
].filter(Boolean) as string[];
