/* speech-core.js: LoveSpark speech module (plain JS, no dependencies).

   Written for Cozy and meant to be reused unchanged by LoveSpark Read Aloud.
   Everything here uses the voices the device already has (Web Speech API).
   No network service, no model download, no key.

   What it does
   - rankVoices(voices, lang): the device's LOCAL voices for a language, best first.
     Language first (exact region, then the base language), then voices known to
     sound natural (Premium, Natural, Neural, Enhanced, Siri, the local Google voices
     on ChromeOS and Android) above the legacy and novelty ones.
     A remote (network) voice is never returned: speaking with one would send the
     page's text to a server. A voice counts as remote when localService is not
     true, or when its name says "Online".
   - loadVoices(): waits for the voice list (it often arrives late, through
     voiceschanged) and resolves with whatever is there after a short timeout.
   - splitSentences(text, lang): sentence chunks with their offsets, using
     Intl.Segmenter where it exists and a tested fallback where it does not; very
     long sentences are cut at commas, then at spaces, so no single utterance runs
     long (Chrome is reported to cut off long utterances).
   - createReader(callbacks): a sentence queue. pause, resume, stop, next, prev,
     setRate and setVoice act at once (the current sentence is cancelled and
     restarted), and the reading position is kept.
   - collectText(range) / rangeFor(map, start, end): the text of a DOM Range with a
     map back to the page, so a sentence or word can be highlighted.
   - highlight(name, range) / clearHighlights(): the CSS Custom Highlight API.
   - pickVoice(voices, lang, preferred): the voice to read with, always local; when
     no local voice speaks the language it falls back to another local voice and says
     so (forLang: false); with no local voice at all it returns null, and the reader
     refuses to speak: an utterance is never created without an explicit local voice.
   - getPreferredVoice(lang) / setPreferredVoice(lang, voiceURI): the chosen voice,
     remembered per base language in the extension's local storage. */
'use strict';

