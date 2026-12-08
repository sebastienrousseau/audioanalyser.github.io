// SPDX-License-Identifier: Apache-2.0 OR MIT
/*
 * Light, dark or system colour theme for the dashboard. Loaded in <head>
 * so the page paints in the right theme; the buttons marked
 * data-theme-choice switch it, and the choice is kept in localStorage.
 * The colours themselves are CSS: [data-theme-mode="dark"] rules in
 * assets/css/audioanalyser.css. Tested by tests/js/theme.test.js.
 */
(function (root, factory) {
  const api = factory();
  if (typeof module === 'object' && module.exports) module.exports = api;
  else root.AudioTheme = api;
})(typeof self !== 'undefined' ? self : this, function () {
  'use strict';

  const KEY = 'theme-mode';
  const MODES = ['light', 'dark', 'system'];

  /** The saved mode, or 'system' when none is saved or storage is blocked. */
  function storedMode(storage) {
    try {
      const mode = storage.getItem(KEY);
      return MODES.includes(mode) ? mode : 'system';
    } catch {
      return 'system';
    }
  }

  function resolveTheme(mode, prefersDark) {
    if (mode !== 'system') return mode;
    return prefersDark ? 'dark' : 'light';
  }

  function apply(doc, mode, prefersDark) {
    doc.documentElement.setAttribute('data-theme-mode', resolveTheme(mode, prefersDark));
    for (const button of doc.querySelectorAll('[data-theme-choice]')) {
      button.setAttribute('aria-pressed', String(button.dataset.themeChoice === mode));
    }
  }

  function start(doc, storage, media) {
    const refresh = () => apply(doc, storedMode(storage), media.matches);
    refresh();
    media.addEventListener('change', refresh);
    doc.addEventListener('DOMContentLoaded', () => {
      refresh();
      for (const button of doc.querySelectorAll('[data-theme-choice]')) {
        button.addEventListener('click', () => {
          try {
            storage.setItem(KEY, button.dataset.themeChoice);
          } catch {
            // Storage blocked: the choice lasts until the page is left.
          }
          apply(doc, button.dataset.themeChoice, media.matches);
        });
      }
    });
  }

  if (typeof document !== 'undefined') {
    start(document, window.localStorage, window.matchMedia('(prefers-color-scheme: dark)'));
  }

  return { storedMode, resolveTheme, apply, MODES };
});
