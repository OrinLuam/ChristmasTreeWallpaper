"""Procedural mountain lake with animated aurora and matching water reflections."""

import math

import numpy as np
from PIL import Image, ImageChops, ImageDraw


HORIZON = .672
SKY_BOTTOM = .415
WATER_TOP = .690
AURORA_FPS = 15

# A low left ribbon and an asymmetric right-hand dip match the reference framing.
# Each profile gives the lower edge of one independent band.
AURORA_BANDS = (
    ((0., .055, .105, .148, .194, .27, .35, .44), (.056, .063, .059, .087, .079, .088, .095, .102),
     .103, .185, .033, .012, (24, 101, 83), (19, 45, 80), 0.3),
    ((.08, .16, .214, .288, .350, .404, .486), (.102, .123, .171, .176, .168, .146, .133),
     .282, .135, .041, .016, (62, 45, 119), (34, 23, 75), 1.8),
    ((.55, .665, .725, .785, .858, .897, .947, 1.), (.032, .040, .067, .106, .141, .129, .081, .041),
     .844, .181, .056, .021, (129, 51, 142), (98, 32, 114), 2.9),
    ((.535, .632, .681, .725, .775, .822, .866, .902, .949, 1.),
     (.118, .142, .171, .221, .253, .240, .262, .210, .143, .109),
     .814, .185, .069, .020, (19, 167, 107), (15, 76, 80), 4.1),
    ((.62, .721, .785, .825, .876, .913, .958, 1.), (.164, .194, .235, .287, .313, .294, .239, .182),
     .921, .142, .049, .019, (17, 73, 137), (16, 46, 92), 5.2),
)


def curved_profile(x, anchors, heights):
    anchors, heights = np.asarray(anchors), np.asarray(heights)
    slopes = np.gradient(heights, anchors)
    segment = np.searchsorted(anchors, x, side="right").clip(1, len(anchors) - 1)
    start, end = segment - 1, segment
    width = anchors[end] - anchors[start]
    u = ((x - anchors[start]) / width).clip(0, 1)
    fade = u * u * (3 - 2 * u)
    return (heights[start] * (1 - fade) + heights[end] * fade
            + width * u * (1 - u) * ((1 - u) * slopes[start] - u * slopes[end])).astype(np.float32)


