import type { Compatibility, Operator, Platform, Platforms } from './studio';

export type { Platform };
export const PLATFORMS: [Platform, string][] = [['windows', 'Windows'], ['mac', 'Mac']];
export type GroupRows = [string, string][];
export const menuSort: [string, string][] = [
  ['alphabetical', 'Alphabetical'], ['by_name', 'By name'], ['custom', 'Order in Groups'],
];
export interface Layout {
  groups: GroupRows;
  labels: [string, string][];
  systems: [string, Compatibility][];
  settings: Record<string, string>;
  /** family_info, for the platforms the family itself turns off */
  info?: { os_compatible?: Platforms };
}

export interface MenuItem {
  op: Operator;
  key: string;
  name: string;
  label: string;
  group: string;
  mapped: string;
  category: string;
  hidden: string;
  disabled: string;
}

export interface Column {
  name: string;
  configured: boolean;
  automatic: boolean;
  items: MenuItem[];
}

export const splitTypes = (text: string) => text.split(/[,\n]/).map(s => s.trim()).filter(Boolean);
const normal = (s: string) => s.toLowerCase().replace(/ /g, '_');
export function usesType(layout: Layout, name: string) {
  return layout.groups.some(([, text]) => splitTypes(text).some(key => normal(key) === normal(name))) ||
    layout.systems.some(([key]) => normal(key.trim()) === normal(name));
}

/** Match whole type tokens, leaving group names, other operators and label replacements alone. */
export function renamedLayout<T extends Layout>(layout: T, from: string, to: string): T {
  const replace = (key: string) => normal(key.trim()) === normal(from) ? key.replace(key.trim(), to) : key;
  return { ...layout,
    groups: layout.groups.map(([group, text]) => [group, text.replace(/[^,\n]+/g, replace)]),
    systems: layout.systems.map(([key, flags]) => [replace(key), flags]),
  };
}
const compare = (a: string, b: string) => a < b ? -1 : a > b ? 1 : 0;

/** Mirror GetMasterOps, fam_create_callback and the registry's fam_script_callbacks.
 * Start with the unmodified label/category every time, including after a draft removes a rule. */
export function buildMenu(operators: Operator[], draft: Layout, platform: Platform) {
  const { groups, systems, settings, labels } = draft;
  const mapping = new Map<string, string>();
  const ranks = new Map<string, Map<string, number>>();
  for (const [group, text] of groups) {
    if (!group.trim()) continue;
    const order = new Map<string, number>();
    splitTypes(text).forEach((key, i) => {
      mapping.set(normal(key), group);
      order.set(key.toLowerCase(), i);
    });
    ranks.set(group, order);
  }
  const off = (flags?: Platforms) => Number(flags?.[platform] ?? 1) === 0;
  const familyOff = off(draft.info?.os_compatible);
  const rules = new Map(systems.map(([key], index) => [normal(key), index]));
  const ruleIndex = (name: string) => rules.get(normal(name)) ?? -1;
  const items: MenuItem[] = operators.map(op => {
    const key = op.menu?.key || op.type;
    const name = op.menu?.name || op.type;
    const category = op.menu?.category ?? '';
    const mapped = mapping.get(normal(key)) ?? '';
    let label = op.menu?.label || op.label || op.derivedLabel || key;
    for (const [find, replacement] of labels) {
      if (find) label = label.split(find).join(String(replacement));
    }
    // The family hides excluded types before the registry sees them.
    // The registry then checks the OP_fam name for exclusion and platform.
    const flags = systems[ruleIndex(name)]?.[1];
    const excluded = Number(flags?.exclude) === 1;
    const excludedType = Number(systems[ruleIndex(key)]?.[1].exclude) === 1;
    // The family, the operator's own OpInfo or its rule can turn the platform off.
    const incompatible = familyOff || op[platform] === '0' || off(flags);
    return {
      op, key, name, label, category, mapped, group: op.group || mapped || category,
      hidden: (excluded || excludedType) && (settings.exclude_behavior ?? 'hide') === 'hide' ? 'Excluded' : '',
      disabled: excluded && settings.exclude_behavior === 'disable' ? 'Excluded' :
        incompatible ? (platform === 'mac' ? 'Unavailable on Mac' : 'Unavailable on Windows') : '',
    };
  });

  // TD only applies "show ungrouped" if some operator actually has a group.
  const grouped = items.some(item => !!item.group);
  const columns = new Map<string, Column>();
  for (const name of ranks.keys()) columns.set(name, { name, configured: true, automatic: false, items: [] });
  const hidden: MenuItem[] = [];
  items.sort((a, b) => compare(a.group || 'ZZZ', b.group || 'ZZZ') || compare(a.name, b.name));
  for (const item of items) {
    if (grouped && !item.group) {
      if (String(settings.show_ungrouped ?? '1') !== '1') item.hidden ||= 'Ungrouped';
      item.group = settings.ungrouped_label ?? 'Other';
    }
    if (item.hidden) { hidden.push(item); continue; }
    const column = columns.get(item.group) ?? { name: item.group, configured: false, automatic: true, items: [] };
    if (item.op.group || item.category || item.mapped) column.automatic = false;
    column.items.push(item);
    columns.set(item.group, column);
  }
  for (const col of columns.values()) {
    const order = ranks.get(col.name);
    const rank = (item: MenuItem) => order?.get(item.name.toLowerCase()) ?? Infinity;
    if (settings.sort_within_group === 'custom') col.items.sort((a, b) => rank(a) - rank(b));
    else {
      const field = settings.sort_within_group === 'by_name' ? 'name' : 'label';
      col.items.sort((a, b) => compare(a[field].toLowerCase(), b[field].toLowerCase()));
    }
  }
  // A manual order may need a second key. An internal name is only safe to
  // associate with a type if no other operator also uses it.
  const byType = new Map(items.map(item => [normal(item.key), item]));
  const byName = new Map<string, MenuItem | null>();
  for (const item of items) {
    const name = normal(item.name);
    const taken = byType.get(name);
    byName.set(name, byName.has(name) || (taken && taken !== item) ? null : item);
  }
  const issue = ranks.size === groups.length ? '' : 'Give every group a unique name to arrange operators.';
  return { columns: [...columns.values()], hidden, items, issue, ruleIndex, byType, byName };
}
export type Menu = ReturnType<typeof buildMenu>;

