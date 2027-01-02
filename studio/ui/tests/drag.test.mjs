import test from 'node:test';
import assert from 'node:assert/strict';
import { act } from 'react-test-renderer';
import { exportsOf, mount } from './components.mjs';

const { usePointerDrag } = exportsOf('usePointerDrag.ts');

test('only a captured primary drag commits, once at release, and Escape or lost capture cancels it', t => {
  const events = new Map(), drops = [], captured = [];
  t.mock.method(window, 'addEventListener', (key, fn) => events.set(key, fn));
  t.mock.method(window, 'removeEventListener', key => events.delete(key));
  const frame = globalThis.requestAnimationFrame, cancel = globalThis.cancelAnimationFrame;
  globalThis.requestAnimationFrame = () => 1;
  globalThis.cancelAnimationFrame = () => {};
  t.after(() => {
    globalThis.requestAnimationFrame = frame;
    globalThis.cancelAnimationFrame = cancel;
  });
  const handle = { setPointerCapture: id => captured.push(id) };
  let control;
  const view = mount(function Harness({ enabled }) {
    control = usePointerDrag(enabled, {
      start: () => ({ handle, source: 'filter' }),
      locate: ({ x }) => x >= 0 ? x : undefined,
      drop: (name, x) => drops.push([name, x]),
      scroll() {},
    });
    return null;
  }, { enabled: true });
  const fire = (type, x = 0, overrides = {}) => act(() => control.events['onPointer' + type]({
    pointerId: 1, button: 0, isPrimary: true, clientX: x, clientY: 0, ...overrides,
  }));
  const start = () => { fire('Down'); fire('Move', 20); };
  fire('Down', 0, { button: 2 });
  fire('Down', 0, { isPrimary: false });
  assert.deepEqual(captured, []);
  fire('Down'); fire('Move', 3); fire('Up', 3);
  assert.deepEqual(captured, [1]);
  assert.equal(control.drag, null);
  start();
  assert.equal(control.drag.target, 20);
  assert.deepEqual(drops, []);
  fire('Up', 30, { pointerId: 2 });
  fire('Up', 40); fire('Up', 40);
  assert.deepEqual(drops, [['filter', 40]]);
  assert.equal(events.size, 0);
  start();
  act(() => events.get('keydown')({ key: 'Escape', preventDefault() {}, stopPropagation() {} }));
  fire('Up', 20);
  start(); fire('Cancel'); fire('Up', 20);
  start(); act(() => control.events.onLostPointerCapture({ pointerId: 1 })); fire('Up', 20);
  start(); act(() => events.get('blur')()); fire('Up', 20);
  start(); fire('Up', -1);
  start(); view.update({ enabled: false }); fire('Up', 20);
  assert.equal(control.drag, null);
  assert.deepEqual(drops, [['filter', 40]]);
  assert.equal(events.size, 0);
  view.close();
});
