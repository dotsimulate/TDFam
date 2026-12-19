import test from 'node:test';
import assert from 'node:assert/strict';
import { act } from 'react-test-renderer';
import { component, exportsOf, mount, textOf } from './components.mjs';

const PreviewEditor = component('PreviewEditor');
const { buildMenu } = exportsOf('opCreate.ts');

function fixture(tab = 'details') {
  const ops = ['tone', 'noise', 'delay'].map(type => ({
    id: 'embedded:' + type, type, label: type, summary: 'About ' + type, group: '', words: '', link: '',
    derivedLabel: type, derivedGroup: 'Before', locked: '', source: 'embedded', details: [], problems: [], help: null,
  }));
  const draft = { groups: [['Generators', 'tone, noise'], ['Delay', 'delay']], labels: [], settings: {}, systems: [] };
  const sent = [], edits = [], steps = [];
  const studio = { snap: { path: '/WAVE', groups: ['Before'], operators: ops }, link: 'open', answers: 0,
    send: msg => !!sent.push(msg), edit: batch => edits.push(batch), clearNotice() {}, setComparison() {}, setMarked() {} };
  const props = { studio, menu: buildMenu(ops, draft, 'windows'), familyDirty: true,
    session: { id: ops[0].id, tab, order: ops.map(op => op.id) },
    onStep: id => steps.push(id), onClose: () => steps.push('closed') };
  const view = mount(PreviewEditor, props);
  const refresh = () => view.update({ ...props, menu: buildMenu(studio.snap.operators, draft, 'windows') });
  const input = label => view.root.findByProps({ 'aria-label': label });
  return { view, studio, ops, steps, sent, edits, refresh, input, props };
}

test('operator details from a preview use draft group names and real metadata edits without a family save', () => {
  const { view, studio, ops, steps, sent, edits, refresh, input } = fixture();
  assert.deepEqual(sent, [{ type: 'open', id: ops[0].id }]);
  assert.match(textOf(view.root), /family settings are still a draft/);
  assert.equal(input('Group').props.placeholder, 'Generators');
  assert.equal(view.root.findByProps({ name: 'Group' }).props.suggestions.join(','), 'Generators,Delay');
  assert.equal(view.button('Remove tone…'), undefined);
  act(() => input('Label').props.onChange({ target: { value: 'New tone' } }));
  act(() => input('Label').props.onBlur());
  assert.deepEqual(edits, [[{ id: 'embedded:tone', field: 'label', expected: 'tone', value: 'New tone' }]]);
  ops[0].label = 'Zed';
  studio.answers++;
  refresh();
  assert.equal(input('Label').props.value, 'Zed');
  view.click('Show in TouchDesigner');
  assert.deepEqual(sent.at(-1), { type: 'locate', id: 'embedded:tone' });
  view.click('Next');
  view.click('Previous');
  view.click('← Back to preview');
  assert.deepEqual(steps, ['embedded:noise', 'embedded:delay', 'closed']);
  assert.ok(sent.every(m => m.type === 'open' || m.type === 'locate'));
  view.close();
});

test('preview respects locked operators, a lost connection and a disappearing operator', () => {
  const { view, studio, ops, input, refresh, steps } = fixture();
  ops[0].locked = 'Invalid manifest';
  refresh();
  assert.ok(input('Label').props.disabled);
  assert.match(textOf(view.root), /Invalid manifest/);
  ops[0].locked = '';
  studio.link = 'lost';
  refresh();
  assert.ok(input('Group').props.disabled);
  assert.ok(view.button('Show in TouchDesigner').props.disabled);
  studio.snap.operators = ops.slice(1);
  refresh();
  assert.match(textOf(view.root), /no longer in the family/);
  view.click('Back to preview');
  assert.deepEqual(steps, ['closed']);
  view.close();
});

test('a manifest draft survives switching tabs and requires explicit discard before stepping or closing', () => {
  const { view, studio, ops, sent, steps, refresh, input } = fixture('manifest');
  assert.deepEqual(sent.at(-1), { type: 'manifest', id: ops[0].id, path: '/WAVE' });
  studio.manifest = { id: ops[0].id, stamp: 'before', packed: {}, location: 'inside the operator',
    document: { Shortcuts: { 'ctrl.r': 'Run' }, StateRetain: {} } };
  refresh();
  act(() => input('Target 1').props.onChange({ target: { value: 'Reset' } }));
  act(() => view.root.findByProps({ id: 'tab-details' }).props.onClick());
  view.click('← Back to preview');
  assert.deepEqual(steps, []);
  view.click('Keep editing');
  assert.equal(input('Target 1').props.value, 'Reset');
  view.click('Next');
  assert.deepEqual(steps, []);
  view.click('Discard changes and continue');
  assert.deepEqual(steps, [ops[1].id]);
  assert.ok(!sent.some(m => m.type === 'savemanifest'));
  view.close();
});

test('manifest save holds the editor open for its own answer and keeps a refused draft editable', t => {
  let time = 0;
  t.mock.method(Date, 'now', () => ++time);
  const { view, studio, ops, sent, steps, refresh, input } = fixture('manifest');
  studio.manifest = { id: ops[0].id, stamp: 'before', packed: {}, location: 'inside the operator',
    document: { Shortcuts: { 'ctrl.r': 'Run' }, StateRetain: {} } };
  refresh();
  act(() => input('Target 1').props.onChange({ target: { value: 'Reset' } }));
  view.click('Save manifest');
  const save = sent.at(-1);
  assert.equal(save.id, ops[0].id);
  assert.equal(save.type, 'savemanifest');
  assert.equal(save.document.Shortcuts['ctrl.r'], 'Reset');
  assert.ok(view.button('Next').props.disabled);
  assert.ok(view.button('← Back to preview').props.disabled);
  studio.answeredRequest = save.request;
  studio.notice = { ok: false, text: 'Changed elsewhere' };
  refresh();
  assert.equal(input('Target 1').props.value, 'Reset');
  view.click('Next');
  assert.deepEqual(steps, []);
  view.click('Keep editing');
  view.click('Save manifest');
  studio.answeredRequest = sent.at(-1).request;
  studio.notice = { ok: true, text: 'Saved' };
  refresh();
  view.click('← Back to preview');
  assert.deepEqual(steps, ['closed']);
  view.close();
});
