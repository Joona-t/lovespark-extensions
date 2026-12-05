# Pomodoro Timer & Site Blocker | LoveSpark

A calm Pomodoro timer with a built-in website blocker, a task list and session statistics, built neurodivergent-first. Everything stays in your browser: no ads, no accounts, no data collection.

Part of the [LoveSpark Suite](https://github.com/Joona-t) — free, open-source browser extensions for a calmer internet.

## What it does

- **Pomodoro timer**: focus sessions (25 min by default), short breaks (5 min) and a long break (15 min) every 4 sessions; every length is adjustable. Breaks can start on their own after a focus session (on by default), and focus after a break (off by default). The toolbar badge shows the minutes left, or ⏸ while paused.
- **Site blocker**: during a focus session the sites on your block list are blocked by the browser's own `declarativeNetRequest` engine and you see a gentle block page with the time remaining, an encouragement and a Go Back button. The list starts with ten common distractions (reddit.com, x.com, youtube.com and others) and is yours to edit; blocking can be switched off. When blocking comes on, a tab already open on a blocked site is sent to the block page too.
- **Notifications** when a focus session or break ends, and an optional soft chime (off by default) with a volume slider and a test button.
- **Tasks** on the full timer page: add tasks with a pomodoro estimate, pick the active one, tick them off, edit them and drag them into order. Each finished focus session counts toward the active task.
- **Floating timer**: a small draggable timer pill on the pages you open while a session is running or paused. It can be hidden in Settings, and its position reset.
- **Stats**: sessions and focus minutes today and in total, the current and longest day streak.
- **Seven themes** (Retro Pink, Dark, Beige, Slate, Sakura Pink, Persimmon Orange, Espresso) from the "Change Theme" menu.

## How to use

1. Click the toolbar icon, pick Focus, Short Break or Long Break, and press **Start**.
2. **Full timer** opens the timer in a tab with the task list; **Settings** opens durations, auto-start, the block list, sound, the floating timer, companion apps and your stats (**Reset Stats** asks first).
3. Add or remove blocked sites under Settings → Site Blocking (plain host names such as `example.com`).

## Permissions

- `storage` — save your settings, block list, tasks, timer state and statistics on your own device (`chrome.storage.local`)
- `alarms` — end each focus session and break on time even when the popup is closed and the service worker is asleep
- `declarativeNetRequest` — block the sites on your block list during focus sessions; the browser applies the rules, the extension does not see the pages you visit
- `notifications` — tell you when a session or break ends
- Host access to all sites (`<all_urls>`) — you can put any site on your block list, so the blocking rules and the block page must be able to apply anywhere; and the floating timer's content script runs on the pages you open. That script draws its own element in a Shadow DOM and reads only the timer's settings from extension storage, never the page, its text, forms or address. At the moment blocking comes on, the service worker compares the host names of the open tabs with your block list once, in memory; nothing is stored or sent.

## Companion apps (off by default)

Settings → Companion Apps has a switch, **off by default**. While it is off, every request from another extension is refused. When you turn it on, another extension installed in this browser (meant for LoveSpark Planner and the Mission Control bridge) can ask for your task list, completed tasks and focus counts; the answer goes straight to that extension inside your browser, never to a server.

## Install

- Chrome Web Store: listed as "Pomodoro Timer & Site Blocker - LoveSpark"
- Manual: open `chrome://extensions`, turn on Developer mode, click "Load unpacked" and choose this folder

## Development

- Icons: `python3 generate_icons.py` (Pillow) writes `icons/icon-16.png`, `-48` and `-128`.
- Browser tests (headless Chromium, from `tools/fleet-test` in this repo): `python locked.py probe_focus.py pomo-state-alarm pomo-worker-sleep pomo-local-day pomo-blocking-off pomo-lookalike pomo-link-block pomo-open-tab pomo-go-back pomo-badge-messages pomo-auto-start pomo-blocked-mascot pomo-popup-height`
- Firefox: `manifest.json` keeps the `browser_specific_settings.gecko` block.
- Privacy policy: [PRIVACY.md](PRIVACY.md).

## Privacy

- No data collection, no analytics or telemetry
- Nothing is sent to any server: all processing happens locally
- Settings, block list, tasks and statistics stay in `chrome.storage.local`
- Open source (MIT)

## License

MIT — see [LICENSE](LICENSE)
