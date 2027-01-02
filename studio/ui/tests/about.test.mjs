import test from 'node:test';
import assert from 'node:assert/strict';
import { act } from 'react-test-renderer';
import { component, mount, textOf } from './components.mjs';

// The whole page, connected to a stand-in for TouchDesigner
const pages = [];
let socket;
globalThis.history = {
  state: null,
  pushState(state) { pages.push(this.state); this.state = state; },
  replaceState(state) { this.state = state; },
};
const listeners = {};
window.addEventListener = (type, listener) => { listeners[type] = listener; };
Object.assign(document.documentElement, { addEventListener() {}, removeEventListener() {}, style: { setProperty() {}, removeProperty() {} } });
globalThis.WebSocket = class {
  static OPEN = 1;
  readyState = 1;
  sent = [];
  constructor() { socket = this; }
  send(text) { this.sent.push(JSON.parse(text)); }
  close() {}
};
const App = component('App');
const snap = {
  type: 'snap', page: 1, families: ['Wave'], choices: [{ name: 'Wave', path: '/Wave', legacy: false, installed: true }],
  legacy: false, target: '/Wave', package: '/Wave', family: 'Wave', path: '/Wave', version: '3.2.1', build: '2023.12370',
  about: { version: '2.0.0', creators: ['Maker One', 'Maker Two'] },
  problem: '', fix: null, warning: '', groups: [], operators: [],
};
const receive = message => act(() => socket.onmessage({ data: JSON.stringify({ page: 1, ...message }) }));

test('About lists the versions, the links and the makers, and TouchDesigner opens the links', t => {
  const view = mount(App, {});
  t.after(() => view.close());
  receive(snap);
  const header = () => textOf(view.root.findByType('header'));
  const current = () => view.root.findAllByType('button').filter(b => b.props['aria-current']).map(textOf);
  assert.ok(!header().includes('3.2.1'));
  assert.deepEqual(current(), ['Operators']);

  view.click('About');
  assert.deepEqual(current(), ['About']);
  const about = () => view.root.findAllByProps({ className: 'about' });
  assert.deepEqual(about()[0].findAll(n => n.type === 'dt' || n.type === 'dd').map(textOf), ['TDXFam Studio', '2.0.0', 'Wave', '3.2.1']);
  for (const name of ['Website', 'Documentation', 'GitHub', 'Maker One', 'Maker Two']) view.click(name);
  assert.deepEqual(socket.sent.filter(m => m.type === 'visit').map(m => m.to), ['website', 'docs', 'github', 0, 1]);
  receive({ type: 'result', ok: false, text: 'No browser' });
  assert.ok(textOf(about()[0]).includes('No browser'));

  view.click('Release');
  assert.deepEqual(current(), ['Release']);
  assert.equal(about().length, 0);
  history.state = pages.pop();
  act(() => listeners.popstate({ state: history.state }));
  assert.deepEqual(current(), ['About']);
  view.click('Operators');
  assert.deepEqual(current(), ['Operators']);

  view.click('About');
  receive({ ...snap, version: '', about: { version: '', creators: [] } });
  assert.deepEqual(about()[0].findAll(n => n.type === 'dt' || n.type === 'dd').map(textOf), ['Wave', 'not set']);
});
