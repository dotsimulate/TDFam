import test from 'node:test';
import assert from 'node:assert/strict';
import { act } from 'react-test-renderer';
import { component, mount, textOf } from './components.mjs';

const RenameType = component('RenameType');
const OperatorPage = component('OperatorPage');

function fixture() {
  const operator = { id: 'embedded:custom', type: 'tone', label: 'My Tone', source: 'embedded',
    details: [], problems: [], group: '', words: '', summary: '', link: '', locked: '', help: null };
  const sent = [], closed = [];
  const studio = { snap: { path: '/Wave/owner', family: 'Wave', canRename: true, groups: [],
    operators: [operator, { id: 'folder:noise', type: 'Noise' }] }, link: 'open', answers: 0,
    send: msg => !!sent.push(msg), clearNotice() {}, setComparison() {}, setMarked() {}, setRemoval() {} };
  const props = { studio, operator, onClose: () => closed.push(true),
    draft: { groups: [['Sources', 'tone, future']], systems: [['delay', {}]] } };
  return { props, studio, sent, closed };
}

function dialog() {
  const ctx = fixture();
  const view = mount(RenameType, ctx.props);
  const input = () => view.root.findByType('input');
  const type = value => act(() => input().props.onChange({ target: { value } }));
  const submit = () => act(() => view.root.findByType('form').props.onSubmit({ preventDefault() {} }));
  const refresh = () => view.update(ctx.props);
  return { ...ctx, view, input, type, submit, refresh };
}

test('type rename checks format, case-insensitive duplicates and unsaved references before review', () => {
  const { view, type, submit, sent, closed } = dialog();
  for (const name of ['', 'tone', 'noise', 'future', 'delay', '../file', 'NewType', 'foo1', '123']) {
    type(name);
    assert.ok(view.button('Review rename').props.disabled, name);
    submit();
  }
  assert.deepEqual(sent, []);
  type('synth');
  assert.equal(view.button('Review rename').props.disabled, false);
  view.click('Cancel');
  assert.equal(closed.length, 1);
  assert.deepEqual(sent, []);
  view.close();
});

test('rename requires a matching review and sends only the reviewed identity and stamp', () => {
  const { view, studio, input, type, submit, sent, refresh } = dialog();
  type(' synth ');
  submit();
  const review = sent[0];
  assert.deepEqual(review, { type: 'rename', request: review.request, path: '/Wave/owner',
    id: 'embedded:custom', from: 'tone', to: 'synth' });
  assert.ok(input().props.disabled);
  studio.renamePlan = { ...review, request: 'unrelated' };
  refresh();
  assert.equal(view.button('Rename type'), undefined);
  const plan = { ...review, stamp: 'checked', files: [{ path: '/files/tone.tox', target: '/files/synth.tox' }],
    masters: [{ path: '/operators/custom', name: 'custom' }], previous: true, repack: ['/files/tone.tox'],
    copies: ['/placed/a'], stubs: ['/placed/b'], shortcuts: 2, groups: 1, rules: 1 };
  studio.renamePlan = plan;
  refresh();
  for (const part of ['synth.tox', 'Older versions', '1 placed copy', '1 stub', '2 shortcuts', '1 group entry',
    '1 compatibility rule', 'Other family edits', 'Previous master', '/operators/custom']) {
    assert.ok(textOf(view.root).includes(part), part);
  }
  view.click('Back');
  assert.equal(input().props.value, ' synth ');
  submit();
  assert.equal(view.button('Rename type'), undefined);
  studio.renamePlan = { ...plan, request: sent.at(-1).request, stamp: 'rechecked' };
  refresh();
  view.click('Rename type');
  assert.deepEqual(sent.at(-1), { ...review, request: sent.at(-1).request, confirmed: true, stamp: 'rechecked' });
  assert.ok(view.button('Cancel').props.disabled);
  studio.answeredRequest = sent.at(-1).request;
  studio.notice = { ok: false, text: 'The file changed in TouchDesigner.' };
  refresh();
  assert.equal(input().props.value, ' synth ');
  assert.ok(textOf(view.root).includes(studio.notice.text));
  assert.equal(view.button('Rename type'), undefined);
  studio.link = 'lost';
  refresh();
  assert.ok(view.button('Review rename').props.disabled);
  view.close();
});

test('Operator Details guards unsaved manifest changes and closes after an ID-preserving rename', () => {
  const { studio, props } = fixture();
  const page = { ...props, tab: 'manifest', setTab() {}, onStep() {}, onBack() {} };
  studio.manifest = { id: props.operator.id, stamp: 'before', packed: {},
    document: { Shortcuts: { 'ctrl.r': 'Run' }, StateRetain: {} } };
  const view = mount(OperatorPage, page);
  act(() => view.root.findByProps({ 'aria-label': 'Target 1' }).props.onChange({ target: { value: 'Reset' } }));
  assert.ok(view.button('Rename type…').props.disabled);
  view.click('Discard changes');
  view.click('Rename type…');
  assert.ok(view.button('Review rename'));
  view.update({ ...page, operator: { ...page.operator, type: 'synth' } });
  assert.equal(view.button('Review rename'), undefined);
  assert.ok(textOf(view.root).includes('synth'));
  view.close();
});
