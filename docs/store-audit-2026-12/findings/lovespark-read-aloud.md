# LoveSpark Read Aloud audit (neurodivergent/lovespark-read-aloud), 2026-12

**Summary**
1. Store is DRAFT at 1.0.30 (repo 1.0.33); publishing is blocked by listing claims that the code contradicts (`tabs` justification, "no network", OpenDyslexic default) and by a no-op highlighter, dead theme dropdown and missing footer.
2. TTS speaks one sentence per utterance with rate only, default browser voice, `onboundary` never wired; no word highlighting.
3. Cozy's reader and this one should share one speech module.

Coverage note: content scripts, background, popup read; CSS and cws docs skimmed.

## Facts
| Item | Value |
|---|---|
| Version (repo / store) | 1.0.33 / 1.0.30 draft |
| Size | 2,156,880 B (lib/fonts 1,037,688 B, lovespark-fonts.css 21,382 B) |
| Permissions | storage, activeTab, tabs, scripting; no host permissions, no static content scripts |
| Command | Alt+Shift+R |
| Injected on demand | reader 5,615 + speech 2,619 + highlighter 5,689 + controller 9,095 = 23,018 B JS + 908 B CSS |
| WAR | content/highlighter.css, mascot.png |
| Hosts contacted | none by extension; remote voices contact Google (see P0) |
| Lib hashes | match canonical (base 3c756e4fc8ad, theme a139cc974294, tokens a5246e1b5024) |
| Name | "LoveSpark Read Aloud" (20 chars); listing name "LoveSpark Read Aloud: Text to Speech" (36); description 130 chars; short desc 131 |

## TTS path (exact)
- `content/speech.js:23-25`: `getVoices()` filtered to `lang.startsWith('en')` but unused by the popup path.
- `speech.js:50-53`: `if (currentVoiceURI) { const voice = synth.getVoices().find(v => v.voiceURI === currentVoiceURI); if (voice) utterance.voice = voice; }`. Default null, browser default voice. No pitch, no lang.
- Rate = `currentSpeed` clamped 0.5-3.0; presets chill 0.8, flow 1.0, turbo 1.5, hyperfocus 2.0.
- `controller.js:73-77`: `LoveSparkSpeech.speak(sentences[currentIndex], onSentenceEnd, null)`; the `null` means `onboundary` is never wired.
- Sentence-per-utterance avoids the ~15 s cutoff but gives choppy prosody; a single sentence over 15 s can still cut. `speak()` calls `cancel()` first (race, NEEDS-RUN). `onerror` handled and advances.
- Popup voice list: `GET_VOICES` relayed via content script; `popup.js:140-162 loadVoices()` runs once, no `onvoiceschanged`; if empty at first call list stays "Default" (NEEDS-RUN).

## P0
1. **`tabs` justification is false.** `CWS-LISTING.md` says it is used to "stop reading when you switch away or close it... per-tab reading position". No `tabs.onUpdated`, `onActivated`, or `visibilitychange` handler exists; positions are keyed by URL. `BUGS_AND_ITERATIONS.md` says "No `tabs`" but the manifest has it. Fix: remove `tabs` (activeTab + scripting suffice) or implement the behaviour; align docs.
2. **Privacy claims false for remote voices.** Listing: "nothing you read ever leaves your computer", "no external network requests". Non-`localService` Chrome voices (Google) send text to Google. Fix: prefer/filter `localService` voices, label remote ones in the picker, soften the claim or disable remote voices by default. NEEDS-RUN: confirm which default voice Chrome uses.
3. **Listing claims "OpenDyslexic font by default"**; OpenDyslexic is not shipped here. Fix the listing or ship it.
4. **Highlighter is effectively a no-op.** `content/highlighter.js:95-104` inserts an EMPTY `<span class="ls-sentence-marker">` before the start node and never wraps text (own comment says wrapping "isn't reliable"); the active class lands on an empty span. NEEDS-RUN to confirm visually. Fix: use CSS Custom Highlight API (`CSS.highlights`) with Range objects.
5. **Theme dropdown dead.** `popup.html:14-18` IDs `themeDropdownTrigger`/`themeDropdownMenu`; `lib/lovespark-theme.js` looks up `themeToggle`/`themeMenu`. Label stays "retro".
6. **Footer never inserted.** `popup.js:37` `LoveSparkFooter.render(footerMount)` but `render()` takes no argument and returns a string.

## P1
- `highlighter.js` `findApproxMatch` indexes into whitespace-collapsed text with offsets from raw text; walker excludes fewer tags than `reader.js`, so sentences can fail to map.
- `chrome.runtime.sendMessage` per sentence (`STATE_UPDATE`, `BUMP_STAT`); `background.js` stores `positions[url]` with full URLs (up to 100, 30 days): browsing-history-like data; hash or truncate to origin+path and document it in PRIVACY.md.
- `controller.js` keydown: Escape stops reading on any page once initialised; Space handled when target is body; Alt+Arrow keys. Gate on active state only.
- No `onvoiceschanged` in popup (see above); no ranking.

## P2
- `PRIVACY.md` mentions "pitch" (does not exist). `SUBMIT.md` says v1.0.28 and references `~/Downloads` assets (local path). Version drift 1.0.30 store vs 1.0.33.
- `lib/fonts` and `lovespark-fonts.css` shipped (about 1 MB) while popup uses far less; trim.
- cws-shots sizes OK (1280x800, 5+5 plus 2 promos, no alpha).
- popup a11y is good (labelled controls, aria-live, role=alert); theme trigger still lacks aria-expanded updates.

## Top 3 upgrades
1. Fix publish blockers: remove `tabs`, correct privacy/listing claims, restore working theme dropdown and footer.
2. Replace marker highlighter with CSS Custom Highlight API and wire `onboundary` word highlight.
3. Extract shared speech module with Cozy (ranked local voices, voiceschanged, chunk queue, pitch, error recovery).
