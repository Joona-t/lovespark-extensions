# Privacy Policy: Cozy - Dyslexia Reader & Accessibility Tools (LoveSpark)

**Effective date:** 2026-12-05 · **Applies to extension version:** 1.1.39

Cozy is a free, open-source browser extension. **It does not collect, transmit, sell or share any data.** Everything it remembers stays on your device.

## What Cozy stores, on your device only

Using the browser's `chrome.storage.local`:

- your settings for each tool (fonts, tint, ruler, focus, sensory, distraction hiding, read aloud, reading mode);
- the sites where you switched Cozy off;
- the reading voice you chose, one per language (the voice's identifier on your device, nothing else);
- your popup theme.

Uninstalling Cozy, or clearing its storage, removes all of it.

## What Cozy sends

Nothing. No analytics, no telemetry, no accounts, no servers, no advertising, no cloud sync. All fonts and code are inside the extension.

## Read aloud

Read aloud uses the speech voices already installed on your device, through the browser's built-in speech feature. The text is spoken by your own computer.

Some browsers also list voices that work over the internet, for example Chrome's "Google" voices or Microsoft Edge's "Online (Natural)" voices. Using one of those would send the text being read to Google or Microsoft. Cozy leaves them out: it never offers them in its voice list and never picks one by itself. Cozy always names the on-device voice it reads with, so the browser is never left to choose one. If your device has no voice of its own, Cozy does not read aloud.

## Permissions

- `storage`: keep the settings above on your device.
- `scripting` and access to all sites: apply the reading tools to the pages you visit. Page content is changed on your screen only and is never copied anywhere.
- `tabs`: know when a tab has finished loading so the tools can be applied, and show the current site's name in the popup.
- `activeTab`: apply Cozy to the current tab when you use the popup.

## Contact

Questions or bug reports: the LoveSpark extensions repository on GitHub (Joona-t/lovespark-extensions), Issues.
