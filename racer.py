from __future__ import annotations

import math
import random
from dataclasses import dataclass
from pathlib import Path
from typing import Any
import pygame


CAR_PALETTE: dict[str, tuple[int, int, int]] = {
    "red": (220, 53, 69),
    "blue": (37, 99, 235),
    "green": (22, 163, 74),
    "yellow": (234, 179, 8),
    "white": (241, 245, 249),
}

DIFFICULTY_CONFIG: dict[str, dict[str, float]] = {
    "easy": {
        "base_speed": 250.0,
        "traffic_interval": 1.45,
        "hazard_interval": 1.65,
        "scaling": 0.8,
        "target_distance": 1200.0,
    },
    "normal": {
        "base_speed": 320.0,
        "traffic_interval": 1.10,
        "hazard_interval": 1.25,
        "scaling": 1.0,
        "target_distance": 1500.0,
    },
    "hard": {
        "base_speed": 395.0,
        "traffic_interval": 0.80,
        "hazard_interval": 0.90,
        "scaling": 1.3,
        "target_distance": 1800.0,
    },
}


@dataclass
class TrafficCar:
    lane: int
    x: float
    y: float
    width: int
    height: int
    speed: float
    color: tuple[int, int, int]

    @property
    def rect(self) -> pygame.Rect:
        return pygame.Rect(int(self.x), int(self.y), self.width, self.height)


@dataclass
class RoadHazard:
    # kind: "barrier" | "oil" | "pothole" | "slow_zone" | "speed_bump" | "nitro_strip" | "moving_barrier"
    kind: str
    lane: int
    x: float
    y: float
    width: int
    height: int
    triggered: bool = False
    move_dir: float = 1.0
    move_range: float = 48.0
    origin_x: float = 0.0

    @property
    def rect(self) -> pygame.Rect:
        return pygame.Rect(int(self.x), int(self.y), self.width, self.height)


@dataclass
class PowerUpItem:
    # kind: "nitro" | "shield" | "repair"
    kind: str
    lane: int
    x: float
    y: float
    radius: int
    ttl: float

    @property
    def rect(self) -> pygame.Rect:
        return pygame.Rect(
            int(self.x - self.radius),
            int(self.y - self.radius),
            self.radius * 2,
            self.radius * 2,
        )


