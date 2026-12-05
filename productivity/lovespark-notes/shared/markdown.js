// LoveSpark Notes — Enhanced Markdown Parser
// Line-by-line processing. No external dependencies.
// Supported: # headings, **bold**, *italic*, `code`, ```blocks``` (with lang hints),
// - lists, 1. lists, > quote, --- hr, ~~strike~~, - [ ] checkboxes, [[wiki links]]
// Safety: the output is built with DOM nodes. Note text only ever becomes a text node
// or an attribute value, never markup, so nothing in a note can inject HTML.

/**
 * Parse markdown text to DOM nodes.
 * @param {string} text — raw markdown content
 * @returns {DocumentFragment}
 */
export function renderMarkdown(text) {
  const root = document.createDocumentFragment();
  if (!text) return root;

  const lines = text.split('\n');
  let codeBlock = null; // { lang, lines }
  let list = null;      // the open <ul>/<ol>, or null

  const closeList = () => { list = null; };
  const openList = (tag, className) => {
    if (list && list.tagName.toLowerCase() === tag && (list.className || '') === (className || '')) return list;
    list = el(tag, className ? { className } : {});
    root.appendChild(list);
    return list;
  };

  for (const raw of lines) {
    // ── Code block fence ──
    if (raw.trimStart().startsWith('```')) {
      closeList();
      if (codeBlock) {
        root.appendChild(codeBlockNode(codeBlock));
        codeBlock = null;
      } else {
        codeBlock = { lang: raw.trimStart().slice(3).trim().toLowerCase(), lines: [] };
      }
      continue;
    }

    // Inside code block — collect lines
    if (codeBlock) {
      codeBlock.lines.push(raw);
      continue;
    }

    const trimmed = raw.trimStart();

    // ── Horizontal rule ──
    if (/^-{3,}\s*$/.test(trimmed) || /^_{3,}\s*$/.test(trimmed) || /^\*{3,}\s*$/.test(trimmed)) {
      closeList();
      root.appendChild(el('hr'));
      continue;
    }

    // ── Headings ──
    const headingMatch = trimmed.match(/^(#{1,3})\s+(.+)$/);
    if (headingMatch) {
      closeList();
      root.appendChild(el('h' + headingMatch[1].length, {}, inline(headingMatch[2])));
      continue;
    }

    // ── Blockquote ──
    if (trimmed.startsWith('> ')) {
      closeList();
      root.appendChild(el('blockquote', {}, inline(trimmed.slice(2))));
      continue;
    }

    // ── Checkbox list items ──
    const checkMatch = trimmed.match(/^[-*+]\s+\[([ xX])\]\s+(.+)$/);
    if (checkMatch) {
      const checked = checkMatch[1] !== ' ';
      const icon = el('span', { className: 'checkbox' }, [checked ? '☑' : '☐']);
      openList('ul', 'checklist').appendChild(
        el('li', checked ? { className: 'checked' } : {}, [icon, ' ', ...inline(checkMatch[2])]));
      continue;
    }

    // ── Unordered list ──
    const ulMatch = trimmed.match(/^[-*+]\s+(.+)$/);
    if (ulMatch) {
      openList('ul').appendChild(el('li', {}, inline(ulMatch[1])));
      continue;
    }

    // ── Ordered list ──
    const olMatch = trimmed.match(/^\d+\.\s+(.+)$/);
    if (olMatch) {
      openList('ol').appendChild(el('li', {}, inline(olMatch[1])));
      continue;
    }

    closeList();

    // ── Empty line ──
    if (trimmed === '') {
      root.appendChild(el('br'));
      continue;
    }

    // ── Paragraph ──
    root.appendChild(el('p', {}, inline(raw)));
  }

  // Close an unterminated code block
  if (codeBlock) root.appendChild(codeBlockNode(codeBlock));

  return root;
}

function el(tag, props = {}, children = []) {
  const node = document.createElement(tag);
  if (props.className) node.className = props.className;
  if (props.dataset) Object.assign(node.dataset, props.dataset);
  for (const c of children) node.append(c);
  return node;
}

function codeBlockNode({ lang, lines }) {
  const code = el('code', lang ? { className: 'language-' + lang } : {}, highlightCode(lines.join('\n'), lang));
  return el('pre', {}, [code]);
}

// ── Inline ─────────────────────────────────────────────────────
// Applied in this order; each level's matches are parsed for the levels after it.
// Code spans come first and keep their text as is (nothing is formatted inside code).
const INLINE = [
  { re: /`([^`]+)`/g, make: (t) => el('code', {}, [t]), leaf: true },
  { re: /\*\*([^*]+)\*\*/g, make: (kids) => el('strong', {}, kids) },
  { re: /\*([^*]+)\*/g, make: (kids) => el('em', {}, kids) },
  { re: /~~([^~]+)~~/g, make: (kids) => el('del', {}, kids) },
  { re: /\[\[([^\]]+)\]\]/g, make: (t) => el('span', { className: 'wiki-link', dataset: { link: t } }, [t]), leaf: true },
];

/** Inline markdown of one line, as an array of nodes and strings. */
function inline(text, level = 0) {
  if (level >= INLINE.length) return text ? [text] : [];
  const { re, make, leaf } = INLINE[level];
  const out = [];
  let last = 0;
  re.lastIndex = 0;
  for (let m; (m = re.exec(text));) {
    out.push(...inline(text.slice(last, m.index), level + 1));
    out.push(leaf ? make(m[1]) : make(inline(m[1], level + 1)));
    last = m.index + m[0].length;
  }
  out.push(...inline(text.slice(last), level + 1));
  return out;
}

// ── Code highlighting ──────────────────────────────────────────
// One pass over the raw code: at each position the first matching token wins
// (comment, then string, then keyword, then number). Highlighting works on the raw
// text, so quotes are never turned into entities that a later rule could break
// (findings/lovespark-notes.md: `'hi'` used to show as `&#39;hi&#39;`).

const JS_KW = 'const|let|var|function|return|if|else|for|while|do|switch|case|break|continue|new|this|class|extends|import|export|from|default|async|await|try|catch|finally|throw|typeof|instanceof|in|of|yield|static|get|set|null|undefined|true|false';
const PY_KW = 'def|class|return|if|elif|else|for|while|import|from|as|try|except|finally|raise|with|lambda|pass|break|continue|and|or|not|in|is|None|True|False|self|yield|async|await|global|nonlocal';
const CSS_KW = 'color|background|border|padding|margin|display|flex|grid|position|width|height|font|opacity|transition|animation|transform|z-index|overflow|align|justify|gap|inset|top|right|bottom|left|none|auto|inherit|initial|important';

const GRAMMARS = {
  js: [
    ['hl-comment', /\/\/[^\n]*/y],
    ['hl-string', /'(?:[^'\\\n]|\\.)*'|"(?:[^"\\\n]|\\.)*"|`(?:[^`\\]|\\.)*`/y],
    ['hl-keyword', new RegExp(`\\b(?:${JS_KW})\\b`, 'y')],
    ['hl-number', /\b\d+\.?\d*\b/y],
  ],
  py: [
    ['hl-comment', /#[^\n]*/y],
    ['hl-string', /'''[\s\S]*?'''|"""[\s\S]*?"""|'(?:[^'\\\n]|\\.)*'|"(?:[^"\\\n]|\\.)*"/y],
    ['hl-keyword', new RegExp(`\\b(?:${PY_KW})\\b`, 'y')],
    ['hl-number', /\b\d+\.?\d*\b/y],
  ],
  css: [
    ['hl-comment', /\/\*[\s\S]*?\*\//y],
    ['hl-number', /#[0-9a-fA-F]{3,8}\b/y],
    ['hl-number', /\d+\.?\d*(?:px|em|rem|%|vh|vw|s|ms|deg)/y],
    ['hl-keyword', new RegExp(`\\b(?:${CSS_KW})\\b`, 'y')],
  ],
};
const LANG_ALIAS = { javascript: 'js', ts: 'js', typescript: 'js', python: 'py' };

/** Raw code text -> array of text and <span class="hl-*"> nodes. */
function highlightCode(text, lang) {
  const grammar = GRAMMARS[LANG_ALIAS[lang] || lang];
  if (!grammar) return [text];
  const out = [];
  let plain = '';
  let i = 0;
  while (i < text.length) {
    let hit = null;
    // Sticky (y) regexes match only at i; \b keeps keywords and numbers whole words.
    for (const [cls, re] of grammar) {
      re.lastIndex = i;
      const m = re.exec(text);
      if (m && m[0].length) { hit = [cls, m[0]]; break; }
    }
    if (hit) {
      if (plain) { out.push(plain); plain = ''; }
      out.push(el('span', { className: hit[0] }, [hit[1]]));
      i += hit[1].length;
    } else {
      plain += text[i];
      i += 1;
    }
  }
  if (plain) out.push(plain);
  return out;
}
