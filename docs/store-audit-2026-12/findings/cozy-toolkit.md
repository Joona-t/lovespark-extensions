# Cozy toolkit audit (Accessibility/cozy-toolkit), 2026-12

**Summary**
1. Voice is robotic because no voice is ever chosen by default: one `SpeechSynthesisUtterance` per selection, rate only, no pitch/lang/ranking/chunking, browser default voice.
2. Injects 15 JS files (69,452 B) into every tab on load plus 6,175 B CSS on every page, with `<all_urls>`; `tabs` and `activeTab` are redundant.
3. Strong a11y in popup tabs, but 13 sliders and 5 selects lack aria-labels, brand pink fails AA (3.77:1), and Cozy is a superset of Neurodivergent Reader (same product twice).

Coverage note: agents and popup read in full for TTS/Focus/Ruler/Bionic/Reading/Overlay/Sensory/Typography; CSS and settings/guide pages were only grepped.

## Facts
| Item | Value |
|---|---|
| Version (repo / store) | 1.1.37 / 1.1.5 |
| Shipped size | 2,246,052 B (fonts 1,844,716 B in 65 files) |
| Permissions | activeTab, scripting, storage, tabs; host `<all_urls>` |
| Content script | `<all_urls>`, document_start, CSS only: sensory-rules.css 2,360 B + distraction-rules.css 3,815 B = 6,175 B |
| Injected JS per tab (service-worker.js:137-155) | 15 files, 69,452 B incl. 10,113 B polyfill |
| WAR | fonts/*.woff, *.woff2, *.css, styles/*.css on `<all_urls>`, use_dynamic_url true |
| Hosts contacted | none |
| Lib hashes | base.css 3c756e4fc8ad, theme.js a139cc974294, tokens.css a5246e1b5024 (all match canonical) |
| Manifest name | "Cozy: ADHD & Dyslexia Accessibility Toolkit" (43 chars); store name "Cozy - Dyslexia Reader & Accessibility Tools" (44 chars), mismatch |
| Description | 124 chars |
| API style | `chrome.*` with 10 KB real polyfill injected |

## TTS path (exact)
- `content/agents/TTSAgent.js:7`: `this._settings = { speed: 1.0, voice: '', highlightMode: 'sentence' };`
- `TTSAgent.js:196-219` `_speak(text)`:
```js
this._stop();
this._utterance = new SpeechSynthesisUtterance(text);
this._utterance.rate = this._settings.speed || 1.0;
if (this._settings.voice) {
  const voices = speechSynthesis.getVoices();
  const match = voices.find(v => v.name === this._settings.voice);
  if (match) this._utterance.voice = match;
}
speechSynthesis.speak(this._utterance);
```
- Default voice `''`: no voice set, so Chrome's default for the page language is used (often a remote/legacy voice). No pitch, lang, volume, ranking, `localService` check.
- No chunking: the whole selection is one utterance (Chrome can cut off long utterances around 15 s on remote voices).
- Only `onend` wired. No `onerror` (toolbar stays visible after error), no `onboundary` (so `highlightMode` stored in 4 places is unused).
- If `getVoices()` is empty at speak time (first call after load), match fails silently and the default voice is used, no retry.
- Pause/resume: `speechSynthesis.pause()/resume()` lines 221-229. `_stop()` calls `cancel()` immediately before `speak()`; known Chrome race, NEEDS-RUN.
- `popup/popup.js:180-193` `populateVoices()`: `const voices = speechSynthesis.getVoices(); voiceSelect.length = 1;` then appends every voice as `` `${v.name} (${v.lang})` ``, unfiltered, unsorted, no localService marker, value `v.name`. `onvoiceschanged = populateVoices` is wired (161-163) so the list does fill late. Default option `<option value="">Default</option>` at `popup.html:208`.

## P0
None blocking publish. Policy-adjacent: see P1 "all_urls + tabs".

## P1
1. **Robotic voice (root cause above).** Why: default voice, no ranking, remote voices not flagged. Fix: shared speech module: wait for `voiceschanged` (with timeout), rank by `localService` + `lang` match + names containing Natural/Neural/Premium/Enhanced, default to best match for `document.documentElement.lang`, add pitch, chunk by sentence (queue), wire `onboundary` and `onerror`. NEEDS-RUN: list `speechSynthesis.getVoices()` in Chrome on Mac/Windows to confirm which default is picked.
2. **Permissions overbroad.** `<all_urls>` + static CSS on every page + `tabs` + `activeTab` (redundant). Fix: drop `tabs` and `activeTab` unless used; inject via `scripting` on user action or registered per-origin; the store justification must match code.
3. **Injection on every tab load** (`service-worker.js:137-155`, default enabled true, `injectedTabs` global Set at 103-135 lost on worker restart so re-injects). Fix: persist in `storage.session`, inject only when a feature is on.
4. **Global key handlers**: `FocusAgent.js:171` Escape toggles features globally; `FocusAgent.js:180` `j`/`k` has no ctrl/meta/alt check, so Ctrl/Cmd+K is blocked; `RulerAgent.js:174` Shift+Arrow has no input/textarea exemption, breaking selection extension. Fix: ignore when modifier keys or editable target.
5. **TypographyAgent** forces font-size/weight/spacing `!important` on all elements via a 14-`:not()` selector, flattening headings; `:not([class*="fa"])` also matches "fancy", "facebook". Fix: scope to body text blocks, use `[class~=fa]`.
6. **ReadingModeAgent._findLargestBlock** runs `textContent` over every div twice (O(n²)), blocks main thread; returns early if already enabled so width/background changes are ignored; clones page DOM with only script/style/iframe removed; no focus trap or Escape; close button white on pink 3.77:1.
7. **BionicAgent** walks whole body synchronously, `\w` mangles non-ASCII words, body-subtree observer with rAF per node and no debounce. **SensoryAgent** GIF observer on documentElement with per-node `querySelectorAll('img')`, no debounce.
8. **TTS selectionchange** runs `getRangeAt(0).getBoundingClientRect()` unthrottled; toolbar buttons only `title`, no `aria-label`/`aria-live`; FAB white on #E8457C = 3.77:1 (AA fail).
9. **OverlayAgent** sets `html{filter}` which can break `position: fixed` descendants (NEEDS-RUN).
10. **A11y of popup**: 13/13 ranges and 0/5 selects have `aria-label` (sibling spans only); theme trigger has static `aria-expanded="false"`; theme menu has no arrow-key/Escape handling (shared lib).

## P2
- DEFAULT_SETTINGS duplicated 4x (`service-worker.js:5`, `popup/popup.js:8`, `settings/settings.js:8`, `ContentOrchestrator.js:3`).
- `styles/focus-mode.css` (834 B) never injected. `TelemetryAgent` only logs to console and exposes `__cozyTelemetry`; `MSG.TTS_STATE_CHANGED`, `READING_MODE_ON` unused.
- `lib/fonts` (1,037,688 B) unreferenced; `fonts/Lexend-Regular.woff2` and `Lexend-Bold.woff2` byte-identical (sha 71c8614f...); `popup/lib/lovespark-footer.*` duplicates `lib/`; unused lib scripts loaded in `popup.html` (lifecycle, stats, badge, popup); `mascot.png` 149,896 B at 400x266 (compress).
- Cookie/sidebar/comment CSS uses broad `[class*=...]` that may hide page wrappers (NEEDS-RUN). Reduce-motion CSS uses `revert` inside reduced-motion media (odd, NEEDS-RUN).
- Store/manifest name mismatch; CHANGELOG stops at 1.1.23 while repo is 1.1.37; BUGS_AND_ITERATIONS has malformed headings (`## : |date|||...`).

## Top 3 upgrades
1. Shared speech module (ranked voices, voiceschanged wait, sentence queue, boundary highlight, pitch, error handling).
2. Permission and injection diet: drop tabs/activeTab, inject on demand, persist injected state, scope observers.
3. Merge Neurodivergent Reader into Cozy; fix global shortcuts, typography selector and label every control.
