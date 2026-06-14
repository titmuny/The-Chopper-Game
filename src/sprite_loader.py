"""Sprite and image asset loading, caching, and manipulation."""
import math
from pathlib import Path

import tkinter as tk

from .constants import (
    BACKGROUND_SPRITE_PATH,
    BULLET_SPRITE_PATH,
    ENEMY_SPRITE_PATHS,
    GAME_OVER_ASSET_DIR,
    GAME_OVER_BUTTONS_PATH,
    GAME_OVER_DIGIT_PATHS,
    GAME_OVER_SCORE_PATH,
    GAME_OVER_TITLE_PATH,
    HEART_SPRITE_PATH,
    HELICOPTER_BODY_SPRITE_PATH,
    HELICOPTER_ROTOR_SPRITE_PATH,
    HEIGHT,
    HOME_BACKGROUND_PATH,
    HOME_BUILDING_PATH,
    HOME_BUTTONS_PATH,
    HOME_TITLE_PATH,
    SCENE_BUILDING_PATHS,
    SCENE_CLOUD_PATH,
    SHADOW_SPRITE_PATH,
    WIDTH,
    OBSTACLE_WIDTH,
)
from .core import Image, ImageOps, ImageTk, SpriteAssetLoader


class SpriteStore(SpriteAssetLoader):
    """Loads and caches all game sprites."""

    def __init__(self) -> None:
        self.asset_loader = SpriteAssetLoader()

        # Background / scene
        self.background_sprite: tk.PhotoImage | None = None
        self.background_width = WIDTH
        self.shadow_sprite: tk.PhotoImage | None = None
        self.shadow_width = WIDTH
        self.fullscreen_sprite_cache: dict[tuple[str, int, int], object] = {}
        self.cloud_image = None
        self.cloud_aspect_ratio = 0.42
        self.scene_images: dict[str, object] = {}
        self.scene_sprite_cache: dict[tuple[str, int, int, bool], object] = {}
        self.cloud_sprite_cache: dict[tuple[int, int], object] = {}

        # Home screen
        self.home_background_sprite: tk.PhotoImage | None = None
        self.home_building_sprite: tk.PhotoImage | None = None
        self.home_buttons_sprite: tk.PhotoImage | None = None
        self.home_title_sprite: tk.PhotoImage | None = None

        # Game over screen
        self.game_over_title_sprite: tk.PhotoImage | None = None
        self.game_over_buttons_sprite: tk.PhotoImage | None = None
        self.game_over_score_sprite: tk.PhotoImage | None = None
        self.game_over_digit_sprites: dict[str, tk.PhotoImage] = {}
        self.game_over_digit_bounds: dict[str, tuple[int, int, int, int]] = {}

        # HUD
        self.hud_level_sprite: tk.PhotoImage | None = None
        self.hud_level_small_sprite: tk.PhotoImage | None = None
        self.hud_digit_sprites: dict[str, tk.PhotoImage] = {}
        self.hud_digit_bounds: dict[str, tuple[int, int, int, int]] = {}
        self.hud_level_digit_sprites: dict[str, tk.PhotoImage] = {}
        self.hud_level_digit_bounds: dict[str, tuple[int, int, int, int]] = {}

        # Helicopter
        self.helicopter_body_sprite: tk.PhotoImage | None = None
        self.helicopter_body_offset = (0.0, 0.0)
        self.helicopter_scale = 1
        self.rotor_frames: list[tk.PhotoImage] = []
        self.rotor_frame_offsets: list[tuple[float, float]] = []
        self.rotor_center_offset = (0.0, 0.0)

        # Combat
        self.heart_image = None
        self.heart_sprite_cache: dict[tuple[int, int], object] = {}
        self.bullet_image = None
        self.enemy_bullet_image = None
        self.bullet_sprite_cache: dict[tuple[int, int], object] = {}
        self.enemy_bullet_sprite_cache: dict[tuple[int, int], object] = {}
        self.enemy_images: dict[str, object] = {}
        self.enemy_rotor_images: dict[str, object] = {}
        self.enemy_sprite_cache: dict[tuple[str, int, int], object] = {}
        self.enemy_rotor_frame_cache: dict[tuple[str, int, int], list[object]] = {}

    # ------------------------------------------------------------------
    # Background / scene sprites
    # ------------------------------------------------------------------

    def load_background_sprite(self) -> None:
        self.background_sprite = self.load_fullscreen_sprite(BACKGROUND_SPRITE_PATH)
        self.background_width = self.background_sprite.width() if self.background_sprite is not None else WIDTH
        self.shadow_sprite = self._load_shadow_sprite(SHADOW_SPRITE_PATH)
        self.shadow_width = self.shadow_sprite.width() if self.shadow_sprite is not None else WIDTH
        cloud_image = self.load_image_asset(SCENE_CLOUD_PATH)
        self.cloud_image = self.trim_image_asset(cloud_image) if cloud_image is not None else None
        if self.cloud_image is not None and self.cloud_image.width > 0:
            self.cloud_aspect_ratio = self.cloud_image.height / self.cloud_image.width
        self.scene_images = {}
        for name, path in SCENE_BUILDING_PATHS.items():
            image = self.load_image_asset(path)
            if image is not None:
                self.scene_images[name] = self.trim_image_asset(image)
        self.scene_sprite_cache.clear()
        self.cloud_sprite_cache.clear()
        self.fullscreen_sprite_cache.clear()

    def _load_shadow_sprite(self, path) -> "tk.PhotoImage | None":
        """Load the shadow image scaled so its height fits the game height,
        preserving aspect ratio so it tiles naturally without stretching."""
        if Image is None or ImageTk is None or not path.exists():
            return None
        try:
            image = self.load_image_asset(path)
            if image is None:
                return None
            # Scale so the shadow height matches the game HEIGHT exactly
            scale = HEIGHT / image.height
            new_w = max(1, round(image.width * scale))
            new_h = HEIGHT
            resized = image.resize((new_w, new_h), self.resample_filter())
            return ImageTk.PhotoImage(resized)
        except Exception:
            return None

    def resample_filter(self):
        return self.asset_loader.resample_filter()

    def get_scene_sprite(self, name: str, width: int, height: int, flip_vertical: bool = False):
        if Image is None or ImageTk is None or ImageOps is None:
            return None
        if width <= 0 or height <= 0:
            return None
        image = self.scene_images.get(name)
        if image is None:
            return None
        cache_key = (name, width, height, flip_vertical)
        cached = self.scene_sprite_cache.get(cache_key)
        if cached is not None:
            return cached
        sprite_image = image.resize((width, height), self.resample_filter())
        if flip_vertical:
            sprite_image = ImageOps.flip(sprite_image)
        sprite = ImageTk.PhotoImage(sprite_image)
        self.scene_sprite_cache[cache_key] = sprite
        return sprite

    def get_cloud_sprite(self, width: int, height: int):
        if Image is None or ImageTk is None or self.cloud_image is None:
            return None
        if width <= 0 or height <= 0:
            return None
        cache_key = (width, height)
        cached = self.cloud_sprite_cache.get(cache_key)
        if cached is not None:
            return cached
        cloud_image = self.cloud_image.resize((width, height), self.resample_filter())
        sprite = ImageTk.PhotoImage(cloud_image)
        self.cloud_sprite_cache[cache_key] = sprite
        return sprite

    def obstacle_width_for(self, style: str, height: int) -> int:
        image = self.scene_images.get(style)
        if image is None or image.height == 0:
            return OBSTACLE_WIDTH
        return max(96, int(image.width * (height / image.height)))

    # ------------------------------------------------------------------
    # Home / game-over screen sprites
    # ------------------------------------------------------------------

    def load_home_screen_art(self) -> None:
        self.home_background_sprite = self.load_fullscreen_sprite(HOME_BACKGROUND_PATH)
        self.home_building_sprite = self.load_optional_sprite(HOME_BUILDING_PATH, subsample=2, make_transparent=True)
        self.home_buttons_sprite = self.load_optional_sprite(HOME_BUTTONS_PATH, subsample=2)
        self.home_title_sprite = self.load_optional_sprite(HOME_TITLE_PATH, subsample=2)

    def load_game_over_art(self) -> None:
        self.game_over_title_sprite = self.load_optional_sprite(GAME_OVER_TITLE_PATH, subsample=2)
        self.game_over_buttons_sprite = self.load_optional_sprite(GAME_OVER_BUTTONS_PATH, subsample=2)
        self.game_over_score_sprite = self.load_optional_sprite(GAME_OVER_SCORE_PATH, subsample=2)
        self.game_over_digit_sprites = {}
        self.game_over_digit_bounds = {}
        for digit, path in GAME_OVER_DIGIT_PATHS.items():
            sprite = self.load_optional_sprite(path, subsample=2)
            if sprite is None:
                continue
            bounds = self.measure_sprite_bounds(path, subsample=2)
            if bounds is None:
                bounds = (0, 0, sprite.width() - 1, sprite.height() - 1)
            self.game_over_digit_sprites[digit] = sprite
            self.game_over_digit_bounds[digit] = bounds
        self.hud_level_sprite = self.load_optional_sprite(GAME_OVER_ASSET_DIR / "level.png", subsample=2)
        self.hud_digit_sprites = dict(self.game_over_digit_sprites)
        self.hud_digit_bounds = dict(self.game_over_digit_bounds)
        self.hud_level_small_sprite = self.load_optional_sprite(GAME_OVER_ASSET_DIR / "level.png", subsample=3)
        self.hud_level_digit_sprites = {}
        self.hud_level_digit_bounds = {}
        for digit, path in GAME_OVER_DIGIT_PATHS.items():
            sprite = self.load_optional_sprite(path, subsample=3)
            if sprite is None:
                continue
            bounds = self.measure_sprite_bounds(path, subsample=3)
            if bounds is None:
                bounds = (0, 0, sprite.width() - 1, sprite.height() - 1)
            self.hud_level_digit_sprites[digit] = sprite
            self.hud_level_digit_bounds[digit] = bounds

    # ------------------------------------------------------------------
    # Helicopter sprites
    # ------------------------------------------------------------------

    def load_helicopter_sprite(self) -> None:
        if not HELICOPTER_BODY_SPRITE_PATH.exists() or not HELICOPTER_ROTOR_SPRITE_PATH.exists():
            return
        try:
            body_sprite = tk.PhotoImage(file=str(HELICOPTER_BODY_SPRITE_PATH))
            body_bounds = self.prepare_sprite(body_sprite)
            if body_bounds is None:
                self.helicopter_body_sprite = body_sprite
                self.helicopter_body_offset = (0.0, 0.0)
                self.rotor_frames = []
                self.rotor_frame_offsets = []
                return

            left, top, right, bottom = body_bounds
            visible_width = right - left + 1
            visible_height = bottom - top + 1
            self.helicopter_scale = max(1, round(max(visible_width / 182, visible_height / 94)))
            if self.helicopter_scale > 1:
                body_sprite = body_sprite.subsample(self.helicopter_scale, self.helicopter_scale)
                left //= self.helicopter_scale
                top //= self.helicopter_scale
                right //= self.helicopter_scale
                bottom //= self.helicopter_scale

            center_x = (left + right) / 2
            center_y = (top + bottom) / 2
            self.helicopter_body_sprite = body_sprite
            self.helicopter_body_offset = (
                center_x - body_sprite.width() / 2,
                center_y - body_sprite.height() / 2,
            )
            self.load_rotor_frames()
        except tk.TclError:
            self.helicopter_body_sprite = None
            self.helicopter_body_offset = (0.0, 0.0)
            self.rotor_frames = []
            self.rotor_frame_offsets = []

    def load_rotor_frames(self) -> None:
        rotor_sprite = tk.PhotoImage(file=str(HELICOPTER_ROTOR_SPRITE_PATH))
        rotor_bounds = self.prepare_sprite(rotor_sprite)
        if self.helicopter_scale > 1:
            rotor_sprite = rotor_sprite.subsample(self.helicopter_scale, self.helicopter_scale)
            if rotor_bounds is not None:
                rotor_bounds = tuple(bound // self.helicopter_scale for bound in rotor_bounds)

        if rotor_bounds is None:
            self.rotor_frames = [rotor_sprite]
            self.rotor_frame_offsets = [(0.0, 0.0)]
            self.rotor_center_offset = (0.0, 0.0)
            return

        left, top, right, bottom = rotor_bounds
        center_x = (left + right) / 2
        center_y = (top + bottom) / 2
        self.rotor_center_offset = (
            center_x - rotor_sprite.width() / 2,
            center_y - rotor_sprite.height() / 2,
        )

        self.rotor_frames = []
        self.rotor_frame_offsets = []
        frame_count = 24
        rotor_height_scale = 0.8
        for index in range(frame_count):
            angle = index / frame_count * math.tau
            width_scale = 0.12 + 0.88 * abs(math.cos(angle))
            rotor_frame = self.scale_photoimage(rotor_sprite, width_scale, rotor_height_scale)
            self.rotor_frames.append(rotor_frame)
            self.rotor_frame_offsets.append((
                self.rotor_center_offset[0] * width_scale,
                self.rotor_center_offset[1] * rotor_height_scale,
            ))

    # ------------------------------------------------------------------
    # Combat sprites
    # ------------------------------------------------------------------

    def load_combat_art(self) -> None:
        heart_image = self.load_image_asset(HEART_SPRITE_PATH)
        bullet_image = self.load_image_asset(BULLET_SPRITE_PATH)
        self.heart_image = self.trim_visible_image_asset(heart_image) if heart_image is not None else None
        self.bullet_image = self.trim_visible_image_asset(bullet_image) if bullet_image is not None else None
        self.enemy_bullet_image = (
            ImageOps.mirror(self.bullet_image)
            if ImageOps is not None and self.bullet_image is not None
            else self.bullet_image
        )
        self.heart_sprite_cache.clear()
        self.bullet_sprite_cache.clear()
        self.enemy_bullet_sprite_cache.clear()
        self.enemy_images = {}
        self.enemy_rotor_images = {}
        self.enemy_sprite_cache.clear()
        self.enemy_rotor_frame_cache.clear()
        for kind, (body_path, rotor_path) in ENEMY_SPRITE_PATHS.items():
            body_image = self.load_image_asset(body_path)
            rotor_image = self.load_image_asset(rotor_path)
            if body_image is not None:
                self.enemy_images[kind] = self.trim_visible_image_asset(body_image)
            if rotor_image is not None:
                self.enemy_rotor_images[kind] = self.trim_visible_image_asset(rotor_image)

    def get_enemy_sprite(self, kind: str, width: int, height: int):
        if Image is None or ImageTk is None or width <= 0 or height <= 0:
            return None
        image = self.enemy_images.get(kind)
        if image is None:
            return None
        cache_key = (kind, width, height)
        cached = self.enemy_sprite_cache.get(cache_key)
        if cached is not None:
            return cached
        sprite = ImageTk.PhotoImage(image.resize((width, height), self.resample_filter()))
        self.enemy_sprite_cache[cache_key] = sprite
        return sprite

    def get_enemy_rotor_frames(self, kind: str, width: int, height: int):
        if Image is None or ImageTk is None or width <= 0 or height <= 0:
            return []
        image = self.enemy_rotor_images.get(kind)
        if image is None:
            return []
        cache_key = (kind, width, height)
        cached = self.enemy_rotor_frame_cache.get(cache_key)
        if cached is not None:
            return cached

        frame_count = 12
        frames = []
        for index in range(frame_count):
            angle = index / frame_count * math.tau
            width_scale = 0.16 + 0.84 * abs(math.cos(angle))
            frame_width = max(4, round(width * width_scale))
            frame_image = image.resize((frame_width, height), self.resample_filter())
            frames.append(ImageTk.PhotoImage(frame_image))
        self.enemy_rotor_frame_cache[cache_key] = frames
        return frames

    # ------------------------------------------------------------------
    # Load everything at once
    # ------------------------------------------------------------------

    def load_all(self) -> None:
        self.load_background_sprite()
        self.load_home_screen_art()
        self.load_game_over_art()
        self.load_helicopter_sprite()
        self.load_combat_art()

    def load_fullscreen_sprite(self, path: Path, width: int = WIDTH, height: int = HEIGHT):
        if Image is None or ImageTk is None or not path.exists():
            return None
        cache_key = (str(path), width, height)
        cached = self.fullscreen_sprite_cache.get(cache_key)
        if cached is not None:
            return cached
        image = self.load_image_asset(path)
        if image is None:
            return None
        scale = min(width / image.width, height / image.height)
        fitted_width = max(1, round(image.width * scale))
        fitted_height = max(1, round(image.height * scale))
        fitted_image = image.resize((fitted_width, fitted_height), self.resample_filter())
        sprite_image = Image.new("RGBA", (width, height), (0, 0, 0, 0))
        sprite_image.paste(fitted_image, ((width - fitted_width) // 2, (height - fitted_height) // 2))
        sprite = ImageTk.PhotoImage(sprite_image)
        self.fullscreen_sprite_cache[cache_key] = sprite
        return sprite
