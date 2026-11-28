"""Windows Christmas tree wallpaper and local photo gallery."""

from __future__ import annotations

import argparse
from collections import deque
import importlib.util
import io
import math
import os
from pathlib import Path
import queue
import sys
import tempfile
import threading
import time
from typing import NamedTuple
import urllib.request
import zipfile

import numpy as np
from PIL import Image, ImageChops, ImageDraw, ImageFilter, ImageFont, ImageOps

from north_sky import WinterLake

ROOT = Path(__file__).resolve().parent
MODEL = ROOT / "hand_landmarker.task"
MODEL_URL = (
    "https://storage.googleapis.com/mediapipe-models/hand_landmarker/"
    "hand_landmarker/float16/1/hand_landmarker.task"
)
FORMATS = {".jpg", ".jpeg", ".png", ".webp", ".bmp"}
TAU = math.tau
DEFAULT_LIGHT_INTERVAL = 60
AMBIGUOUS_GRIP = "ambiguous_grip"
GREETING = "May you always be beautiful and happy"
GREETING_Y = .925
LIGHT_UP_DURATION = 6.2
CRYSTAL_GROWN = .29
CRYSTAL_BREAK = .56
CRYSTAL_CLEAR = .94
LIGHT_SWEEP_START = 1.15
LIGHT_SWEEP_END = 2.70
LIGHT_LAUNCH = .085
LIGHT_SEED_Y = .815
ICE_LIGHT = (133, 208, 255)
GOLD_LIGHT = (255, 214, 154)
CRYSTAL_REACH = 1.11
SNOW_LANDING_FADE = .075
CRYSTAL_TWIGS = ((.19, .10), (.31, .17), (.47, .26), (.63, .23), (.76, .15), (.88, .09))
RIBBON_TURNS = 5.1
ORNAMENTS = (
    (.29, .78, "snow"), (.33, 3.34, "gold"), (.39, 5.16, "red"),
    (.43, 1.43, "gift"), (.47, 3.89, "snow"), (.51, .39, "gold"),
    (.55, 4.71, "gift"), (.59, 2.04, "red"), (.63, 3.27, "snow"),
    (.68, .73, "gold"), (.72, 5.41, "snow"), (.75, 2.80, "gift"),
    (.79, 4.14, "red"), (.82, 1.39, "snow"), (.85, 5.80, "gift"),
    (.88, 2.42, "gold"), (.91, 3.81, "snow"), (.92, .23, "red"),
)
QUALITY = {
    "low": ((854, 480), 1700, 24),
    "normal": ((2560, 1440), 18600, 30),
    "high": ((3840, 2160), 25800, 40),
}


class MeteorFlight(NamedTuple):
    cue: float
    duration: float
    start: tuple[float, float]
    end: tuple[float, float]
    color: tuple[int, int, int]
    tail: float
    size: float


class FireworkBurst(NamedTuple):
    delay: float
    center: tuple[float, float]
    size: float
    color: tuple[int, int, int]
    core_color: tuple[int, int, int]
    shape: str


class CrystalShards(NamedTuple):
    origins: np.ndarray
    distance: np.ndarray
    breaks: np.ndarray
    lands: np.ndarray
    landing_x: np.ndarray
    landing_y: np.ndarray
    flutter: np.ndarray
    drift: np.ndarray
    bright: np.ndarray
    hue: np.ndarray


FIREWORK_BLOOM = 5.0
FIREWORKS = (
    FireworkBurst(.00, (.218, .280), 1.14, (255, 113, 168), (255, 206, 191), "peony"),
    FireworkBurst(.00, (.802, .250), 1.18, (255, 169, 83), (255, 240, 174), "willow"),
    FireworkBurst(.22, (.105, .160), .81, (124, 170, 255), (206, 234, 255), "ring"),
    FireworkBurst(.36, (.908, .175), .81, (122, 244, 205), (208, 255, 233), "ring"),
    FireworkBurst(.59, (.124, .455), .80, (255, 150, 92), (255, 231, 181), "willow"),
    FireworkBurst(.79, (.903, .405), .88, (200, 128, 255), (245, 198, 255), "peony"),
)
METEOR_CYCLE = 14.8
WISH_CYCLE = 30.0
WISH_CUE = 5.35
WISH_REVEAL = .55
WISH_DURATION = 4.5
WISH_TEXT = "Make a wish"
SKY_METEORS = (
    MeteorFlight(.55, 2.1, (.96, .045), (.22, .35), (184, 214, 255), .20, .64),
    MeteorFlight(2.85, 2.15, (.77, .07), (.055, .40), (211, 185, 254), .19, .58),
    MeteorFlight(8.9, 2.3, (.97, .11), (.19, .47), (187, 216, 250), .21, .68),
    MeteorFlight(11.55, 2.15, (.87, .12), (.09, .43), (253, 187, 218), .20, .74),
)
WISH_METEORS = (
    MeteorFlight(0., 2.85, (.965, .065), (.055, .48), (255, 220, 171), .28, 1.22),
    MeteorFlight(.33, 2.28, (.91, .06), (.18, .33), (199, 219, 255), .22, .74),
    MeteorFlight(.82, 2.42, (.985, .20), (.235, .52), (255, 183, 215), .23, .83),
)

BASE_CENTER_Y = .808
BASE_RINGS = (
    (.324, .050, (161, 219, 255), 80, 1.00),
    (.363, .060, (196, 235, 255), 122, .85),
    (.414, .073, (135, 179, 251), 66, .75),
    (.470, .087, (201, 176, 255), 102, .68),
    (.523, .103, (140, 172, 233), 55, .62),
)


def model_is_ready(path):
    return path.is_file() and zipfile.is_zipfile(path)


def gesture_readiness():
    if any(importlib.util.find_spec(name) is None for name in ("cv2", "mediapipe")):
        return "dependencies"
    return "ready" if model_is_ready(MODEL) else "model"


def prepare_model():
    if model_is_ready(MODEL):
        return
    temporary = None
    try:
        with urllib.request.urlopen(MODEL_URL, timeout=25) as response:
            data = response.read(16_000_001)
        if len(data) > 16_000_000 or not zipfile.is_zipfile(io.BytesIO(data)):
            raise ValueError("Invalid MediaPipe hand landmark model download")
        with tempfile.NamedTemporaryFile(dir=MODEL.parent, suffix=".download", delete=False) as download:
            temporary = Path(download.name)
            download.write(data)
        temporary.replace(MODEL)
    finally:
        if temporary is not None:
            temporary.unlink(missing_ok=True)


def smooth(x):
    return x * x * (3 - 2 * x)


def render_size(size, limit):
    width, height = size
    max_width, max_height = limit
    scale = min(1, math.sqrt(max_width * max_height / (width * height)))
    return max(1, round(width * scale)), max(1, round(height * scale))


def glow_mask(radius, opacity):
    y, x = np.ogrid[-radius:radius + 1, -radius:radius + 1]
    falloff = np.exp(-4 * (x * x + y * y) / (radius * radius))
    return Image.fromarray((opacity * (falloff - math.exp(-4)).clip(0, 1)).astype(np.uint8))


def paste_glow(image, mask, x, y, color):
    half = mask.width // 2
    left, top = round(x) - half, round(y) - half
    image.paste(color, (left, top, left + mask.width, top + mask.height), mask)


def make_ignition_crystal():
    arm = [((0., 0.), (1.10, 0.), 1.0), ((.18, 0.), (.37, .17), .68),
           ((.37, .17), (.37, 0.), .48)]
    for root, length in CRYSTAL_TWIGS:
        for side in (-1, 1):
            branch = length * side
            arm.append(((root, 0.), (root + length * .62, branch * .80), .80))
            if length > .14:
                joint = (root + length * .25, branch * .32)
                arm.append((joint, (root + length * .71, branch * .36), .54))
                arm.append((joint, (root + length * .27, branch * .67), .52))
    gem = ((.84, 0.), (.97, -.052), (1.10, 0.), (.97, .052), (.84, 0.))
    arm.extend((a, b, .72) for a, b in zip(gem, gem[1:]))
    outline = []
    for spoke in range(6):
        turn = -math.pi / 2 + spoke * TAU / 6
        cs, sn = math.cos(turn), math.sin(turn)
        transform = np.array(((cs, sn), (-sn, cs)))
        for start, end, weight in arm:
            outline.append((np.array(start) @ transform, np.array(end) @ transform, weight))
        for radius, weight in ((.115, .84), (.247, .46)):
            corner = np.array((radius, 0.)) @ transform
            next_corner = np.array((radius * .5, radius * math.sqrt(3) / 2)) @ transform
            outline.append((corner, next_corner, weight))

    starts = np.array([start for start, _, _ in outline])
    ends = np.array([end for _, end, _ in outline])
    weights = np.array([weight for _, _, weight in outline])
    lengths = np.linalg.norm(ends - starts, axis=1)
    inner = np.linalg.norm(starts, axis=1)
    outer = np.maximum(inner + .026, np.linalg.norm(ends, axis=1))
    rng = np.random.default_rng(3169)
    count = 340
    sampled = rng.choice(len(outline), size=count, p=lengths / lengths.sum())
    fraction = rng.random((count, 1))
    origins = starts[sampled] + fraction * (ends[sampled] - starts[sampled])
    origins += rng.normal(0, .009, origins.shape)
    distance = np.linalg.norm(origins, axis=1)
    ring_order = np.clip(1 - distance / CRYSTAL_REACH, 0, 1)
    breaks = CRYSTAL_BREAK + ring_order * (CRYSTAL_CLEAR - CRYSTAL_BREAK)
    flutter, drift, bright, hue = rng.random((4, count))
    # Keep nearby fragments roughly in the same lanes, with separate landing positions across the lake.
    lane_order = np.argsort(origins[:, 0] + .20 * (drift - .5))
    landing_x = np.empty(count)
    landing_x[lane_order] = np.linspace(-.98, .98, count)
    landing_y = (rng.uniform(-.065, .057, count) *
                 (.30 + .70 * np.sqrt(1 - landing_x ** 2)))
    height_order = np.clip(.5 - .5 * origins[:, 1] / CRYSTAL_REACH, 0, 1)
    lands = LIGHT_SWEEP_START - .060 + .235 * ring_order + .072 * height_order + rng.uniform(0, .060, count)
    shards = CrystalShards(origins, distance, breaks, lands, landing_x, landing_y, flutter, drift, bright, hue)
    return (starts, ends, weights, inner, outer), shards


def firework_particles(rng, burst):
    count = round(310 * burst.size)
    angle = rng.uniform(0, TAU, count)
    radius = np.sqrt(rng.uniform(.025, 1., count))
    primary = rng.random(count) < .30
    if burst.shape == "ring":
        ring_count = np.count_nonzero(primary)
        radius[primary] = rng.uniform(.77, 1., ring_count)
        angle[primary] = np.linspace(0, TAU, ring_count, endpoint=False) + angle[primary] * .025
    elif burst.shape == "peony":
        radius *= .89 + .11 * np.cos(angle * 6)
    delay = np.where(primary, rng.uniform(0., .12, count), rng.uniform(.06, .72, count))
    shimmer = rng.uniform(0, TAU, count)
    linger = rng.uniform(.60, 1., count)
    gravity = rng.uniform(.46, 1.12, count) * (1.28 if burst.shape == "willow" else .84)
    return np.column_stack((np.cos(angle) * radius, np.sin(angle) * radius, delay, shimmer,
                            linger, gravity, primary))


