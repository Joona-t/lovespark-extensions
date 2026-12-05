'use strict';

/* TTSAgent: read the selected text aloud with the best voice the device has.
   Voices, sentence queue and highlights come from content/speech-core.js (LSSpeech).
   Nothing is sent anywhere: only local voices are offered or chosen. */

const TTS_HL_SENTENCE = 'cozy-tts-sentence';
const TTS_HL_WORD = 'cozy-tts-word';
const TTS_RATE_MIN = 0.5;
const TTS_RATE_MAX = 2.0;
// language tags such as fr-FR must not break across lines at the hyphen
const nb = (tag) => String(tag || '').replace(/-/g, '\u2011');

// Toolbar and highlight colours per LoveSpark theme. Every pair is at least 4.5:1
// (text) and the highlight sets both colours, so it reads on any page.
const TTS_PALETTES = {
  retro: { bg: '#FFF4F8', fg: '#5C1A36', border: '#C2185B', btn: '#FBD3E3', accent: '#A3154D', accentFg: '#FFFFFF',
    sentBg: '#FFF0A8', sentFg: '#1F1A10', wordBg: '#5C1A36', wordFg: '#FFFFFF' },
  beige: { bg: '#F5EFE0', fg: '#4A3A1F', border: '#8B5E46', btn: '#E5DBC4', accent: '#7A4A35', accentFg: '#FFFFFF',
    sentBg: '#FFF0A8', sentFg: '#1F1A10', wordBg: '#4A3A1F', wordFg: '#FFFFFF' },
  dark: { bg: '#1A1128', fg: '#F0E6F6', border: '#FF6EB4', btn: '#2E2140', accent: '#FF6EB4', accentFg: '#1A1128',
    sentBg: '#2A1F3D', sentFg: '#FFFFFF', wordBg: '#FF6EB4', wordFg: '#1A1128' },
  slate: { bg: '#252525', fg: '#ECECEC', border: '#D4714E', btn: '#383838', accent: '#E8926E', accentFg: '#1E1E1E',
    sentBg: '#383838', sentFg: '#FFFFFF', wordBg: '#E8926E', wordFg: '#1E1E1E' },
};

class TTSAgent {
  constructor(bus) {
    this._bus = bus;
    this._enabled = false;
    this._settings = { speed: 1.0, voice: '', highlightMode: 'sentence' };
    this._host = null;
    this._shadow = null;
    this._fabEl = null;
    this._toolbarEl = null;
    this._els = {};
    this._pageStyle = null;
    this._range = null;      // the selection the FAB will read
    this._map = null;        // collectText() of what is being read
    this._lang = '';
    this._voices = [];
    this._ranked = [];
    this._voice = null;
    this._voiceForLang = true;
    this._theme = 'retro';
    this._reader = null;
    this._unsubVoices = null;
    this._token = 0;
    this._onSelectionChange = this._handleSelectionChange.bind(this);
    this._onFabClick = this._handleFabClick.bind(this);
    this._onStorage = this._handleStorage.bind(this);
  }

  init() {
    this._bus.on(MSG.DESTROY_ALL, () => this.destroy());
  }

  apply(settings) {
    if (!settings || !settings.enabled || !settings.tts || !settings.tts.enabled) {
      this.disable();
      return;
    }

    const first = !this._enabled;
    this._enabled = true;
    this._settings = settings.tts;

    if (!this._host) this._createDOM();
    if (first) {
      document.addEventListener('selectionchange', this._onSelectionChange);
      chrome.storage.onChanged.addListener(this._onStorage);
      chrome.storage.local.get('theme').then(({ theme }) => this._setTheme(theme)).catch(() => {});
      this._unsubVoices = LSSpeech.onVoicesChanged(() => this._refreshVoices());
    }
    const rate = this._rate();
    if (this._reader) this._reader.setRate(rate);
    this._showRate(rate);
  }

  disable() {
    if (!this._enabled) return;
    this._enabled = false;
    this._stop();
    this._removeDOM();
    document.removeEventListener('selectionchange', this._onSelectionChange);
    chrome.storage.onChanged.removeListener(this._onStorage);
    if (this._unsubVoices) { this._unsubVoices(); this._unsubVoices = null; }
  }

  destroy() { this.disable(); }

  _rate() {
    const r = Number(this._settings.speed) || 1.0;
    return Math.min(TTS_RATE_MAX, Math.max(TTS_RATE_MIN, Math.round(r * 10) / 10));
  }

