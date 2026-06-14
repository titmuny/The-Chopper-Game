from __future__ import annotations

import math
import random
from pathlib import Path

from PIL import Image, ImageDraw, ImageFilter


ROOT = Path(__file__).resolve().parents[1]
ASSET_DIR = ROOT / "assets"
BACKGROUND_PATH = ASSET_DIR / "daylight_background.png"
HELICOPTER_PATH = ASSET_DIR / "helicopter_enhanced.png"
FUN_TOWER_PATH = ASSET_DIR / "b8.png"


def lerp_color(color_a: tuple[int, int, int], color_b: tuple[int, int, int], t: float) -> tuple[int, int, int]:
    return tuple(int(a + (b - a) * t) for a, b in zip(color_a, color_b))


def draw_vertical_gradient(draw: ImageDraw.ImageDraw, size: tuple[int, int], top: tuple[int, int, int], bottom: tuple[int, int, int]) -> None:
    width, height = size
    for y in range(height):
        t = y / max(1, height - 1)
        draw.line((0, y, width, y), fill=lerp_color(top, bottom, t))


def draw_cloud(base: Image.Image, x: int, y: int, scale: float, alpha: int) -> None:
    cloud = Image.new("RGBA", base.size, (0, 0, 0, 0))
    draw = ImageDraw.Draw(cloud)
    color = (255, 255, 255, alpha)
    highlight = (255, 255, 255, min(255, alpha + 20))
    puffs = [
        (0, 24, 110, 82),
        (52, 0, 142, 66),
        (112, 14, 228, 88),
        (172, 18, 270, 76),
    ]
    for x0, y0, x1, y1 in puffs:
        draw.ellipse(
            (
                x + x0 * scale,
                y + y0 * scale,
                x + x1 * scale,
                y + y1 * scale,
            ),
            fill=color,
        )
    draw.line((x + 40 * scale, y + 58 * scale, x + 228 * scale, y + 58 * scale), fill=highlight, width=max(1, int(3 * scale)))
    base.alpha_composite(cloud.filter(ImageFilter.GaussianBlur(radius=max(1, int(2 * scale)))))


