import test from 'node:test';
import assert from 'node:assert/strict';
import { act } from 'react-test-renderer';
import { component, exportsOf, mount, textOf } from './components.mjs';

const FamilySettings = component('FamilySettings');
const { chipGap } = exportsOf('useMemberDrag.ts');

function setup() {
  const sent = [];
  const studio = { snap: { path: '/Wave/owner', families: ['Wave', 'Other'], groups: [] }, link: 'open', answers: 0,
    send: msg => !!sent.push(msg), edit: edits => sent.push({ type: 'edit', edits }),
    clearNotice() {}, setComparison() {}, setMarked() {} };
  const live = {
    stamp: 'before', locked: ['Colorr'], info: '/Wave/TDXFam_Info',
    values: { Family: 'Wave', Version: '0.1.0', Colorr: 0.3, Colorg: 0.2, Colorb: 0.7,
      Opcomp: '/Wave/operators', Opfolder: '', Index: -1 },
    config: {
      family_info: { summary: 'Waves', vendor: 9, PopMenu: [{ label: 'Action', callback: 'onWave', icon: 'fx' }] },
      settings: { ungrouped_label: 'Other', my_custom_key: 'custom' },
      tables: { group_mapping: { Basic: ['simple'], Filters: ['low'] }, label_replacements: { old: 'new' },
        os_incompatible: { simple: { windows: 1, mac: 0, exclude: 0 } } },
    },
  };
  const view = mount(FamilySettings, { studio, live });
  const field = props => view.root.findByProps(props);
  const type = (props, value) => act(() => field(props).props.onChange({ target: { value } }));
  return { view, studio, live, sent, field, type };
}

function preview() {
  const ctx = setup();
  const { studio, live, view } = ctx;
  studio.snap.operators = ['simple', 'low', 'high', 'extra'].map(type => ({ id: 'embedded:' + type, type,
    label: type[0].toUpperCase() + type.slice(1), group: type === 'extra' ? 'Fixed' : '',
    summary: 'About ' + type, words: type === 'low' ? 'bass' : '', link: '', source: 'embedded',
    details: [], problems: [], locked: '', help: null }));
  view.update({ studio, live });
  view.click('Groups');
  return ctx;
}

function picker(view, name) {
  const field = () => view.root.findByProps({ 'aria-label': 'Add operator to ' + name });
  const options = () => view.root.findAllByProps({ role: 'option' });
  return {
    field, options,
    open: () => act(() => field().props.onFocus()),
    type: value => act(() => field().props.onChange({ target: { value } })),
    press: key => act(() => field().props.onKeyDown({ key, nativeEvent: {}, preventDefault() {}, stopPropagation() {} })),
    choose: label => act(() => options().find(item => textOf(item).startsWith(label)).props.onClick()),
  };
}

test('browse, add and move from another group without typing, then remove and undo individual mappings', () => {
  const { view, field, sent, live } = preview();
  const p = picker(view, 'Basic');
  assert.equal(view.root.findAllByProps({ 'aria-label': 'Operator types 1' }).length, 0);
  assert.equal(p.field().props.role, 'combobox');
  assert.ok(field({ 'aria-label': 'Remove simple from Basic' }));
  p.open();
  assert.equal(p.field().props['aria-expanded'], true);
  assert.equal(p.options().length, 3);
  assert.match(textOf(p.options()[0]), /^High.*Ungrouped/);
  assert.match(textOf(p.options()[1]), /^Low.*Move from Filters/);
  assert.match(textOf(p.options()[2]), /^Extra.*Fixed/);
  p.choose('High');
  assert.ok(field({ 'aria-label': 'Remove high from Basic' }));
  assert.equal(p.options().length, 2);
  p.choose('Low');
  assert.equal(view.root.findAllByProps({ 'aria-label': 'Remove low from Filters' }).length, 0);
  assert.deepEqual(field({ 'data-group': 'Basic' }).findAll(node => !!node.props['data-op-id']).map(textOf),
    ['High', 'Low', 'Simple']);
  p.press('Escape');
  act(() => field({ 'aria-label': 'Remove simple from Basic' }).props.onClick());
  assert.ok(view.button('Simple'));
  view.click('Undo move');
  assert.ok(field({ 'aria-label': 'Remove simple from Basic' }));
  assert.equal(sent.length, 0);
  view.click('Save family settings');
  assert.deepEqual(sent[0].config.tables, { ...live.config.tables, group_mapping: { Basic: ['simple', 'high', 'low'], Filters: [] } });
  view.close();
});

test('typing filters only, Enter commits a suggestion and Escape or blur never saves the query', () => {
  const { view, studio, live, field, sent } = preview();
  view.click('Hide preview');
  studio.snap.operators[1].menu = { key: 'low', name: 'filter_echo', label: 'Low Pass', category: '' };
  view.update({ studio, live });
  const p = picker(view, 'Basic');
  p.open();
  p.type('does not exist');
  p.press('Enter');
  assert.equal(p.options().length, 0);
  p.press('Escape');
  assert.equal(p.field().props['aria-expanded'], false);
  assert.equal(p.field().props.value, '');
  p.type('lo');
  act(() => p.field().props.onBlur());
  assert.ok(view.button('Save family settings').props.disabled);
  p.press('ArrowDown');
  assert.equal(p.field().props['aria-activedescendant'], p.options()[0].props.id);
  p.press('ArrowUp');
  assert.equal(p.field().props['aria-activedescendant'], p.options()[2].props.id, 'the operator with its own group can be chosen too');
  for (const q of ['Low Pass', 'bass', 'filter echo']) {
    p.type(q);
    assert.equal(p.options().length, 1);
    assert.match(textOf(p.options()[0]), /^Low Pass/);
  }
  p.press('Enter');
  assert.equal(p.field().props.value, '');
  assert.ok(field({ 'aria-label': 'Remove low from Basic' }));
  view.click('Undo move');
  assert.ok(view.button('Save family settings').props.disabled);
  assert.equal(sent.length, 0);
  view.close();
});

