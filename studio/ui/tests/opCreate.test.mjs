import test from 'node:test';
import assert from 'node:assert/strict';
import { exportsOf } from './components.mjs';

const { buildMenu, matches, moveColumn, moveItem, groupMembers, groupChoices, moveMember, removeMember } = exportsOf('opCreate.ts');
const op = (type, label, group = '', category = '', name = type) => ({
  id: 'embedded:' + type, type, group, label, words: '', menu: { key: type, name, category, label },
});
const draft = { groups: [], labels: [], settings: {}, systems: [] };
const rows = [
  op('tone', 'Wave One', 'Fixed'), op('filter', 'Low Pass', '', 'External'), op('alpha', 'Wave Three'),
  op('beta', 'Wave Two'), op('mix', 'Mixer', '', 'External'), op('noisy', 'Noise', '', '', 'noisyeee'),
];
const layout = { ...draft, groups: [['Audio', 'alpha, tone, filter, beta'], ['Fixed', ''], ['Spare', '']] };
const types = menu => menu.columns.map(col => [col.name, col.items.map(i => i.op.type)]);
const byType = (menu, name) => menu.items.find(i => i.op.type === name);

test('OP Create resolves manifest, table, folder and automatic groups with unsaved labels in order', () => {
  const view = buildMenu(rows, { ...layout, labels: [['Wave', 'Basic'], ['Basic ', ''], ['Two', '$&']] }, 'windows');
  assert.deepEqual(types(view), [
    ['Audio', ['beta', 'filter', 'alpha']], ['Fixed', ['tone']], ['Spare', []],
    ['External', ['mix']], ['Other', ['noisy']],
  ]);
  assert.equal(byType(view, 'beta').label, '$&');
  assert.equal(byType(view, 'tone').label, 'One');
  assert.equal(byType(view, 'tone').mapped, 'Audio');
  assert.equal(rows[0].label, 'Wave One');
  const changed = moveItem(layout, view, byType(view, 'filter'), '');
  assert.equal(byType(buildMenu(rows, { ...layout, ...changed }, 'mac'), 'filter').group, 'External');
  assert.equal(moveItem(layout, view, byType(view, 'tone'), 'Audio'), undefined);
  assert.deepEqual(moveColumn(layout.groups, view, 'Fixed', 'Audio').map(r => r[0]), ['Fixed', 'Audio', 'Spare']);
  assert.deepEqual(moveColumn(layout.groups, view, 'External', 'Fixed').map(r => r[0]), ['Audio', 'External', 'Fixed', 'Spare']);
});

test('hidden and incompatible operators mirror the selected platform and exclude behavior', () => {
  const data = { ...layout, systems: [['tone', { mac: 0 }], ['ALPHA', { exclude: 1 }], ['mix', { windows: 0 }]],
    settings: { show_ungrouped: '0' } };
  const win = buildMenu(rows, data, 'windows');
  assert.deepEqual(win.hidden.map(i => i.op.type).sort(), ['alpha', 'noisy']);
  assert.equal(byType(win, 'mix').disabled, 'Unavailable on Windows');
  assert.equal(byType(win, 'tone').disabled, '');
  const mac = buildMenu(rows, { ...data, settings: { exclude_behavior: 'disable', ungrouped_label: 'Tools' } }, 'mac');
  assert.equal(byType(mac, 'tone').disabled, 'Unavailable on Mac');
  assert.equal(byType(mac, 'alpha').disabled, 'Excluded');
  assert.equal(byType(mac, 'noisy').group, 'Tools');
  assert.equal(mac.hidden.length, 0);
  assert.deepEqual(types(buildMenu([op('one', 'One')], { ...draft, settings: { show_ungrouped: '0' } }, 'mac')),
    [['', ['one']]], 'without any groups, all ungrouped operators stay visible');
});

