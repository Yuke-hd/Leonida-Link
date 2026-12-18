// A floating "locate" button on the GTABase map: shows the spot under the game's map cursor (from the TV picture).
if (!document.getElementById("leonida-locate")) {
  const host = document.createElement("div");
  host.id = "leonida-locate";
  host.style.cssText = "position:fixed;right:16px;bottom:24px;z-index:2147483647;";
  const shadow = host.attachShadow({ mode: "closed" });
  shadow.innerHTML = `<style>
    :host { all: initial; }
    div { display: flex; flex-direction: column; align-items: flex-end; gap: 8px; font: 14px/1.4 system-ui, sans-serif; }
    button { touch-action: none; user-select: none; border: 0; border-radius: 999px; padding: 10px 18px; cursor: pointer; font: inherit; font-weight: 750;
      color: #1a0716; background: linear-gradient(100deg, #ff3d8b, #ff8a3d 55%, #ffd166);
      box-shadow: 0 6px 20px rgba(255, 61, 139, .45); }
    button:hover { filter: brightness(1.08); }
    button:disabled { opacity: .6; cursor: default; }
    button.dragging { cursor: grabbing; }
    button:focus-visible { outline: 2px solid #3ee8d8; outline-offset: 3px; }
    p { margin: 0; max-width: 260px; padding: 8px 12px; border-radius: 10px; color: #fbeefa;
      background: rgba(18, 9, 31, .92); border: 1px solid #3e2557; }
    p:empty { display: none; }
  </style><div><p role="status"></p><button type="button">📍</button></div>`;
  const button = shadow.querySelector("button");
  const output = shadow.querySelector("p");
  let hideTimer;
  const say = (text, keep = false) => {
    clearTimeout(hideTimer);
    output.textContent = text ?? "";
    if (!keep) hideTimer = setTimeout(() => { output.textContent = ""; }, 5000);
  };
  chrome.runtime.sendMessage({ type: "locateLabel" }).then((label) => {
    if (label) { button.textContent = `📍 ${label.text}`; button.title = label.title; }
  }).catch(() => {});
  // Drag the button anywhere; the spot (distance from the bottom-right corner) is remembered.
  const place = (right, bottom) => {
    const box = host.getBoundingClientRect();
    right = Math.min(Math.max(0, right), Math.max(0, innerWidth - box.width));
    bottom = Math.min(Math.max(0, bottom), Math.max(0, innerHeight - box.height));
    host.style.right = `${right}px`;
    host.style.bottom = `${bottom}px`;
    return { right, bottom };
  };
  chrome.storage.local.get("locateButtonSpot").then(({ locateButtonSpot: spot }) => {
    if (Number.isFinite(spot?.right) && Number.isFinite(spot?.bottom)) place(spot.right, spot.bottom);
  }).catch(() => {});
  addEventListener("resize", () => place(parseFloat(host.style.right), parseFloat(host.style.bottom)));
  let drag = null;
  let dragged = false;
  button.addEventListener("pointerdown", (event) => {
    if (event.button !== 0) return;
    drag = { x: event.clientX, y: event.clientY, right: parseFloat(host.style.right), bottom: parseFloat(host.style.bottom) };
    dragged = false;
    button.setPointerCapture(event.pointerId);
  });
  button.addEventListener("pointermove", (event) => {
    if (!drag) return;
    const dx = event.clientX - drag.x, dy = event.clientY - drag.y;
    if (!dragged && Math.hypot(dx, dy) < 5) return;
    dragged = true;
    button.classList.add("dragging");
    place(drag.right - dx, drag.bottom - dy);
  });
  const endDrag = () => {
    if (!drag) return;
    drag = null;
    button.classList.remove("dragging");
    if (dragged) {
      chrome.storage.local.set({ locateButtonSpot: place(parseFloat(host.style.right), parseFloat(host.style.bottom)) })
        .catch(() => {});
    }
  };
  button.addEventListener("pointerup", endDrag);
  button.addEventListener("pointercancel", endDrag);

  button.addEventListener("click", async () => {
    if (dragged) { dragged = false; return; }   // the end of a drag is not a click
    button.disabled = true;
    try {
      const pending = chrome.runtime.sendMessage({ type: "locateFromTv" });
      const busy = setTimeout(() => say("…", true), 300);
      const result = await pending;
      clearTimeout(busy);
      say(result?.text);
    } catch {
      say("Leonida Link ⚠︎");
    } finally {
      button.disabled = false;
    }
  });
  document.documentElement.append(host);
}
