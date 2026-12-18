"""Package the transparent webOS overlay and generate its Homebrew Channel feed for GitHub."""
import argparse
import hashlib
import json
import math
from pathlib import Path
import shutil
import subprocess
import tempfile

from PIL import Image, ImageDraw, ImageFilter

SOURCE = Path(__file__).parent / "webos-overlay"


def write_icon(path, size=160):
    """Leonida-sunset app icon: a map pin standing on a striped retro sun, palms and a map grid on the water."""
    scale = 4  # draw large, then downsample for smooth edges
    n = size * scale

    def px(value):
        return value * n / 160

    def gradient(height, stops):
        column = Image.new("RGB", (1, height))
        for y in range(height):
            t = y / max(1, height - 1)
            for (t0, c0), (t1, c1) in zip(stops, stops[1:]):
                if t0 <= t <= t1:
                    k = (t - t0) / (t1 - t0)
                    column.putpixel((0, y), tuple(round(a + (b - a) * k) for a, b in zip(c0, c1)))
                    break
        return column.resize((n, height))

    def rgb(hex_color):
        return tuple(int(hex_color[i:i + 2], 16) for i in (1, 3, 5))

    horizon = round(px(104))
    canvas = Image.new("RGBA", (n, n))
    canvas.paste(gradient(horizon, [(0, rgb("#16082a")), (.45, rgb("#4b1766")), (.78, rgb("#ff3d8b")), (1, rgb("#ff9a4a"))]), (0, 0))
    canvas.paste(gradient(n - horizon, [(0, rgb("#3a1250")), (1, rgb("#0e0619"))]), (0, horizon))

    # Striped retro sun sitting on the horizon.
    sun_r = px(46)
    sun = gradient(round(2 * sun_r), [(0, rgb("#ffe08a")), (.25, rgb("#ffa24f")), (.5, rgb("#ff4f8f")), (1, rgb("#ff3d8b"))]).convert("RGBA")
    sun = sun.crop((0, 0, round(2 * sun_r), round(2 * sun_r)))
    mask = Image.new("L", sun.size)
    ImageDraw.Draw(mask).ellipse((0, 0, *sun.size), fill=255)
    stripes = ImageDraw.Draw(mask)
    for y, h in [(72, 2), (80, 3), (88, 3.5), (96, 4.5)]:
        top = px(y) - (horizon - sun_r)
        stripes.rectangle((0, top, sun.size[0], top + px(h)), fill=0)
    mask = mask.crop((0, 0, sun.size[0], round(sun_r)))
    canvas.paste(sun.crop((0, 0, sun.size[0], round(sun_r))), (round(n / 2 - sun_r), round(horizon - sun_r)), mask)

    # Map grid on the water, in perspective toward the sun.
    grid = Image.new("RGBA", (n, n))
    lines = ImageDraw.Draw(grid)
    vanish = (n / 2, horizon)
    for x in range(-200, 361, 40):
        lines.line((vanish, (px(x), n)), fill=(255, 61, 139, 150), width=round(px(1.2)))
    for k in range(1, 7):
        y = horizon + (n - horizon) * (k / 6) ** 1.8
        lines.line((0, y, n, y), fill=(255, 61, 139, 150), width=round(px(1.2)))
    for i, (y, w) in enumerate([(108, 34), (113, 26), (119, 18), (126, 10)]):  # sun reflection
        lines.rectangle((n / 2 - px(w) / 2, px(y), n / 2 + px(w) / 2, px(y + 2.2 - i * .3)), fill=(255, 209, 102, 200))
    canvas.alpha_composite(grid)

    # Palm silhouettes.
    palms = ImageDraw.Draw(canvas)
    shade = rgb("#12061f")

    def palm(base, top, bend, fronds, width):
        points = []
        for i in range(25):
            t = i / 24
            x = (1 - t) ** 2 * base[0] + 2 * (1 - t) * t * bend[0] + t ** 2 * top[0]
            y = (1 - t) ** 2 * base[1] + 2 * (1 - t) * t * bend[1] + t ** 2 * top[1]
            points.append((px(x), px(y)))
        for i, (a, b) in enumerate(zip(points, points[1:])):
            palms.line((a, b), fill=shade, width=round(px(width * (1 - .45 * i / 24))))
        for angle, length, droop in fronds:
            leaf_top, leaf_bottom = [], []
            for i in range(13):
                t = i / 12
                along = length * t
                x = top[0] + math.cos(math.radians(angle)) * along
                y = top[1] - math.sin(math.radians(angle)) * along + droop * t * t
                half = width * 1.15 * math.sin(math.pi * min(1, t * 1.15))
                leaf_top.append((px(x), px(y - half)))
                leaf_bottom.append((px(x), px(y + half * .6)))
            palms.polygon(leaf_top + leaf_bottom[::-1], fill=shade)
        palms.ellipse((px(top[0] - width), px(top[1] - width), px(top[0] + width), px(top[1] + width)), fill=shade)

    palm((20, 170), (33, 58), (16, 110), [(160, 30, 14), (130, 24, 8), (95, 14, 2), (50, 26, 12), (15, 30, 18), (-20, 22, 14), (195, 22, 16)], 4.2)
    palm((150, 170), (134, 76), (152, 120), [(170, 24, 12), (130, 18, 6), (80, 14, 2), (40, 22, 10), (5, 22, 14), (205, 18, 14)], 3.2)

    # GTABase-style map pin standing on the sun, with a neon glow.
    cx, cy, r, tip = px(80), px(54), px(17), px(98)
    phi = math.acos(r / (tip - cy))
    pin = [(cx - r * math.sin(phi), cy + r * math.cos(phi)), (cx, tip), (cx + r * math.sin(phi), cy + r * math.cos(phi))]

    def pin_mask(grow):
        mask = Image.new("L", (n, n))
        shape = ImageDraw.Draw(mask)
        shape.ellipse((cx - r - grow, cy - r - grow, cx + r + grow, cy + r + grow), fill=255)
        shape.polygon([(pin[0][0] - grow, pin[0][1]), (cx, tip + grow * 1.6), (pin[2][0] + grow, pin[2][1])], fill=255)
        return mask

    glow = pin_mask(px(5)).filter(ImageFilter.GaussianBlur(px(6)))
    for _ in range(2):
        canvas.paste(Image.new("RGBA", (n, n), (255, 61, 139, 255)), (0, 0), glow)
    canvas.paste(Image.new("RGBA", (n, n), shade + (255,)), (0, 0), pin_mask(px(3)))
    canvas.paste(Image.new("RGBA", (n, n), (255, 255, 255, 255)), (0, 0), pin_mask(0))
    dot = ImageDraw.Draw(canvas)
    dot.ellipse((cx - px(7.5), cy - px(7.5), cx + px(7.5), cy + px(7.5)), fill=rgb("#ff3d8b"))
    dot.ellipse((cx - px(3), cy - px(3), cx + px(3), cy + px(3)), fill=rgb("#ffd166"))

    canvas.resize((size, size), Image.LANCZOS).save(path)


