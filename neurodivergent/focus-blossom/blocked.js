// Focus Blossom — Blocked Page Logic

(async () => {
  const params = new URLSearchParams(window.location.search);
  const domain = params.get("domain");
  const loading = document.getElementById("loadingState");
  // Nothing to show (no domain, the garden was removed, or the worker did not answer):
  // say so instead of leaving "Growing..." up for ever.
  function showGone() {
    loading.textContent = chrome.i18n.getMessage("blockedNoGarden") || "This site is not blocked.";
  }
  if (!domain) { showGone(); return; }

  const stageEmojis = ["\ud83c\udf31", "\ud83c\udf3f", "\ud83c\udf37", "\ud83c\udf38", "\ud83c\udf3a"];

  // Fetch garden data + settings from background
  let gardenResp, settingsResp;
  try {
    [gardenResp, settingsResp] = await Promise.all([
      chrome.runtime.sendMessage({ type: "getGardens" }),
      chrome.runtime.sendMessage({ type: "getSettings" })
    ]);
  } catch {
    showGone();
    return;
  }

  const garden = gardenResp && gardenResp.gardens && gardenResp.gardens[domain];
  if (!garden || !settingsResp || !settingsResp.settings) { showGone(); return; }

  const settings = settingsResp.settings;
  let totalMs = garden._displayTotalMs;
  let stage = garden._displayStage;

  // Hide loading, show main
  document.getElementById("loadingState").style.display = "none";
  document.getElementById("mainContainer").style.display = "flex";

  // --- Canvas setup ---
  const canvas = document.getElementById("gardenCanvas");
  const wrap = canvas.parentElement;
  const dpr = window.devicePixelRatio || 1;

  function sizeCanvas() {
    const rect = wrap.getBoundingClientRect();
    canvas.width = rect.width * dpr;
    canvas.height = rect.height * dpr;
    canvas.getContext("2d").scale(dpr, dpr);
    // Store logical size for renderer
    canvas._logicalW = rect.width;
    canvas._logicalH = rect.height;
  }
  sizeCanvas();

  const renderer = new GardenRenderer(canvas, garden.flowerType);
  renderer.render(totalMs, stage);

  // --- Info panel (called on load + polled every 30s for live updates) ---
  function renderInfoPanel(currentTotalMs, currentStage) {
    const stageInfo = GROWTH_STAGES[currentStage];

    document.getElementById("stageEmoji").textContent = stageEmojis[currentStage];
    document.getElementById("domainName").textContent = domain;

    // Day count
    const days = Math.floor(currentTotalMs / 86400000);
    const hours = Math.floor((currentTotalMs % 86400000) / 3600000);
    let timeStr;
    if (days >= 1) {
      timeStr = chrome.i18n.getMessage("dayLabel", [String(days)]);
    } else if (hours >= 1) {
      timeStr = `${hours}h`;
    } else {
      const mins = Math.max(1, Math.floor(currentTotalMs / 60000));
      timeStr = `${mins}m`;
    }
    document.getElementById("dayCount").textContent = `\u2014 ${timeStr}`;
    document.getElementById("stageLabel").textContent = stageLabel(currentStage);

    // Progress bar — progress within current stage toward next
    const nextStage = GROWTH_STAGES[currentStage + 1];
    let progressPct = 100;
    if (nextStage) {
      const range = nextStage.minMs - stageInfo.minMs;
      progressPct = Math.min(100, Math.round(((currentTotalMs - stageInfo.minMs) / range) * 100));
    }
    document.getElementById("progressBar").style.width = progressPct + "%";
    document.getElementById("progressText").textContent = progressPct + "%";
  }
  renderInfoPanel(totalMs, stage);

  // Poll every 30s to keep progress live without requiring reload
  setInterval(async () => {
    const resp = await chrome.runtime.sendMessage({ type: "getGardens" });
    const g = resp.gardens && resp.gardens[domain];
    if (!g) return;
    totalMs = g._displayTotalMs;
    stage = g._displayStage;
    renderInfoPanel(totalMs, stage);
  }, 30000);

  // Affirmation
  if (settings.showAffirmations) {
    document.getElementById("affirmation").textContent = `\u201c${getDailyAffirmation()}\u201d`;
  }

  // --- Back button ---
  document.getElementById("backBtn").addEventListener("click", () => {
    if (history.length > 1) {
      history.back();
    } else {
      window.close();
    }
  });

  // --- Unblock friction ---
  const friction = setupFriction(domain, garden, () => ({ stage, totalMs }));
  const unblockLink = document.getElementById("unblockLink");
  unblockLink.addEventListener("click", friction.open);
  unblockLink.addEventListener("keydown", (e) => {
    if (e.key === "Enter" || e.key === " ") {
      e.preventDefault();
      friction.open();
    }
  });

  // Opened from the popup's Unblock button: start the friction at once.
  if (params.get("unblock") === "1" && garden.isBlocked) friction.open();
})();

