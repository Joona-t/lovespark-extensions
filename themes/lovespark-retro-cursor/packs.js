// One list of cursor packs for the service worker, the popup, the content script
// and gen_css.mjs. Loaded as a classic script (importScripts / <script> / manifest).
(() => {
  const Y2K_NAMES = [
    "honey-bunny", "cyworld-dotti", "coquette-ribbon", "strawberry-milk",
    "glossy-pearl", "bubble-boba", "phone-charm", "heart-locket", "cyber-butterfly"
  ];
  const POINTER_NAMES = ["cyworld-dotti", "bubble-boba", "phone-charm", "heart-locket", "cyber-butterfly"];
  // 9 Emoji + 5 Pointer animated packs (PNG frame loops).
  const Y2K = [...Y2K_NAMES.map((n) => `${n}-emoji`), ...POINTER_NAMES.map((n) => `${n}-pointer`)];
  // Pointer packs removed in v1.1.44 (Joona, 2026-11-01) keep their theme as the Emoji pack.
  // The three original still packs, removed in v1.1.46 (Joona, 2026-12-06: "the 3 original
  // ones, I feel like they're kind of not needed anymore"), move to the nearest Korean pack:
  // Retro Pink was the default up to v1.1.41, so most installs have it stored.
  const RETIRED = {
    "retro-pink": "strawberry-milk-emoji",
    "sakura-peach": "coquette-ribbon-emoji",
    "starlight-purple": "cyber-butterfly-emoji",
    "honey-bunny-pointer": "honey-bunny-emoji",
    "coquette-ribbon-pointer": "coquette-ribbon-emoji",
    "strawberry-milk-pointer": "strawberry-milk-emoji",
    "glossy-pearl-pointer": "glossy-pearl-emoji"
  };
  const DEFAULT = "cyworld-dotti-pointer"; // for new installs (v1.1.44's choice)
  const ALL = new Set(Y2K);

  function sanitize(pack) {
    if (typeof pack === "string") {
      if (ALL.has(pack)) return pack;
      if (RETIRED[pack]) return RETIRED[pack];
    }
    return DEFAULT;
  }

  globalThis.LOVESPARK_PACKS = {
    Y2K, RETIRED, DEFAULT, sanitize,
    cssFile: (pack) => `css/${pack}.css`,
    OFF_CSS: "css/off.css",
    KEYS: {
      enabled: "lovesparkCursorEnabled",
      pack: "lovesparkCursorPack",
      animations: "lovesparkCursorAnimations" // boolean once the person chooses; absent = follow the system
    }
  };
})();
