"""Run the local receiver and open matched positions in GTABase."""
import argparse
from hmac import compare_digest
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from io import BytesIO
import ipaddress
import json
from pathlib import Path
import secrets
import socket
import threading
from urllib.parse import parse_qs, urlsplit
import webbrowser

import cv2
from PIL import Image, UnidentifiedImageError
import qrcode

from matcher import CACHE, MapMatcher, decode_photo

MAX_UPLOAD = 6 * 1024 * 1024
ASSETS = Path(__file__).parent
RETAKE = "无法可靠定位。请切到 2D 地图，适当缩小，让光标周围有更多道路或海岸线，再拍一次。"


class Receiver(ThreadingHTTPServer):
    def __init__(self, port, address, matcher, auto_open, reuse_tab=False):
        super().__init__(("0.0.0.0", port), Request)
        port = self.server_port
        self.dashboard = f"http://127.0.0.1:{port}"
        self.token = secrets.token_urlsafe(24)
        self.pair = f"http://{address}:{port}/#{self.token}"
        png = BytesIO()
        qrcode.make(self.pair).save(png, format="PNG")
        self.qr = png.getvalue()
        self.matcher = matcher
        self.auto_open = auto_open
        self.reuse_tab = reuse_tab
        self.browser_session = secrets.token_hex(8)
        self.matching = threading.Lock()
        self.location_changed = threading.Condition()
        self.snapshot = ({"id": 0, "status": "idle"}, b"")

    def publish(self, status, cursor, photo, **fields):
        with self.location_changed:
            state = dict(id=self.snapshot[0]["id"] + 1, status=status, cursor=cursor, **fields)
            self.snapshot = (state, photo)
            self.location_changed.notify_all()
        return state

    def browser_location(self, after):
        def revision():
            return f"{self.browser_session}-{self.snapshot[0]['id']}"

        with self.location_changed:
            self.location_changed.wait_for(lambda: revision() != after, timeout=12)
            state, _ = self.snapshot
            return {"revision": revision(), "spot": state.get("url")}