  // ── DOM ─────────────────────────────────────────────────────────────────────

  _createDOM() {
    this._host = document.createElement('div');
    this._host.setAttribute('data-cozy-agent', 'TTSAgent');
    this._shadow = this._host.attachShadow({ mode: 'closed' });

    const style = document.createElement('style');
    style.textContent = `
      :host { all: initial !important; }
      * { box-sizing: border-box; }

      .cozy-tts-fab, .cozy-tts-toolbar {
        font-family: -apple-system, BlinkMacSystemFont, "Segoe UI", sans-serif;
        pointer-events: auto;
        z-index: 2147483646;
        color: var(--fg);
      }
      .cozy-tts-fab {
        position: fixed;
        display: none;
        min-height: 32px;
        background: var(--accent);
        color: var(--accent-fg);
        border: 2px solid var(--border);
        border-radius: 20px;
        padding: 6px 14px;
        font-size: 13px;
        font-weight: 600;
        cursor: pointer;
        box-shadow: 0 2px 12px rgba(0, 0, 0, 0.25);
      }

      /* left + right + width: fit-content + auto margins: centred, and free to use the
         whole window width (a left: 50% box only gets half of it and wraps early) */
      .cozy-tts-toolbar {
        position: fixed;
        bottom: 16px;
        left: 8px;
        right: 8px;
        width: fit-content;
        margin: 0 auto;
        display: none;
        flex-wrap: wrap;
        justify-content: center;
        align-items: center;
        gap: 8px;
        background: var(--bg);
        border: 2px solid var(--border);
        border-radius: 12px;
        padding: 8px 12px;
        font-size: 13px;
        box-shadow: 0 4px 20px rgba(0, 0, 0, 0.3);
      }
      .cozy-tts-toolbar button, .cozy-tts-toolbar select {
        min-width: 32px;
        min-height: 32px;
        background: var(--btn);
        color: var(--fg);
        border: 1px solid var(--border);
        border-radius: 8px;
        font: inherit;
        cursor: pointer;
      }
      .cozy-tts-toolbar button { font-size: 16px; line-height: 1; padding: 4px 8px; }
      .cozy-tts-toolbar select { max-width: 220px; padding: 4px 6px; font-size: 13px; }
      .cozy-tts-toolbar button:hover, .cozy-tts-toolbar select:hover { border-color: var(--fg); }
      .cozy-tts-toolbar button:disabled, .cozy-tts-toolbar select:disabled { opacity: 0.55; cursor: not-allowed; }
      .cozy-tts-toolbar :focus-visible, .cozy-tts-fab:focus-visible {
        outline: 3px solid var(--fg);
        outline-offset: 2px;
      }
      .cozy-tts-group { display: inline-flex; align-items: center; gap: 8px; }
      .cozy-tts-rate, .cozy-tts-pos { min-width: 40px; text-align: center; font-variant-numeric: tabular-nums; }
      .cozy-tts-note { font-size: 12px; max-width: 420px; line-height: 1.4; }
      .cozy-tts-note:empty { display: none; }
      .cozy-tts-sr { position: absolute; width: 1px; height: 1px; overflow: hidden; clip: rect(0 0 0 0); white-space: nowrap; }

      @media (forced-colors: active) {
        .cozy-tts-fab, .cozy-tts-toolbar, .cozy-tts-toolbar button, .cozy-tts-toolbar select { border-color: CanvasText; }
      }
    `;

    const mk = (tag, cls, attrs) => {
      const el = document.createElement(tag);
      if (cls) el.className = cls;
      for (const [k, v] of Object.entries(attrs || {})) el.setAttribute(k, v);
      return el;
    };
    const btn = (label, text, fn) => {
      const b = mk('button', '', { type: 'button', 'aria-label': label, title: label });
      b.textContent = text;
      b.addEventListener('click', fn);
      return b;
    };

    this._fabEl = mk('button', 'cozy-tts-fab', { type: 'button', 'aria-label': 'Read aloud' });
    this._fabEl.textContent = '\u{1F50A} Read aloud';
    this._fabEl.addEventListener('mousedown', (e) => e.preventDefault()); // keep the selection
    this._fabEl.addEventListener('click', this._onFabClick);

    const bar = mk('div', 'cozy-tts-toolbar', { role: 'toolbar', 'aria-label': 'Cozy read aloud' });
    const e = this._els;
    e.prev = btn('Previous sentence', '⏮', () => this._reader && this._reader.prev());
    e.pause = btn('Pause', '⏸', () => this._togglePause());
    e.stop = btn('Stop reading', '⏹', () => this._stop());
    e.next = btn('Next sentence', '⏭', () => this._reader && this._reader.next());
    e.pos = mk('span', 'cozy-tts-pos', { 'aria-label': 'Sentence' });
    const playGroup = mk('span', 'cozy-tts-group');
    playGroup.append(e.prev, e.pause, e.stop, e.next, e.pos);

    e.slower = btn('Slower', '−', () => this._changeRate(-0.1));
    e.rate = mk('span', 'cozy-tts-rate', { 'aria-live': 'polite', 'aria-label': 'Reading speed' });
    e.faster = btn('Faster', '+', () => this._changeRate(0.1));
    const rateGroup = mk('span', 'cozy-tts-group', { role: 'group', 'aria-label': 'Reading speed' });
    rateGroup.append(e.slower, e.rate, e.faster);

    e.voice = mk('select', '', { 'aria-label': 'Voice', title: 'Voice (from this device)' });
    e.voice.addEventListener('change', () => this._pickVoice(e.voice.value));
    e.note = mk('span', 'cozy-tts-note', { role: 'status' });

    bar.append(playGroup, rateGroup, e.voice, e.note);
    this._toolbarEl = bar;

    this._shadow.append(style, this._fabEl, bar);
    document.documentElement.appendChild(this._host);
    this._applyTheme();
  }

