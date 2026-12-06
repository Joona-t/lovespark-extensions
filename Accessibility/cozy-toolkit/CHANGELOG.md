# Changelog

All notable changes to Cozy: ADHD & Dyslexia Accessibility Toolkit.

## [1.1.40] - 2026-12-06
- Drops the `tabs` permission. It was redundant: Cozy's access to every site already lets it read a tab's address, and Chrome showed no extra warning for it. No change in what Cozy does.

## [1.1.39] - 2026-12-05
- Read aloud only ever speaks with a named on-device voice: with no voice for the page's language it uses another on-device voice and says so; with no on-device voice at all it does not read and says why (the browser is never left to pick a voice, which could be an online one)
- Read aloud picks the most natural voice the device has for the page's language (local voices only; online voices, which would send the text to a server, are never offered or chosen); waits for the voice list when it arrives late
- Reads sentence by sentence in a queue: pause, resume, stop, previous, next and speed act at once; the reading position is kept
- Highlights the sentence being read, and the word where the voice reports word boundaries; colours follow the popup theme and Windows high-contrast mode
- Reading bar: voice picker (remembered per language), speed buttons, sentence counter; every control named and at least 32 px
- Popup: the page scrolls inside 520 px instead of cutting content off; every control at least 32 px; settings button moved out of the theme row to its own row; sliders and menus have accessible names
- Shared LoveSpark library brought up to date (keyboard theme menu, 32 px footer links, reduced motion)
- Firefox manifest block restored; PRIVACY.md and STORE-LISTING.md added

## [1.1.38] - 2026-10-02 (source brought into git 2026-12-05)
- Renamed to "Cozy - Dyslexia Reader & Accessibility Tools"
- Cookie-banner hiding narrowed to named consent containers; never hides html, body or main
- Pages stay scrollable after a consent banner is hidden (content/consent-scroll.js)

## [1.1.23] - 2026-04-13
- Fleet maintenance pass: screenshots, CWS readiness

## [1.1.0] - 2026-03-08
- Fix hover/focus/component contrast across all 4 themes
- Add --ls-focus-ring and --ls-btn-hover-bg per-theme variables
- Toggle checked state passes 3:1 on beige
- Slider thumb uses focus-ring color for component contrast

## [1.0.9] - 2026-03-08
- Bundle UI fonts locally (DM Mono, Lora, Press Start 2P) — remove Google Fonts CDN
- Fix WCAG 2.1 AA contrast ratios across all 4 themes
- Increase touch targets to 32px minimum
- Respect prefers-reduced-motion for message rotation
- Add ARIA labels to preset buttons, TTS FAB, disabled badges

## [1.0.0] - 2026-03-08
- Initial release: Cozy Accessibility Toolkit
- 4 presets: Dyslexia, ADHD, Sensory, Low Vision
- Font & Typography with OpenDyslexic, Lexend, Atkinson Hyperlegible
- Bionic Reading mode with 3 intensity levels
- Reading Ruler with configurable height, opacity, color
- Color Tint overlay with brightness, contrast, temperature controls
- Color blindness filters (protanopia, deuteranopia, tritanopia)
- Reading Mode with max-width and background color
- Paragraph Focus with dim level and lock-on-click
- Sensory Controls: freeze animations, hide GIFs, reduce motion, pause autoplay
- Hide Distractions: sidebars, ads, cookie banners, floating elements, comments, social
- Text-to-Speech with speed and voice selection
- Writing Comfort: font and spacing in forms
- Large Cursor option
- Per-site settings and disable list
- 4 themes: Retro Pink, Dark, Beige, Slate