test('manual text, aliases, unavailable operators and hidden choices round-trip through the picker', () => {
  const { view, studio, live, field, sent, type } = preview();
  studio.snap.operators[2].menu = { key: 'high', name: 'high_op', label: 'High Pass', category: '' };
  live.config.settings.sort_within_group = 'custom';
  live.config.tables.os_incompatible.high = { windows: 1, mac: 1, exclude: 1 };
  view.update({ studio, live });
  view.click('Edit as text');
  type({ 'aria-label': 'Operator types 1' }, 'future, simple');
  view.click('Use picker');
  assert.ok(field({ 'aria-label': 'Remove future from Basic' }));
  const p = picker(view, 'Basic');
  p.open();
  assert.match(textOf(p.options()[0]), /High Pass.*Excluded/);
  p.choose('High Pass');
  assert.ok(field({ 'aria-label': 'Remove high from Basic' }));
  assert.equal(view.root.findAllByProps({ 'aria-label': 'Remove high_op from Basic' }).length, 0);
  view.click('Edit as text');
  assert.equal(field({ 'aria-label': 'Operator types 1' }).props.value, 'future, simple, high, high_op');
  view.click('Use picker');
  act(() => field({ 'aria-label': 'Remove high from Basic' }).props.onClick());
  view.click('Save family settings');
  assert.deepEqual(sent[0].config.tables.group_mapping, { Basic: ['future', 'simple'], Filters: ['low'] });
  assert.deepEqual(sent[0].config.tables.os_incompatible, live.config.tables.os_incompatible);
  view.close();
});

test('a lock opens on a click, and the operator lets go of its own group only when the draft is saved', () => {
  const { view, studio, live, field, sent } = preview();
  studio.snap.operators[0].group = 'Basic';
  view.update({ studio, live });
  const removable = () => view.root.findAllByProps({ 'aria-label': 'Remove simple from Basic' }).length;
  const open = () => act(() => field({ 'aria-label': 'Arrange simple here' }).props.onClick());
  assert.equal(removable(), 0);
  open();
  assert.equal(removable(), 1);
  assert.equal(sent.length, 0, 'nothing is written yet');
  view.click('Undo move');
  assert.equal(removable(), 0);
  open();
  view.click('Discard changes');
  assert.equal(removable(), 0);
  assert.equal(sent.length, 0);

  open();
  picker(view, 'Filters').open();
  picker(view, 'Filters').choose('Simple');
  view.click('Save family settings');
  assert.deepEqual(sent[0].released, [{ id: 'embedded:simple', group: 'Basic' }]);
  assert.deepEqual(sent[0].config.tables.group_mapping, { Basic: [], Filters: ['low', 'simple'] });
  assert.equal(sent[0].config.released, undefined);
  view.close();
});

test('an operator whose own group is not on this page can be picked into one', () => {
  const { view, sent } = preview();
  const p = picker(view, 'Filters');
  p.open();
  p.choose('Extra');
  view.click('Save family settings');
  assert.deepEqual(sent[0].released, [{ id: 'embedded:extra', group: 'Fixed' }]);
  assert.deepEqual(sent[0].config.tables.group_mapping, { Basic: ['simple'], Filters: ['low', 'extra'] });
  view.close();
});

test('a blank or duplicate group needs a distinct name before picking an operator', () => {
  const { view, type, sent } = preview();
  view.click('Add group');
  assert.ok(picker(view, 'group 3').field().props.disabled);
  type({ 'aria-label': 'Group 3' }, 'Basic');
  assert.ok(picker(view, 'Filters').field().props.disabled);
  type({ 'aria-label': 'Group 3' }, 'Utilities');
  const p = picker(view, 'Utilities');
  assert.equal(p.field().props.disabled, false);
  p.open();
  p.choose('Low');
  view.click('Save family settings');
  assert.deepEqual(sent[0].config.tables.group_mapping, { Basic: ['simple'], Filters: [], Utilities: ['low'] });
  view.close();
});

test('drop markers follow the nearest line and identify both sides of a wrap as the same gap', () => {
  const box = (left, top, width) => ({ left, top, width, height: 24 });
  const chips = [box(8, 8, 70), box(82, 8, 90), box(8, 36, 110), box(122, 36, 80)];
  assert.deepEqual(chipGap([], 90, 8), { slot: 0, after: false });
  assert.deepEqual(chipGap(chips, 6, 8), { slot: 0, after: false });
  assert.deepEqual(chipGap(chips, 65, 27), { slot: 1, after: false });
  assert.deepEqual(chipGap(chips, 230, 33), { slot: 2, after: true });
  assert.deepEqual(chipGap(chips, 9, 35), { slot: 2, after: false });
  assert.deepEqual(chipGap(chips, 108, 48), { slot: 3, after: false });
  assert.deepEqual(chipGap(chips, 200, 61), { slot: 4, after: true });
});