  _removeDOM() {
    if (this._host) {
      this._host.remove();
      this._host = null;
      this._shadow = null;
      this._fabEl = null;
      this._toolbarEl = null;
      this._els = {};
    }
    if (this._pageStyle) { this._pageStyle.remove(); this._pageStyle = null; }
  }

  // ── Theme ───────────────────────────────────────────────────────────────────

  _handleStorage(changes, area) {
    if (area === 'local' && changes.theme) this._setTheme(changes.theme.newValue);
  }

  _setTheme(theme) {
    this._theme = TTS_PALETTES[theme] ? theme : 'retro';
    this._applyTheme();
  }

  _applyTheme() {
    const p = TTS_PALETTES[this._theme];
    if (this._host) {
      const vars = { bg: p.bg, fg: p.fg, border: p.border, btn: p.btn, accent: p.accent, 'accent-fg': p.accentFg };
      for (const [k, v] of Object.entries(vars)) this._host.style.setProperty(`--${k}`, v);
    }
    // ::highlight() must live in the page's own style sheets.
    if (!this._pageStyle) {
      this._pageStyle = document.createElement('style');
      this._pageStyle.setAttribute('data-cozy-agent', 'TTSAgent-highlight');
      (document.head || document.documentElement).appendChild(this._pageStyle);
    }
    this._pageStyle.textContent = `
      ::highlight(${TTS_HL_SENTENCE}) { background-color: ${p.sentBg}; color: ${p.sentFg}; }
      ::highlight(${TTS_HL_WORD}) { background-color: ${p.wordBg}; color: ${p.wordFg}; }
      @media (forced-colors: active) {
        ::highlight(${TTS_HL_SENTENCE}) { background-color: Highlight; color: HighlightText; }
        ::highlight(${TTS_HL_WORD}) { background-color: Mark; color: MarkText; }
      }`;
  }

  // ── Selection and FAB ───────────────────────────────────────────────────────

  _handleSelectionChange() {
    const sel = window.getSelection();
    const text = sel?.toString().trim();

    if (!text || text.length < 2 || !sel.rangeCount) {
      if (this._fabEl) this._fabEl.style.display = 'none';
      return;
    }

    try {
      const range = sel.getRangeAt(0);
      if (this._host && this._host.contains(range.commonAncestorContainer)) return;
      this._range = range.cloneRange();
      const rect = range.getBoundingClientRect();
      if (this._fabEl) {
        this._fabEl.style.display = 'block';
        this._fabEl.style.top = `${Math.min(rect.bottom + 8, window.innerHeight - 44)}px`;
        this._fabEl.style.left = `${Math.max(8, Math.min(rect.left, window.innerWidth - 140))}px`;
      }
    } catch (err) { console.warn('[cozy-tts] selection:', err); }
  }