class WinterLake:
    def __init__(self, size):
        self.w, self.h = size
        aspect = self.w / self.h
        self.low_w = max(64, min(480, round(math.sqrt(62000 * aspect))))
        self.low_h = max(64, min(320, round(self.low_w / aspect)))
        self.sky_rows = round(self.low_h * SKY_BOTTOM)
        self.water_row = round(self.low_h * WATER_TOP)
        self.sky_end = max(1, round(self.h * SKY_BOTTOM))
        self.water_start = min(self.h - 1, round(self.h * WATER_TOP))
        self.x = np.linspace(0, 1, self.low_w, dtype=np.float32)
        self.y = np.arange(self.sky_rows, dtype=np.float32)[:, None] / self.low_h
        self.curtains = []
        for anchors, heights, center, width, height, edge, rim_tint, veil_tint, phase in AURORA_BANDS:
            spread = np.exp(-((self.x - center) / width) ** 2)
            visible = np.flatnonzero(spread >= .004)
            columns = slice(visible[0], visible[-1] + 1)
            x = self.x[columns]
            self.curtains.append((columns, x, curved_profile(x, anchors, heights), spread[columns],
                                  height, edge, rim_tint, veil_tint, phase,
                                  .64 * ((x - .84) / .16).clip(0, 1)))
        depth = np.arange(self.water_row, self.low_h, dtype=np.float32)[:, None] / self.low_h - HORIZON
        self.mirror_y = HORIZON - depth / .43
        self.water_ripple = depth * 137 + self.x * 4.5
        self.water_glint = depth * 259 + self.x * 3
        self.water_drift = depth * 183 + self.x * 3
        self.water_amplitude = .003 + depth * .055
        self.water_phase = depth * 37
        self.water_gain = .57 + .15 * np.sin(self.x * 3) ** 2
        self.night = self.make_landscape()
        self.sky_base = self.night.crop((0, 0, self.w, self.sky_end)).resize(
            (self.low_w, self.sky_rows), Image.Resampling.BILINEAR)
        self.water_base = self.night.crop((0, self.water_start, self.w, self.h)).resize(
            (self.low_w, self.low_h - self.water_row), Image.Resampling.BILINEAR)
        self.stars_inside_sky = [(x, y, tint) for x, y, tint in self.stars if y < self.sky_end]
        draw = ImageDraw.Draw(self.night, "RGBA")
        for x, y, tint in self.stars:
            if y >= self.sky_end:
                draw.point((x, y), fill=(*tint, 172))
        self.last_frame = None

    def make_landscape(self):
        rng = np.random.default_rng(591)
        x = self.x[None, :]
        y = np.linspace(0, 1, self.low_h, dtype=np.float32)[:, None]
        sky = np.array((4, 9, 23), dtype=np.float32) + (y / HORIZON).clip(0, 1)[:, :, None] * (8, 15, 23)
        mist = np.exp(-((y - HORIZON) / .102) ** 2 - ((x - .51) / .79) ** 2)
        sky = sky + mist[:, :, None] * np.array((13, 23, 26))
        lake_distance = np.clip((y - HORIZON) / (1 - HORIZON), 0, 1)
        lake = np.array((15, 29, 48)) - lake_distance[:, :, None] * (10, 17, 24)
        ripples = .5 + .5 * np.sin(125 * np.log1p(lake_distance * 4) + x * 11)
        lake = lake + (ripples * (.27 + .73 * np.sin(x * 24 + y * 8) ** 2))[:, :, None] * (3, 7, 11)
        rgb = np.where((y >= HORIZON)[:, :, None], lake, sky)
        rgb += rng.random((self.low_h, self.low_w, 1), dtype=np.float32) * 2.2
        image = Image.fromarray(rgb.astype(np.uint8)).resize((self.w, self.h), Image.Resampling.BICUBIC)
        self.stars = []
        for x0, y0, gain in rng.random((570, 3)):
            x_pos, y_pos = round(x0 * (self.w - 1)), round(y0 * self.h * .64)
            light = round(24 + gain ** 3 * 141)
            self.stars.append((x_pos, y_pos, (light * 3 // 4, light * 7 // 8, light)))
        self.draw_mountains(ImageDraw.Draw(image, "RGBA"), rng)
        return image

    def draw_mountains(self, draw, rng):
        w, h = self.w, self.h
        sample = np.linspace(0, 1, 320)
        layers = (
            ((0., .09, .15, .32, .49, .63, .76, .90, 1.),
             (.029, .052, .037, .018, .010, .015, .046, .073, .066), (23, 41, 59, 255)),
            ((0., .065, .13, .23, .42, .57, .69, .82, .93, 1.),
             (.040, .030, .022, .013, .006, .006, .014, .025, .036, .056), (17, 31, 47, 255)),
        )
        for index, (anchors, heights, tint) in enumerate(layers):
            elevation = curved_profile(sample, anchors, heights)
            elevation += .0013 * np.sin(sample * 163 + index) + rng.normal(0, .00048, len(sample))
            shore = HORIZON + index * .007
            points = [(round(x * w), round((shore - y) * h)) for x, y in zip(sample, elevation)]
            bottom = round((shore + .004) * h)
            draw.polygon(points + [(w, bottom), (0, bottom)], fill=tint)
        # Large silhouettes stay distant. A few shoreline rocks have sharper, blue-lit faces.
        for x, elevation, width in ((.042, .037, .056), (.115, .024, .045), (.166, .014, .031),
                                    (.827, .029, .061), (.904, .025, .049), (.960, .043, .065)):
            xp, base = x * w, (HORIZON + .006) * h
            peak = base - elevation * h
            side = width * w
            a, b, c = (xp - side * .67, base), (xp + side * .46, base), (xp, peak)
            draw.polygon((a, b, c), fill=(9, 22, 36, 255))
            draw.polygon((a, c, (xp - side * .13, base - elevation * h * .14)),
                         fill=(29, 51, 70, 219))
            draw.line((xp - side * .15, peak + elevation * h * .20, xp, peak), fill=(77, 111, 132, 96))
        for n in range(4):
            yy = (HORIZON + .009 + n * .0032) * h
            draw.line((w * (.04 + n * .021), yy, w * (.96 - n * .034), yy),
                      fill=(69, 104, 130, 32 - n * 5), width=1)

    def aurora(self, now):
        field = np.zeros((self.sky_rows, self.low_w, 3), dtype=np.float32)
        for columns, x, profile, spread, drape, edge, rim_tint, veil_tint, phase, shear_slope in self.curtains:
            direction = 1 if phase < 3 else -1
            flow = x - now * (.021 + .004 * phase) * direction
            ripple = np.sin(flow * 13 + phase)
            swell = np.sin(flow * 5.3 + now * .081 + phase * 1.7)
            fold = profile + .012 * swell + .0076 * ripple
            fold += .0043 * np.sin(flow * 37 + swell * 1.2)
            distance = fold - self.y
            depth = np.maximum(distance, 0)
            flare = .5 + .5 * np.sin(flow * 8.7 + phase * 2.6 + now * .125)
            veil_height = drape * (.83 + .35 * flare)
            fabric = .73 + .24 * flare + .09 * np.sin(flow * 25 + ripple * .78)
            diagonal = .36 + .18 * swell - shear_slope
            shear = flow + depth * diagonal + depth ** 2 * (1.7 + .8 * ripple)
            pleats = np.sin(shear * 113 + phase + 1.2 * np.sin(flow * 27))
            fine = np.sin(shear * 231 + .65 * np.sin(flow * 41 + phase))
            rays = .86 + (.08 + .10 * flare) * pleats + .037 * fine
            lower = np.exp(-(np.minimum(distance, 0) / edge) ** 2)
            lip = .69 * np.exp(-((distance - .004) / (edge * 1.19)) ** 2)
            veil = .73 * np.exp(-((distance - veil_height * .48) / (veil_height * .64)) ** 2)
            behind = distance - veil_height * (.94 + .13 * swell + .09 * ripple)
            echo = (.06 + .11 * flare) * np.exp(-(behind / (veil_height * .49)) ** 2)
            weight = lower * spread * fabric * rays
            field[:, columns] += (weight * lip)[:, :, None] * np.asarray(rim_tint, dtype=np.float32)
            field[:, columns] += (weight * (veil + echo))[:, :, None] * np.asarray(veil_tint, dtype=np.float32)
        return 215 * (-np.expm1(-field / 208))

    def render(self, now):
        frame = int(now * AURORA_FPS)
        if frame != self.last_frame:
            tick = frame / AURORA_FPS
            field = self.aurora(tick)
            sky = ImageChops.add(self.sky_base, Image.fromarray(field.clip(0, 255).astype(np.uint8)))
            ripple = self.water_ripple - tick * 1.23
            mirror_y = self.mirror_y + .0053 * np.sin(ripple) + .0023 * np.sin(self.water_glint + tick * .91)
            mirror_x = self.x + self.water_amplitude * np.sin(self.water_drift + tick * 1.41)
            ix = np.rint(mirror_x * (self.low_w - 1)).astype(np.int32).clip(0, self.low_w - 1)
            pos_y = (mirror_y * self.low_h).clip(0, self.sky_rows - 1)
            iy = pos_y.astype(np.int32)
            blend = (pos_y - iy).astype(np.float32)[:, :, None]
            tint = field[iy, ix] * (1 - blend) + field[np.minimum(iy + 1, self.sky_rows - 1), ix] * blend
            visible = (mirror_y >= 0) & (mirror_y < SKY_BOTTOM)
            surface = .60 + .40 * np.sin(ripple + .6 * np.sin(self.water_phase + tick * .7)) ** 2
            reflection_gain = visible * surface * self.water_gain
            reflected = tint * reflection_gain[:, :, None]
            # Horizontal sampling is soft while the scan lines keep the reflection on the water.
            water = ImageChops.add(self.water_base, Image.fromarray(reflected.clip(0, 255).astype(np.uint8)))
            image = self.night.copy()
            image.paste(self.expand_light(sky, self.sky_end), (0, 0))
            image.paste(self.expand_light(water, self.h - self.water_start), (0, self.water_start))
            draw = ImageDraw.Draw(image, "RGBA")
            for x, y, tint in self.stars_inside_sky:
                draw.point((x, y), fill=(*tint, 172))
            self.cached = image
            self.last_frame = frame
        return self.cached.copy()

    def expand_light(self, light, height):
        size = self.w, height
        if self.h < 1000:
            return light.resize(size, Image.Resampling.BILINEAR)
        # Only the soft light is reconstructed at half size. The stars and mountain edges are still native.
        half = light.resize(((self.w + 1) // 2, (height + 1) // 2), Image.Resampling.BILINEAR)
        return half.resize(size, Image.Resampling.NEAREST)
