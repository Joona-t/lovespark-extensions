# Changelog

## 1.0.32 (2026-12-05)

- LICENSE: the copyright holder's name is spelled correctly (Joona Tyrninoksa)
- Carries the shared library sync of 2026-12-05 (fleet commit cacb062: keyboard theme menu, 32 px footer targets, footer buttons side by side, reduced motion, local-day helper), which landed after 1.0.31 without a version bump
- This changelog brought up to date with the manifest (it stopped at 1.0.17)

## 1.0.31 (2026-12-05)

- A promoted post that Reddit inserts as the added node itself (for example a `<shreddit-ad-post>` appended directly) is now hidden; before, only the added node's descendants were searched
- Name "Ad Blocker for Reddit - LoveSpark" and the new short description in the English locales, the popup title and the toolbar tooltip (from the 2026-10-02 package that was built outside git and never uploaded)

## 1.0.30 (2026-07-09)

- `popup.html` no longer loads `lovespark-tokens.css` twice (`lovespark-base.css` already imports it); `lib/lovespark-tokens.css` refreshed with identical token values

## 1.0.18 – 1.0.29 (up to 2026-04-20)

No per-version notes exist for these numbers: they were set by automated overnight passes, and git records the manifest going from 1.0.7 straight to 1.0.29 in one commit (14109f1, 2026-04-20). That commit, as a whole:

- Shared library synced (`lib/` badge, base, footer, lifecycle, popup, theme; `lovespark-tokens.css` added)
- Popup: `role="dialog"` with a label, `aria-expanded` on the theme button, polite live regions on the theme label and message; the private theme code replaced by the shared `LoveSparkTheme`
- `content.js`: the batched counter write tidied; empty `catch` blocks now log a warning
- README and store screenshots added

## 1.0.17

- Bump version for CWS submission
- Shared library sync

## 1.0.16

- Add shreddit-post promoted-label selector for latest Reddit SPA
- Add article promoted-label selector fallback
- Full accessibility audit pass (39/39 checks)
- 54-locale i18n support

## 1.0.15

- Text-based fallback: detect "Promoted" labels and hide parent post cards
- Sidebar ad selectors (shreddit-ad, ad-container, premium-banner)
- Debounced storage writes (3s flush) to reduce write overhead

## 1.0.14

- MutationObserver for infinite scroll feeds
- Support for old.reddit.com, new.reddit.com, sh.reddit.com
- Daily reset counter with today/total stats

## 1.0.0

- Initial release
- Hides promoted posts on new Reddit and old Reddit
- No network requests, no data collection
- LoveSpark branded popup with Sparky mascot
