importScripts("i18n.js");
const receiver = "http://127.0.0.1:8765/browser-location";
const tvGuide = "http://127.0.0.1:8766";
const mapPage = /^https:\/\/www\.gtabase\.com\/gta-6\/map\/?(?:[?#]|$)/;

async function badge(tabId, text, tip) {
  const title = await tr(tip);
  return Promise.all([
    chrome.action.setBadgeText({ tabId, text }),
    chrome.action.setTitle({ tabId, title }),
  ]);
}

async function attachMap(tab) {
  if (tab.id === undefined || !mapPage.test(tab.url ?? "")) return false;
  const { activeMapTab } = await chrome.storage.session.get("activeMapTab");
  await chrome.storage.session.set({ activeMapTab: tab.id });
  if (activeMapTab !== undefined && activeMapTab !== tab.id) {
    await badge(activeMapTab, "", "tipSync").catch(() => {});
  }
  try {
    await badge(tab.id, "ON", "tipSelected");
    await chrome.scripting.executeScript({ target: { tabId: tab.id }, files: ["sync.js"] });
    await chrome.scripting.executeScript({
      target: { tabId: tab.id }, world: "MAIN", func: installTelevisionTargetPicker,
    });
    return true;
  } catch {
    const selected = await chrome.storage.session.get("activeMapTab");
    if (selected.activeMapTab === tab.id) await chrome.storage.session.remove("activeMapTab");
    await badge(tab.id, "!", "tipAttachFail");
    return false;
  }
}

chrome.storage.onChanged.addListener((changes, area) => {
  if (area === "local" && changes.lang) tr("actionTitle").then((title) => chrome.action.setTitle({ title }));
});

// A reload or navigation drops the injected scripts; attach the picked map tab again once it has loaded.
chrome.tabs.onUpdated.addListener(async (tabId, info, tab) => {
  if (info.status !== "complete" || !mapPage.test(tab.url ?? "")) return;
  const { activeMapTab } = await chrome.storage.session.get("activeMapTab");
  if (activeMapTab === tabId) attachMap(tab).catch(() => {});
});

chrome.commands.onCommand.addListener((command) => {
  if (command === "locate-from-tv") locateFromTv().catch(() => {});
});

chrome.runtime.onMessage.addListener((message, sender, reply) => {
  if (message?.type === "locateFromTv" && sender.url === chrome.runtime.getURL("status.html")) {
    locateFromTv().then(reply, () => reply({ error: "offline" }));
    return true;
  }
  if (message?.type === "attachMap" && sender.url === chrome.runtime.getURL("status.html") &&
      Number.isInteger(message.tabId)) {
    chrome.tabs.get(message.tabId).then(attachMap).then(reply, () => reply(false));
    return true;
  }
  if (sender.frameId !== 0 ||
      !mapPage.test(sender.url ?? "") || sender.tab?.id === undefined) return false;
  if (message?.type === "locateLabel") {
    Promise.all([tr("locateButton"), tr("locate")]).then(([text, title]) => reply({ text, title }), () => reply(null));
    return true;
  }
  if (message?.type === "locateFromTv") {
    // The button's own tab becomes the picked map tab, so the result lands where it was clicked.
    attachMap(sender.tab).then(locateFromTv).then(async (result) => {
      const key = result.error
        ? ({ no_frame: "locateNoFrame", not_map: "locateNotMap", lost: "locateLost" }[result.error] ?? "locateOffline")
        : "located";
      reply({ ...result, text: (await tr(key)) + (result.error ? "" : ` (${result.x}, ${result.y})`) });
    }, async () => reply({ error: "offline", text: await tr("locateOffline") }));
    return true;
  }
  if (message?.type === "televisionTarget") {
    sendTelevisionTarget(sender.tab.id, message.target).then(reply, () => reply({ status: "offline" }));
    return true;
  }
  if (message?.type === "televisionClear") {
    clearTelevisionTarget(sender.tab.id).then(reply, () => reply({ status: "offline" }));
    return true;
  }
  if (message?.type !== "nextLocation") return false;
  nextLocation(sender.tab.id, message.after).then(reply, () => reply({ status: "offline" }));
  return true;
});

function installTelevisionTargetPicker() {
  if (window.gtaTelevisionTargetPicker) return;
  window.gtaTelevisionTargetPicker = true;
  const sendTarget = (world, pin) => {
    const target = { x: Math.round(world.x), y: Math.round(world.y) };
    if (!Number.isSafeInteger(target.x) || !Number.isSafeInteger(target.y)) return;
    if (pin?.name) target.name = pin.name;
    if (pin?.icon) target.icon = pin.icon;
    document.dispatchEvent(new CustomEvent("gta-tv-target", { detail: JSON.stringify(target) }));
  };
  // 点选 GTABase 自带的 pin（弹出详情卡）时，直接以它的游戏坐标作为导航目标。
  const bindPins = () => {
    const gtab = window.GTAB;
    if (!gtab?.map?.on) return false;
    let openPopup = null;
    gtab.map.on("popupopen", (event) => {
      openPopup = event.popup;
      const card = event.popup.getElement?.()?.querySelector(".gtab-popup");
      if (!card) return;
      sendTarget(gtab.latLngToWorld(event.popup.getLatLng()), {
        name: card.querySelector(".gtab-popup-title")?.textContent.trim().slice(0, 80),
        icon: card.querySelector("img.gtab-icon-img")?.src,
      });
    });
    // 关掉标记弹窗就停止电视引导。Leaflet 切换弹窗时会先关旧的再开新的，所以等一拍再看有没有新弹窗。
    // 不用看 DOM：弹窗的元素要淡出后才移除，关掉后很长一段时间里还在页面上。
    gtab.map.on("popupclose", (event) => {
      if (openPopup === event.popup) openPopup = null;
      setTimeout(() => {
        if (!openPopup) {
          document.dispatchEvent(new CustomEvent("gta-tv-clear"));
        }
      }, 0);
    });
    return true;
  };
  if (!bindPins()) {
    let tries = 0;
    const timer = setInterval(() => {
      if (bindPins() || ++tries >= 40) clearInterval(timer);
    }, 500);
  }
  document.addEventListener("click", (event) => {
    const gtab = window.GTAB;
    if (!event.shiftKey || event.button !== 0 || !gtab?.map?.getContainer().contains(event.target)) return;
    const world = gtab.latLngToWorld(gtab.map.mouseEventToLatLng(event));
    event.preventDefault();
    event.stopImmediatePropagation();
    sendTarget(world);
  }, true);
}

const pinIcon = /^https:\/\/www\.gtabase\.com\/images\/gta-6\/maps\/gtab-map\/icons\/[\w.-]+\.(?:webp|png|svg)(?:\?v=\w+)?$/;

function pinDetails(target) {
  const details = {};
  if (typeof target.name === "string" && target.name) details.name = target.name.slice(0, 80);
  if (typeof target.icon === "string" && pinIcon.test(target.icon)) details.icon = target.icon;
  return details;
}

async function sendTelevisionTarget(tabId, target) {
  const { activeMapTab } = await chrome.storage.session.get("activeMapTab");
  if (activeMapTab !== tabId || !Number.isInteger(target?.x) || !Number.isInteger(target?.y)) {
    return { status: "inactive" };
  }
  try {
    const response = await fetch(tvGuide + "/target", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ x: target.x, y: target.y, ...pinDetails(target) }),
      signal: AbortSignal.timeout(4000),
    });
    if (!response.ok) throw new Error("TV guide");
    await badge(tabId, "TV", "tipSent");
    return { status: "ready" };
  } catch {
    await badge(tabId, "!", "tipCheckGuide");
    return { status: "offline" };
  }
}