class RacerGame:
    """
    Расширенная гоночная логика для TSIS 3 (без дублирования базовых механик
    из Practice 10–11: управление авто, прокрутка полос, монеты и рост скорости врагов).
    """

    def __init__(
        self,
        width: int,
        height: int,
        player_name: str,
        settings: dict[str, Any],
        assets_dir: Path,
    ) -> None:
        self.width = width
        self.height = height
        self.player_name = player_name
        self.assets_dir = assets_dir

        self.lane_count = 4
        self.road_width = 440
        self.road_left = (self.width - self.road_width) // 2
        self.road_right = self.road_left + self.road_width
        self.lane_width = self.road_width / self.lane_count

        self.player_width = 44
        self.player_height = 76
        self.current_lane = 1
        self.player_x = self._lane_center_x(self.current_lane) - self.player_width / 2
        self.player_y = float(self.height - self.player_height - 36)
        self.lateral_speed = 460.0

        self.is_finished = False
        self.distance = 0.0
        self.bonus_points = 0
        self.coins_collected = 0
        self.crashes_absorbed = 0

        # Состояние активного усиления (одновременно может быть активно только одно)
        self.active_powerup: str | None = None
        self.active_powerup_remaining = 0.0

        # Таймеры спавна
        self._traffic_timer = 0.7
        self._hazard_timer = 1.0
        self._powerup_timer = 4.5
        self._wave_timer = 0.0

        self.traffic_cars: list[TrafficCar] = []
        self.hazards: list[RoadHazard] = []
        self.powerups: list[PowerUpItem] = []

        self.font_hud = pygame.font.SysFont("arial", 20, bold=True)
        self.font_small = pygame.font.SysFont("arial", 16)

        self.sound_enabled = True
        self.car_color_name = "red"
        self.difficulty = "normal"
        self.target_distance = 1500.0
        self.base_speed = 320.0
        self.traffic_interval = 1.1
        self.hazard_interval = 1.25
        self.difficulty_scaling = 1.0

        self._sound_pickup: pygame.mixer.Sound | None = None
        self._sound_crash: pygame.mixer.Sound | None = None
        self._load_sounds()
        self.apply_settings(settings)

    def _load_sounds(self) -> None:
        pickup_path = self.assets_dir / "powerup.wav"
        crash_path = self.assets_dir / "crash.wav"
        try:
            if pygame.mixer.get_init():
                if pickup_path.exists():
                    self._sound_pickup = pygame.mixer.Sound(str(pickup_path))
                if crash_path.exists():
                    self._sound_crash = pygame.mixer.Sound(str(crash_path))
        except pygame.error:
            pass

    def _play_sound(self, kind: str) -> None:
        if not self.sound_enabled:
            return
        snd = self._sound_pickup if kind == "pickup" else self._sound_crash
        if snd is not None:
            try:
                snd.play()
            except pygame.error:
                pass

    def apply_settings(self, settings: dict[str, Any]) -> None:
        self.sound_enabled = bool(settings.get("sound_enabled", True))
        color_key = settings.get("car_color", "red")
        self.car_color_name = color_key if color_key in CAR_PALETTE else "red"
        diff_key = settings.get("difficulty", "normal")
        self.difficulty = diff_key if diff_key in DIFFICULTY_CONFIG else "normal"

        cfg = DIFFICULTY_CONFIG[self.difficulty]
        self.base_speed = cfg["base_speed"]
        self.traffic_interval = cfg["traffic_interval"]
        self.hazard_interval = cfg["hazard_interval"]
        self.difficulty_scaling = cfg["scaling"]
        self.target_distance = cfg["target_distance"]

    def _lane_center_x(self, lane: int) -> float:
        return self.road_left + (lane + 0.5) * self.lane_width

    @property
    def player_rect(self) -> pygame.Rect:
        return pygame.Rect(
            int(self.player_x + 4),
            int(self.player_y + 4),
            self.player_width - 8,
            self.player_height - 8,
        )

    def handle_event(self, event: pygame.event.Event) -> None:
        if self.is_finished:
            return
        if event.type == pygame.KEYDOWN:
            if event.key in (pygame.K_LEFT, pygame.K_a):
                self.current_lane = max(0, self.current_lane - 1)
            elif event.key in (pygame.K_RIGHT, pygame.K_d):
                self.current_lane = min(self.lane_count - 1, self.current_lane + 1)

    def _progression_factor(self) -> float:
        progress = min(2.0, self.distance / max(1.0, self.target_distance))
        return 1.0 + progress * 0.65 * self.difficulty_scaling

    def _current_road_speed(self) -> float:
        speed = self.base_speed * self._progression_factor()
        if self.active_powerup == "nitro":
            speed *= 1.45
        return speed

    def _is_lane_safe_to_spawn(self, lane: int, y_pos: float, min_gap: float = 150.0) -> bool:
        # Не спавним прямо на игроке или вплотную к нему по вертикали
        if abs(y_pos - self.player_y) < min_gap and abs(self._lane_center_x(lane) - (self.player_x + self.player_width / 2)) < self.lane_width * 0.9:
            return False
        for car in self.traffic_cars:
            if car.lane == lane and abs(car.y - y_pos) < min_gap:
                return False
        for haz in self.hazards:
            if haz.lane == lane and abs(haz.y - y_pos) < min_gap * 0.75:
                return False
        return True

    def _pick_safe_lane(self, y_pos: float) -> int | None:
        # Оставляем хотя бы одну свободную полосу для безопасного проезда
        occupied_lanes = {
            haz.lane
            for haz in self.hazards
            if abs(haz.y - y_pos) < 130.0 and haz.kind in ("barrier", "moving_barrier", "oil", "pothole")
        }
        candidates = [i for i in range(self.lane_count) if i not in occupied_lanes]
        if not candidates:
            candidates = list(range(self.lane_count))
        random.shuffle(candidates)
        for lane in candidates:
            if self._is_lane_safe_to_spawn(lane, y_pos):
                return lane
        return None

    def _spawn_traffic_car(self) -> None:
        y_spawn = -90.0
        lane = self._pick_safe_lane(y_spawn)
        if lane is None:
            return
        center_x = self._lane_center_x(lane)
        w = 42
        h = 74
        traffic_colors = [(100, 116, 139), (14, 165, 233), (249, 115, 22), (168, 85, 247)]
        rel_speed = self._current_road_speed() * random.uniform(0.35, 0.62)
        self.traffic_cars.append(
            TrafficCar(
                lane=lane,
                x=center_x - w / 2,
                y=y_spawn,
                width=w,
                height=h,
                speed=rel_speed,
                color=random.choice(traffic_colors),
            )
        )

    def _spawn_hazard_or_event(self) -> None:
        y_spawn = -60.0
        lane = self._pick_safe_lane(y_spawn)
        if lane is None:
            return
        center_x = self._lane_center_x(lane)

        kind = random.choices(
            population=[
                "barrier",
                "oil",
                "pothole",
                "slow_zone",
                "speed_bump",
                "nitro_strip",
                "moving_barrier",
            ],
            weights=[18, 16, 16, 14, 12, 12, 12],
            k=1,
        )[0]

        if kind == "barrier":
            w, h = int(self.lane_width * 0.68), 22
        elif kind == "moving_barrier":
            w, h = int(self.lane_width * 0.56), 20
        elif kind in ("oil", "pothole"):
            w, h = int(self.lane_width * 0.62), 34
        elif kind == "slow_zone":
            w, h = int(self.lane_width * 0.75), 68
        elif kind == "speed_bump":
            w, h = int(self.lane_width * 0.72), 16
        else:  # nitro_strip
            w, h = int(self.lane_width * 0.58), 64

        self.hazards.append(
            RoadHazard(
                kind=kind,
                lane=lane,
                x=center_x - w / 2,
                y=y_spawn,
                width=w,
                height=h,
                origin_x=center_x - w / 2,
                move_dir=random.choice((-1.0, 1.0)),
                move_range=max(16.0, self.lane_width * 0.25),
            )
        )

    def _spawn_powerup(self) -> None:
        if self.active_powerup is not None or len(self.powerups) >= 1:
            return
        y_spawn = -40.0
        lane = self._pick_safe_lane(y_spawn)
        if lane is None:
            return
        kind = random.choice(["nitro", "shield", "repair"])
        self.powerups.append(
            PowerUpItem(
                kind=kind,
                lane=lane,
                x=self._lane_center_x(lane),
                y=y_spawn,
                radius=16,
                ttl=7.0,
            )
        )

    def _activate_powerup(self, kind: str) -> None:
        self._play_sound("pickup")
        if kind == "nitro":
            # Длительность Nitro по ТЗ: 3–5 секунд
            self.active_powerup = "nitro"
            self.active_powerup_remaining = 4.0
            self.bonus_points += 50
        elif kind == "shield":
            # Защита от одного столкновения (до попадания)
            self.active_powerup = "shield"
            self.active_powerup_remaining = 12.0
            self.bonus_points += 40
        elif kind == "repair":
            # Мгновенно устраняет ближайшее препятствие и даёт бонус восстановления
            self.bonus_points += 75
            self.crashes_absorbed += 1
            if self.hazards:
                nearest = min(self.hazards, key=lambda h: abs(h.y - self.player_y))
                self.hazards.remove(nearest)
            self.active_powerup = None
            self.active_powerup_remaining = 0.0

    def _handle_crash_or_obstacle(self, obstacle_rect: pygame.Rect, remove_hazard: RoadHazard | None = None) -> None:
        if self.active_powerup == "shield":
            self.active_powerup = None
            self.active_powerup_remaining = 0.0
            self.crashes_absorbed += 1
            self.bonus_points += 30
            self._play_sound("pickup")
            if remove_hazard and remove_hazard in self.hazards:
                self.hazards.remove(remove_hazard)
            return

        self._play_sound("crash")
        self.is_finished = True

    def update(self, dt: float) -> None:
        if self.is_finished:
            return

        self._wave_timer += dt

        # Таймер активного усиления
        if self.active_powerup is not None:
            self.active_powerup_remaining -= dt
            if self.active_powerup_remaining <= 0.0:
                self.active_powerup = None
                self.active_powerup_remaining = 0.0

        # Плавное смещение машины между полосами
        target_x = self._lane_center_x(self.current_lane) - self.player_width / 2
        diff_x = target_x - self.player_x
        step_x = self.lateral_speed * dt
        if abs(diff_x) <= step_x:
            self.player_x = target_x
        else:
            self.player_x += math.copysign(step_x, diff_x)

        road_speed = self._current_road_speed()
        self.distance += (road_speed * dt) / 10.0

        # Спавн трафика, препятствий/событий и power-up
        scale = self._progression_factor()
        self._traffic_timer -= dt * scale
        if self._traffic_timer <= 0.0:
            self._spawn_traffic_car()
            self._traffic_timer = max(0.38, self.traffic_interval / math.sqrt(scale))

        self._hazard_timer -= dt * scale
        if self._hazard_timer <= 0.0:
            self._spawn_hazard_or_event()
            self._hazard_timer = max(0.45, self.hazard_interval / math.sqrt(scale))

        self._powerup_timer -= dt
        if self._powerup_timer <= 0.0:
            self._spawn_powerup()
            self._powerup_timer = random.uniform(5.5, 8.5)

        p_rect = self.player_rect

        # Обновление трафика
        for car in list(self.traffic_cars):
            car.y += (road_speed * 0.45 + car.speed) * dt
            if car.y > self.height + 100:
                self.traffic_cars.remove(car)
                self.bonus_points += 10
                continue
            if p_rect.colliderect(car.rect):
                self._handle_crash_or_obstacle(car.rect)
                return

        # Обновление препятствий, зон и динамических дорожных событий
        for haz in list(self.hazards):
            if haz.kind == "moving_barrier":
                haz.x += haz.move_dir * 75.0 * dt
                min_x = self.road_left + 8
                max_x = self.road_right - haz.width - 8
                if haz.x < min_x:
                    haz.x = min_x
                    haz.move_dir = 1.0
                elif haz.x > max_x:
                    haz.x = max_x
                    haz.move_dir = -1.0

            haz.y += road_speed * dt
            if haz.y > self.height + 100:
                self.hazards.remove(haz)
                continue

            if p_rect.colliderect(haz.rect):
                if haz.kind in ("barrier", "moving_barrier"):
                    self._handle_crash_or_obstacle(haz.rect, haz)
                    if self.is_finished:
                        return
                elif haz.kind == "oil":
                    if not haz.triggered:
                        haz.triggered = True
                        # Небольшой боковой снос
                        shift = random.choice((-18.0, 18.0))
                        self.player_x = max(
                            float(self.road_left + 6),
                            min(float(self.road_right - self.player_width - 6), self.player_x + shift),
                        )
                        if self.active_powerup != "shield":
                            self.bonus_points = max(0, self.bonus_points - 15)
                elif haz.kind == "pothole":
                    if not haz.triggered:
                        haz.triggered = True
                        if self.active_powerup != "shield":
                            self.bonus_points = max(0, self.bonus_points - 20)
                elif haz.kind == "slow_zone":
                    # Зона замедления слегка притормаживает прогресс
                    self.distance -= (road_speed * 0.25 * dt) / 10.0
                elif haz.kind == "speed_bump":
                    if not haz.triggered:
                        haz.triggered = True
                        self.bonus_points += 5
                elif haz.kind == "nitro_strip":
                    if not haz.triggered:
                        haz.triggered = True
                        self.distance += 12.0
                        self.bonus_points += 25

        # Обновление power-up предметов (исчезают по таймауту, если не подобраны)
        for item in list(self.powerups):
            item.y += road_speed * dt
            item.ttl -= dt
            if item.ttl <= 0.0 or item.y > self.height + 60:
                self.powerups.remove(item)
                continue
            if p_rect.colliderect(item.rect):
                self._activate_powerup(item.kind)
                self.powerups.remove(item)

    def get_score(self) -> int:
        # Комбинируем дистанцию, монеты и бонусы от power-up / событий
        return int(self.distance * 1.5 + self.coins_collected * 25 + self.bonus_points)

    def get_summary(self) -> dict[str, Any]:
        return {
            "name": self.player_name,
            "score": self.get_score(),
            "distance": round(self.distance, 1),
            "remaining_distance": round(max(0.0, self.target_distance - self.distance), 1),
            "coins": self.coins_collected,
            "crashes_absorbed": self.crashes_absorbed,
        }

    def draw(self, surface: pygame.Surface) -> None:
        surface.fill((24, 30, 38))

        # Обочины и полотно дороги
        pygame.draw.rect(surface, (45, 52, 62), (self.road_left, 0, self.road_width, self.height))
        pygame.draw.line(surface, (226, 232, 240), (self.road_left, 0), (self.road_left, self.height), 4)
        pygame.draw.line(surface, (226, 232, 240), (self.road_right, 0), (self.road_right, self.height), 4)

        # Разметка полос с прокруткой
        dash_h = 36
        gap_h = 34
        period = dash_h + gap_h
        offset = int(self.distance * 10) % period
        for lane_idx in range(1, self.lane_count):
            lx = int(self.road_left + lane_idx * self.lane_width)
            for y in range(-period + offset, self.height + period, period):
                pygame.draw.rect(surface, (148, 163, 184), (lx - 2, y, 4, dash_h))

        # Опасности, зоны и дорожные события
        for haz in self.hazards:
            r = haz.rect
            if haz.kind in ("barrier", "moving_barrier"):
                pygame.draw.rect(surface, (239, 68, 68), r, border_radius=4)
                pygame.draw.line(surface, (254, 240, 138), (r.left + 4, r.top + 4), (r.right - 4, r.bottom - 4), 2)
            elif haz.kind == "oil":
                pygame.draw.ellipse(surface, (15, 23, 42), r)
                pygame.draw.ellipse(surface, (71, 85, 105), r, 2)
            elif haz.kind == "pothole":
                pygame.draw.ellipse(surface, (51, 65, 85), r)
                pygame.draw.ellipse(surface, (15, 23, 42), r.inflate(-8, -8))
            elif haz.kind == "slow_zone":
                pygame.draw.rect(surface, (217, 119, 6), r, border_radius=6)
            elif haz.kind == "speed_bump":
                pygame.draw.rect(surface, (250, 204, 21), r, border_radius=3)
            elif haz.kind == "nitro_strip":
                pygame.draw.rect(surface, (6, 182, 212), r, border_radius=5)

        # Power-ups на дороге
        powerup_colors = {
            "nitro": (34, 211, 238),
            "shield": (96, 165, 250),
            "repair": (74, 222, 128),
        }
        for item in self.powerups:
            col = powerup_colors.get(item.kind, (255, 255, 255))
            pygame.draw.circle(surface, col, (int(item.x), int(item.y)), item.radius)
            pygame.draw.circle(surface, (15, 23, 42), (int(item.x), int(item.y)), item.radius, 2)
            lbl = self.font_small.render(item.kind[0].upper(), True, (15, 23, 42))
            surface.blit(lbl, lbl.get_rect(center=(int(item.x), int(item.y))))

        # Машины трафика
        for car in self.traffic_cars:
            r = car.rect
            pygame.draw.rect(surface, car.color, r, border_radius=7)
            pygame.draw.rect(surface, (30, 41, 59), (r.x + 6, r.y + 10, r.w - 12, 16), border_radius=3)

        # Машина игрока
        p_col = CAR_PALETTE.get(self.car_color_name, (220, 53, 69))
        pr = pygame.Rect(int(self.player_x), int(self.player_y), self.player_width, self.player_height)
        pygame.draw.rect(surface, p_col, pr, border_radius=8)
        pygame.draw.rect(surface, (226, 232, 240), (pr.x + 6, pr.y + 12, pr.w - 12, 18), border_radius=3)

        if self.active_powerup == "shield":
            pygame.draw.circle(surface, (96, 165, 250), pr.center, max(pr.w, pr.h) // 2 + 8, 3)

        # HUD: счёт, дистанция до финиша и активный power-up
        remaining = max(0.0, self.target_distance - self.distance)
        hud_lines = [
            f"Player: {self.player_name}",
            f"Score: {self.get_score()}",
            f"Distance: {self.distance:.0f} m",
            f"To Finish: {remaining:.0f} m",
        ]
        if self.active_powerup is not None:
            hud_lines.append(f"Power-Up: {self.active_powerup.upper()} ({self.active_powerup_remaining:.1f}s)")
        else:
            hud_lines.append("Power-Up: None")

        panel = pygame.Rect(14, 14, 215, 24 * len(hud_lines) + 12)
        pygame.draw.rect(surface, (15, 23, 42), panel, border_radius=8)
        pygame.draw.rect(surface, (71, 85, 105), panel, 2, border_radius=8)

        for idx, line in enumerate(hud_lines):
            txt = self.font_hud.render(line, True, (248, 250, 252))
            surface.blit(txt, (panel.x + 12, panel.y + 8 + idx * 24))