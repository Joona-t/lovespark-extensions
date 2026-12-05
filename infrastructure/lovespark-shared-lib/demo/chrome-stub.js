/* chrome-stub.js — demo only. Lets the demo pages run from a file:// URL, where
   there is no chrome.storage. Never copied into an extension. */
'use strict';
if (!globalThis.chrome || !globalThis.chrome.storage) {
  const mem = {};
  globalThis.chrome = Object.assign(globalThis.chrome || {}, {
    storage: {
      local: {
        get(keys, cb) {
          const out = {};
          (Array.isArray(keys) ? keys : [keys]).forEach(k => { if (k in mem) out[k] = mem[k]; });
          if (cb) { cb(out); return undefined; }
          return Promise.resolve(out);
        },
        set(obj, cb) { Object.assign(mem, obj); if (cb) cb(); return Promise.resolve(); },
      },
    },
  });
}
