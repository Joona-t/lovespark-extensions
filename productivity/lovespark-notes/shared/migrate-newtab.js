// LoveSpark Notes — carry notes over from the New Tab edition (store 1.0.42 and earlier).
//
// That edition kept its list in chrome.storage.local `note_index` (an array of
// {id, title, category, pinned, wordCount, snippet, createdAt, updatedAt}) and each
// note's text as a plain string in `note_<id>`. This edition reads `ls_notes_index`
// ({notes: [...], version}) and `note_<id>` as {id, content}. Without this step an
// update shows every existing user an empty list (found 2026-12-06 by comparing the
// live package with the repo before release).
//
// Safe to run any number of times: notes already in the new index are left alone,
// `note_index` is never deleted (it stays as the original copy), and a note's text is
// only rewritten when it is still the old plain string.

const OLD_INDEX = 'note_index';
const NEW_INDEX = 'ls_notes_index';
const CONTENT = 'note_';
const KNOWN_CATEGORIES = ['idea', 'project', 'someday', 'daily'];

function get(area, keys) {
  return new Promise((resolve, reject) => area.get(keys, (r) =>
    chrome.runtime.lastError ? reject(new Error(chrome.runtime.lastError.message)) : resolve(r)));
}

function set(area, data) {
  return new Promise((resolve, reject) => area.set(data, () =>
    chrome.runtime.lastError ? reject(new Error(chrome.runtime.lastError.message)) : resolve()));
}

function countWords(text) {
  const t = (text || '').trim();
  return t ? t.split(/\s+/).length : 0;
}

/** Returns the number of notes added to the new index (0 when there was nothing to do). */
export async function migrateNewtabNotes(area = chrome.storage.local) {
  const found = await get(area, [OLD_INDEX, NEW_INDEX]);
  const old = found[OLD_INDEX];
  if (!Array.isArray(old) || old.length === 0) return 0;

  const index = found[NEW_INDEX] && Array.isArray(found[NEW_INDEX].notes)
    ? found[NEW_INDEX] : { notes: [], version: 1 };
  const have = new Set(index.notes.map((n) => n.id));
  const todo = old.filter((n) => n && n.id && !have.has(n.id));
  if (todo.length === 0) return 0;

  const texts = await get(area, todo.map((n) => CONTENT + n.id));
  const contentWrites = {};
  for (const n of todo) {
    const key = CONTENT + n.id;
    const raw = texts[key];
    const content = typeof raw === 'string' ? raw : (raw && typeof raw.content === 'string' ? raw.content : '');
    if (typeof raw === 'string') contentWrites[key] = { id: n.id, content };
    index.notes.push({
      id: n.id,
      title: n.title || '',
      category: KNOWN_CATEGORIES.includes(n.category) ? n.category : 'idea',
      pinned: !!n.pinned,
      tags: [],
      wordCount: typeof n.wordCount === 'number' ? n.wordCount : countWords(content),
      createdAt: n.createdAt || Date.now(),
      updatedAt: n.updatedAt || n.createdAt || Date.now(),
    });
  }
  // Text first, then the index: if the browser stops in between, the next run
  // finds the notes still missing from the index and adds them again.
  if (Object.keys(contentWrites).length) await set(area, contentWrites);
  await set(area, { [NEW_INDEX]: index });
  return todo.length;
}