test('chip keyboard moves follow the mapping, preview, manual sort, undo stack and save path', () => {
  const { view, studio, live, sent, field } = preview();
  live.config.tables.group_mapping.Basic.push('future', 'high');
  live.config.tables.group_mapping.Fixed = ['extra'];
  studio.snap.operators[2].menu = { key: 'high', name: 'high_op', label: 'High', category: '' };
  view.update({ studio, live });
  const press = (key, direction) => {
    const chip = field({ 'data-chip': key });
    act(() => chip.props.onKeyDown({ key: 'Arrow' + direction, altKey: true, nativeEvent: {},
      target: chip, currentTarget: chip, preventDefault() {}, stopPropagation() {} }));
  };
  const chips = row => field({ 'data-member-row': row }).findAll(node => !!node.props['data-chip'])
    .map(node => node.props['data-chip']);
  const sort = () => field({ 'aria-label': 'Sort within groups' }).props.value;
  press('extra', 'Up');
  press('simple', 'Left');
  assert.ok(view.button('Save family settings').props.disabled);
  press('simple', 'Right');
  assert.deepEqual(chips(0), ['future', 'simple', 'high']);
  assert.equal(sort(), 'custom');
  view.click('Undo move');
  assert.equal(sort(), 'alphabetical');
  assert.ok(view.button('Save family settings').props.disabled);
  press('low', 'Up');
  press('low', 'Left');
  assert.deepEqual(chips(0), ['simple', 'future', 'low', 'high']);
  assert.deepEqual(field({ 'data-group': 'Basic' }).findAll(node => !!node.props['data-op-id']).map(textOf),
    ['Simple', 'Low', 'High']);
  assert.deepEqual(chips(1), []);
  view.click('Hide preview');
  press('high', 'Down');
  assert.deepEqual(chips(1), ['high']);
  view.click('Undo move');
  assert.deepEqual(chips(1), []);
  assert.equal(sent.length, 0);
  view.click('Save family settings');
  assert.equal(sent[0].config.settings.sort_within_group, 'custom');
  assert.deepEqual(sent[0].config.tables.group_mapping, {
    Basic: ['simple', 'future', 'low', 'high', 'high_op'], Filters: [], Fixed: ['extra'],
  });
  view.close();
});

test('OP Create follows unsaved family, group, label and platform settings and never sends preview actions', () => {
  const { view, sent, field, type } = preview();
  const names = () => view.root.findAll(node => !!node.props['data-op-id']).map(btn => btn.children.join(''));
  const cols = () => view.root.findAll(node => 'data-group' in node.props).map(col => col.props['data-group']);
  const search = { 'aria-label': 'Search OP Create' };
  assert.deepEqual(cols(), ['Basic', 'Filters', 'Fixed', 'Other']);
  type(search, 'bass');
  assert.deepEqual(names(), ['Low']);
  type(search, 'nothing');
  assert.deepEqual(names(), []);
  type(search, '');
  view.click('Edit as text');
  type({ 'aria-label': 'Operator types 1' }, 'simple,high');
  assert.deepEqual(names(), ['High', 'Simple', 'Low', 'Extra']);
  view.click('Labels');
  type({ 'aria-label': 'Find 1' }, 'igh');
  type({ 'aria-label': 'Replace with 1' }, 'i');
  assert.equal(names()[0], 'Hi');
  view.click('Compatibility');
  view.click('Mac');
  assert.match(field({ 'aria-label': 'Select simple' }).props.title, /Unavailable on Mac/);
  view.click('Windows');
  assert.doesNotMatch(field({ 'aria-label': 'Select simple' }).props.title, /Unavailable/);
  view.click('Family');
  type({ id: 'edit-family-name' }, 'Next');
  view.click('OP Create preview');
  assert.equal(field({ className: 'op-strip' }).findByType('strong').children[0], 'Next');
  view.click('Hide preview');
  assert.deepEqual(names(), []);
  assert.equal(sent.length, 0);
  view.click('Discard changes');
  view.click('OP Create preview');
  assert.deepEqual(cols(), ['Basic', 'Filters', 'Fixed', 'Other']);
  view.close();
});

test('Compatibility links to the existing rule or fills in the internal name without adding duplicates', () => {
  const { view, studio, live, sent, field } = preview();
  studio.snap.operators[1].menu = { key: 'low', name: 'lowpass', label: 'Low', category: '' };
  view.update({ studio, live });
  view.click('Compatibility');
  view.click('Simple');
  view.click('Edit rule for simple');
  assert.ok(view.button('Save family settings').props.disabled);
  view.click('Low');
  view.click('Add rule for lowpass');
  assert.equal(field({ 'aria-label': 'Operator name 2' }).props.value, 'lowpass');
  view.click('Edit rule for lowpass');
  assert.equal(view.root.findAllByProps({ 'data-rule': 2 }).length, 0);
  const input = field({ 'data-rule': 1 });
  const flags = input.parent.findAllByProps({ type: 'checkbox' });
  act(() => flags[0].props.onChange({ target: { checked: false } }));
  assert.match(field({ 'aria-label': 'Select low' }).props.title, /Unavailable on Windows/);
  view.click('Mac');
  assert.doesNotMatch(field({ 'aria-label': 'Select low' }).props.title, /Unavailable/);
  assert.equal(sent.length, 0);
  view.click('Save family settings');
  assert.deepEqual(sent[0].config.tables.os_incompatible, { ...live.config.tables.os_incompatible,
    lowpass: { windows: 0, mac: 1, exclude: 0 } });
  view.close();
});

