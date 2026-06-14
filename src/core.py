import tkinter as tk
import pygame
from pathlib import Path
from typing import Callable

from .constants import (
    BACKGROUND_MUSIC_PATH,
    MAX_LEVEL,
    MAX_SPEED,
    MIN_GAP,
    PLAYER_BULLET_SPEED,
    PLAYER_SHOT_COOLDOWN,
    SCORE_PER_LEVEL,
    START_GAP,
    START_SPEED,
)

try:
    from PIL import Image, ImageOps, ImageTk
except ImportError:  # pragma: no cover - Pillow may be unavailable at runtime
    Image = None
    ImageOps = None
    ImageTk = None

try:
    import pygame
except ImportError:  # pragma: no cover - pygame may be unavailable at runtime
    pygame = None


class AudioPlayer:
    def __init__(self, music_path: Path = BACKGROUND_MUSIC_PATH, volume: float = 0.7) -> None:
        self.music_path = music_path
        self.volume = volume
        self.enabled = False

        if pygame is None or not self.music_path.exists():
            return

        try:
            if not pygame.mixer.get_init():
                pygame.mixer.init()
            pygame.mixer.music.load(str(self.music_path))
            pygame.mixer.music.set_volume(self.volume)
            pygame.mixer.music.play(loops=-1)
            self.enabled = True
        except pygame.error:
            self.enabled = False

    def stop(self) -> None:
        if pygame is None or not self.enabled:
            return
        try:
            pygame.mixer.music.stop()
        except pygame.error:
            pass


class FrameScheduler:
    def __init__(self, root: tk.Tk, frame_ms: int, callback: Callable[[], None]) -> None:
        self.root = root
        self.frame_ms = frame_ms
        self.callback = callback
        self.after_id = None

    def schedule_once(self) -> None:
        self.cancel()
        self.schedule_next()

    def schedule_next(self) -> None:
        self.after_id = self.root.after(self.frame_ms, self.callback)

    def cancel(self) -> None:
        if self.after_id is None:
            return
        self.root.after_cancel(self.after_id)
        self.after_id = None


