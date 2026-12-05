'use strict';

// The extension's classic scripts share one top-level scope: the service worker runs
// polyfill + core.js + background.js through importScripts, the content script runs
// polyfill + core.js + content.js, the popup loads core.js before popup.js. A name that
// core.js declares at top level and a later file declares again is a SyntaxError that
// stops the later file before any of it runs. This test loads the files in the same
// order into one VM context, as the browser does.

const test = require('node:test');
const assert = require('node:assert/strict');
const fs = require('node:fs');
const path = require('node:path');
const vm = require('node:vm');

const root = path.resolve(__dirname, '..');
const manifest = JSON.parse(fs.readFileSync(path.join(root, 'manifest.json'), 'utf8'));

function loadInOneScope(files) {
  // Enough of an extension global for core.js; the later files only need to get past
  // declaration (a ReferenceError from a missing browser API is fine, a SyntaxError is not).
  const context = vm.createContext({ console, setTimeout, clearTimeout, URL });
  context.globalThis = context;
  for (const file of files) {
    if (file.includes('browser-polyfill')) continue;
    const source = fs.readFileSync(path.join(root, file), 'utf8');
    try {
      new vm.Script(source, { filename: file }).runInContext(context);
    } catch (error) {
      assert.notEqual(error && error.name, 'SyntaxError', `${file} does not load after ${files.join(', ')}: ${error.message}`);
    }
  }
  return context;
}

test('service worker files load in one scope (importScripts order)', () => {
  loadInOneScope(manifest.background.scripts);
});

test('content script files load in one scope (content_scripts order)', () => {
  for (const entry of manifest.content_scripts) if (entry.js) loadInOneScope(entry.js);
});

test('core.js still publishes LoveSparkCore to the shared scope', () => {
  const context = loadInOneScope(['core.js']);
  assert.equal(typeof context.LoveSparkCore.presentStatus, 'function');
  assert.ok(Array.isArray(context.LoveSparkCore.CATEGORIES));
});
