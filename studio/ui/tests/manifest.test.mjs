import test from 'node:test';
import assert from 'node:assert/strict';
import { act } from 'react-test-renderer';
import { component, mount, textOf } from './components.mjs';

const OperatorManifest = component('OperatorManifest');

function setup(packed = {}) {
  const sent = [];
  const studio = { snap: { path: '/Wave/owner' }, link: 'open', send: msg => !!sent.push(msg), clearNotice() {} };
  const live = { id: 'folder:simple', stamp: 'checked', location: 'in simple.json', packed, warning: 'Older build',
    document: {
      Shortcuts: { 'ctrl.r': 'Run', 'ctrl.shift.r': { callback: 'onRender', icon: 'fx' } },
      StateRetain: { '.': { storage: ['state*', '!cache:stub'], dats: ['options:update'],
        extensions: { Test: ['color'] }, custom: { flag: true } } },
    } };
  const view = mount(OperatorManifest, { studio, live });
  const type = (label, value) => act(() => view.root.findByProps({ 'aria-label': label }).props.onChange({ target: { value } }));
  return { view, studio, live, sent, type };
}

test('edit parameter and callback shortcuts, extension values, storage patterns and nested DAT paths', () => {
  const { view, sent, type } = setup();
  type('Target 1', 'Pause');
  type('Target 2', 'onPause');
  type('Extension keys 1.1', 'color\n!size:stub');
  view.click('Add path');
  type('COMP path 2', 'base1');
  type('DATs 2', 'presets\n!debug');
  view.click('Save manifest');
  assert.equal(sent[0].id, 'folder:simple');
  assert.equal(sent[0].type, 'savemanifest');
  assert.equal(sent[0].stamp, 'checked');
  assert.deepEqual(sent[0].document, {
    Shortcuts: { 'ctrl.r': 'Pause', 'ctrl.shift.r': { callback: 'onPause', icon: 'fx' } },
    StateRetain: { '.': { storage: ['state*', '!cache:stub'], dats: ['options:update'],
      extensions: { Test: ['color', '!size:stub'] }, custom: { flag: true } }, base1: { dats: ['presets', '!debug'] } },
  });
  view.close();
});

test('shortcut editing opens the family callbacks without applying other manifest edits', () => {
  const { view, sent, type, studio, live } = setup();
  studio.snap.callbacks = { path: '/Wave/actions', target: 'family-dat' };
  view.update({ studio, live });
  type('Target 2', 'onPause');
  view.click('Edit callbacks');
  assert.deepEqual(sent, [{ type: 'editcallbacks', path: '/Wave/owner', target: 'family-dat' }]);
  view.click('Save manifest');
  assert.equal(sent[1].document.Shortcuts['ctrl.shift.r'].callback, 'onPause');
  view.close();
});

test('linked callback scripts offer a snippet only for shortcut function targets', () => {
  const { view, sent, type, studio, live } = setup();
  const templates = { shortcut: "def {name}(info):\n    # info['op'] is the selected operator.\n    pass",
    menu: 'def {name}(info):\n    # Menu item\n    pass' };
  studio.snap.callbacks = { path: '/Wave/actions', target: 'family-dat', stamp: 'script',
    names: ['onRender'], issue: '', manual: true, templates };
  view.update({ studio, live });
  type('Target 1', 'onParameter');
  assert.ok(!view.button('Copy definition…'));
  type('Target 2', 'onPreview');
  assert.ok(!view.button('Add definition…'));
  view.click('Copy definition…');
  assert.equal(textOf(view.root.findByType('pre')), templates.shortcut.replace('{name}', 'onPreview'));
  assert.equal(sent.length, 0);
  view.click('Copy and edit');
  assert.deepEqual(sent, [{ type: 'definecallback', path: '/Wave/owner', target: 'family-dat',
    stamp: 'script', name: 'onPreview', copy: true, kind: 'shortcut' }]);
  view.click('Save manifest');
  assert.equal(sent[1].type, 'savemanifest');
  assert.equal(sent[1].document.Shortcuts['ctrl.shift.r'].callback, 'onPreview');
  view.close();
});

test('only changes to packed keys require explicit .tox confirmation', () => {
  const { view, type, sent } = setup({ Shortcuts: ['ctrl.r'] });
  type('Target 1', 'Play');
  view.click('Import / export JSON');
  view.click('Import into form');
  view.click('Save manifest');
  assert.equal(sent.length, 0);
  view.click('Cancel');
  assert.equal(sent.length, 0);
  view.click('Save manifest');
  view.click('Update file and save');
  assert.equal(sent[0].confirmed, true);
  view.close();
  const sidecar = setup({ Shortcuts: ['ctrl.r'] });
  sidecar.type('Storage keys 1', '*');
  sidecar.view.click('Save manifest');
  assert.equal(sidecar.sent[0].confirmed, false);
  sidecar.view.close();
});

test('partial JSON preserves the untouched section and invalid imports do not modify the draft', () => {
  const { view, type, sent, live } = setup();
  view.click('Import / export JSON');
  type('Manifest rules JSON', '{"StateRetain":{".":{"storage":"wrong"}}}');
  view.click('Import into form');
  assert.match(view.root.findByProps({ role: 'alert' }).children.join(''), /storage/);
  type('Manifest rules JSON', '{"Shortcuts":{}}');
  view.click('Import into form');
  view.click('Save manifest');
  assert.deepEqual(sent[0].document, { Shortcuts: {}, StateRetain: live.document.StateRetain });
  view.close();
});
