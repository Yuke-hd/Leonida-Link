const byId = (id) => document.getElementById(id);

const I18N = {
  zh: {
    title: "Leonida Link 电视引导",
    intro: "在电脑上的 GTABase 地图里选一个地点，电视上就会提示你在游戏里往哪儿走。选地点有两种方法：在地图上按住 Shift 再点一下目标；或者把 GTABase 的位置分享链接粘贴到下面。",
    spotLabel: "GTABase 位置分享链接", send: "发送到电视", stop: "停止引导", connecting: "连接中…",
    overlayH: "电视上的提示",
    overlayNote: "调整电视画面上的目标图标和方向提示条。改动会马上出现在电视上，并自动保存。还没选目标时，点<b>预览</b>可以先看看效果。游戏停在地图界面时，电视上才会出现这些提示。",
    preview: "预览", previewEnd: "结束预览", reset: "全部恢复默认",
    recH: "地图识别",
    recNote1: "程序会盯着电视画面，认出你正在看地图的哪一块，再算出目标在哪儿。一般保持默认就好；如果经常认不出来或者认错，再来调这里。",
    language: "语言 / Language",
    iconScale: "目标图标大小", hintScale: "提示条大小", hintX: "提示条位置（左右）", hintY: "提示条位置（上下）",
    markerDx: "图标对齐（左右）", markerDy: "图标对齐（上下）", minMatches: "识别严格程度",
    mode: "反应速度", modeNormal: "标准", modeFast: "流畅（电脑更忙）",
    help: {
      iconScale: "电视上圈出目标的那个图标有多大。",
      hintScale: "写着“往左上走”这类文字的提示条有多大。",
      hintX: "把提示条往左或往右挪，免得挡住游戏里的字。",
      hintY: "把提示条往上或往下挪。",
      markerDx: "图标和真实位置差一点时，用它往左或往右对准。",
      markerDy: "图标和真实位置差一点时，用它往上或往下对准。",
      minMatches: "数字越小越容易认出地图（比如大片区域还被迷雾挡着时），但偶尔会认错；数字越大越不会认错，但更常“找不到位置”。推荐 9。",
      mode: "“流畅”让提示跟得更紧，移动光标时几乎没有延迟，但电脑会更费力、风扇可能会转。",
    },
    defaultBtn: "默认", restoreTitle: "恢复默认", nudge: "微调", restartNeeded: "需重启程序",
    staleWarn: "电脑上的电视引导程序是旧版本，有几项设置暂时不能用。请重新启动它，然后刷新这个页面。",
    saveFail: "设置没能保存，请稍后再试。", loadFail: "没能读取设置，请确认电脑上的电视引导程序在运行。", previewFail: "预览没能打开。", resetFail: "没能恢复默认设置。",
    targetSaveFail: "目标没能发出去，请确认电脑上的电视引导程序在运行。", badLink: "请粘贴 GTABase 地图里的位置分享链接。", stopFail: "没能停止引导。",
    target: "目标", overlayMode: "电视画面提示",
    capture: "电视画面", captureWait: "等待电视画面", inliers: (n) => `最近一次对上了 ${n} 处地图细节`, noInliers: "最近没能认出地图",
    fps: (n) => `每秒识别 ${n} 次`, offline: "电视引导程序没有运行",
    locate: "在 GTABase 上定位游戏内位置", locateNoFrame: "还没收到电视画面，请确认 PicCap 正在发送。",
    locateNotMap: "请先在游戏里打开 2D 地图。", locateLost: "没能认出位置。把地图适当缩小，让光标周围有更多道路或海岸线再试。",
    locateFail: "没能定位，请确认电脑上的电视引导程序在运行。",
  },
  en: {
    title: "Leonida Link TV Guide",
    intro: "Pick a spot on the GTABase map on your computer, and your TV will show which way to go in the game. Hold Shift and click a target on the map, or paste a GTABase location share link below.",
    spotLabel: "GTABase location share link", send: "Send to TV", stop: "Stop guiding", connecting: "Connecting…",
    overlayH: "On-screen hints",
    overlayNote: "Adjust the target icon and direction bar shown on your TV. Changes show up on the TV right away and are saved automatically. Click <b>Preview</b> to try it out before picking a target. Hints only appear while the game is on the map screen.",
    preview: "Preview", previewEnd: "End preview", reset: "Reset all",
    recH: "Map recognition",
    recNote1: "The app watches your TV picture, works out which part of the map you're looking at, and then where the target is. The defaults work for most people; only change these if it often can't find the map or gets it wrong.",
    language: "Language / 语言",
    iconScale: "Target icon size", hintScale: "Hint bar size", hintX: "Hint bar position (left/right)", hintY: "Hint bar position (up/down)",
    markerDx: "Icon alignment (left/right)", markerDy: "Icon alignment (up/down)", minMatches: "How strict",
    mode: "Responsiveness", modeNormal: "Standard", modeFast: "Smooth (works your computer harder)",
    help: {
      iconScale: "How big the icon that marks the target on your TV is.",
      hintScale: "How big the bar that says things like “go up-left” is.",
      hintX: "Move the hint bar left or right so it doesn't cover in-game text.",
      hintY: "Move the hint bar up or down.",
      markerDx: "If the icon is slightly off from the real spot, nudge it left or right.",
      markerDy: "If the icon is slightly off from the real spot, nudge it up or down.",
      minMatches: "Lower finds the map more easily (for example when much of it is still covered by fog) but is sometimes wrong; higher is rarely wrong but more often can't find the spot. 9 is recommended.",
      mode: "“Smooth” keeps the hints closely in step as you move the cursor, but your computer works harder and its fans may spin up.",
    },
    defaultBtn: "Default", restoreTitle: "Restore default", nudge: "Fine-tune", restartNeeded: "Restart app",
    staleWarn: "The TV guide app on your computer is out of date, so a few settings aren't available. Restart it, then refresh this page.",
    saveFail: "Couldn't save settings. Please try again.", loadFail: "Couldn't load settings. Make sure the TV guide app is running on your computer.", previewFail: "Couldn't open the preview.", resetFail: "Couldn't restore the defaults.",
    targetSaveFail: "Couldn't send the target. Make sure the TV guide app is running on your computer.", badLink: "Paste a location share link from the GTABase map.", stopFail: "Couldn't stop guiding.",
    target: "Target", overlayMode: "TV on-screen hints",
    capture: "TV picture", captureWait: "Waiting for the TV picture", inliers: (n) => `Last check matched ${n} map details`, noInliers: "Couldn't recognize the map recently",
    fps: (n) => `${n} checks per second`, offline: "The TV guide app isn't running",
    locate: "Show my in-game spot on GTABase", locateNoFrame: "No TV picture yet. Check that PicCap is sending.",
    locateNotMap: "Open the 2D map in the game first.", locateLost: "Couldn't find the spot. Zoom the map out so roads or coastline surround the cursor, then try again.",
    locateFail: "Couldn't locate. Make sure the TV guide app is running on your computer.",
  },
};
let lang = localStorage.getItem("lang") in I18N ? localStorage.getItem("lang") : "zh";
const t = (key, ...args) => {
  const value = I18N[lang][key];
  return typeof value === "function" ? value(...args) : value;
};

