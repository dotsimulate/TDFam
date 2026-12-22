import test from 'node:test';
import assert from 'node:assert/strict';
import { act } from 'react-test-renderer';
import { component, exportsOf, mount, textOf } from './components.mjs';

const { parseColor, toHsv, fromHsv } = exportsOf('color.ts');
const { listingOf, missingFrom, shopOf } = exportsOf('listing.ts');
const { nameProblem } = exportsOf('NewFamily.tsx');
const ColorField = component('ColorField');
const FamilySettings = component('FamilySettings');
const OperatorTable = component('OperatorTable');

const op = (type, fields = {}) => ({ id: 'embedded:' + type, type, source: 'embedded', label: '', derivedLabel: type, group: '', derivedGroup: '',
  summary: '', words: '', link: '', version: '1.0.0', help: null, storedIn: '', file: '', locked: '', problems: [], details: [], previous: false, ...fields });
const family = (info = {}, fields = {}) => ({ values: { Family: 'Wave' }, color: '#3e63dd', info, groups: [], labels: [], systems: [], settings: {}, ...fields });

test('colors are read as hex or as the values of a Color parameter', () => {
  for (const [text, hex] of [['#7FD1FF', '#7fd1ff'], ['7fd1ff', '#7fd1ff'], ['#fa0', '#ffaa00'], ['1 0.5 0', '#ff8000'], ['(1.0, 0.5, 0.0)', '#ff8000'], ['255, 128, 0', '#ff8000']])
    assert.equal(parseColor(text), hex, text);
  for (const bad of ['', 'red', '1 0.5', '1 2 300', '-1 0 0']) assert.equal(parseColor(bad), '', bad);
});

test('the picker gives back every color it is given', () => {
  for (let i = 0; i < 4096; i++) {
    const hex = '#' + [i >> 8, (i >> 4) & 15, i & 15].map(v => (v * 17).toString(16).padStart(2, '0')).join('');
    assert.equal(fromHsv(toHsv(hex)), hex);
  }
});

test('pick a color by hue, area and keyboard, and keep the hue while the color is grey', () => {
  let value = '';
  const props = () => ({ value, none: 'Template', onChange: next => { value = next; } });
  const view = mount(ColorField, props());
  const find = label => view.root.find(node => typeof node.type === 'string' && node.props['aria-label'] === label);
  const then = action => { act(action); view.update(props()); };
  then(() => find('Pick any color').props.onClick());
  assert.equal(value, '', 'opening the picker sets nothing');
  const area = { getBoundingClientRect: () => ({ left: 0, top: 0, width: 100, height: 100 }), setPointerCapture() {}, hasPointerCapture: () => true };
  then(() => find('Saturation and brightness').props.onPointerDown({ button: 0, pointerId: 1, currentTarget: area, clientX: 100, clientY: 0 }));
  then(() => find('Hue').props.onChange({ target: { value: '120' } }));
  assert.equal(value, '#00ff00');
  then(() => find('Saturation and brightness').props.onPointerMove({ pointerId: 1, currentTarget: area, clientX: -20, clientY: 50 }));
  assert.equal(value, '#808080');
  assert.equal(find('Hue').props.value, 120);
  then(() => find('Saturation and brightness').props.onPointerMove({ pointerId: 1, currentTarget: area, clientX: 100, clientY: 0 }));
  assert.equal(value, '#00ff00');
  then(() => find('Saturation and brightness').props.onKeyDown({ key: 'ArrowDown', shiftKey: true, preventDefault() {} }));
  assert.equal(value, '#00e600');
  then(() => find('Family color').props.onChange({ target: { value: '1 0.5 0' } }));
  then(() => find('Family color').props.onBlur());
  assert.equal(value, '#ff8000');
  then(() => view.button('Template').props.onClick());
  assert.equal(value, '');
  view.close();
});

test('a family name is taken whatever its case', () => {
  assert.match(nameProblem('DEMO', ['Demo']), /already has a family Demo/);
  assert.equal(nameProblem('Demo2', ['Demo']), '');
});

test('a listing has the menu as users see it, and leaves out what is not known', () => {
  const operators = [op('low', { label: 'Old Low', group: 'Filters', summary: 'Cuts\n highs.' }), op('sine'), op('saw', { summary: 'A saw.' }), op('wip')];
  const bare = listingOf({ operators, platform: 'windows', build: '2023.12370' }, family({ summary: ' Waves ' }, {
    groups: [['Sources', 'saw, sine'], ['Empty', '']], labels: [['Old ', '']], systems: [['wip', { windows: 1, mac: 1, exclude: 1 }]],
    settings: { sort_within_group: 'custom' } }));
  assert.deepEqual(bare, { tdxfam_listing: 1, name: 'Wave', tab: 'Wave', tagline: 'Waves', color: '#3e63dd', creator: {},
    requires: { td: 'TouchDesigner 2023.12370 or newer' }, access: {}, links: {}, tags: [], groups: [
      { name: 'Sources', ops: [{ label: 'saw', summary: 'A saw.' }, { label: 'sine' }] },
      { name: 'Filters', ops: [{ label: 'Low', summary: 'Cuts highs.' }] }] });
  for (const exclude_behavior of ['hide', 'disable']) {
    const { groups } = listingOf({ operators, build: '' }, family({}, { systems: [['wip', { windows: 1, mac: 1, exclude: 1 }]], settings: { exclude_behavior } }));
    assert.ok(!JSON.stringify(groups).includes('wip'), exclude_behavior);
  }
});

