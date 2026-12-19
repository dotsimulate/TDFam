import test from 'node:test';
import assert from 'node:assert/strict';
import { act } from 'react-test-renderer';
import { component, mount } from './components.mjs';

const Release = component('Release');
const record = (version, state = 'written') => ({ version, state, files: [], written: '2026-12-19' });
const props = records => ({
  studio: { release: { records }, snap: { family: 'WAVE' }, clearNotice() {}, send: () => true },
});

for (const other of [[], [record('0.1.0')]]) {
  test(`Finish when marking the latest of ${other.length + 1} drafts as released`, () => {
    const view = mount(Release, props([record('0.2.0'), ...other]));
    view.click('Next');
    assert.ok(view.button('Mark 0.2.0 as released'));
    // The WebSocket's release message arrives before effects can reset the selected step.
    view.update(props([record('0.2.0', 'released'), ...other]));
    assert.ok(view.button('Check the family'));
    assert.equal(view.button('Mark as released'), undefined);
    view.close();
  });
}

test('A newly written draft starts at Try and publish with its own version', () => {
  const view = mount(Release, props([record('0.2.0')]));
  view.click('Next');
  view.update(props([record('0.3.0'), record('0.2.0')]));
  view.click('Next');
  assert.ok(view.button('Mark 0.3.0 as released'));
  view.close();
});

test('checking a family again while a draft exists stays at Check until the file is rewritten', () => {
  const draft = record('0.2.0');
  const screen = (row, id) => {
    const { studio } = props([row]);
    return { studio: { ...studio, plan: { id, suggested: '0.2.0', operators: [], findings: [] } } };
  };
  const view = mount(Release, screen(draft, 1));
  const check = () => view.root.findAllByType('ol')[0].findAllByType('button')[0];
  act(() => check().props.onClick());
  view.update(screen(draft, 2));
  assert.equal(check().props['aria-current'], 'step');
  assert.ok(view.button('Check again'));
  view.click('Next');
  view.click('Next');
  view.update(screen({ ...draft, written: '2026-12-19T10:00:00' }, 2));
  assert.ok(view.button('Show the files'));
  view.close();
});
