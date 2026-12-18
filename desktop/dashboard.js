let current;
let connectedBefore = false;
const byId = (id) => document.getElementById(id);

async function refresh() {
  try {
    const response = await fetch("/state", { cache: "no-store" });
    if (!response.ok) throw new Error("receiver offline");
    const state = await response.json();
    byId("connection").textContent = "接收器在线";
    byId("pair").value = state.pair;
    if (state.reuseTab) {
      byId("delivery").textContent = "在已打开的 GTABase 地图页点击「Leonida Link」扩展，即可在该页更新位置。";
    } else {
      byId("delivery").textContent = state.autoOpen ? "匹配成功后自动在浏览器打开。" : "匹配成功后可点击链接打开。";
    }
    if (connectedBefore === false) {
      byId("qr").src = "/pair.png";
      connectedBefore = true;
    }
    if (state.id === current) return;
    current = state.id;
    const matched = state.status === "matched";
    byId("preview").hidden = state.status === "idle";
    byId("map-link").hidden = !matched;
    byId("result").textContent = matched ? "已定位到游戏光标" :
      state.status === "no_match" ? "没能确定位置" : "等待地图照片";
    byId("detail").textContent = matched ? `游戏坐标 ${state.x}, ${state.y}` :
      state.message ?? "在 iPhone 上拍摄 2D 地图，并点一下游戏光标中心。";
    if (state.cursor) {
      byId("cursor").style.left = `${state.cursor[0] * 100}%`;
      byId("cursor").style.top = `${state.cursor[1] * 100}%`;
      byId("photo").src = `/photo/${state.id}`;
    } else {
      byId("photo").removeAttribute("src");
    }
    if (matched) byId("map-link").href = state.url;
  } catch {
    byId("connection").textContent = "接收器离线";
    byId("qr").removeAttribute("src");
    connectedBefore = false;
    current = undefined;
  } finally {
    setTimeout(refresh, 1000);
  }
}

byId("copy").addEventListener("click", async () => {
  await navigator.clipboard.writeText(byId("pair").value);
  byId("copy").textContent = "已复制";
  setTimeout(() => { byId("copy").textContent = "复制"; }, 1500);
});
refresh();
