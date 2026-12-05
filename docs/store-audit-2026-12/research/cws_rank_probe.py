#!/usr/bin/env python3
"""Read-only Chrome Web Store search probe (stdlib + curl only).

NOT FOR SCHEDULED USE without Joona's decision (plan.md, D6): the developer agreement
(clause 4.4.2) restricts accessing the store "by any means other than through the
interface that is provided by Google". It was used by hand, once, for the competitor
tables in seo-notes.md. The sanctioned measure of a rename is the API's queryMetrics.

Usage:
  python3 -I cws_rank_probe.py "pink cursor" "kawaii cursor"
  python3 -I cws_rank_probe.py --theme "pink theme"
  python3 -I cws_rank_probe.py --find "Aesthetic Pink Retro Cursor Pack" "pink cursor"

Fetches the public, server-rendered search page and each result's detail page
(users label, rating, ratings count). No sign-in, no cookies. Run it weekly and
append the output to a log to track rank changes after a rename. The users
label is a rounded bucket, not the dashboard figure. Detail pages occasionally
return no count; the script retries 5 times and prints None if still missing.
"""
import html, re, subprocess, sys, time, urllib.parse

TYPE = "EXTENSION"


def fetch(url):
    return subprocess.run(["curl", "-s", "-L", "-m", "40", url],
                          capture_output=True, text=True).stdout


def search(q, n=8):
    s = fetch("https://chromewebstore.google.com/search/" + urllib.parse.quote(q)
              + "?itemTypes=" + TYPE + "&hl=en")
    res = []
    for m in re.finditer(r'<h2 class="CiI2if">(.*?)</h2>', s):
        title = html.unescape(m.group(1))
        pre = s[max(0, m.start() - 3000):m.start()]
        hrefs = re.findall(r'href="\./detail/([^"]+)"', pre)
        item = (title, hrefs[-1] if hrefs else None)
        if item not in res:
            res.append(item)
    return res[:n]


def detail(href):
    s = fetch("https://chromewebstore.google.com/detail/" + href + "?hl=en")
    t = html.unescape(re.sub(r"<[^>]+>", "|", s))
    t = re.sub(r"\|+", "|", t)
    i = t.find("Add to Chrome")
    seg = t[max(0, i - 200):i] if i > 0 else ""
    users = re.search(r"([\d,\.]+[KM]?\+?) users", seg)
    rating = re.search(r"\|([\d\.]+)\|\(\|([\d,\.]+[KM]?) ratings?", seg)
    return (users.group(1) if users else None,
            rating.group(1) if rating else None,
            rating.group(2) if rating else None)


def run(q, n=8, find=None):
    results = search(q, n)
    print("##", q)
    for rank, (title, href) in enumerate(results, 1):
        if find and find.lower() not in title.lower():
            continue
        d = None
        for _ in range(5):
            d = detail(href) if href else None
            if d and d[0]:
                break
            time.sleep(2)
        print(rank, "|", title, "|", "users=%s rating=%s ratings=%s" % d if d else "")
    if find and not any(find.lower() in t.lower() for t, _ in results):
        print("not in the first %d results" % n)


if __name__ == "__main__":
    args = sys.argv[1:]
    find = None
    if args and args[0] == "--theme":
        TYPE = "THEME"
        args = args[1:]
    if args and args[0] == "--find":
        find, args = args[1], args[2:]
    for q in args:
        run(q, find=find)