test('arranging columns and operators changes only the draft until Save and preserves the other tables', () => {
  const { view, sent, live, field } = preview();
  const press = name => act(() => field({ 'aria-label': name }).props.onClick());
  const assign = (name, value) => {
    const select = field({ 'aria-label': 'Group for ' + name });
    act(() => select.props.onChange(select.props.choices.find(c => c.label === value).value));
  };
  const types = i => field({ 'aria-label': 'Operator types ' + i }).props.value;
  view.click('Edit as text');
  press('Move Filters left');
  assert.equal(types(1), 'low');
  view.click('High');
  assign('high', 'Filters');
  assert.equal(types(1), 'low, high');
  press('Move high down');
  assert.equal(types(1), 'low, high');
  assert.equal(field({ 'aria-label': 'Sort within groups' }).props.value, 'custom');
  press('Move high up');
  assert.equal(types(1), 'high, low');
  view.click('Extra');
  assert.equal(view.root.findAllByProps({ 'aria-label': 'Group for extra' }).length, 0);
  assert.equal(sent.length, 0);
  view.click('Save family settings');
  assert.equal(sent.length, 1);
  assert.deepEqual(sent[0].config, { ...live.config,
    settings: { ...live.config.settings, sort_within_group: 'custom' },
    tables: { ...live.config.tables, group_mapping: { Filters: ['high', 'low'], Basic: ['simple'] } } });
  assert.deepEqual(Object.keys(sent[0].config.tables.group_mapping), ['Filters', 'Basic']);
  view.close();
});

test('hidden operators stay accessible, a manual move can be discarded and a stale server draft cannot be saved', () => {
  const { view, studio, live, sent, field } = preview();
  const other = { ...live, config: { ...live.config, settings: { ...live.config.settings, show_ungrouped: '0' } } };
  view.update({ studio, live: other });
  assert.equal(view.button('High'), undefined);
  view.click('1 hidden');
  view.click('High');
  act(() => field({ 'aria-label': 'Group for high' }).props.onChange('0'));
  view.click('Edit as text');
  assert.equal(field({ 'aria-label': 'Operator types 1' }).props.value, 'simple, high');
  view.click('Discard changes');
  assert.equal(field({ 'aria-label': 'Operator types 1' }).props.value, 'simple');
  view.click('Labels');
  view.click('Arrange groups');
  act(() => field({ 'aria-label': 'Move Filters left' }).props.onClick());
  view.update({ studio, live: { ...other, stamp: 'changed-by-callback' } });
  assert.ok(view.button('Save family settings').props.disabled);
  view.click('Reload');
  assert.equal(field({ 'aria-label': 'Group 1' }).props.value, 'Basic');
  assert.equal(sent.length, 0);
  view.close();
});

test('create a group from an operator and undo consecutive moves without losing earlier form edits', () => {
  const { view, sent, field, type } = preview();
  view.click('Menu');
  type({ id: 'summary' }, 'Saved separately');
  view.click('Groups');
  view.click('High');
  act(() => field({ 'aria-label': 'Group for high' }).props.onChange('new'));
  type({ 'aria-label': 'New group name' }, 'Filters');
  assert.ok(view.button('Create').props.disabled);
  type({ 'aria-label': 'New group name' }, 'Motion');
  view.click('Create');
  view.click('Edit as text');
  assert.equal(field({ 'aria-label': 'Operator types 3' }).props.value, 'high');
  act(() => field({ 'aria-label': 'Move Motion left' }).props.onClick());
  assert.equal(field({ 'aria-label': 'Group 2' }).props.value, 'Motion');
  view.click('Undo move');
  assert.equal(field({ 'aria-label': 'Group 3' }).props.value, 'Motion');
  view.click('Undo move');
  assert.equal(view.button('Undo move'), undefined);
  assert.equal(view.root.findAllByProps({ 'aria-label': 'Group 3' }).length, 0);
  view.click('Save family settings');
  assert.equal(sent[0].config.family_info.summary, 'Saved separately');
  assert.deepEqual(Object.keys(sent[0].config.tables.group_mapping), ['Basic', 'Filters']);
  view.close();
});

test('operator edits from the preview keep the family draft, selected row, platform and undo history', () => {
  const { view, studio, live, field, sent } = preview();
  view.click('Mac');
  act(() => field({ 'aria-label': 'Move Filters left' }).props.onClick());
  view.click('Extra');
  view.click('Operator Details');
  assert.deepEqual(sent, [{ type: 'open', id: 'embedded:extra' }]);
  assert.equal(field({ 'aria-label': 'Group' }).props.value, 'Fixed');
  view.click('← Back to preview');
  view.click('Low');
  view.click('Edit operator');
  assert.match(textOf(view.root), /family settings are still a draft/);
  const label = () => field({ 'aria-label': 'Label' });
  act(() => label().props.onChange({ target: { value: 'Low Pass' } }));
  act(() => label().props.onBlur());
  assert.deepEqual(sent.at(-1), { type: 'edit', edits: [{
    id: 'embedded:low', field: 'label', expected: 'Low', value: 'Low Pass',
  }] });
  studio.snap.operators = studio.snap.operators.map(o => o.type === 'low' ? { ...o, label: 'Low Pass' } : o);
  studio.answers++;
  view.update({ studio, live });
  view.click('← Back to preview');
  assert.equal(field({ 'aria-label': 'Group 1' }).props.value, 'Filters');
  assert.equal(view.button('Low Pass').props['aria-pressed'], true);
  assert.equal(view.button('Mac').props['aria-pressed'], true);
  assert.equal(sent.some(m => m.type === 'savesettings'), false);
  view.click('Undo move');
  assert.equal(field({ 'aria-label': 'Group 1' }).props.value, 'Basic');
  assert.ok(view.button('Low Pass'));
  assert.ok(view.button('Save family settings').props.disabled);
  view.close();
});

