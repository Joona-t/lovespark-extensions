# Chrome Web Store naming and listing research (2026-12)

Fetched and written 2026-12-05. Scope: how Chrome Web Store (CWS) search ranks items, hard limits and policy text, what each LoveSpark item competes with, and a proposed name and short description for each item.

How this was gathered, so you can judge it:

- Google documentation: fetched as raw HTML with `curl` and the article text extracted, so every quote below is verbatim from that fetch (not a model summary). URL and fetch date 2026-12-05 are given per quote.
- Store search pages: the built-in browser pane refuses `chromewebstore.google.com`, but plain `curl` of `https://chromewebstore.google.com/search/<query>?itemTypes=EXTENSION&hl=en` returned server-rendered result cards (no sign-in; no consent cookie was set). Each result's detail page was then fetched for its user-count label and rating. Fetch origin was Finland, language `hl=en`; results may differ by region and signed-in state `[unverified: not tested from other regions]`.
- "Users" in section (d) are the labels the store shows on the public page. They are rounded buckets: the cursor pack shows "1,000 users" on its public page on 2026-12-05 while the dashboard figure you gave is 1,906. Treat all competitor numbers as floors that may understate by up to about 2x. Cells marked `n/a` mean my parser did not get a value after 5 retries; they are not zero.
- Nothing here is Google search-volume data. CWS publishes none. Where I rank "queries a person would type" it is my judgement from the result pages, not a measured volume.

## (a) Ranking factors and evidence strength

Evidence grades: **A** = Google states it; **B** = Google implies it or one third-party dataset with a stated method; **C** = practitioner anecdote or vendor claim without a control; **D** = nobody has measured it.

| # | Factor | What is known | Grade |
|---|---|---|---|
| 1 | Name and description relevance feed search ranking | Google: "Relevancy: Search ranking and recommendations are ordered based on the item name, description relevancy, popularity, and user experience." (support.google.com/chrome_webstore/answer/12225786, 2026-12-05). Google's developer page adds: "search returns a list of items that are ranked based on a number of criteria, including metadata from your item's listing page." (developer.chrome.com/docs/webstore/discovery). Weights are not published. | A (existence), D (weights) |
| 2 | Popularity: ratings and usage | Google: "User popularity: The number of ratings and the average rating are taken into account when prioritizing items." (same help page). Google: "Ranking is performed by a heuristic that takes into account ratings from users as well as usage statistics, such as the number of downloads vs. uninstalls over time." (developer.chrome.com/docs/webstore/discovery and /best-listing). So uninstall rate is an official input. | A |
| 3 | The title is the heaviest text field | Not stated by Google. Practitioner data: Extension Ranker (a rankings-tracker vendor) logged daily search ranks; of 381 extensions that changed their title, 54% moved at least one keyword 3+ positions within 14 days versus 14% of 1,184 that did not; in the one case checked by hand (Mailmeteor, about 60K users) the phrase removed from the title went from average rank 1.0 to 11.0 while the phrase added went from about 7.7 to 1.8. The author says confounds were not ruled out. (extensionranker.com/blog/chrome-extension-title-changes-rankings). Same vendor: of #1 results it tracks, "only 44% have every word of the query in their title", so user mass, ratings and partial matches also carry rank. | B/C |
| 4 | Relevance sets the tier, popularity orders within it | Extension Ranker model on about 120,000 top-20 records for about 900 keywords, 26 public features, error "about 4 positions on average": relevance of title, summary and description is the strongest group, then weekly users, then ratings and reviews, then badges. Correlational, vendor-built, install and uninstall data were not available to it. (extensionranker.com/blog/chrome-web-store-ranking-patterns). | C |
| 5 | The short description (summary) is seen everywhere but may rank less than the title | Google: the summary "is the main description of your item users see from the homepage, category pages and in search results." (/best-listing). Own observation 2026-12-05: the cursor pack's live summary contains "cute", "kawaii" and "Y2K Korean kawaii", yet it was absent from the first 8 results for "cute cursor" and "kawaii cursor" and absent from all 3 results for "y2k cursor" (section d). One item, first page only, so this is suggestive only. | C |
| 6 | Whether the long description is indexed | Google tells you to "Focus on the keywords that represent the most important features" and not "Add unnecessary keywords to your description in an attempt to improve search results", and warns this "can... result in an item being suspended". It never says the long description is or is not indexed. Sources conflict: Extension Ranker's model counts the description as part of relevance; the DEV author with 18 extensions says it "doesn't seem to rank for individual keywords the way a web page does" but affects click-to-install; UltraBlock says it has "less impact". | D (conflict) |
| 7 | Localised listings reach other languages | Google: the dashboard lets you set "Your item's language to allow users to search for extensions in their own language", and localised metadata "shouldn't significantly change the described set of features". Practitioners claim large gains (one says 40% of one extension's installs come from Japanese searches; another saw 2.7x installs after adding Korean and Spanish but calls localisation only a hypothesis). A developer thread on the Chromium Extensions group alleges keyword stuffing inside non-English locale strings is why unrelated items rank for "airtable" (the claim is by a developer, not by Google; Google's reply was generic). Whether `_locales` names rank across languages in the same search is untested. | C/D |
| 8 | Badges | Google: badge holders "may receive higher rankings in search and filtering". Extension Ranker: weight "much lower than most developers assume". Agree it exists; disagree on size. | A (exists) / C (size) |
| 9 | Install velocity and recency of reviews | Not stated by Google. Claimed by two practitioner posts (recent reviews outweigh old ones; weekly active users strongest signal) with no controlled test. ExtensionBooster's 2026 "algorithm changed" post asserts a tier list of signals without any data; treat as unsupported. | C |
| 10 | Mature rating hides you from logged-out search | Google: "Extensions with mature content will not appear in Chrome Web Store search for users that are not logged in." (/cws-dashboard-listing). Relevant to the porn blocker only if it is marked Mature; it contains no mature content. | A |

Academic work. I found no peer-reviewed study of Chrome Web Store search ranking or of extension-store discovery. Closest: Strzelecki, "A Framework for App Store Optimization" (arXiv 1905.11668, 2019), which samples 49,990 Google Play and iTunes apps and finds that "Names and descriptions of mobile apps are not fully utilized"; it describes metadata use, it does not test ranking effects. Sensor Tower's 2015 Google Play correlation study (top 100 results for 14,000 keywords, 550,000 apps; the vendor itself says it "doesn't define direct causation") reports that adding a keyword to the title coincided with a ranking boost, that repeating it twice helped much less, that a higher share of title characters devoted to keywords went with better rank, and that keyword position near the front of the title gave "a minor" boost. Mobile ASO transfers only loosely: a different store, algorithm and era.

