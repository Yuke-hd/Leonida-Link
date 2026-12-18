// The TV guide passes its address as {"guide": "http://<ip>:<port>"} when it launches
// this app; remember it so a manual launch from the TV's app list still works.
const GUIDE_KEY = "guideUrl";

function guideFrom(params) {
  try {
    const value = (typeof params === "string" ? JSON.parse(params || "{}") : params || {}).guide;
    return typeof value === "string" && /^http:\/\/[\d.]+:\d{1,5}$/.test(value) ? value : null;
  } catch {
    return null;
  }
}

function useGuide(params) {
  const url = guideFrom(params);
  if (url) {
    guideUrl = url;
    localStorage.setItem(GUIDE_KEY, url);
  }
}

let guideUrl = guideFrom({ guide: localStorage.getItem(GUIDE_KEY) });
useGuide(window.webOSSystem ? window.webOSSystem.launchParams : window.PalmSystem && window.PalmSystem.launchParams);
document.addEventListener("webOSRelaunch", (event) => useGuide(event.detail));

const hint = document.getElementById("hint");
const arrow = document.getElementById("arrow");
const message = document.getElementById("message");
const marker = document.getElementById("marker");
const pinIcon = document.getElementById("pin-icon");
const markerIcon = document.getElementById("marker-icon");
let onlineAt;
let refreshMs = 550;

function showIcon(image, url) {
  if (!url) {
    image.hidden = true;
    return;
  }
  const source = url.startsWith("/") ? guideUrl + url : url;
  if (image.getAttribute("src") !== source) image.src = source;
  image.hidden = false;
}

function applySettings(settings) {
  const value = (name, fallback) => (Number.isFinite(settings[name]) ? settings[name] : fallback);
  document.documentElement.style.setProperty("--icon-scale", value("iconScale", 100) / 100);
  hint.style.setProperty("--hint-scale", value("hintScale", 100) / 100);
  hint.style.left = value("hintX", 500) / 10 + "%";
  hint.style.top = value("hintY", 70) / 10 + "%";
  return [value("markerDx", 0) / 10, value("markerDy", 0) / 10];
}

function render(state) {
  const [dx, dy] = applySettings(state.settings || {});
  if (state.settings && Number.isFinite(state.settings.refreshMs)) refreshMs = state.settings.refreshMs;
  const pin = state.active ? state.pin : null;
  showIcon(pinIcon, pin && pin.icon);
  showIcon(markerIcon, pin && pin.icon);
  marker.classList.toggle("has-icon", Boolean(pin && pin.icon));
  const guidance = state.guidance;
  const point = guidance && guidance.point;
  marker.hidden = !state.active || !point;
  if (!marker.hidden) {
    marker.style.left = (point[0] * 100 + dx) + "%";
    marker.style.top = (point[1] * 100 + dy) + "%";
  }

  if (onlineAt === undefined) onlineAt = Date.now();
  const opening = Date.now() - onlineAt < 4000;
  hint.hidden = !state.active && !opening;
  arrow.textContent = guidance ? guidance.arrow : "";
  message.textContent = state.active
    ? (pin && pin.name ? pin.name + " · " : "") + state.status
    : state.idleText || "GTA map overlay connected";
}

async function refresh() {
  const controller = new AbortController();
  const timeout = setTimeout(() => controller.abort(), 2000);
  try {
    if (!guideUrl) throw new Error("no guide address yet");
    const response = await fetch(guideUrl + "/overlay.json", {
      cache: "no-store",
      signal: controller.signal,
    });
    if (!response.ok) throw new Error();
    render(await response.json());
  } catch {
    marker.hidden = true;
    hint.hidden = true;
  } finally {
    clearTimeout(timeout);
    setTimeout(refresh, refreshMs);
  }
}

window.addEventListener("keydown", (event) => {
  if (event.key === "Escape" || event.keyCode === 461) {
    event.preventDefault();
    window.close();
  }
});
refresh();