// 标记弹窗关闭时停止电视引导：POST null 会清掉目标和标记。
async function clearTelevisionTarget(tabId) {
  const { activeMapTab } = await chrome.storage.session.get("activeMapTab");
  if (activeMapTab !== tabId) return { status: "inactive" };
  try {
    const response = await fetch(tvGuide + "/target", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: "null",
      signal: AbortSignal.timeout(4000),
    });
    if (!response.ok) throw new Error("TV guide");
    return { status: "ready" };
  } catch {
    return { status: "offline" };
  }
}

async function nextLocation(tabId, after) {
  const selected = async () => (await chrome.storage.session.get("activeMapTab")).activeMapTab === tabId;
  if (!await selected()) {
    await badge(tabId, "", "tipSync");
    return { status: "inactive" };
  }
  await chrome.storage.session.set({ mapContact: { tabId, at: Date.now() } });

  const endpoint = new URL(receiver);
  if (typeof after === "string" && /^[a-f0-9]{16}-\d+$/.test(after)) {
    endpoint.searchParams.set("after", after);
  }
  try {
    const response = await fetch(endpoint, { cache: "no-store", signal: AbortSignal.timeout(16000) });
    if (!response.ok) throw new Error("receiver");
    const state = await response.json();
    if (!await selected()) return { status: "inactive" };
    await badge(tabId, "ON", "tipConnected");
    return { status: "ready", revision: state.revision, spot: state.spot };
  } catch {
    if (!await selected()) return { status: "inactive" };
    await badge(tabId, "!", "tipReuseTab");
    return { status: "offline" };
  }
}

const spotLink = /^https:\/\/www\.gtabase\.com\/gta-6\/map\/#spot=-?\d{1,6},-?\d{1,6}$/;

// Ask the TV guide where the game map cursor is, then move the picked GTABase tab there
// (or open a new map tab when none is picked).
async function locateFromTv() {
  let result;
  try {
    const response = await fetch(tvGuide + "/locate", { cache: "no-store", signal: AbortSignal.timeout(8000) });
    result = await response.json();
  } catch {
    return { error: "offline" };
  }
  if (result.error || !spotLink.test(result.url ?? "")) return { error: result.error ?? "lost" };
  const { activeMapTab } = await chrome.storage.session.get("activeMapTab");
  const tab = activeMapTab === undefined ? null : await chrome.tabs.get(activeMapTab).catch(() => null);
  if (tab && mapPage.test(tab.url ?? "")) {
    const hash = new URL(result.url).hash;
    await chrome.scripting.executeScript({
      target: { tabId: tab.id },
      func: (spot) => {
        if (location.hash === spot) {
          window.dispatchEvent(new HashChangeEvent("hashchange", { oldURL: location.href, newURL: location.href }));
        } else {
          location.hash = spot;
        }
      },
      args: [hash],
    });
    await chrome.tabs.update(tab.id, { active: true });
    await chrome.windows.update(tab.windowId, { focused: true });
  } else {
    const created = await chrome.tabs.create({ url: result.url });
    chrome.tabs.onUpdated.addListener(function attachWhenLoaded(tabId, info, updated) {
      if (tabId !== created.id || info.status !== "complete") return;
      chrome.tabs.onUpdated.removeListener(attachWhenLoaded);
      attachMap(updated).catch(() => {});
    });
  }
  return { x: result.x, y: result.y };
}
