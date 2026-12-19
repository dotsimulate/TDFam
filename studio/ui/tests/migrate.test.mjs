import test from 'node:test';
import assert from 'node:assert/strict';
import { act } from 'react-test-renderer';
import { component, mount } from './components.mjs';

const Migrate = component('Migrate');
const path = '/work/OLD_FAM';
function setup(extra = {}) {
  const sent = [];
  const studio = { snap: { path, package: path, choices: [{ name: 'OLD', path }], ...extra },
    migrationPlan: null, link: 'open', clearNotice() {}, send: msg => !!sent.push(msg),
    source: { known: 'no', chosen: 'C:/TDXFam_create.tox', downloaded: {} } };
  const props = { studio, path, onClose() {} };
  const view = mount(Migrate, props);
  return { view, sent, props };
}

test('standalone migration opens in a dialog and confirms the reviewed package destination', () => {
  const { view, sent, props } = setup();
  assert.ok(view.root.findByType('dialog'));
  assert.ok(view.root.findByProps({ type: 'checkbox' }).props.checked);
  view.click('Review migration');
  const message = sent.at(-1);
  assert.equal(message.type, 'migrate');
  assert.equal(message.dry, true);
  assert.equal(message.wrap, true);
  const migrationPlan = { ...message, stamp: 'checked', name: 'OLD', package: '/work/OLD',
    destination: '/work/OLD/OLD_FAM', info: '/work/OLD/TDXFam_Info', installed: true, backup: '/Backup/OLD.tox',
    parameters: [], tables: [], references: {}, inside: [], notes: [] };
  view.update({ ...props, studio: { ...props.studio, migrationPlan } });
  assert.match(JSON.stringify(view.root.findByType('dialog').findAllByType('dd').map(el => el.children[0]).filter(v => typeof v === 'string')),
    /OLD_FAM/);
  view.click('Back up and migrate OLD');
  assert.deepEqual(sent.at(-1), { ...message, dry: false, stamp: 'checked' });
  view.close();
});

test('the developer can keep the path and wrapping is never offered twice or over live wires', () => {
  for (const extra of [{}, { package: '/work' }, { wrapProblem: 'Keep existing wires.' }]) {
    const { view, sent } = setup(extra);
    const toggles = view.root.findAllByProps({ type: 'checkbox' });
    if (extra.package || extra.wrapProblem) assert.equal(toggles.length, 0);
    else act(() => toggles[0].props.onChange({ target: { checked: false } }));
    view.click('Review migration');
    assert.equal(sent.at(-1).wrap, false);
    assert.equal(sent.at(-1).dry, true);
    view.close();
  }
});