test('a different internal name drives platform and disable rules, while either alias can hide an operator', () => {
  const ops = [op('noisy', 'Noise', '', '', 'Noise Input')];
  const [type, name] = [['noisy', { windows: 0, exclude: 1 }], ['noise_input', { mac: 0 }]];
  const show = (systems, behavior, platform = 'windows') => buildMenu(ops, { ...draft, systems,
    settings: { exclude_behavior: behavior } }, platform).items[0];
  assert.equal(show([type], 'hide').hidden, 'Excluded');
  assert.equal(show([type, name], 'disable').disabled, '');
  assert.equal(show([type, name], 'disable', 'mac').disabled, 'Unavailable on Mac');
  const excludeName = [['NOISE_INPUT', { exclude: 1 }]];
  assert.equal(show(excludeName, 'hide').hidden, 'Excluded');
  assert.equal(show(excludeName, 'disable').disabled, 'Excluded');
});

test('moving an operator removes duplicate membership and preserves unrelated, hidden and unknown entries', () => {
  const data = { ...draft, groups: [['One', 'A, future, b, Hidden, c'], ['Two', 'd, D'], ['Three', 'd, e']],
    systems: [['hidden', { exclude: 1 }]], settings: { sort_within_group: 'custom' } };
  const ops = ['a', 'b', 'c', 'd', 'e', 'hidden'].map(t => op(t, t));
  let view = buildMenu(ops, data, 'windows');
  const moved = moveItem(data, view, byType(view, 'd'), 'One', 1);
  assert.deepEqual(moved.groups, [['One', 'a, future, d, Hidden, b, c'], ['Two', ''], ['Three', 'e']]);
  assert.equal(data.groups[1][1], 'd, D');
  view = buildMenu(ops, { ...data, ...moved }, 'windows');
  assert.deepEqual(types(view)[0][1], ['a', 'd', 'b', 'c']);
  const free = moveItem({ ...data, ...moved }, view, byType(view, 'd'), '');
  assert.equal(byType(buildMenu(ops, { ...data, ...free }, 'windows'), 'd').group, 'Other');
});

test('dropping into the automatic column releases just the moved item and keeps other ungrouped entries automatic', () => {
  const ops = ['left', 'middle', 'right', 'last'].map(t => op(t, t));
  const data = { ...draft, groups: [['First', 'left, middle']], settings: { sort_within_group: 'custom', ungrouped_label: 'Loose' } };
  const preview = buildMenu(ops, data, 'windows');
  const moved = moveItem(data, preview, byType(preview, 'left'), 'Loose', 1);
  assert.deepEqual(moved.groups, [['First', 'middle']]);
  const relabel = buildMenu(ops, { ...data, ...moved, settings: { ungrouped_label: 'More' } }, 'windows');
  assert.deepEqual(types(relabel), [['First', ['middle']], ['More', ['last', 'left', 'right']]]);
});

test('manual order uses op_name for rank and op_type for membership, including at the first position', () => {
  const preview = buildMenu(rows, layout, 'windows');
  const moved = moveItem(layout, preview, byType(preview, 'noisy'), 'Audio', 0);
  assert.equal(moved.settings.sort_within_group, 'custom');
  assert.deepEqual(moved.groups.map(g => g[0]), ['Audio', 'Fixed', 'Spare']);
  assert.match(moved.groups[0][1], /^noisy, noisyeee/);
  const updated = buildMenu(rows, { ...layout, ...moved }, 'windows');
  assert.deepEqual(types(updated)[0][1], ['noisy', 'filter', 'alpha', 'beta']);
  const movedBack = moveItem({ ...layout, ...moved }, updated, byType(updated, 'noisy'), '');
  assert.doesNotMatch(movedBack.groups[0][1], /noisy/);
  const named = buildMenu(rows, { ...layout, settings: { sort_within_group: 'by_name' } }, 'windows');
  assert.deepEqual(types(named)[0][1], ['alpha', 'beta', 'filter']);
});

test('search accepts labels, sanitized names, type plus family, and keyword prefixes', () => {
  const [item] = buildMenu([{ ...op('audio_fx', 'Warm Amp'), words: 'saturate, boost' }], draft, 'mac').items;
  for (const q of ['warmamp', 'amp', 'Audio FX', 'audio_fxWAVE', 'boo']) assert.ok(matches(item, q, 'WAVE'));
  assert.ok(!matches(item, 'missing', 'WAVE'));
});