def generate_background() -> None:
    width, height = 1920, 540
    horizon_y = 354
    image = Image.new("RGBA", (width, height), (0, 0, 0, 0))
    draw = ImageDraw.Draw(image)

    draw_vertical_gradient(draw, (width, height), (110, 194, 255), (244, 234, 190))

    sun = Image.new("RGBA", (width, height), (0, 0, 0, 0))
    sun_draw = ImageDraw.Draw(sun)
    sun_draw.ellipse((96, 54, 346, 304), fill=(255, 220, 115, 235))
    sun_draw.ellipse((126, 84, 316, 274), fill=(255, 243, 191, 220))
    image.alpha_composite(sun.filter(ImageFilter.GaussianBlur(10)))

    haze = Image.new("RGBA", (width, height), (0, 0, 0, 0))
    haze_draw = ImageDraw.Draw(haze)
    for i in range(18):
        alpha = int(40 * (1 - i / 18))
        haze_draw.rectangle((0, horizon_y - 90 + i * 8, width, horizon_y + 80 + i * 8), fill=(255, 238, 215, alpha))
    image.alpha_composite(haze.filter(ImageFilter.GaussianBlur(18)))

    rng = random.Random(7)
    for _ in range(9):
        draw_cloud(
            image,
            rng.randint(-80, width - 260),
            rng.randint(34, 180),
            rng.uniform(0.7, 1.25),
            rng.randint(70, 130),
        )

    mountain_layer = Image.new("RGBA", (width, height), (0, 0, 0, 0))
    mountain_draw = ImageDraw.Draw(mountain_layer)
    mountains = []
    step = width // 8
    for i in range(-1, 10):
        peak_x = i * step + rng.randint(-40, 40)
        peak_y = rng.randint(180, 260)
        mountains.append((peak_x, horizon_y + 35 if i == -1 else peak_y))
    polygon = [(0, height), (0, horizon_y + 28)]
    polygon.extend(mountains)
    polygon.extend([(width, horizon_y + 36), (width, height)])
    mountain_draw.polygon(polygon, fill=(114, 151, 179, 165))
    image.alpha_composite(mountain_layer.filter(ImageFilter.GaussianBlur(3)))

    def draw_building_cluster(offset: int, base_y: int, color: tuple[int, int, int, int], shadow: tuple[int, int, int, int], spacing: int, width_range: tuple[int, int], height_range: tuple[int, int], win_color: tuple[int, int, int, int]) -> None:
        layer = Image.new("RGBA", (width, height), (0, 0, 0, 0))
        layer_draw = ImageDraw.Draw(layer)
        x = offset
        while x < width + 120:
            w = rng.randint(*width_range)
            h = rng.randint(*height_range)
            y0 = base_y - h
            layer_draw.rounded_rectangle((x, y0, x + w, base_y), radius=4, fill=color)
            layer_draw.rectangle((x + w - 10, y0, x + w, base_y), fill=shadow)
            rows = max(3, h // 24)
            cols = max(2, w // 24)
            for row in range(rows):
                wy = y0 + 14 + row * 18
                if wy > base_y - 10:
                    break
                for col in range(cols):
                    wx = x + 10 + col * ((w - 20) / max(1, cols - 1))
                    if rng.random() > 0.22:
                        layer_draw.rounded_rectangle((wx, wy, wx + 8, wy + 12), radius=2, fill=win_color)
            if rng.random() > 0.5:
                antenna_x = x + w - rng.randint(12, 24)
                layer_draw.line((antenna_x, y0, antenna_x, y0 - 16), fill=(185, 210, 223, 180), width=2)
                layer_draw.ellipse((antenna_x - 3, y0 - 19, antenna_x + 3, y0 - 13), fill=(255, 105, 105, 190))
            x += w + spacing + rng.randint(-10, 14)
        image.alpha_composite(layer)

    draw_building_cluster(-40, horizon_y + 22, (126, 150, 172, 210), (92, 116, 138, 225), 18, (54, 84), (70, 165), (239, 245, 250, 135))
    draw_building_cluster(-20, horizon_y + 56, (85, 108, 129, 242), (58, 78, 94, 245), 22, (72, 110), (110, 225), (255, 236, 182, 212))

    road = Image.new("RGBA", (width, height), (0, 0, 0, 0))
    road_draw = ImageDraw.Draw(road)
    road_draw.rectangle((0, horizon_y + 52, width, height), fill=(115, 159, 87, 255))
    road_draw.rectangle((0, horizon_y + 14, width, horizon_y + 52), fill=(92, 128, 72, 255))
    for x in range(-40, width + 40, 48):
        road_draw.line((x, horizon_y + 36, x + 18, horizon_y + 44), fill=(241, 224, 142, 180), width=2)
    for x in range(0, width, 64):
        road_draw.line((x, horizon_y + 84, x + 26, horizon_y + 84), fill=(186, 220, 104, 220), width=4)
        road_draw.line((x + 30, horizon_y + 94, x + 58, horizon_y + 94), fill=(79, 117, 48, 210), width=3)
    image.alpha_composite(road)

    atmosphere = Image.new("RGBA", (width, height), (0, 0, 0, 0))
    atmosphere_draw = ImageDraw.Draw(atmosphere)
    for i in range(7):
        y = 88 + i * 42
        atmosphere_draw.line((0, y, width, y - 20), fill=(255, 255, 255, 46), width=2)
    image.alpha_composite(atmosphere.filter(ImageFilter.GaussianBlur(1)))

    image.save(BACKGROUND_PATH)


def generate_helicopter() -> None:
    width, height = 420, 220
    image = Image.new("RGBA", (width, height), (0, 0, 0, 0))
    shadow = Image.new("RGBA", (width, height), (0, 0, 0, 0))
    shadow_draw = ImageDraw.Draw(shadow)
    shadow_draw.ellipse((52, 126, 284, 178), fill=(0, 0, 0, 82))
    image.alpha_composite(shadow.filter(ImageFilter.GaussianBlur(10)))

    body = Image.new("RGBA", (width, height), (0, 0, 0, 0))
    draw = ImageDraw.Draw(body)

    fuselage = [
        (62, 112),
        (88, 80),
        (148, 62),
        (220, 56),
        (290, 76),
        (318, 102),
        (300, 128),
        (252, 142),
        (142, 144),
        (86, 132),
    ]
    draw.polygon(fuselage, fill=(194, 53, 49, 255))
    draw.polygon(
        [(82, 110), (114, 84), (176, 68), (240, 68), (289, 84), (278, 108), (196, 119), (114, 122)],
        fill=(228, 88, 79, 230),
    )
    draw.rounded_rectangle((110, 80, 226, 128), radius=18, fill=(205, 238, 252, 248), outline=(34, 53, 70, 255), width=3)
    draw.polygon([(172, 80), (190, 80), (174, 128), (158, 128)], fill=(232, 250, 255, 190))
    draw.rounded_rectangle((102, 116, 240, 130), radius=6, fill=(148, 33, 34, 240))
    draw.line((300, 100, 368, 90), fill=(48, 58, 67, 255), width=10)
    draw.line((364, 76, 366, 106), fill=(48, 58, 67, 255), width=8)
    draw.line((362, 91, 398, 80), fill=(48, 58, 67, 255), width=5)
    draw.line((362, 91, 398, 101), fill=(48, 58, 67, 255), width=5)
    draw.line((146, 52, 162, 28), fill=(50, 60, 70, 255), width=8)
    draw.line((92, 146, 252, 146), fill=(59, 72, 84, 255), width=8)
    draw.line((120, 146, 102, 182), fill=(59, 72, 84, 255), width=6)
    draw.line((220, 146, 244, 182), fill=(59, 72, 84, 255), width=6)
    draw.ellipse((96, 94, 132, 126), fill=(242, 247, 250, 160))
    draw.rectangle((240, 98, 278, 112), fill=(244, 182, 38, 220))
    draw.line((76, 96, 56, 118), fill=(249, 170, 76, 255), width=4)
    draw.line((86, 104, 42, 118), fill=(255, 219, 167, 240), width=4)

    body = body.filter(ImageFilter.GaussianBlur(0.2))

    spec = Image.new("RGBA", (width, height), (0, 0, 0, 0))
    spec_draw = ImageDraw.Draw(spec)
    spec_draw.ellipse((88, 70, 294, 128), fill=(255, 255, 255, 34))
    spec_draw.ellipse((118, 84, 210, 112), fill=(255, 255, 255, 46))
    image.alpha_composite(body)
    image.alpha_composite(spec)

    image.save(HELICOPTER_PATH)


def generate_fun_tower() -> None:
    width, height = 240, 520
    image = Image.new("RGBA", (width, height), (0, 0, 0, 0))

    shadow = Image.new("RGBA", (width, height), (0, 0, 0, 0))
    shadow_draw = ImageDraw.Draw(shadow)
    shadow_draw.rounded_rectangle((30, 132, 210, 500), radius=24, fill=(0, 0, 0, 52))
    shadow_draw.ellipse((62, 86, 178, 166), fill=(0, 0, 0, 38))
    image.alpha_composite(shadow.filter(ImageFilter.GaussianBlur(8)))

    body = Image.new("RGBA", (width, height), (0, 0, 0, 0))
    draw = ImageDraw.Draw(body)

    draw.rounded_rectangle((46, 136, 194, 500), radius=26, fill=(57, 127, 209, 255))
    draw.rounded_rectangle((60, 150, 180, 500), radius=22, fill=(78, 157, 230, 245))
    draw.rectangle((166, 150, 180, 500), fill=(32, 88, 145, 215))
    draw.rectangle((82, 106, 158, 136), fill=(248, 216, 109, 255))
    draw.rounded_rectangle((72, 88, 168, 118), radius=14, fill=(247, 116, 104, 255))
    draw.text((88, 92), "FUN", fill=(255, 249, 232, 255))

    draw.rounded_rectangle((76, 54, 164, 94), radius=20, fill=(255, 189, 71, 255))
    draw.ellipse((56, 42, 96, 82), fill=(255, 120, 104, 255))
    draw.ellipse((144, 42, 184, 82), fill=(82, 222, 177, 255))
    draw.rectangle((112, 26, 128, 58), fill=(255, 233, 154, 255))
    draw.ellipse((98, 6, 142, 38), fill=(255, 238, 168, 245))

    rows = 9
    cols = 3
    for row in range(rows):
        top = 178 + row * 34
        for col in range(cols):
            left = 74 + col * 34
            lit = (row + col) % 2 == 0
            fill = (255, 242, 184, 255) if lit else (201, 235, 255, 215)
            draw.rounded_rectangle((left, top, left + 22, top + 20), radius=5, fill=fill)

    for y in range(182, 490, 46):
        draw.rectangle((52, y, 60, y + 20), fill=(253, 110, 97, 255))
        draw.rectangle((180, y + 12, 188, y + 32), fill=(255, 216, 107, 255))

    spec = Image.new("RGBA", (width, height), (0, 0, 0, 0))
    spec_draw = ImageDraw.Draw(spec)
    spec_draw.rounded_rectangle((70, 146, 126, 478), radius=16, fill=(255, 255, 255, 42))
    spec_draw.ellipse((76, 60, 154, 96), fill=(255, 255, 255, 55))
    image.alpha_composite(body.filter(ImageFilter.GaussianBlur(0.35)))
    image.alpha_composite(spec)

    image.save(FUN_TOWER_PATH)


def main() -> None:
    ASSET_DIR.mkdir(parents=True, exist_ok=True)
    generate_background()
    generate_helicopter()
    generate_fun_tower()
    print(f"Generated {BACKGROUND_PATH}")
    print(f"Generated {HELICOPTER_PATH}")
    print(f"Generated {FUN_TOWER_PATH}")


if __name__ == "__main__":
    main()
