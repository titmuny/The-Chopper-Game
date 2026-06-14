import math
from dataclasses import dataclass

from .constants import HEIGHT, OBSTACLE_WIDTH, WIDTH


@dataclass
class Obstacle:
    x: float
    gap_y: float
    gap_height: float
    base_gap_y: float
    width: float = OBSTACLE_WIDTH
    gap_after: float = 58.0
    bottom_style: str = "b2"
    drift_phase: float = 0.0
    drift_speed: float = 0.0
    drift_range: float = 0.0
    scored: bool = False


@dataclass(frozen=True)
class ObstacleSpec:
    style: str
    bottom_height: int
    gap_after: int
    lane_offset: int = 0
    drift_range: float = 0.0
    drift_speed: float = 0.0


@dataclass
class Particle:
    x: float
    y: float
    vx: float
    vy: float
    life: int
    max_life: int
    size: float
    color: str
    drift: float = 0.0


@dataclass
class Enemy:
    x: float
    y: float
    speed: float
    radius: float
    bob_phase: float
    bob_range: float
    shoot_timer: int
    kind: str
    hp: int = 1
    max_hp: int = 1
    target_x: float = WIDTH - 140
    target_y: float = HEIGHT / 2
    move_timer: int = 0


@dataclass
class LifePickup:
    x: float
    y: float
    speed: float
    radius: float
    pulse_phase: float


@dataclass
class Projectile:
    x: float
    y: float
    vx: float
    vy: float
    radius: float
    owner: str


class Ambience:
    """Background clouds shared between the home and game screens."""

    def __init__(self) -> None:
        self.clouds: list[dict[str, float]] = []
        self.cloud_scroll = 0.0
        self.cloud_loop_span = WIDTH + 260

    def seed(self) -> None:
        self.clouds = [
            {"x": 72.0, "base_y": 86.0, "y": 86.0, "scale": 0.94, "layer": 0.96, "float_amp": 4.0, "float_phase": 0.2},
            {"x": 338.0, "base_y": 150.0, "y": 150.0, "scale": 0.68, "layer": 0.82, "float_amp": 3.2, "float_phase": 1.6},
            {"x": 618.0, "base_y": 108.0, "y": 108.0, "scale": 0.84, "layer": 0.88, "float_amp": 3.6, "float_phase": 2.7},
            {"x": 930.0, "base_y": 170.0, "y": 170.0, "scale": 0.6, "layer": 0.76, "float_amp": 2.8, "float_phase": 4.1},
        ]
        self.cloud_scroll = 0.0
        self.cloud_loop_span = self.compute_cloud_loop_span()

    def cloud_width_for_scale(self, scale: float) -> int:
        return max(132, int(232 * scale))

    def compute_cloud_loop_span(self) -> float:
        if not self.clouds:
            return WIDTH + 260
        right_edge = max(cloud["x"] + self.cloud_width_for_scale(cloud["scale"]) for cloud in self.clouds)
        return max(WIDTH + 200, right_edge + 120)

    def update_clouds(self, speed: float, frame_tick: int) -> None:
        self.cloud_scroll = (self.cloud_scroll + 1.1 + speed * 0.16) % self.cloud_loop_span
        for cloud in self.clouds:
            float_offset = math.sin(frame_tick * 0.018 + cloud["float_phase"]) * cloud["float_amp"]
            cloud["y"] += (cloud["base_y"] + float_offset - cloud["y"]) * 0.08