class DifficultyCurve:
    def current_level(self, score: int) -> int:
        return min(MAX_LEVEL, score // SCORE_PER_LEVEL + 1)

    def speed(self, score: int) -> float:
        level_bonus = (self.current_level(score) - 1) * 0.34
        return min(MAX_SPEED, START_SPEED + score * 0.08 + level_bonus)

    def gap(self, score: int) -> float:
        level_bonus = (self.current_level(score) - 1) * 5.0
        return max(MIN_GAP, START_GAP - score * 1.15 - level_bonus)

    def enemy_hp(self, level: int) -> int:
        return 1 + (level - 1) // 3

    def boss_hp(self, level: int) -> int:
        boss_tier = max(1, level // 10)
        return 14 + boss_tier * 8 + level

    def player_shot_delay(self, level: int) -> int:
        return max(4, PLAYER_SHOT_COOLDOWN - (level - 1) // 5)

    def player_bullet_speed(self, level: int) -> float:
        return PLAYER_BULLET_SPEED + (level - 1) * 0.16

    def enemy_shot_delay_range(self, level: int, boss: bool = False) -> tuple[int, int]:
        if boss:
            min_delay = max(6, 20 - level // 4)
            max_delay = max(min_delay + 6, 38 - level // 3)
            return min_delay, max_delay

        min_delay = max(12, 58 - level)
        max_delay = max(min_delay + 12, 116 - level * 2)
        return min_delay, max_delay


class SpriteAssetLoader:
    def load_image_asset(self, path):
        if Image is None or ImageTk is None or not path.exists():
            return None
        try:
            with Image.open(path) as image:
                return image.convert("RGBA").copy()
        except OSError:
            return None

    def trim_image_asset(self, image):
        if Image is None:
            return image
        bbox = image.getchannel("A").getbbox() if "A" in image.getbands() else image.getbbox()
        if bbox is None:
            return image
        return image.crop(bbox)

    def trim_visible_image_asset(self, image, alpha_threshold: int = 8):
        if Image is None or "A" not in image.getbands():
            return self.trim_image_asset(image)
        alpha = image.getchannel("A").point(lambda value: 255 if value > alpha_threshold else 0)
        bbox = alpha.getbbox()
        if bbox is None:
            return image
        return image.crop(bbox)

    def resample_filter(self):
        if Image is None:
            return None
        try:
            return Image.Resampling.NEAREST
        except AttributeError:  # pragma: no cover - Pillow < 9.1
            return Image.NEAREST

    def get_resized_sprite(self, image, cache: dict[tuple[int, int], object], width: int, height: int):
        if Image is None or ImageTk is None or image is None or width <= 0 or height <= 0:
            return None
        cache_key = (width, height)
        cached = cache.get(cache_key)
        if cached is not None:
            return cached
        sprite = ImageTk.PhotoImage(image.resize((width, height), self.resample_filter()))
        cache[cache_key] = sprite
        return sprite

    def load_optional_sprite(self, path, subsample: int = 1, make_transparent: bool = False) -> tk.PhotoImage | None:
        if not path.exists():
            return None
        try:
            sprite = tk.PhotoImage(file=str(path))
            if make_transparent:
                self.prepare_sprite(sprite)
            if subsample > 1:
                sprite = sprite.subsample(subsample, subsample)
            return sprite
        except tk.TclError:
            return None

    def measure_sprite_bounds(self, path, subsample: int = 1) -> tuple[int, int, int, int] | None:
        if Image is None or not path.exists():
            return None

        try:
            with Image.open(path) as image:
                if "A" in image.getbands():
                    bbox = image.getchannel("A").getbbox()
                else:
                    bbox = image.getbbox()
        except OSError:
            return None

        if bbox is None:
            return None

        left, top, right, bottom = bbox
        right -= 1
        bottom -= 1
        if subsample > 1:
            left //= subsample
            top //= subsample
            right //= subsample
            bottom //= subsample
        return (left, top, right, bottom)

    def scale_photoimage(self, sprite: tk.PhotoImage, x_scale: float, y_scale: float) -> tk.PhotoImage:
        precision = 12
        x_zoom = max(1, round(x_scale * precision))
        y_zoom = max(1, round(y_scale * precision))
        return sprite.zoom(x_zoom, y_zoom).subsample(precision, precision)

    def prepare_sprite(self, sprite: tk.PhotoImage) -> tuple[int, int, int, int] | None:
        width = sprite.width()
        height = sprite.height()
        left = width
        top = height
        right = -1
        bottom = -1
        supports_transparency = hasattr(sprite, "transparency_set")
        key_red, key_green, key_blue = self.normalize_pixel(sprite.get(0, 0))

        for y in range(height):
            for x in range(width):
                pixel = sprite.get(x, y)
                red, green, blue = self.normalize_pixel(pixel)
                is_dark_mask = red < 6 and green < 6 and blue < 6
                is_bg_mask = abs(red - key_red) < 18 and abs(green - key_green) < 18 and abs(blue - key_blue) < 18
                if is_dark_mask or is_bg_mask:
                    if supports_transparency:
                        sprite.transparency_set(x, y, True)
                    continue
                left = min(left, x)
                top = min(top, y)
                right = max(right, x)
                bottom = max(bottom, y)

        if right < left or bottom < top:
            return None
        return left, top, right, bottom

    def normalize_pixel(self, pixel: object) -> tuple[int, int, int]:
        if isinstance(pixel, tuple):
            return tuple(int(channel) for channel in pixel[:3])

        pixel_text = str(pixel).strip()
        if pixel_text.startswith("#") and len(pixel_text) == 7:
            return int(pixel_text[1:3], 16), int(pixel_text[3:5], 16), int(pixel_text[5:7], 16)

        parts = pixel_text.split()
        if len(parts) >= 3:
            return int(parts[0]), int(parts[1]), int(parts[2])
        return 255, 255, 255