test('preview editing follows stable IDs across search, duplicate labels, hidden operators and file sources', () => {
  const { view, studio, live, sent, field, type } = preview();
  studio.snap.operators[1].source = 'folder';
  studio.snap.operators[1].id = 'folder:low';
  studio.snap.operators[1].label = 'Simple';
  live.config.tables.os_incompatible.low = { exclude: 1 };
  view.update({ studio, live });
  view.click('Labels');
  view.click('1 hidden');
  const input = { 'aria-label': 'Search OP Create' };
  type(input, 'bass');
  act(() => field({ 'aria-label': 'Select low' }).props.onDoubleClick());
  assert.equal(view.button('Next'), undefined);
  assert.deepEqual(sent.at(-1), { type: 'open', id: 'folder:low' });
  view.click('← Back to preview');
  assert.equal(field(input).props.value, 'bass');
  view.click('Show the file');
  assert.deepEqual(sent.at(-1), { type: 'locate', id: 'folder:low' });
  view.click('Edit operator');
  studio.snap.operators[1].words = '';
  view.update({ studio, live });
  view.click('← Back to preview');
  assert.equal(field(input).props.value, '');
  assert.equal(field({ 'aria-label': 'Select low' }).props['aria-pressed'], true);
  assert.equal(view.button('Labels').props['aria-selected'], true);
  view.click('Done');
  assert.equal(view.button('Edit operator'), undefined);
  view.close();
});

test('a late edit reply reveals the returning operator unless the user has entered a new search', () => {
  for (const next of ['', 'simple']) {
    const { view, studio, live, field, type } = preview();
    const search = { 'aria-label': 'Search OP Create' };
    type(search, 'bass');
    view.click('Low');
    view.click('Edit operator');
    type({ 'aria-label': 'Search words' }, 'vocal');
    act(() => field({ 'aria-label': 'Search words' }).props.onBlur());
    view.click('← Back to preview');
    assert.equal(field(search).props.value, 'bass');
    if (next) type(search, next);
    studio.snap.operators = studio.snap.operators.map(o => o.type === 'low' ? { ...o, words: 'vocal' } : o);
    studio.answers++;
    view.update({ studio, live });
    assert.equal(field(search).props.value, next);
    if (!next) assert.equal(view.button('Low').props['aria-pressed'], true);
    else assert.equal(view.button('Low'), undefined);
    view.close();
  }
});

test('clearing the only group override reveals the selected operator when ungrouped entries are hidden', t => {
  const { view, studio, live, field } = preview();
  const original = globalThis.window;
  globalThis.window = { ...original, innerWidth: 360, innerHeight: 420 };
  document.documentElement.clientWidth = 350;
  t.after(() => { globalThis.window = original; delete document.documentElement.clientWidth; });
  live.config.settings.show_ungrouped = '0';
  view.update({ studio, live });
  view.click('Extra');
  view.click('Edit operator');
  const input = field({ 'aria-label': 'Group' });
  const currentTarget = { getBoundingClientRect: () => ({ top: 370, bottom: 400, left: 20, right: 330 }) };
  act(() => input.props.onChange({ currentTarget, target: { value: '' } }));
  const suggestions = field({ className: 'suggestions' });
  assert.equal(suggestions.props.style.bottom, 52);
  act(() => input.props.onKeyDown({ key: 'ArrowUp', preventDefault() {} }));
  assert.equal(textOf(suggestions.findByProps({ className: 'active' })), 'Fixed');
  act(() => input.props.onBlur());
  view.click('← Back to preview');
  studio.snap.operators = studio.snap.operators.map(o => o.type === 'extra' ? { ...o, group: '' } : o);
  studio.answers++;
  view.update({ studio, live });
  assert.equal(view.button('2 hidden').props['aria-pressed'], true);
  assert.equal(view.button('Extra').props['aria-pressed'], true);
  view.click('2 hidden');
  assert.equal(view.button('Extra'), undefined);
  view.close();
});

function actions(view, type) {
  const opener = { focus() {} };
  const row = view.root.findByProps({ 'aria-label': 'Select ' + type });
  act(() => row.props.onContextMenu({ currentTarget: opener, preventDefault() {}, clientX: 120, clientY: 210 }));
  const menu = view.root.findByProps({ 'aria-label': 'Actions for ' + type });
  const item = name => menu.findAllByProps({ role: 'menuitem' }).find(b => b.children[0] === name);
  return {
    item,
    click(name) {
      const option = item(name);
      assert.ok(option && !option.props.disabled, name);
      act(() => option.props.onClick());
      assert.equal(view.root.findAllByProps({ role: 'menu' }).length, 0);
    },
  };
}

function renamedPreview(ctx, from = 'simple', to = 'synth', settingsBefore = ctx.live.stamp) {
  const { view, studio, live } = ctx;
  const id = 'embedded:' + to, oldId = 'embedded:' + from;
  const next = structuredClone(live);
  next.stamp = 'after-' + to;
  const tables = next.config.tables;
  tables.group_mapping.Basic = [to];
  tables.os_incompatible = { [to]: tables.os_incompatible[from] };
  studio.snap = { ...studio.snap, renamed: { oldId, id, from, to, settingsBefore },
    operators: studio.snap.operators.map(op => op.id === oldId ? { ...op, id, type: to } : op) };
  view.update({ studio, live: next });
  ctx.live = next;
}