function applyStaticText() {
  document.documentElement.lang = lang === "zh" ? "zh-Hans" : "en";
  document.title = t("title");
  for (const el of document.querySelectorAll("[data-i18n]")) el.textContent = t(el.dataset.i18n);
  for (const el of document.querySelectorAll("[data-i18n-html]")) el.innerHTML = t(el.dataset.i18nHtml);
  byId("lang").value = lang;
}

async function setTarget(target) {
  const response = await fetch("/target", {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify(target),
  });
  if (!response.ok) throw new Error("save");
  byId("error").textContent = "";
}

byId("target").addEventListener("submit", async (event) => {
  event.preventDefault();
  const match = /^https:\/\/www\.gtabase\.com\/gta-6\/map\/?#spot=(-?\d{1,6}),(-?\d{1,6})$/
    .exec(byId("spot").value.trim());
  if (!match) {
    byId("error").textContent = t("badLink");
    return;
  }
  try {
    await setTarget({ x: Number(match[1]), y: Number(match[2]) });
  } catch {
    byId("error").textContent = t("targetSaveFail");
  }
});

byId("stop").addEventListener("click", async () => {
  try {
    await setTarget(null);
  } catch {
    byId("error").textContent = t("stopFail");
  }
});

byId("locate").addEventListener("click", async () => {
  // Open the tab first: a window opened after an await is treated as a pop-up and blocked.
  const tab = window.open("about:blank", "gtabase-map");
  try {
    const response = await fetch("/locate", { cache: "no-store" });
    const result = await response.json();
    if (result.error || !/^https:\/\/www\.gtabase\.com\/gta-6\/map\/#spot=-?\d{1,6},-?\d{1,6}$/.test(result.url ?? "")) {
      throw new Error({ no_frame: "locateNoFrame", not_map: "locateNotMap", lost: "locateLost" }[result.error] ?? "locateFail");
    }
    byId("error").textContent = "";
    if (tab) tab.location.href = result.url; else window.open(result.url, "gtabase-map");
  } catch (error) {
    tab?.close();
    byId("error").textContent = t(I18N[lang][error.message] ? error.message : "locateFail");
  }
});