  async _handleFabClick() {
    if (!this._range) return;
    this._fabEl.style.display = 'none';
    const range = this._range;
    this._range = null;
    await this._speakRange(range);
  }

  // ── Voices ──────────────────────────────────────────────────────────────────

  async _resolveVoice() {
    this._voices = await LSSpeech.loadVoices(2000);
    let preferred = await LSSpeech.getPreferredVoice(this._lang);
    if (!preferred && this._settings.voice) preferred = this._settings.voice; // choice made in Cozy 1.1.38 or older
    this._applyPick(LSSpeech.pickVoice(this._voices, this._lang, preferred));
  }

  // Only local voices are ever listed or used (LSSpeech.pickVoice / listLocalVoices).
  _applyPick(pick) {
    this._ranked = LSSpeech.listLocalVoices(this._voices, this._lang);
    this._voice = pick.voice;
    this._voiceForLang = pick.forLang;
    this._renderVoices();
  }

  _refreshVoices() {
    if (!this._enabled || !this._lang) return;
    const voices = window.speechSynthesis ? speechSynthesis.getVoices() : [];
    if (!voices.length) return;
    this._voices = voices;
    LSSpeech.getPreferredVoice(this._lang).then(pref => {
      const keep = this._voice && LSSpeech.listLocalVoices(voices, this._lang).some(r => r.voice === this._voice);
      const pick = keep ? { voice: this._voice, forLang: this._voiceForLang } : LSSpeech.pickVoice(voices, this._lang, pref);
      this._applyPick(pick);
      if (this._reader && pick.voice) this._reader.setVoice(pick.voice);
    });
  }

  _renderVoices() {
    const sel = this._els.voice;
    if (!sel) return;
    sel.textContent = '';
    const note = this._els.note;
    if (!this._voice) {
      const o = document.createElement('option');
      o.value = '';
      o.textContent = 'No voice on this device';
      sel.appendChild(o);
      sel.disabled = true;
      note.textContent = 'This device has no voice of its own, so Cozy cannot read aloud here. ' +
        'Cozy does not use online voices, because they would send the page\'s text to a server. ' +
        this._voiceHelp();
      return;
    }
    sel.disabled = false;
    const groups = [
      ['For this page', this._ranked.filter(r => r.forLang)],
      ['Other languages', this._ranked.filter(r => !r.forLang)],
    ];
    for (const [label, items] of groups) {
      if (!items.length) continue;
      const g = document.createElement('optgroup');
      g.label = label;
      for (const r of items) {
        const o = document.createElement('option');
        o.value = r.voice.voiceURI || r.voice.name;
        o.textContent = r.label;
        if (r.voice === this._voice) o.selected = true;
        g.appendChild(o);
      }
      sel.appendChild(g);
    }
    note.textContent = this._voiceForLang ? '' :
      `No voice for this page's language (${nb(this._lang)}) on this device, so Cozy is reading with ` +
      `${this._voice.name} (${nb(this._voice.lang)}), a voice for another language. ` +
      this._voiceHelp();
  }

  /** Where voices are added on this system, in plain words. */
  _voiceHelp() {
    const p = ((navigator.userAgentData && navigator.userAgentData.platform) || navigator.platform || '').toLowerCase();
    if (p.includes('mac')) return 'To add one on a Mac: System Settings, Accessibility, Spoken Content, System voice, Manage Voices.';
    if (p.includes('win')) return 'To add one on Windows: Settings, Time & language, Speech, Add voices.';
    if (p.includes('cros') || p.includes('chrome os') || p.includes('chromeos')) return 'To add one on a Chromebook: Settings, Accessibility, Text-to-Speech.';
    if (p.includes('linux')) return 'To add one on Linux: install a speech engine (for example speech-dispatcher with espeak-ng or RHVoice) and restart the browser.';
    return 'Your system\'s speech settings can add one.';
  }

  _pickVoice(uri) {
    const hit = this._ranked.find(r => (r.voice.voiceURI || r.voice.name) === uri);
    if (!hit) return;
    this._voice = hit.voice;
    this._voiceForLang = hit.forLang;
    this._renderVoices();
    LSSpeech.setPreferredVoice(this._lang, uri).catch(() => {});
    if (this._reader) this._reader.setVoice(hit.voice);
  }

  // ── Reading ─────────────────────────────────────────────────────────────────