// The friction dialog. Its listeners are attached once; open() and close() reset one
// shared state, so reopening never stacks a second Confirm handler or an old timer.
// The service worker is the authority: it records when the dialog opened (beginUnblock),
// tells the level and wait, and refuses an unblock that comes too early or untyped.
function setupFriction(domain, garden, current) {
  const overlay = document.getElementById("frictionOverlay");
  const confirmBtn = document.getElementById("frictionConfirm");
  const cancelBtn = document.getElementById("frictionCancel");
  const timerEl = document.getElementById("frictionTimer");
  const inputWrap = document.getElementById("frictionInputWrap");
  const input = document.getElementById("frictionInput");
  const opener = document.getElementById("unblockLink");
  const fCanvas = document.getElementById("frictionCanvas");

  const state = { open: false, level: "high", timerDone: false, inputDone: false, interval: null, renderer: null, busy: false };

  function renderTimer(seconds) {
    timerEl.textContent = chrome.i18n.getMessage("blockedFrictionWait", [String(seconds)]);
  }

  function checkReady() {
    confirmBtn.disabled = !(state.open && state.timerDone && state.inputDone) || state.busy;
  }

  function stopTimer() {
    if (state.interval) clearInterval(state.interval);
    state.interval = null;
  }

  function startTimer(ms) {
    stopTimer();
    let seconds = Math.ceil(ms / 1000);
    state.timerDone = seconds <= 0;
    timerEl.style.display = state.timerDone ? "none" : "block";
    if (state.timerDone) return;
    renderTimer(seconds);
    state.interval = setInterval(() => {
      seconds--;
      renderTimer(seconds);
      if (seconds <= 0) {
        stopTimer();
        state.timerDone = true;
        timerEl.style.display = "none";
        checkReady();
      }
    }, 1000);
  }

  async function open() {
    if (state.open) return;
    state.open = true;
    state.timerDone = false;
    state.inputDone = false;
    confirmBtn.disabled = true;
    input.value = "";
    overlay.style.display = "flex";

    let resp;
    try {
      resp = await chrome.runtime.sendMessage({ type: "beginUnblock", domain });
    } catch {
      resp = null;
    }
    if (!state.open) return; // closed while waiting
    const level = (resp && resp.level) || "high";
    state.level = level;

    const { stage, totalMs } = current();
    const dpr = window.devicePixelRatio || 1;
    fCanvas.width = 280 * dpr;
    fCanvas.height = 160 * dpr;
    fCanvas.getContext("2d").scale(dpr, dpr);
    state.renderer = new GardenRenderer(fCanvas, garden.flowerType, false);
    state.renderer.renderStatic(totalMs, stage);

    if (level === "low") {
      state.inputDone = true;
      inputWrap.style.display = "none";
      confirmBtn.textContent = chrome.i18n.getMessage("blockedFrictionConfirmLow");
      startTimer(0);
    } else {
      state.inputDone = level !== "high";
      inputWrap.style.display = level === "high" ? "block" : "none";
      if (level === "high") {
        document.getElementById("frictionInputLabel").textContent =
          chrome.i18n.getMessage("blockedFrictionInputLabel", [domain]);
      }
      confirmBtn.textContent = chrome.i18n.getMessage("blockedFrictionConfirm");
      state.renderer.startDestruction(() => {});
      startTimer((resp && resp.waitMs) || (level === "medium" ? 10000 : 30000));
    }
    checkReady();
    (level === "high" ? input : cancelBtn).focus();
  }

  function close() {
    if (!state.open) return;
    state.open = false;
    stopTimer();
    if (state.renderer) state.renderer.stop();
    state.renderer = null;
    overlay.style.display = "none";
    chrome.runtime.sendMessage({ type: "cancelUnblock", domain }).catch(() => {});
    opener.focus();
  }

  input.addEventListener("input", () => {
    state.inputDone = state.level !== "high" || input.value.trim().toLowerCase() === domain.toLowerCase();
    checkReady();
  });

  cancelBtn.addEventListener("click", close);
  document.addEventListener("keydown", (e) => {
    if (e.key === "Escape" && state.open) close();
  });

  confirmBtn.addEventListener("click", async () => {
    if (confirmBtn.disabled || state.busy) return;
    state.busy = true;
    checkReady();
    let resp;
    try {
      resp = await chrome.runtime.sendMessage({ type: "unblockSite", domain, typed: input.value });
    } catch {
      resp = null;
    }
    state.busy = false;
    if (resp && resp.ok) {
      stopTimer();
      window.location.href = `https://${domain}`;
      return;
    }
    // Refused (too early, not typed, or the dialog expired): restart the wait honestly.
    if (resp && resp.reason === "wait" && resp.remainingMs) startTimer(resp.remainingMs);
    else if (resp && resp.reason === "not-started") { close(); open(); return; }
    checkReady();
  });

  return { open, close };
}
