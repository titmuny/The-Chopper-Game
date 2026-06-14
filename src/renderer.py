"""All canvas drawing / rendering logic for the game."""
from __future__ import annotations

import math
import random
import tkinter as tk

from .constants import GROUND_Y, HEIGHT, HUD_FONT, MAX_LIVES, PLAYER_X, WIDTH
from .models import Enemy

Bounds = tuple[int, int, int, int]
DigitEntry = tuple[tk.PhotoImage, Bounds, int, int]
DigitSprites = dict[str, tk.PhotoImage]
DigitBounds = dict[str, Bounds]


class Renderer:
    """Mixin that provides all draw_* methods.

    Expects the consumer class to expose:
      - self.canvas : tk.Canvas
      - self.sprites : SpriteStore
      - self.state   : str
      - self.score, self.best_score, self.lives : int
      - self.player_y, self.player_velocity : float
      - self.obstacles, self.enemies, self.life_pickups,
        self.player_bullets, self.enemy_bullets, self.particles
      - self.frame_tick, self.rotor_phase, self.menu_phase : int / float
      - self.scroll_offset, self.cloud_scroll, self.cloud_loop_span : float
      - self.cloud_aspect_ratio : float
      - self.screen_shake, self.flash_overlay : float
      - self.hit_cooldown : int
      - self.clouds : list
      - self.menu_buttons : dict
    """

    # ------------------------------------------------------------------ helpers

    def _s(self):
        """Shorthand for the SpriteStore."""
        return self.sprites  # type: ignore[attr-defined]

    def get_screen_shake_offset(self, vertical_ratio: float = 0.45) -> tuple[float, float]:
        if self.screen_shake <= 0.2:
            return 0.0, 0.0
        ox = random.uniform(-self.screen_shake, self.screen_shake)
        oy = random.uniform(-self.screen_shake * vertical_ratio, self.screen_shake * vertical_ratio)
        return ox, oy

    def is_inside_button(self, name: str, x: float, y: float) -> bool:
        rect = self.menu_buttons.get(name)
        if rect is None:
            return False
        x0, y0, x1, y1 = rect
        return x0 <= x <= x1 and y0 <= y <= y1

    # ------------------------------------------------------------------ home

    def draw_home(self) -> None:
        self.canvas.delete("all")
        self.menu_buttons.clear()
        s = self._s()
        if s.home_background_sprite and s.home_buttons_sprite and s.home_title_sprite:
            self._draw_image_home()
            return
        self._draw_fallback_home()

    def _draw_image_home(self) -> None:
        s = self._s()
        self.canvas.create_image(0, 0, image=s.home_background_sprite, anchor="nw")
        if s.home_building_sprite is not None:
            bx = (WIDTH - s.home_building_sprite.width()) / 2
            by = HEIGHT - s.home_building_sprite.height() + 4
            self.canvas.create_image(bx, by, image=s.home_building_sprite, anchor="nw")
        tx = (WIDTH - s.home_title_sprite.width()) / 2
        self.canvas.create_image(tx, 58, image=s.home_title_sprite, anchor="nw")
        self.draw_helicopter(320, 190, menu_mode=False)
        bx = (WIDTH - s.home_buttons_sprite.width()) / 2
        by = 312
        self.canvas.create_image(bx, by, image=s.home_buttons_sprite, anchor="nw")
        bh = s.home_buttons_sprite.height()
        bw = s.home_buttons_sprite.width()
        mid = by + bh / 2
        self.menu_buttons["play"] = (bx, by, bx + bw, mid)
        self.menu_buttons["exit"] = (bx, mid, bx + bw, by + bh)

    def _draw_fallback_home(self) -> None:
        self.draw_menu_background(dimmed=False)
        self.canvas.create_oval(278, 160, 682, 270, fill="#8fd3ff", outline="", stipple="gray50")
        self.draw_title_word(318, 70, "THE", "#ffffff", "#d8d8d8", "#535353", ("Arial Black", 50))
        self.draw_title_word(470, 70, "CHOPPER", "#fff43f", "#d8ba17", "#6d5d16", ("Arial Black", 50))
        self.canvas.create_text(WIDTH / 2, 150,
            text="Fly low, dodge the towers, and survive the city run.",
            fill="#eff9ff", font=("Verdana", 13, "bold"))
        self.draw_helicopter(402, 210, menu_mode=True)
        pulse = 1 + (int(self.menu_phase * 8) % 3)
        play_rect = self.draw_menu_button(346, 304, 614, 366, "PLAY", "#8fd148", "#70a935", "#d4f186", icon="play", pulse=pulse)
        exit_rect = self.draw_menu_button(346, 382, 614, 444, "EXIT", "#8fd148", "#70a935", "#d4f186", icon="exit")
        self.menu_buttons["play"] = play_rect
        self.menu_buttons["exit"] = exit_rect
        self.canvas.create_text(WIDTH / 2, 492, text="Space or Play to start", fill="#ffffff", font=("Verdana", 13, "bold"))
        self.canvas.create_text(WIDTH / 2, 514, text="Space = climb during flight", fill="#e5f5ff", font=("Verdana", 11))

    # ------------------------------------------------------------------ game

    def draw_game(self) -> None:
        self.canvas.delete("all")
        ox, oy = self.get_screen_shake_offset()
        self.draw_background(offset_x=ox, offset_y=oy)
        self.draw_foreground_strip(offset_x=ox, offset_y=oy)
        self.draw_obstacles(offset_x=ox, offset_y=oy)
        self.draw_life_pickups(offset_x=ox, offset_y=oy)
        self.draw_projectiles(offset_x=ox, offset_y=oy)
        self.draw_enemies(offset_x=ox, offset_y=oy)
        self.draw_particles(offset_x=ox, offset_y=oy)
        if self.hit_cooldown <= 0 or (self.frame_tick // 5) % 2 == 0:
            self.draw_helicopter(PLAYER_X + ox, self.player_y + oy)
        self.draw_hud()
        if self.flash_overlay:
            flash = max(0, min(255, self.flash_overlay))
            color = f"#{255:02x}{max(215, 255 - flash // 2):02x}{max(200, 255 - flash // 3):02x}"
            self.canvas.create_rectangle(0, 0, WIDTH, HEIGHT, fill=color, outline="", stipple="gray50")

    # ------------------------------------------------------------------ game over

    def draw_game_over(self) -> None:
        self.canvas.delete("all")
        self.menu_buttons.clear()
        self._draw_game_over_backdrop()
        s = self._s()
        cx = WIDTH / 2

        if s.game_over_title_sprite is not None:
            tx = (WIDTH - s.game_over_title_sprite.width()) / 2
            self.canvas.create_image(tx, 40, image=s.game_over_title_sprite, anchor="nw")
        else:
            self.draw_title_word(cx, 120, "GAME OVER!", "#ff4d43", "#cf3832", "#5f2527", ("Arial Black", 64), anchor="center")

        if s.game_over_score_sprite is not None:
            sx = (WIDTH - s.game_over_score_sprite.width()) / 2
            self.canvas.create_image(sx, 150, image=s.game_over_score_sprite, anchor="nw")
            if not self._draw_game_over_number(cx, 236, self.score):
                self.draw_title_word(cx, 236, str(self.score), "#ffffff", "#d8d8d8", "#575757", ("Arial Black", 30), anchor="center")
            if not self._draw_game_over_number(cx, 359, self.best_score):
                self.draw_title_word(cx, 359, str(self.best_score), "#fff233", "#dabd18", "#6e5f0e", ("Arial Black", 30), anchor="center")
        else:
            self.draw_title_word(cx, 198, "SCORE", "#ffffff", "#d8d8d8", "#575757", ("Arial Black", 46), anchor="center")
            self.draw_title_word(cx, 302, str(self.score), "#ffffff", "#d8d8d8", "#575757", ("Arial Black", 52), anchor="center")
            self.draw_title_word(cx, 360, "BEST", "#9de14b", "#79ba33", "#456126", ("Arial Black", 46), anchor="center")
            self.draw_title_word(cx, 425, str(self.best_score), "#fff233", "#dabd18", "#6e5f0e", ("Arial Black", 52), anchor="center")

        if s.game_over_buttons_sprite is not None:
            bx = (WIDTH - s.game_over_buttons_sprite.width()) / 2
            by = 395
            self.canvas.create_image(bx, by, image=s.game_over_buttons_sprite, anchor="nw")
            split_y = by + s.game_over_buttons_sprite.height() / 2
            restart_rect = (bx, by, bx + s.game_over_buttons_sprite.width(), split_y)
            menu_rect = (bx, split_y, bx + s.game_over_buttons_sprite.width(), by + s.game_over_buttons_sprite.height())
        else:
            restart_rect = self.draw_menu_button(360, 464, 600, 524, "RESTART", "#fff118", "#d6ba00", "#fff88a",
                icon="restart", label_fill="#141414", label_shadow="#6e6409", label_outline="#0f0f0f",
                icon_fill="#111111", icon_accent="#111111")
            menu_rect = self.draw_menu_button(360, 524, 600, 584, "MENU", "#5467bb", "#3b4f9c", "#8c9fea",
                icon="home", label_fill="#ffffff", label_shadow="#d8d8d8", label_outline="#27376d",
                icon_fill="#ffffff", icon_accent="#5467bb")
        self.menu_buttons["restart"] = restart_rect
        self.menu_buttons["menu"] = menu_rect

    def _draw_game_over_backdrop(self) -> None:
        ox, oy = self.get_screen_shake_offset(vertical_ratio=0.6)
        self.draw_background(offset_x=ox, offset_y=oy)
        self.draw_foreground_strip(offset_x=ox, offset_y=oy)
        self.draw_obstacles(offset_x=ox, offset_y=oy)
        self.draw_particles(offset_x=ox, offset_y=oy)
        self.draw_helicopter(PLAYER_X + ox, self.player_y + oy)
        self.canvas.create_rectangle(0, 0, WIDTH, HEIGHT, fill="#5c6573", outline="", stipple="gray50")

    def _draw_game_over_number(self, center_x: float, center_y: float, value: int, spacing: int = 2) -> bool:
        s = self._s()
        return self._draw_digit_string(
            center_x,
            center_y,
            value,
            s.game_over_digit_sprites,
            s.game_over_digit_bounds,
            spacing=spacing,
        )

    # ------------------------------------------------------------------ background

    def draw_background(self, offset_x: float = 0.0, offset_y: float = 0.0, home_mode: bool = False) -> None:
        s = self._s()
        if s.background_sprite is not None:
            scroll_factor = 0.22 if not home_mode else 0.08
            bg_offset = (self.scroll_offset * scroll_factor) % s.background_width
            self.canvas.create_image(-bg_offset + offset_x, offset_y, image=s.background_sprite, anchor="nw")
            self.canvas.create_image(s.background_width - bg_offset + offset_x, offset_y, image=s.background_sprite, anchor="nw")
        else:
            self.canvas.create_rectangle(0, 0, WIDTH, HEIGHT, fill="#9fd7ff", outline="")

        if s.shadow_sprite is not None:
            shadow_offset = (self.scroll_offset * 0.1) % s.shadow_width
            shadow_y = HEIGHT - s.shadow_sprite.height() + 8 + offset_y
            self.canvas.create_image(-shadow_offset + offset_x, shadow_y, image=s.shadow_sprite, anchor="nw")
            self.canvas.create_image(s.shadow_width - shadow_offset + offset_x, shadow_y, image=s.shadow_sprite, anchor="nw")

        for cloud in self.clouds:
            drift = cloud["x"] - self.cloud_scroll + offset_x * 0.15 * cloud["layer"]
            cw = self.cloud_width_for_scale(cloud["scale"])
            ch = max(40, int(cw * self.cloud_aspect_ratio))
            cloud_sprite = s.get_cloud_sprite(cw, ch)
            dy = cloud["y"] + offset_y * 0.1
            if cloud_sprite is None:
                self.draw_cloud(drift, dy, cloud["scale"], cloud["layer"])
                if drift + cw < WIDTH:
                    self.draw_cloud(drift + self.cloud_loop_span, dy, cloud["scale"], cloud["layer"])
                if drift > 0:
                    self.draw_cloud(drift - self.cloud_loop_span, dy, cloud["scale"], cloud["layer"])
                continue
            self.canvas.create_image(drift, dy, image=cloud_sprite, anchor="nw")
            if drift + cw < WIDTH:
                self.canvas.create_image(drift + self.cloud_loop_span, dy, image=cloud_sprite, anchor="nw")
            if drift > 0:
                self.canvas.create_image(drift - self.cloud_loop_span, dy, image=cloud_sprite, anchor="nw")

    def draw_foreground_strip(self, offset_x: float = 0.0, offset_y: float = 0.0) -> None:
        s = self._s()
        self.canvas.create_rectangle(0, GROUND_Y - 22 + offset_y, WIDTH, GROUND_Y + offset_y, fill="#64864d", outline="")
        self.canvas.create_rectangle(0, GROUND_Y + offset_y, WIDTH, HEIGHT + offset_y, fill="#7ba853", outline="")
        if not s.scene_images:
            return
        for name, x, height in [("b4", -14, 124), ("b5", 402, 96), ("b6", 770, 108), ("b8", 930, 118), ("b5", 1110, 96)]:
            image = s.scene_images.get(name)
            if image is None:
                continue
            width = max(64, int(image.width * (height / image.height)))
            sprite = s.get_scene_sprite(name, width, height)
            if sprite is None:
                continue
            self.canvas.create_image(x + offset_x, HEIGHT - height + offset_y, image=sprite, anchor="nw")

    # ------------------------------------------------------------------ obstacles / enemies / pickups / bullets

    def draw_obstacles(self, offset_x: float = 0.0, offset_y: float = 0.0) -> None:
        s = self._s()
        if not s.scene_images:
            return
        for obstacle in self.obstacles:
            bottom_y = obstacle.gap_y + obstacle.gap_height
            bottom_height = GROUND_Y - bottom_y
            self._draw_obstacle_sprite(obstacle.bottom_style, obstacle.x + offset_x,
                bottom_y + offset_y, obstacle.width, bottom_height)

    def _draw_obstacle_sprite(self, sprite_name: str, x: float, y: float, width: float, height: float) -> None:
        s = self._s()
        sprite = s.get_scene_sprite(sprite_name, int(width), int(height))
        if sprite is None:
            return
        self.canvas.create_image(x, y, image=sprite, anchor="nw")

    def draw_enemies(self, offset_x: float = 0.0, offset_y: float = 0.0) -> None:
        for enemy in self.enemies:
            x = enemy.x + offset_x
            y = enemy.y + math.sin(enemy.bob_phase) * enemy.bob_range + offset_y
            if self._draw_enemy_sprite(enemy, x, y):
                continue
            self._draw_fallback_enemy(enemy, x, y)

    def _draw_fallback_enemy(self, enemy: Enemy, x: float, y: float) -> None:
        size = enemy.radius
        self.canvas.create_oval(x - size - 3, y - size - 3, x + size + 3, y + size + 3, fill="#4b344f", outline="")
        self.canvas.create_polygon(
            x - size * 1.6, y, x - size * 0.35, y - size * 0.8, x + size * 1.4, y - size * 0.35,
            x + size * 1.2, y + size * 0.48, x - size * 0.45, y + size * 0.85,
            fill="#ba3e55", outline="#411c2a", width=2, smooth=True)
        self.canvas.create_oval(x - size * 0.12, y - size * 0.28, x + size * 0.58, y + size * 0.24,
            fill="#ffd15c", outline="#5b3723", width=2)
        self.canvas.create_polygon(
            x - size * 1.8, y - size * 0.3, x - size * 2.35, y, x - size * 1.8, y + size * 0.3,
            fill="#ffe36d", outline="")

    def _enemy_body_size(self, enemy: Enemy) -> tuple[int, int]:
        if enemy.kind == "boss":   return (230, 68)
        if enemy.kind == "white":  return (142, 43)
        if enemy.kind == "blue":   return (122, 48)
        return (126, 51)

    def _enemy_rotor_layout(self, enemy: Enemy, body_width: int, body_height: int) -> tuple[int, int, float, float]:
        if enemy.kind == "boss":   return (214, 36, -0.03, -0.48)
        if enemy.kind == "white":  return (130, 20, -0.13, -0.55)
        if enemy.kind == "blue":   return (134, 12, -0.04, -0.50)
        return (96, 15, -0.16, -0.55)

    def _draw_enemy_sprite(self, enemy: Enemy, x: float, y: float) -> bool:
        s = self._s()
        body_width, body_height = self._enemy_body_size(enemy)
        body_sprite = s.get_enemy_sprite(enemy.kind, body_width, body_height)
        if body_sprite is None:
            return False
        rw, rh, rx_factor, ry_factor = self._enemy_rotor_layout(enemy, body_width, body_height)
        rotor_frames = s.get_enemy_rotor_frames(enemy.kind, rw, rh)
        body_left = x - body_width / 2
        body_top = y - body_height / 2
        rotor_cx = x + body_width * rx_factor
        rotor_cy = y + body_height * ry_factor

        if rotor_frames:
            fi = int(self.rotor_phase * 4.6 + enemy.bob_phase * 2.0) % len(rotor_frames)
            self.canvas.create_image(rotor_cx, rotor_cy, image=rotor_frames[fi])

        self.canvas.create_image(body_left, body_top, image=body_sprite, anchor="nw")
        if enemy.max_hp > 0:
            bar_w = body_width * (0.7 if enemy.kind == "boss" else 0.52)
            bar_h = 5 if enemy.kind == "boss" else 4
            hp_ratio = max(0.0, enemy.hp / enemy.max_hp)
            bx = x - bar_w / 2
            by = rotor_cy - rh / 2 - 14
            self.canvas.create_rectangle(bx, by, bx + bar_w, by + bar_h, fill="#351419", outline="#101010")
            self.canvas.create_rectangle(bx, by, bx + bar_w * hp_ratio, by + bar_h, fill="#ff3434", outline="")
        return True

    def draw_life_pickups(self, offset_x: float = 0.0, offset_y: float = 0.0) -> None:
        for pickup in self.life_pickups:
            pulse = math.sin(pickup.pulse_phase) * 2.4
            x = pickup.x + offset_x
            y = pickup.y + offset_y
            size = pickup.radius + pulse
            self.canvas.create_oval(x - size * 1.2, y - size * 1.2, x + size * 1.2, y + size * 1.2,
                fill="#fff3a3", outline="", stipple="gray50")
            self.draw_heart(x, y, size, "#ff4f72", "#7d2232")

    def draw_projectiles(self, offset_x: float = 0.0, offset_y: float = 0.0) -> None:
        s = self._s()
        for bullet in self.player_bullets:
            x, y = bullet.x + offset_x, bullet.y + offset_y
            sprite = s.get_resized_sprite(s.bullet_image, s.bullet_sprite_cache, 46, 12)
            if sprite is not None:
                self.canvas.create_image(x, y, image=sprite)
            else:
                self.canvas.create_oval(x - 10, y - 5, x + 12, y + 5, fill="#fff06a", outline="#6a5414", width=2)
                self.canvas.create_oval(x + 3, y - 3, x + 11, y + 3, fill="#ffffff", outline="")

        for bullet in self.enemy_bullets:
            x, y = bullet.x + offset_x, bullet.y + offset_y
            sprite = s.get_resized_sprite(s.enemy_bullet_image, s.enemy_bullet_sprite_cache, 34, 9)
            if sprite is not None:
                self.canvas.create_image(x, y, image=sprite)
            else:
                self.canvas.create_oval(x - 8, y - 8, x + 8, y + 8, fill="#7b2cff", outline="#2f1859", width=2)
                self.canvas.create_oval(x - 3, y - 3, x + 3, y + 3, fill="#f3d9ff", outline="")

    def draw_particles(self, offset_x: float = 0.0, offset_y: float = 0.0) -> None:
        for p in self.particles:
            ratio = p.life / p.max_life
            size = p.size * max(0.42, ratio)
            glow = size * 1.8
            self.canvas.create_oval(p.x - glow + offset_x, p.y - glow + offset_y,
                p.x + glow + offset_x, p.y + glow + offset_y, fill=p.color, outline="", stipple="gray50")
            self.canvas.create_oval(p.x - size + offset_x, p.y - size + offset_y,
                p.x + size + offset_x, p.y + size + offset_y, fill=p.color, outline="")

    # ------------------------------------------------------------------ HUD

    def draw_hud(self) -> None:
        self.draw_score_number(WIDTH / 2, 54, str(self.score), "#ffffff", anchor="center")
        self.draw_life_meter(24, 24)
        self.draw_level_badge(WIDTH - 18, 14)

    def draw_life_meter(self, x: float, y: float) -> None:
        for i in range(MAX_LIVES):
            fill = "#ff4f72" if i < self.lives else "#6b7c86"
            outline = "#5b202c" if i < self.lives else "#43515a"
            self.draw_heart(x + i * 34, y, 11, fill, outline)

    def draw_level_badge(self, x: float, y: float) -> None:
        s = self._s()
        label_sprite = s.hud_level_small_sprite or s.hud_level_sprite
        if label_sprite is not None:
            digit_text = str(self.current_level())
            digit_entries = self._get_digit_entries(
                digit_text,
                s.hud_level_digit_sprites or s.hud_digit_sprites,
                s.hud_level_digit_bounds or s.hud_digit_bounds,
            )
            if digit_entries:
                label_width = label_sprite.width()
                label_height = label_sprite.height()
                digit_width = sum(entry[2] for entry in digit_entries) + 2 * (len(digit_entries) - 1)
                digit_height = max(entry[3] for entry in digit_entries)
                total_width = label_width + 10 + digit_width
                start_x = x - total_width
                self.canvas.create_image(start_x, y, image=label_sprite, anchor="nw")
                digit_x = start_x + label_width + 10
                digit_y = y + (label_height - digit_height) / 2
                self._draw_digit_entries(digit_x, digit_y, digit_entries, spacing=2)
                return
        text = f"LEVEL {self.current_level()}"
        self.canvas.create_rectangle(x - 124, y - 10, x, y + 26, fill="#27384f", outline="#ffffff", width=2)
        self.canvas.create_text(x - 62, y + 8, text=text, fill="#fff06a", font=HUD_FONT, anchor="center")

    # ------------------------------------------------------------------ helicopter drawing

    def draw_helicopter(self, x: float, y: float, menu_mode: bool = False) -> None:
        s = self._s()
        if s.helicopter_body_sprite is not None:
            self._draw_helicopter_sprite(x, y, menu_mode=menu_mode)
        else:
            self._draw_fallback_helicopter(x, y, menu_mode=menu_mode)

    def _draw_helicopter_sprite(self, x: float, y: float, menu_mode: bool = False) -> None:
        s = self._s()
        draw_x = x - s.helicopter_body_offset[0]
        draw_y = y - s.helicopter_body_offset[1]
        rotor_cx = x + 43
        rotor_cy = y - 24
        self._draw_rotor_sprite(rotor_cx, rotor_cy, 0.0, menu_mode)
        self.canvas.create_image(draw_x, draw_y, image=s.helicopter_body_sprite)

    def _draw_rotor_sprite(self, x: float, y: float, tilt: float, menu_mode: bool) -> None:
        s = self._s()
        if not s.rotor_frames:
            self.draw_rotor_blur(x, y, 138, tilt)
            return
        if menu_mode:
            fi, frame = 0, s.rotor_frames[0]
        else:
            fi = int(self.rotor_phase * 3.8) % len(s.rotor_frames)
            frame = s.rotor_frames[fi]
        fo = s.rotor_frame_offsets[fi]
        self.canvas.create_image(x - fo[0], y - fo[1], image=frame)

    def _draw_fallback_helicopter(self, x: float, y: float, menu_mode: bool = False) -> None:
        body_color = "#eda842" if self.state != "game_over" else "#d77c35"
        stripe_color = "#8b4f5e"
        accent = "#141414"
        window_fill = "#c7d8c8"
        window_shadow = "#a4c6c1"
        cabin_shadow = "#de7a30"
        tilt = 0.0

        self.canvas.create_polygon(
            x - 92, y - 12, x - 28, y - 12, x + 38, y - 8, x + 66, y - 6,
            x + 88, y + 10, x + 94, y + 24, x + 80, y + 32, x - 10, y + 32,
            x - 24, y + 26, x - 38, y - 2, x - 92, y - 2, fill=body_color, outline="")
        self.canvas.create_polygon(
            x - 116, y - 10, x - 92, y - 12, x - 96, y + 8, x - 108, y + 18, x - 116, y + 14,
            fill=body_color, outline="")
        self.canvas.create_polygon(
            x + 58, y - 6, x + 80, y - 6, x + 106, y + 16, x + 86, y + 16, x + 68, y + 10,
            fill=window_fill, outline="#5e6c70", width=2, smooth=True)
        self.canvas.create_rectangle(x - 16, y - 30, x + 28, y - 18, fill="#df7c31", outline="")
        self.canvas.create_polygon(
            x - 20, y - 12, x + 72, y - 12, x + 86, y - 4, x + 94, y + 8,
            x + 94, y + 24, x - 6, y + 24, x - 18, y + 18, x - 24, y + 6,
            fill=cabin_shadow, outline="", stipple="gray50")
        self.canvas.create_rectangle(x + 26, y + 14, x + 98, y + 20, fill=stripe_color, outline="")
        self.canvas.create_rectangle(x - 96, y - 12, x - 28, y - 6, fill=stripe_color, outline="")
        self.canvas.create_rectangle(x - 48, y - 12, x + 4, y - 6, fill="#251017", outline="")
        self.canvas.create_arc(x - 118, y - 42, x - 92, y + 6, start=270, extent=116, style="pieslice", fill="#9d5967", outline="")
        self.canvas.create_rectangle(x - 2, y + 4, x + 10, y + 28, fill="#f0b447", outline="")
        self.canvas.create_rectangle(x - 6, y + 4, x + 2, y + 28, fill="#d96e2d", outline="")
        self.canvas.create_rectangle(x - 18, y - 2, x - 2, y + 18, fill=window_fill, outline="#5e6c70", width=2)
        self.canvas.create_rectangle(x + 8, y - 2, x + 20, y + 18, fill=window_fill, outline="#5e6c70", width=2)
        self.canvas.create_polygon(x + 30, y - 4, x + 48, y - 4, x + 52, y + 14, x + 30, y + 14,
            fill=window_fill, outline="#5e6c70", width=2)
        self.canvas.create_rectangle(x - 10, y - 2, x - 2, y + 18, fill=window_shadow, outline="")
        self.canvas.create_rectangle(x + 8, y - 2, x + 16, y + 18, fill=window_shadow, outline="")
        self.canvas.create_rectangle(x + 30, y - 4, x + 38, y + 14, fill=window_shadow, outline="")
        self.canvas.create_line(x + 4, y + 32, x + 4, y + 52, fill=accent, width=5)
        self.canvas.create_line(x + 34, y + 32, x + 34, y + 52, fill=accent, width=5)
        self.canvas.create_line(x - 18, y + 52, x + 72, y + 52, fill=accent, width=5)
        self.canvas.create_arc(x - 34, y + 34, x - 2, y + 68, start=190, extent=92, style="arc", outline=accent, width=5)
        self.canvas.create_arc(x + 56, y + 34, x + 92, y + 68, start=258, extent=92, style="arc", outline=accent, width=5)
        self.canvas.create_line(x - 2, y + 32, x + 40, y + 32, fill=accent, width=4)
        self.draw_rotor_blur(x - 8, y - 42, 176 if menu_mode else 148, tilt)

    def draw_rotor_blur(self, x: float, y: float, width: float, tilt: float) -> None:
        phase = self.frame_tick % 6
        blur_height = 18 if phase < 3 else 8
        self.canvas.create_oval(x - width / 2, y - blur_height / 2, x + width / 2, y + blur_height / 2,
            fill="#a5d7eb", outline="", stipple="gray50")
        self.canvas.create_line(x - width / 2 + 10, y + tilt * 0.05, x + width / 2 - 10, y - tilt * 0.05,
            fill="#1d313e", width=3)

    # ------------------------------------------------------------------ primitive drawing

    def draw_heart(self, x: float, y: float, size: float, fill: str, outline: str) -> None:
        s = self._s()
        if fill == "#ff4f72" and s.heart_image is not None:
            w = max(8, round(size * 2.55))
            h = max(8, round(size * 2.05))
            sprite = s.get_resized_sprite(s.heart_image, s.heart_sprite_cache, w, h)
            if sprite is not None:
                self.canvas.create_image(x, y + size * 0.1, image=sprite)
                return
        self.canvas.create_oval(x - size, y - size * 0.78, x, y + size * 0.22, fill=fill, outline=outline, width=2)
        self.canvas.create_oval(x, y - size * 0.78, x + size, y + size * 0.22, fill=fill, outline=outline, width=2)
        self.canvas.create_polygon(x - size * 1.05, y - size * 0.2, x + size * 1.05, y - size * 0.2,
            x, y + size * 1.22, fill=fill, outline=outline)

    def _get_digit_entries(self, text: str, digit_sprites: DigitSprites, digit_bounds: DigitBounds) -> list[DigitEntry]:
        digit_entries = []
        for ch in text:
            sprite = digit_sprites.get(ch)
            bounds = digit_bounds.get(ch)
            if sprite is None or bounds is None:
                return []
            left, top, right, bottom = bounds
            digit_entries.append((sprite, bounds, right - left + 1, bottom - top + 1))
        return digit_entries

    def _draw_digit_entries(self, start_x: float, top_y: float, digit_entries: list[DigitEntry], spacing: int = 2) -> None:
        if not digit_entries:
            return
        max_height = max(entry[3] for entry in digit_entries)
        visible_x = start_x
        for sprite, bounds, vw, vh in digit_entries:
            left, top, _r, _b = bounds
            draw_x = visible_x - left
            draw_y = top_y + (max_height - vh) / 2 - top
            self.canvas.create_image(draw_x, draw_y, image=sprite, anchor="nw")
            visible_x += vw + spacing

    def _draw_digit_string(self, center_x: float, center_y: float, value: int | str,
                           digit_sprites: DigitSprites, digit_bounds: DigitBounds, spacing: int = 2) -> bool:
        digit_entries = self._get_digit_entries(str(value), digit_sprites, digit_bounds)
        if not digit_entries:
            return False
        total_width = sum(entry[2] for entry in digit_entries) + spacing * (len(digit_entries) - 1)
        max_height = max(entry[3] for entry in digit_entries)
        start_x = center_x - total_width / 2
        top_y = center_y - max_height / 2
        self._draw_digit_entries(start_x, top_y, digit_entries, spacing=spacing)
        return True

    def draw_score_number(self, x: float, y: float, text: str, fill: str, anchor: str = "center") -> None:
        font = ("Arial Black", 42)
        outline_fill = "#4b5359"
        shadow_fill = "#d7b774"
        for dx, dy in [(-2, 0), (2, 0), (0, -2), (0, 2), (-1, -1), (1, 1), (-1, 1), (1, -1)]:
            self.canvas.create_text(x + dx, y + dy, text=text, fill=outline_fill, font=font, anchor=anchor)
        self.canvas.create_text(x + 1, y + 2, text=text, fill=shadow_fill, font=font, anchor=anchor)
        self.canvas.create_text(x, y, text=text, fill=fill, font=font, anchor=anchor)

    def draw_title_word(self, x: float, y: float, text: str, fill: str, shadow_fill: str, outline_fill: str,
                        font, anchor: str = "nw") -> None:
        for dx, dy in [(-3, 0), (3, 0), (0, -3), (0, 3), (-2, -2), (2, 2), (-2, 2), (2, -2)]:
            self.canvas.create_text(x + dx, y + dy, text=text, fill=outline_fill, font=font, anchor=anchor)
        self.canvas.create_text(x + 3, y + 6, text=text, fill=shadow_fill, font=font, anchor=anchor)
        self.canvas.create_text(x, y, text=text, fill=fill, font=font, anchor=anchor)

    def draw_cloud(self, x: float, y: float, scale: float, layer: float) -> None:
        ws = scale * (0.9 + layer * 0.22)
        for x0, y0, x1, y1 in [(0, 18, 56, 54), (34, 0, 82, 44), (72, 14, 130, 58), (108, 10, 162, 50)]:
            self.canvas.create_oval(x + x0 * ws, y + y0 * scale, x + x1 * ws, y + y1 * scale,
                fill="#ffffff", outline="", stipple="gray25" if layer < 0.8 else "")
        self.canvas.create_line(x + 28 * ws, y + 42 * scale, x + 132 * ws, y + 42 * scale, fill="#dff4ff", width=2)

    # ------------------------------------------------------------------ menu primitives

    def draw_menu_background(self, dimmed: bool) -> None:
        self.canvas.create_rectangle(0, 0, WIDTH, HEIGHT, fill="#57a9e6", outline="")
        for band_y, color in [(120, "#69b5ec"), (250, "#86c2ee"), (390, "#c0dcf0")]:
            self.canvas.create_rectangle(0, band_y, WIDTH, band_y + 70, fill=color, outline="")
        self.draw_menu_cloud(216, 190, 0.95)
        self.draw_menu_cloud(438, 112, 0.58)
        self.draw_menu_cloud(742, 168, 1.02)
        for x, y, w, h, color in [(300, 274, 130, 220, "#a4bad0"), (752, 348, 120, 146, "#b8c7d2"), (836, 304, 106, 190, "#bec9d0")]:
            self.canvas.create_rectangle(x, y, x + w, y + h, fill=color, outline="")
        for x, y, w, h, frame, stripe, cap, style in [
            (74, 248, 116, 278, "#2dbd8c", "#b8d66c", "#e0d898", None),
            (262, 322, 132, 218, "#ffd818", "#6777a8", "#fff6ae", "bag"),
            (418, 188, 220, 352, "#e6e17b", "#8f667d", "#f5e5e5", "tower"),
            (664, 180, 118, 360, "#2f7cc0", "#113f68", "#dfebf7", "slant"),
        ]:
            self.draw_menu_building(x, y, w, h, frame, stripe, cap, style)
        self.draw_bottom_houses()
        if dimmed:
            self.canvas.create_rectangle(0, 0, WIDTH, HEIGHT, fill="#445068", outline="", stipple="gray50")

    def draw_menu_cloud(self, x: float, y: float, scale: float) -> None:
        for x0, y0, x1, y1 in [(0, 22, 62, 64), (34, 0, 86, 48), (78, 16, 144, 62)]:
            self.canvas.create_oval(x + x0 * scale, y + y0 * scale, x + x1 * scale, y + y1 * scale, fill="#fbfaf8", outline="")
        self.canvas.create_rectangle(x + 22 * scale, y + 40 * scale, x + 118 * scale, y + 50 * scale, fill="#fbfaf8", outline="")
        self.canvas.create_line(x + 12 * scale, y + 50 * scale, x + 138 * scale, y + 50 * scale, fill="#ffffff", width=max(1, int(2 * scale)))

    def draw_menu_building(self, x, y, width, height, frame, stripe, cap, style) -> None:
        self.canvas.create_rectangle(x, y, x + width, y + height, fill=frame, outline="")
        if style == "tower":
            self.canvas.create_rectangle(x + width * 0.26, y - 18, x + width * 0.74, y, fill=cap, outline="")
            self.canvas.create_arc(x + width * 0.4, y - 34, x + width * 0.6, y - 4, start=0, extent=180, style="arc", outline=cap, width=4)
        else:
            self.canvas.create_rectangle(x, y, x + width, y + 14, fill=cap, outline="")
        if style == "bag":
            for col in range(4):
                sx0 = x + 18 + col * 28
                self.canvas.create_rectangle(sx0, y + 12, sx0 + 20, y + height, fill=stripe, outline="")
            for by in [y + 46, y + 128, y + 210]:
                self.canvas.create_rectangle(x - 12, by, x + width + 12, by + 8, fill="#fff6ae", outline="")
        elif style == "tower":
            mid = x + width * 0.58
            self.canvas.create_rectangle(mid, y, mid + 14, y + height, fill=cap, outline="")
            block_y = y + 22
            while block_y < y + height - 16:
                self.canvas.create_rectangle(x + 12, block_y, x + width - 18, block_y + 16, fill=stripe, outline="")
                block_y += 26
        elif style == "slant":
            self.canvas.create_rectangle(x, y, x + width, y + height, fill=frame, outline="")
            line_y = y + 18
            while line_y < y + height - 12:
                self.canvas.create_rectangle(x + 10, line_y, x + width - 8, line_y + 10, fill="#4792cf", outline="")
                self.canvas.create_rectangle(x + 10, line_y, x + 34, line_y + 10, fill="#173f64", outline="")
                line_y += 20
            self.canvas.create_line(x + width * 0.1, y + 8, x + width * 0.92, y + height * 0.4, fill=cap, width=8)
        else:
            for col in range(4):
                wx = x + 10 + col * 28
                self.canvas.create_rectangle(wx, y + 18, wx + 20, y + height - 8, fill=stripe, outline="")
                slot_y = y + 30
                while slot_y < y + height - 18:
                    self.canvas.create_rectangle(wx + 4, slot_y, wx + 16, slot_y + 28, fill="#aed66a", outline="")
                    slot_y += 42

    def draw_bottom_houses(self) -> None:
        self.canvas.create_polygon(40, 470, 154, 442, 154, 540, 40, 540, fill="#c88867", outline="")
        self.canvas.create_polygon(40, 470, 154, 442, 154, 420, 40, 450, fill="#a96b65", outline="")
        self.canvas.create_polygon(780, 488, 926, 520, 926, 540, 780, 540, fill="#dfe874", outline="")
        self.canvas.create_polygon(780, 488, 926, 520, 926, 540, 908, 540, 908, 504, 780, 472, fill="#c26f67", outline="")
        self.canvas.create_polygon(536, 500, 696, 500, 696, 540, 536, 540, fill="#5394d4", outline="")
        self.canvas.create_rectangle(536, 494, 696, 506, fill="#f0d8dc", outline="")
        self.canvas.create_rectangle(618, 494, 672, 506, fill="#e6c8ce", outline="")

    def draw_menu_button(self, x0, y0, x1, y1, label, fill, shadow, highlight, icon,
                         pulse=0.0, label_fill="#ffffff", label_shadow="#d8d8d8",
                         label_outline="#1f1f1f", icon_fill="#ffffff", icon_accent=None):
        if pulse:
            x0 -= pulse; y0 -= pulse; x1 += pulse; y1 += pulse
        self.canvas.create_rectangle(x0 + 4, y0 + 5, x1 + 4, y1 + 5, fill="#2f2f2f", outline="", stipple="gray50")
        self.canvas.create_rectangle(x0, y0, x1, y1, fill=shadow, outline="#2f2f2f", width=3)
        self.canvas.create_rectangle(x0 + 4, y0 + 4, x1 - 4, y1 - 6, fill=fill, outline="")
        self.canvas.create_rectangle(x0 + 10, y0 + 8, x1 - 10, y0 + 18, fill=highlight, outline="", stipple="gray50")
        self.draw_button_icon(x0 + 38, (y0 + y1) / 2, icon, fill=icon_fill, accent=icon_accent)
        self.draw_title_word(x0 + 92, y0 + 10, label, label_fill, label_shadow, label_outline, ("Arial Black", 28))
        return (x0, y0, x1, y1)

    def draw_button_icon(self, x, y, icon, fill="#ffffff", accent=None) -> None:
        accent = fill if accent is None else accent
        if icon == "play":
            self.canvas.create_polygon(x - 10, y - 15, x - 10, y + 15, x + 18, y, fill=fill, outline="#2a2a2a", width=2)
        elif icon == "exit":
            self.canvas.create_line(x - 12, y - 14, x - 12, y + 14, fill=fill, width=3)
            self.canvas.create_line(x - 12, y - 14, x + 2, y - 14, fill=fill, width=3)
            self.canvas.create_line(x - 12, y + 14, x + 2, y + 14, fill=fill, width=3)
            self.canvas.create_line(x - 2, y, x + 18, y, fill=fill, width=4)
            self.canvas.create_line(x + 8, y - 10, x + 18, y, fill=fill, width=4)
            self.canvas.create_line(x + 8, y + 10, x + 18, y, fill=fill, width=4)
        elif icon == "restart":
            self.canvas.create_arc(x - 18, y - 18, x + 18, y + 18, start=40, extent=270, style="arc", outline=fill, width=4)
            self.canvas.create_polygon(x - 5, y - 18, x - 18, y - 14, x - 8, y - 4, fill=fill, outline="")
        elif icon == "home":
            self.canvas.create_polygon(x - 18, y - 1, x, y - 18, x + 18, y - 1, fill=fill, outline="")
            self.canvas.create_rectangle(x - 12, y - 1, x + 12, y + 17, fill=fill, outline="")
            self.canvas.create_rectangle(x - 3, y + 4, x + 3, y + 17, fill=accent, outline="")

    def draw_panel(self, x0, y0, x1, y1, fill, accent) -> None:
        self.canvas.create_rectangle(x0, y0, x1, y1, fill=fill, outline=accent, width=3)
        self.canvas.create_rectangle(x0 + 8, y0 + 8, x1 - 8, y1 - 8, outline="#ffffff", width=1)
        self.canvas.create_line(x0 + 12, y0 + 18, x1 - 12, y0 + 18, fill="#ffffff", width=2)
