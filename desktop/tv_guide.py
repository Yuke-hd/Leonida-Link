"""Match a C3's PicCap frames and show directions with the webOS transparent overlay."""
import argparse
import asyncio
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
import ipaddress
import json
import math
import os
from pathlib import Path
import re
import collections
import hashlib
import urllib.request
import threading
import time

from aiowebostv import WebOsClient
import cv2

import map_ui
from matcher import CACHE, EAST, NORTH, SOUTH, WEST, MapMatcher
from piccap import CaptureServer
from receiver import local_address

KEY_FILE = CACHE / "webos-tv-client.json"
ASSETS = Path(__file__).parent
DIRECTIONS = ("右", "右下", "下", "左下", "左", "左上", "上", "右上")
ARROWS = ("→", "↘", "↓", "↙", "←", "↖", "↑", "↗")
APP_ID = "io.github.yuke-hd.leonidalink"
OVERLAY_PORT = 8767   # the overlay app reads /overlay.json here; its address is passed at launch
TEXT = {
    "zh": dict(select="等待电脑选点", wait_frame="正在等待 PicCap 游戏画面", open_map="请打开游戏内的 2D 地图",
               lost="没能确定位置。请打开 2D 地图并适当缩小。", near="已接近目标，在游戏内设置目的地",
               move="往{}移动游戏光标", idle="Leonida Link 叠层已连接",
               preview="预览：调整位置和大小", directions=DIRECTIONS),
    "en": dict(select="Waiting for a target", wait_frame="Waiting for PicCap frames", open_map="Open the in-game 2D map",
               lost="Position not found. Open the 2D map and zoom out a little.",
               near="Close to the target. Set the waypoint in game.", move="Move the map cursor {}",
               idle="Leonida Link overlay connected", preview="Preview: adjust position and size",
               directions=("right", "down-right", "down", "down-left", "left", "up-left", "up", "up-right")),
}
# 位置类设置的单位是 0.1%（屏幕宽或高的千分之一），缩放类的单位是 1%。
# 高速模式：把送去识别的画面缩到 480 宽（一次约 115 毫秒，约为原来的一半），识别不再等固定间隔，
# 并且叠层每 100 毫秒取一次结果。320 宽实测会识别失败，所以不再缩小。
FAST_WIDTH = 480
FAST_SLEEP = 0.02
FAST_REFRESH = 100
NORMAL_SLEEP = 0.6
NORMAL_REFRESH = 550
DEFAULTS = dict(language="zh", mode="normal", iconScale=100, hintX=500, hintY=70, hintScale=100, markerDx=0, markerDy=0,
                minMatches=9)
RANGES = dict(iconScale=(50, 250), hintX=(0, 1000), hintY=(0, 1000), hintScale=(50, 250),
              markerDx=(-50, 50), markerDy=(-50, 50), minMatches=(8, 16))
ENUMS = dict(language=tuple(TEXT), mode=("normal", "fast"))
SETTINGS_FILE = CACHE / "overlay-settings.json"
PREVIEW_SECONDS = 120
PIN_ICON = re.compile(r"https://www\.gtabase\.com/images/gta-6/maps/gtab-map/icons/[\w.-]+\.(?:webp|png|svg)(?:\?v=\w+)?")
MAP_HOLD = 3      # 看不到地图界面超过这么多秒就关闭叠层
RELAUNCH = 5      # 叠层没有读取数据时，两次拉起之间的最短间隔
CLOSE_RETRY = 3   # 关闭叠层失败后，再次尝试的最短间隔


def clean_settings(data, base):
    """Merge a (possibly partial) settings dict onto `base`, rejecting anything out of range."""
    if not isinstance(data, dict):
        raise ValueError
    settings = dict(base)
    for key, value in data.items():
        if key in ENUMS:
            if value not in ENUMS[key]:
                raise ValueError
        elif key in RANGES:
            low, high = RANGES[key]
            if type(value) is not int or not low <= value <= high:
                raise ValueError
        else:
            raise ValueError
        settings[key] = value
    return settings