test('right-click rename keeps the draft, compatibility rule, manual order and local move history', () => {
  const ctx = preview();
  const { view, studio, field, sent, live } = ctx;
  studio.snap.canRename = true;
  studio.snap.family = 'Wave';
  view.update({ studio, live });
  view.click('Mac');
  act(() => field({ 'aria-label': 'Move Filters left' }).props.onClick());
  act(() => field({ 'aria-label': 'Move Basic left' }).props.onClick());
  actions(view, 'simple').click('Rename type…');
  const input = view.root.findByType('form').findByType('input');
  act(() => input.props.onChange({ target: { value: 'synth' } }));
  act(() => view.root.findByType('form').props.onSubmit({ preventDefault() {} }));
  studio.renamePlan = { ...sent[0], stamp: 'rename-check', masters: [], copies: [], stubs: [], files: [],
    repack: [], groups: 1, rules: 1, shortcuts: 0 };
  view.update({ studio, live });
  view.click('Rename type');
  assert.equal(sent.at(-1).stamp, 'rename-check');
  assert.ok(sent.every(m => m.type === 'rename'));
  renamedPreview(ctx);
  assert.equal(field({ 'aria-label': 'Select synth' }).props['aria-pressed'], true);
  assert.equal(view.button('Mac').props['aria-pressed'], true);
  assert.equal(view.button('Rename type'), undefined);
  assert.equal(field({ 'data-chip': 'synth' }).props['data-chip'], 'synth');
  view.click('Undo move');
  assert.equal(field({ 'aria-label': 'Group 1' }).props.value, 'Filters');
  view.click('Save family settings');
  const save = sent.at(-1);
  assert.equal(save.stamp, 'after-synth');
  assert.deepEqual(save.config.tables.group_mapping, { Filters: ['low'], Basic: ['synth'] });
  assert.deepEqual(save.config.tables.os_incompatible, { synth: { windows: 1, mac: 0, exclude: 0 } });
  assert.equal(save.config.settings.my_custom_key, 'custom');
  view.close();
});

test('an open preview editor follows renames and TD undo through Previous and Next', () => {
  const ctx = preview();
  const { view, studio, field, sent } = ctx;
  studio.snap.canRename = true;
  view.click('Simple');
  view.click('Edit operator');
  view.click('Rename type…');
  assert.ok(view.button('Review rename'));
  renamedPreview(ctx);
  assert.equal(view.button('Review rename'), undefined);
  assert.ok(field({ 'aria-label': 'Operator synth' }));
  assert.equal(sent.at(-1).id, 'embedded:synth');
  view.click('Next');
  assert.ok(field({ 'aria-label': 'Operator low' }));
  view.click('Previous');
  assert.ok(field({ 'aria-label': 'Operator synth' }));
  renamedPreview(ctx, 'synth', 'simple');
  assert.ok(field({ 'aria-label': 'Operator simple' }));
  view.click('← Back to preview');
  assert.equal(field({ 'aria-label': 'Select simple' }).props['aria-pressed'], true);
  assert.ok(view.button('Save family settings').props.disabled);
  view.close();
});

test('rename clears only searches that hide the selected type and keeps an unrelated callback conflict stale', () => {
  const ctx = preview();
  const { view, studio, live, field, type } = ctx;
  studio.snap.operators[0].label = 'Lead';
  view.update({ studio, live });
  act(() => field({ 'aria-label': 'Move Filters left' }).props.onClick());
  const search = { 'aria-label': 'Search OP Create' };
  type(search, 'simple');
  view.click('Lead');
  renamedPreview(ctx, 'simple', 'synth', 'changed-by-callback');
  assert.equal(field(search).props.value, '');
  assert.equal(view.button('Lead').props['aria-pressed'], true);
  assert.ok(view.button('Save family settings').props.disabled);
  assert.ok(textOf(view.root).includes('This data changed in TouchDesigner'));
  type(search, 'lead');
  renamedPreview(ctx, 'synth', 'simple');
  assert.equal(field(search).props.value, 'lead');
  view.close();
});

test('right-click targets the clicked operator and opens the requested tab without creating an instance', () => {
  const { view, sent, field, studio, live } = preview();
  view.click('Simple');
  for (const [label, id] of [['Parameters', 'parameters'], ['Shortcuts & state', 'manifest'], ['Copies', 'copies']]) {
    actions(view, 'low').click(label);
    assert.equal(field({ id: 'tab-' + id }).props['aria-selected'], true);
    assert.equal(sent.at(-1).id, 'embedded:low');
    assert.equal(sent.at(-1).type, id === 'manifest' ? 'manifest' : 'open');
    view.click('← Back to preview');
    assert.equal(view.button('Low').props['aria-pressed'], true);
  }
  actions(view, 'simple').click('Show in TouchDesigner');
  assert.deepEqual(sent.at(-1), { type: 'locate', id: 'embedded:simple' });
  actions(view, 'extra').click('Copy operator type');
  assert.deepEqual(sent.at(-1), { type: 'copy', text: 'extra' });
  assert.ok(view.button('Save family settings').props.disabled);
  assert.ok(sent.every(m => ['open', 'manifest', 'locate', 'copy'].includes(m.type)));
  studio.link = 'lost';
  view.update({ studio, live });
  const popup = actions(view, 'high');
  assert.ok(popup.item('Parameters').props.disabled);
  assert.ok(popup.item('Show in TouchDesigner').props.disabled);
  studio.snap.operators = studio.snap.operators.filter(o => o.type !== 'high');
  view.update({ studio, live });
  assert.equal(view.root.findAllByProps({ role: 'menu' }).length, 0);
  view.close();
});

