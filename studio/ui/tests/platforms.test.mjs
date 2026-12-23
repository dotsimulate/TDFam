import test from 'node:test';
import assert from 'node:assert/strict';
import { act } from 'react-test-renderer';
import { component, exportsOf, mount } from './components.mjs';

const { buildMenu } = exportsOf('opCreate.ts');
const { listingOf, systemsOf } = exportsOf('listing.ts');
const FamilySettings = component('FamilySettings');
const OperatorPage = component('OperatorPage');

const op = (type, fields = {}) => ({ id: 'embedded:' + type, type, source: 'embedded', label: type, derivedLabel: type,
  group: '', derivedGroup: '', summary: '', words: '', link: '', version: '1.0.0', help: null, storedIn: '', file: '',
  locked: '', problems: [], details: [], previous: false, ...fields });
const draft = { groups: [], labels: [], settings: {}, systems: [] };

test('the family, an operator or its rule turns a platform off, and nothing turns it back on', () => {
  const ops = [op('one'), op('two', { windows: '0', mac: '1' }), op('three', { windows: '1', mac: '1' })];
  const show = (extra, platform) =>
    Object.fromEntries(buildMenu(ops, { ...draft, ...extra }, platform).items.map(item => [item.op.type, item.disabled]));
  assert.deepEqual(show({}, 'windows'), { one: '', two: 'Unavailable on Windows', three: '' });
  assert.deepEqual(show({}, 'mac'), { one: '', two: '', three: '' });
  const family = { info: { os_compatible: { windows: 1, mac: 0 } } };
  assert.deepEqual(show(family, 'mac'), { one: 'Unavailable on Mac', two: 'Unavailable on Mac', three: 'Unavailable on Mac' });
  assert.deepEqual(show(family, 'windows'), { one: '', two: 'Unavailable on Windows', three: '' });
  const rules = { systems: [['three', { mac: 0 }], ['two', { windows: 1 }]] };
  assert.deepEqual(show(rules, 'mac'), { one: '', two: '', three: 'Unavailable on Mac' });
  assert.equal(show(rules, 'windows').two, 'Unavailable on Windows');
});

test('the website says Windows or macOS for a family limited to one, until the listing names its own', () => {
  const family = info => ({ ...draft, values: { Family: 'Wave' }, color: '#3e63dd', info });
  const os = info => listingOf({ operators: [], build: '' }, family(info)).requires.os;
  assert.equal(os({}), undefined);
  assert.equal(os({ os_compatible: { windows: 1, mac: 1 } }), undefined);
  assert.equal(os({ os_compatible: { mac: 0 } }), 'Windows');
  assert.equal(os({ os_compatible: { windows: 0, mac: 1 } }), 'macOS');
  assert.equal(os({ os_compatible: { mac: 0 }, listing: { os: 'Windows and macOS' } }), 'Windows and macOS');
  assert.equal(systemsOf({})[0][1], 'Not set');
  assert.equal(systemsOf({ os_compatible: { mac: 0 } })[0][1], 'Windows, from Compatibility');
});

test('the website hears which operators run on one platform, unless the whole family does', () => {
  const operators = [op('both'), op('own', { mac: '0' }), op('rule', { summary: 'Ruled.' }), op('never', { windows: '0', mac: '0' })];
  const listed = info => Object.fromEntries(listingOf({ operators, platform: 'mac', build: '' }, { ...draft, values: { Family: 'Wave' },
    color: '#3e63dd', info, systems: [['rule', { windows: 0, mac: 1, exclude: 0 }]] }).groups[0].ops.map(o => [o.label, o.os]));
  assert.deepEqual(listed({}), { both: undefined, own: 'Windows', rule: 'macOS', never: undefined });
  assert.deepEqual(listed({ os_compatible: { mac: 0 } }), { both: undefined, own: undefined, rule: undefined, never: undefined });
});

