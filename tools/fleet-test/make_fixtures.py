"""Write the fixed test pages. Deterministic: same files every run.

small.html   about 150 elements: an ordinary short article.
heavy.html   about 9,000 elements and 20 same-origin iframes: a long feed with
             ad-like frames, the kind of page where per-element work shows up.
frame.html   the page each iframe loads.
article.html a readable article with headings, for the reading tools.
"""
from pathlib import Path

OUT = Path(__file__).resolve().parent / "fixtures"
OUT.mkdir(exist_ok=True)

PARA = (
    "The quick brown fox jumps over the lazy dog while a soft breeze moves "
    "through the garden and the afternoon light settles on the page. "
)


def card(i: int) -> str:
    return (
        f'<article class="card" id="c{i}"><h3>Card {i}</h3>'
        f"<p>{PARA}<span>inline {i}</span> <em>emphasis</em> <b>bold</b></p>"
        f'<p><a href="#c{i}">A link {i}</a> <button type="button">Button {i}</button> '
        f'<label for="i{i}">Field</label> <input id="i{i}" type="text" value="x"></p>'
        f"<ul><li>one</li><li>two</li><li>three</li></ul></article>"
    )


STYLE = (
    '<link rel="icon" href="data:,">'  # no favicon request, so no 404 in the console
    "<style>body{font:16px/1.5 system-ui;margin:24px;max-width:900px}"
    ".card{border:1px solid #ccc;padding:12px;margin:12px 0}"
    "iframe{width:300px;height:120px;border:1px solid #999}</style>"
)

(OUT / "frame.html").write_text(
    f"<!doctype html><meta charset=utf-8><title>frame</title>{STYLE}"
    f"<p>{PARA}</p><a href='#'>frame link</a>",
    encoding="utf-8",
)

(OUT / "small.html").write_text(
    f"<!doctype html><html lang=en><meta charset=utf-8><title>small</title>{STYLE}"
    f"<h1>Small page</h1>{''.join(card(i) for i in range(8))}</html>",
    encoding="utf-8",
)

frames = "".join(f'<iframe src="frame.html?{i}" title="frame {i}"></iframe>' for i in range(20))
(OUT / "heavy.html").write_text(
    f"<!doctype html><html lang=en><meta charset=utf-8><title>heavy</title>{STYLE}"
    f"<h1>Heavy page</h1>{''.join(card(i) for i in range(500))}<section>{frames}</section></html>",
    encoding="utf-8",
)

article = "".join(
    f"<h2>Section {s}</h2>" + "".join(f"<p>{PARA * 4}</p>" for _ in range(4)) for s in range(1, 7)
)
(OUT / "article.html").write_text(
    f"<!doctype html><html lang=en><meta charset=utf-8><title>A plain article for reading tools</title>{STYLE}"
    f"<main><article><h1>A plain article for reading tools</h1>{article}</article></main></html>",
    encoding="utf-8",
)

print("fixtures written to", OUT.relative_to(OUT.parent.parent.parent))

# --- pages for probes.py -------------------------------------------------------------
(OUT / "blog").mkdir(exist_ok=True)
(OUT / "blog" / "post.html").write_text(
    f"<!doctype html><html lang=en><meta charset=utf-8><title>post</title>{STYLE}"
    '<p><a id="rel" href="next.html?utm_source=newsletter&utm_medium=email">Next post</a></p></html>',
    encoding="utf-8",
)
(OUT / "blog" / "next.html").write_text(f"<!doctype html><meta charset=utf-8><title>next</title>{STYLE}<p>next</p>", encoding="utf-8")

(OUT / "probe-popup.html").write_text(
    f"<!doctype html><html lang=en><meta charset=utf-8><title>forum</title>{STYLE}"
    '<div data-probe class="thread-container">A forum thread</div>'
    '<div data-probe class="read-container">An article body</div>'
    '<div data-probe class="head-wrapper">A page header</div></html>',
    encoding="utf-8",
)

(OUT / "probe-cookie.html").write_text(
    f"<!doctype html><html lang=en><meta charset=utf-8><title>shop</title>{STYLE}"
    '<p>A shop page.</p><div id="onetrust-banner-sdk" style="position:fixed;bottom:0;left:0;right:0;'
    'background:#eee;padding:16px">We use cookies. <button>Accept</button> <button>Reject</button></div></html>',
    encoding="utf-8",
)
