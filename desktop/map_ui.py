"""Detect GTA's 2D map screen from the category icon bar on its left edge.

The bar is the same in every language and on both the indoor and outdoor map, so
a normalized template match at a fixed spot of the 640x360 frame is enough.
"""
from pathlib import Path

import cv2

SIZE = (640, 360)
ORIGIN = (8, 132)    # top-left of the template in the 640x360 frame (x, y)
MARGIN = 6           # tolerance for scaling and crop differences between capture sizes
THRESHOLD = 0.8      # the map scores 0.96+, everything else seen so far stays under 0.6

TEMPLATE = cv2.imread(str(Path(__file__).with_name("map-ui-sidebar.png")), cv2.IMREAD_GRAYSCALE)
if TEMPLATE is None:
    raise FileNotFoundError("map-ui-sidebar.png")


def score(frame):
    """Best template correlation (-1..1) near the expected spot of a BGR frame."""
    gray = cv2.cvtColor(cv2.resize(frame, SIZE, interpolation=cv2.INTER_AREA), cv2.COLOR_BGR2GRAY)
    height, width = TEMPLATE.shape
    x, y = ORIGIN
    window = gray[max(0, y - MARGIN):y + height + MARGIN, max(0, x - MARGIN):x + width + MARGIN]
    return float(cv2.matchTemplate(window, TEMPLATE, cv2.TM_CCOEFF_NORMED).max())


def on_map(frame):
    return score(frame) >= THRESHOLD