(function (root) {
  if (root.LSSpeech) return;

  // ── Languages ───────────────────────────────────────────────────────────────
  function normLang(tag) {
    return String(tag || '').trim().replace(/_/g, '-').toLowerCase();
  }
  function baseLang(tag) {
    return normLang(tag).split('-')[0];
  }
  /** 2 = same language and region, 1 = same base language, 0 = other. */
  function langScore(voiceLang, wanted) {
    const v = normLang(voiceLang);
    const w = normLang(wanted);
    if (!v || !w) return 0;
    if (v === w) return 2;
    return baseLang(v) === baseLang(w) ? 1 : 0;
  }

  /** The language of the text at a node: nearest lang attribute, then the page, then the browser. */
  function detectLang(node) {
    let el = node && (node.nodeType === 1 ? node : node.parentElement);
    const tagged = el && el.closest ? el.closest('[lang]') : null;
    const fromNode = tagged && tagged.getAttribute('lang');
    if (fromNode) return fromNode;
    const doc = (el && el.ownerDocument) || root.document;
    const fromPage = doc && doc.documentElement && doc.documentElement.getAttribute('lang');
    if (fromPage) return fromPage;
    return (root.navigator && root.navigator.language) || 'en';
  }

  // ── Voice ranking ───────────────────────────────────────────────────────────
  // macOS novelty voices: fun, but never a reading voice.
  const NOVELTY = [
    'albert', 'bad news', 'bahh', 'bells', 'boing', 'bubbles', 'cellos', 'deranged',
    'good news', 'hysterical', 'jester', 'organ', 'pipe organ', 'superstar', 'trinoids',
    'whisper', 'wobble', 'zarvox', 'fred', 'junior', 'ralph', 'kathy', 'princess',
  ];
  // Long-standing system voices that are clear, if not neural.
  const DECENT = [
    'samantha', 'daniel', 'karen', 'moira', 'tessa', 'ava', 'allison', 'susan', 'zoe',
    'serena', 'kate', 'oliver', 'aria', 'jenny', 'guy', 'zira', 'hazel', 'libby', 'sonia',
  ];

  function isRemote(voice) {
    return !voice || voice.localService !== true || /\bonline\b/i.test(voice.name || '');
  }

  function firstWord(name) {
    return name.replace(/^(microsoft|apple|google)\s+/, '').split(/[\s(-]/)[0];
  }

  /** A rough quality score from the voice name; higher sounds more natural. */
  function quality(voice) {
    const n = String(voice.name || '').toLowerCase();
    if (NOVELTY.includes(n) || NOVELTY.includes(n.replace(/\s*\(.*\)$/, ''))) return -100;
    if (/espeak/.test(n)) return -80;
    let q = 0;
    if (/\bpremium\b/.test(n)) q = 60;
    else if (/\b(natural|neural)\b/.test(n)) q = 55;
    else if (/\benhanced\b/.test(n)) q = 50;
    else if (/\bsiri\b/.test(n)) q = 45;
    else if (/^google\b/.test(n)) q = 40; // local Google voices (ChromeOS, Android)
    else if (DECENT.includes(firstWord(n))) q = 20;
    else if (/\b(david|mark|george|james)\b/.test(n)) q = 10;
    if (/\bcompact\b/.test(n)) q -= 20;
    if (voice.default) q += 3;
    return q;
  }

  /**
   * The local voices for `lang`, best first. Each item: {voice, lang, quality, label}.
   * Voices for other languages and every remote voice are left out.
   */
  function rankVoices(voices, lang) {
    const out = [];
    for (const v of voices || []) {
      if (isRemote(v)) continue;
      const ls = langScore(v.lang, lang);
      if (!ls) continue;
      out.push({ voice: v, lang: ls, quality: quality(v), label: `${v.name} (${v.lang})` });
    }
    out.sort((a, b) =>
      ((a.quality <= -50) - (b.quality <= -50)) ||
      (b.lang - a.lang) ||
      (b.quality - a.quality) ||
      String(a.voice.name).localeCompare(String(b.voice.name)));
    return out;
  }

  /** The voice to use: the remembered one if it is still a ranked local voice, else the best. */
  function chooseVoice(voices, lang, preferred) {
    return pickVoice(voices, lang, preferred).voice;
  }

  /**
   * Every local voice on the device, best for `lang` first, then the other languages
   * (grouped by language, best first). Each item: {voice, lang, quality, label, forLang}.
   * Remote voices are never in it.
   */
  function listLocalVoices(voices, lang) {
    const mine = rankVoices(voices, lang).map(r => Object.assign(r, { forLang: true }));
    const rest = [];
    for (const v of voices || []) {
      if (isRemote(v) || langScore(v.lang, lang)) continue;
      rest.push({ voice: v, lang: 0, quality: quality(v), label: `${v.name} (${v.lang})`, forLang: false });
    }
    rest.sort((a, b) =>
      ((a.quality <= -50) - (b.quality <= -50)) ||
      String(a.voice.lang).localeCompare(String(b.voice.lang)) ||
      (b.quality - a.quality) ||
      String(a.voice.name).localeCompare(String(b.voice.name)));
    return mine.concat(rest);
  }

  /**
   * The voice to read with: always a LOCAL voice, or null when the device has none.
   * Returns {voice, forLang}: forLang is false when no local voice speaks `lang` and
   * another local voice is used instead (the system default if it is local, else the
   * best one for the browser's language, else the best one on the device).
   * `preferred` (a voiceURI or name) wins when it is one of the local voices.
   */
  function pickVoice(voices, lang, preferred) {
    const all = listLocalVoices(voices, lang);
    if (!all.length) return { voice: null, forLang: false };
    if (preferred) {
      const hit = all.find(r => r.voice.voiceURI === preferred || r.voice.name === preferred);
      if (hit && (hit.forLang || !all[0].forLang)) return { voice: hit.voice, forLang: hit.forLang };
    }
    if (all[0].forLang) return { voice: all[0].voice, forLang: true };
    const def = all.find(r => r.voice.default && r.quality > -50);
    if (def) return { voice: def.voice, forLang: false };
    const ui = rankVoices(voices, (root.navigator && root.navigator.language) || 'en');
    if (ui.length && ui[0].quality > -50) return { voice: ui[0].voice, forLang: false };
    return { voice: all[0].voice, forLang: false };
  }

  function synthOf() {
    return root.speechSynthesis || null;
  }

  /** Resolves with the voice list once it is non-empty, or after timeoutMs with whatever is there. */
  function loadVoices(timeoutMs = 2000) {
    const synth = synthOf();
    return new Promise(resolve => {
      if (!synth) { resolve([]); return; }
      const now = synth.getVoices();
      if (now && now.length) { resolve(now); return; }
      let done = false;
      let timer = null;
      const finish = () => {
        if (done) return;
        done = true;
        clearTimeout(timer);
        if (synth.removeEventListener) synth.removeEventListener('voiceschanged', onChange);
        resolve(synth.getVoices() || []);
      };
      const onChange = () => { if ((synth.getVoices() || []).length) finish(); };
      if (synth.addEventListener) synth.addEventListener('voiceschanged', onChange);
      timer = setTimeout(finish, timeoutMs);
    });
  }

  /** Calls fn whenever the voice list changes; returns an unsubscribe function. */
  function onVoicesChanged(fn) {
    const synth = synthOf();
    if (!synth || !synth.addEventListener) return () => {};
    synth.addEventListener('voiceschanged', fn);
    return () => synth.removeEventListener('voiceschanged', fn);
  }

  // ── Remembered voice per language ───────────────────────────────────────────
  const PREF_KEY = 'lsSpeechVoices';
  function storageArea() {
    const api = root.chrome || root.browser;
    return api && api.storage && api.storage.local ? api.storage.local : null;
  }
  async function getPreferredVoice(lang) {
    const area = storageArea();
    if (!area) return null;
    try {
      const got = await area.get(PREF_KEY);
      return ((got && got[PREF_KEY]) || {})[baseLang(lang)] || null;
    } catch (err) { return null; }
  }
  async function setPreferredVoice(lang, voiceURI) {
    const area = storageArea();
    if (!area) return;
    const got = await area.get(PREF_KEY);
    const all = Object.assign({}, (got && got[PREF_KEY]) || {});
    if (voiceURI) all[baseLang(lang)] = voiceURI;
    else delete all[baseLang(lang)];
    await area.set({ [PREF_KEY]: all });
  }

  // ── Sentences ───────────────────────────────────────────────────────────────
  const MAX_CHUNK = 220;
  const ABBREV = /(?:^|[\s(])(?:mr|mrs|ms|dr|prof|st|sr|jr|vs|etc|no|fig|e\.g|i\.e)\.$/i;

  /** Sentence boundaries without Intl.Segmenter: end punctuation (plus closing quotes) or a line break. */
  function fallbackSegments(text) {
    const out = [];
    const re = /[^.!?…。！？\n]+(?:[.!?…。！？]+["'”’)\]]*|\n+|$)/g;
    let m;
    while ((m = re.exec(text)) !== null) {
      if (!m[0]) { re.lastIndex++; continue; }
      out.push({ start: m.index, end: m.index + m[0].length });
    }
    return out;
  }

  function segmenterSegments(text, lang) {
    if (typeof Intl === 'undefined' || typeof Intl.Segmenter !== 'function') return null;
    try {
      const seg = new Intl.Segmenter(lang || undefined, { granularity: 'sentence' });
      return Array.from(seg.segment(text), s => ({ start: s.index, end: s.index + s.segment.length }));
    } catch (err) { return null; }
  }

  /** Cut a long piece at , ; : or a dash, then at spaces, so each part is at most max chars. */
  function splitLong(text, start, end, max) {
    if (end - start <= max) return [{ start, end }];
    const parts = [];
    let s = start;
    while (end - s > max) {
      const slice = text.slice(s, s + max);
      let cut = -1;
      const punct = /[,;:–—]\s/g;
      let m;
      while ((m = punct.exec(slice)) !== null) if (m.index > max * 0.4) cut = m.index + 1;
      if (cut < 0) {
        const sp = slice.lastIndexOf(' ');
        cut = sp > max * 0.4 ? sp : max;
      }
      parts.push({ start: s, end: s + cut });
      s += cut;
    }
    parts.push({ start: s, end });
    return parts;
  }

  /**
   * Sentences of `text` as [{text, start, end}] with offsets into `text`.
   * Pass {segmenter: false} to force the fallback (used by the tests).
   */
  function splitSentences(text, lang, opts) {
    const o = opts || {};
    const max = o.maxLength || MAX_CHUNK;
    const src = String(text || '');
    const found = (o.segmenter === false ? null : segmenterSegments(src, lang)) || fallbackSegments(src);
    // "Mr." or "e.g." is not the end of a sentence: join it to what follows
    const raw = [];
    for (const r of found) {
      const prev = raw[raw.length - 1];
      if (prev && ABBREV.test(src.slice(prev.start, prev.end).trimEnd()) && !/\n/.test(src.slice(prev.start, prev.end))) {
        prev.end = r.end;
      } else {
        raw.push({ start: r.start, end: r.end });
      }
    }
    const out = [];
    for (const r of raw) {
      // a line break inside a segment is a block boundary: split there too
      let s = r.start;
      const pieces = [];
      for (let i = r.start; i < r.end; i++) {
        if (src[i] === '\n') { pieces.push([s, i]); s = i + 1; }
      }
      pieces.push([s, r.end]);
      for (let [a, b] of pieces) {
        while (a < b && /\s/.test(src[a])) a++;
        while (b > a && /\s/.test(src[b - 1])) b--;
        if (b <= a || !/[\p{L}\p{N}]/u.test(src.slice(a, b))) continue;
        for (const p of splitLong(src, a, b, max)) {
          let pa = p.start, pb = p.end;
          while (pa < pb && /\s/.test(src[pa])) pa++;
          while (pb > pa && /\s/.test(src[pb - 1])) pb--;
          if (pb > pa) out.push({ text: src.slice(pa, pb), start: pa, end: pb });
        }
      }
    }
    return out;
  }

  // ── Reader: one utterance per sentence, queued ──────────────────────────────
  /**
   * callbacks: onSentence(index, sentence), onWord(index, start, end) with offsets
   * into the full text, onState(state), onEnd(), onError(code).
   * state: 'idle' | 'playing' | 'paused'.
   */
  function createReader(callbacks) {
    const cb = callbacks || {};
    const Utterance = root.SpeechSynthesisUtterance;
    let sentences = [];
    let index = 0;
    let gen = 0;
    let state = 'idle';
    let opts = { lang: '', voice: null, rate: 1, pitch: 1 };
    let current = null; // keep a reference so the utterance is not garbage-collected mid-sentence
    let errors = 0;

    const setState = (s) => { state = s; if (cb.onState) cb.onState(s); };

    function wordEnd(text, i) {
      const m = /^[\p{L}\p{N}\p{M}'’-]+/u.exec(text.slice(i));
      return i + (m ? m[0].length : 1);
    }

    function speakCurrent() {
      const synth = synthOf();
      const g = ++gen;
      if (synth) synth.cancel();
      if (index >= sentences.length) { finish(); return; }
      const s = sentences[index];
      if (cb.onSentence) cb.onSentence(index, s);
      if (!synth || !Utterance) { if (cb.onError) cb.onError('unsupported'); stop(); return; }
      // Only an explicit LOCAL voice may speak. With no voice set the browser chooses,
      // and it can choose a network voice that sends the text to a server.
      if (!opts.voice || isRemote(opts.voice)) { if (cb.onError) cb.onError('no-local-voice'); stop(); return; }
      const u = new Utterance(s.text);
      u.voice = opts.voice;
      u.lang = opts.voice.lang || opts.lang || '';
      u.rate = opts.rate;
      u.pitch = opts.pitch;
      u.onboundary = (e) => {
        if (g !== gen || !cb.onWord) return;
        if (e && e.name && e.name !== 'word') return;
        const i = (e && e.charIndex) || 0;
        const len = e && e.charLength ? e.charLength : wordEnd(s.text, i) - i;
        cb.onWord(index, s.start + i, s.start + i + len);
      };
      u.onend = () => {
        if (g !== gen) return;
        errors = 0;
        index++;
        speakCurrent();
      };
      u.onerror = (e) => {
        if (g !== gen) return;
        const code = (e && e.error) || 'error';
        if (code === 'interrupted' || code === 'canceled') return;
        if (cb.onError) cb.onError(code);
        if (++errors >= 3) { stop(); return; }
        index++;
        speakCurrent();
      };
      current = u;
      synth.speak(u);
    }

    function finish() {
      gen++;
      current = null;
      setState('idle');
      if (cb.onEnd) cb.onEnd();
    }

    function start(text, o) {
      opts = Object.assign({ lang: '', voice: null, rate: 1, pitch: 1 }, o || {});
      sentences = Array.isArray(text) ? text : splitSentences(text, opts.lang);
      index = Math.max(0, Math.min(opts.startIndex || 0, sentences.length));
      errors = 0;
      setState('playing');
      speakCurrent();
    }
    function pause() {
      if (state !== 'playing') return;
      gen++;
      const synth = synthOf();
      if (synth) synth.cancel();
      setState('paused');
    }
    function resume() {
      if (state !== 'paused') return;
      setState('playing');
      speakCurrent();
    }
    function stop() {
      gen++;
      const synth = synthOf();
      if (synth) synth.cancel();
      current = null;
      sentences = [];
      index = 0;
      setState('idle');
    }
    function jump(delta) {
      if (state === 'idle') return;
      index = Math.max(0, Math.min(index + delta, sentences.length - 1));
      if (state === 'playing') speakCurrent();
      else if (cb.onSentence) cb.onSentence(index, sentences[index]);
    }
    function restartIfPlaying() { if (state === 'playing') speakCurrent(); }

    return {
      start, pause, resume, stop,
      next: () => jump(1),
      prev: () => jump(-1),
      setRate(r) { if (r === opts.rate) return; opts.rate = r; restartIfPlaying(); },
      setVoice(v) { if (v === opts.voice || !v || isRemote(v)) return; opts.voice = v; restartIfPlaying(); },
      get state() { return state; },
      get index() { return index; },
      get count() { return sentences.length; },
      get sentences() { return sentences; },
      get current() { return current; },
    };
  }

  // ── Page text and highlights ────────────────────────────────────────────────
  const SKIP = 'script,style,noscript,template,textarea,select,option,[aria-hidden="true"],[data-cozy-agent]';

  function blockOf(node) {
    let el = node.parentElement;
    while (el && el.parentElement) {
      const d = getComputedStyle(el).display;
      if (!d.startsWith('inline') && d !== 'contents') return el;
      el = el.parentElement;
    }
    return el;
  }

  /**
   * The text inside a Range, with a map back to its text nodes. Whitespace is turned
   * into plain spaces one for one (so offsets stay exact), and a line break is put
   * between blocks so sentences never run across a heading and a paragraph.
   */
  function collectText(range) {
    const out = { text: '', pieces: [] };
    if (!range) return out;
    let rootNode = range.commonAncestorContainer;
    if (rootNode.nodeType !== 1) rootNode = rootNode.parentNode;
    if (!rootNode) return out;
    const doc = rootNode.ownerDocument || root.document;
    const walker = doc.createTreeWalker(rootNode, 4 /* SHOW_TEXT */, {
      acceptNode(n) {
        if (!range.intersectsNode(n)) return 2;
        const p = n.parentElement;
        if (!p || p.closest(SKIP)) return 2;
        return 1;
      },
    });
    let lastBlock = null;
    let n;
    while ((n = walker.nextNode())) {
      let s = 0;
      let e = n.data.length;
      if (n === range.startContainer) s = range.startOffset;
      if (n === range.endContainer) e = range.endOffset;
      if (e <= s) continue;
      const block = blockOf(n);
      if (lastBlock && block !== lastBlock) out.text += '\n';
      lastBlock = block;
      out.pieces.push({ node: n, nodeStart: s, textStart: out.text.length, len: e - s });
      out.text += n.data.slice(s, e).replace(/\s/g, ' ');
    }
    return out;
  }

  /** A DOM Range for [start, end) of collectText's text, or null when the page changed. */
  function rangeFor(map, start, end) {
    if (!map || !map.pieces.length || end <= start) return null;
    const ps = map.pieces;
    const find = (pos, isEnd) => {
      for (const p of ps) {
        const a = p.textStart;
        const b = p.textStart + p.len;
        if (isEnd ? (pos > a && pos <= b) : (pos >= a && pos < b)) return { p, off: p.nodeStart + (pos - a) };
      }
      return null;
    };
    const a = find(start, false);
    const b = find(end, true);
    if (!a || !b || !a.p.node.isConnected || !b.p.node.isConnected) return null;
    try {
      const r = (a.p.node.ownerDocument || root.document).createRange();
      r.setStart(a.p.node, a.off);
      r.setEnd(b.p.node, b.off);
      return r;
    } catch (err) { return null; }
  }

  function highlightSupported() {
    return typeof CSS !== 'undefined' && !!CSS.highlights && typeof root.Highlight === 'function';
  }
  function highlight(name, range) {
    if (!highlightSupported()) return false;
    if (!range) { CSS.highlights.delete(name); return false; }
    CSS.highlights.set(name, new root.Highlight(range));
    return true;
  }
  function clearHighlights(names) {
    if (!highlightSupported()) return;
    for (const n of names) CSS.highlights.delete(n);
  }

  root.LSSpeech = {
    normLang, baseLang, langScore, detectLang,
    isRemote, quality, rankVoices, listLocalVoices, pickVoice, chooseVoice, loadVoices, onVoicesChanged,
    getPreferredVoice, setPreferredVoice,
    splitSentences, _fallbackSegments: fallbackSegments,
    createReader,
    collectText, rangeFor, highlightSupported, highlight, clearHighlights,
  };
})(typeof globalThis !== 'undefined' ? globalThis : window);
