# Anti Brainrot — Changelog

## 1.0.44 (2026-12-05)

- Hide Shorts now covers YouTube's current Shorts shelves and cards (search results, feeds, watch page), the guide entry by its link, and the channel's Shorts tab
- A `/shorts/<id>` link opens the same video in the normal watch page while Hide Shorts is on
- Runs only on www.youtube.com and m.youtube.com (no longer on YouTube Studio or YouTube Music)
- Hide Sidebar no longer hides live chat when Hide Live Chat is off
- Disable Autoplay works again on a full page load: it waits until YouTube's player has started (a click before that was ignored, so the next video played). One check per watch-page navigation, the toggle clicked at most once, nothing left running afterwards
- Popup: at most 520 px tall with a scrolling body; the settings button has its own row below the toggles

## 1.0.14 – 1.0.43

- Store listing, locale and shared-library updates (see BUGS_AND_ITERATIONS.md)

## 1.0.13

- Bump patch version for CWS submission prep

## 1.0.12

- Shared library sync (lovespark-base.css, lovespark-fonts.css, lovespark-footer)

## 1.0.0

- Initial release
- Hide-by-default architecture: CSS hides distractions at document_start
- 16 toggleable features across 4 groups:
  - **Feed & Recommendations:** Homepage feed, sidebar, end screen, Shorts, Mix/Radio
  - **Video Page:** Comments, description, live chat, merch/offers
  - **UI & Controls:** Video buttons, channel info, notification bell, annotations, playlist panel
  - **Behavior:** Disable autoplay
- Master toggle to enable/disable all blocking
- 4 themes: Retro Pink, Dark, Beige, Slate
- Settings page for advanced configuration
- Sparky mascot integration
- WCAG 2.1 AA accessible (all contrast checks pass)
- Privacy-first: local storage only, zero data collection
- Cross-browser support (Chrome + Firefox via gecko ID)