def load_settings():
    try:
        saved = json.loads(SETTINGS_FILE.read_text())
        # 旧版本保存过现在已经去掉的设置项（识别间隔、叠层刷新间隔），忽略它们，保留其余设置。
        return clean_settings({key: value for key, value in saved.items() if key in DEFAULTS}, DEFAULTS)
    except (OSError, ValueError):
        return dict(DEFAULTS)


class Guide:
    def __init__(self, matcher, overlay_url):
        self.matcher = matcher
        self.overlay_url = overlay_url
        self.frame = None
        self.target = None
        self.pin = None
        self.icons = {}
        self.settings = load_settings()
        self.state = ("select",)
        self.last_inliers = None
        self.scan_times = collections.deque(maxlen=12)
        self.preview_until = None
        self.overlay = None
        self.overlay_seen_at = None
        self.map_seen_at = -math.inf
        self.launched_at = None
        self.closed_at = -math.inf
        self.matching = threading.Lock()   # SIFT/FLANN objects are shared; one match at a time

    def overlay_boxes(self):
        """The overlay's own hint box and target icon can show up in the capture; keep them out of the match."""
        settings = self.settings
        scale = settings["hintScale"] / 100
        x, y = settings["hintX"] / 1000, settings["hintY"] / 1000
        boxes = [(x - 0.3 * scale, y - 0.01, x + 0.3 * scale, y + 0.16 * scale)]
        state = self.overlay
        point = state[1].get("point") if state is not None else None
        if point is not None:
            half = 0.05 * settings["iconScale"] / 100
            boxes.append((point[0] - half, point[1] - 1.5 * half, point[0] + half, point[1] + 1.5 * half))
        return tuple(boxes)

    def tr(self, key, arg=None):
        text = TEXT[self.settings["language"]]
        if key == "move":
            return text["move"].format(text["directions"][arg])
        return text[key]

    @property
    def status(self):
        return self.tr(*self.state)

    def save_settings(self):
        try:
            CACHE.mkdir(exist_ok=True)
            SETTINGS_FILE.write_text(json.dumps(self.settings))
        except OSError:
            pass

    def previewing(self):
        return self.preview_until is not None and time.monotonic() < self.preview_until

    def pin_view(self):
        """给页面用的 pin 信息。图标改走本机代取，因为 GTABase 会拒绝外站来源的请求。"""
        if not self.pin:
            return None
        view = {key: value for key, value in self.pin.items() if key != "icon"}
        if "icon" in self.pin:
            view["icon"] = "/pin-icon?v=" + hashlib.sha1(self.pin["icon"].encode()).hexdigest()[:10]
        return view

    def pin_icon(self):
        pin = self.pin
        url = pin.get("icon") if pin else None
        if url is None:
            return None
        if url not in self.icons:
            request = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0"})
            with urllib.request.urlopen(request, timeout=6) as response:
                body = response.read(512 * 1024 + 1)
                content_type = response.headers.get_content_type()
            if len(body) > 512 * 1024 or not content_type.startswith("image/"):
                raise ValueError("icon")
            if len(self.icons) >= 32:
                self.icons.clear()
            self.icons[url] = (body, content_type)
        return self.icons[url]

    def scan_fps(self):
        times = list(self.scan_times)
        if len(times) < 2 or time.monotonic() - times[-1] > 3 or times[-1] == times[0]:
            return None
        return round((len(times) - 1) / (times[-1] - times[0]), 1)

    def receive(self, frame):
        self.frame = (time.monotonic(), frame)

    def locate_current(self):
        """Where the game map cursor is in the latest TV frame, as GTABase coordinates."""
        capture = self.frame
        if capture is None or time.monotonic() - capture[0] > 4:
            return dict(error="no_frame")
        frame = capture[1]
        if not map_ui.on_map(frame):
            return dict(error="not_map")
        image = cv2.cvtColor(frame, cv2.COLOR_BGR2GRAY)
        with self.matching:
            # The full 2D HDMI viewport has its game cursor at the screen center.
            current = self.matcher.locate(image, (0.5, 0.5), game_ui=self.overlay_boxes(),
                                          min_matches=self.settings["minMatches"])
        if current is None:
            return dict(error="lost")
        x, y = current["x"], current["y"]
        return dict(x=x, y=y, inliers=current["inliers"], url=f"https://www.gtabase.com/gta-6/map/#spot={x},{y}")

    def guidance(self, frame, target):
        if self.settings["mode"] == "fast" and frame.shape[1] > FAST_WIDTH:
            frame = cv2.resize(frame, (FAST_WIDTH, round(frame.shape[0] * FAST_WIDTH / frame.shape[1])),
                               interpolation=cv2.INTER_AREA)
        image = cv2.cvtColor(frame, cv2.COLOR_BGR2GRAY)
        # The full 2D HDMI viewport has its game cursor at the screen center.
        with self.matching:
            current = self.matcher.locate(image, (0.5, 0.5), target, game_ui=self.overlay_boxes(),
                                          min_matches=self.settings["minMatches"])
        self.last_inliers = None if current is None else current["inliers"]
        if current is None:
            return None
        point = current.get("targetPoint")
        if math.hypot(target[0] - current["x"], target[1] - current["y"]) <= 40:
            return dict(key="near", arrow="✓", point=point)
        dx, dy = current["direction"]
        sector = round(math.atan2(dy, dx) / (math.pi / 4)) % 8
        return dict(key="move", sector=sector, arrow=ARROWS[sector], point=point)

    async def watchdog(self, client, now):
        """只在电视画面是地图界面时打开叠层，看不到地图后关闭。"""
        wanted = now - self.map_seen_at <= MAP_HOLD
        seen = self.overlay_seen_at
        alive = seen is not None and now - seen <= 4
        try:
            if wanted:
                if not alive and (self.launched_at is None or now - self.launched_at >= RELAUNCH):
                    if not client.is_connected():
                        await client.connect()
                    self.launched_at = now
                    await asyncio.wait_for(client.launch_app_with_params(APP_ID, {"guide": self.overlay_url}), timeout=5)
                    print("Map screen detected, TV overlay opened", flush=True)
            elif (self.launched_at is not None or alive) and now - self.closed_at >= CLOSE_RETRY:
                # 不论叠层是自己拉起的还是手动打开的，只要它还在读取就关闭；
                # 没关掉时叠层仍在读取，下一次会再试。
                self.launched_at = None
                self.closed_at = now
                if not client.is_connected():
                    await client.connect()
                await asyncio.wait_for(client.close_app(APP_ID), timeout=5)
                print("No map screen detected, TV overlay closed", flush=True)
        except Exception as error:  # 电视短暂断线或应用已被系统关闭时，下一轮再试
            print(f"Overlay watchdog: {error or type(error).__name__}", flush=True)

    async def run(self, tv):
        client = None
        last_goal = None
        last_stamp = None
        try:
            keyring = json.loads(KEY_FILE.read_text()) if KEY_FILE.exists() else {}
            client = WebOsClient(tv, client_key=keyring.get(tv), timeout_connect=20)
            await asyncio.wait_for(client.connect(), timeout=30)
            if client.client_key and client.client_key != keyring.get(tv):
                keyring[tv] = client.client_key
                KEY_FILE.parent.mkdir(exist_ok=True)
                with os.fdopen(os.open(KEY_FILE, os.O_WRONLY | os.O_CREAT | os.O_TRUNC, 0o600), "w") as file:
                    json.dump(keyring, file)
            print("TV overlay connected", flush=True)
            while True:
                await asyncio.sleep(FAST_SLEEP if self.settings["mode"] == "fast" else NORMAL_SLEEP)
                now = time.monotonic()
                fresh = self.frame is not None and now - self.frame[0] <= 4
                on_map = fresh and map_ui.on_map(self.frame[1])
                if on_map:
                    self.map_seen_at = now
                await self.watchdog(client, now)
                selection = self.target
                if selection is None:
                    self.state = ("select",)
                    self.overlay = None
                    last_goal = None
                    continue
                if self.frame is None or time.monotonic() - self.frame[0] > 4:
                    self.state = ("wait_frame",)
                    self.overlay = None
                    continue
                if not on_map:
                    self.state = ("open_map",)
                    self.overlay = None
                    continue
                if last_goal is not selection:
                    last_goal = selection
                    last_stamp = None
                if self.frame[0] == last_stamp:
                    continue   # 这一帧已经识别过，等新画面
                last_stamp = self.frame[0]
                guidance = await asyncio.to_thread(self.guidance, self.frame[1], selection)
                self.scan_times.append(time.monotonic())
                if self.target is not selection:
                    continue
                if guidance is None:
                    self.state = ("lost",)
                    self.overlay = None
                    continue
                self.overlay = (selection, guidance)
                self.state = ("near",) if guidance["key"] == "near" else ("move", guidance["sector"])
        finally:
            if client is not None:
                if self.launched_at is not None:
                    try:
                        await asyncio.wait_for(client.close_app(APP_ID), timeout=3)
                    except Exception:
                        pass
                await client.disconnect()


