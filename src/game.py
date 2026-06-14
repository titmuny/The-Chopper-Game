"""ChopperGame - main class that wires together logic, rendering and sprites."""
import random
import tkinter as tk

from .constants import (
    BACKGROUND_MUSIC_PATH,
    FRAME_MS,
    HEIGHT,
    LIFT,
    MAX_LIVES,
    PLAYER_X,
    WIDTH,
)
from .core import AudioPlayer, DifficultyCurve, FrameScheduler
from .game_logic import GameLogic
from .models import Ambience, Enemy, LifePickup, Obstacle, Particle, Projectile
from .renderer import Renderer
from .sprite_loader import SpriteStore


class ChopperGame(GameLogic, Renderer):
    """Main game class.  Inherits simulation from GameLogic and drawing from Renderer."""

    def __init__(self, root: tk.Tk) -> None:
        self.root = root
        self.audio = AudioPlayer(BACKGROUND_MUSIC_PATH)
        self.difficulty = DifficultyCurve()
        self.ambience = Ambience()
        self.sprites = SpriteStore()
        self.scheduler = FrameScheduler(root, FRAME_MS, self.game_loop)

        self.root.title("The Chopper")
        self.root.resizable(False, False)
        self.root.configure(bg="#b9ddf4")

        self.canvas = tk.Canvas(root, width=WIDTH, height=HEIGHT, bg="#9fd7ff", highlightthickness=0)
        self.canvas.pack()

        # --- game state ---
        self.state = "home"
        self.after_id = None
        self.score = 0
        self.best_score = 0
        self.lives = MAX_LIVES
        self.hit_cooldown = 0
        self.player_y = HEIGHT / 2
        self.player_velocity = 0.0
        self.obstacles: list[Obstacle] = []
        self.enemies: list[Enemy] = []
        self.life_pickups: list[LifePickup] = []
        self.player_bullets: list[Projectile] = []
        self.enemy_bullets: list[Projectile] = []
        self.enemy_spawn_timer = 0
        self.life_pickup_spawn_timer = 0
        self.player_shot_cooldown = 0
        self.scroll_offset = 0.0
        self.clouds: list[dict] = []
        self.frame_tick = 0
        self.rotor_phase = 0.0
        self.menu_phase = 0.0
        self.sun_phase = 0.0
        self.score_flash = 0
        self.screen_shake = 0.0
        self.flash_overlay = 0
        self.engine_flicker = 0.0
        self.obstacle_style_index = 0
        self.boss_spawned = False
        self.spawned_boss_levels: set[int] = set()
        self.particles: list[Particle] = []
        self.menu_buttons: dict[str, tuple[float, float, float, float]] = {}
        self.cloud_scroll = 0.0
        self.cloud_loop_span = WIDTH + 260
        self.cloud_aspect_ratio = 0.42

        # --- key/mouse bindings ---
        self.root.bind("<space>", self.on_space)
        self.root.bind("<Key-f>", self.on_fire)
        self.root.bind("<Control_L>", self.on_fire)
        self.root.bind("<Key-r>", self.on_restart)
        self.root.bind("<Button-1>", self.on_click)

        # --- load assets then start ---
        self.sprites.load_all()
        self.start_home_screen()

    # ------------------------------------------------------------------ screen transitions

    def start_home_screen(self) -> None:
        self.state = "home"
        self.cancel_loop()
        self.seed_ambience()
        self.draw_home()
        self.schedule_loop()

    def start_game(self) -> None:
        self.state = "playing"
        self.score = 0
        self.lives = MAX_LIVES
        self.hit_cooldown = 0
        self.player_y = HEIGHT / 2
        self.player_velocity = 0.0
        self.scroll_offset = 0.0
        self.seed_ambience()
        self.obstacles = []
        self.enemies = []
        self.life_pickups = []
        self.player_bullets = []
        self.enemy_bullets = []
        self.enemy_spawn_timer = 44
        self.life_pickup_spawn_timer = random.randint(260, 420)
        self.player_shot_cooldown = 0
        self.obstacle_style_index = 0
        self.boss_spawned = False
        self.spawned_boss_levels = set()
        self.particles = []
        self.score_flash = 0
        self.screen_shake = 0.0
        self.flash_overlay = 0
        x = WIDTH + 180
        while x < WIDTH + 220:
            obstacle = self.make_obstacle(x)
            self.obstacles.append(obstacle)
            x += obstacle.width + obstacle.gap_after
        self.schedule_loop()

    # ------------------------------------------------------------------ scheduler helpers

    def schedule_loop(self) -> None:
        self.scheduler.schedule_once()
        self.after_id = self.scheduler.after_id

    def cancel_loop(self) -> None:
        self.scheduler.cancel()
        self.after_id = None

    # ------------------------------------------------------------------ input handlers

    def on_space(self, _event=None) -> None:
        if self.state in ("home", "game_over"):
            self.start_game()
            return
        self.player_velocity = LIFT
        self.engine_flicker = 1.0

    def on_fire(self, _event=None) -> None:
        if self.state != "playing" or self.player_shot_cooldown > 0:
            return
        self.player_bullets.append(Projectile(
            x=PLAYER_X + 74, y=self.player_y + 6,
            vx=self.player_bullet_speed_for_level(), vy=0.0,
            radius=5.0, owner="player",
        ))
        self.player_shot_cooldown = self.player_shot_delay_for_level()

    def on_click(self, event=None) -> None:
        if event is None:
            return
        if self.state == "home":
            if self.is_inside_button("play", event.x, event.y):
                self.start_game()
            elif self.is_inside_button("exit", event.x, event.y):
                self.root.destroy()
            return
        if self.state == "game_over":
            if self.is_inside_button("restart", event.x, event.y):
                self.start_game()
            elif self.is_inside_button("menu", event.x, event.y):
                self.start_home_screen()
            return
        if self.state == "playing":
            self.on_fire()

    def on_restart(self, _event=None) -> None:
        if self.state == "game_over":
            self.start_game()

    # ------------------------------------------------------------------ main loop

    def game_loop(self) -> None:
        self.update_scene()
        if self.state == "home":
            self.draw_home()
        elif self.state == "game_over":
            self.draw_game_over()
        else:
            self.draw_game()
        self.scheduler.schedule_next()
        self.after_id = self.scheduler.after_id


def main() -> None:
    root = tk.Tk()
    ChopperGame(root)
    root.mainloop()


if __name__ == "__main__":
    main()