// As in the website's OP Create dialog, search also accepts a label with the family suffix.
const compact = (s: string) => s.toLowerCase().replace(/[\s_\-/]+/g, '');
export function matches(item: MenuItem, search: string, family: string) {
  const q = compact(search);
  return !q || [item.label, item.name, item.key, item.op.type].some(s => compact(s).includes(q) || compact(s + family) === q)
    || (item.op.words ?? '').split(/[,\s]+/).some(s => compact(s).startsWith(q));
}

/** Move a whole column with its mapping intact. A header inferred from a manifest or
 * category only needs an empty mapping column to specify its position. */
export function moveColumn(rows: GroupRows, menu: Menu, from: string, to: string): GroupRows {
  const names = menu.columns.map(col => col.name).filter(Boolean);
  const start = names.indexOf(from), end = names.indexOf(to);
  if (menu.issue || start < 0 || end < 0 || start === end) return rows;
  const next = rows.slice();
  for (let i = next.length; i <= Math.max(start, end); i++) next.push([names[i], '']);
  next.splice(end, 0, ...next.splice(start, 1));
  return next;
}

/** Membership is keyed by type, but TD reads op_name for manual sort positions.
 * Only emit a separate sort key on a manual reorder, never take another type's name. */
function orderKeys(item: MenuItem, menu: Menu) {
  if (item.name.toLowerCase() === item.key.toLowerCase() || menu.byName.get(normal(item.name)) !== item) return [item.key];
  return [item.key, item.name];
}

export interface GroupMember {
  key: string;
  item?: MenuItem;
  keys: string[];
}

/** Present a type and its sort key once. Keep unknown entries and the original
 * spelling and order in the draft, even when a family is only partly loaded. */
export function groupMembers(text: string, menu: Menu) {
  const keys = splitTypes(text);
  const present = new Set(keys.map(normal));
  const members = new Map<string, GroupMember>();
  for (const key of keys) {
    const alias = menu.byName.get(normal(key));
    const item = menu.byType.get(normal(key)) ?? (alias && present.has(normal(alias.key)) ? alias : undefined);
    const id = normal(item?.key ?? key);
    const member = members.get(id) ?? { key: item?.key ?? key, item, keys: [] as string[] };
    member.keys.push(key);
    members.set(id, member);
  }
  return [...members.values()];
}

function withoutMember(text: string, member: GroupMember) {
  return splitTypes(text).filter(k => !member.keys.includes(k)).join(', ');
}

/** Remove only the chosen row's mapping. A raw document may have the same key
 * in several rows or contain a dormant mapping masked by an operator override. */
export function removeMember(groups: GroupRows, index: number, member: GroupMember): GroupRows {
  const next = groups.slice();
  const [name, text] = groups[index];
  next[index] = [name, withoutMember(text, member)];
  return next;
}

/** A slot is a gap between the displayed chips, before lifting the source.
 * The preview's row indexes omit hidden and unloaded types and can include
 * operators inherited from folders, so they cannot address these gaps. */