Where sources agree: a descriptive, keyword-bearing title matters most; stuffing is penalised; ratings and usage matter; do not change many things at once. Where they conflict: title length advice (75 hard cap, 36, 45), whether the long description ranks, how big badges are, whether CWS has native A/B tests (ExtensionBooster says none; another source says "CWS Experiments"; I could not confirm either in Google's docs). What nobody has measured: any causal effect of a rename on installs with a control group; the weight of the summary versus the title; whether `_locales` text ranks across languages; search volume per query.

## (b) Hard limits and policy quotes

All fetched 2026-12-05.

| Item | Limit or rule | Source and exact text |
|---|---|---|
| Manifest `name` | 75 characters max | developer.chrome.com/docs/extensions/reference/manifest/name: "a short, plain text string (maximum of 75 characters)". Locale-specific via `_locales`. |
| Manifest `short_name` | 12 characters recommended | .../manifest/short-name: "maximum of 12 characters recommended... If this key is not specified, a truncated version of the "name" key will be used." Not a ranking field per any source. |
| Manifest `description` (the summary) | 132 characters max, plain text | .../manifest/description: "no more than 132 characters". /best-listing: "132 characters or less". |
| Where name and summary live | Manifest, not the dashboard | /cws-dashboard-listing: the Store listing tab is "where you can add information about your item that isn't included in the metadata of the manifest, such as a long description, screenshots". So a name or summary change ships as a new package version and waits for review. |
| Title advice | Brevity, accuracy, no stuffing | /best-listing: "The title of your extension should accurately reflect the extension's core function." "Clear and descriptive", "Concise: Shorter titles are easier to remember", "Unique: Avoid titles that are similar to existing extensions." Don't: "Stuff the title with keywords. Short, catchy names are more memorable to users." |
| Summary advice | No superlatives, no naming competitors | /best-listing: Don't "Include generic descriptions like "best extension ever", superlatives like "greatest" and "fastest", or specifically reference similar or competing extensions." |
| Long description | Start with what it does | /cws-dashboard-listing: "Start your description with a concise statement of what your item does... Be detailed but ensure it complies with the Keyword spam policy." /best-listing: "The ideal format is an overview paragraph followed by a short list of main features... Avoid typos and symbols that commonly distract the user." (emoji count as symbols; the porn blocker and flappy names carry emoji in the repo.) |
| Keyword spam | Definition and numbers | /program-policies/listing-requirements: "Keyword Spam is the practice of including irrelevant or excessive keywords in an extensions description in an attempt to manipulate its ranking, resulting in a spammy, negative user experience. We don't allow extensions with irrelevant or excessive metadata. Developers should focus on providing a clear and well-written description that uses keywords appropriately and in context." Examples: "Lists of sites/brands/keywords without substantial added value"; "Lists of regional locations"; "Unnatural repetition of the same keyword more than 5 times". |
| Spam FAQ | Counts | /program-policies/spam-faq: "it's best to keep instances of a specific keyword to under 5"; "do not list more than five" supported sites or brands; "Don't provide information that is not directly relevant to the extension"; "Do not mention one word or phrase repeatedly in the description even if it is the primary purpose of the extension, unless its use is critical." |
| Misleading metadata | Rejection | /listing-requirements: "We don't allow extensions with misleading, inaccurate, incomplete, improperly formatted, non-descriptive, out of date, or inappropriate metadata, including but not limited to the extension's description, category, developer name, title, icon, screenshots, and promotional images." |
| Click-bait | Rejection reason | /troubleshooting lists as a removal reason: "The extension metadata contained click-baity content designed to attract the attention of users and entice them to install." |
| Ranking manipulation | Banned | /spam-and-abuse: "Developers must not attempt to manipulate the placement of any extensions in the Chrome Web Store. This includes... inflating product ratings, reviews, or install counts by illegitimate means, such as fraudulent or incentivized downloads, reviews and ratings." Relevant to any "please review us" prompts: no incentives. |
| Status claims | Banned | /impersonation-and-intellectual-property: "Any metadata that misrepresents the extension's or developer's current status or performance on the Chrome Web Store (e.g. "Editor's Choice" or "Number One") is not allowed." |
| Impersonation and trademark | Applies to any brand | Same page: "Don't pretend to be someone else, and don't represent that your product is authorized by, endorsed by, or produced by another company or organization, if that is not the case." and "Don't infringe on the intellectual property rights of others, including patent, trademark...". Reddit and Flappy Bird are not Google marks, so this general text is the only rule I found; it does not say whether naming a service you work on ("Reddit Ad Blocker") is allowed. Many live competitors do exactly that `[unverified: that is not a statement that it is safe]`. |
| Google trademarks | "for" form | developer.chrome.com/docs/webstore/branding: "Don't use any Google trademarks or any confusingly similar marks as the name of your extension or company without written permission from Google." and "If your product is compatible with a Google product, make reference to that Google product by using the text "for", "for use with", or "compatible with", and be sure to include the ™ symbol with the Google trademark. Example: "for Google Chrome™"." Attribution: "Google Maps is a trademark of Google LLC. Use of this trademark is subject to Google Permissions." YouTube is a Google brand; I did not open Google's published trademark list to confirm the exact entry `[unverified]`. Competitor titles use "YouTube" bare and with "for Youtube™". |
| Repetitive content | One extension per experience | /spam-and-abuse: "We don't allow any developer, related developer accounts, or their affiliates to submit multiple extensions that provide duplicate experiences or functionality". Spam FAQ: "Multiple extensions with highly similar functionality, content, and user experience. If these extensions are each small in content volume, and provide the same single purpose, developers should create a single extension that aggregates all the content." Applies to Pink Ad Blocker / Popup Blocker / Reddit Ad Blocker, and to Cozy / Neurodivergent Reader (see section c). |
| Localised metadata | Must stay consistent | /cws-dashboard-listing: "Localized item metadata shouldn't significantly change the described set of features offered by your extension." A mismatch raises a non-blocking warning. |
| Brand suffix | No rule found | No Google text says a brand suffix costs rank. It costs characters and the 997-title study implies words in the title carry rank, so brand last or dropped is a judgement, not a rule. Live titles run to 74 characters in the HTML (for example a 74-character sponsor-skip title and a 74-character pomodoro title were live on 2026-12-05), so the 75 cap is real, but visual truncation length in cards is not stated `[unverified]`. Older advice of about 45 characters is repeated by practitioners; the table below keeps most names at or under 46 as a display-safety habit, not a limit. |
| Mature content | Search visibility | See factor 10. |
| Screenshots and promo | Required sizes | 1280x800 or 640x400, up to 5; small promo tile 440x280 appears "on the homepage, category pages, and in search results" (/best-listing). |

## (c) Proposed names and short descriptions

Rules applied: main query phrase first; brand last or dropped; every name describes what the extension does; no keyword repeated more than twice; no superlatives; no emoji in names or summaries (Google asks you to avoid "symbols that commonly distract"); `™` only on YouTube references, following Google's "for ... ™" form. Character counts are computed by script (Python `len`, so `™` and `–` count as 1). Names are all well under the 75 hard limit; summaries are all at or under 132.

Names were chosen from the competitor titles in section (d), not from search volume (none exists). The rename-with-care principle comes from the 997-title study: "every word currently in your title is holding up specific rankings, and removing it means handing those positions back" (extensionranker.com, 2026-07-19). So items already ranking for their real query are marked KEEP.

Repo notes that affect the table:
- The live store text differs from the repo for some items (the cursor pack's live summary says "21 cute cursor packs" while `_locales/en/messages.json` says "14"; Cozy's repo manifest says "Cozy: ADHD & Dyslexia Accessibility Toolkit" while the store title is "Cozy - Dyslexia Reader & Accessibility Tools"; "I Don't Want Cookies" in the repo is "Cookie Banner Blocker - LoveSpark" in the store; Pomodoro's repo manifest says "Pomodoro Focus Timer & ADHD Study Tool by LoveSpark"). Confirm which build is live before editing.
- The theme, link-cleaner and popup-blocker rows rest on the one-line descriptions you gave me and, for the popup blocker, its manifest text; I did not open the link-cleaner or theme source `[unverified: features claimed in those two summaries, in particular that the link cleaner strips UTM parameters and what colours the theme uses]`.

| # | Current store name | Recommended name (chars) | Alternative (chars) | Proposed short description (chars) |
|---|---|---|---|---|
| 1 | Aesthetic Pink Retro Cursor Pack by LoveSpark | **KEEP** `Aesthetic Pink Retro Cursor Pack by LoveSpark` (45) | `Kawaii Pink Cursor Pack – Cute Y2K Cursors` (42) | `Cute kawaii cursor packs: pink bunnies, ribbons, boba and Y2K Korean styles. Free custom cursors for Chrome, no tracking.` (121) |
| 2 | Pink Ad Blocker — Block Ads & Trackers | **KEEP** `Pink Ad Blocker — Block Ads & Trackers` (38) | `Cute Pink Ad Blocker – Block Ads & Pop-ups` (42) | `Cute pink ad blocker that blocks ads, pop-ups & trackers. Faster, cleaner browsing, no data collection, always free.` (116) |
| 3 | Anti Brainrot for YouTube — Block Shorts & Feed | `Block Shorts for YouTube™ – Anti Brainrot` (41) | `Block YouTube Shorts & Feed – Anti Brainrot` (43) | `Block YouTube Shorts, hide recommendations and the homepage feed. Stop doomscrolling and focus. Free, no tracking.` (114) |
| 4 | LoveSpark Retro Pink (theme) | `Aesthetic Pink Retro Theme by LoveSpark` (39) | `Retro Pink Theme – Pastel Y2K Aesthetic` (39) | `Retro pink aesthetic Chrome theme with soft pastel colors. Free, no tracking, by LoveSpark.` (91) |
| 5 | Cookie Banner Blocker - LoveSpark | `Cookie Banner Blocker – Hide Cookie Popups` (42) | `Cookie Banner Blocker - LoveSpark` (33) | `Hide cookie banners and GDPR consent popups automatically. Free cookie banner blocker, no tracking, no data collected.` (118) |
| 6 | Pomodoro Timer & Site Blocker - LoveSpark | `Pomodoro Timer & Website Blocker for ADHD` (41) | `Cute Pomodoro Timer & Website Blocker` (37) | `Cute Pomodoro timer with a built-in website blocker for ADHD focus and study sessions. Free, no ads, no data.` (109) |
| 7 | Cozy - Dyslexia Reader & Accessibility Tools | `Dyslexia Font & Bionic Reading Tools – Cozy` (43) | `Cozy: ADHD & Dyslexia Accessibility Toolkit` (43) | `Free dyslexia font, reading ruler, bionic reading and sensory controls for ADHD and dyslexia. No data collected.` (112) |
| 8 | Porn Blocker Rewire Brain | `Porn Blocker & NoFap Streak Tracker` (35) | `Porn Blocker – Rewire Your Brain` (32) | `Block porn and adult sites, track your NoFap streak and rewire your habits. Free, private, local-only, no data collected.` (121) |
| 9 | LoveSpark Reddit Ad Blocker | `Reddit Ad & Promoted Post Blocker` (33) | `Promoted Post Blocker for Reddit` (32) | `Hides promoted posts and sidebar ads on new and old Reddit. Free ad blocker for Reddit, no tracking, no data collected.` (119) |
| 10 | Flappy Waifu | `Flappy Waifu – Kawaii Anime Arcade Game` (39) | `Waifu Wings – Kawaii Bunny Girl Arcade Game` (43) | `Kawaii anime bunny girl arcade game: tap to fly, dodge neon pipes, chase combos and medals. Free, no ads, open source.` (118) |
| 11 | LoveSpark Notes | `Markdown Notes & Daily Brain Dump` (33) | `Calm Markdown Notes for ADHD & Coders` (37) | `Markdown notes with quick capture, a daily brain dump and version history. Calm, local-only, built for ADHD and coders.` (119) |
| 12 | Dreamy Garden | `Dreamy Garden – Cute Snake Game New Tab` (39) | `Caterpillar Snake Game – Dreamy Garden` (38) | `Cute caterpillar Snake game on your new tab. Cozy pastel dreamy vibes. Free, no ads, no tracking.` (97) |
| 13 | Neurodivergent Reader by LoveSpark | `Reading Ruler & Focus Reader for ADHD` (37) | `Neurodivergent Reader by LoveSpark` (34) | `Reading ruler, paragraph focus and dyslexia fonts to read any page calmly. Free and private, built for ADHD and dyslexia.` (121) |
| 14 | Aaron — Public Knowledge Unblocker | `Open Access Paper Finder – Aaron` (32) | `Aaron – Free Open Access Research Finder` (40) | `Finds free, legal open-access copies of paywalled research papers via OpenAlex. No tracking. In memory of Aaron Swartz.` (119) |
| 15 | Focus Blossom: Site Blocker & Digital Detox | **KEEP** `Focus Blossom: Site Blocker & Digital Detox` (43) | `Focus Blossom – Website Blocker & Digital Detox` (47) | `Block distracting websites and grow a flower garden the longer you resist. A gentle site blocker for focus and digital detox 🌸` (126) |
| 16 | LoveSpark Link Cleaner | `Link Cleaner – Remove Tracking Parameters` (41) | `Clean Link: Remove UTM & Tracking Parameters` (44) | `Remove tracking parameters like UTM from links and URLs automatically. Cleaner, privacy-first links. Free, no data collected.` (125) |
| 17 | YouTube Sponsor Skip (rejected) | `Auto Skip Sponsors for YouTube™` (31) | `Sponsor Skip for YouTube™ – Intros & Outros` (43) | `Auto-skip sponsor segments, intros and outros on YouTube with community-submitted data. Free, open source, no tracking.` (119) |
| 18 | LoveSpark Popup Blocker | `Cute Popup & Redirect Blocker` (29) | `Cute Popup Blocker - No Redirects, No Tracking` (46) | `Block pop-ups and unwanted redirects. Lightweight, free, private. No tracking, no data collected.` (97) |
| 19 | LoveSpark Read Aloud (draft) | `Read Aloud: Text to Speech for ADHD & Dyslexia` (46) | `Text to Speech Reader with Sentence Highlighting` (48) | `Free text to speech that reads any webpage aloud with sentence highlighting, ADHD speed presets and position memory. No tracking.` (129) |
| 20 | Are You Cooked? (draft) | `Tab Counter: Are You Cooked?` (28) | `Are You Cooked? – Tab Counter & Overload Alert` (46) | `Free tab counter that warns you when you open too many tabs. Sparky roasts your tab overload. No data collected.` (112) |
| 21 | Pink Anti-Doomscroll (draft) | `Stop Doomscrolling – Gentle Scroll Reminder` (43) | `Pink Anti-Doomscroll` (20) | `Gentle doomscroll reminders for Twitter/X, Reddit and Facebook: pink tint, soft nudges and sparkles. Free, no tracking.` (119) |

### Per-item reason, phrases for the long description, and flags

Phrases are meant to appear naturally once or twice each (Google's FAQ: under 5 instances per keyword, no brand lists longer than 5).

| # | Reason tied to competitor data | Phrases for the long description |
|---|---|---|
| 1 Cursor pack | KEEP. It is already #1 for "pink cursor" ahead of a 900,000-user rival, using the formula adjective-adjective-subject-noun ("Aesthetic Pink Retro Cursor Pack"). It does not surface for "cute cursor", "kawaii cursor" or "y2k cursor" although its summary contains those words, so the summary change (not the title) is the one test: add "kawaii" and "cute" as in the proposed text. Top "kawaii cursor" winners follow "[Character] Cursor - Kawaii Cursor for Chrome" (2,000 users and 5.0 for Chiikawa). Category: yours is Functionality & UI, the kawaii winners sit in Art & Design or Just for Fun; test that separately. | pink cursor; cute cursor; kawaii cursor; custom cursor for Chrome; Y2K cursor; Korean aesthetic cursor; bunny, ribbon and boba cursors; retro cursor pack |
| 2 Pink Ad Blocker | KEEP the name. It is #1 for "pink ad blocker" and "cute ad blocker" but no real rival appears for those two phrases (the other results are unrelated blockers), and "ad blocker" itself is held by 65M, 40M, 17M and 4M-user items. It cannot win the generic query. Its 3.0 rating rests on 2 ratings; one honest review prompt will move that more than any rename. | pink ad blocker; cute ad blocker; block ads; block pop-ups; block trackers; no data collection; free ad blocker; privacy-first |
| 3 Anti Brainrot | Winners use the literal phrase: "Youtube-shorts block" 400,000; "Remove YouTube Shorts" 300,000; FocusTube "Block YouTube Shorts, Hide Recommendations & Distractions" holds #3 with 8,000 users. Anti Brainrot is not in the first 8 for "block youtube shorts". The proposal puts "Block Shorts" first and uses Google's "for YouTube™" form; the alternative uses the plain phrase like competitors. Add the sentence "YouTube is a trademark of Google LLC. Use of this trademark is subject to Google Permissions." to the long description. | block YouTube Shorts; hide Shorts; remove YouTube recommendations; hide homepage feed; disable autoplay; hide comments; distraction-free YouTube; stop doomscrolling |
| 4 Retro Pink theme | Top "pink theme" results are 10,000 to 80,000 users with titles like "Pink Aura - Pastel Aesthetic Theme" and "Pink Workspace"; "retro pink" has no strong rival (you are #1 with 86 users). Reuse the cursor-pack formula. | pink theme; retro pink; aesthetic theme; pastel colors; Y2K style; Chrome theme; kawaii; LoveSpark |
| 5 Cookie banner | The current name already starts with the query. Top winner "I don't care about cookies" has 800,000 users and a 2.9 rating, so there is room. Drop the brand to free characters and add "Hide Cookie Popups", a phrase three rivals use. | cookie banner blocker; hide cookie popups; cookie consent; GDPR notices; auto-hide banners; no tracking; free |
| 6 Pomodoro | Rivals write "Website Blocker" (Otto 60,000; Yellow Tomato; Blaawk), not "Site Blocker". Cute-animal Pomodoro items (Meowdoro, Purrfect) hold 1,000 to 3,000 users at 4.8 to 4.9, so a "cute" angle sells. "ADHD timer" results are all under 600 users, an open niche. | Pomodoro timer; website blocker; focus timer; study timer; ADHD focus; block distracting sites; work sessions and breaks; OpenDyslexic font |
| 7 Cozy | Brand-first title. "dyslexia font" rank 2 to 6 hold 155 to 10,000 users; "Half Bold: Speed Reading & Dyslexic Font for ADHD" (10,000, 4.8) shows the bionic-reading plus ADHD angle works. Flag: overlaps Neurodivergent Reader (below). | dyslexia font; OpenDyslexic; bionic reading; reading ruler; ADHD reading; sensory controls; text to speech; color tint |
| 8 Porn blocker | "porn blocker" is crowded (60,000 to 100,000) but "nofap" returns only 3 results, so the streak angle is nearly unowned. Honest: the repo listing says it blocks sites and tracks streaks. Remove the brain emoji. Do not mark the listing Mature unless it truly contains mature content (Mature items are hidden from logged-out search). | porn blocker; adult site blocker; NoFap; streak counter; quit porn; website blocker; accountability; local-only no data |
| 9 Reddit | Rivals: "Reddit Promoted Ad Blocker" 20,000 (4.8) and "Reddit Ad Blocker - Hide Promoted Posts" 662. Google asks for titles that avoid similarity to existing ones, so the recommended title is not a copy; it keeps "Reddit", "Ad", "Promoted Post", "Blocker". The brand prefix "LoveSpark" hid all of these words from the first 25 characters. | Reddit ad blocker; promoted posts; sidebar ads; new Reddit; old Reddit; hide ads; no tracking |
| 10 Flappy Waifu | "flappy bird" returns only 4 results (best 1,000 users); "kawaii game" winners 25 to 1,000. Tiny queries; the brand is distinctive, so keep it and add "Kawaii Anime Arcade Game". Trademark flag below. | kawaii game; anime game; bunny girl; arcade game; tap to fly; neon; combos and medals; high score |
| 11 Notes | "markdown notes" top is 485 to 8,000 users; "brain dump" results are tiny (largest 773). Open niche, low volume. Name states the two real hooks. | markdown notes; quick capture; daily note; brain dump; version history; distraction-free writing; ADHD; local storage |
| 12 Dreamy Garden | "snake game" top has 500,000 ("Snake") then 147 to 3,000. It overrides the new tab, which people do search for ("new tab game": a 200,000-user item sits at #3, the rest are under 3,000). Keep the brand, add the two phrases. | snake game; new tab game; caterpillar; cute game; pastel; cozy; free no ads |
| 13 Neurodivergent Reader | "reading ruler" winners are 20,000 and below, "ADHD reading" winners 10,000 and below: winnable. Name leads with the feature phrases. Flag: overlaps Cozy. | reading ruler; paragraph focus; dyslexia font; ADHD reading; distraction removal; focus line; free |
| 14 Aaron | Honesty issue: "Unblocker" can read as bypassing paywalls, which it explicitly does not (README: it does not bypass paywalls, uses OpenAlex). Misleading metadata is a rejection ground. It already appears (#6) for "paywall open access" on summary words alone with 10 users. | open access; paywalled research; research papers; DOI; OpenAlex; preprints; legal copies; no tracking |
| 15 Focus Blossom | KEEP. Already #4 for "digital detox" with 9 users; "Site Blocker" appears in the title. The query "site blocker" itself is dominated by 1,000,000-user items, so own "digital detox" and "flower garden". Only 1 rating. | website blocker; site blocker; digital detox; flower garden; ADHD; streaks; screen time; focus |
| 16 Link Cleaner | Top "remove tracking parameters" is "Clean URL - Remove UTM & Tracking Parameters" at 936 users: a small, winnable niche that matches your item exactly. | remove tracking parameters; UTM; clean URL; tracking links; copy clean link; privacy; no data |
| 17 Sponsor Skip | Head-to-head with SponsorBlock (2,000,000). It cannot win that query; narrower phrases ("auto skip", "intros and outros") are less crowded. The current short description ends with "SponsorBlock" plus an emoji, which reads as a brand-only keyword. The rejection reason is not in the repo `[unverified]`; read the rejection email first, since name, summary and the SponsorBlock mention are all candidates. Check the licence terms of the SponsorBlock data and give attribution `[unverified]`. | skip sponsors; YouTube sponsor segments; skip intros and outros; community-submitted segments; whitelist channels; progress bar markers; no tracking |
| 18 Popup Blocker | Cannot win "popup blocker" (2,000,000; 300,000; 300,000). Its function (pop-ups, redirects, YouTube ads) duplicates Pink Ad Blocker, which is a repetitive-content risk. See section (4). | popup blocker; block redirects; pop-ups; pink; free; no tracking |
| 19 Read Aloud (draft) | "text to speech" and "read aloud" are held by 6,000,000, 1,000,000 and 600,000-user items. Own the audience and the feature: "for ADHD & Dyslexia" and "Sentence Highlighting". | read aloud; text to speech; sentence highlighting; ADHD speed presets; dyslexia; reading position memory; browser voices; no tracking |
| 20 Are You Cooked? (draft) | "tab counter" winners are generic ("Tab Count" 9,000; "Tab Counter" 6,000). Put the query first, keep the meme brand last so existing fans still find it. | tab counter; too many tabs; tab overload; tab warning; roast; Sparky mascot; zero permissions |
| 21 Pink Anti-Doomscroll (draft) | "stop doomscrolling" winners are small ("Doomscroll Blocker - Stop the Infinite Scroll" 1,000 users). The title starts with the query. Twitter/X, Reddit and Facebook appear only in the long text (fewer than 5 brands). | stop doomscrolling; doomscroll; scroll reminder; Twitter/X; Reddit; Facebook; pink tint; gentle nudges |

### Policy and trademark flags

- **YouTube** (rows 3, 17): Google's branding page prescribes "for ... ™" and an attribution line. Competitors use bare "YouTube"; that is not evidence it is permitted.
- **Reddit** (row 9): no Google text covers non-Google trademarks beyond the general impersonation and IP lines quoted in (b). I found no CWS text that prohibits or allows "Reddit" in a title; mark `[unverified]`, and this is not legal advice. The lowest-risk wording is "for Reddit" in the alternative.
- **Flappy** (row 10): "Flappy Bird" is a known game name; I did not check its trademark status `[unverified]`. The recommendation keeps "Flappy Waifu" (a parody-style product name), moves the described genre to "Arcade Game", and drops the literal "Flappy Bird" from the summary. The alternative rebrands fully if you want zero exposure.
- **Competing-name references**: Google says the summary must not "specifically reference similar or competing extensions". So do not write "like SponsorBlock" or "alternative to Helperbird" in any summary. The repo's Neurodivergent Reader long description names Helperbird; that is a long-description mention, outside this rule's text, but it is a one-brand list and still a comparison; consider removing.
- **Duplicate-function risk** (spam FAQ quote in (b)): Pink Ad Blocker, Popup Blocker and Reddit Ad Blocker overlap (Pink Ad Blocker already says "ads, pop-ups & trackers"); Cozy and Neurodivergent Reader share dyslexia fonts, reading ruler, paragraph focus and distraction hiding. A merge also concentrates ratings and installs, which are ranking inputs (factor 2). That is a product decision for you; I recommend it for Popup Blocker into Pink Ad Blocker at minimum.

## Items that probably cannot win their crowded query (4)

| Item | Why it cannot win | Niche phrase it can own (evidence) |
|---|---|---|
| Pink Ad Blocker | "ad blocker" top 8 are 2,000,000 to 65,000,000 users with 19,700 to 386,300 ratings. | "pink ad blocker" and "cute ad blocker": you are already #1 for both on 2026-12-05, but I have no evidence anyone types them. The cursor pack proves the aesthetic angle brings installs when the item type is decorative; for utility items the evidence is thinner. The honest gain is ratings (3.0 from 2 ratings). |
| Popup Blocker | "popup blocker" top: 2,000,000; 300,000; 300,000. | "popup redirect blocker" is less crowded (one 300,000-user item, the rest 20 to 10,000 users in the first 8); still a thin edge. Better to merge into Pink Ad Blocker. |
| Sponsor Skip | SponsorBlock 2,000,000, rating 4.5. | "auto skip sponsors", "skip intros and outros" (rivals 19 to 873 users). |
| Read Aloud | 6,000,000 / 1,000,000 / 600,000-user rivals. | "text to speech for ADHD / dyslexia" with "sentence highlighting" (no strong rival in the results I saw; not searched directly `[unverified]`). |
| Site-blocker family (Focus Blossom, Pomodoro) | "site blocker": 1,000,000; 700,000; 200,000. | "digital detox", "flower garden", "cute pomodoro", "ADHD timer". |

## (d) Competitor data per query

Source: live store search pages, first page of results, fetched 2026-12-05 (en, from Finland). Full tables follow the patterns. Items I own are visible in the tables (for example "Aesthetic Pink Retro Cursor Pack by LoveSpark" at #1 for "pink cursor").

Patterns I can see in the results (observations from these pages, not tested causes):

1. **Subject first, category noun second, "for Chrome" last.** Cursor winners: "Cute Cursors - Custom Cursor for Chrome™", "Chiikawa Cursor - Kawaii Cursor for Chrome", "Pusheen Cursor - Custom Kawaii Cursor for Chrome". The query word usually appears twice, once as the subject and once as the noun.
2. **Small items beat big ones on narrow phrases.** "pink cursor": the 900,000-user item is #4; ranks 1 to 3 hold 272 to 3,000 users. "block youtube shorts": FocusTube (8,000 users) is #3 ahead of 100,000-user items. This matches the vendor claim that relevance sets the tier, but it is one snapshot.
3. **The literal phrase wins on utility queries.** "Remove YouTube Shorts", "Youtube-shorts block", "Popup Blocker (strict)", "Reddit Promoted Ad Blocker", "Clean URL – Remove UTM & Tracking Parameters". Descriptive titles of 30 to 60 characters are normal; several live titles run to 70 to 74 characters.
4. **Cute and animal modifiers rank on niche queries.** "Meowdoro Tracker", "Purrfect Pomodoro Timer", "Yellow Tomato", "Pawse – Cute Website Blocker", "Pinky Cursor - Cute Aesthetic Cursor for Chrome" (3,000 users, 5.0).
5. **Summary text alone did not surface the cursor pack.** Its live summary contains "cute" and "kawaii", yet it was missing from "cute cursor" and "kawaii cursor" and from all 3 "y2k cursor" results. Whether summary and long description are weak signals or the page limit hid it is not testable from one snapshot.
6. **Open niches (few or tiny rivals):** "nofap" (3 results), "y2k cursor" (3 results, 95 to 126 users), "flappy bird" (4 results, best 1,000), "brain dump notes" (best 773), "adhd timer" (best 547), "remove tracking parameters" (best 936), "kawaii cursor" (bulk under 2,000). Several of these may have almost no real search volume: Extension Ranker's own caution is "look at whether the extensions currently on top of it are growing. If they are, the traffic is real. If they're all flat, that search-volume number is probably a mirage".
7. **Crowded, skip:** "ad blocker", "text to speech", "read aloud", "custom cursor", "site blocker", "popup blocker", "sponsorblock".
8. **Tool limits:** only the first result page was read (the store shows "Load more"); rank beyond 8 per query is unknown; queries "pink ad blocker" and "cute ad blocker" return largely unrelated results because few items match.


## (e) Measuring whether a rename worked

What the dashboard gives you (Google, developer.chrome.com/docs/webstore/metrics, 2026-12-05): installs and uninstalls ("Track acquisition using the daily install report. Monitor user churn using the daily uninstalls analytics"), impressions ("track the number of users that discover your extension while searching or browsing the Chrome Web Store"), and weekly users by country, language, OS and version. Store page views are listed by a third-party author as a separate metric (extensionranker.com/blog/how-chrome-web-store-metrics-work); check that your dashboard shows it. You can export every report as CSV and opt in to Google Analytics 4 on the Store listing tab. Impressions here are not split by query: Extension Ranker says the dashboard gives "limited" query analysis, and one DEV author is waiting for a "search-term export" `[unverified that such an export exists]`. So rank per query must be logged from outside.

Numbers to record, per item, daily from the CSVs and weekly from the probe:

1. Impressions (top of funnel; moves first when rank moves).
2. Store page views, and **conversion = installs / page views** (what the title, summary and screenshots influence after the click).
3. Installs and uninstalls per day; **uninstall ratio** (an official ranking input).
4. Weekly users (lagging; counts browsers, so one person on several synced browsers counts several times per the third-party metrics write-up; do not use it alone).
5. Rank position of the item for its 2 or 3 target queries, from the probe script saved beside this file (`cws_rank_probe.py`: `python3 -I cws_rank_probe.py --find "<your title>" "<query>"`). Use the same machine, region and language each time.
6. Average rating and rating count (a rating of 3.0 from 2 ratings can sink any rename).

How long: log 14 days before the change (more for tiny items), then 28 days after the new version is live. A name or summary change ships in a new package, so the change date is when the public page shows the new title, not when you upload. Small items (under about 30 weekly users) will not give a clean install signal in 4 weeks: for them, treat rank movement and impressions as the outcome, and only call a result on installs for items above roughly 100 per week (cursor pack, Anti Brainrot, Pink Ad Blocker, theme).

One change at a time across about 20 items:

- Items rank on different queries, so different items can change in the same week. Never change two things on one item in one window. Per-item order: (1) title; (2) 14 or more days later, summary; (3) first screenshot caption; (4) category; (5) added locale such as `ja` or `ko` (the cursor pack's Y2K Korean theme is the obvious case). Title and summary live in the manifest, so each is its own release; do not also bump features or screenshots in that release.
- Run three waves of 6 to 7 items, two weeks apart, in this order of expected payoff and low risk: wave 1 = items with no good current position (Anti Brainrot, Pomodoro, Cozy, Porn Blocker, Link Cleaner, Reddit, Notes); wave 2 = Neurodivergent Reader, Dreamy Garden, Flappy Waifu, Aaron, theme, Cookie; wave 3 = drafts at launch (they have no history to lose).
- Leave the KEEP items (cursor pack, Pink Ad Blocker, Focus Blossom) unchanged as controls. Compare each changed item against them using the same dates, difference of differences, because seasonal swings (exam season, holidays) hit all items together.
- Decide in advance, per item, what counts: rank improves by 3 or more positions on a target query and holds for 14 days (the threshold used by the 997-title study, which is a convention, not a proven cut-off), or impressions rise 30% or more against the controls with conversion not worse. Revert rule: the old best query falls out of the first 8 and no new query gains within 28 days.
- Keep a changelog: date, item, field, old text, new text, reason, result. Fresh reviews and rating changes during the window must be noted, because they are ranking inputs and will confound.
- Do not ask for reviews in exchange for anything: the spam policy bans incentivised reviews. A "Win-Ask" prompt after a successful action, with no incentive, is a common practitioner suggestion; the claimed 12% conversion is an anecdote.

## (f) Sources

**Read in full by me (fetched 2026-12-05, text extracted, then read):**
- developer.chrome.com/docs/webstore/best-listing ("Creating a great listing page")
- developer.chrome.com/docs/webstore/discovery
- developer.chrome.com/docs/webstore/best-practices
- developer.chrome.com/docs/webstore/cws-dashboard-listing
- developer.chrome.com/docs/webstore/metrics
- developer.chrome.com/docs/webstore/program-policies/listing-requirements
- developer.chrome.com/docs/webstore/program-policies/spam-and-abuse
- developer.chrome.com/docs/webstore/program-policies/impersonation-and-intellectual-property
- developer.chrome.com/docs/webstore/program-policies/best-practices
- developer.chrome.com/docs/webstore/rating (content ratings page; read for the Mature search-visibility note, which actually appears on cws-dashboard-listing)
- developer.chrome.com/docs/extensions/reference/manifest/name, /short-name, /description
- support.google.com/chrome_webstore/answer/12225786 (Curation and Reviews)
- extensionranker.com: "I Tracked 997 Chrome Extensions That Changed Their Titles" (2026-07-19), "Chrome Web Store Ranking Factors: What 120K Records Show" (2026-05-16), "4 tips to stand out in search" and "How Chrome Web Store metrics work"
- DEV Community, two posts by the same author on 17 and 18 extensions ("Chrome Web Store SEO: How I Optimized 17 Extensions" and "CWS Listing SEO: What Actually Moved the Needle"), plus lilting.ch's English rewrite of the second; the "grew 2.7x ... then I lost half" post
- extensionbooster.net: "Chrome Extension A/B Testing ... $4,200"
- ultrablock.org "SEO tips for Chrome Web Store"
- Sensor Tower, "New Data to Consider When Naming Your Android App" (2015)
- Live store search and detail pages for the 49 queries in the tables below.

**Read in part:**
- developer.chrome.com/docs/webstore/program-policies/spam-faq: read the Repetitive content and Keyword spam sections (via keyword search of the extracted text), not every FAQ.
- developer.chrome.com/docs/webstore/troubleshooting: read only the metadata, keyword-stuffing, click-bait and misleading-metadata sections.
- developer.chrome.com/docs/webstore/branding: read the naming, "for" form and attribution sections.
- developer.chrome.com/docs/webstore/program-policies/quality-guidelines-faq: keyword-searched for naming, ranking and search; it is about search-engine overrides and had nothing on titles.
- Chromium Extensions group threads "Chrome Store Ranking" (Google group, 2023) and "Why is Chrome Webstore search so bad?" (2023 to 2024): first replies and keyword hits only. Correction to a first-pass search summary: the 2023 reply "The search ranking depends on quality, relevancy (keyword search), and popularity (rating, and user count)" is from another extension developer, not Google staff.
- DEV post on "ranking algorithm changed in 2026" (ExtensionBooster): first half only; its claims are unsupported assertions with no data and are not relied on.
- Strzelecki, "A Framework for App Store Optimization" (arXiv 1905.11668): abstract, introduction, start of the literature review and the metadata sections; not the full results.

**Not read (cited from search-result snippets only, treat as unconfirmed):**
- Sensor Tower's 2014 iOS study (74.3% of #1 apps carry the keyword in the name), Tune's iPhone analysis (15.2%), Semrush/MobileAction store comparison, AppTweak experiments and ranking-factor posts, Springer chapter "App Store Optimization Factors for Effective Mobile App Ranking".
- arXiv 2406.12710 "What is in the Chrome Web Store?" and the ACSAC 2022 download-pattern paper: security measurement, not discovery; not opened.
- Indie Hackers posts on titles and install drivers (page returned 403).
- Chrome Web Store API reference pages for `queryMetrics` and `fetchStatus` (not opened; might supply scripted metrics).
- Google's published list of Google trademarks (to confirm YouTube's entry).
- Source code of the theme and link-cleaner (not in the folders listed).

No claim above rests on a source I did not read except where marked. Competitor user counts are rounded store labels.

### Full competitor tables


**Extension query: "pink cursor"** (top 8 of the first page; fetched 2026-12-05)

| # | Title (exact) | Users (store label) | Rating | Ratings |
|---|---|---|---|---|
| 1 | Aesthetic Pink Retro Cursor Pack by LoveSpark | 1,000 | 5.0 | 4 |
| 2 | Pinky Cursor - Cute Aesthetic Cursor for Chrome | 3,000 | 5.0 | 3 |
| 3 | Make your mouse cursor a Pink Elite! | 272 | 1.8 | 11 |
| 4 | Cute Cursors - Custom Cursor for Chrome™ | 900,000 | 4.7 | 14.9K |
| 5 | Custom Cursors for Chrome | 800,000 | 4.4 | 5K |
| 6 | My Melody Cursor - Sanrio Bunny Cursor for Chrome | 3,000 | 5.0 | 3 |
| 7 | Custom Cursor | 39 | n/a | n/a |
| 8 | Valorant Reyna Live Wallpaper | 600 | 5.0 | 2 |

**Extension query: "cute cursor"** (top 8 of the first page; fetched 2026-12-05)

| # | Title (exact) | Users (store label) | Rating | Ratings |
|---|---|---|---|---|
| 1 | Cute Cursors - Custom Cursor for Chrome™ | 900,000 | 4.7 | 14.9K |
| 2 | Custom Cursor for Chrome™ | 6,000,000 | 4.5 | 65.7K |
| 3 | Custom Cursors for Chrome | 800,000 | 4.4 | 5K |
| 4 | Sweezy Cursors ★ Custom Cursor for Chrome™ | 700,000 | 4.8 | 3.3K |
| 5 | Pretty Cursor - Custom Mouse | 152 | n/a | n/a |
| 6 | Basic Cursor - Custom Cute Cursor for Chrome | 32 | n/a | n/a |
| 7 | Pinky Cursor - Cute Aesthetic Cursor for Chrome | 3,000 | 5.0 | 3 |
| 8 | Navix Cursors - Custom Cursor | 20,000 | 4.6 | 145 |

**Extension query: "kawaii cursor"** (top 8 of the first page; fetched 2026-12-05)

| # | Title (exact) | Users (store label) | Rating | Ratings |
|---|---|---|---|---|
| 1 | Chiikawa Cursor - Kawaii Cursor for Chrome | 2,000 | 5.0 | 2 |
| 2 | Animals Cursor - Kawaii Cursor for Chrome | n/a | n/a | n/a |
| 3 | Pusheen Cursor - Custom Kawaii Cursor for Chrome | 2,000 | 4.8 | 4 |
| 4 | Molang Cursor - Custom Kawaii Cursor for Chrome | n/a | n/a | n/a |
| 5 | Hello Kitty Cursor - Custom Kawaii Cursor for Chrome | 10,000 | 3.8 | 10 |
| 6 | Cute Cursor - Kawaii Cursor for Chrome | 252 | n/a | n/a |
| 7 | Funny Cats Cursor - Kawaii Cat Cursor Chrome | 104 | n/a | n/a |
| 8 | Food Cursor - Kawaii Food Cursor Chrome | 55 | n/a | n/a |

**Extension query: "custom cursor"** (top 8 of the first page; fetched 2026-12-05)

| # | Title (exact) | Users (store label) | Rating | Ratings |
|---|---|---|---|---|
| 1 | Custom Cursor for Chrome™ | 6,000,000 | 4.5 | 65.7K |
| 2 | Cute Cursors - Custom Cursor for Chrome™ | 900,000 | 4.7 | 14.9K |
| 3 | Custom Cursors for Chrome | 800,000 | 4.4 | 5K |
| 4 | Sweezy Cursors ★ Custom Cursor for Chrome™ | 700,000 | 4.8 | 3.3K |
| 5 | Cursor Helper - Custom Cursors | 400,000 | 4.6 | 4.6K |
| 6 | Cursorland - Custom Cursor for Chrome | 30,000 | 4.4 | 336 |
| 7 | Custom Cursor App - Custom Cursor for Chrome | 2,000 | 4.7 | 12 |
| 8 | Custom Cursor for Chrome™ | 10,000 | 4.5 | 104 |

**Extension query: "pink ad blocker"** (top 8 of the first page; fetched 2026-12-05)

| # | Title (exact) | Users (store label) | Rating | Ratings |
|---|---|---|---|---|
| 1 | Pink Ad Blocker — Block Ads & Trackers | 312 | 3.0 | 2 |
| 2 | Yellow Tomato — Pomodoro Focus Timer & Website Blocker | 3,000 | 4.9 | 90 |
| 3 | Squishy - Website Blocker & Focus Timer | 76 | 5.0 | 2 |
| 4 | Claryda: Block Websites & Pomodoro Focus Timer | 6 | n/a | n/a |
| 5 | WorkZen: Pomodoro, Time Tracker, Website Blocker, Task Planner & Reminders | 8 | 5.0 | 4 |
| 6 | FocusSpark – Smart Focus Sessions | 19 | 5.0 | 5 |
| 7 | SparkVault NextGEN Website Blocker | n/a | n/a | n/a |
| 8 | Blackice | 81 | n/a | n/a |

**Extension query: "ad blocker"** (top 8 of the first page; fetched 2026-12-05)

| # | Title (exact) | Users (store label) | Rating | Ratings |
|---|---|---|---|---|
| 1 | AdBlock — block ads across the web | 65,000,000 | 3.9 | 290.2K |
| 2 | Ad Blocker: Stands AdBlocker | 4,000,000 | 4.8 | 159.4K |
| 3 | Adblock Plus - free ad blocker | 40,000,000 | 3.9 | 188.2K |
| 4 | AdGuard AdBlocker | 17,000,000 | 4.5 | 69.3K |
| 5 | Pie Adblock - A Powerful Free Ad Blocker | 2,000,000 | 4.9 | 31.5K |
| 6 | Ghostery AdBlocker for Privacy | 2,000,000 | 4.8 | 19.7K |
| 7 | AdBlocker Ultimate | 2,000,000 | 4.7 | 64.1K |
| 8 | Adblock for Youtube™ | 11,000,000 | 4.8 | 386.3K |

**Extension query: "cute ad blocker"** (top 8 of the first page; fetched 2026-12-05)

| # | Title (exact) | Users (store label) | Rating | Ratings |
|---|---|---|---|---|
| 1 | Pink Ad Blocker — Block Ads & Trackers | 312 | 3.0 | 2 |
| 2 | RedBlock - Ultimate Ad Blocker | 24 | 1.0 | 1 |
| 3 | ArmBlock ad blocker | 12 | 3.7 | 3 |
| 4 | Pawse – Cute Website Blocker | 18 | 4.0 | 1 |
| 5 | BlockSite Block Websites & Stay Focused | 1,000,000 | 4.5 | 32.5K |
| 6 | StayFocusd – Website Blocker & Focus Timer & Shorts Blocker | 700,000 | 4.4 | 8.9K |
| 7 | AI Content Shield: Hide AI Overviews, AI Mode & Videos / AI Content Blocker | 30,000 | 4.4 | 455 |
| 8 | Squishy - Website Blocker & Focus Timer | n/a | n/a | n/a |

**Extension query: "block youtube shorts"** (top 8 of the first page; fetched 2026-12-05)

| # | Title (exact) | Users (store label) | Rating | Ratings |
|---|---|---|---|---|
| 1 | Youtube-shorts block | 400,000 | 4.1 | 1.1K |
| 2 | Remove YouTube Shorts | 300,000 | 4.5 | 736 |
| 3 | FocusTube: Block YouTube Shorts, Hide Recommendations & Distractions | 8,000 | 4.7 | 149 |
| 4 | ShortsBlocker - Remove Shorts from YouTube | 100,000 | 4.1 | 940 |
| 5 | Youtube shorts blocker | 100,000 | 3.5 | 387 |
| 6 | Shorts Blocker — Block YouTube Shorts | 3,000 | 5.0 | 39 |
| 7 | YouTube Shorts Blocker - Remove Shorts, Games, and more from YouTube | 2,000 | 4.2 | 8 |
| 8 | FocusTube - Hide YouTube Shorts, Recommendations, Suggestions & Block Words | 1,000 | 4.8 | 35 |

**Extension query: "hide youtube shorts"** (top 8 of the first page; fetched 2026-12-05)

| # | Title (exact) | Users (store label) | Rating | Ratings |
|---|---|---|---|---|
| 1 | Remove YouTube Shorts | 300,000 | 4.5 | 736 |
| 2 | Youtube-shorts block | 400,000 | 4.1 | 1.1K |
| 3 | Hide shorts for Youtube™ | 6,000 | 4.7 | 23 |
| 4 | Hide Shorts | 1,000 | 4.3 | 19 |
| 5 | ShortsBlocker - Remove Shorts from YouTube | 100,000 | 4.1 | 940 |
| 6 | YouTube Shorts Blocker - Remove Shorts, Games, and more from YouTube | 2,000 | 4.2 | 8 |
| 7 | Unhook - Remove YouTube Recommended & Shorts | n/a | n/a | n/a |
| 8 | Disable YouTube Shorts | n/a | n/a | n/a |

**Extension query: "remove youtube recommendations"** (top 8 of the first page; fetched 2026-12-05)

| # | Title (exact) | Users (store label) | Rating | Ratings |
|---|---|---|---|---|
| 1 | Unhook - Remove YouTube Recommended & Shorts | 1,000,000 | 4.9 | 4.7K |
| 2 | YouShield - Remove YouTube Recommendations | n/a | n/a | n/a |
| 3 | UnTrap for YouTube — Block Shorts, Remove Recommendations, Detox & Focus | 100,000 | 2.8 | 893 |
| 4 | Search Fixer for YouTube | 10,000 | 4.4 | 90 |
| 5 | Remove YouTube Shorts | 300,000 | 4.5 | 736 |
| 6 | UnHook YouTube | 10,000 | 4.5 | 59 |
| 7 | FocusTube: Block YouTube Shorts, Hide Recommendations & Distractions | 8,000 | 4.7 | 149 |
| 8 | Superpower YouTube - Disable YouTube Shorts & Comments + Content Filter | 1,000 | 4.5 | 23 |

**Extension query: "cookie banner blocker"** (top 8 of the first page; fetched 2026-12-05)

| # | Title (exact) | Users (store label) | Rating | Ratings |
|---|---|---|---|---|
| 1 | I don't care about cookies | 800,000 | 2.9 | 1.3K |
| 2 | Cookie Banner Blocker - Auto Reject GDPR Consent Popups - CookieSlayer | 69 | 3.0 | 1 |
| 3 | Taste — Cookie Banner Remover | 2,000 | 4.0 | 23 |
| 4 | Block Cookies | 3,000 | 2.6 | 15 |
| 5 | Cookie Banner Blocker - LoveSpark | 58 | 5.0 | 1 |
| 6 | No More Cookies - Free Cookie Consent Remover | 1,000 | 2.9 | 11 |
| 7 | Cookie Blocker | 208 | 3.7 | 3 |
| 8 | Cookie Banner Remover | 15 | n/a | n/a |

**Extension query: "hide cookie popups"** (top 8 of the first page; fetched 2026-12-05)

| # | Title (exact) | Users (store label) | Rating | Ratings |
|---|---|---|---|---|
| 1 | Cookie Banner Blocker - Auto Reject GDPR Consent Popups - CookieSlayer | 69 | 3.0 | 1 |
| 2 | No More Cookies - Free Cookie Consent Remover | 1,000 | 2.9 | 11 |
| 3 | Cookie Popup Auto Closer | 112 | 5.0 | 1 |
| 4 | Hide AI Overviews & Cookie Popups — Quell | 37 | n/a | n/a |
| 5 | Cookie Banner Remover | 15 | n/a | n/a |
| 6 | Pop up blocker for Chrome™ - Poper Blocker | 2,000,000 | 4.5 | 81.7K |
| 7 | Cookie consent | 22 | n/a | n/a |
| 8 | Consent-O-Matic | 200,000 | 4.5 | 223 |

**Extension query: "pomodoro timer"** (top 8 of the first page; fetched 2026-12-05)

| # | Title (exact) | Users (store label) | Rating | Ratings |
|---|---|---|---|---|
| 1 | Focus To-Do: Pomodoro Timer & To Do List | 500,000 | 4.8 | 14.5K |
| 2 | Pomodoro Timer PRO | 6,000 | 4.1 | 59 |
| 3 | Purrfect Pomodoro Timer: Productivity, Time Management & Daily Journal | 1,000 | 4.9 | 66 |
| 4 | Pomodoro Timer | 6,000 | 4.9 | 44 |
| 5 | Otto: Pomodoro timer & Website Blocker. Block sites, Focus mindfully | 60,000 | 4.8 | 688 |
| 6 | Pomodoro Timer | 2,000 | 5.0 | 4 |
| 7 | Meowdoro Tracker - Pomodoro Work Timer & Productivity Tool | 3,000 | 4.8 | 32 |
| 8 | Yellow Tomato — Pomodoro Focus Timer & Website Blocker | 3,000 | 4.9 | 90 |

**Extension query: "pomodoro site blocker"** (top 8 of the first page; fetched 2026-12-05)

| # | Title (exact) | Users (store label) | Rating | Ratings |
|---|---|---|---|---|
| 1 | Otto: Pomodoro timer & Website Blocker. Block sites, Focus mindfully | 60,000 | 4.8 | 688 |
| 2 | BlockSite Pomodoro: Block Sites & Focus | 500 | 5.0 | 4 |
| 3 | Yellow Tomato — Pomodoro Focus Timer & Website Blocker | n/a | n/a | n/a |
| 4 | Habitica Pomodoro SiteKeeper | 10,000 | 4.6 | 185 |
| 5 | New Tab: Pomodoro Timer & Site Blocker for Chrome | 451 | 4.8 | 30 |
| 6 | Time To Focus: Website Blocker & Pomodoro | 298 | 4.8 | 19 |
| 7 | Blaawk - Website Blocker & Pomodoro Timer | 4,000 | 4.9 | 93 |
| 8 | PomodoTree: Pomodoro Timer & Site Blocker | 1,000 | 4.9 | 38 |

**Extension query: "adhd timer"** (top 8 of the first page; fetched 2026-12-05)

| # | Title (exact) | Users (store label) | Rating | Ratings |
|---|---|---|---|---|
| 1 | ADHD Timer — Focus Timer & To-Do Side Panel | 59 | 5.0 | 1 |
| 2 | Tomato Timeout - ADHD Focus Timer + Site Blocking™ | 547 | 5.0 | 14 |
| 3 | Timer for ADHD | 35 | n/a | n/a |
| 4 | Do One Thing - ADHD Focus Timer & Task Manager | n/a | n/a | n/a |
| 5 | Day Progress Bar: ADHD Visual Timer & Time Blindness Day Timeline | 9 | 5.0 | 1 |
| 6 | NoRush - ADHD Task Manager, To-Do List & Pomodoro Focus Timer | 7 | n/a | n/a |
| 7 | Monora: ADHD Focus Timer & Distraction Blocker | 70 | 5.0 | 1 |
| 8 | FocusCue – ADHD Focus: Reader Mode, Website Blocker & Visual Timer | n/a | n/a | n/a |

**Extension query: "dyslexia font"** (top 8 of the first page; fetched 2026-12-05)

| # | Title (exact) | Users (store label) | Rating | Ratings |
|---|---|---|---|---|
| 1 | OpenDyslexic for Chrome | 700,000 | 4.3 | 226 |
| 2 | Dyslexie Font: Dyslexia Accessibility Reader | 10,000 | 2.6 | 22 |
| 3 | Dyslexia Friendly | 10,000 | 4.1 | 41 |
| 4 | Dyslexic font | 155 | n/a | n/a |
| 5 | ReadAble: Dyslexia Font & Reading Tools | 580 | 5.0 | 33 |
| 6 | Half Bold: Speed Reading & Dyslexic Font for ADHD | 10,000 | 4.8 | 58 |
| 7 | OpenDyslexic Font for Chrome | n/a | n/a | n/a |
| 8 | Dyslexia Font | 10 | n/a | n/a |

**Extension query: "dyslexia reader"** (top 8 of the first page; fetched 2026-12-05)

| # | Title (exact) | Users (store label) | Rating | Ratings |
|---|---|---|---|---|
| 1 | Dyslexia Reader Assist | 15 | n/a | n/a |
| 2 | Half Bold: Speed Reading & Dyslexic Font for ADHD | 10,000 | 4.8 | 58 |
| 3 | Dyslexia Text Reader | 57 | 5.0 | 3 |
| 4 | Helperbird: Dyslexia & Accessibility Tools | 500,000 | 4.6 | 175 |
| 5 | Dyslexie Font: Dyslexia Accessibility Reader | 10,000 | 2.6 | 22 |
| 6 | Dyslexly - Dyslexia Toolkit: Reader & Writing Tools | 965 | 5.0 | 6 |
| 7 | ReadEase - Dyslexia Reading Tool | n/a | n/a | n/a |
| 8 | Chinese Dyslexia Reader | n/a | n/a | n/a |

**Extension query: "reading ruler"** (top 8 of the first page; fetched 2026-12-05)

| # | Title (exact) | Users (store label) | Rating | Ratings |
|---|---|---|---|---|
| 1 | Pixie Reading Ruler: Boost Reading Focus Tool | 2,000 | 4.0 | 8 |
| 2 | Reading Ruler | 153 | n/a | n/a |
| 3 | FocusLine – Reading Ruler & Line Reader | 593 | 5.0 | 2 |
| 4 | ReadingLine | 8,000 | 3.9 | 32 |
| 5 | Reader Line | 20,000 | 4.8 | 104 |
| 6 | Reading Ruler | 49 | n/a | n/a |
| 7 | The Reading Ruler | 156 | 5.0 | 5 |
| 8 | ReadingRuler | 796 | 3.4 | 14 |

**Extension query: "porn blocker"** (top 8 of the first page; fetched 2026-12-05)

| # | Title (exact) | Users (store label) | Rating | Ratings |
|---|---|---|---|---|
| 1 | Porn Blocker | 60,000 | 4.4 | 114 |
| 2 | Porn / Adult Blocker, Block Sites - BlockerX | 100,000 | 4.6 | 2.8K |
| 3 | BlockP: AI Website, App & Porn Blocker | 10,000 | 4.6 | 597 |
| 4 | Adult / Porn Blocker, Block Sites - BlockGuard | 10,000 | 4.9 | 538 |
| 5 | Ninja Adult Porn Blocker | 10,000 | 4.4 | 160 |
| 6 | QUITTR - Porn / Adult Blocker, Block Sites | 10,000 | 4.2 | 10 |
| 7 | STOP-IT V2 – Porn Blocker, Adult Sites & NSFW protection | 952 | 4.3 | 10 |
| 8 | PorNo! Porn Blocker (Beta) | 10,000 | 4.6 | 75 |

**Extension query: "nofap"** (top 3 of the first page; fetched 2026-12-05)

| # | Title (exact) | Users (store label) | Rating | Ratings |
|---|---|---|---|---|
| 1 | Adult / Porn Blocker, Block Sites - BlockGuard | 10,000 | 4.9 | 538 |
| 2 | BBH: Break Bad Habits | 32 | n/a | n/a |
| 3 | Zen | 167 | 3.7 | 3 |

**Extension query: "reddit ad blocker"** (top 8 of the first page; fetched 2026-12-05)

| # | Title (exact) | Users (store label) | Rating | Ratings |
|---|---|---|---|---|
| 1 | Reddit Promoted Ad Blocker | 20,000 | 4.8 | 106 |
| 2 | Reddit Ad Blocker - Hide Promoted Posts | 662 | n/a | n/a |
| 3 | Reddit Enhancer Pro - Ad Blocker & UI Cleaner | 15 | n/a | n/a |
| 4 | LoveSpark Reddit Ad Blocker | 22 | 5.0 | 2 |
| 5 | Reddit Ad Blocker Pro | 4 | 3.0 | 2 |
| 6 | ReBlock - Reddit Promoted Ads Blocker | 91 | 5.0 | 1 |
| 7 | DetoxAI: Filter for X, Reddit & Facebook | 2 | n/a | n/a |
| 8 | Sink It for Reddit | 3,000 | 5.0 | 14 |

**Extension query: "hide promoted reddit"** (top 8 of the first page; fetched 2026-12-05)

| # | Title (exact) | Users (store label) | Rating | Ratings |
|---|---|---|---|---|
| 1 | Reddit Promoted Ad Blocker | 20,000 | 4.8 | 106 |
| 2 | Reddit Ad Blocker - Hide Promoted Posts | 662 | n/a | n/a |
| 3 | Reddit Ad Remover | 102 | n/a | n/a |
| 4 | Reddit Enhancer Pro - Ad Blocker & UI Cleaner | 15 | n/a | n/a |
| 5 | Reddit Enhancer | 10,000 | 4.4 | 123 |
| 6 | ReBlock - Reddit Promoted Ads Blocker | 91 | 5.0 | 1 |
| 7 | LoveSpark Reddit Ad Blocker | 22 | 5.0 | 2 |
| 8 | Reddit Suite - Lead Finder & Filter | 5 | n/a | n/a |

**Extension query: "flappy bird"** (top 4 of the first page; fetched 2026-12-05)

| # | Title (exact) | Users (store label) | Rating | Ratings |
|---|---|---|---|---|
| 1 | Classic Flappy Bird Offline | 1,000 | 5.0 | 2 |
| 2 | Flappy Bird Game | 131 | n/a | n/a |
| 3 | Flappy Bird by WasayGPT | n/a | n/a | n/a |
| 4 | Flappy Bird | 9 | n/a | n/a |

**Extension query: "kawaii game"** (top 8 of the first page; fetched 2026-12-05)

| # | Title (exact) | Users (store label) | Rating | Ratings |
|---|---|---|---|---|
| 1 | Cute Shapes Paint Game | 89 | n/a | n/a |
| 2 | Swing Cute Cat Parkour Game | 1,000 | 3.0 | 2 |
| 3 | Cute Runners Game | 25 | n/a | n/a |
| 4 | Pawswing • Cute Cat Swing Game | 11 | n/a | n/a |
| 5 | Custom Cursor for Chrome – Anime, Games & Characters | 2,000 | 4.2 | 10 |
| 6 | Cute Game Persona Generator | 4 | n/a | n/a |
| 7 | Connect Cute 3D Puzzle Game | 122 | n/a | n/a |
| 8 | Cute Avatar | 30,000 | 4.0 | 23 |

**Extension query: "markdown notes"** (top 8 of the first page; fetched 2026-12-05)

| # | Title (exact) | Users (store label) | Rating | Ratings |
|---|---|---|---|---|
| 1 | Markdown Sticky Notes | 485 | 4.2 | 13 |
| 2 | Moment - New Tab Markdown notes & task list | 519 | 4.7 | 15 |
| 3 | Quick Notes – Markdown & Google Drive Backup | 6 | 5.0 | 1 |
| 4 | MomentNotes: Timestamped YouTube Notes with Markdown Export | 9 | n/a | n/a |
| 5 | Markway – Web Highlighter & Markdown Notes | 8,000 | 4.6 | 57 |
| 6 | Markdown Knowledge Base | 14 | n/a | n/a |
| 7 | Markdown Viewer – Workspace, Notes, Diagrams & Export | 67 | 5.0 | 1 |
| 8 | TypeFire: Text Expander, Markdown Notes & Clipboard | n/a | n/a | n/a |

**Extension query: "snake game"** (top 8 of the first page; fetched 2026-12-05)

| # | Title (exact) | Users (store label) | Rating | Ratings |
|---|---|---|---|---|
| 1 | Offline Snake Game for Google Chrome ™ | 2,000 | 3.4 | 15 |
| 2 | Snake Game | 272 | n/a | n/a |
| 3 | Snake | 500,000 | 4.5 | 136 |
| 4 | Classic Snake Game | n/a | n/a | n/a |
| 5 | Snake — Classic Arcade Game | 147 | 5.0 | 5 |
| 6 | Snake Game - Classic Game | 320 | 5.0 | 1 |
| 7 | Snake Game (New) | 173 | 5.0 | 6 |
| 8 | Endless Snake | 3,000 | 5.0 | 3 |

**Extension query: "paywall open access"** (top 8 of the first page; fetched 2026-12-05)

| # | Title (exact) | Users (store label) | Rating | Ratings |
|---|---|---|---|---|
| 1 | Open Access Helper Web | 6,000 | 4.7 | 15 |
| 2 | Paywall-Free Reader | 20,000 | 2.9 | 49 |
| 3 | Paywall Finder | 151 | 5.0 | 2 |
| 4 | PaperPanda — Get millions of research papers | 70,000 | 4.4 | 96 |
| 5 | Internet Archive - Paywall bypass and archive access | 7,000 | 5.0 | 9 |
| 6 | Aaron — Public Knowledge Unblocker | 10 | n/a | n/a |
| 7 | Zovo PaperFetch - Academic PDF Finder | 16 | n/a | n/a |
| 8 | Paywall Detector | 3 | n/a | n/a |

**Extension query: "site blocker"** (top 8 of the first page; fetched 2026-12-05)

| # | Title (exact) | Users (store label) | Rating | Ratings |
|---|---|---|---|---|
| 1 | BlockSite Block Websites & Stay Focused | 1,000,000 | 4.5 | 32.5K |
| 2 | Web Site blocker | 60,000 | 4.5 | 273 |
| 3 | FocusGuard - Block Site & Focus Mode | 100,000 | 4.7 | 4.2K |
| 4 | Block Site: Site Blocker & Focus Mode | 200,000 | 4.9 | 3K |
| 5 | Block Site | 100,000 | 3.7 | 294 |
| 6 | Website Blocker — Block Sites, Focus Timer & Productivity Tools | n/a | n/a | n/a |
| 7 | StayFocusd – Website Blocker & Focus Timer & Shorts Blocker | 700,000 | 4.4 | 8.9K |
| 8 | Block Site | 90,000 | 4.3 | 342 |

**Extension query: "digital detox"** (top 8 of the first page; fetched 2026-12-05)

| # | Title (exact) | Users (store label) | Rating | Ratings |
|---|---|---|---|---|
| 1 | one sec / Website Blocker, Screen Time, Digital Detox, ADHD, Block Websites | n/a | n/a | n/a |
| 2 | Focusbro: Digital Detox & Website Blocker | n/a | 5.0 | 1 |
| 3 | Grayscale Pro: Block Site & Digital Detox & Focus Timer | 156 | 5.0 | 3 |
| 4 | Focus Blossom: Site Blocker & Digital Detox | 9 | 5.0 | 1 |
| 5 | ORIZON - block shortform, digital detox | 4 | n/a | n/a |
| 6 | Digital Detox | n/a | n/a | n/a |
| 7 | DigitalDetox | 24 | n/a | n/a |
| 8 | UnTrap for YouTube — Block Shorts, Remove Recommendations, Detox & Focus | 100,000 | 2.8 | 893 |

**Extension query: "remove tracking parameters"** (top 8 of the first page; fetched 2026-12-05)

| # | Title (exact) | Users (store label) | Rating | Ratings |
|---|---|---|---|---|
| 1 | Clean URL – Remove UTM & Tracking Parameters | 936 | 4.2 | 6 |
| 2 | CleanLink · Remove Tracking Parameters From Every Link | 27 | 5.0 | 1 |
| 3 | CleanLink Copier – Remove UTM & Tracking Parameters | 18 | n/a | n/a |
| 4 | URL Cleaner | 7,000 | 3.3 | 12 |
| 5 | Clean Link - Remove Tracking Parameters | 15 | n/a | n/a |
| 6 | Remove FBCLIDs tracking parameter from URL | n/a | n/a | n/a |
| 7 | Copy Clean Link - Remove URL Tracking | 379 | n/a | n/a |
| 8 | LinkScrub – Remove Tracking from Links | 8 | n/a | n/a |

**Extension query: "clean url"** (top 8 of the first page; fetched 2026-12-05)

| # | Title (exact) | Users (store label) | Rating | Ratings |
|---|---|---|---|---|
| 1 | Get Clean URL | 2,000 | 4.0 | 6 |
| 2 | copy-clean-url | 375 | 4.0 | 3 |
| 3 | Clean URL Copy | 1,000 | 4.2 | 12 |
| 4 | Clean URL | 238 | 1.0 | 1 |
| 5 | Clean URL Copier | 154 | 3.7 | 3 |
| 6 | URL Cleaner | 7,000 | 3.3 | 12 |
| 7 | Clean Link — Link Cleaner & Clear URL | 455 | 3.0 | 2 |
| 8 | Clean URL – Remove UTM & Tracking Parameters | 936 | 4.2 | 6 |

**Extension query: "sponsorblock"** (top 8 of the first page; fetched 2026-12-05)

| # | Title (exact) | Users (store label) | Rating | Ratings |
|---|---|---|---|---|
| 1 | SponsorBlock for YouTube - Skip Sponsorships | 2,000,000 | 4.5 | 3.6K |
| 2 | SponsorBlock for Odysee | 901 | 4.5 | 6 |
| 3 | SponsorBlock for Spotify - Skip Sponsorships | 4,000 | 5.0 | 3 |
| 4 | Linkedin Sponsor Block | 374 | 5.0 | 4 |
| 5 | Auto Sponsor Skipper | 135 | 5.0 | 3 |
| 6 | Sponsor Skipper | 8 | n/a | n/a |
| 7 | SponsorSkip: Auto Skip YouTube Sponsors | 37 | 3.7 | 3 |
| 8 | SkipSponsor - YouTube sponsor detection | 873 | 3.7 | 3 |

**Extension query: "popup blocker"** (top 8 of the first page; fetched 2026-12-05)

| # | Title (exact) | Users (store label) | Rating | Ratings |
|---|---|---|---|---|
| 1 | Pop up blocker for Chrome™ - Poper Blocker | 2,000,000 | 4.5 | 81.7K |
| 2 | Popup Blocker (strict) | 300,000 | 4.6 | 1.1K |
| 3 | Popup Blocker Pro | 300,000 | 4.5 | 7.8K |
| 4 | Smart popup blocker | 100,000 | 4.3 | 69 |
| 5 | Popup Blocker (Lite) | 3,000 | 3.9 | 29 |
| 6 | Popup Blocker - Blocks annoying Popups | 60,000 | 3.9 | 105 |
| 7 | Popup Blocker | 7,000 | 4.3 | 35 |
| 8 | PopUpOFF - Popup and overlay blocker | 30,000 | 4.3 | 154 |

**Extension query: "text to speech"** (top 8 of the first page; fetched 2026-12-05)

| # | Title (exact) | Users (store label) | Rating | Ratings |
|---|---|---|---|---|
| 1 | Read Aloud: A Text to Speech Voice Reader | 6,000,000 | 3.8 | 3.7K |
| 2 | Read Aloud TTS: Text to Speech AI Voice Generator | 600,000 | 4.1 | 3.2K |
| 3 | Speechify — Text to Speech | 1,000,000 | 4.5 | 22.8K |
| 4 | NaturalReader - AI Text to Speech | 1,000,000 | 4.1 | 2.4K |
| 5 | Text to Speech (TTS) | 50,000 | 3.1 | 39 |
| 6 | Text to Speech TTS AI / Readvox | 50,000 | 4.0 | 277 |
| 7 | Text to Speech - AI Voice Generator & TTS | 1,000 | 3.8 | 13 |
| 8 | Talkie: text-to-speech (TTS) | 50,000 | 3.3 | 171 |

**Extension query: "read aloud"** (top 8 of the first page; fetched 2026-12-05)

| # | Title (exact) | Users (store label) | Rating | Ratings |
|---|---|---|---|---|
| 1 | Read Aloud: A Text to Speech Voice Reader | 6,000,000 | 3.8 | 3.7K |
| 2 | Read Aloud TTS: Text to Speech AI Voice Generator | 600,000 | 4.1 | 3.2K |
| 3 | Read It To Me: Text to Speech, Read Aloud | 30,000 | 4.5 | 108 |
| 4 | Read Aloud | 220 | 2.3 | 3 |
| 5 | Read Aloud | 5,000 | 4.3 | 54 |
| 6 | Voice Out: Read Aloud Text to Speech Reader | 50,000 | 4.1 | 194 |
| 7 | Read Aloud | 196 | 1.0 | 1 |
| 8 | Article Audio - Read Aloud with AI Text to Speech (TTS) | 1,000 | 4.6 | 39 |

**Extension query: "tab counter"** (top 8 of the first page; fetched 2026-12-05)

| # | Title (exact) | Users (store label) | Rating | Ratings |
|---|---|---|---|---|
| 1 | Tab Count | 9,000 | 4.4 | 10 |
| 2 | Tab Counter | 6,000 | 4.4 | 10 |
| 3 | Tab Counter | 54 | 5.0 | 1 |
| 4 | Tab Counter | n/a | n/a | n/a |
| 5 | Tab Counter | 910 | 4.3 | 6 |
| 6 | Browser Tab Counter | 13 | 4.3 | 10 |
| 7 | 3D Tab Counter | 11 | 4.7 | 9 |
| 8 | Simple Tab Counter | 178 | 3.8 | 4 |

**Extension query: "stop doomscrolling"** (top 8 of the first page; fetched 2026-12-05)

| # | Title (exact) | Users (store label) | Rating | Ratings |
|---|---|---|---|---|
| 1 | Doomscroll Blocker — Stop the Infinite Scroll | 1,000 | 4.6 | 24 |
| 2 | Stop Doomscroll | 61 | 5.0 | 1 |
| 3 | Offscroll - Stop Doom Scrolling, Stay Focused | 13 | 5.0 | 1 |
| 4 | FocusCat - Stop Doomscrolling | 1,000 | 4.0 | 2 |
| 5 | Remode: Block Sites & Stop Doomscrolling | 6 | n/a | n/a |
| 6 | Stop Social Media Scrolling | 1,000 | 4.4 | 7 |
| 7 | neboo – Stop Doomscrolling in 30 Seconds | 9 | n/a | n/a |
| 8 | Lucid — Stop Doomscrolling & Stay Focused | 11 | 5.0 | 6 |

**Extension query: "adhd"** (top 8 of the first page; fetched 2026-12-05)

| # | Title (exact) | Users (store label) | Rating | Ratings |
|---|---|---|---|---|
| 1 | ADHD Reader | 10,000 | 3.3 | 33 |
| 2 | Half Bold: Speed Reading & Dyslexic Font for ADHD | 10,000 | 4.8 | 58 |
| 3 | ADHD Reading | 635 | 3.8 | 6 |
| 4 | The ADHD Kit | 68 | 4.0 | 2 |
| 5 | ADHD Zapper | 615 | 5.0 | 3 |
| 6 | one sec / Website Blocker, Screen Time, Digital Detox, ADHD, Block Websites | 30,000 | 4.9 | 1.2K |
| 7 | Skipper - Tab management that works with ADHD brains | n/a | n/a | n/a |
| 8 | ADHD Reading Help | 7,000 | 4.0 | 32 |

**Extension query: "new tab game"** (top 8 of the first page; fetched 2026-12-05)

| # | Title (exact) | Users (store label) | Rating | Ratings |
|---|---|---|---|---|
| 1 | Game Wallpaper New Tab - Live Wallpaper | 2,000 | 4.0 | 2 |
| 2 | Solitaire New Tab | 52 | 5.0 | 1 |
| 3 | Free Time Games | 200,000 | 3.4 | 159 |
| 4 | New Tab: Solitaire | 290 | 5.0 | 1 |
| 5 | Game of Life New Tab | 17 | 5.0 | 1 |
| 6 | The Side Quest: New Tab Wallpapers, Focus & Games | 19 | 5.0 | 4 |
| 7 | Game of Thrones — Dark Fantasy New Tab | 132 | n/a | n/a |
| 8 | GameBrain - Discover a New Game Every Time You Open a Tab | n/a | n/a | n/a |

**Extension query: "cute notes"** (top 8 of the first page; fetched 2026-12-05)

| # | Title (exact) | Users (store label) | Rating | Ratings |
|---|---|---|---|---|
| 1 | Cute Notes | 262 | n/a | n/a |
| 2 | Sticky Notes Zen | 1,000 | 4.8 | 6 |
| 3 | NoteCute - Sticky Notes | 49 | 5.0 | 2 |
| 4 | Sticky Notes | 1,000 | 5.0 | 12 |
| 5 | Cute Kitten Live Wallpaper New Tab | 1,000 | 5.0 | 3 |
| 6 | Sticky Notes Pro | 65 | 5.0 | 4 |
| 7 | Nezuko Cute Live Wallpaper | 623 | 5.0 | 1 |
| 8 | Cute Penguin with Hot Cocoa Live Wallpaper | 116 | 5.0 | 1 |

**Extension query: "y2k cursor"** (top 3 of the first page; fetched 2026-12-05)

| # | Title (exact) | Users (store label) | Rating | Ratings |
|---|---|---|---|---|
| 1 | CursorCraft — Custom Cursor Trails, Click Ripples & Sound Haptics | 95 | 5.0 | 1 |
| 2 | ReWeb — Browse the Web Like It's 2003 | 126 | 5.0 | 2 |
| 3 | Overcoat for SoundCloud | n/a | n/a | n/a |

**Extension query: "screen time"** (top 8 of the first page; fetched 2026-12-05)

| # | Title (exact) | Users (store label) | Rating | Ratings |
|---|---|---|---|---|
| 1 | Browser Screen Time | 10,000 | 4.4 | 16 |
| 2 | Screentime | 10,000 | 3.9 | 64 |
| 3 | Screen Time Tracker | 604 | 5.0 | 9 |
| 4 | Screen Time: Website Tracker, Limits & Focus | 61 | 5.0 | 1 |
| 5 | Screen Time Limiter | 408 | 5.0 | 2 |
| 6 | Screen Time Tracker | 39 | n/a | n/a |
| 7 | ScreenTime | 3,000 | 3.4 | 12 |
| 8 | Aware: Screen Time Tracker & Site Blocker | 323 | 4.8 | 12 |

**Extension query: "reading focus adhd"** (top 8 of the first page; fetched 2026-12-05)

| # | Title (exact) | Users (store label) | Rating | Ratings |
|---|---|---|---|---|
| 1 | ADHD Reading | 635 | 3.8 | 6 |
| 2 | Half Bold: Speed Reading & Dyslexic Font for ADHD | 10,000 | 4.8 | 58 |
| 3 | ADHD Focus Reader | 17 | n/a | n/a |
| 4 | Focus Reader — Dyslexia & ADHD Reading Aid | 64 | 5.0 | 1 |
| 5 | Viewer for ADHD - Reading Ruler & Spotlight | 391 | 5.0 | 6 |
| 6 | FocalReader – ADHD Focus Reader | 149 | 5.0 | 3 |
| 7 | ADHD Reading Focus | 48 | n/a | n/a |
| 8 | ClearRead: Reading Help for Dyslexia, ADHD & Focus | 322 | 4.9 | 15 |

**Extension query: "brain dump notes"** (top 8 of the first page; fetched 2026-12-05)

| # | Title (exact) | Users (store label) | Rating | Ratings |
|---|---|---|---|---|
| 1 | BrainDump - Notes anywhere | n/a | n/a | n/a |
| 2 | Clearspace — Brain dump & focus | 3 | n/a | n/a |
| 3 | Instant Brain Dump | 7 | 5.0 | 2 |
| 4 | ZenDump - Productivity Everywhere | 11 | n/a | n/a |
| 5 | Brain Dump Inbox | n/a | n/a | n/a |
| 6 | Influencer Notes | 2 | n/a | n/a |
| 7 | Context Flow | 20 | 5.0 | 1 |
| 8 | Checkvist | 773 | 4.6 | 30 |

**Extension query: "popup redirect blocker"** (top 8 of the first page; fetched 2026-12-05)

| # | Title (exact) | Users (store label) | Rating | Ratings |
|---|---|---|---|---|
| 1 | Redirect Blocker | n/a | n/a | n/a |
| 2 | Popup & Redirect Blocker | 2,000 | 2.7 | 3 |
| 3 | Popup Blocker (strict) | 300,000 | 4.6 | 1.1K |
| 4 | AdBlock & Redirect | 1,000 | 3.9 | 7 |
| 5 | Smart Popup & Redirect Blocker | 20 | n/a | n/a |
| 6 | Popup Blocker - block pop up requests | 10,000 | 3.7 | 44 |
| 7 | Popup Blocker | 190 | 5.0 | 2 |
| 8 | Redirect Blocker – Stop Redirects & Popups | 4,000 | 4.1 | 52 |

**Extension query: "youtube sponsor skip"** (top 8 of the first page; fetched 2026-12-05)

| # | Title (exact) | Users (store label) | Rating | Ratings |
|---|---|---|---|---|
| 1 | SponsorBlock for YouTube - Skip Sponsorships | 2,000,000 | 4.5 | 3.6K |
| 2 | SkipSponsor - YouTube sponsor detection | 873 | 3.7 | 3 |
| 3 | YouTube Sponsor Skipper AI - Automatically Skip Sponsor Segments in Videos | 19 | 5.0 | 1 |
| 4 | Skipper AI — YouTube Sponsor Skip | 34 | 4.3 | 6 |
| 5 | YouTube Sponsor Skip | 5 | 5.0 | 1 |
| 6 | SponsorSkip: Auto Skip YouTube Sponsors | 37 | 3.7 | 3 |
| 7 | Adblock for YouTube Block Ads Skip Video Sponsored | 20,000 | 4.9 | 360 |
| 8 | AdHop for YouTube - Skip Sponsorships | 16 | 5.0 | 1 |

**Theme query: "pink theme"** (top 8 of the first page; fetched 2026-12-05)

| # | Title (exact) | Users (store label) | Rating | Ratings |
|---|---|---|---|---|
| 1 | Pink Workspace | 20,000 | 4.8 | 50 |
| 2 | Pink Triangles | 80,000 | 4.7 | 1.2K |
| 3 | Pink Aura - Pastel Aesthetic Theme | 20,000 | 5.0 | 16 |
| 4 | Shooting Star (pink) | 40,000 | 4.8 | 187 |
| 5 | AY chrome theme pink sweet - 0031 | 10,000 | 5.0 | 24 |
| 6 | Girly Pink Theme | 372 | 4.6 | 54 |
| 7 | Midnight (pink) | 10,000 | 4.9 | 47 |
| 8 | Neon Kingdom (pink) | 4,000 | 3.2 | 9 |

**Theme query: "kawaii theme"** (top 8 of the first page; fetched 2026-12-05)

| # | Title (exact) | Users (store label) | Rating | Ratings |
|---|---|---|---|---|
| 1 | Kawaii Sanrio | 2,000 | 4.1 | 26 |
| 2 | Awesome Cute Anime Theme | 673 | 4.0 | 270 |
| 3 | Cute Anime Girl Blushing - Anime Theme | 703 | 5.0 | 5 |
| 4 | Rlive Cute theme | 95 | 4.7 | 6 |
| 5 | Kawaii Anime Pink | 279 | 5.0 | 1 |
| 6 | Awesome Cute Anime Theme 1080p | 52 | 3.4 | 43 |
| 7 | Cute Kawaii Furry Deer – Pink Lolita Theme | 13 | n/a | n/a |
| 8 | Darker than Black anime Cute Yin theme | 41 | 4.1 | 56 |

**Theme query: "retro pink"** (top 8 of the first page; fetched 2026-12-05)

| # | Title (exact) | Users (store label) | Rating | Ratings |
|---|---|---|---|---|
| 1 | LoveSpark Retro Pink | 86 | 5.0 | 4 |
| 2 | Retro Pink | 16 | 2.7 | 3 |
| 3 | Pink Porsche Retro | 8 | 5.0 | 2 |
| 4 | Retro Vaporwave Pink | 63 | 5.0 | 1 |
| 5 | Pink Pastel Retro | 11 | n/a | n/a |
| 6 | Retro Vaporwave Pink | 29 | n/a | n/a |
| 7 | Retro Sports Car Pink | n/a | n/a | n/a |
| 8 | Pink Pixel Desktop | 18 | n/a | n/a |
