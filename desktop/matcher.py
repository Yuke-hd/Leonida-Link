"""Register a camera photo against the in-game map tiles of gtadb.org (CC BY 4.0)."""
import argparse
from concurrent.futures import ThreadPoolExecutor
from io import BytesIO
import math
from pathlib import Path
import subprocess

import cv2
import numpy as np
from PIL import Image, ImageOps

# gtadb.org asks users to pull its repository instead of fetching tiles from the site.
# Its "day" set uses the same grid as GTABase's in-game map, so GTABase coordinates still apply.
TILE_REPO = "https://github.com/rolux/gtadb.org.git"
TILE_SET = "maps/tiles/6/day"
MAP = "https://www.gtabase.com/gta-6/map/"
CACHE = Path(__file__).parent.parent / ".map-cache"
WEST, EAST, SOUTH, NORTH = -11008, 3900, -9088, 11008
cv2.setNumThreads(2)


def checkout_tiles(cache, zooms, update=False):
    """Sparse-checkout the needed zoom levels of gtadb's tile set into the cache."""
    repo = cache / "gtadb"
    git = ["git", "-C", str(repo)]
    if not (repo / ".git").exists():
        cache.mkdir(parents=True, exist_ok=True)
        print("Fetching map tiles from the gtadb.org repository…", flush=True)
        subprocess.run(["git", "clone", "--depth", "1", "--filter=blob:none", "--sparse", "--no-checkout",
                        TILE_REPO, str(repo)], check=True)
        update = False
    elif update:
        subprocess.run([*git, "pull", "--ff-only", "--depth", "1"], check=True)
    subprocess.run([*git, "sparse-checkout", "set", "--no-cone",
                    *(f"/{TILE_SET}/{zoom}/" for zoom in sorted(zooms))], check=True)
    subprocess.run([*git, "checkout"], check=True, stdout=subprocess.DEVNULL)
    return repo / TILE_SET


def tile_pixels(tiles, zoom, x, y):
    path = tiles / str(zoom) / f"{zoom},{y},{x}.jpg"
    if not path.exists():
        return None
    image = cv2.imread(str(path), cv2.IMREAD_GRAYSCALE)
    if image is None or image.shape != (256, 256):
        raise ValueError(f"Invalid tile: {path}")
    return image


def build_index(cache, zoom, source):
    tile_units = 8192 / 2 ** zoom
    xs = range(math.floor((WEST + 16384) / tile_units),
               math.floor((EAST + 16384) / tile_units) + 1)
    ys = range(math.floor((16384 - NORTH) / tile_units),
               math.floor((16384 - SOUTH) / tile_units) + 1)
    cells = [(x, y) for y in ys for x in xs]
    sift = cv2.SIFT_create(nfeatures=150, contrastThreshold=0.018)
    points, descriptors = [], []
    with ThreadPoolExecutor(max_workers=4) as pool:
        images = pool.map(lambda cell: tile_pixels(source, zoom, *cell), cells)
        for index, ((x, y), image) in enumerate(zip(cells, images), 1):
            if image is not None and image.std() >= 2:
                keys, features = sift.detectAndCompute(image, None)
                if features is not None:
                    points.extend((x * 256 + key.pt[0], y * 256 + key.pt[1]) for key in keys)
                    descriptors.append(features)
            if index % 50 == 0 or index == len(cells):
                print(f"Reference image z{zoom}  {index}/{len(cells)}", flush=True)
    if not descriptors:
        raise ValueError("No usable map features in the reference images")
    cache.mkdir(parents=True, exist_ok=True)
    temporary = cache / f"z{zoom}.tmp.npz"
    # Byte storage preserves the 8-bit bins OpenCV uses for SIFT descriptors.
    np.savez_compressed(temporary, points=np.asarray(points, dtype=np.float32),
                        descriptors=np.concatenate(descriptors).astype(np.uint8))
    temporary.replace(cache / f"z{zoom}.npz")


def decode_photo(data):
    with Image.open(BytesIO(data), formats=["JPEG", "PNG", "WEBP"]) as source:
        if source.width * source.height > 25_000_000 or min(source.size) < 100:
            raise ValueError("照片尺寸不受支持")
        image = ImageOps.exif_transpose(source).convert("RGB")
        image.thumbnail((1600, 1600), Image.Resampling.LANCZOS)
    output = BytesIO()
    image.save(output, "JPEG", quality=88)
    return cv2.cvtColor(np.asarray(image), cv2.COLOR_RGB2GRAY), output.getvalue()