test('a family runs on both platforms until one is turned off, and only then is the flag written', () => {
  const sent = [];
  const studio = { snap: { path: '/Wave/owner', families: ['Wave'], groups: [], operators: [op('one')] }, link: 'open',
    answers: 0, send: msg => !!sent.push(msg), clearNotice() {}, setComparison() {}, setMarked() {} };
  const live = { stamp: 'before', locked: [], info: '/Wave/TDXFam_Info',
    values: { Family: 'Wave', Version: '0.1.0', Colorr: 0.3, Colorg: 0.2, Colorb: 0.7, Opcomp: '/Wave/operators', Opfolder: '', Index: -1 },
    config: { family_info: { summary: 'Waves', vendor: 9 }, settings: {},
      tables: { group_mapping: {}, label_replacements: {}, os_incompatible: {} } } };
  const view = mount(FamilySettings, { studio, live });
  view.click('Compatibility');
  const box = name => view.root.findByProps({ 'aria-label': 'Family runs on ' + name });
  const set = (name, checked) => act(() => box(name).props.onChange({ target: { checked } }));
  assert.ok(box('Windows').props.checked && box('Mac').props.checked);
  set('Mac', false);
  assert.equal(box('Mac').props.checked, false);
  assert.equal(view.button('Save family settings').props.disabled, false);
  set('Windows', false);
  set('Mac', true);
  view.click('Save family settings');
  assert.deepEqual(sent[0].config.family_info, { summary: 'Waves', vendor: 9, os_compatible: { windows: 0, mac: 1 } });
  view.close();
});

test('a family with both platforms back on saves without the flag', () => {
  const sent = [];
  const studio = { snap: { path: '/Wave/owner', families: ['Wave'], groups: [], operators: [op('one')] }, link: 'open',
    answers: 0, send: msg => !!sent.push(msg), clearNotice() {}, setComparison() {}, setMarked() {} };
  const live = { stamp: 'before', locked: [], info: '/Wave/TDXFam_Info',
    values: { Family: 'Wave', Version: '0.1.0', Colorr: 0.3, Colorg: 0.2, Colorb: 0.7, Opcomp: '/Wave/operators', Opfolder: '', Index: -1 },
    config: { family_info: { summary: 'Waves', os_compatible: { windows: 1, mac: 0 } }, settings: {},
      tables: { group_mapping: {}, label_replacements: {}, os_incompatible: {} } } };
  const view = mount(FamilySettings, { studio, live });
  view.click('Compatibility');
  const box = name => view.root.findByProps({ 'aria-label': 'Family runs on ' + name });
  assert.equal(box('Mac').props.checked, false);
  act(() => box('Mac').props.onChange({ target: { checked: true } }));
  view.click('Save family settings');
  assert.deepEqual(sent[0].config.family_info, { summary: 'Waves' });
  view.close();
});

test('an operator has its own two flags, sent as edits with the value the page showed', () => {
  const sent = [];
  const operator = op('tone', { mac: '0', windows: '1' });
  const studio = { snap: { path: '/Wave/owner', family: 'Wave', groups: [], operators: [operator] }, link: 'open', answers: 0,
    send: msg => !!sent.push(msg), edit: edits => sent.push(edits), clearNotice() {}, setComparison() {}, setMarked() {}, setRemoval() {} };
  const page = { studio, operator, tab: 'details', setTab() {}, onStep() {}, onBack() {} };
  const view = mount(OperatorPage, page);
  const box = name => view.root.findByProps({ 'aria-label': 'Runs on ' + name });
  assert.equal(box('Windows').props.checked, true);
  assert.equal(box('Mac').props.checked, false);
  act(() => box('Mac').props.onChange({ target: { checked: true } }));
  act(() => box('Windows').props.onChange({ target: { checked: false } }));
  assert.deepEqual(sent.filter(Array.isArray), [
    [{ id: operator.id, field: 'mac', value: '1', expected: '0' }],
    [{ id: operator.id, field: 'windows', value: '0', expected: '1' }]]);
  // A row from before the flags existed reads as both on
  view.update({ ...page, operator: op('old') });
  assert.ok(box('Windows').props.checked && box('Mac').props.checked);
  studio.link = 'lost';
  view.update({ ...page, operator: op('old') });
  assert.ok(box('Mac').props.disabled);
  view.close();
});
