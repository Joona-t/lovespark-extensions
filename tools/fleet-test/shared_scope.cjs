// Usage: node shared_scope.cjs <extension folder>   (exit 1 when a redeclaration is found)
// Why (2026-12-05): Sponsor Skip 2.0.39 never ran in Chromium. core.js declared CATEGORIES
// at the top level and background.js / content.js declared it again, so the second script
// stopped with "Identifier ... has already been declared". Headless Chromium does not list a
// worker's start-up error on chrome://extensions, so the sweep and a probe both said OK.
// This check found all three places on 2.0.39 and none on 2.0.40 or any other folder.
//
// For one extension folder: load each group of classic scripts that share a global scope
// (the worker and its importScripts, background.scripts, each content_scripts entry) in
// order into one vm context. A top-level let/const/class declared twice fails at the
// second script's instantiation with "has already been declared", before any code runs.
// Errors from missing browser APIs while executing are ignored: only redeclaration counts.
const fs = require('fs'), path = require('path'), vm = require('vm');
const dir = process.argv[2];
const m = JSON.parse(fs.readFileSync(path.join(dir, 'manifest.json'), 'utf8'));
const groups = [];
const bg = m.background || {};
if (bg.service_worker && bg.type !== 'module') {
  const sw = bg.service_worker, src = fs.existsSync(path.join(dir, sw)) ? fs.readFileSync(path.join(dir, sw), 'utf8') : '';
  const imports = [...src.matchAll(/importScripts\(([^)]*)\)/g)].flatMap(x => [...x[1].matchAll(/['"]([^'"]+)['"]/g)].map(y => y[1]));
  groups.push({name: 'service worker', files: [...imports, sw]});
}
if (Array.isArray(bg.scripts)) groups.push({name: 'background.scripts', files: bg.scripts});
(m.content_scripts || []).forEach((c, i) => c.js && groups.push({name: `content_scripts[${i}]`, files: c.js}));
let bad = 0;
for (const g of groups) {
  const proxy = new Proxy(function () {}, {get: (t, k) => k === Symbol.toPrimitive ? () => '' : proxy, apply: () => proxy, construct: () => proxy});
  const ctx = vm.createContext({chrome: proxy, browser: proxy, console: {log() {}, warn() {}, error() {}, info() {}, debug() {}},
    self: undefined, window: undefined, document: proxy, importScripts() {}, setTimeout() {}, clearTimeout() {}, setInterval() {},
    MutationObserver: function () { return proxy; }, navigator: proxy, location: proxy, addEventListener() {}, fetch: () => new Promise(() => {})});
  ctx.self = ctx; ctx.window = ctx; ctx.globalThis = ctx;
  for (const f of g.files) {
    const p = path.join(dir, f.replace(/^\//, ''));
    if (!fs.existsSync(p)) continue;
    try { new vm.Script(fs.readFileSync(p, 'utf8'), {filename: f}).runInContext(ctx, {timeout: 2000}); }
    catch (e) {
      if (e && e.name === 'SyntaxError' && /already been declared/.test(e.message)) { bad++; console.log(`DEFECT ${dir} ${g.name}: ${f}: ${e.message}`); }
    }
  }
}
process.exit(bad ? 1 : 0);
