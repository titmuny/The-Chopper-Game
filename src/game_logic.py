"""Game physics, spawning, collision detection, and particle logic."""
from __future__ import annotations

import math
import random

from .constants import (
    ENEMY_BULLET_SPEED,
    ENEMY_MIN_PLAYER_DISTANCE,
    ENEMY_RIGHT_MAX_X,
    ENEMY_SPAWN_MAX,
    ENEMY_SPAWN_MAX_X,
    ENEMY_SPAWN_MIN,
    ENEMY_SPAWN_MIN_X,
    GRAVITY,
    GROUND_Y,
    LIFT,
    LIFE_PICKUP_SPAWN_MAX,
    LIFE_PICKUP_SPAWN_MIN,
    MAX_LIVES,
    PLAYER_HIT_COOLDOWN,
    PLAYER_X,
    WIDTH,
)
from .models import Enemy, LifePickup, Obstacle, ObstacleSpec, Particle, Projectile


class GameLogic:
    """Mixin for all update / simulation methods.

    Expects the same attribute surface as Renderer (see renderer.py).
    Also needs:
      - self.difficulty : DifficultyCurve
      - self.audio      : AudioPlayer
    """

    # ------------------------------------------------------------------ difficulty helpers

    def difficulty_speed(self) -> float:
        return self.difficulty.speed(self.score)

    def difficulty_gap(self) -> float:
        return self.difficulty.gap(self.score)

    def current_level(self) -> int:
        return self.difficulty.current_level(self.score)

    def enemy_left_bound(self) -> float:
        return max(WIDTH / 2, PLAYER_X + ENEMY_MIN_PLAYER_DISTANCE - 40)

    def random_enemy_target_x(self, boss: bool = False) -> float:
        left = self.enemy_left_bound() + (24 if boss else 0)
        right = ENEMY_RIGHT_MAX_X - (24 if boss else 0)
        return right if left >= right else random.uniform(left, right)

    def random_enemy_target_y(self, boss: bool = False) -> float:
        top = 128 if boss else 94
        bottom = GROUND_Y - (168 if boss else 112)
        return random.uniform(top, bottom)

    def enemy_hp_for_level(self, level: int) -> int:
        return self.difficulty.enemy_hp(level)

    def boss_hp_for_level(self, level: int) -> int:
        return self.difficulty.boss_hp(level)

    def player_shot_delay_for_level(self) -> int:
        return self.difficulty.player_shot_delay(self.current_level())

    def player_bullet_speed_for_level(self) -> float:
        return self.difficulty.player_bullet_speed(self.current_level())

    def enemy_shot_delay_range(self, level: int, boss: bool = False) -> tuple[int, int]:
        return self.difficulty.enemy_shot_delay_range(level, boss)

    # ------------------------------------------------------------------ factory methods

    def obstacle_specs(self) -> list[ObstacleSpec]:
        return [
            ObstacleSpec("b7", 300, 40, lane_offset=-18),
            ObstacleSpec("b2", 340, 28, lane_offset=10),
            ObstacleSpec("b8", 278, 22, lane_offset=-42, drift_range=18.0, drift_speed=0.045),
            ObstacleSpec("b3", 438, 36, lane_offset=24),
            ObstacleSpec("b7", 360, 32, lane_offset=-10),
            ObstacleSpec("b1", 474, 44, lane_offset=42),
            ObstacleSpec("b8", 322, 26, lane_offset=12, drift_range=14.0, drift_speed=0.055),
            ObstacleSpec("b2", 348, 20, lane_offset=-8),
            ObstacleSpec("b3", 500, 52, lane_offset=54),
        ]

    def make_obstacle(self, x: float) -> Obstacle:
        specs = self.obstacle_specs()
        spec = specs[self.obstacle_style_index % len(specs)]
        self.obstacle_style_index += 1
        level = self.current_level()
        width = self.sprites.obstacle_width_for(spec.style, spec.bottom_height)
        gap_height = spec.bottom_height
        base_gap_y = GROUND_Y - (gap_height * 2) + spec.lane_offset
        gap_y = max(116, min(GROUND_Y - gap_height - 84, base_gap_y))
        return Obstacle(
            x=x, gap_y=gap_y, gap_height=gap_height, base_gap_y=gap_y,
            width=width,
            gap_after=max(10, spec.gap_after - (level - 1) * 3),
            bottom_style=spec.style,
            drift_phase=random.uniform(0.0, math.tau),
            drift_speed=spec.drift_speed + (level - 1) * 0.004,
            drift_range=spec.drift_range + (level - 1) * 1.2,
        )

    def make_enemy(self) -> Enemy:
        level = self.current_level()
        boss_active = any(e.kind == "boss" for e in self.enemies)
        boss_level = level if level % 10 == 0 else None
        if boss_level is not None and boss_level not in self.spawned_boss_levels and not boss_active:
            self.spawned_boss_levels.add(boss_level)
            tx = self.random_enemy_target_x(boss=True)
            ty = self.random_enemy_target_y(boss=True)
            hp = self.boss_hp_for_level(level)
            smin, smax = self.enemy_shot_delay_range(level, boss=True)
            return Enemy(
                x=random.uniform(WIDTH + 120, WIDTH + 220),
                y=ty, speed=random.uniform(1.0, 1.35) + level * 0.015,
                radius=58.0, bob_phase=random.uniform(0.0, math.tau), bob_range=10.0,
                shoot_timer=random.randint(smin, smax), kind="boss", hp=hp, max_hp=hp,
                target_x=tx, target_y=ty, move_timer=random.randint(80, 150),
            )

        kinds = ["red", "blue", "white"]
        kind = kinds[(self.score + len(self.enemies) + random.randint(0, 2)) % len(kinds)]
        tx = self.random_enemy_target_x()
        ty = self.random_enemy_target_y()
        hp = self.enemy_hp_for_level(level)
        smin, smax = self.enemy_shot_delay_range(level)
        return Enemy(
            x=random.uniform(ENEMY_SPAWN_MIN_X, ENEMY_SPAWN_MAX_X),
            y=ty, speed=random.uniform(1.2, 2.3) + (level - 1) * 0.12,
            radius=random.uniform(17, 23) + min(4, (level - 1) * 0.35),
            bob_phase=random.uniform(0.0, math.tau),
            bob_range=random.uniform(10.0, 24.0) + (level - 1) * 0.8,
            shoot_timer=random.randint(smin, smax), kind=kind, hp=hp, max_hp=hp,
            target_x=tx, target_y=ty, move_timer=random.randint(70, 160),
        )

    def make_life_pickup(self) -> LifePickup:
        return LifePickup(
            x=WIDTH + random.randint(90, 220),
            y=random.uniform(92, GROUND_Y - 116),
            speed=random.uniform(0.35, 0.9),
            radius=18.0,
            pulse_phase=random.uniform(0.0, math.tau),
        )

    # ------------------------------------------------------------------ main update

    def update_scene(self) -> None:
        self.frame_tick += 1
        self.rotor_phase += 0.54 + self.difficulty_speed() * 0.02
        self.menu_phase += 0.05
        self.sun_phase += 0.02
        self.score_flash = max(0, self.score_flash - 1)
        shake_decay = 0.92 if self.state == "game_over" else 0.85
        self.screen_shake *= shake_decay
        self.flash_overlay = max(0, self.flash_overlay - 9)
        self.engine_flicker *= 0.88
        self.hit_cooldown = max(0, self.hit_cooldown - 1)
        self.player_shot_cooldown = max(0, self.player_shot_cooldown - 1)
        self.update_clouds(0 if self.state == "home" else self.difficulty_speed())
        self.update_particles()

        if self.state == "playing":
            self.update_game()

    def update_game(self) -> None:
        speed = self.difficulty_speed()
        self.player_velocity += GRAVITY
        self.player_y += self.player_velocity
        self.scroll_offset = (self.scroll_offset + speed) % max(1, self.sprites.background_width)

        updated = []
        rightmost_right = max((ob.x + ob.width for ob in self.obstacles), default=WIDTH)
        for obstacle in self.obstacles:
            obstacle.x -= speed
            if obstacle.drift_range > 0:
                obstacle.drift_phase += obstacle.drift_speed
                obstacle.gap_y = max(116, min(GROUND_Y - obstacle.gap_height - 84,
                    obstacle.base_gap_y + math.sin(obstacle.drift_phase) * obstacle.drift_range))
            if not obstacle.scored and obstacle.x + obstacle.width < PLAYER_X:
                obstacle.scored = True
                self.score += 1
                self.best_score = max(self.best_score, self.score)
                self.score_flash = 14
                self.screen_shake = 4.5
                self.emit_score_burst(obstacle.x + obstacle.width / 2, obstacle.gap_y + obstacle.gap_height - 26)
            if obstacle.x + obstacle.width > -10:
                updated.append(obstacle)

        self.obstacles = updated
        while rightmost_right < WIDTH + 220:
            obstacle = self.make_obstacle(rightmost_right)
            obstacle.x += obstacle.gap_after
            self.obstacles.append(obstacle)
            rightmost_right = obstacle.x + obstacle.width

        self.update_enemies(speed)
        self.auto_fire()
        self.update_projectiles(speed)
        self.update_life_pickups(speed)
        self.handle_projectile_collisions()

        if self.check_boundary_collision():
            self.lives = 0
            self.trigger_game_over()
            return
        if self.check_collision():
            self.damage_player()

    def update_enemies(self, speed: float) -> None:
        level = self.current_level()
        self.enemy_spawn_timer -= 1
        if self.enemy_spawn_timer <= 0:
            self.enemies.append(self.make_enemy())
            spawn_max = max(34, ENEMY_SPAWN_MAX - self.score * 2 - level * 5)
            spawn_min = max(24, ENEMY_SPAWN_MIN - self.score - level * 4)
            self.enemy_spawn_timer = random.randint(spawn_min, max(spawn_min + 1, spawn_max))

        updated: list[Enemy] = []
        for enemy in self.enemies:
            if enemy.x > ENEMY_RIGHT_MAX_X:
                enemy.x = max(enemy.target_x, enemy.x - speed - enemy.speed)
            else:
                enemy.move_timer -= 1
                ms = 0.018 + enemy.speed * 0.012
                enemy.x += (enemy.target_x - enemy.x) * ms
                enemy.y += (enemy.target_y - enemy.y) * ms
                if enemy.move_timer <= 0 or (abs(enemy.x - enemy.target_x) < 5 and abs(enemy.y - enemy.target_y) < 5):
                    enemy.target_x = self.random_enemy_target_x(boss=enemy.kind == "boss")
                    enemy.target_y = self.random_enemy_target_y(boss=enemy.kind == "boss")
                    enemy.move_timer = random.randint(80, 160) if enemy.kind == "boss" else random.randint(65, 145)
                enemy.x = max(self.enemy_left_bound(), min(ENEMY_RIGHT_MAX_X, enemy.x))
                enemy.y = max(86, min(GROUND_Y - 92, enemy.y))
            enemy.bob_phase += 0.08
            enemy.shoot_timer -= 1
            enemy_y = enemy.y + math.sin(enemy.bob_phase) * enemy.bob_range
            if enemy.shoot_timer <= 0 and -20 < enemy.x < WIDTH + 20:
                self.fire_enemy_bullet(enemy.x - enemy.radius, enemy_y)
                smin, smax = self.enemy_shot_delay_range(level, boss=enemy.kind == "boss")
                enemy.shoot_timer = random.randint(smin, smax)
            if enemy.x + enemy.radius > -20:
                updated.append(enemy)
        self.enemies = updated

    def auto_fire(self) -> None:
        if self.player_shot_cooldown > 0:
            return
        if any(e.x > PLAYER_X for e in self.enemies):
            self.on_fire()

    def fire_enemy_bullet(self, x: float, y: float) -> None:
        speed = ENEMY_BULLET_SPEED + (self.current_level() - 1) * 0.22
        tx, ty = PLAYER_X + 18, self.player_y
        dx, dy = tx - x, ty - y
        dist = max(1.0, math.hypot(dx, dy))
        self.enemy_bullets.append(Projectile(x=x, y=y, vx=dx / dist * speed, vy=dy / dist * speed, radius=6.0, owner="enemy"))

    def update_projectiles(self, speed: float) -> None:
        surviving = []
        for b in self.player_bullets:
            b.x += b.vx
            b.y += b.vy
            if b.x < WIDTH + 40:
                surviving.append(b)
        self.player_bullets = surviving

        updated = []
        for b in self.enemy_bullets:
            b.x += b.vx - speed * 0.12
            b.y += b.vy
            if -30 < b.x < WIDTH + 40 and 0 < b.y < GROUND_Y:
                updated.append(b)
        self.enemy_bullets = updated

    def update_life_pickups(self, speed: float) -> None:
        self.life_pickup_spawn_timer -= 1
        if self.life_pickup_spawn_timer <= 0:
            if self.lives < MAX_LIVES:
                self.life_pickups.append(self.make_life_pickup())
            delay = (self.current_level() - 1) * 18
            self.life_pickup_spawn_timer = random.randint(LIFE_PICKUP_SPAWN_MIN + delay, LIFE_PICKUP_SPAWN_MAX + delay)

        updated = []
        for pickup in self.life_pickups:
            pickup.x -= speed + pickup.speed
            pickup.pulse_phase += 0.12
            if pickup.x + pickup.radius > -20:
                updated.append(pickup)
        self.life_pickups = updated

    def handle_projectile_collisions(self) -> None:
        surviving: list[Projectile] = []
        hit_enemies: set[int] = set()
        for bullet in self.player_bullets:
            hit_index = None
            for idx, enemy in enumerate(self.enemies):
                ey = enemy.y + math.sin(enemy.bob_phase) * enemy.bob_range
                hr = enemy.radius + bullet.radius
                if (bullet.x - enemy.x) ** 2 + (bullet.y - ey) ** 2 <= hr ** 2:
                    hit_index = idx
                    break
            if hit_index is None:
                surviving.append(bullet)
                continue
            hit_enemies.add(hit_index)
            enemy = self.enemies[hit_index]
            ey = enemy.y + math.sin(enemy.bob_phase) * enemy.bob_range
            enemy.hp -= 1
            if enemy.hp <= 0:
                self.score += 5 if enemy.kind == "boss" else 1
                self.best_score = max(self.best_score, self.score)
                self.score_flash = 16 if enemy.kind == "boss" else 12
                self.screen_shake = 8.0 if enemy.kind == "boss" else 4.0
                self.emit_score_burst(enemy.x, ey)
            else:
                self.screen_shake = 3.0
                self.emit_sparks(enemy.x, ey, "#ffe06b", 8)
        self.player_bullets = surviving
        if hit_enemies:
            self.enemies = [e for i, e in enumerate(self.enemies) if i not in hit_enemies or e.hp > 0]

        surviving_eb = []
        for bullet in self.enemy_bullets:
            if self.circle_hits_player(bullet.x, bullet.y, bullet.radius + 4):
                self.damage_player()
                continue
            surviving_eb.append(bullet)
        self.enemy_bullets = surviving_eb

    # ------------------------------------------------------------------ collision helpers

    def check_collision(self) -> bool:
        bottom = self.player_y + 18
        for obstacle in self.obstacles:
            within_x = PLAYER_X + 40 > obstacle.x and PLAYER_X - 40 < obstacle.x + obstacle.width
            if within_x and bottom > obstacle.gap_y + obstacle.gap_height:
                return True
        for enemy in self.enemies:
            ey = enemy.y + math.sin(enemy.bob_phase) * enemy.bob_range
            if self.circle_hits_player(enemy.x, ey, enemy.radius + 8):
                self.enemies.remove(enemy)
                return True
        self.collect_life_pickups()
        return False

    def check_boundary_collision(self) -> bool:
        return self.player_y - 18 <= 8 or self.player_y + 18 >= GROUND_Y - 4

    def circle_hits_player(self, x: float, y: float, radius: float) -> bool:
        pl, pr = PLAYER_X - 44, PLAYER_X + 48
        pt, pb = self.player_y - 24, self.player_y + 26
        cx = min(max(x, pl), pr)
        cy = min(max(y, pt), pb)
        return (x - cx) ** 2 + (y - cy) ** 2 <= radius ** 2

    def collect_life_pickups(self) -> None:
        remaining = []
        for pickup in self.life_pickups:
            if self.circle_hits_player(pickup.x, pickup.y, pickup.radius + 8):
                if self.lives < MAX_LIVES:
                    self.lives += 1
                    self.score_flash = 12
                    self.emit_score_burst(pickup.x, pickup.y)
                continue
            remaining.append(pickup)
        self.life_pickups = remaining

    def damage_player(self) -> None:
        if self.hit_cooldown > 0:
            return
        self.lives -= 1
        self.hit_cooldown = PLAYER_HIT_COOLDOWN
        self.screen_shake = 10
        self.flash_overlay = 90
        self.player_velocity = LIFT * 0.45
        if self.lives <= 0:
            self.trigger_game_over()

    def trigger_game_over(self) -> None:
        self.state = "game_over"
        self.best_score = max(self.best_score, self.score)
        self.screen_shake = 14
        self.flash_overlay = 120
        self.particles = []

    # ------------------------------------------------------------------ ambience delegation

    def update_clouds(self, speed: float) -> None:
        self.ambience.update_clouds(speed, self.frame_tick)
        self.cloud_scroll = self.ambience.cloud_scroll

    def cloud_width_for_scale(self, scale: float) -> int:
        return self.ambience.cloud_width_for_scale(scale)

    def compute_cloud_loop_span(self) -> float:
        return self.ambience.compute_cloud_loop_span()

    def seed_ambience(self) -> None:
        self.ambience.seed()
        self.clouds = self.ambience.clouds
        self.cloud_scroll = self.ambience.cloud_scroll
        self.cloud_loop_span = self.ambience.cloud_loop_span

    # ------------------------------------------------------------------ particles

    def emit_score_burst(self, x: float, y: float) -> None:
        for _ in range(14):
            self.particles.append(Particle(
                x=x, y=y,
                vx=random.uniform(-2.5, 2.5), vy=random.uniform(-3.4, 0.2),
                life=20, max_life=20, size=random.uniform(4, 8),
                color=random.choice(["#ffe180", "#7cecff", "#ffd27a"]),
                drift=random.uniform(-0.08, 0.08),
            ))

    def emit_sparks(self, x: float, y: float, color: str, count: int) -> None:
        for _ in range(count):
            self.particles.append(Particle(
                x=x + random.uniform(-8.0, 8.0), y=y + random.uniform(-5.0, 5.0),
                vx=random.uniform(-2.2, 2.2), vy=random.uniform(-2.6, 1.0),
                life=random.randint(10, 17), max_life=17, size=random.uniform(2.5, 5.5),
                color=color, drift=random.uniform(-0.05, 0.05),
            ))

    def update_particles(self) -> None:
        next_particles = []
        for p in self.particles:
            p.x += p.vx
            p.y += p.vy
            p.vx += p.drift
            p.vy += 0.08
            p.life -= 1
            p.size *= 0.97
            if p.life > 0 and p.size > 1:
                next_particles.append(p)
        self.particles = next_particles
