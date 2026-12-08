// SPDX-License-Identifier: Apache-2.0 OR MIT
// Run with: make test-js
'use strict';

const test = require('node:test');
const assert = require('node:assert/strict');
const T = require('../../dashboard/assets/js/theme.js');

const storage = (value) => ({ getItem: () => value });

function fakeDocument(choices) {
  const attributes = {};
  const buttons = choices.map((choice) => {
    const button = { dataset: { themeChoice: choice }, pressed: null };
    button.setAttribute = (name, value) => { button.pressed = value; };
    return button;
  });
  return {
    documentElement: { setAttribute: (name, value) => { attributes[name] = value; } },
    querySelectorAll: () => buttons,
    attributes,
    buttons,
  };
}

test('storedMode reads a saved mode and falls back to system', () => {
  assert.equal(T.storedMode(storage('dark')), 'dark');
  assert.equal(T.storedMode(storage('light')), 'light');
  assert.equal(T.storedMode(storage(null)), 'system');
  assert.equal(T.storedMode(storage('purple')), 'system');
});

test('storedMode survives storage that throws (blocked cookies)', () => {
  assert.equal(T.storedMode({ getItem: () => { throw new Error('denied'); } }), 'system');
});

test('resolveTheme follows the system only in system mode', () => {
  assert.equal(T.resolveTheme('system', true), 'dark');
  assert.equal(T.resolveTheme('system', false), 'light');
  assert.equal(T.resolveTheme('light', true), 'light');
  assert.equal(T.resolveTheme('dark', false), 'dark');
});

test('apply sets the page theme and presses only the chosen button', () => {
  const doc = fakeDocument(['light', 'dark', 'system']);

  T.apply(doc, 'system', true);

  assert.equal(doc.attributes['data-theme-mode'], 'dark');
  assert.deepEqual(doc.buttons.map((b) => b.pressed), ['false', 'false', 'true']);
});