def straighten_screen(image, cursor):
    # A visible, dark bezel gives a useful screen outline in oblique photos.
    mask = cv2.morphologyEx((image > 18).astype(np.uint8), cv2.MORPH_CLOSE,
                            np.ones((17, 17), np.uint8))
    contours, _ = cv2.findContours(mask, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_SIMPLE)
    if not contours:
        return None
    outline = max(contours, key=cv2.contourArea)
    if not 0.3 < cv2.contourArea(outline) / image.size < 0.97:
        return None
    polygon = cv2.approxPolyDP(outline, 0.02 * cv2.arcLength(outline, True), True)
    if len(polygon) != 4 or not cv2.isContourConvex(polygon):
        return None
    corners = polygon.reshape(4, 2).astype(np.float32)
    order = np.roll(corners, -np.argmin(corners.sum(axis=1)), axis=0)
    if order[1, 0] < order[3, 0]:
        order = order[[0, 3, 2, 1]]
    if np.min(np.linalg.norm(order - np.roll(order, 1, axis=0), axis=1)) < min(image.shape) * 0.3:
        return None
    target = np.float32([[0, 0], [1599, 0], [1599, 899], [0, 899]])
    matrix = cv2.getPerspectiveTransform(order, target)
    point = np.float32([[[cursor[0] * (image.shape[1] - 1), cursor[1] * (image.shape[0] - 1)]]])
    x, y = cv2.perspectiveTransform(point, matrix)[0, 0] / [1599, 899]
    if not (0 <= x <= 1 and 0 <= y <= 1):
        return None
    return cv2.warpPerspective(image, matrix, (1600, 900)), (x, y)


# HUD rectangles of the game's map screen as fractions of the frame (left, top, right, bottom).
# They show nothing of the reference map, so features found there only add wrong matches.
GAME_UI = (
    (0.0, 0.0, 1.0, 0.10),      # clock, tabs, money
    (0.0, 0.08, 0.08, 0.60),    # category icon bar and its cursor hint
    (0.86, 0.0, 1.0, 0.20),     # money and cash
    (0.84, 0.70, 1.0, 1.0),     # button prompts
)
RATIO = 0.76          # Lowe ratio test: best match must beat the runner-up by this factor
MIN_MATCHES = 12      # unique matches needed before a homography is even tried
MIN_INLIERS = 12      # inliers needed to accept it (also at least 13% of the matches)
# Clean game frames can afford looser limits, which keeps partly unexplored maps recognizable.
# In tests on fogged maps this found 24/22/16 of 24 positions at 15/30/45% fog (12 limits: 21/16/6)
# with no wrong position, while 8 produced one.
GAME_RATIO = 0.82
GAME_MIN = 9          # default; the guide page lets the user change it (8-16)


def game_ui_mask(image, extra=()):
    """Mask out the game's HUD and any boxes in `extra` (fractions) of a gray game frame."""
    height, width = image.shape
    mask = np.full(image.shape, 255, np.uint8)
    for left, top, right, bottom in (*GAME_UI, *extra):
        mask[max(0, int(top * height)):int(np.ceil(bottom * height)),
             max(0, int(left * width)):int(np.ceil(right * width))] = 0
    return mask