test('a support page is only listed as the shop if it is a Patreon page', () => {
  assert.equal(shopOf({ support_url: 'https://discord.gg/x' }), '');
  assert.equal(shopOf({ support_url: 'https://example.com/patreon.com/' }), '');
  assert.equal(shopOf({ support_url: 'https://www.patreon.com/x' }), 'https://www.patreon.com/x');
  const links = info => listingOf({ operators: [], build: '' }, family(info)).links;
  assert.deepEqual(links({ support_url: 'https://patreon.com/x' }), { patreon: 'https://patreon.com/x' });
  assert.deepEqual(links({ support_url: 'https://patreon.com/x', listing: { support: 'https://shop.example' } }), { store: 'https://shop.example' });
  assert.equal(missingFrom(family()).length, 3);
  assert.deepEqual(missingFrom(family({ summary: 'x', listing: { creator: 'A', website: 'https://x' } })), []);
});

test('listing details are saved with the family, and Copy listing copies the draft on screen', () => {
  const sent = [];
  const studio = { snap: { path: '/Wave/owner', families: ['Wave'], groups: [], operators: [op('sine')], build: '2023.12370' }, link: 'open', answers: 0,
    send: msg => !!sent.push(msg), clearNotice() {} };
  const live = { stamp: 's', locked: [], info: '/Wave/TDXFam_Info',
    values: { Family: 'Wave', Version: '0.1.0', Colorr: 0.2, Colorg: 0.4, Colorb: 0.8, Opcomp: '/Wave/operators', Opfolder: '' },
    config: { family_info: { summary: 'Waves', vendor: 9 }, settings: {}, tables: { group_mapping: {}, label_replacements: {}, os_incompatible: {} } } };
  const view = mount(FamilySettings, { studio, live });
  view.click('Website');
  act(() => view.root.findByProps({ id: 'listing-creator' }).props.onChange({ target: { value: 'Ada' } }));
  view.click('Copy listing');
  const copied = sent.pop();
  assert.equal(copied.type, 'copy');
  assert.deepEqual(JSON.parse(copied.text).creator, { name: 'Ada' });
  assert.equal(JSON.parse(copied.text).color, '#3366cc');
  const status = () => view.root.findAllByProps({ role: 'status' }).map(textOf).join(' ');
  assert.match(status(), /Copied\..*Still empty: a download or store link\./);
  view.click('Open the website');
  assert.deepEqual(sent.pop(), { type: 'list' });
  act(() => view.root.findByProps({ id: 'listing-website' }).props.onChange({ target: { value: 'https://x.dev' } }));
  assert.doesNotMatch(status(), /Copied|Still empty/);
  assert.equal(view.button('Open the website'), undefined, 'the clipboard has an older listing');
  const save = view.root.findAllByType('button').find(b => /main/.test(b.props.className ?? ''));
  act(() => save.props.onClick());
  assert.deepEqual(sent.pop().config.family_info, { summary: 'Waves', vendor: 9, listing: { creator: 'Ada', website: 'https://x.dev' } });
  view.close();
});

test('tips stay out of the way until they are asked for, and explain the file marks only if there are any', () => {
  const studio = { snap: { groups: [], operators: [] }, answers: 0, link: 'open', send() {}, clearNotice() {}, edit() {} };
  const props = operators => ({ studio: { ...studio, snap: { groups: [], operators } }, shown: operators, onOpen() {}, query: '', setQuery() {}, filter: 'all', setFilter() {} });
  const view = mount(OperatorTable, props([op('a')]));
  const text = () => textOf(view.root);
  assert.doesNotMatch(text(), /Escape puts/);
  view.click('Tips');
  assert.match(text(), /Escape puts/);
  assert.doesNotMatch(text(), /Beside a file/);
  view.update(props([op('a', { source: 'folder', fileStatus: { state: 'same', text: 'Files unchanged' } })]));
  assert.match(text(), /Beside a file/);
  view.close();
});

test('Set group puts ticked operators on the Groups page, and waits while the settings have a draft', () => {
  const sent = [];
  const operators = [op('a', { group: 'Own' }), op('b'), op('c')];
  const studio = { snap: { groups: ['Own', 'New'], operators }, answers: 0, link: 'open', send() {}, clearNotice() {}, edit: (...args) => sent.push(args) };
  const props = unsaved => ({ studio, unsaved, shown: operators, onOpen() {}, query: '', setQuery() {}, filter: 'all', setFilter() {} });
  const view = mount(OperatorTable, props(false));
  const tick = type => act(() => view.root.findByProps({ 'aria-label': 'Select ' + type }).props.onChange());
  const setGroup = () => view.root.findAll(n => typeof n.type !== 'string' && n.props.name === 'Set group')[0];
  tick('a'); tick('b');
  act(() => setGroup().props.onSave('New'));
  view.click('Apply');
  assert.deepEqual(sent.pop(), [[{ id: 'embedded:a', field: 'group', value: '', expected: 'Own' }], { group: 'New', ids: ['embedded:a', 'embedded:b'] }]);
  tick('b');
  act(() => setGroup().props.onSave('New'));
  view.click('Apply');
  assert.deepEqual(sent.pop(), [[], { group: 'New', ids: ['embedded:b'] }]);
  tick('c');
  act(() => setGroup().props.onSave('New'));
  view.update(props(true));
  assert.equal(setGroup(), undefined);
  assert.match(textOf(view.root), /Save or discard your settings/);
  view.click('Apply');
  assert.equal(sent.length, 0);
  act(() => view.root.findByProps({ 'aria-label': 'Add search words' }).props.onChange({ target: { value: 'x' } }));
  view.click('Apply');
  assert.deepEqual(sent.pop(), [[{ id: 'embedded:c', field: 'words', value: 'x', expected: '' }], undefined]);
  view.close();
});