class Request(BaseHTTPRequestHandler):
    timeout = 10

    def log_message(self, *_):
        pass

    def reply(self, status, data, content_type):
        self.send_response(status)
        self.send_header("Content-Type", content_type)
        self.send_header("Content-Length", str(len(data)))
        self.send_header("Cache-Control", "no-store")
        self.send_header("X-Content-Type-Options", "nosniff")
        self.send_header("Referrer-Policy", "no-referrer")
        self.send_header("Content-Security-Policy",
                         "default-src 'self'; style-src 'self' 'unsafe-inline'; frame-ancestors 'none'")
        self.end_headers()
        try:
            self.wfile.write(data)
        except (BrokenPipeError, ConnectionResetError):
            pass

    def json(self, status, data):
        self.reply(status, json.dumps(data).encode("utf-8"), "application/json")

    def authorized(self):
        expected = f"Bearer {self.server.token}"
        actual = self.headers.get("Authorization", "").encode("utf-8")
        return compare_digest(actual, expected.encode("ascii"))

    def do_GET(self):
        if self.path == "/api/ping":
            if self.authorized():
                self.json(200, {"status": "ready"})
            else:
                self.json(401, {"error": "配对已失效，请扫描电脑上的新二维码。"})
            return
        if (self.client_address[0] != "127.0.0.1"
                or self.headers.get("Host") != f"127.0.0.1:{self.server.server_port}"):
            self.json(404, {"error": "请在电脑本机打开接收页面。"})
            return
        state, photo = self.server.snapshot
        if self.path == "/":
            self.reply(200, (ASSETS / "dashboard.html").read_bytes(), "text/html; charset=utf-8")
        elif self.path == "/dashboard.js":
            self.reply(200, (ASSETS / "dashboard.js").read_bytes(), "text/javascript; charset=utf-8")
        elif self.path == "/state":
            self.json(200, dict(state, pair=self.server.pair, autoOpen=self.server.auto_open,
                                reuseTab=self.server.reuse_tab))
        elif self.server.reuse_tab and urlsplit(self.path).path == "/browser-location":
            after = parse_qs(urlsplit(self.path).query).get("after", [""])[0]
            self.json(200, self.server.browser_location(after))
        elif self.path == "/pair.png":
            self.reply(200, self.server.qr, "image/png")
        elif self.path == f"/photo/{state['id']}" and photo:
            self.reply(200, photo, "image/jpeg")
        else:
            self.json(404, {"error": "页面不存在。"})

    def do_POST(self):
        if self.path != "/api/locate":
            self.json(404, {"error": "接口不存在。"})
            return
        if not self.authorized():
            self.json(401, {"error": "配对已失效，请扫描电脑上的新二维码。"})
            return
        try:
            cursor = tuple(float(self.headers.get(f"X-Cursor-{axis}", "")) for axis in "XY")
            if not all(0 <= value <= 1 for value in cursor):
                raise ValueError
            length = int(self.headers.get("Content-Length", "0"))
        except (ValueError, OverflowError):
            self.json(400, {"error": "照片需要有效的光标位置。"})
            return
        if not 0 < length <= MAX_UPLOAD:
            self.json(413, {"error": "照片为空或超过 6 MB。"})
            return
        if self.headers.get_content_type() != "image/jpeg":
            self.json(415, {"error": "请发送 JPEG 照片。"})
            return
        if not self.server.matching.acquire(blocking=False):
            self.json(409, {"error": "电脑正在处理上一张照片，请稍后重试。"})
            return
        try:
            try:
                data = self.rfile.read(length)
                if len(data) != length:
                    raise ValueError
                image, photo = decode_photo(data)
            except (UnidentifiedImageError, Image.DecompressionBombError, OSError, ValueError):
                self.json(400, {"error": "照片读取失败，请重拍。"})
                return
            try:
                match = self.server.matcher.locate(image, cursor)
            except (cv2.error, ArithmeticError) as error:
                print(f"Image matching error: {error}", flush=True)
                match = None
            if match is None:
                state = self.server.publish("no_match", cursor, photo, message=RETAKE)
            else:
                state = self.server.publish("matched", cursor, photo, **match)
                if self.server.auto_open:
                    threading.Thread(target=webbrowser.open, args=(match["url"],),
                                     kwargs={"new": 2}, daemon=True).start()
            self.json(200, state)
        finally:
            self.server.matching.release()


def local_address():
    with socket.socket(socket.AF_INET, socket.SOCK_DGRAM) as sock:
        try:
            sock.connect(("192.0.2.1", 9))
            return sock.getsockname()[0]
        except OSError:
            return "127.0.0.1"


def main():
    parser = argparse.ArgumentParser(description="Receive GTA VI map photos from an iPhone")
    parser.add_argument("--port", type=int, default=8765)
    parser.add_argument("--address", type=ipaddress.IPv4Address, default=local_address(),
                        help="the computer's Wi-Fi IPv4 address")
    parser.add_argument("--cache", type=Path, default=CACHE)
    # By default matches move the GTABase tab attached in the Chrome or Edge extension.
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument("--new-tab", action="store_true", help="open each match in a new browser tab instead of the extension")
    mode.add_argument("--no-browser", action="store_true", help="open the location link manually from the receiver page")
    mode.add_argument("--reuse-tab", action="store_true", help=argparse.SUPPRESS)  # now the default; kept so old scripts still run
    args = parser.parse_args()
    reuse_tab = not (args.new_tab or args.no_browser)
    if reuse_tab and args.port != 8765:
        parser.error("The browser extension connects to port 8765. Use --new-tab or --no-browser with another port.")
    try:
        matcher = MapMatcher(args.cache)
        auto_open = args.new_tab
        with Receiver(args.port, args.address, matcher, auto_open, reuse_tab) as server:
            print(f"Computer receiver page  {server.dashboard}", flush=True)
            if args.address.is_loopback:
                print("No Wi-Fi address found. Connect to Wi-Fi, then use --address to specify the computer's IPv4 address.", flush=True)
            if auto_open:
                threading.Thread(target=webbrowser.open, args=(server.dashboard,), daemon=True).start()
            server.serve_forever()
    except KeyboardInterrupt:
        pass
    except (OSError, ValueError) as error:
        parser.exit(1, f"{error}\n")


if __name__ == "__main__":
    main()