test('incomplete or duplicate rows suspend direct rearrangement, with no throw or discarded draft', () => {
  for (const groups of [[['', 'a']], [['G', 'a'], ['G', 'b']]]) {
    const data = { ...draft, groups };
    const view = buildMenu(rows, data, 'mac');
    assert.ok(view.issue);
    assert.equal(moveItem(data, view, byType(view, 'mix'), 'G'), undefined);
    assert.equal(moveColumn(groups, view, 'G', 'Other'), groups);
  }
  assert.deepEqual(types(buildMenu([], draft, 'mac')), []);
});

test('group chips combine separate sort names and remove only the chosen mapping, keeping unknown and hidden entries', () => {
  const groups = [['A', 'NOISY, future, noisyeee, Alpha, alpha, beta'], ['B', 'noisy']];
  const data = { ...draft, groups, systems: [['beta', { exclude: 1 }]] };
  const menu = buildMenu(rows, data, 'windows');
  const members = groupMembers(groups[0][1], menu);
  assert.deepEqual(members.map(m => m.key), ['noisy', 'future', 'alpha', 'beta']);
  assert.equal(members[0].item.label, 'Noise');
  assert.equal(members[1].item, undefined);
  assert.equal(members[3].item.hidden, 'Excluded');
  assert.deepEqual(removeMember(groups, 0, members[0]), [['A', 'future, Alpha, alpha, beta'], ['B', 'noisy']]);
  assert.deepEqual(removeMember(groups, 0, members[2]), [['A', 'NOISY, future, noisyeee, beta'], ['B', 'noisy']]);
  assert.equal(groups[0][1], 'NOISY, future, noisyeee, Alpha, alpha, beta');
  assert.equal(groupMembers('noisyeee', menu)[0].item, undefined, 'an isolated sort name is still raw');
});

test('an internal name shared with another type never merges its chip or removes that operator', () => {
  const ops = [op('synth', 'Synth', '', '', 'pad'), op('pad', 'Pad')];
  const data = { ...draft, groups: [['A', 'synth, pad'], ['B', '']], settings: { sort_within_group: 'custom' } };
  const menu = buildMenu(ops, data, 'windows');
  const members = groupMembers('synth, pad', menu);
  assert.deepEqual(members.map(m => m.key), ['synth', 'pad']);
  assert.deepEqual(removeMember(data.groups, 0, members[0]), [['A', 'pad'], ['B', '']]);
  assert.deepEqual(moveItem(data, menu, members[0].item, 'B').groups, [['A', 'pad'], ['B', 'synth']]);
});

test('the picker finds hidden types, labels, folder keys, aliases and keywords and skips current members', () => {
  const extra = { ...op('mixbus', 'Mixer', '', 'External'), words: 'glue, balance' };
  extra.menu.key = 'main_bus';
  const data = { ...draft, groups: [['One', 'alpha'], ['Two', 'beta, tone']],
    labels: [['Wave', 'Oscillator']], systems: [['noisy', { exclude: 1 }]] };
  const menu = buildMenu([...rows, extra], data, 'windows');
  const members = groupMembers('alpha', menu);
  const choices = q => groupChoices(menu, members, q, 'WAVE').map(item => item.op.type);
  assert.deepEqual(choices(''), ['noisy', 'filter', 'mixbus', 'mix', 'beta', 'tone']);
  assert.deepEqual(choices('oscillator'), ['beta', 'tone']);
  assert.deepEqual(choices('alpha'), []);
  assert.deepEqual(choices('noisyeee'), ['noisy']);
  for (const q of ['bal', 'MAIN BUS', 'mixbus', 'main_busWAVE']) assert.deepEqual(choices(q), ['mixbus']);
  assert.deepEqual(choices('zzz'), []);
});