class GuidePage(BaseHTTPRequestHandler):
    timeout = 5

    def log_message(self, *_):
        pass

    def reply(self, status, body, content_type="application/json"):
        self.send_response(status)
        self.send_header("Content-Type", content_type)
        self.send_header("Content-Length", str(len(body)))
        self.send_header("Cache-Control", "no-store")
        self.send_header("Content-Security-Policy", "default-src 'self'; style-src 'unsafe-inline'; frame-ancestors 'none'")
        self.end_headers()
        self.wfile.write(body)

    def local(self):
        return self.client_address[0] == "127.0.0.1" and self.headers.get("Host") == (
            f"127.0.0.1:{self.server.server_port}"
        )

    def send_icon(self):
        try:
            icon = self.server.guide.pin_icon()
        except Exception:
            icon = None
        if icon is None:
            self.reply(404, b"{}")
        else:
            self.reply(200, icon[0], icon[1])

    def do_GET(self):
        if not self.local():
            self.reply(404, b"{}")
        elif self.path.startswith("/pin-icon"):
            self.send_icon()
        elif self.path == "/settings":
            guide = self.server.guide
            self.reply(200, json.dumps(dict(settings=guide.settings, defaults=DEFAULTS,
                                            preview=guide.previewing())).encode())
        elif self.path == "/snapshot.png":
            capture = self.server.guide.frame
            if capture is None or time.monotonic() - capture[0] > 4:
                self.reply(404, b"{}")
            else:
                self.reply(200, cv2.imencode(".png", capture[1])[1].tobytes(), "image/png")
        elif self.path == "/locate":
            result = self.server.guide.locate_current()
            self.reply(409 if "error" in result else 200, json.dumps(result).encode())
        elif self.path == "/":
            self.reply(200, (ASSETS / "tv-guide.html").read_bytes(), "text/html; charset=utf-8")
        elif self.path == "/tv-guide.js":
            self.reply(200, (ASSETS / "tv-guide.js").read_bytes(), "text/javascript; charset=utf-8")
        elif self.path == "/state":
            guide = self.server.guide
            capture = guide.frame
            now = time.monotonic()
            size = None
            capture_age = now - capture[0] if capture is not None else None
            overlay_seen_at = guide.overlay_seen_at
            overlay_age = now - overlay_seen_at if overlay_seen_at is not None else None
            if capture_age is not None and capture_age <= 4:
                height, width = capture[1].shape[:2]
                size = [width, height]
            self.reply(200, json.dumps(dict(target=guide.target, pin=guide.pin_view(), status=guide.status,
                                            inliers=guide.last_inliers, scanFps=guide.scan_fps(),
                                            capture=size, captureAge=capture_age,
                                            overlayAge=overlay_age,
                                            overlayConnected=overlay_age is not None and overlay_age <= 4)).encode())
        else:
            self.reply(404, b"{}")

    def set_target(self, data):
        guide = self.server.guide
        if data is None:
            guide.target = None
            guide.pin = None
            return
        x, y = data["x"], data["y"]
        if type(x) is not int or type(y) is not int or not (WEST <= x <= EAST and SOUTH <= y <= NORTH):
            raise ValueError
        pin = {}
        name, icon = data.get("name"), data.get("icon")
        if isinstance(name, str) and name:
            pin["name"] = name[:80]
        if isinstance(icon, str) and PIN_ICON.fullmatch(icon):
            pin["icon"] = icon
        guide.pin = pin or None
        guide.target = (x, y)

    def set_settings(self, data):
        guide = self.server.guide
        guide.settings = clean_settings(data, guide.settings)
        guide.save_settings()

    def set_preview(self, data):
        if not isinstance(data, dict) or type(data.get("on")) is not bool:
            raise ValueError
        self.server.guide.preview_until = time.monotonic() + PREVIEW_SECONDS if data["on"] else None

    def do_POST(self):
        action = {"/target": self.set_target, "/settings": self.set_settings,
                  "/preview": self.set_preview}.get(self.path)
        if action is None or not self.local():
            self.reply(404, b"{}")
            return
        if self.headers.get_content_type() != "application/json":
            self.reply(415, b"{}")
            return
        try:
            length = int(self.headers.get("Content-Length", "0"))
            if not 0 < length <= 1024:
                raise ValueError
            action(json.loads(self.rfile.read(length)))
        except (ValueError, KeyError, TypeError, OSError):
            self.reply(400, b"{}")
            return
        self.reply(200, b'{"ok":true}')