REPOSITORY = "https://yuke-hd.github.io/Leonida-Link"                       # GitHub Pages: the Homebrew feed
RELEASES = "https://github.com/Yuke-hd/Leonida-Link/releases/download/v{version}"  # GitHub Release: the .ipk


def package(output, cli, repository=REPOSITORY, releases=RELEASES):
    """Build the .ipk and the Homebrew Channel feed (apps.json, manifest.json, icon.png) into `output`.

    The package holds no computer address: the TV guide passes it at launch."""
    output = output.resolve()
    output.mkdir(parents=True, exist_ok=True)
    info = json.loads((SOURCE / "appinfo.json").read_text())
    filename = f"{info['id']}_{info['version']}_all.ipk"
    write_icon(output / "icon.png")
    with tempfile.TemporaryDirectory(prefix="gta-webos-") as temporary:
        app = Path(temporary) / "app"
        shutil.copytree(SOURCE, app)
        shutil.copy(output / "icon.png", app / "icon.png")
        subprocess.run([cli, "--no-minify", "-o", str(output), str(app)], check=True)
    ipk = output / filename
    repository = repository.rstrip("/")
    manifest = dict(
        id=info["id"], title="Leonida Link", version=info["version"], type="web",
        appDescription="Shows the GTABase target and map cursor direction on top of the HDMI game picture.",
        iconUri=f"{repository}/icon.png", sourceUrl="https://github.com/Yuke-hd/Leonida-Link",
        rootRequired=False,
        ipkUrl=f"{releases.format(version=info['version']).rstrip('/')}/{filename}",
        ipkSize=ipk.stat().st_size,
        ipkHash={"sha256": hashlib.sha256(ipk.read_bytes()).hexdigest()},
    )
    (output / "manifest.json").write_text(json.dumps(manifest, ensure_ascii=False))
    entry = dict(id=info["id"], title=manifest["title"], iconUri=manifest["iconUri"],
                 manifestUrl=f"{repository}/manifest.json", manifest=manifest, category="utility")
    (output / "apps.json").write_text(json.dumps({"packages": [entry]}, ensure_ascii=False))
    print(f"Package               {ipk}")
    print(f"Homebrew Channel feed {repository}/apps.json")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Package the Leonida Link webOS overlay and its Homebrew Channel feed")
    parser.add_argument("--output", type=Path, default=Path("dist/webos"))
    parser.add_argument("--repository", default=REPOSITORY, help="base URL where apps.json, manifest.json and icon.png are served")
    parser.add_argument("--releases", default=RELEASES,
                        help="base URL of the .ipk; {version} is replaced with the app version")
    parser.add_argument("--ares-package", default="ares-package")
    args = parser.parse_args()
    package(args.output, args.ares_package, args.repository, args.releases)
