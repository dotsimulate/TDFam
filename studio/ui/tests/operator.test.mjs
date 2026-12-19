import test from 'node:test';
import assert from 'node:assert/strict';
import { act } from 'react-test-renderer';
import { component, mount } from './components.mjs';

const NewOperator = component('NewOperator');
const ForeignDrop = component('ForeignDrop');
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

test('foreign drop waits for a decision, Cancel sends nothing and both choices are explicit', () => {
  const drop = { path: '/simple1', sourceId: 7, family: '/Wave/owner', origin: '/Ocean/owner',
    source: 'Ocean', destination: 'Wave', name: 'simple' };
  for (const [label, choice] of [['Cancel', ''], ['Open in Ocean', 'open'], ['Adopt into Wave…', 'adopt']]) {
    const sent = [];
    let closed = false;
    const studio = { link: 'open', send: msg => !!sent.push(msg), setForeign: value => { closed = value === null; } };
    const view = mount(ForeignDrop, { studio, drop });
    assert.equal(sent.length, 0);
    view.click(label);
    assert.equal(closed, true);
    assert.deepEqual(sent, choice ? [{ type: 'dropchoice', choice, path: drop.path, sourceId: 7,
      family: drop.family, origin: drop.origin }] : []);
    view.close();
  }
});

test('a foreign copy with a duplicate name still needs review and includes its source identity', () => {
  const { view, studio, sent } = setup();
  const origin = { family: '/Ocean/owner', name: 'Ocean', stamp: 'original' };
  view.update({ studio, candidate: { ...candidate, origin } });
  view.click('Review overwrite…');
  assert.deepEqual(sent[0].origin, origin);
  assert.equal(sent[0].type, 'replacement');
  view.close();
});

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
