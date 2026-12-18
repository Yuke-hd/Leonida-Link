void (async () => {
  if (globalThis.gtaMapSyncRunning) return;
  globalThis.gtaMapSyncRunning = true;
  let revision;
  try {
    while (true) {
      const state = await chrome.runtime.sendMessage({ type: "nextLocation", after: revision });
      if (!state || state.status === "inactive") break;
      if (state.status === "offline") {
        await new Promise((resolve) => setTimeout(resolve, 2000));
        continue;
      }
      if (state.revision === revision) continue;
      revision = state.revision;
      const spot = /^https:\/\/www\.gtabase\.com\/gta-6\/map\/(#spot=-?\d{1,6},-?\d{1,6})$/
        .exec(state.spot ?? "")?.[1];
      if (spot === location.hash) {
        window.dispatchEvent(new HashChangeEvent("hashchange", { oldURL: location.href, newURL: location.href }));
      } else if (spot) {
        location.hash = spot;
      }
    }
  } catch {
    // Navigation or extension reload invalidated the content script.
  } finally {
    globalThis.gtaMapSyncRunning = false;
  }
})();

if (!globalThis.gtaTelevisionTargetRelay) {
  globalThis.gtaTelevisionTargetRelay = true;
  document.addEventListener("gta-tv-target", async (event) => {
    try {
      const target = JSON.parse(event.detail);
      await chrome.runtime.sendMessage({ type: "televisionTarget", target });
    } catch {
      // The document or extension may have reloaded.
    }
  });
  document.addEventListener("gta-tv-clear", async () => {
    try {
      await chrome.runtime.sendMessage({ type: "televisionClear" });
    } catch {
      // The document or extension may have reloaded.
    }
  });
}