test('preview actions use the internal compatibility name, preserve existing rules and keep group edits', () => {
  const { view, sent, studio, live, field } = preview();
  studio.snap.operators[0].menu = { key: 'simple', name: 'wave_simple', label: 'Sine', category: '' };
  view.update({ studio, live });
  act(() => field({ 'aria-label': 'Move Filters left' }).props.onClick());
  const menu = actions(view, 'simple');
  assert.ok(menu.item('Edit rule for simple'));
  menu.click('Add compatibility rule');
  assert.equal(view.button('Compatibility').props['aria-selected'], true);
  assert.equal(field({ 'aria-label': 'Operator name 2' }).props.value, 'wave_simple');
  actions(view, 'simple').click('Edit compatibility rule');
  assert.equal(view.root.findAllByProps({ 'data-rule': 2 }).length, 0);
  actions(view, 'simple').click('Arrange groups');
  assert.equal(field({ 'aria-label': 'Group 1' }).props.value, 'Filters');
  assert.deepEqual(sent, []);
  view.click('Save family settings');
  assert.deepEqual(Object.keys(sent[0].config.tables.group_mapping), ['Filters', 'Basic']);
  assert.deepEqual(sent[0].config.tables.os_incompatible, {
    ...live.config.tables.os_incompatible, wave_simple: { windows: 1, mac: 1, exclude: 0 },
  });
  view.close();
});

test('selection on any tab supports source lookup, read-only details and disconnected previews', () => {
  const { view, studio, live, sent } = preview();
  view.click('Menu');
  view.click('OP Create preview');
  view.click('Simple');
  view.click('Show in TouchDesigner');
  assert.deepEqual(sent, [{ type: 'locate', id: 'embedded:simple' }]);
  studio.snap.operators[0].locked = 'Invalid manifest';
  view.update({ studio, live });
  view.click('View operator');
  assert.ok(view.root.findByProps({ 'aria-label': 'Label' }).props.disabled);
  view.click('← Back to preview');
  studio.link = 'lost';
  view.update({ studio, live });
  assert.ok(view.button('View operator').props.disabled);
  assert.ok(view.button('Show in TouchDesigner').props.disabled);
  assert.ok(view.button('Save family settings').props.disabled);
  view.close();
});

test('open the assigned callbacks DAT from Menu without saving or discarding a draft', () => {
  const { view, studio, live, sent, type, field } = setup();
  studio.snap.callbacks = { path: '/Wave/actions', target: 'selected-dat' };
  view.update({ studio, live });
  view.click('Menu');
  type({ 'aria-label': 'Callback 1' }, 'onNewWave');
  view.click('Edit callbacks');
  assert.deepEqual(sent, [{ type: 'editcallbacks', path: '/Wave/owner', target: 'selected-dat' }]);
  view.click('/Wave/actions');
  assert.deepEqual(sent[1], { type: 'locate', path: '/Wave/actions' });
  view.update({ studio: { ...studio, link: 'lost' }, live });
  assert.ok(view.button('Edit callbacks').props.disabled);
  view.update({ studio: { ...studio, snap: { ...studio.snap, callbacks: { problem: 'Choose a DAT.' } } }, live });
  assert.equal(view.button('Edit callbacks'), undefined);
  view.click('Show family');
  assert.deepEqual(sent[2], { type: 'locate', path: '/Wave/owner' });
  assert.equal(field({ 'aria-label': 'Callback 1' }).props.value, 'onNewWave');
  view.close();
});

test('a menu callback previews the server comments, requires confirmation and leaves the assignment in the form', () => {
  const { view, studio, live, sent, field, type } = setup();
  const templates = { menu: "def {name}(info):\n    # info['item'] is the clicked label.\n    pass",
    shortcut: 'def {name}(info):\n    # Selected operator\n    pass' };
  const dat = { path: '/Wave/actions', target: 'abc', stamp: 'first', manual: false, issue: '', names: ['onWave'], templates };
  studio.snap.callbacks = dat;
  view.update({ studio, live });
  view.click('Menu');
  const name = { 'aria-label': 'Callback 1' };
  const add = 'Add definition…';
  assert.ok(!view.button(add));
  type(name, 'onPause()');
  assert.ok(!view.button(add));
  type(name, 'onPause');
  view.click(add);
  assert.equal(textOf(view.root.findByType('pre')), templates.menu.replace('{name}', 'onPause'));
  view.click('Cancel');
  assert.equal(sent.length, 0);
  view.click(add);
  studio.snap.callbacks = { ...dat, stamp: 'updated' };
  view.update({ studio, live });
  assert.ok(view.button('Add and edit').props.disabled);
  view.click('Cancel');
  view.click(add);
  view.click('Add and edit');
  assert.deepEqual(sent, [{ type: 'definecallback', path: '/Wave/owner', target: 'abc',
    stamp: 'updated', name: 'onPause', copy: false, kind: 'menu' }]);
  studio.snap.callbacks = { ...dat, stamp: 'after', names: [...dat.names, 'onPause'] };
  view.update({ studio, live });
  assert.ok(!view.button(add));
  assert.equal(field(name).props.value, 'onPause');
  view.click('Save family settings');
  assert.equal(sent[1].type, 'savesettings');
  assert.equal(sent[1].config.family_info.PopMenu[0].callback, 'onPause');
  view.close();
});