def make_wish_caption(height, face):
    stroke = max(1, round(height * .00095))
    margin = stroke * 7
    left, top, right, bottom = face.getbbox(WISH_TEXT, stroke_width=stroke)
    image = Image.new("RGBA", (right - left + 2 * margin, bottom - top + 2 * margin))
    xy = (margin - left, margin - top)
    ImageDraw.Draw(image).text(xy, WISH_TEXT, font=face, fill=(255, 180, 109, 184),
                               stroke_width=3 * stroke, stroke_fill=(222, 128, 74, 172))
    image = image.filter(ImageFilter.GaussianBlur(stroke * 2.1))
    ImageDraw.Draw(image).text(xy, WISH_TEXT, font=face, fill=(255, 241, 212, 255),
                               stroke_width=stroke, stroke_fill=(64, 32, 37, 218))
    return image


def font(size, serif=False, chinese=False):
    name = "msyh.ttc" if chinese else ("georgia.ttf" if serif else "segoeui.ttf")
    path = Path(os.environ.get("WINDIR", "C:/Windows")) / "Fonts" / name
    try:
        return ImageFont.truetype(str(path), size)
    except OSError:
        return ImageFont.load_default()


def demo_photos():
    """Render local sample cards so the gallery works with an empty folder."""
    cards = []
    for index, (title, color, highlight) in enumerate((
        ("WINTER LIGHT", (20, 61, 86), (155, 235, 251)),
        ("SILENT NIGHT", (46, 27, 75), (228, 188, 255)),
        ("FIRST SNOW", (24, 66, 64), (175, 241, 219)),
        ("GOLDEN HOUR", (67, 37, 51), (248, 206, 145)),
        ("NORTH STAR", (33, 35, 78), (186, 208, 255)),
    )):
        width, height = 640, 420
        rng = np.random.default_rng(70 + index)
        image = Image.new("RGB", (width, height))
        draw = ImageDraw.Draw(image)
        for y in range(height):
            scale = 0.35 + 0.75 * (y / height)
            draw.line((0, y, width, y), tuple(int(c * scale) for c in color))
        mx, my = 410 - index * 20, 100 + index * 3
        halo = Image.new("RGB", image.size)
        ImageDraw.Draw(halo).ellipse((mx - 54, my - 54, mx + 54, my + 54),
                                    fill=tuple(c // 4 for c in highlight))
        image = ImageChops.add(image, halo.filter(ImageFilter.GaussianBlur(32)))
        draw = ImageDraw.Draw(image)
        for x, y in rng.integers((2, 2), (638, 274), size=(140, 2)):
            draw.point((int(x), int(y)), tuple(int(c * rng.uniform(.4, .9)) for c in highlight))
        draw.ellipse((mx - 24, my - 24, mx + 24, my + 24), fill=highlight)
        for slope in range(3):
            pts = [(0, height)]
            for x in range(0, width + 1, 32):
                y = 220 + slope * 46 + math.sin(x / 118 + slope + index) * 40
                pts.append((x, int(y)))
            pts.append((width, height))
            shade = .82 - .19 * slope
            draw.polygon(pts, fill=tuple(int(c * shade) for c in color))
        for x in rng.integers(0, width, size=37):
            y = int(312 + math.sin(x / 120 + 2 + index) * 27 + rng.integers(-7, 22))
            size = int(rng.integers(12, 43))
            for level in range(3):
                top = y - size + level * size // 4
                foot = top + size // 2
                spread = size * (level + 2) // 9
                draw.polygon(((x, top), (x - spread, foot), (x + spread, foot)),
                             fill=tuple(c // 4 for c in color))
        draw.text((36, 350), title, font=font(28, serif=True), fill=highlight)
        draw.text((37, 389), "DEMO  /  " + str(index + 1).zfill(2), font=font(13), fill=highlight)
        cards.append(image)
    return cards


def photo_paths(folder):
    if not folder.is_dir():
        return []
    return sorted(
        (p for p in folder.iterdir() if p.is_file() and p.suffix.lower() in FORMATS),
        key=lambda p: (p.name.casefold(), p.name),
    )


class PhotoLibrary:
    def __init__(self, folder):
        self.paths = photo_paths(folder)
        self.demo = None if self.paths else demo_photos()
        self.cache = {}

    def __len__(self):
        return len(self.demo) if self.demo is not None else len(self.paths)

    def get(self, index):
        if self.demo is not None:
            return self.demo[index]
        if index not in self.cache:
            path = self.paths[index]
            try:
                with Image.open(path) as source:
                    source.draft("RGB", (1600, 1150))
                    image = ImageOps.exif_transpose(source).convert("RGB")
                    image.thumbnail((2048, 1440), Image.Resampling.LANCZOS)
            except (OSError, ValueError, Image.DecompressionBombError):
                print("Skipped unreadable photo:", path, file=sys.stderr)
                image = Image.new("RGB", (420, 280), (20, 26, 42))
                ImageDraw.Draw(image).text((24, 24), "Photo unavailable", font=font(23), fill="white")
            if len(self.cache) >= 12:
                self.cache.pop(next(iter(self.cache)))
            self.cache[index] = image
        return self.cache[index]


def hand_pose(landmarks, aspect, world_landmarks=None):
    """Recognize finger bends in 3D, with a 2D fallback and image-space pinch check."""
    if len(landmarks) != 21:
        return None
    image = np.asarray([(p.x * aspect, p.y) for p in landmarks], dtype=np.float32)
    if not np.isfinite(image).all():
        return None
    norm = np.linalg.norm
    image_palm = max(norm(image[9] - image[0]), norm(image[17] - image[5]))
    if image_palm < .006:
        return None
    points = image
    if world_landmarks is not None and len(world_landmarks) == 21:
        world = np.asarray([(p.x, p.y, p.z) for p in world_landmarks], dtype=np.float32)
        if np.isfinite(world).all() and norm(world[9] - world[0]) > .003:
            points = world

    roots, joints, second, tips = points[5:21].reshape(4, 4, -1).transpose(1, 0, 2)
    first_bone = joints - roots
    middle_bone = second - joints
    last_bone = tips - second
    first_length = norm(first_bone, axis=1)
    middle_length = norm(middle_bone, axis=1)
    path = first_length + middle_length + norm(last_bone, axis=1)
    reach = norm(tips - roots, axis=1) / np.maximum(path, 1e-6)
    alignment = (first_bone * middle_bone).sum(axis=1) / np.maximum(first_length * middle_length, 1e-8)
    extended = (alignment > .47) & (reach > .76)
    relaxed = (alignment > .18) & (reach > .68)
    bent = (alignment < .26) | (reach < .68)

    palm_axis = points[9] - points[0]
    palm_length = norm(palm_axis)
    palm = max(palm_length, norm(points[17] - points[5]), .001)
    palm_axis = palm_axis / max(palm_length, .001)
    forward = ((tips - roots) @ palm_axis) / palm
    past_knuckle = ((tips - joints) @ palm_axis) / palm
    thumb_axis = points[5] - points[17]
    thumb_axis = thumb_axis - float(thumb_axis @ palm_axis) * palm_axis
    thumbward = float((tips[0] - roots[0]) @ thumb_axis) / (palm * max(norm(thumb_axis), .001))
    index_out = forward[0] > .12 or (thumbward > .22 and past_knuckle[0] > -.19)
    other_fingers_open = np.any(relaxed[1:] & (forward[1:] > .13))
    folded = bent | ((forward < .08) & (past_knuckle < -.075))
    closed_fist = not other_fingers_open and not index_out and np.count_nonzero(folded) >= 3

    open_palm = relaxed.all() and np.count_nonzero(extended) >= 3
    image_gap = norm(image[4] - image[8]) / image_palm
    world_gap = norm(points[4] - points[8]) / palm
    if open_palm and extended[0]:
        touching = image_gap < .25 and world_gap < .28
    else:
        touching = image_gap < (.42 if points is not image else .36) and world_gap < .43
    precise_contact = image_gap < .29 and world_gap < .33 and reach[0] > .49
    if touching and index_out and (other_fingers_open or precise_contact):
        return "pinch"
    if open_palm:
        return "palm"
    if relaxed[:2].all() and extended[:2].any() and not relaxed[2:].any() and bent[2:].any():
        return "zoom"
    if closed_fist:
        if touching and (forward[0] > .075 or (thumbward > .12 and past_knuckle[0] > -.19)):
            return AMBIGUOUS_GRIP
        return "fist"
    if touching and not other_fingers_open:
        return AMBIGUOUS_GRIP
    return None


class GestureLatch:
    def __init__(self, dwell=.09):
        self.dwell = dwell
        self.samples = deque(maxlen=5)
        self.fired = None
        self.last_tracked = self.neutral_since = None

    def update(self, pose, now, tracked=True):
        while self.samples and now - self.samples[0][0] > .26:
            self.samples.popleft()
        if not tracked:
            self.neutral_since = None
            if self.last_tracked is not None and now - self.last_tracked >= .70:
                self.fired = None
                self.samples.clear()
            return None

        self.last_tracked = now
        if pose == AMBIGUOUS_GRIP:
            self.neutral_since = None
            self.samples.append((now, AMBIGUOUS_GRIP))
            return None
        if pose is None:
            if self.neutral_since is None:
                self.neutral_since = now
            if now - self.neutral_since >= .13:
                self.fired = None
                self.samples.clear()
            return None

        self.neutral_since = None
        # Both poses magnify or advance the same photo, so switching between them is not a new action.
        action = "zoom" if pose == "pinch" else pose
        self.samples.append((now, action))
        agrees = [t for t, previous in self.samples if previous == action]
        if (action != self.fired and len(agrees) >= 3
                and len(agrees) * 3 >= len(self.samples) * 2 and now - agrees[0] >= self.dwell):
            self.fired = action
            self.samples.clear()
            return pose
        return None


class TrackedHand(NamedTuple):
    pose: str | None = None
    visible: bool = False
    clipped: bool = False
    needs_border: bool = False
    centered: bool = False
    center: tuple[float, float] = (0., 0.)
    bounds: tuple[float, float, float, float] = (0., 0., 0., 0.)
    palm: float = 0.


def plausible_hand(points):
    """Reject collapsed or implausibly stretched skeletons before voting on a pose."""
    norm = np.linalg.norm
    palm_length = norm(points[9] - points[0])
    across = points[17] - points[5]
    palm_width = norm(across)
    scale = max(palm_length, palm_width)
    if scale < .003 or palm_length < .22 * scale or palm_width < .09 * scale:
        return False
    finger_bones = norm(np.diff(points[5:21].reshape(4, 4, -1), axis=1), axis=2) / scale
    lengths = finger_bones.sum(axis=1)
    roots = ((points[[9, 13]] - points[5]) @ across) / (palm_width ** 2)
    return bool(np.count_nonzero((finger_bones > .026) & (finger_bones < .83)) >= 10
                and np.all((lengths > .17) & (lengths < 1.92))
                and -.20 < roots[0] < roots[1] + .15 < 1.32)


class HandTracker:
    def __init__(self, detector, border_detector, recovery_detector, cv2, mp):
        # Each video detector keeps its ROI in its own frame coordinates.
        self.detector = detector
        self.border_detector = border_detector
        self.recovery_detector = recovery_detector
        self.cv2 = cv2
        self.mp = mp
        self.use_border = False
        self.retry_at = 0
        self.recover_until = 0
        self.search_window = 0
        self.active = TrackedHand()
        self.active_at = -500

    def detect(self, rgb, timestamp):
        aspect = rgb.shape[1] / rgb.shape[0]
        gap = timestamp - self.active_at
        active = self.active if gap < 400 else TrackedHand()
        if active.visible and timestamp < self.recover_until:
            local = self.recover(rgb, active)
            if local.visible and not local.clipped and self.matches(local, active, gap, aspect):
                self.active, self.active_at = local, timestamp
                return local
            self.recover_until = 0

        hand = self.read(rgb, timestamp, self.use_border)
        if not self.matches(hand, active, gap, aspect):
            hand = TrackedHand()
        if (not hand.visible or (hand.clipped and not self.use_border)) and timestamp >= self.retry_at:
            self.retry_at = timestamp + 130
            recovered = self.recover(rgb, active) if active.visible else TrackedHand()
            if recovered.visible and not recovered.clipped and self.matches(recovered, active, gap, aspect):
                hand = recovered
                self.recover_until = timestamp + 240
            else:
                alternate = self.read(rgb, timestamp, not self.use_border)
                if (alternate.visible and (not hand.visible or not alternate.clipped)
                        and self.matches(alternate, active, gap, aspect)):
                    self.use_border = not self.use_border
                    hand = alternate
                elif not active.visible and not hand.visible:
                    hand = self.acquire(rgb)
                    if hand.visible and not hand.clipped:
                        self.recover_until = timestamp + 240
        if hand.needs_border:
            self.use_border = True
        elif hand.centered:
            self.use_border = False
        if hand.visible and not hand.clipped:
            self.active, self.active_at = hand, timestamp
        return hand

    @staticmethod
    def matches(hand, active, gap, aspect):
        if not hand.visible or not active.visible:
            return True
        dx = (hand.center[0] - active.center[0]) * aspect
        dy = hand.center[1] - active.center[1]
        reach = max(.098, .90 * active.palm) + .00050 * gap
        return math.hypot(dx, dy) <= reach

    def recover(self, rgb, active):
        height, width = rgb.shape[:2]
        x0, y0, x1, y1 = active.bounds
        pad = max(.055, (x1 - x0) * .35, (y1 - y0) * height / width * .35)
        left, right = max(0, int((x0 - pad) * width)), min(width, math.ceil((x1 + pad) * width))
        pad_y = pad * width / height
        top, bottom = max(0, int((y0 - pad_y) * height)), min(height, math.ceil((y1 + pad_y) * height))
        if (right - left) * (bottom - top) > .82 * width * height:
            return TrackedHand()
        return self.read_region(rgb, left, top, right, bottom)

    def acquire(self, rgb):
        height, width = rgb.shape[:2]
        windows = ((.175, .04, .825, .92), (.06, .025, .565, .81), (.435, .025, .94, .81))
        left, top, right, bottom = windows[self.search_window]
        self.search_window = (self.search_window + 1) % 3
        return self.read_region(rgb, round(left * width), round(top * height),
                                round(right * width), round(bottom * height))

    def read_region(self, rgb, left, top, right, bottom):
        height, width = rgb.shape[:2]
        if right - left < 32 or bottom - top < 32:
            return TrackedHand()
        crop = np.ascontiguousarray(rgb[top:bottom, left:right])
        image = self.mp.Image(image_format=self.mp.ImageFormat.SRGB, data=crop)
        result = self.recovery_detector.detect(image)
        hand = self.observe(result, (width, height), (crop.shape[1], crop.shape[0]), (left, top))
        hx0, hy0, hx1, hy1 = hand.bounds
        if (left - 4 <= hx0 * width and hx1 * width <= right + 4
                and top - 4 <= hy0 * height and hy1 * height <= bottom + 4):
            return hand
        return TrackedHand()

    def read(self, rgb, timestamp, padded):
        height, width = rgb.shape[:2]
        pad_x, pad_y = 0, 0
        detector = self.detector
        if padded:
            pad_x, pad_y = round(width * .20), round(height * .20)
            rgb = self.cv2.copyMakeBorder(rgb, pad_y, pad_y, pad_x, pad_x, self.cv2.BORDER_CONSTANT,
                                          value=(24, 24, 24))
            detector = self.border_detector
        image = self.mp.Image(image_format=self.mp.ImageFormat.SRGB, data=rgb)
        result = detector.detect_for_video(image, timestamp)
        return self.observe(result, (width, height), (rgb.shape[1], rgb.shape[0]), (-pad_x, -pad_y))

    @staticmethod
    def observe(result, frame, view, offset):
        if not result.hand_landmarks or len(result.hand_landmarks[0]) != 21:
            return TrackedHand()

        landmarks = result.hand_landmarks[0]
        width, height = frame
        image_width, image_height = view
        xs = np.array([(p.x * image_width + offset[0]) / width for p in landmarks])
        ys = np.array([(p.y * image_height + offset[1]) / height for p in landmarks])
        if not (np.isfinite(xs).all() and np.isfinite(ys).all()):
            return TrackedHand()

        margin = min(xs.min(), ys.min(), 1 - xs.max(), 1 - ys.max())
        aspect = width / height
        span = max(np.ptp(xs) * aspect, np.ptp(ys))
        palm = max(math.hypot((xs[9] - xs[0]) * aspect, ys[9] - ys[0]),
                   math.hypot((xs[17] - xs[5]) * aspect, ys[17] - ys[5]))
        clipped = margin < -.025
        needs_border = margin < .055 or span > .66 or palm > .29
        centered = margin > .09 and span < .54 and palm < .23
        world = result.hand_world_landmarks
        world_landmarks = world[0] if world and len(world[0]) == 21 else None
        if not clipped:
            geometry = np.column_stack((xs * aspect, ys))
            if world_landmarks is not None:
                points = np.array([(p.x, p.y, p.z) for p in world_landmarks])
                if np.isfinite(points).all():
                    geometry = points
                else:
                    world_landmarks = None
            if not plausible_hand(geometry):
                return TrackedHand()
        pose = None if clipped else hand_pose(landmarks, image_width / image_height, world_landmarks)
        joints = [0, 5, 9, 13, 17]
        center = (float(xs[joints].mean()), float(ys[joints].mean()))
        bounds = (float(xs.min()), float(ys.min()), float(xs.max()), float(ys.max()))
        return TrackedHand(pose, True, clipped, needs_border, centered, center, bounds, palm)


class Camera(threading.Thread):
    def __init__(self, index, messages):
        super().__init__(daemon=True)
        self.index = index
        self.messages = messages
        self.stopping = threading.Event()
        self.status = "starting"
        self.hand = TrackedHand()

    def run(self):
        capture = None
        try:
            import cv2
            import mediapipe as mp

            if not model_is_ready(MODEL):
                raise FileNotFoundError("hand_landmarker.task")
            vision = mp.tasks.vision
            base_options = mp.tasks.BaseOptions(model_asset_buffer=MODEL.read_bytes())
            options = vision.HandLandmarkerOptions(
                base_options=base_options,
                running_mode=vision.RunningMode.VIDEO,
                num_hands=1,
                min_hand_detection_confidence=.48,
                min_hand_presence_confidence=.48,
                min_tracking_confidence=.50,
            )
            recovery_options = vision.HandLandmarkerOptions(
                base_options=base_options,
                running_mode=vision.RunningMode.IMAGE,
                num_hands=1,
                min_hand_detection_confidence=.50,
                min_hand_presence_confidence=.50,
            )
            capture = cv2.VideoCapture(self.index, cv2.CAP_DSHOW)
            if not capture.isOpened() and not self.stopping.is_set():
                capture.release()
                capture = cv2.VideoCapture(self.index, cv2.CAP_MSMF)
            if not capture.isOpened():
                raise OSError(f"Cannot open camera {self.index}; check privacy settings or device index")
            capture.set(cv2.CAP_PROP_FRAME_WIDTH, 640)
            capture.set(cv2.CAP_PROP_FRAME_HEIGHT, 480)
            capture.set(cv2.CAP_PROP_FPS, 30)
            latch = GestureLatch()
            failures, last_ms = 0, -1
            with (vision.HandLandmarker.create_from_options(options) as detector,
                  vision.HandLandmarker.create_from_options(options) as border_detector,
                  vision.HandLandmarker.create_from_options(recovery_options) as recovery_detector):
                tracker = HandTracker(detector, border_detector, recovery_detector, cv2, mp)
                self.status = "active"
                print("Gesture camera active.")
                while not self.stopping.is_set():
                    start = time.monotonic()
                    valid, frame = capture.read()
                    seen_at = time.monotonic()
                    if not valid:
                        self.hand = TrackedHand()
                        latch.update(None, seen_at, tracked=False)
                        failures += 1
                        if failures >= 20:
                            raise OSError("Camera stopped returning frames")
                        self.stopping.wait(.10)
                        continue
                    failures = 0
                    if frame.shape[1] > 640:
                        frame = cv2.resize(frame, (640, max(1, round(640 * frame.shape[0] / frame.shape[1]))),
                                           interpolation=cv2.INTER_AREA)
                    rgb = cv2.cvtColor(frame, cv2.COLOR_BGR2RGB)
                    last_ms = max(last_ms + 1, int(seen_at * 1000))
                    hand = tracker.detect(rgb, last_ms)
                    self.hand = hand
                    event = latch.update(hand.pose, seen_at, tracked=hand.visible and not hand.clipped)
                    if event:
                        self.messages.put(event)
                    self.stopping.wait(max(0, 1 / 30 - time.monotonic() + start))
        except Exception as exc:
            self.status = "unavailable"
            self.hand = TrackedHand()
            print("Gesture camera unavailable:", exc, file=sys.stderr)
        finally:
            if capture is not None:
                capture.release()


class Scene:
    def __init__(self, size, photos, particle_count, light_interval=DEFAULT_LIGHT_INTERVAL):
        self.photos = photos
        self.light_interval = light_interval
        self.mode = "tree"
        self.selected = 0
        self.manual_wish = False
        self.wish_started = WISH_CUE
        self.spread = self.focus = 0.0
        self.frame_cache = {}
        rng = np.random.default_rng(2441)
        height = .014 + rng.power(1.53, particle_count) * .986
        angle = rng.uniform(0, TAU, particle_count)
        # Put more grains on the tips of the branchlets while retaining a textured interior.
        tier_phase = (height * 7.9 + .12 * np.sin(angle * 3 + height * 4)) % 1
        tier = .75 + .34 * smooth(tier_phase)
        edge_grain = rng.random(particle_count) < .39
        radial = np.where(edge_grain, rng.uniform(.79, 1., particle_count),
                          np.sqrt(rng.uniform(.02, 1., particle_count)))
        branch = 1 + .048 * np.sin(angle * 8 + height * 48) + .038 * np.sin(angle * 13 - height * 69)
        radius = height ** .92 * radial * tier * branch
        twig_glint = np.maximum(0, np.cos(angle * 7 - height * 53)) ** 4
        main_ribbon_points = min(2000, max(600, round(830 * math.sqrt(particle_count / 2400))))
        ribbon_h = np.linspace(.04, 1, main_ribbon_points)
        ribbon_h = np.concatenate((ribbon_h, ribbon_h[::2]))
        ribbon_h[main_ribbon_points:] += .004
        ribbon_a = ribbon_h * TAU * RIBBON_TURNS
        ribbon_a[main_ribbon_points:] += .04
        ribbon_r = ribbon_h ** .92 * .995
        self.tree_h = np.concatenate((height, ribbon_h))
        self.light_height = 1 - self.tree_h
        self.theta = np.concatenate((angle, ribbon_a))
        self.radius = np.concatenate((radius, ribbon_r))
        count = len(self.radius)
        self.spark_phase = rng.uniform(0, TAU, count)
        self.spark_strength = rng.uniform(.40, 1.00, count)
        self.spark_strength[:particle_count] *= np.where(edge_grain, 1.22 + .28 * tier_phase ** 2 + .24 * twig_glint, 1.06)
        self.branch_tips = np.pad(edge_grain * (.30 + .70 * tier_phase), (0, count - particle_count))
        self.is_ribbon = np.arange(count) >= particle_count
        self.ribbons = (slice(particle_count, particle_count + main_ribbon_points),
                        slice(particle_count + main_ribbon_points, count))
        ornament = rng.random(count)
        self.highlight = (ornament < .019) & ~self.is_ribbon
        self.jewels = (ornament < .00125) & ~self.is_ribbon
        self.large_grain = (ornament < .31) & ~self.is_ribbon
        self.tree_only_grain = np.zeros(count, dtype=bool)
        self.tree_only_grain[:particle_count:2] = True
        tint = np.array((
            (216, 238, 255), (185, 221, 249), (160, 208, 248),
            (162, 203, 249), (177, 215, 248), (156, 195, 230),
        ))
        self.colors = tint[np.minimum((self.tree_h * len(tint)).astype(int), len(tint) - 1)]
        self.colors[(ornament > .94) & ~self.is_ribbon] = (210, 182, 244)
        self.colors[self.highlight] = (231, 247, 255)
        self.colors[(ornament < .003) & ~self.is_ribbon] = (255, 230, 195)
        self.colors[self.jewels & (np.arange(count) % 3 == 0)] = (255, 128, 154)
        self.colors[self.is_ribbon] = (158, 203, 236)
        self.cloud = rng.normal(0, 1, (3, count))
        self.cloud = self.cloud / np.maximum(np.linalg.norm(self.cloud, axis=0), .01)
        self.cloud *= rng.uniform(.55, 1, count) ** .58
        self.dispersal_start = .024 + .26 * (.75 * self.tree_h + .25 * self.spark_phase / TAU)
        self.dispersal_span = .82 + .12 * self.tree_h - self.dispersal_start
        self.halo_radius = .52 + .52 * np.abs(self.cloud[0]) ** .70
        self.halo_colors = self.colors.copy()
        self.halo_colors[self.spark_phase < .25] = GOLD_LIGHT
        self.snow = rng.random((156, 6))
        firework_rng = np.random.default_rng(5201)
        self.firework_particles = [firework_particles(firework_rng, burst) for burst in FIREWORKS]
        self.star_outline = []
        for index in range(10):
            angle = index * TAU / 10 - math.pi / 2
            radius = 1 if index % 2 == 0 else .45
            self.star_outline.append((math.cos(angle) * radius, math.sin(angle) * radius))
        dust = rng.uniform(-1, 1, (2450, 3))
        x, y, _ = dust.T
        inside = np.zeros(len(dust), dtype=bool)
        for (ax, ay), (bx, by) in zip(self.star_outline, self.star_outline[1:] + self.star_outline[:1]):
            if ay != by:
                inside ^= ((y > ay) != (y > by)) & (x < ax + (y - ay) * (bx - ax) / (by - ay))
        self.star_dust = dust[inside].tolist()
        self.crystal_outline, self.crystal_shards = make_ignition_crystal()
        self.crystal_rain_end = self.crystal_shards.lands.max() + SNOW_LANDING_FADE
        self.resize(size)

    def resize(self, size):
        self.w, self.h = size
        self.scale = self.h / 640
        self.cx, self.cy = self.w * .50, self.h * .49
        self.landscape = WinterLake(size)
        self.label_font = font(max(12, round(self.h * .023)))
        self.help_font = font(max(12, min(18, round(self.h * .020))), chinese=True)
        greeting = Path(os.environ.get("WINDIR", "C:/Windows")) / "Fonts" / "segoesc.ttf"
        try:
            self.greeting_font = ImageFont.truetype(str(greeting), max(16, round(self.h * .047)))
        except OSError:
            self.greeting_font = font(max(16, round(self.h * .040)), serif=True)
        if isinstance(self.greeting_font, ImageFont.FreeTypeFont):
            text_width = self.greeting_font.getlength(GREETING)
            if text_width > self.w * .89:
                self.greeting_font = self.greeting_font.font_variant(
                    size=max(1, math.floor(self.greeting_font.size * self.w * .89 / text_width)))
        self.wish_caption = make_wish_caption(self.h, self.greeting_font)
        self.snow_glow = glow_mask(max(3, round(self.h * .009)), 45)
        self.ribbon_glow = glow_mask(max(3, round(self.h * .008)), 58)
        self.spark_glow = glow_mask(max(5, round(self.h * .018)), 87)
        self.star_glow = glow_mask(max(12, round(self.h * .088)), 110)
        self.star_inner_glow = glow_mask(max(7, round(self.h * .045)), 95)
        self.ignition_glow = glow_mask(max(4, round(self.h * .027)), 109)
        self.crystal_glow = glow_mask(max(12, round(self.h * .215)), 72)
        self.firework_glow = glow_mask(max(16, round(self.h * .18)), 81)
        self.tree_spark_glow = glow_mask(max(3, round(self.h * .0068)), 65)
        self.base_spark_glow = glow_mask(max(3, round(self.h * .010)), 76)
        self.base_rings, self.base_box, self.base_color, self.base_mask, self.base_dust = self.make_base()
        self.frame_cache.clear()

    def make_base(self):
        h, w = self.h, self.w
        # Cache smooth ring outlines and the pool of light beneath the tree.
        center_y = h * BASE_CENTER_Y
        radius_limit = w * .445
        half_width = max(1, round(min(w * .49, h * .565)))
        half_height = max(1, round(h * .141))
        y, x = np.ogrid[-half_height:half_height + 1, -half_width:half_width + 1]
        pool_rx = max(1, min(radius_limit, h * .37))
        pool_ry = max(1, h * .065)
        pool_distance = (x / pool_rx) ** 2 + (y / pool_ry) ** 2
        opacity = (.21 * np.exp(-pool_distance * 1.2)
                   + .08 * np.exp(-((np.sqrt(pool_distance) - .68) / .43) ** 2))
        outer_radius = min(radius_limit / BASE_RINGS[-1][0], h)
        for rx_ratio, ry_ratio, _, strength, _ in BASE_RINGS:
            rx = max(1, outer_radius * rx_ratio)
            ry = max(1, h * ry_ratio)
            distance = np.abs(np.sqrt((x / rx) ** 2 + (y / ry) ** 2) - 1) * ry
            front = np.clip(.60 + .40 * y / ry, .26, 1.)
            edge = np.exp(-distance ** 2 / (.50 + self.scale * .46) ** 2)
            halo = np.exp(-distance ** 2 / (1.2 + self.scale * 2.5) ** 2)
            opacity += front * (edge * strength / 370 + halo * strength / 1010)

        edge_fade = np.clip((1 - np.abs(x) / half_width) * 11, 0, 1)
        edge_fade = edge_fade * np.clip((1 - np.abs(y) / half_height) * 9, 0, 1)
        mask = Image.fromarray((np.clip(opacity * edge_fade, 0, 1) * 255).astype(np.uint8))
        blend = (.5 + .34 * np.sin(x / max(1, h * .24)) + .12 * y / half_height)
        colors = np.array((104, 151, 231)) + blend[:, :, None] * np.array((71, 22, 21))
        color = Image.fromarray(colors.astype(np.uint8))
        left, top = round(self.cx) - half_width, round(center_y) - half_height
        box = (left, top, left + mask.width, top + mask.height)

        rings = []
        for rx_ratio, ry_ratio, tint, _, speed in BASE_RINGS:
            rx = outer_radius * rx_ratio
            ry = h * ry_ratio
            angles = np.linspace(0, TAU, max(300, round(rx * 1.38)), endpoint=False)
            cosines, sines = np.cos(angles), np.sin(angles)
            rings.append((self.cx + rx * cosines, center_y + ry * sines, angles, sines, tint, speed))

        rng = np.random.default_rng(7729)
        angle = rng.uniform(0, TAU, 168)
        radial = rng.uniform(.16, 1, len(angle)) ** .60
        dust = np.column_stack((angle, radial, rng.uniform(0, TAU, len(angle)), rng.random(len(angle))))
        return rings, box, color, mask, dust.tolist()

    def draw_base(self, image, now, spread, base_light):
        energy = min(1.42, base_light) * (1 - .78 * spread)
        if energy <= .05:
            return
        mask = self.base_mask
        if abs(energy - 1.) > .01:
            mask = mask.point(lambda value: round(min(255, value * energy)))
        image.paste(self.base_color, self.base_box, mask)
        draw = ImageDraw.Draw(image, "RGBA")
        for index, (xs, ys, angles, sines, tint, speed) in enumerate(self.base_rings):
            leading = .5 + .5 * np.cos(angles * 3 - now * speed * 2.2 + index * 1.65)
            secondary = .5 + .5 * np.cos(angles * 7 + now * speed * 1.25 + index)
            front = .48 + .52 * np.clip((sines + 1) / 2, 0, 1)
            power = energy * front * (.17 + .60 * leading ** 5 + .23 * secondary ** 7)
            # Join short native-resolution samples so the bands stay continuous at 1440p.
            step = 8
            stops = np.arange(0, len(xs), step)
            ends = (stops + step) % len(xs)
            ends[-1] = 0
            for x, y, nx, ny, strength in np.column_stack((xs[stops], ys[stops], xs[ends], ys[ends],
                                                            power[stops])).tolist():
                alpha = min(240, round(203 * strength))
                draw.line((x, y, nx, ny), fill=(*tint, alpha), width=1)
                if strength > .63:
                    draw.line((x, y + 1, nx, ny + 1), fill=(*tint, round(alpha * .40)), width=1)
            for bead in range(3 if index < 2 else 2):
                angle = (now * speed * (1 if index % 2 else -1) + index * 1.21 + bead * TAU / 3) % TAU
                point = round(angle / TAU * len(angles)) % len(angles)
                x, y = xs[point], ys[point]
                alpha = min(246, round(230 * front[point] * energy))
                if alpha > 48:
                    paste_glow(image, self.base_spark_glow, x, y, tint)
                    r = max(1, round(self.scale * .68))
                    draw.ellipse((x - r, y - r, x + r, y + r), fill=(*tint, alpha))
                    draw.point((x, y), fill=(244, 248, 255, alpha))
                    direction = 1 if index % 2 else -1
                    spacing = max(2, len(angles) // 130)
                    for trail in (1, 2, 3):
                        tail = (point + trail * spacing * direction) % len(angles)
                        draw.point((xs[tail], ys[tail]), fill=(*tint, round(alpha * (.69 - .16 * trail))))
        for angle, radial, phase, size in self.base_dust:
            turn = angle + now * .105
            x = self.cx + math.cos(turn) * radial * min(self.w * .43, self.h * .50)
            y = self.h * BASE_CENTER_Y + math.sin(turn) * radial * self.h * .108
            twinkle = (.5 + .5 * math.sin(now * 1.8 + phase)) ** 3
            alpha = min(220, round((.09 + .66 * twinkle) * energy * (70 + size * 146)))
            tint = (185, 220, 255) if size < .76 else (232, 211, 254)
            draw.point((x, y), fill=(*tint, alpha))
            if size > .89 and alpha > 118:
                draw.point((x + 1, y), fill=(*tint, round(alpha * .55)))

    def build_phase(self, now):
        if not self.light_interval:
            return 3.
        duration = min(LIGHT_UP_DURATION, self.light_interval - .55)
        return (now % self.light_interval) * 3 / duration

    @staticmethod
    def light_sweep(phase):
        return max(0., min(1., (phase - LIGHT_SWEEP_START) / (LIGHT_SWEEP_END - LIGHT_SWEEP_START)))

    @classmethod
    def light_front(cls, phase):
        sweep = cls.light_sweep(phase)
        travel = max(0., (sweep - LIGHT_LAUNCH) / (1 - LIGHT_LAUNCH))
        return travel ** 1.36

    def lighting(self, now, spread, phase=None):
        """Light the base first, then sweep up the branches and finish at the star."""
        if not self.light_interval or spread >= .995:
            return 1., 1., 1.
        phase = self.build_phase(now) if phase is None else phase
        tree_weight = 1 - spread
        if phase >= 3:
            fade = smooth(max(0., ((now % self.light_interval) - (self.light_interval - .42)) / .42))
            dim = 1 - .965 * tree_weight * fade
            return dim, dim, dim

        rise = smooth(max(0., min(1., (phase - LIGHT_SWEEP_START) / .15)))
        base = .035 + .965 * rise + .65 * rise * math.exp(-((phase - LIGHT_SWEEP_START - .12) / .13) ** 2)
        front = self.light_front(phase)
        settled = smooth(min(1., max(0., (phase - LIGHT_SWEEP_END) / .21)))
        ahead = front - self.light_height + .085 * settled
        lit = smooth(np.clip(ahead / .072, 0, 1))
        crest = lit * np.exp(-((ahead - .048) / .044) ** 2)
        branches = .009 + .991 * lit + .92 * crest * (1 - settled)
        branches[self.is_ribbon] += .62 * crest[self.is_ribbon] * (1 - settled)
        star_rise = smooth(min(1., max(0., (phase - (LIGHT_SWEEP_END - .10)) / .18)))
        star = .025 + .975 * star_rise + .24 * star_rise * math.exp(-((phase - (LIGHT_SWEEP_END + .04)) / .12) ** 2)
        return (spread + tree_weight * branches, spread + tree_weight * base,
                spread + tree_weight * star)

    def light_head_point(self, now, phase):
        sweep = self.light_sweep(phase)
        front = self.light_front(phase)
        height = max(.014, 1 - front)
        angle = height * TAU * RIBBON_TURNS + now * .49
        radius = height ** .92 * .995
        depth = math.sin(angle) * radius
        x = self.cx + math.cos(angle) * radius * (1 + .13 * depth) * self.h * .35
        y = self.cy + (height - .53) * self.h * .65 + depth * self.h * .052
        launch = smooth(min(1., sweep / LIGHT_LAUNCH))
        x = self.cx + (x - self.cx) * launch
        y = self.h * LIGHT_SEED_Y + (y - self.h * LIGHT_SEED_Y) * launch
        dock = smooth(max(0., (front - .88) / .12))
        return x + (self.cx - x) * dock, y + (self.cy - self.h * .363 - y) * dock

    def draw_ignition_ribbon(self, draw, points, tint, strength):
        # Widen and brighten the newest samples, then taper to a fine thread.
        width = max(2, round(self.scale * 2.8))
        for index, (start, end) in enumerate(zip(points, points[1:])):
            fade = (1 - index / (len(points) - 1)) ** 1.58
            path = (*start, *end)
            draw.line(path, fill=(*tint, round(94 * strength * fade)),
                      width=max(1, round(width * fade)))
            draw.line(path, fill=(239, 249, 255, round(215 * strength * fade)), width=1)

    def draw_ignition_glint(self, image, draw, x, y, tint, strength):
        paste_glow(image, self.ignition_glow, x, y, tuple(round(c * strength) for c in tint))
        radius = max(1., self.h * .0030)
        draw.ellipse((x - radius, y - radius, x + radius, y + radius),
                     fill=(254, 251, 236, round(250 * strength)))
        radius_x = radius * 2.5
        draw.line((x - radius_x, y, x + radius_x, y), fill=(*tint, round(176 * strength)), width=1)

    def draw_ignition_crystal(self, image, draw, phase, strength):
        h = self.h
        center = np.array((self.cx, h * .443))
        radius = min(h * .169, self.w * .38)
        lean = .17 * smooth(min(1., phase / CRYSTAL_GROWN)) - .12
        cs, sn = math.cos(lean), math.sin(lean)
        transform = radius * np.array(((cs, sn), (-sn, cs)))
        if phase < CRYSTAL_CLEAR:
            growth = smooth(min(1., phase / CRYSTAL_GROWN))
            dissolve = max(0., (phase - CRYSTAL_BREAK) / (CRYSTAL_CLEAR - CRYSTAL_BREAK))
            extent = CRYSTAL_REACH * min(growth, 1 - dissolve)
            light = growth ** .42 * (1 - dissolve) * strength
            halo = self.crystal_glow.point(lambda opacity: round(opacity * light))
            core = self.ignition_glow.point(lambda opacity: round(opacity * light))
            paste_glow(image, halo, *center, (86, 131, 214))
            paste_glow(image, core, *center, (170, 224, 255))

            starts, ends, weights, inner, outer = self.crystal_outline
            drawn = np.clip((extent - inner) / (outer - inner), 0, 1)
            subset = drawn > 0
            starts, ends = starts[subset], ends[subset]
            tips = starts + (ends - starts) * drawn[subset, None]
            coords = np.column_stack((starts @ transform + center, tips @ transform + center))
            widths = weights[subset]
            pulse = .84 + .16 * np.cos(phase * 23 - inner[subset] * 12)
            for path, weight, shimmer, reach in zip(coords.tolist(), widths, pulse, inner[subset]):
                edge = (158, 147, 255) if reach > .57 else ICE_LIGHT
                opacity = light * shimmer * (.50 + .50 * weight)
                draw.line(path, fill=(*edge, round(123 * opacity)),
                          width=max(2, round(self.scale * (1.6 + weight * 1.3))))
                draw.line(path, fill=(225, 246, 255, round(246 * opacity)),
                          width=max(1, round(self.scale * (.45 + weight * .64))))
            if extent > 1.03:
                for spoke in range(6):
                    turn = -math.pi / 2 + spoke * TAU / 6
                    x, y = np.array((math.cos(turn), math.sin(turn))) @ transform + center
                    twinkle = (.5 + .5 * math.cos(phase * 26 - spoke * .84)) ** 2
                    power = twinkle * light
                    if power > .22:
                        tint = (186, 172, 255) if spoke % 2 else (169, 220, 255)
                        mask = self.snow_glow.point(lambda opacity: round(opacity * power))
                        paste_glow(image, mask, x, y, tint)

        origins, distance, breaks, lands, landing_x, landing_y, flutter, drift, bright, hue = self.crystal_shards
        points = origins @ transform + center
        waiting = (phase < breaks) & (bright > .73)
        grow_reach = CRYSTAL_REACH * smooth(min(1., phase / CRYSTAL_GROWN))
        for x, y, position, shimmer, tint in np.column_stack((
                points[waiting], distance[waiting],
                flutter[waiting], hue[waiting])).tolist():
            if position > grow_reach:
                continue
            power = (.5 + .5 * math.sin(phase * 25 + shimmer * TAU)) ** 3 * strength
            if power < .08:
                continue
            color = (202, 187, 255) if tint < .25 else (213, 244, 255)
            width = max(1., self.scale * (1 + 1.8 * power))
            draw.polygon((x, y - width * 1.4, x + width, y, x, y + width * 1.4, x - width, y),
                         fill=(*color, round(245 * power)))
            if power > .76:
                draw.point((x, y), fill=(255, 252, 240, round(247 * power)))

        falling = (phase >= breaks) & (phase < lands + SNOW_LANDING_FADE)
        if not np.any(falling):
            return
        origin_x, origin_y = points[falling].T
        arrival = lands[falling]
        age = np.clip((phase - breaks[falling]) / (arrival - breaks[falling]), 0, 1)
        sink = age * (.87 + .13 * age)
        target_x = self.cx + landing_x[falling] * min(h * .396, self.w * .43)
        target_y = h * (LIGHT_SEED_Y + landing_y[falling])
        wind = np.sin(TAU * (age * (.95 + .48 * drift[falling]) + flutter[falling]))
        x = origin_x + (target_x - origin_x) * smooth(age)
        x += h * (.018 + .043 * drift[falling]) * np.sin(math.pi * age) * wind
        y = origin_y + (target_y - origin_y) * sink
        removal = 1 - smooth(np.clip((phase - arrival) / SNOW_LANDING_FADE, 0, 1))
        shimmer = .58 + .42 * np.sin(phase * 34 + flutter[falling] * TAU) ** 4
        alpha = strength * removal * shimmer * (.58 + .42 * bright[falling])
        for sx, sy, power, tint, luster in np.column_stack((x, y, alpha, hue[falling], bright[falling])).tolist():
            color = GOLD_LIGHT if tint < .12 else ((199, 176, 255) if tint < .37 else (194, 233, 255))
            if luster > .93 and power > .68:
                mask = self.snow_glow.point(lambda opacity: round(opacity * power))
                paste_glow(image, mask, sx, sy, color)
                size = max(1.2, self.scale * 1.65)
                draw.polygon((sx, sy - 1.5 * size, sx + size, sy,
                              sx, sy + 1.5 * size, sx - size, sy),
                             fill=(*color, round(218 * power)))
            elif luster > .64:
                size = max(.72, self.scale * (.37 + .65 * power))
                draw.ellipse((sx - size, sy - size, sx + size, sy + size),
                             fill=(*color, round(252 * power)))
            else:
                draw.point((sx, sy), fill=(*color, round(248 * power)))

    def draw_light_head(self, image, now, phase, spread):
        visibility = 1 - smooth(min(1., spread / .18))
        if phase >= LIGHT_SWEEP_END or visibility <= 0:
            return
        draw = ImageDraw.Draw(image, "RGBA")
        ripple = (phase - LIGHT_SWEEP_START) / .25
        if 0 <= ripple < 1:
            rx = self.h * (.025 + .225 * smooth(ripple))
            ry = self.h * (.005 + .034 * ripple)
            y = self.h * LIGHT_SEED_Y
            ellipse = (self.cx - rx, y - ry, self.cx + rx, y + ry)
            power = visibility * (1 - ripple) ** 1.4
            draw.arc(ellipse, 190, 355, fill=(*ICE_LIGHT, round(86 * power)), width=1)
            draw.arc(ellipse, 8, 172, fill=(*GOLD_LIGHT, round(112 * power)),
                     width=max(1, round(self.scale * .73)))
        if 0 < phase < self.crystal_rain_end:
            self.draw_ignition_crystal(image, draw, phase, visibility)
        if phase < LIGHT_SWEEP_START:
            return

        sweep = self.light_sweep(phase)
        strength = smooth(min(1., (phase - LIGHT_SWEEP_START) / .095))
        strength *= (1 - smooth(max(0., (sweep - .91) / .09))) * visibility
        tail_phase = min(phase - LIGHT_SWEEP_START, .31)
        points = [self.light_head_point(now, phase - tail_phase * i / 45) for i in range(46)]
        self.draw_ignition_ribbon(draw, points, ICE_LIGHT, strength)
        for index in range(2, len(points), 2):
            x, y = points[index]
            age = index / len(points)
            dust = math.sin(index * 2.37 + phase * 14) * self.h * .017 * age
            shine = strength * (1 - age) * (.70 + .30 * math.sin(index * 2 + phase * 26))
            tint = GOLD_LIGHT if index % 6 == 0 else ICE_LIGHT
            draw.point((x - dust * .56, y + abs(dust)), fill=(*tint, round(236 * shine)))
        self.draw_ignition_glint(image, draw, *points[0], ICE_LIGHT, strength)

    def draw_ornaments(self, image, now, phase, spread, light):
        if spread >= .27:
            return
        draw = ImageDraw.Draw(image, "RGBA")
        front = self.light_front(phase)
        items = []
        for up, start, kind in ORNAMENTS:
            angle = start + now * .49
            ring = up ** .92 * .88
            depth = math.sin(angle) * ring
            if depth < -.065:
                continue
            revealed = (1. if phase >= 3. else
                        smooth(max(0., min(1., (front - (1 - up)) / .105))))
            strength = (1 - smooth(spread / .27)) * revealed * min(1., light) * min(1., .58 + depth * 1.0)
            if strength < .10:
                continue
            x = self.cx + math.cos(angle) * ring * (1 + depth * .13) * self.h * .35
            y = self.cy + (up - .53) * self.h * .65 + depth * self.h * .052
            size = max(3., self.h * (.0128 + up * .0036) * (.83 + .20 * depth))
            items.append((depth, x, y, size, strength, kind))
        for _, x, y, size, power, kind in sorted(items):
            alpha = round(239 * power)
            if kind == "snow":
                self.draw_snowflake(draw, x, y, size * 1.13, min(250, round(alpha * 1.17)), now * .14)
            elif kind == "gift":
                gold = (255, 222, 148, alpha)
                draw.line((x, y - size * 1.33, x, y - size * .52), fill=(219, 229, 245, alpha // 2))
                draw.polygon(((x - size * .73, y - size * .43), (x + size * .44, y - size * .43),
                              (x + size * .44, y + size * .70), (x - size * .73, y + size * .70)),
                             fill=(220, 59, 83, alpha))
                draw.polygon(((x + size * .44, y - size * .43), (x + size * .78, y - size * .67),
                              (x + size * .78, y + size * .42), (x + size * .44, y + size * .70)),
                             fill=(140, 35, 66, alpha))
                draw.polygon(((x - size * .73, y - size * .43), (x - size * .40, y - size * .68),
                              (x + size * .78, y - size * .67), (x + size * .44, y - size * .43)),
                             fill=(255, 120, 133, alpha))
                line = max(1, round(size * .16))
                draw.line((x - size * .73, y + size * .04, x + size * .42, y + size * .04), fill=gold, width=line)
                draw.line((x - size * .16, y - size * .48, x - size * .16, y + size * .69), fill=gold, width=line)
                draw.arc((x - size * .57, y - size * .94, x, y - size * .49), 163, 344, fill=gold, width=1)
                draw.arc((x - size * .13, y - size * .99, x + size * .39, y - size * .49), 204, 365, fill=gold, width=1)
            else:
                color = (243, 179, 77) if kind == "gold" else (226, 72, 98)
                radius = size * .49
                draw.line((x, y - size * 1.02, x, y - radius), fill=(241, 230, 201, alpha // 2))
                draw.ellipse((x - radius, y - radius, x + radius, y + radius), fill=(*color, alpha))
                draw.arc((x - radius * .73, y - radius * .79, x + radius * .62, y + radius * .70),
                         193, 288, fill=(255, 246, 207, alpha), width=max(1, round(size * .1)))

    @staticmethod
    def draw_snowflake(draw, x, y, radius, alpha, turn):
        tint = (207, 240, 255, alpha)
        width = max(1, round(radius * .083))
        for arm in range(6):
            angle = turn + arm * TAU / 6
            dx, dy = math.cos(angle), math.sin(angle)
            draw.line((x, y, x + dx * radius, y + dy * radius), fill=tint, width=width)
            jx, jy = x + dx * radius * .63, y + dy * radius * .63
            for fork in (-.64, .64):
                end = angle - fork
                draw.line((jx, jy, jx + math.cos(end) * radius * .33, jy + math.sin(end) * radius * .33),
                          fill=tint, width=1)
        draw.point((x, y), fill=(251, 249, 255, alpha))

    def action(self, action):
        if action == "wish":
            self.manual_wish = True
        elif action == "fist" or (action == "toggle" and self.mode != "tree"):
            self.mode = "tree"
        elif action == "toggle" or (action == "palm" and self.mode == "tree"):
            self.mode = "gallery"
        elif action in ("pinch", "zoom"):
            if self.mode == "focus":
                self.selected = (self.selected + 1) % len(self.photos)
            self.mode = "focus"
        elif action in ("next", "previous"):
            self.selected = (self.selected + (1 if action == "next" else -1)) % len(self.photos)
            if self.mode == "tree":
                self.mode = "gallery"

    def card(self, index, width, height, full=False):
        width, height = max(18, width), max(18, height)
        key = (index, width, height, full)
        if key not in self.frame_cache:
            source = self.photos.get(index)
            card = Image.new("RGB", (width, height), (234, 227, 214))
            margin = max(2, round(width * .024))
            inner = (width - margin * 2, height - margin * 3)
            photo = ImageOps.contain(source, inner, Image.Resampling.LANCZOS) if full else ImageOps.fit(source, inner)
            if full:
                ImageDraw.Draw(card).rectangle((margin, margin, width - margin - 1,
                                               height - margin * 2 - 1), fill=(10, 15, 25))
            card.paste(photo, ((width - photo.width) // 2, margin + (inner[1] - photo.height) // 2))
            if len(self.frame_cache) > 90:
                self.frame_cache.clear()
            self.frame_cache[key] = card
        return self.frame_cache[key]

    def draw_gallery(self, image, now, spread, focus):
        if spread < .012:
            return
        w, h = self.w, self.h
        count = min(7, len(self.photos))
        offset = .42 if count == 2 else 0
        ordered = sorted(range(count), key=lambda i: math.cos(i * TAU / count + offset))
        strength = spread * (1 - .68 * focus)
        for slot in ordered:
            angle = slot * TAU / count + offset
            front = (1 + math.cos(angle)) * .5
            card_index = (self.selected + slot) % len(self.photos)
            width = round(h * (.145 + front * .092) * (.5 + .5 * spread))
            height = round(width * .76)
            card = self.card(card_index, width, height).convert("RGBA")
            card.putalpha(round(255 * strength * (.8 + .2 * front)))
            card = card.rotate(-13 * math.sin(angle) + math.sin(now * 1.4 + angle) * 2,
                               Image.Resampling.BICUBIC, expand=True)
            x = self.cx + math.sin(angle) * min(w * .36, h * .62) * spread
            wave = -.17 * math.cos(angle * 2) - .11 * math.cos(angle)
            y = self.cy + h * (wave * spread + .10 + math.sin(now * 1.3 + angle) * .018)
            image.paste(card, (round(x - card.width / 2), round(y - card.height / 2)), card)
        if focus > .01:
            source = self.photos.get(self.selected)
            zoom = .8 + .2 * focus
            available_width, available_height = min(w * .68, h * .95), h * .68
            fit = min(available_width / source.width, available_height / source.height) * zoom
            width = max(round(h * .20), round(source.width * fit))
            height = max(round(h * .18), round(source.height * fit))
            card = self.card(self.selected, width, height, full=True).convert("RGBA")
            card.putalpha(round(focus * 255))
            shade = 150 / 255 * focus
            levels = [round(value * (1 - shade) + channel * shade)
                      for channel in (2, 6, 16) for value in range(256)]
            image = image.point(levels)
            image.paste(card, (round(self.cx - width / 2), round(self.cy - height / 2)), card)
        draw = ImageDraw.Draw(image, "RGBA")
        draw.text((round(self.cx), round(h * .927)), f"{self.selected + 1:02}  /  {len(self.photos):02}",
                  fill=(224, 229, 247, round(230 * spread)), font=self.label_font, anchor="mm")
        return image

    def draw_sky(self, image, now, focus):
        if self.manual_wish:
            self.wish_started = now
            self.manual_wish = False
        elapsed = now - self.wish_started
        start = self.wish_started + max(0, math.floor(elapsed / WISH_CYCLE)) * WISH_CYCLE
        wish_age = now - start
        reveal_age = now - (start + WISH_REVEAL)
        intensity = 1 - .68 * focus
        draw = ImageDraw.Draw(image, "RGBA")
        for burst, particles in zip(FIREWORKS, self.firework_particles):
            bloom = reveal_age - burst.delay
            if 0 <= bloom < FIREWORK_BLOOM:
                self.draw_firework(image, draw, burst, particles, bloom, intensity)
        phase = now % METEOR_CYCLE
        for flight in SKY_METEORS:
            self.draw_meteor(image, draw, flight, phase - flight.cue, intensity)
        for flight in WISH_METEORS:
            self.draw_meteor(image, draw, flight, wish_age - flight.cue, intensity)
        if 0 <= reveal_age and wish_age < WISH_DURATION:
            self.draw_wish_caption(image, reveal_age, wish_age, intensity)

    def draw_firework(self, image, draw, burst, particles, bloom, intensity):
        w, h = self.w, self.h
        cx, cy = w * burst.center[0], h * burst.center[1]
        wash = math.exp(-bloom * 1.73) * intensity
        if wash > .03:
            mask = self.firework_glow.point(lambda value: round(value * wash))
            paste_glow(image, mask, cx, cy, burst.color)
        flash = max(0., 1 - bloom / .28) ** 2 * intensity
        if flash > .06:
            mask = self.spark_glow.point(lambda value: round(value * flash))
            paste_glow(image, mask, cx, cy, burst.core_color)
            arm = h * (.010 + .019 * (1 - flash))
            light = (*burst.core_color, round(234 * flash))
            draw.line((cx - arm, cy, cx + arm, cy), fill=light, width=1)
            draw.line((cx, cy - arm, cx, cy + arm), fill=light, width=1)

        radius = min(h * .257, w * .164) * burst.size
        ux, uy, delays, shimmer, linger, pull, spokes = particles.T
        life = bloom - delays + .13 * spokes
        lifespan = np.minimum(FIREWORK_BLOOM - delays, FIREWORK_BLOOM * linger)
        keep = (life > 0) & (life < lifespan)
        life, phases = life[keep], shimmer[keep]
        primary = spokes[keep]
        travel = 1 - np.exp(-life * 1.64)
        tail_time = np.maximum(0, life - (.32 + life * .075))
        tail_travel = 1 - np.exp(-tail_time * 1.64)
        flicker = np.maximum(0, np.sin(life * (7.5 + phases) + phases * 5.2)) ** 6
        fade = (1 - life / lifespan[keep]) ** .55 * np.minimum(1, life * 13) * intensity
        opening = np.exp(-life * .55)
        glint = fade * (.50 + .69 * flicker + .23 * opening)
        trails = fade * (.11 + opening * (.55 + .54 * primary))
        gravity = h * .0057 * pull[keep]
        dx, dy = ux[keep] * radius, uy[keep] * radius * .92
        xs = cx + dx * travel
        ys = cy + dy * travel + gravity * life ** 2
        tails_x = cx + dx * tail_travel
        tails_y = cy + dy * tail_travel + gravity * tail_time ** 2
        spark_size = max(1, round(self.scale))
        for x, y, tx, ty, tone, flashiness, trail, lead in np.column_stack(
                (xs, ys, tails_x, tails_y, glint, flicker, trails, primary)).tolist():
            if trail > .14:
                draw.line((tx, ty, x, y), fill=(*burst.color, min(250, round(264 * trail))),
                          width=spark_size + 1 if lead else 1)
                if lead and trail > .29:
                    draw.line(((x + tx) / 2, (y + ty) / 2, x, y),
                              fill=(*burst.core_color, round(210 * trail)), width=1)
            draw.point((x, y), fill=(*burst.core_color, min(255, round(245 * tone))))
            if flashiness > .57 and tone > .24:
                arm = spark_size + round(spark_size * tone * 1.5)
                edge = (*burst.color, min(235, round(208 * tone)))
                draw.line((x - arm, y, x + arm, y), fill=edge, width=1)
                draw.line((x, y - arm, x, y + arm), fill=edge, width=1)
                core = max(.6, self.scale * .53)
                draw.ellipse((x - core, y - core, x + core, y + core),
                             fill=(255, 249, 235, min(255, round(319 * tone))))

    def draw_wish_caption(self, image, reveal_age, wish_age, intensity):
        caption = self.wish_caption
        grow = min(1., reveal_age / .45)
        zoom = min(self.w * .29 / caption.width, 1 + .46 * math.sin(grow * math.pi) * (1 - grow)
                   - .30 * (1 - grow) ** 2)
        size = (max(1, round(caption.width * zoom)), max(1, round(caption.height * zoom)))
        caption = caption.resize(size, Image.Resampling.BICUBIC)
        strength = min(.58 + 2.2 * reveal_age, 1., (WISH_DURATION - wish_age) * 1.3) * intensity
        mask = caption.getchannel("A").point(lambda value: round(value * strength))
        x = round(self.w * .82 - caption.width / 2)
        y = round(self.h * (.56 + .014 * (1 - grow) ** 2) - caption.height / 2)
        image.paste(caption, (x, y), mask)

    def draw_meteor(self, image, draw, flight, age, intensity):
        if age <= 0 or age >= flight.duration:
            return
        t = age / flight.duration
        power = smooth(min(1., t / .11)) * smooth(min(1., (1 - t) / .14)) * intensity
        x0, y0 = flight.start
        x1, y1 = flight.end
        dx, dy = (x1 - x0) * self.w, (y1 - y0) * self.h
        x, y = x0 * self.w + t * dx, y0 * self.h + t * dy
        tail = min(flight.tail, t + .025)
        color = flight.color
        core = tuple(round(channel + (255 - channel) * .64) for channel in color)
        width = max(1, round(self.scale * flight.size * 2.25))
        for segment in range(24, 0, -1):
            a, b = segment / 24, (segment - 1) / 24
            strength = power * (1 - b) ** 1.63
            line = (x - a * tail * dx, y - a * tail * dy, x - b * tail * dx, y - b * tail * dy)
            draw.line(line, fill=(*color, round(80 * strength)), width=width * 3)
            draw.line(line, fill=(*core, round(236 * strength)), width=max(1, round(width * (1 - b * .76))))
        for index, distance in enumerate((.08, .18, .30, .44, .60, .77)):
            shimmer = .64 + .36 * math.sin(age * 15 + index * 4.2)
            drift = self.h * .0035 * math.sin(age * 2.7 + index * 2.6) * (1 + distance)
            sx = x - dx * tail * distance
            sy = y - dy * tail * distance + drift
            draw.point((sx, sy), fill=(*color, round(213 * power * shimmer * (1 - distance))))
        radius = max(1, round(self.scale * flight.size * 1.45))
        halo = tuple(round(c * max(.3, power)) for c in color)
        if power > .12:
            paste_glow(image, self.spark_glow if flight.size > 1 else self.snow_glow, x, y, halo)
        draw.ellipse((x - radius, y - radius, x + radius, y + radius), fill=(*core, round(250 * power)))

    def draw_camera_help(self, image, status, hand):
        labels = {
            "disabled": "摄像头已关闭 · 空格展开照片，Enter 放大",
            "dependencies": "手势未安装 · 先运行 Setup-Gestures.cmd，再重启预览",
            "model": "缺少手部模型 · 运行 Setup-Gestures.cmd 下载",
            "starting": "正在启动摄像头…",
            "unavailable": "摄像头打不开 · 检查相机权限和占用情况",
            "active": "摄像头已开启 · 张手展开，捏合或比 V 放大，握拳回到树",
        }
        poses = {"palm": "已识别：张手", "pinch": "已识别：捏合", "zoom": "已识别：V 手势", "fist": "已识别：握拳"}
        poses[AMBIGUOUS_GRIP] = "握拳或捏合未分清 · 捏合时让指尖在掌外相碰"
        caption = labels[status]
        if status == "active":
            if hand.clipped or (hand.needs_border and not hand.pose):
                caption = "手太近或贴边 · 让指尖和手腕都入镜"
            elif hand.visible:
                caption = poses.get(hand.pose, caption)
            else:
                caption = "摄像头已开启 · 请把单手放在画面中央"
        caption = caption + "   ·   W 许愿"
        draw = ImageDraw.Draw(image, "RGBA")
        left = max(12, round(self.w * .022))
        top = 26 if self.h < 580 else self.h - 11
        _, y0, x1, y1 = draw.textbbox((left, top), caption, font=self.help_font, anchor="ls")
        draw.rounded_rectangle((left - 8, y0 - 6, x1 + 8, y1 + 6), radius=7, fill=(6, 9, 20, 206))
        draw.text((left, top), caption, font=self.help_font, fill=(226, 235, 250, 236), anchor="ls")

    def render(self, now, dt):
        self.spread += ((self.mode != "tree") - self.spread) * (1 - math.exp(-4.2 * dt))
        self.focus += ((self.mode == "focus") - self.focus) * (1 - math.exp(-6.6 * dt))
        spread, focus = smooth(self.spread), smooth(self.focus)
        w, h = self.w, self.h
        image = self.landscape.render(now)
        draw = ImageDraw.Draw(image)
        self.draw_sky(image, now, focus)
        phase = self.build_phase(now)
        branches, base_light, star_light = self.lighting(now, spread, phase)
        self.draw_base(image, now, spread, base_light * .82)
        for px, py, pace, flake_phase, size, tint in self.snow:
            y = (py + now * (.008 + .021 * pace)) % 1 * h
            x = (px + .018 * math.sin(now * .63 + flake_phase * 23)) % 1 * w
            brightness = int(37 + 110 * (.5 + .5 * math.sin(now * .9 + flake_phase * 40)))
            color = (brightness, brightness * 3 // 4, brightness * 3 // 5) if tint > .88 else (
                brightness * 4 // 5, brightness * 9 // 10, brightness)
            if size > .76:
                r = max(1, round(size * self.scale * 1.45))
                paste_glow(image, self.snow_glow, x, y, color)
                draw.ellipse((x - r, y - r, x + r, y + r), color)
            else:
                draw.point((x, y), color)

        twirl = self.theta + now * .49
        z = np.sin(twirl) * self.radius
        cosine = np.cos(twirl)
        x = cosine * self.radius
        perspective = 1 + z * .13
        tree_x = x * perspective * h * .35
        tree_y = (self.tree_h - .53) * h * .65 + z * h * .052
        depth = z
        grain_colors = self.colors
        if spread > 0:
            blend = smooth(np.clip((spread - self.dispersal_start) / self.dispersal_span, 0, 1))
            swing = 4 * blend * (1 - blend)
            turn = self.spark_phase + now * .17 + .74 * swing * (.6 + self.cloud[2])
            orbit_x, orbit_y = np.cos(turn), np.sin(turn)
            cloud_x = orbit_x * self.halo_radius * min(w * .46, h * .79)
            cloud_y = (orbit_y * self.halo_radius * .385 + .09 * self.cloud[1]) * h
            cloud_y -= (.090 + .036 * orbit_x) * h * swing
            tree_x = tree_x + (cloud_x - tree_x) * blend
            tree_y = tree_y + (cloud_y - tree_y) * blend
            depth = z + (orbit_y * self.halo_radius - z) * blend
            grain_colors = self.colors + (self.halo_colors - self.colors) * blend[:, None]
        xs = np.rint(self.cx + tree_x).astype(np.int32)
        ys = np.rint(self.cy + tree_y).astype(np.int32)
        flow = .5 + .5 * np.sin(self.tree_h * 31 - now * 3.5 + self.spark_phase * .26)
        twinkle = .58 + .42 * np.square(np.square(np.sin(now * 1.8 + self.spark_phase)))
        cosine_sq = cosine * cosine
        rim = cosine_sq * cosine_sq * np.abs(cosine) * self.branch_tips * (1 - spread)
        bright = self.spark_strength * twinkle * (1.08 + .29 * depth + .43 * flow + .61 * rim)
        bright[self.is_ribbon] *= .76 + .24 * spread
        bright *= branches * (1 - .46 * focus)
        bright[self.tree_only_grain] *= 1 - spread
        ribbon_opacity = 1 - smooth(min(1., spread / .024))
        if ribbon_opacity > 0:
            # A ribbon can connect neighboring points only while all of them are still on the tree.
            ribbon_draw = ImageDraw.Draw(image, "RGBA")
            for core, tint, opacity in zip(self.ribbons, ((239, 250, 255), (173, 220, 255)), (369, 201)):
                peak = opacity * ribbon_opacity
                points = np.column_stack((xs[core][::2], ys[core][::2], bright[core][::2], depth[core][::2])).tolist()
                for (x, y, intensity, local_depth), (nx, ny, _, _) in zip(points, points[1:]):
                    alpha = min(248, round(peak * intensity * (1 + local_depth * .39)))
                    if alpha > 7:
                        ribbon_draw.line((x, y, nx, ny), fill=(*tint, alpha), width=1)
                    if self.scale >= 1.3 and alpha > 108:
                        ribbon_draw.line((x, y + 1, nx, ny + 1), fill=(*tint, alpha // 2), width=1)
                        ribbon_draw.line((x, y - 1, nx, ny - 1), fill=(*tint, alpha // 5), width=1)
        bright[self.is_ribbon] *= 1 - ribbon_opacity
        colors = (grain_colors * bright[:, None] * 1.22).clip(0, 255).astype(np.uint8)
        specular = self.highlight & (bright > .61)
        wide_dot = (self.scale >= 1.45) & self.large_grain & (bright > .43)
        size = np.where(specular, np.maximum(1, np.rint(self.scale * (.88 + .28 * depth + self.jewels * .69))),
                        -wide_dot.astype(int))
        visible = (xs >= 0) & (xs < w) & (ys >= 0) & (ys < h) & (bright > .13)
        self.draw_tree_grains(image, draw, xs[visible], ys[visible], colors[visible], size[visible])

        self.draw_ornaments(image, now, phase, spread, base_light)
        self.draw_light_head(image, now, phase, spread)
        star_x, star_y = self.cx, self.cy - h * .363
        star_size = h * (.032 + .0015 * math.sin(now * 2.4)) * max(1., star_light)
        star_power = min(1., star_light) * (1 - smooth(min(1., spread / .25)))
        if spread < .86 and star_power > .045:
            halo = tuple(int(channel * star_power) for channel in (146, 189, 238))
            paste_glow(image, self.star_glow, star_x, star_y, halo)
            paste_glow(image, self.star_inner_glow, star_x, star_y, halo)
            flare = math.exp(-((phase - (LIGHT_SWEEP_END + .04)) / .14) ** 2) if self.light_interval else 0.
            star_draw = ImageDraw.Draw(image, "RGBA")
            for direction, reach in ((-.13, 1.78), (-1.32, 1.54), (-.92, 1.40), (.64, 1.23)):
                dx, dy = math.cos(direction) * star_size * reach, math.sin(direction) * star_size * reach
                alpha = round(min(220, (36 + 152 * flare) * star_power))
                star_draw.line((star_x - dx, star_y - dy, star_x + dx, star_y + dy),
                               fill=(205, 238, 255, alpha), width=1)
            self.draw_star(draw, star_x, star_y, star_size, star_power, now)
        if spread < .34 and phase > LIGHT_SWEEP_END:
            title_light = smooth(min(1., (phase - LIGHT_SWEEP_END) / .55)) * min(1., star_light) * (1 - spread * 2.8)
            greeting = ImageDraw.Draw(image, "RGBA")
            greeting.text((self.cx + 1, h * GREETING_Y + 2), GREETING, font=self.greeting_font,
                          anchor="mm", fill=(8, 16, 30, round(207 * title_light)))
            greeting.text((self.cx, h * GREETING_Y), GREETING, font=self.greeting_font,
                          anchor="mm", fill=(219, 237, 252, round(225 * title_light)))
        gallery_spread = smooth(max(0., (spread - .28) / .72))
        return self.draw_gallery(image, now, gallery_spread, focus) if gallery_spread >= .012 else image

    def draw_tree_grains(self, image, draw, xs, ys, colors, sizes):
        special = sizes > 0
        jewels = np.column_stack((xs[special], ys[special], colors[special], sizes[special])).astype(np.int32).tolist()
        for x, y, red, green, blue, _ in jewels:
            paste_glow(image, self.tree_spark_glow, x, y, (red, green, blue))
        dots = ~special
        if np.any(dots):
            xs, ys, rgb = xs[dots], ys[dots], colors[dots]
            left, top = int(xs.min()), int(ys.min())
            xs, ys = xs - left, ys - top
            tile = np.zeros((int(ys.max()) + 2, int(xs.max()) + 2, 4), dtype=np.uint8)
            wide = sizes[dots] < 0
            x, y = xs[wide], ys[wide]
            fringe = (rgb[wide].astype(np.uint16) * 2 // 3).astype(np.uint8)
            tile[y, x + 1, :3] = tile[y + 1, x, :3] = fringe
            tile[y, x + 1, 3] = tile[y + 1, x, 3] = 255
            # Draw highlights last where fine grains share a pixel.
            order = np.argsort(rgb[:, 1], kind="stable")
            tile[ys[order], xs[order], :3] = rgb[order]
            tile[ys, xs, 3] = 255
            grains = Image.fromarray(tile)
            image.paste(grains, (left, top), grains)
        for x, y, red, green, blue, radius in jewels:
            draw.ellipse((x - radius, y - radius, x + radius, y + radius), fill=(red, green, blue))

    def draw_star(self, draw, x, y, radius, power, now):
        outline = [(x + a * radius, y + b * radius) for a, b in self.star_outline]
        draw.polygon(outline, fill=tuple(int(c * power) for c in (54, 70, 94)))
        draw.line(outline + outline[:1], fill=tuple(int(c * power) for c in (185, 212, 239)))
        for dx, dy, seed in self.star_dust:
            level = power * (.36 + .34 * (seed + 1) + .12 * math.sin(now * 3.2 + seed * 26))
            tone = max(0, min(255, round(245 * level)))
            draw.point((x + dx * radius, y + dy * radius), fill=(tone * 9 // 10, tone * 19 // 20, tone))
        r = max(1, round(radius * .09))
        silver = tuple(round(c * power) for c in (230, 246, 255))
        draw.ellipse((x - r, y - r, x + r, y + r), fill=silver)


def parse_args():
    parser = argparse.ArgumentParser(description=__doc__)
    launch = parser.add_mutually_exclusive_group()
    launch.add_argument("--desktop", action="store_true", help="embed behind desktop icons")
    launch.add_argument("--preview", action="store_true", help="open a normal window (default)")
    launch.add_argument("--snapshot", type=Path, help="save a PNG and exit without a window")
    launch.add_argument("--prepare-model", action="store_true", help="download the official hand model and exit")
    launch.add_argument("--check-gestures", action="store_true", help="check gesture dependencies and model without opening the camera")
    parser.add_argument("--photos", type=Path, default=ROOT / "photos", help="local photo directory")
    parser.add_argument("--no-camera", action="store_true", help="use keyboard controls only")
    parser.add_argument("--music", type=Path, help="path to a looped MP4 or PCM WAV")
    parser.add_argument("--mute", action="store_true", help="start without background music")
    parser.add_argument("--camera", type=int, default=0, help="camera index, normally 0")
    parser.add_argument("--quality", choices=QUALITY, default="normal")
    parser.add_argument("--light-interval", type=float, default=DEFAULT_LIGHT_INTERVAL,
                        help=f"seconds between light-up starts (4 or more, 0 disables; default {DEFAULT_LIGHT_INTERVAL})")
    parser.add_argument("--snapshot-mode", choices=("tree", "gallery", "focus"), default="tree")
    parser.add_argument("--seconds", type=float, default=0, help=argparse.SUPPRESS)
    args = parser.parse_args()
    if args.camera < 0 or args.seconds < 0:
        parser.error("camera and seconds must be non-negative")
    if not math.isfinite(args.light_interval) or (args.light_interval != 0 and args.light_interval < 4):
        parser.error("--light-interval must be 0 or at least 4 seconds")
    return args


def main():
    args = parse_args()
    if args.check_gestures:
        state = gesture_readiness()
        print({"dependencies": "Missing OpenCV or MediaPipe. Run Setup-Gestures.cmd.",
               "model": "Missing hand_landmarker.task. Run Setup-Gestures.cmd.",
               "ready": "Gesture dependencies and model found."}[state])
        return
    if args.prepare_model:
        prepare_model()
        print("Ready:", MODEL)
        return
    limit, count, fps = QUALITY[args.quality]
    photos = PhotoLibrary(args.photos)
    if args.snapshot:
        scene = Scene(limit, photos, count, args.light_interval)
        scene.mode = args.snapshot_mode
        scene.spread = float(scene.mode != "tree")
        scene.focus = float(scene.mode == "focus")
        scene.render(7.2, 0).save(args.snapshot)
        return

    from win_desktop import WallpaperWindow
    from background_music import BackgroundMusic

    track = args.music or ROOT / "music" / "background.mp4"
    muted = args.mute or (args.music is None and not track.is_file())
    with WallpaperWindow(args.desktop) as window, BackgroundMusic(track, muted) as music:
        window.set_music_state(music.playing)
        size = render_size(window.client_size(), limit)
        scene = Scene(size, photos, count, args.light_interval)
        messages = queue.SimpleQueue()
        camera = None
        camera_status = "disabled" if args.no_camera else gesture_readiness()
        if camera_status == "ready":
            camera = Camera(args.camera, messages)
            camera.start()
        elif camera_status != "disabled":
            print("Keyboard controls active. Run Setup-Gestures.cmd to finish gesture setup.")
        start, prev, last_parent_check = time.monotonic(), time.monotonic(), 0
        try:
            while window.poll(messages):
                now = time.monotonic()
                if args.seconds and now - start >= args.seconds:
                    break
                if now - last_parent_check >= 1:
                    if not window.host_intact():
                        print("Desktop host closed. Start the wallpaper again to reconnect.", file=sys.stderr)
                        break
                    last_parent_check = now
                while not messages.empty():
                    action = messages.get_nowait()
                    if action == "music":
                        window.set_music_state(music.toggle())
                    else:
                        scene.action(action)
                visible = window.visible()
                if visible:
                    current_size = render_size(window.client_size(), limit)
                    if current_size != size:
                        scene.resize(current_size)
                        size = current_size
                    frame = scene.render(now - start, min(.15, now - prev))
                    if not window.host:
                        scene.draw_camera_help(frame, camera.status if camera else camera_status,
                                               camera.hand if camera else TrackedHand())
                    window.present(frame)
                prev = now
                time.sleep(max(0, (1 / fps if visible else .12) - time.monotonic() + now))
        finally:
            if camera is not None:
                camera.stopping.set()
                camera.join(timeout=2)


if __name__ == "__main__":
    try:
        main()
    except KeyboardInterrupt:
        pass
    except (OSError, RuntimeError, ValueError) as exc:
        print(f"Christmas Tree: {exc}", file=sys.stderr)
        sys.exit(1)