class OverlayPage(GuidePage):
    def local(self):
        return self.client_address[0] in (self.server.tv, self.server.server_address[0])

    def end_headers(self):
        if self.local():
            self.send_header("Access-Control-Allow-Origin", "*")
        super().end_headers()

    def do_GET(self):
        if not self.local():
            self.reply(404, b"{}")
            return
        if self.path == "/overlay.json":
            guide = self.server.guide
            target, state = guide.target, guide.overlay
            guidance = state[1] if state is not None and state[0] is target else None
            if guide.previewing():
                # 预览：不需要选点，在屏幕中央显示示例，方便调整位置和大小。
                payload = dict(active=True, guidance=dict(arrow="→", point=[0.5, 0.5]),
                               status=guide.tr("preview"), pin=guide.pin_view())
            else:
                payload = dict(active=target is not None, guidance=guidance, status=guide.status,
                               pin=guide.pin_view() if target is not None else None)
            settings = dict(guide.settings)
            settings["refreshMs"] = FAST_REFRESH if settings["mode"] == "fast" else NORMAL_REFRESH
            payload.update(settings=settings, idleText=guide.tr("idle"))
            body = json.dumps(payload).encode()
            self.send_response(200)
            self.send_header("Content-Type", "application/json")
            self.send_header("Content-Length", str(len(body)))
            self.send_header("Cache-Control", "no-store")
            self.end_headers()
            self.wfile.write(body)
            if self.client_address[0] == self.server.tv:
                guide.overlay_seen_at = time.monotonic()
        elif self.path.startswith("/pin-icon"):
            self.send_icon()
        else:
            self.reply(404, b"{}")

    def do_POST(self):
        self.reply(405, b"{}")