test('chip gaps reorder in both directions, including the first and last position, and ignore drops on self', () => {
  const data = { ...draft, groups: [['Audio', 'Alpha, future, noisy, beta'], ['Other', 'filter']],
    settings: { sort_within_group: 'alphabetical', show_ungrouped: '0' } };
  const menu = buildMenu(rows, data, 'windows');
  const move = (key, slot) => moveMember(data, menu, 0, key, 0, slot);
  assert.equal(move('noisy', 2), undefined);
  assert.equal(move('noisy', 3), undefined);
  assert.equal(move('alpha', 0), undefined);
  assert.equal(move('beta', 4), undefined);
  const first = move('beta', 0);
  assert.deepEqual(first.groups, [['Audio', 'beta, Alpha, future, noisy, noisyeee'], ['Other', 'filter']]);
  assert.deepEqual(first.settings, { sort_within_group: 'custom', show_ungrouped: '0' });
  assert.deepEqual(types(buildMenu(rows, { ...data, ...first }, 'windows'))[0][1], ['beta', 'alpha', 'noisy']);
  assert.equal(move('alpha', 4).groups[0][1], 'future, noisy, noisyeee, beta, Alpha');
  assert.equal(move('future', 3).groups[0][1], 'Alpha, noisy, noisyeee, future, beta');
  assert.equal(data.groups[0][1], 'Alpha, future, noisy, beta');
  assert.equal(data.settings.sort_within_group, 'alphabetical');
});

test('chip transfers use the displayed gap even beside hidden, unloaded and differently named operators', () => {
  const data = { ...draft, groups: [['A', 'NOISY, future, noisyeee'], ['B', 'alpha, beta, later, filter'],
    ['C', 'noisy, other'], ['Empty', '']], systems: [['beta', { exclude: 1 }]] };
  const menu = buildMenu(rows, data, 'mac');
  const moved = moveMember(data, menu, 0, 'noisy', 1, 2);
  assert.deepEqual(moved.groups, [['A', 'future'], ['B', 'alpha, beta, NOISY, noisyeee, later, filter'],
    ['C', 'other'], ['Empty', '']]);
  const next = buildMenu(rows, { ...data, ...moved }, 'mac');
  assert.deepEqual(types(next)[1][1], ['alpha', 'noisy', 'filter']);
  assert.deepEqual(groupMembers(moved.groups[1][1], next).map(m => m.key), ['alpha', 'beta', 'noisy', 'later', 'filter']);
  assert.equal(moveMember(data, menu, 1, 'beta', 0, 0).groups[0][1], 'beta, NOISY, noisyeee, future');
  const empty = moveMember(data, menu, 0, 'future', 3, 0);
  assert.equal(empty.groups[3][1], 'future');
  assert.deepEqual(empty.settings, data.settings);
  assert.equal(empty.groups[0][1], 'NOISY, noisyeee');
});

test('chip moves honor fixed groups, reject incomplete drafts and stale positions and preserve type collisions', () => {
  const data = { ...draft, groups: [['Fixed', 'alpha, tone, beta'], ['Other', '']] };
  const menu = buildMenu(rows, data, 'windows');
  assert.equal(moveMember(data, menu, 0, 'tone', 1, 0), undefined);
  assert.equal(moveMember(data, menu, 0, 'tone', 0, 0).groups[0][1], 'tone, alpha, beta');
  for (const args of [[0, 'absent', 1, 0], [1, 'alpha', 0, 0], [0, 'alpha', 9, 0],
    [0, 'alpha', 1, -1], [0, 'alpha', 0, 4], [0, 'alpha', 0, NaN]]) {
    assert.equal(moveMember(data, menu, ...args), undefined);
  }
  const broken = { ...data, groups: [...data.groups, ['', '']] };
  assert.equal(moveMember(broken, buildMenu(rows, broken, 'windows'), 0, 'alpha', 1, 0), undefined);
  const ops = [op('synth', 'Synth', '', '', 'pad'), op('pad', 'Pad')];
  const collision = { ...draft, groups: [['One', 'synth, pad'], ['Two', 'beta']] };
  const moved = moveMember(collision, buildMenu(ops, collision, 'windows'), 0, 'synth', 1, 0);
  assert.deepEqual(moved.groups, [['One', 'pad'], ['Two', 'synth, beta']]);
});
