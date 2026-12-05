# Privacy Policy — Porn Blocker Rewire Brain 🧠

**Effective date:** 2026-12-05 · **Applies to version:** 2.4.9

Porn Blocker Rewire Brain is a free, open-source browser extension built by LoveSpark. It is designed from the ground up to protect your privacy: everything it does happens entirely inside your own browser. **It collects no personal data, sends nothing to any server, and has no accounts, no analytics, and no ads.**

This policy explains, in plain language, exactly what the extension stores and what it does — and does not — do with your information.

---

## What we store

Everything the extension saves is kept **locally on your own device**, inside your browser's private extension storage (`chrome.storage.local`). It never leaves your computer. Some of it is personal, so here is all of it:

- **Your block lists** — the domains and subreddits you add yourself.
- **Your settings** — theme, the page "Go to My Focus Page" opens, the reflection countdown, image-blur on/off and sensitivity, journal reminder time.
- **Your streak, XP and counters** — streak dates, sobriety start time, XP, how many sites were blocked and images blurred.
- **Blocked sites** — the **host name** (for example `example.com`) and time of the last 100 blocks. Not the full address of the page. (Version 2.4.7 and earlier stored full addresses; 2.4.8 reduces those it finds to host names.)
- **Your reflection log** — when you reach "I still want to go there" on the block screen: the host name, the time and the note you typed, if any. Entries older than 30 days are deleted.
- **Sites you noted** — sites you noted on the block screen as missing from the block list (a host name or `r/<subreddit>`). They are not reported to anyone.
- **Your journal** — your daily journal entries (up to 365).
- **Your reason** — what you wrote at onboarding about why you are doing this.

There is no profile, no login and no identifier. The data exists only so the extension can work and show you your progress. In **Settings → Your Data** you can **export** all of it as a JSON file or **delete all of it** at once. Uninstalling the extension also deletes it.

**Pages you visit.** To catch blocked sites the browser's rules miss, the extension's own background script is told the address of each page you open and checks it against the block lists; the address is stored only if the page is blocked, and then only as a host name. To blur explicit images, a classifier looks at images on the pages you visit, inside your browser; nothing about the images is stored except a count.

**Websites can tell the extension is installed.** The image blur needs some extension files to be readable by web pages, and it marks the page it works on, so a website's own scripts can detect that this extension is installed. A future version will move the classifier out of the page to close this; until then, turn image blur off in Settings if this matters to you (the block page itself still has to be reachable for blocking to work).

---

## What we transmit

**Zero data is transmitted externally. None.**

- No analytics.
- No telemetry or usage tracking.
- No crash reporting.
- No external servers, APIs, or cloud sync of any kind.
- No selling, sharing, or transfer of data to anyone — because no data ever leaves your device in the first place.

Nothing you do in this extension is sent anywhere. There is no "phone home." All processing happens locally in your browser.

---

## Permissions

The extension requests only the permissions it genuinely needs to do its single job — helping you block distracting content and build streaks. Each one is explained below.

- **`storage`** — Saves your blocklist, settings, streaks, and counters locally on your device so they persist between sessions. This is the only place your data lives.
- **`declarativeNetRequest`** — Lets your browser block requests to the sites on *your* blocklist using rules the browser itself enforces. The extension never sees the contents of your traffic; it simply hands the browser a set of block rules to apply.
- **`declarativeNetRequestWithHostAccess`** — Allows those same blocking rules to apply across the sites you've chosen to block, regardless of which site they're on. Used purely to make your block rules effective everywhere they need to be.
- **`tabs`** — Used to open the extension's own pages (welcome page, dashboard) in a new tab, and for one check: at the moment the block list changes or the shield comes on, the extension looks once at the addresses of your open tabs and sends a tab that is on a blocked site to the block page, so a block also holds in a tab that was already open. The addresses are compared in memory and are not stored, logged or sent; tab titles are never read, and tabs are not watched after that.
- **`alarms`** — Schedules time-based actions inside your browser, such as resetting daily counters, advancing your streak at the right time, or triggering reminders you've enabled. No external scheduling service is involved.
- **`notifications`** — Shows you local browser notifications, such as streak milestones or reminders you've turned on. Notifications are generated entirely on your device.

---

## Host permissions

The extension declares **`<all_urls>`** host access. This is required so that your blocking rules and redirect behavior can work on **any** site you decide to block — the extension cannot know in advance which sites you'll add to your blocklist, so it must be able to act across the web.

**What this broad access is NOT used for:**

- It is **not** used to record your browsing history: a page's address is checked against your block lists, and only a blocked site's host name is kept (see "What we store").
- It is **not** used to transmit which pages you visit to anyone.
- It is **not** used to inject ads, trackers, analytics, or any third-party code.
- It is **not** used to read or collect page text, form data, passwords, or anything you type on websites.

The access exists to apply the block rules wherever you need them and to blur explicit images on any page. Nothing observed in doing that is sent anywhere.

---

## Third-party services

**None.** This extension uses no third-party services, SDKs, libraries-as-a-service, trackers, advertising networks, or external APIs. There are no outside parties involved in any part of how it works.

---

## Children's privacy

This extension collects **no personal data from anyone**, including children under 13. Because there is no data collection, no accounts, and no transmission of any information, it is safe for users of all ages. We do not knowingly — or unknowingly — gather personal information from children, because we gather no personal information at all.

---

## Changes to this policy

If this policy ever changes, the updated version will be published in the public source repository, and the **Effective date** and **version** at the top of this document will be updated. Because the extension and its policy are open source, the full history of any changes is visible to everyone:

https://github.com/Joona-t/lovespark-extensions/tree/main/privacy/porn-blocker-rewire-brain

---

## Contact

Questions, concerns, or privacy reports? Please open an issue:

https://github.com/Joona-t/lovespark-extensions/issues

---

## Open source / verification

You don't have to take our word for any of this. **Porn Blocker Rewire Brain is fully open source.** Every claim in this policy can be independently verified by reading the source code:

https://github.com/Joona-t/lovespark-extensions/tree/main/privacy/porn-blocker-rewire-brain

If you find anything that contradicts this policy, please report it via the issues link above.