  async _speakRange(range) {
    this._stop();
    const token = ++this._token;
    this._map = LSSpeech.collectText(range);
    if (!this._map.text.trim()) return;
    this._lang = LSSpeech.detectLang(range.startContainer);
    window.getSelection()?.removeAllRanges(); // so the reading highlight shows, not the selection

    if (this._toolbarEl) this._toolbarEl.style.display = 'flex';
    this._setPauseButton(false);
    this._enableControls();
    await this._resolveVoice();
    if (!this._enabled || token !== this._token) return; // stopped while the voices loaded
    if (!this._voice) { this._showNoVoice(); return; } // never speak without a local voice

    const sentences = LSSpeech.splitSentences(this._map.text, this._lang);
    this._reader = LSSpeech.createReader({
      onSentence: (i, s) => this._onSentence(i, s),
      onWord: (i, start, end) => this._highlight(TTS_HL_WORD, start, end),
      onState: (st) => this._setPauseButton(st === 'paused'),
      onEnd: () => this._finish(),
      onError: (code) => console.warn('[cozy-tts] speech error:', code),
    });
    this._reader.start(sentences, { lang: this._lang, voice: this._voice, rate: this._rate(), pitch: 1 });
  }

  // The bar stays open with the reason and a Stop button to close it; nothing is spoken.
  _showNoVoice() {
    for (const k of ['prev', 'pause', 'next', 'slower', 'faster']) if (this._els[k]) this._els[k].disabled = true;
    if (this._els.pos) this._els.pos.textContent = '';
  }

  _enableControls() {
    for (const k of ['prev', 'pause', 'next', 'slower', 'faster']) if (this._els[k]) this._els[k].disabled = false;
  }

  _onSentence(i, s) {
    LSSpeech.clearHighlights([TTS_HL_WORD]);
    const r = this._highlight(TTS_HL_SENTENCE, s.start, s.end);
    if (this._els.pos && this._reader) this._els.pos.textContent = `${i + 1}/${this._reader.count}`;
    if (r) this._scrollClear(r);
  }

  /** Keep the sentence being read inside the window and clear of the reading bar. */
  _scrollClear(range) {
    const rect = range.getBoundingClientRect();
    const bar = this._toolbarEl && this._toolbarEl.style.display !== 'none' ? this._toolbarEl.getBoundingClientRect() : null;
    const bottom = (bar && bar.height ? bar.top : window.innerHeight) - 12;
    const top = 12;
    if (rect.top >= top && rect.bottom <= bottom) return;
    // put the sentence in the middle of the free space above the bar (top-aligned if it is taller)
    const free = bottom - top;
    const want = rect.height >= free ? top : top + (free - rect.height) / 2;
    const reduce = window.matchMedia('(prefers-reduced-motion: reduce)').matches;
    window.scrollBy({ top: rect.top - want, behavior: reduce ? 'auto' : 'smooth' });
  }

  _highlight(name, start, end) {
    const r = LSSpeech.rangeFor(this._map, start, end);
    LSSpeech.highlight(name, r);
    return r;
  }

  _setPauseButton(paused) {
    const b = this._els.pause;
    if (!b) return;
    b.textContent = paused ? '▶' : '⏸';
    const label = paused ? 'Resume' : 'Pause';
    b.setAttribute('aria-label', label);
    b.title = label;
  }

  _togglePause() {
    if (!this._reader) return;
    if (this._reader.state === 'paused') this._reader.resume();
    else this._reader.pause();
  }

  _showRate(rate) {
    if (this._els.rate) this._els.rate.textContent = `${rate.toFixed(1)}x`;
  }

  _changeRate(delta) {
    const rate = Math.min(TTS_RATE_MAX, Math.max(TTS_RATE_MIN, Math.round((this._rate() + delta) * 10) / 10));
    this._settings = Object.assign({}, this._settings, { speed: rate });
    this._showRate(rate);
    if (this._reader) this._reader.setRate(rate);
    chrome.runtime.sendMessage({ type: 'UPDATE_GLOBAL', changes: { tts: { speed: rate } } }).catch(() => {});
  }

  _finish() {
    LSSpeech.clearHighlights([TTS_HL_SENTENCE, TTS_HL_WORD]);
    if (this._toolbarEl) this._toolbarEl.style.display = 'none';
    this._reader = null;
  }

  _stop() {
    this._token++;
    if (this._reader) this._reader.stop();
    else if (window.speechSynthesis) speechSynthesis.cancel();
    this._finish();
  }
}
