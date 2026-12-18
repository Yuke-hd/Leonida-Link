const mapURL = /^https:\/\/www\.gtabase\.com\/gta-6\/map\/?(?:[?#]|$)/;
const byId = (id) => document.getElementById(id);

let lang = "zh";
const t = (key) => MESSAGES[lang][key];

function show(id, key, state = "inactive", extra = "") {
  const node = byId(id);
  node.dataset.key = key;
  node.dataset.extra = extra;
  node.textContent = t(key) + extra;
  node.dataset.state = state;
}

async function readService(port) {
  try {
    const response = await fetch(`http://127.0.0.1:${port}/state`, {
      cache: "no-store",
      signal: AbortSignal.timeout(1800),
    });
    if (response.ok) return await response.json();
  } catch {
    // The corresponding service is unreachable.
  }
  return null;
}

async function showTab() {
  const { activeMapTab, mapContact } = await chrome.storage.session.get(["activeMapTab", "mapContact"]);
  if (activeMapTab === undefined) {
    show("map", "unbound", "waiting");
  } else if (mapContact?.tabId === activeMapTab && Date.now() - mapContact.at < 19000) {
    show("map", "bound", "online");
  } else {
    show("map", "waitMap", "waiting");
  }
}

function showGuide(guide) {
  show("guide", guide ? "running" : "disconnected", guide ? "online" : "offline");
  if (!guide) {
    for (const id of ["capture", "overlay"]) show(id, "cannotCheck");
    byId("guidance").hidden = true;
    return;
  }

  if (guide.capture) {
    show("capture", "hasFrame", "online", ` · ${guide.capture.join("×")}`);
  } else if (guide.captureAge != null) {
    show("capture", "frameLost", "offline");
  } else {
    show("capture", "waitFrame", "waiting");
  }

  if (guide.overlayConnected === true) {
    show("overlay", "tvReading", "online");
  } else if (guide.overlayConnected === undefined) {
    show("overlay", "waitGuideUpdate", "waiting");
  } else if (guide.overlayAge != null) {
    show("overlay", "tvStopped", "offline");
  } else {
    show("overlay", "waitOverlay", "waiting");
  }
  byId("guidance").textContent = guide.status ?? "";
  byId("guidance").hidden = !guide.status;
}

function applyText() {
  document.documentElement.lang = lang === "zh" ? "zh-Hans" : "en";
  document.title = t("title");
  for (const el of document.querySelectorAll("[data-i18n]")) el.textContent = t(el.dataset.i18n);
  for (const el of document.querySelectorAll("dd[data-key]")) el.textContent = t(el.dataset.key) + el.dataset.extra;
  byId("lang").value = lang;
}

async function setLang(value, save = false) {
  if (!(value in MESSAGES)) return;
  const changed = value !== lang;
  lang = value;
  await chrome.storage.local.set({ lang });
  applyText();
  if (save) {
    try {
      await fetch("http://127.0.0.1:8766/settings", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ language: lang }),
        signal: AbortSignal.timeout(1800),
      });
    } catch {
      // The guide service is offline; the choice is kept locally.
    }
  }
  return changed;
}

let langPending = false;
byId("lang").addEventListener("change", async () => {
  langPending = true;
  await setLang(byId("lang").value, true);
  langPending = false;
});

async function followGuideLanguage() {
  try {
    const response = await fetch("http://127.0.0.1:8766/settings", { cache: "no-store", signal: AbortSignal.timeout(1800) });
    if (response.ok && !langPending) await setLang((await response.json()).settings?.language);
  } catch {
    // Keep the language stored locally.
  }
}

async function refresh() {
  await followGuideLanguage();
  const [receiver, guide] = await Promise.all([readService(8765), readService(8766)]);
  show("receiver", receiver ? "online" : "disconnected", receiver ? "online" : "offline");
  showGuide(guide);
  await showTab();
  setTimeout(refresh, 1500);
}

byId("locate").addEventListener("click", async () => {
  const button = byId("locate");
  const output = byId("locate-result");
  button.disabled = true;
  output.hidden = false;
  output.dataset.key = "locating";
  output.textContent = t("locating");
  try {
    const result = await chrome.runtime.sendMessage({ type: "locateFromTv" });
    const key = result?.error ? ({ no_frame: "locateNoFrame", not_map: "locateNotMap", lost: "locateLost" }[result.error]
      ?? "locateOffline") : "located";
    output.dataset.key = key;
    output.textContent = t(key) + (result?.error ? "" : ` (${result.x}, ${result.y})`);
  } catch {
    output.dataset.key = "locateOffline";
    output.textContent = t("locateOffline");
  } finally {
    button.disabled = false;
  }
});

async function open() {
  try {
    const [tab] = await chrome.tabs.query({ active: true, currentWindow: true });
    if (Number.isInteger(tab?.id) && mapURL.test(tab.url ?? "")) {
      await chrome.runtime.sendMessage({ type: "attachMap", tabId: tab.id });
    }
  } finally {
    await refresh();
  }
}
getLang().then((value) => setLang(value)).finally(open);
