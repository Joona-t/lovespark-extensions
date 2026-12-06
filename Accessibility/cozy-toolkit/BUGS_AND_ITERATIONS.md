# Bugs & Iterations

## 2026-12-05: v1.1.39 reading bar squeezed to half the window; language tag split

**Problem (found by looking at the reading bar's screenshots, tools/fleet-test/out/cozy-bar/):** at 375 px the bar was about 240 px wide, so its controls fell into three rows and the note wrapped to 8 or 9 lines, covering much of the page; at 1280 px the note was pushed under the controls. "(fr-FR)" broke across lines at the hyphen.
**Root cause:** the bar was positioned with `left: 50%; transform: translateX(-50%)`. A positioned box sized to its content only gets the space to the right of `left`, half the window, so it wrapped early. The note used a plain hyphen in language tags.
**Fix:** the bar uses `left: 8px; right: 8px; width: fit-content; margin: 0 auto` (centred, the whole window available). Language tags in the note use a non-breaking hyphen. The scroll that brings the sentence into view now measures the bar and places the sentence in the free space above it (it used a fixed 80 px allowance, which a taller bar could exceed); reduced motion still scrolls without animation.
**Verified:** new probe check `reading bar layout` (6 states, 1280x800 and 375x700; overlap, targets, names, clipped text, bar inside the window, bar not narrower than its content and the window allow, sentence not under the bar): DEFECT on the build before this fix, OK after. Screenshots looked at one by one.

## 2026-12-05: v1.1.39 review fix: never speak without a named on-device voice

**Problem (found in Fable's review before commit):** when no on-device voice matched the text's language (or the device had none, as on desktop Linux Chrome with only Google's network voices), `speakCurrent()` in `content/speech-core.js` still spoke, with `lang` set and no voice. The browser then picks the voice itself and can pick a network voice, which sends the text to a server; the README, PRIVACY.md and listing said nothing is sent.
**Root cause:** the reader treated "no voice" as "let the browser decide", and `chooseVoice` returned null in both the other-language and the no-voice case, so callers could not tell them apart.
**Fix:** in the module: `pickVoice()` always returns an on-device voice or null (for another language: the system default if it is local, else the best for the browser's language, else the best on the device; `forLang: false`); `listLocalVoices()` lists every on-device voice, this language first; the reader refuses to create an utterance unless the voice is set and `isRemote()` is false, and `setVoice()` ignores a remote or empty voice. The legacy `tts.voice` setting goes through `pickVoice`, so it can only name an on-device voice. `speech-core.js` holds the only `speechSynthesis.speak` call. In `TTSAgent.js`: the picker groups voices into "For this page" and "Other languages"; the bar says in plain words when it reads with a voice for another language, and with no on-device voice it does not read and says why (online voices would send the text to a server) and where this system adds voices. README, PRIVACY.md, STORE-LISTING.md and the popup note updated, including a general (not measured) sentence on Windows Chrome's on-device voices.
**Verified:** `probe_cozy.py` new checks `remote voices only`, `other-language local voice`, `explicit local voice`: DEFECT on the pre-review 1.1.39 and on 1.1.38, OK now; the earlier five checks still OK. Sweep and `ls-check` re-run (see the store-audit report).

## 2026-12-05: v1.1.39, read-aloud voice sounds robotic; popup cut off (store audit, Phase 4 Tier 0)

**Problem (Joona's report):** the reader's voice sounds robotic.
**Root cause:** `content/agents/TTSAgent.js` (1.1.38) never chose a voice: the default setting was an empty string, so the browser's default voice was used (often a legacy or online one), with no language set; the whole selection was one utterance (Chrome is reported to cut long utterances off), only `onend` was wired, and nothing was highlighted. The popup's voice list showed every voice unsorted, online ones included.
**Fix:** new `content/speech-core.js` (LSSpeech, plain JS, no dependencies, written to be reused unchanged by Read Aloud): ranks the device's local voices for the text's language (exact region, then base language; Premium/Natural/Neural/Enhanced/Siri/local Google above legacy, novelty and eSpeak voices last); a voice is remote when `localService` is not true or its name says "Online", and remote voices are never offered or chosen; waits for a late `voiceschanged`; splits sentences with `Intl.Segmenter` or a regex fallback (abbreviations joined, long sentences cut at commas/spaces, max 220 chars); speaks one queued utterance per sentence, with pause/resume/stop/prev/next/speed acting at once (generation guard ignores events from cancelled utterances) and the position kept; highlights the sentence (and the word, where boundary events come) with the CSS Custom Highlight API, colours per theme (all pairs 7:1 or more) and system colours in forced-colours mode; remembers the chosen voice per base language in `chrome.storage.local` (`lsSpeechVoices`); the old `tts.voice` choice is still honoured when it names a ranked local voice. `TTSAgent.js` rewritten on it: a reading bar with previous, pause, stop, next, sentence counter, slower/faster, voice picker; every control named and at least 32 px; scrolling to the sentence honours reduced motion. Injected before `TTSAgent.js` in `service-worker.js`. No new permissions or hosts.
Popup: body scrolls inside 520 px (was 580 px with `overflow: hidden`, cutting off a 745 px page); single scroll (tab panels no longer scroll on their own); sliders 32 px tall, selects, site button, theme trigger and options at least 32 px; settings button moved out of the theme row into its own row above the footer; sliders, selects and colour inputs got accessible names; the popup voice list was removed (the picker lives in the reading bar, where the language is known) and a note says where voices come from. Shared library files copied from `infrastructure/lovespark-shared-lib` (base.css, footer.css, popup.js, stats.js, theme.js). Firefox `browser_specific_settings` restored from the older source. README, PRIVACY.md (new), STORE-LISTING.md (new), guide and settings text say voices come from the device and nothing is sent.
**Verified:** `tools/fleet-test/probe_cozy.py` (stubbed speechSynthesis in the content-script world, voices arriving 300 ms late): voice choice, sentence queue, sentence highlight, sentence fallback, popup size: all 5 DEFECT on 1.1.38, all 5 OK on 1.1.39. Sweep: loads, 0 manifest errors, 0 install warnings, 0 runtime errors. `ls-check`: 0 fail. How the voices sound on Windows, macOS and ChromeOS is unverified until heard there.

## : |2026-03-08|||Fix remaining contrast failures across all 4 themes

**Problem:** |2026-03-08|||Fix remaining contrast failures across all 4 themes
**Details:** Darken beige --ls-text-muted (#8b6f47 -> #6b5630) for 5.5:1 on glass.
Fix settings header-sub, setting-desc, hint, and footer to use
--ls-text-dark instead of --ls-text-muted. Remove opacity from
footer elements on gradient (need full contrast at deepest point).
Ko-fi button uses fixed #b92d5d background for 5.8:1 with white text.
**Files:** lib/lovespark-base.css,lib/lovespark-footer.css,popup/popup.css,settings/settings.css
**Commit:** 0c305f4

## : |2026-03-08|||Fix hover/focus/component contrast across all themes (v1.1.0)

**Problem:** |2026-03-08|||Fix hover/focus/component contrast across all themes (v1.1.0)
**Details:** - Add --ls-focus-ring and --ls-btn-hover-bg per-theme variables
- Button hover/active states use deeper colors (4.5:1+ white text)
- Focus outlines use darker ring colors (3:1+ against backgrounds)
- Toggle checked state uses focus-ring color (passes beige 3:1)
- Slider thumb uses focus-ring color for component contrast
**Files:** guide/guide.css,lib/lovespark-base.css,manifest.json,popup/popup.css,popup/popup.html
**Commit:** 10a79ae

## : |2026-03-08|||Chrome Web Store readiness audit fixes (v1.0.9)

**Problem:** |2026-03-08|||Chrome Web Store readiness audit fixes (v1.0.9)
**Details:** Bundle UI fonts locally (DM Mono, Lora, Press Start 2P) replacing
Google Fonts CDN — eliminates external requests and privacy concern.
Fix WCAG 2.1 AA contrast ratios across all 4 themes. Increase touch
targets to 32px minimum. Respect prefers-reduced-motion for message
rotation. Add ARIA labels to preset buttons, TTS FAB, and disabled
**Files:** .gitignore,README.md,content/agents/TTSAgent.js,fonts/DM_Mono_300.woff2,fonts/DM_Mono_400.woff2
**Commit:** f13a6a9

<!-- Format:
## YYYY-MM-DD: Short Title

**Problem:** What went wrong or needed changing
**Root cause:** Why it happened
**Fix:** What was done to resolve it
-->


## 2026-03-28: Fleet-wide automation regression — broken CSS variables + missing footers

**Problem:** A post-swarm-audit automation run injected `lovespark-tokens.css` and `lovespark-base.css` into popup.html, and replaced `--ls-pink-accent` with undefined `--ls-btn-bg` in popup.css. This broke toggle colors (rendered transparent) and changed disabled opacity from 0.4 to 0.9. Footer buttons were also missing from 26 extensions.
**Root cause:** Batch automation (`sync-shared-lib.sh` or swarm pass) overwrote extension CSS without validating variable definitions. The `--ls-btn-bg` variable was never defined in any CSS file.
**Fix:** Reverted all 76 git repos to last committed state. Fixed 3 extensions (cookie-nuke, breathe, planner) that had the bug baked into commits. Added footer buttons (LoveSpark Suite, Ko-fi, Report a Bug) to all 26 missing extensions. Updated shared lib footer to make LoveSpark Suite a proper link to lovespark.love. Deployed `guard-fleet-sync.sh` — 4-gate pre-sync validator that blocks automations introducing undefined CSS variables.
**Files:** popup.css, popup.html, lib/lovespark-footer.js, lib/lovespark-footer.css
**Commit:** fleet-wide fix, multiple commits

## 2026-12-05: Source of the live 1.1.38 brought into git

**Problem:** The package live on the Chrome Web Store, "Cozy - Dyslexia Reader & Accessibility Tools" 1.1.38, was built on 2026-10-02 outside git and uploaded. This folder still held 1.1.37 under the old name "Cozy: ADHD & Dyslexia Accessibility Toolkit", with the broad cookie selectors that could hide page content and leave the page unscrollable.
**Root cause:** The 2026-10-02 build edited a copy of the source and its edits never came back into a repository.
**Fix:** Every file of `cozy-dyslexia-reader-accessibility-tools-1.1.38-chrome.zip` copied in with identical bytes (9 files: 8 changed, 1 new). `manifest.json` is the package's, byte for byte (version 1.1.38, no Firefox `browser_specific_settings` block: the October build kept the Firefox manifest separately).

What the October build changed (read from the diffs against 1.1.37):
1. "Hide cookie banners" no longer hides real page content: `styles/distraction-rules.css` drops the substring selectors `[class*="cookie"]`, `[id*="cookie"]`, `[class*="consent"]`, `[class*="gdpr"]`, `[id*="consent"]`, `[aria-label*="cookie" i]` for 19 named CMP containers and specific `cookie-banner`/`consent-banner`-style patterns, each excluding `html`, `body` and `main`. "Hide floating" drops `[class*="popup"]`, `[class*="newsletter"]` and `[class*="subscribe-modal"]`.
2. Pages stay scrollable after a banner is hidden: new `content/consent-scroll.js` (`LoveSparkConsentScroll`, same file as the cookie blocker's) unlocks `html`/`body` overflow or `position: fixed` only while a recognised consent element is hidden and no other visible dialog is open, and restores the prior inline values when stopped. `DistractionAgent.js` starts it when the agent is enabled with `hideCookieBanners` on and stops it otherwise and on destroy; `service-worker.js` injects it just before `DistractionAgent.js`.
3. Name and listing: "Cozy - Dyslexia Reader & Accessibility Tools" in the English locale, the action `default_title` and the popup, settings and guide page titles; new description without the "No data collected" claim.

No later change in this repo was lost: the work captured on 2026-10-08 (commit 56714b8) is already in the package.
**Verified:** `tools/fleet-test/package_parity.py` exits 0 (115 files, 0 not reproduced). `sweep.py` for this folder: see the 2026-12-05 audit report.

## 2026-12-06: 1.1.40: `tabs` permission removed

Found by the release check comparing against the live package (downloaded from Google's update server), then confirmed by asking Chromium for the warnings (`tools/fleet-test/perm_warnings.py`, `chrome.management.getPermissionWarningsByManifest`). Drops the `tabs` permission. It was redundant: Cozy's access to every site already lets it read a tab's address, and Chrome showed no extra warning for it. No change in what Cozy does. After the change: Chromium reports the same warnings as the live version.