def main():
    parser = argparse.ArgumentParser(description="Show game map direction hints on an LG TV from the PicCap picture")
    parser.add_argument("--tv", type=ipaddress.IPv4Address, required=True, help="IPv4 address of the LG TV")
    parser.add_argument("--address", type=ipaddress.IPv4Address, default=local_address(),
                        help="LAN IPv4 address where the Mac receives the PicCap picture")
    parser.add_argument("--capture-port", type=int, default=19400)
    args = parser.parse_args()
    guide = Guide(MapMatcher(), f"http://{args.address}:{OVERLAY_PORT}")
    with CaptureServer(str(args.address), args.capture_port, str(args.tv), guide.receive) as capture:
        with ThreadingHTTPServer(("127.0.0.1", 8766), GuidePage) as page:
            page.guide = guide
            overlay_page = ThreadingHTTPServer((str(args.address), OVERLAY_PORT), OverlayPage)
            overlay_page.tv = str(args.tv)
            overlay_page.guide = guide
            threading.Thread(target=overlay_page.serve_forever, daemon=True).start()
            threading.Thread(target=capture.serve_forever, daemon=True).start()
            threading.Thread(target=page.serve_forever, daemon=True).start()
            print(f"PicCap receive address  {args.address}:{args.capture_port}", flush=True)
            print("Point-selection page  http://127.0.0.1:8766", flush=True)
            try:
                asyncio.run(guide.run(str(args.tv)))
            except KeyboardInterrupt:
                pass
            finally:
                capture.shutdown()
                page.shutdown()
                overlay_page.shutdown()
                overlay_page.server_close()


if __name__ == "__main__":
    main()