const FIELDS = [
  { key: "iconScale", label: "iconScale", min: 50, max: 250, format: (v) => `${v}%` },
  { key: "hintScale", label: "hintScale", min: 50, max: 250, format: (v) => `${v}%` },
  { key: "hintX", label: "hintX", min: 0, max: 1000, format: (v) => `${(v / 10).toFixed(1)}%` },
  { key: "hintY", label: "hintY", min: 0, max: 1000, format: (v) => `${(v / 10).toFixed(1)}%` },
  { key: "markerDx", label: "markerDx", min: -50, max: 50, format: (v) => `${(v / 10).toFixed(1)}%` },
  { key: "markerDy", label: "markerDy", min: -50, max: 50, format: (v) => `${(v / 10).toFixed(1)}%` },
  { key: "minMatches", label: "minMatches", min: 8, max: 16, format: (v) => `${v}`, root: "recognition" },
];
const SELECTS = [
  { key: "mode", label: "mode", root: "recognition", options: [["normal", "modeNormal"], ["fast", "modeFast"]] },
];
const controls = {};
let pending = {};
let saveTimer;
let previewOn = false;

async function postJSON(path, body) {
  const response = await fetch(path, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify(body),
  });
  if (!response.ok) throw new Error(path);
}

function save(key, value) {
  pending[key] = value;
  clearTimeout(saveTimer);
  saveTimer = setTimeout(async () => {
    const batch = pending;
    pending = {};
    try {
      await postJSON("/settings", batch);
      byId("settings-error").textContent = "";
    } catch {
      byId("settings-error").textContent = t("saveFail");
    }
  }, 120);
}

function defaultButton(onClick) {
  const button = Object.assign(document.createElement("button"), {
    type: "button", textContent: t("defaultBtn"), title: t("restoreTitle"), className: "default",
  });
  button.addEventListener("click", onClick);
  return button;
}

function updateDefaultButtons() {
  if (!controls.defaults) return;
  for (const field of FIELDS) {
    const control = controls[field.key];
    control.restore.disabled = control.stale || Number(control.input.value) === controls.defaults[field.key];
  }
  for (const item of SELECTS) {
    const control = controls[item.key];
    control.restore.disabled = control.stale || control.select.value === controls.defaults[item.key];
  }
}

function showSettings(settings, defaults) {
  let stale = false;
  for (const field of FIELDS) {
    const control = controls[field.key];
    // 电脑上的 tv_guide.py 还没重启时，服务端不认识较新的设置项。
    control.stale = !Number.isFinite(settings[field.key]) || !Number.isFinite(defaults[field.key]);
    stale ||= control.stale;
    control.row.querySelectorAll("input, button").forEach((element) => { element.disabled = control.stale; });
    if (control.stale) {
      control.output.textContent = t("restartNeeded");
    } else {
      control.input.value = settings[field.key];
      control.output.textContent = field.format(settings[field.key]);
    }
  }
  for (const item of SELECTS) {
    const control = controls[item.key];
    control.stale = typeof settings[item.key] !== "string";
    stale ||= control.stale;
    control.select.disabled = control.stale;
    if (!control.stale) control.select.value = settings[item.key];
  }
  byId("settings-error").textContent = stale ? t("staleWarn") : "";
  updateDefaultButtons();
}

function helpText(key) {
  return Object.assign(document.createElement("p"), { className: "note help", textContent: I18N[lang].help[key] });
}