class MapMatcher:
    def __init__(self, cache=CACHE):
        self.levels = []
        for path in sorted(cache.glob("z[234].npz")):
            with np.load(path) as index:
                points = index["points"]
                features = index["descriptors"].astype(np.float32)
            search = cv2.FlannBasedMatcher(dict(algorithm=1, trees=4), dict(checks=70))
            search.add([features])
            search.train()
            self.levels.append((int(path.stem[1:]), points, search))
        if not self.levels:
            raise ValueError("Reference index is missing. Run python desktop/matcher.py first.")
        self.sift = cv2.SIFT_create(nfeatures=3600, contrastThreshold=0.019)

    def locate(self, image, cursor, target=None, game_ui=False, min_matches=GAME_MIN):
        """Find the map position at `cursor`.

        `game_ui` marks a full-screen game frame: its HUD and any boxes given as a tuple of
        (left, top, right, bottom) fractions are ignored."""
        matches = self._at_scales(image, cursor, target, game_ui, min_matches)
        if not matches and target is None:
            straightened = straighten_screen(image, cursor)
            if straightened is not None:
                matches = self._at_scales(*straightened, target)
        if not matches and not game_ui:
            matches = self._at_scales(cv2.bitwise_not(image), cursor, target)
        if not matches:
            return None
        best, *others = sorted(matches, key=lambda candidate: candidate["inliers"], reverse=True)
        for other in others:
            if (other["inliers"] >= best["inliers"] * 0.65
                    and math.dist((best["x"], best["y"]), (other["x"], other["y"])) > 140):
                return None
        best["url"] = f"{MAP}#spot={best['x']},{best['y']}"
        return best

    def _at_scales(self, image, cursor, target, game_ui=False, min_matches=GAME_MIN):
        matches = []
        height, width = image.shape
        for edge in (max(image.shape), 1050, 720, 520, 360, 250):
            if edge != max(image.shape) and edge >= max(image.shape) * 0.88:
                continue
            scale = edge / max(image.shape)
            if min(image.shape) * scale < 75:
                continue
            resized = image if scale == 1 else cv2.resize(
                image, (round(width * scale), round(height * scale)), interpolation=cv2.INTER_AREA)
            matches.extend(self._candidates(resized, cursor, target, game_ui, min_matches))
            if any(candidate["inliers"] >= 35 for candidate in matches):
                break
        return matches

    def _candidates(self, image, cursor, target=None, game_ui=False, min_matches=GAME_MIN):
        keys, features = self.sift.detectAndCompute(
            image, game_ui_mask(image, () if game_ui is True else game_ui) if game_ui else None)
        ratio, need = (GAME_RATIO, min_matches) if game_ui else (RATIO, MIN_MATCHES)
        if features is None or len(keys) < need:
            return []
        cursor_px = np.array([cursor[0] * (image.shape[1] - 1),
                              cursor[1] * (image.shape[0] - 1)], dtype=np.float32)
        candidates = []
        for zoom, points, search in self.levels:
            pairs = search.knnMatch(features, k=2)
            unique = {}
            for pair in pairs:
                if len(pair) != 2:
                    continue
                first, second = pair
                if first.distance >= second.distance * ratio:
                    continue
                previous = unique.get(first.trainIdx)
                if previous is None or previous.distance > first.distance:
                    unique[first.trainIdx] = first
            if len(unique) < need:
                continue
            src = np.float32([keys[match.queryIdx].pt for match in unique.values()])
            dst = points[list(unique)]
            transform, mask = cv2.findHomography(dst, src, cv2.USAC_MAGSAC, 4.0,
                                                  maxIters=5000, confidence=0.999)
            if transform is None or mask is None:
                continue
            inliers = mask.ravel().astype(bool)
            count = int(inliers.sum())
            if count < max(need if game_ui else MIN_INLIERS, len(src) * 0.13):
                continue
            hull = cv2.convexHull(src[inliers])
            if cv2.contourArea(hull) < image.size * 0.012:
                continue
            margin = cv2.pointPolygonTest(hull, tuple(map(float, cursor_px)), True)
            if margin < -0.08 * min(image.shape):
                continue
            try:
                inverse = np.linalg.inv(transform)
            except np.linalg.LinAlgError:
                continue
            # The projective division must be well-defined in the cursor's neighborhood.
            sample = np.array([cursor_px, cursor_px + [20, 0], cursor_px + [0, 20]])
            homogeneous = np.column_stack((sample, np.ones(3))) @ inverse.T
            if not np.isfinite(homogeneous).all() or np.any(abs(homogeneous[:, 2]) < 1e-8):
                continue
            mapped = homogeneous[:, :2] / homogeneous[:, 2:]
            screen_to_tiles = (mapped[1:] - mapped[0]).T / 20
            local = np.linalg.svd(screen_to_tiles, compute_uv=False)
            if not (0.025 < local[1] <= local[0] < 12 and local[0] / local[1] < 4):
                continue
            px, py = mapped[0]
            units = 32 / 2 ** zoom
            x, y = round(px * units - 16384), round(16384 - py * units)
            if WEST <= x <= EAST and SOUTH <= y <= NORTH:
                candidate = dict(x=x, y=y, inliers=count)
                if target is not None:
                    destination = np.array([(target[0] + 16384) / units, (16384 - target[1]) / units])
                    delta = destination - mapped[0]
                    candidate["direction"] = np.linalg.solve(screen_to_tiles, delta).tolist()
                    projected = transform @ np.append(destination, 1)
                    anchor = transform @ np.append(mapped[0], 1)
                    if np.isfinite(projected).all() and projected[2] * anchor[2] > 1e-8:
                        position = projected[:2] / projected[2] / [image.shape[1] - 1, image.shape[0] - 1]
                        if all(0.018 <= coordinate <= 0.982 for coordinate in position):
                            candidate["targetPoint"] = position.tolist()
                candidates.append(candidate)
        return candidates


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Build a reference index from the gtadb.org game map tiles")
    parser.add_argument("--zoom", type=int, choices=(2, 3, 4), action="append",
                        help="build only the given zoom level (repeatable). Default: z3 and z4.")
    parser.add_argument("--cache", type=Path, default=CACHE)
    parser.add_argument("--update", action="store_true", help="fetch the latest tiles and rebuild the index")
    args = parser.parse_args()
    levels = sorted(set(args.zoom or (3, 4)))
    missing = [level for level in levels if args.update or not (args.cache / f"z{level}.npz").exists()]
    if missing:
        try:
            tiles = checkout_tiles(args.cache, missing, update=args.update)
        except (OSError, subprocess.CalledProcessError) as error:
            parser.exit(1, f"Failed to fetch tiles (requires git and network): {error}\n")
        for level in missing:
            build_index(args.cache, level, tiles)
