import test from 'node:test';
import assert from 'node:assert/strict';
import { act } from 'react-test-renderer';
import { component, mount } from './components.mjs';

const NewOperator = component('NewOperator');
const candidate = {
  path: '/project/source', sourceId: 30, family: '/Wave/owner', masters: '/Wave/masters', folder: '', name: 'simple',
  fields: { label: '', group: '', summary: '', words: '' }, parameters: [],
};

function setup() {
  const sent = [];
  const studio = { snap: { family: 'Wave', operators: [{ type: 'simple' }], groups: [] }, link: 'open',
    send: msg => !!sent.push(msg), clearNotice() {}, setReplacement() {} };
  const view = mount(NewOperator, { studio, candidate });
  return { view, studio, sent };
}

test('type conflict needs separate review and explicit overwrite for the reviewed source', () => {
  const { view, studio, sent } = setup();
  assert.ok(view.button('Next').props.disabled);
  view.click('Review overwrite…');
  const source = { path: candidate.path, family: candidate.family, sourceId: 30, name: 'simple' };
  assert.deepEqual(sent, [{ type: 'replacement', ...source }]);
  const replacement = { ...source, target: '/Wave/masters/simple', previous: true, stamp: 'checked' };
  view.update({ studio: { ...studio, replacement }, candidate });
  view.click('Overwrite master');
  assert.deepEqual(sent[1], { type: 'overwrite', ...source, stamp: 'checked' });
  view.close();
});

test('changing the type dismisses the conflict and never submits a pending overwrite', () => {
  const { view, studio, sent } = setup();
  act(() => view.root.findByProps({ id: 'new-type' }).props.onChange({ target: { value: 'wave' } }));
  view.update({ studio: { ...studio, replacement: { ...candidate, stamp: 'old' } }, candidate });
  assert.equal(view.button('Overwrite master'), undefined);
  assert.equal(view.button('Review overwrite…'), undefined);
  assert.ok(!view.button('Next').props.disabled);
  assert.equal(sent.length, 0);
  view.close();
});