export function moveMember(draft: Layout, menu: Menu, from: number, key: string, to: number, slot: number) {
  const { groups } = draft;
  if (menu.issue || !groups[from] || !groups[to]) return;
  const source = groupMembers(groups[from][1], menu);
  const member = source.find(m => m.key === key);
  if (!member || (member.item?.op.group && from !== to)) return;
  const target = from === to ? source : groupMembers(groups[to][1], menu);
  if (!Number.isInteger(slot) || slot < 0 || slot > target.length) return;
  const keys = member.item ? orderKeys(member.item, menu) : [member.key];
  const moving = new Set(keys.map(normal));
  const keep = (m: GroupMember) => !moving.has(normal(m.key));
  const position = target.slice(0, slot).filter(keep).length;
  if (from === to && position === source.indexOf(member)) return;

  // An explicit transfer must win even if an old document lists the same
  // type in several columns. Reordering in place leaves other columns alone.
  const next = groups.slice();
  if (from !== to) {
    groups.forEach(([name, text], i) => {
      if (i === to) return;
      const old = groupMembers(text, menu).find(m => normal(m.key) === normal(key));
      if (old) next[i] = [name, withoutMember(text, old)];
    });
  }
  const members = target.filter(keep);
  // A transfer into an empty row makes no ordering choice.
  const settings = members.length ? { ...draft.settings, sort_within_group: 'custom' } : draft.settings;
  members.splice(position, 0, member);
  const ordered = members.flatMap(m => {
    if (!m.item || settings.sort_within_group !== 'custom') return m.keys;
    const required = orderKeys(m.item, menu);
    return [...m.keys, ...required.filter(k => !m.keys.some(saved => saved.toLowerCase() === k.toLowerCase()))];
  });
  next[to] = [groups[to][0], ordered.join(', ')];
  return { groups: next, settings };
}

/** Offer unassigned operators before moves. Manifest-owned groups are visible
 * for context but cannot be reassigned in the family mapping. */
export function groupChoices(menu: Menu, members: GroupMember[], query: string, family: string) {
  const present = new Set(members.map(m => m.item));
  const q = compact(query);
  const rank = (item: MenuItem) => {
    if (item.op.group) return 4;
    if (q && [item.label, item.key, item.name, item.op.type].some(s => compact(s) === q)) return 0;
    return item.mapped ? 3 : item.category ? 2 : 1;
  };
  return menu.items.filter(item => !present.has(item) && matches(item, query, family))
    .sort((a, b) => rank(a) - rank(b) || compare(a.label.toLowerCase(), b.label.toLowerCase()) || compare(a.key, b.key));
}

/** No group means clear the mapping and let the folder or ungrouped setting decide.
 * A position is an insertion index AFTER removing the moving item. */
export function moveItem(draft: Layout, menu: Menu, item: MenuItem, group: string, position?: number) {
  const target = menu.columns.find(col => col.name === group);
  // Dropping back into "Other" clears the mapping. Don't pin the other
  // ungrouped operators to today's label or interfere with Show ungrouped.
  if (target?.automatic && item.group !== group) {
    if (!item.category) group = '';
    position = undefined;
  }
  if (position === undefined && !group && !item.mapped) return;
  const changing = position === undefined ? group !== item.mapped : group !== item.group;
  if (menu.issue || (item.op.group && (changing || position === undefined)) ||
      (!changing && position === undefined) || (!group && position !== undefined)) return;
  if (group && (!group.trim() || (!target && position !== undefined))) return;
  if (target && position !== undefined && target.items.indexOf(item) === position) return;
  const moving = new Set(orderKeys(item, menu).map(normal));
  const rows: GroupRows = draft.groups.map(([name, text]) => {
    if (!changing) return [name, text];
    const keys = splitTypes(text);
    const kept = keys.filter(k => !moving.has(normal(k)));
    return [name, keys.length === kept.length ? text : kept.join(', ')];
  });
  const settings = { ...draft.settings };
  if (!group) return { groups: rows, settings };
  if (!target?.configured) rows.push([group, '']);
  const i = rows.findIndex(([name]) => name === group);
  const saved = splitTypes(rows[i][1]);
  if (position === undefined || !target) {
    saved.push(...(settings.sort_within_group === 'custom' ? orderKeys(item, menu) : [item.key]));
    rows[i] = [group, saved.join(', ')];
  } else {
    const sorted = target.items.filter(other => other !== item);
    sorted.splice(position, 0, item);
    const keys = sorted.map(other => orderKeys(other, menu));
    // Replace visible slots in situ. Keep unavailable, excluded and as-yet
    // uninstalled entries, including their positions among the visible slots.
    const slots = new Map(keys.flatMap((names, i) => names.map(key => [normal(key), i] as const)));
    const seen = new Set<number>();
    const result: string[] = [];
    for (const key of saved) {
      const slot = slots.get(normal(key));
      if (slot === undefined) result.push(key);
      else if (!seen.has(slot)) {
        result.push(...keys[seen.size]);
        seen.add(slot);
      }
    }
    rows[i] = [group, [...result, ...keys.slice(seen.size).flat()].join(', ')];
    settings.sort_within_group = 'custom';
  }
  return { groups: rows, settings };
}