test('a Studio COMP without templates still previews and requests the original definition', () => {
  const { view, studio, live, sent } = setup();
  studio.snap.callbacks = { path: '/Wave/actions', target: 'abc', stamp: 'old', manual: false, issue: '', names: [] };
  view.update({ studio, live });
  view.click('Menu');
  view.click('Add definition…');
  assert.equal(textOf(view.root.findByType('pre')), 'def onWave(info):\n    pass');
  view.click('Add and edit');
  assert.deepEqual(sent, [{ type: 'definecallback', path: '/Wave/owner', target: 'abc',
    stamp: 'old', name: 'onWave', copy: false }]);
  view.close();
});

test('a syntax issue allows opening the DAT but blocks adding a definition', () => {
  const { view, studio, live, sent } = setup();
  studio.snap.callbacks = { path: '/Wave/actions', target: 'abc', stamp: 'broken', manual: false,
    issue: 'Fix line 2.', names: [] };
  view.update({ studio, live });
  view.click('Menu');
  assert.ok(!view.button('Add definition…'));
  view.click('Edit callbacks');
  assert.equal(sent[0].type, 'editcallbacks');
  view.close();
});

test('family controls and menu data round-trip together, preserving custom keys and group order', () => {
  const { view, live, sent, type, field } = setup();
  assert.ok(field({ 'aria-label': 'Family color' }).props.disabled);
  type({ id: 'edit-family-name' }, 'Tides');
  type({ id: 'edit-family-version' }, '0.2.0');
  view.click('Menu');
  type({ id: 'summary' }, 'New summary');
  type({ 'aria-label': 'Callback 1' }, 'onNewWave');
  view.click('Groups');
  act(() => field({ 'aria-label': 'Move group 2 up' }).props.onClick());
  view.click('Edit as text');
  type({ 'aria-label': 'Operator types 1' }, 'low, high');
  view.click('Labels');
  type({ 'aria-label': 'Replace with 1' }, '');
  view.click('Compatibility');
  type({ 'aria-label': 'Operator name 1' }, 'complex');
  view.click('Save family settings');
  const [message] = sent;
  assert.equal(message.type, 'savesettings');
  assert.equal(message.stamp, 'before');
  assert.equal(message.path, '/Wave/owner');
  assert.equal(message.values.Family, 'Tides');
  assert.equal(message.values.Version, '0.2.0');
  assert.deepEqual(message.config.family_info, { summary: 'New summary', vendor: 9,
    PopMenu: [{ label: 'Action', callback: 'onNewWave', icon: 'fx' }] });
  assert.deepEqual(message.config.settings, live.config.settings);
  assert.deepEqual(Object.entries(message.config.tables.group_mapping), [['Filters', ['low', 'high']], ['Basic', ['simple']]]);
  assert.deepEqual(message.config.tables.label_replacements, { old: '' });
  assert.deepEqual(message.config.tables.os_incompatible, { complex: live.config.tables.os_incompatible.simple });
  view.close();
});

test('preview imports only supplied sections, rejects malformed data and waits for Save', () => {
  const { view, live, sent, type, field } = setup();
  view.click('Import / export JSON');
  const input = { 'aria-label': 'Family config JSON' };
  assert.deepEqual(JSON.parse(field(input).props.value), live.config);
  type(input, '{"family_info":{"PopMenu":[null]}}');
  view.click('Import into form');
  assert.match(field({ role: 'alert' }).children.join(''), /PopMenu/);
  type(input, '{"tables":{"replace_index":{"TD":"TDX"}}}');
  view.click('Import into form');
  assert.equal(sent.length, 0);
  view.click('Save family settings');
  assert.deepEqual(sent[0].config, { ...live.config,
    tables: { ...live.config.tables, label_replacements: { TD: 'TDX' } } });
  view.close();
});

test('a callback import while JSON is open cannot be overwritten by the preview', () => {
  const { view, live, studio, sent, field } = setup();
  view.click('Import / export JSON');
  view.update({ studio, live: { ...live, stamp: 'after', values: { ...live.values, Version: '1.0.0' } } });
  view.click('Import into form');
  assert.ok(view.button('Save family settings').props.disabled);
  assert.equal(sent.length, 0);
  view.click('Reload');
  assert.equal(field({ id: 'edit-family-version' }).props.value, '1.0.0');
  view.close();
});

test('reject duplicate group names instead of silently losing rows', () => {
  const { view, type, sent, field } = setup();
  view.click('Groups');
  type({ 'aria-label': 'Group 2' }, 'Basic');
  view.click('Save family settings');
  assert.equal(sent.length, 0);
  assert.match(field({ role: 'alert' }).children.join(''), /twice/);
  view.close();
});

test('moving an older package to an Info COMP requires a clean draft and explicit confirmation', () => {
  const { view, studio, live, sent, type } = setup();
  const action = 'Move data to TDXFam_Info…';
  view.update({ studio, live: { ...live, info: '/Wave/owner', moveTo: '/Wave/TDXFam_Info' } });
  view.click(action);
  assert.equal(sent.length, 0);
  view.click('Move and verify data');
  assert.deepEqual(sent, [{ type: 'moveinfo', path: '/Wave/owner', stamp: live.stamp }]);
  type({ id: 'edit-family-name' }, 'Tides');
  assert.equal(view.button(action).props.disabled, true);
  view.close();
});
