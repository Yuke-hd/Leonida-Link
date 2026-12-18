// Shared by the popup and the service worker. The language is the same setting as the TV guide page.
const MESSAGES = {
  zh: {
    title: "Leonida Link", status: "连接状态", language: "语言 / Language",
    mapTab: "GTABase 地图页", receiver: "iPhone 连接", guide: "电视引导", capture: "电视画面",
    overlay: "电视上的提示", checking: "检查中",
    phoneLink: "iPhone 配对页 ↗", tvLink: "电视引导设置 ↗",
    unbound: "还没选定", bound: "已选定", waitMap: "等待地图页回应",
    running: "正在运行", disconnected: "没有连接", cannotCheck: "暂时看不到",
    hasFrame: "收到画面", frameLost: "画面断了", waitFrame: "等待画面",
    tvReading: "正在显示", waitGuideUpdate: "等电视引导程序更新",
    tvStopped: "电视那边停了", waitOverlay: "等电视打开提示", connected: "已连接", online: "在线",
    tipSync: "点一下，让当前地图页跟着游戏位置走", tipSelected: "已选定当前这个 GTABase 地图页",
    tipAttachFail: "连不上这个地图页，刷新一下再试", tipSent: "目标已发到电视",
    tipCheckGuide: "请看看电脑上的电视引导程序有没有在运行", tipConnected: "这个地图页已经和电脑连上了",
    tipReuseTab: "请重新启动电脑上的接收程序，不要加 --new-tab 或 --no-browser",
    actionTitle: "Leonida Link · 连接状态",
    locate: "在 GTABase 上定位游戏内位置", locateButton: "定位", locating: "正在识别电视画面…", located: "已在地图页定位",
    locateNoFrame: "还没收到电视画面，请确认 PicCap 正在发送", locateNotMap: "请先在游戏里打开 2D 地图",
    locateLost: "没能认出位置。把地图适当缩小，让光标周围有更多道路或海岸线再试",
    locateOffline: "请看看电脑上的电视引导程序有没有在运行",
  },
  en: {
    title: "Leonida Link", status: "Connection status", language: "Language / 语言",
    mapTab: "GTABase map page", receiver: "iPhone", guide: "TV guide", capture: "TV picture",
    overlay: "On-screen hints", checking: "Checking",
    phoneLink: "iPhone pairing page ↗", tvLink: "TV guide settings ↗",
    unbound: "Not picked yet", bound: "Picked", waitMap: "Waiting for the map page",
    running: "Running", disconnected: "Not connected", cannotCheck: "Can't see yet",
    hasFrame: "Picture coming in", frameLost: "Picture lost", waitFrame: "Waiting for picture",
    tvReading: "Showing", waitGuideUpdate: "Waiting for the TV guide app to update",
    tvStopped: "TV stopped showing", waitOverlay: "Waiting for the TV to open hints", connected: "Connected", online: "Online",
    tipSync: "Click to make this map page follow your in-game spot", tipSelected: "This GTABase map page is picked",
    tipAttachFail: "Can't reach this map page. Refresh it and try again.", tipSent: "Target sent to your TV",
    tipCheckGuide: "Check that the TV guide app is running on your computer", tipConnected: "This map page is connected to your computer",
    tipReuseTab: "Restart the receiver on your computer without --new-tab or --no-browser",
    actionTitle: "Leonida Link · Connection status",
    locate: "Show my in-game spot on GTABase", locateButton: "Locate", locating: "Reading the TV picture…", located: "Shown on the map page",
    locateNoFrame: "No TV picture yet. Check that PicCap is sending.", locateNotMap: "Open the 2D map in the game first",
    locateLost: "Couldn't find the spot. Zoom the map out so roads or coastline surround the cursor, then try again.",
    locateOffline: "Check that the TV guide app is running on your computer",
  },
};

async function getLang() {
  const { lang } = await chrome.storage.local.get("lang");
  return lang in MESSAGES ? lang : "zh";
}

async function tr(key) {
  return MESSAGES[await getLang()][key];
}