function buildSettings() {
  for (const id of ["settings", "recognition"]) byId(id).replaceChildren();
  for (const item of SELECTS) {
    const row = document.createElement("div");
    row.className = "row";
    row.style.gridTemplateColumns = "9em 1fr auto";
    const label = document.createElement("span");
    label.textContent = t(item.label);
    const select = document.createElement("select");
    for (const [value, text] of item.options) select.add(new Option(t(text) ?? text, value));
    const restore = defaultButton(() => {
      select.value = controls.defaults[item.key];
      save(item.key, select.value);
      updateDefaultButtons();
    });
    select.addEventListener("change", () => {
      save(item.key, select.value);
      updateDefaultButtons();
    });
    row.append(label, select, restore);
    byId(item.root).append(row, helpText(item.key));
    controls[item.key] = { select, restore, stale: false };
  }
  for (const field of FIELDS) {
    const row = document.createElement("div");
    row.className = "row";
    const label = document.createElement("span");
    label.textContent = t(field.label);
    const input = document.createElement("input");
    Object.assign(input, { type: "range", min: field.min, max: field.max, step: 1 });
    const output = document.createElement("output");
    const change = (value) => {
      if (!Number.isFinite(value)) return;
      value = Math.min(field.max, Math.max(field.min, value));
      input.value = value;
      output.textContent = field.format(value);
      save(field.key, value);
      updateDefaultButtons();
    };
    input.addEventListener("input", () => change(Number(input.value)));
    const down = Object.assign(document.createElement("button"), { type: "button", textContent: "−", title: t("nudge") });
    const up = Object.assign(document.createElement("button"), { type: "button", textContent: "+", title: t("nudge") });
    down.addEventListener("click", () => change(Number(input.value) - 1));
    up.addEventListener("click", () => change(Number(input.value) + 1));
    const restore = defaultButton(() => change(controls.defaults[field.key]));
    row.append(label, input, output, down, up, restore);
    controls[field.key] = { input, output, restore, row, stale: false };
    byId(field.root ?? "settings").append(row, helpText(field.key));
    }
}

async function loadSettings() {
  const response = await fetch("/settings", { cache: "no-store" });
  const data = await response.json();
  previewOn = data.preview;
  controls.defaults = data.defaults;
  if (data.settings.language in I18N && data.settings.language !== lang && !langPending) {
    lang = data.settings.language;
    localStorage.setItem("lang", lang);
    rerender();
  }
  byId("lang").value = lang;
  byId("preview").textContent = previewOn ? t("previewEnd") : t("preview");
  showSettings(data.settings, data.defaults);
}

byId("preview").addEventListener("click", async () => {
  try {
    await postJSON("/preview", { on: !previewOn });
    previewOn = !previewOn;
    byId("preview").textContent = previewOn ? t("previewEnd") : t("preview");
  } catch {
    byId("settings-error").textContent = t("previewFail");
  }
});

byId("reset").addEventListener("click", async () => {
  try {
    await postJSON("/settings", controls.defaults);
    await loadSettings();
  } catch {
    byId("settings-error").textContent = t("resetFail");
  }
});

let langPending = false;
let lastState = null;

function rerender() {
  applyStaticText();
  buildSettings();
  if (lastState) renderState(lastState);
}

byId("lang").addEventListener("change", () => {
  lang = byId("lang").value;
  localStorage.setItem("lang", lang);
  langPending = true;
  rerender();
  // 提示语言也跟着切换：服务端的叠层文字和状态都用这个设置。
  postJSON("/settings", { language: lang })
    .then(() => loadSettings())
    .catch(() => { byId("settings-error").textContent = t("saveFail"); })
    .finally(() => { langPending = false; });
  if (controls.defaults) loadSettings().catch(() => {});
});

applyStaticText();
buildSettings();
loadSettings().catch(() => { byId("settings-error").textContent = t("loadFail"); });

function renderState(state) {
  const name = state.pin?.name ? `${state.pin.name} ` : "";
  byId("status").textContent = state.target ? `${t("target")} ${name}${state.target.join(", ")} · ${state.status}` : state.status;
  const icon = byId("pin-icon");
  icon.hidden = !(state.target && state.pin?.icon);
  if (!icon.hidden && icon.getAttribute("src") !== state.pin.icon) icon.src = state.pin.icon;
  byId("connection").textContent = [
    t("overlayMode"),
    state.capture ? `${t("capture")} ${state.capture.join("×")}` : t("captureWait"),
    state.inliers != null ? t("inliers", state.inliers) : t("noInliers"),
    state.scanFps != null ? t("fps", state.scanFps) : "",
  ].filter(Boolean).join(" · ");
}

async function refresh() {
  try {
    const response = await fetch("/state", { cache: "no-store" });
    if (!response.ok) throw new Error();
    lastState = await response.json();
    renderState(lastState);
  } catch {
    byId("connection").textContent = t("offline");
  } finally {
    setTimeout(refresh, 1000);
  }
}
refresh();
