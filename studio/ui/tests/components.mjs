import { buildSync } from 'esbuild';
import { createRequire } from 'node:module';
import { createElement } from 'react';
import { act, create } from 'react-test-renderer';
import assert from 'node:assert/strict';

// Only the clipboard/theme module needs a browser at import time.
globalThis.location = { hash: '', search: '' };
globalThis.window = { addEventListener() {}, removeEventListener() {}, scrollTo() {} };
globalThis.document = { documentElement: { classList: { toggle() {} } } };
globalThis.matchMedia = () => ({ addEventListener() {} });

export function exportsOf(file) {
  const { outputFiles } = buildSync({
    entryPoints: [`src/${file}`], bundle: true, write: false, format: 'cjs',
    platform: 'node', packages: 'external', jsx: 'automatic', loader: { '.css': 'empty' },
  });
  const mod = {};
  new Function('module', 'require', outputFiles[0].text)(mod, createRequire(import.meta.url));
  return mod.exports;
}

export function component(name) {
  return exportsOf(`${name}.tsx`)[name];
}

export const textOf = node => typeof node === 'string' ? node : node.children.map(textOf).join('');

export function mount(Component, props) {
  let view;
  act(() => { view = create(createElement(Component, props)); });
  const buttons = () => view.root.findAllByType('button');
  const label = button => button.children.join('');
  return {
    get root() { return view.root; },
    update(next) { act(() => view.update(createElement(Component, next))); },
    button(text) { return buttons().find(b => label(b) === text); },
    click(text) {
      const button = this.button(text);
      assert.ok(button && !button.props.disabled, `Expected enabled button "${text}"`);
      act(() => button.props.onClick());
    },
    close() { act(() => view.unmount()); },
  };
}
