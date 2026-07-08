from __future__ import annotations

from collections import defaultdict, deque
from dataclasses import dataclass
import json
import math
import random
from typing import Any, Dict, Iterable, List, Optional, Sequence, Tuple


CELL_SIZE = 80
CHUNK_SIZE = 10
WALL_THICKNESS = 8

DIRS: List[Tuple[int, int]] = [(0, -1), (1, 0), (0, 1), (-1, 0)]
DIR_NAMES = ["up", "right", "down", "left"]
ACTION_NAMES = ["up", "right", "down", "left", "shoot", "ping", "dash", "none"]
ACTION_TO_INDEX = {name: index for index, name in enumerate(ACTION_NAMES)}

DIFFICULTY_CONFIG = {
    "EASY": {
        "enemySpeed": 1.2,
        "triggerDist": 400,
        "maxSpeed": 3.2,
        "fadeRate": 0.98,
        "pingRadius": 800,
        "pingSpeed": 15,
        "pingCost": 8,
        "dashCost": 20,
        "dashCd": 40,
        "energyDrain": 0.02,
        "enemySpawn": (1, 2),
        "itemChance": 0.6,
        "killEnergy": 15,
    },
    "NORMAL": {
        "enemySpeed": 1.6,
        "triggerDist": 500,
        "maxSpeed": 3.0,
        "fadeRate": 0.97,
        "pingRadius": 700,
        "pingSpeed": 14,
        "pingCost": 12,
        "dashCost": 25,
        "dashCd": 50,
        "energyDrain": 0.02,
        "enemySpawn": (1, 3),
        "itemChance": 0.5,
        "killEnergy": 12,
    },
    "HARD": {
        "enemySpeed": 2.5,
        "triggerDist": 800,
        "maxSpeed": 2.8,
        "fadeRate": 0.985,
        "pingRadius": 450,
        "pingSpeed": 12,
        "pingCost": 20,
        "dashCost": 22,
        "dashCd": 80,
        "energyDrain": 0.035,
        "enemySpawn": (3, 5),
        "itemChance": 0.2,
        "killEnergy": 5,
    },
}


def floor_div(value: float, divisor: int) -> int:
    return math.floor(value / divisor)


def clamp(value: float, lo: float, hi: float) -> float:
    return min(max(value, lo), hi)


class SeededRandom:
    """Same 32-bit LCG as the browser version."""

    def __init__(self, seed: int) -> None:
        self.seed = seed & 0xFFFFFFFF

    def random(self) -> float:
        self.seed = (self.seed * 1664525 + 1013904223) & 0xFFFFFFFF
        return self.seed / 0x100000000

    def rand_int(self, min_value: int, max_value: int) -> int:
        return min_value + math.floor(self.random() * (max_value - min_value + 1))

    def choice(self, values: Sequence[Any]) -> Any:
        return values[math.floor(self.random() * len(values))]


@dataclass
class Chunk:
    cx: int
    cy: int
    difficulty: str
    seed: int

    def __post_init__(self) -> None:
        self.rng = SeededRandom(self.seed)
        self.cells: Dict[Tuple[int, int], Dict[str, Any]] = {}
        self.items: List[Dict[str, Any]] = []
        self.generate()

    def generate(self) -> None:
        for x in range(CHUNK_SIZE):
            for y in range(CHUNK_SIZE):
                self.cells[(x, y)] = {"walls": [True, True, True, True], "visited": False}

        stack = [(0, 0)]
        self.cells[(0, 0)]["visited"] = True
        while stack:
            x, y = stack[-1]
            neighbors = []
            for direction_index, (dx, dy) in enumerate(DIRS):
                nx, ny = x + dx, y + dy
                if (
                    0 <= nx < CHUNK_SIZE
                    and 0 <= ny < CHUNK_SIZE
                    and not self.cells[(nx, ny)]["visited"]
                ):
                    neighbors.append((direction_index, nx, ny))
            if neighbors:
                direction_index, nx, ny = self.rng.choice(neighbors)
                self.cells[(x, y)]["walls"][direction_index] = False
                self.cells[(nx, ny)]["walls"][(direction_index + 2) % 4] = False
                self.cells[(nx, ny)]["visited"] = True
                stack.append((nx, ny))
            else:
                stack.pop()

        mid = CHUNK_SIZE // 2
        self.cells[(mid, 0)]["walls"][0] = False
        self.cells[(mid, CHUNK_SIZE - 1)]["walls"][2] = False
        self.cells[(0, mid)]["walls"][3] = False
        self.cells[(CHUNK_SIZE - 1, mid)]["walls"][1] = False

        config = DIFFICULTY_CONFIG[self.difficulty]
        if self.rng.random() < config["itemChance"]:
            self.items.append(
                {
                    "pos": [self.rng.rand_int(0, CHUNK_SIZE - 1), self.rng.rand_int(0, CHUNK_SIZE - 1)],
                    "type": "energy",
                }
            )


@dataclass
class Bullet:
    x: float
    y: float
    dx: float
    dy: float
    speed_mult: float

    def __post_init__(self) -> None:
        self.pos = [self.x, self.y]
        self.vel = [self.dx * self.speed_mult, self.dy * self.speed_mult]
        self.bounces = 6
        self.radius = 4
        self.damage = 50
        self.dead = False

    def update(self, game: "EchoMazeEnv") -> None:
        self.pos[0] += self.vel[0]
        if self.check_wall_collision(game):
            self.vel[0] *= -1
            self.bounces -= 1
        self.pos[1] += self.vel[1]
        if self.check_wall_collision(game):
            self.vel[1] *= -1
            self.bounces -= 1
        if self.bounces < 0:
            self.dead = True

    def check_wall_collision(self, game: "EchoMazeEnv") -> bool:
        gx = floor_div(self.pos[0], CELL_SIZE)
        gy = floor_div(self.pos[1], CELL_SIZE)
        lx = gx % CHUNK_SIZE
        ly = gy % CHUNK_SIZE
        cell = game.get_chunk(gx, gy).cells.get((lx, ly))
        if not cell:
            return False
        cx = gx * CELL_SIZE
        cy = gy * CELL_SIZE
        p = self.radius
        walls = cell["walls"]
        return (
            (walls[0] and self.pos[1] < cy + p)
            or (walls[2] and self.pos[1] > cy + CELL_SIZE - p)
            or (walls[3] and self.pos[0] < cx + p)
            or (walls[1] and self.pos[0] > cx + CELL_SIZE - p)
        )


class Enemy:
    def __init__(self, x: float, y: float, diff_config: Dict[str, Any]) -> None:
        self.pos = [x, y]
        self.speed = diff_config["enemySpeed"]
        self.trigger_dist = diff_config["triggerDist"]
        self.hp = 100
        self.state = "idle"
        self.path: List[Tuple[int, int]] = []
        self.pulse_timer = 0
        self.target_pos: Optional[List[float]] = None

    def update(self, player_pos: Sequence[float], game: "EchoMazeEnv") -> None:
        self.pulse_timer = (self.pulse_timer + 1) % 120
        dx = player_pos[0] - self.pos[0]
        dy = player_pos[1] - self.pos[1]
        dist = math.hypot(dx, dy)
        if dist < self.trigger_dist:
            self.state = "hunting"
            self.target_pos = [player_pos[0], player_pos[1]]
        if self.state != "hunting":
            self.path = []
            return
        if not self.path or random.random() < 0.05:
            self.path = self.find_path(game, player_pos)
        if self.path:
            tx, ty = self.path[0]
            tx_world = (tx + 0.5) * CELL_SIZE
            ty_world = (ty + 0.5) * CELL_SIZE
            dir_x = tx_world - self.pos[0]
            dir_y = ty_world - self.pos[1]
            d = math.hypot(dir_x, dir_y)
            if d > self.speed:
                self.pos[0] += (dir_x / d) * self.speed
                self.pos[1] += (dir_y / d) * self.speed
            else:
                self.pos[0] = tx_world
                self.pos[1] = ty_world
                self.path.pop(0)
        elif dist > 0:
            self.pos[0] += (dx / dist) * self.speed
            self.pos[1] += (dy / dist) * self.speed

    def find_path(self, game: "EchoMazeEnv", target_pos: Sequence[float]) -> List[Tuple[int, int]]:
        start_gx = floor_div(self.pos[0], CELL_SIZE)
        start_gy = floor_div(self.pos[1], CELL_SIZE)
        end_gx = floor_div(target_pos[0], CELL_SIZE)
        end_gy = floor_div(target_pos[1], CELL_SIZE)
        if start_gx == end_gx and start_gy == end_gy:
            return []

        queue = deque([(start_gx, start_gy, [])])
        visited = {(start_gx, start_gy)}
        depth = 0
        while queue and depth < 1000:
            gx, gy, path = queue.popleft()
            if gx == end_gx and gy == end_gy:
                return path
            lx = gx % CHUNK_SIZE
            ly = gy % CHUNK_SIZE
            cell = game.get_chunk(gx, gy).cells.get((lx, ly))
            if cell:
                for direction_index, (dx, dy) in enumerate(DIRS):
                    if not cell["walls"][direction_index]:
                        nx, ny = gx + dx, gy + dy
                        if (nx, ny) not in visited:
                            visited.add((nx, ny))
                            queue.append((nx, ny, path + [(nx, ny)]))
            depth += 1
        return []


class EchoMazeEnv:
    def __init__(self, difficulty: str = "HARD", seed: Optional[int] = None, visible_radius_cells: int = 11):
        self.difficulty = difficulty
        self.visible_radius_cells = visible_radius_cells
        self.mode = "LEVEL"  # Level mode: AI must reach goal (not survival)
        self.goal_pos: Optional[List[float]] = None
        self.reward = 0.0
        self.prev_goal_dist: Optional[float] = None
        self.prev_enemy_count = 0
        self.last_kill_reward = 0.0
        self.last_ping_reward = 0.0
        self.last_goal_reward = 0.0
        self.total_reward = 0.0
        self.reset(seed)

    @property
    def config(self) -> Dict[str, Any]:
        return DIFFICULTY_CONFIG[self.difficulty]

    def reset(self, seed: Optional[int] = None) -> Dict[str, Any]:
        self.seed = seed if seed is not None else random.randint(0, 1_000_000)
        self.chunks: Dict[Tuple[int, int], Chunk] = {}
        self.player_pos = [CELL_SIZE * 1.5, CELL_SIZE * 1.5]
        self.player_vel = [0.0, 0.0]
        self.energy = 100.0
        self.score = 0
        self.dash_cooldown = 0
        self.shoot_cooldown = 0
        self.pings: List[Dict[str, Any]] = []
        self.enemies: List[Enemy] = []
        self.bullets: List[Bullet] = []
        self.game_over = False
        self.won = False
        self.last_move_dir = [1.0, 0.0]
        self.frame = 0
        self.steps_since_ping = 999
        self.visit_counts: Dict[Tuple[int, int], int] = defaultdict(int)
        # Reset reward tracking
        self.reward = 0.0
        self.prev_goal_dist = None
        self.prev_enemy_count = 0
        self.last_kill_reward = 0.0
        self.last_ping_reward = 0.0
        self.last_goal_reward = 0.0
        self.total_reward = 0.0
        # Place goal for Level-like training (encourages exploration)
        goal_gx = 15 + (self.seed % 15)
        goal_gy = 15 + ((self.seed // 100) % 15)
        self.goal_pos = [goal_gx * CELL_SIZE + CELL_SIZE / 2, goal_gy * CELL_SIZE + CELL_SIZE / 2]
        self.ensure_visible_chunks()
        return self.get_structured_state()

    def get_chunk(self, gx: int, gy: int) -> Chunk:
        cx = floor_div(gx, CHUNK_SIZE)
        cy = floor_div(gy, CHUNK_SIZE)
        key = (cx, cy)
        if key not in self.chunks:
            chunk_seed = self.seed + cx * 1000 + cy
            self.chunks[key] = Chunk(cx, cy, self.difficulty, chunk_seed)
            spawn_rng = SeededRandom(chunk_seed)
            min_spawn, max_spawn = self.config["enemySpawn"]
            count = spawn_rng.rand_int(min_spawn, max_spawn)
            safe_radius = 3
            player_gx = floor_div(self.player_pos[0], CELL_SIZE)
            player_gy = floor_div(self.player_pos[1], CELL_SIZE)
            created = 0
            attempts = 0
            while created < count and attempts < count * 6:
                attempts += 1
                lx = spawn_rng.rand_int(0, CHUNK_SIZE - 1)
                ly = spawn_rng.rand_int(0, CHUNK_SIZE - 1)
                wx = cx * CHUNK_SIZE + lx
                wy = cy * CHUNK_SIZE + ly
                if abs(wx - player_gx) <= safe_radius and abs(wy - player_gy) <= safe_radius:
                    continue
                self.enemies.append(Enemy(wx * CELL_SIZE + CELL_SIZE / 2, wy * CELL_SIZE + CELL_SIZE / 2, self.config))
                created += 1
        return self.chunks[key]

    def ensure_visible_chunks(self) -> None:
        player_gx = floor_div(self.player_pos[0], CELL_SIZE)
        player_gy = floor_div(self.player_pos[1], CELL_SIZE)
        radius = self.visible_radius_cells
        for gx in range(player_gx - radius, player_gx + radius + 1):
            for gy in range(player_gy - radius, player_gy + radius + 1):
                self.get_chunk(gx, gy)

    def current_cell(self) -> Tuple[int, int, Dict[str, Any]]:
        gx = floor_div(self.player_pos[0], CELL_SIZE)
        gy = floor_div(self.player_pos[1], CELL_SIZE)
        lx = gx % CHUNK_SIZE
        ly = gy % CHUNK_SIZE
        return gx, gy, self.get_chunk(gx, gy).cells[(lx, ly)]

    def check_collision(self, pos: List[float], is_dashing: bool = False) -> List[float]:
        gx = floor_div(pos[0], CELL_SIZE)
        gy = floor_div(pos[1], CELL_SIZE)
        lx = gx % CHUNK_SIZE
        ly = gy % CHUNK_SIZE
        cell = self.get_chunk(gx, gy).cells.get((lx, ly))
        if not cell:
            return pos
        cx = gx * CELL_SIZE
        cy = gy * CELL_SIZE
        p = 15
        next_pos = [pos[0], pos[1]]
        walls = cell["walls"]
        if is_dashing:
            if walls[0] and pos[1] < cy:
                walls[0] = False
            if walls[2] and pos[1] > cy + CELL_SIZE:
                walls[2] = False
            if walls[3] and pos[0] < cx:
                walls[3] = False
            if walls[1] and pos[0] > cx + CELL_SIZE:
                walls[1] = False
            return next_pos
        if walls[0] and pos[1] < cy + p:
            next_pos[1] = cy + p
        if walls[2] and pos[1] > cy + CELL_SIZE - p:
            next_pos[1] = cy + CELL_SIZE - p
        if walls[3] and pos[0] < cx + p:
            next_pos[0] = cx + p
        if walls[1] and pos[0] > cx + CELL_SIZE - p:
            next_pos[0] = cx + CELL_SIZE - p
        return next_pos

    def emit_ping(self) -> None:
        self.pings.append(
            {
                "pos": [self.player_pos[0], self.player_pos[1]],
                "radius": 0.0,
                "maxRadius": self.config["pingRadius"],
                "speed": self.config["pingSpeed"],
            }
        )
        self.steps_since_ping = 0

    def shoot(self) -> None:
        if self.shoot_cooldown > 0:
            return
        dx, dy = self.last_move_dir
        length = math.hypot(dx, dy) or 1.0
        speed_mult = 8 if self.config["enemySpeed"] > 1.6 else 6
        self.bullets.append(Bullet(self.player_pos[0], self.player_pos[1], dx / length, dy / length, speed_mult))
        self.shoot_cooldown = 12

    def dash(self) -> None:
        if self.dash_cooldown > 0 or self.energy < self.config["dashCost"]:
            return
        self.energy -= self.config["dashCost"]
        self.dash_cooldown = self.config["dashCd"]
        dx, dy = self.last_move_dir
        length = math.hypot(dx, dy) or 1.0
        self.player_pos[0] += (dx / length) * CELL_SIZE
        self.player_pos[1] += (dy / length) * CELL_SIZE
        self.player_pos = self.check_collision(self.player_pos, True)

    def step(self, action: str) -> Dict[str, Any]:
        if self.game_over or self.won:
            return self.get_structured_state()

        self.frame += 1
        self.steps_since_ping += 1
        self.ensure_visible_chunks()
        if self.dash_cooldown > 0:
            self.dash_cooldown -= 1
        if self.shoot_cooldown > 0:
            self.shoot_cooldown -= 1

        accel = 0.28
        friction = 0.86
        ax = 0.0
        ay = 0.0

        if action in DIR_NAMES:
            dx, dy = DIRS[DIR_NAMES.index(action)]
            ax += dx * accel
            ay += dy * accel
        elif action == "ping" and self.energy >= self.config["pingCost"]:
            self.emit_ping()
            self.energy -= self.config["pingCost"]
        elif action == "shoot":
            # 追踪：检查最近的敌人是否在射击线上
            prev_enemies = len(self.enemies)
            self.shoot()
            # 如果射击后敌人数量没变 + 冷却已触发 = 未命中
            if prev_enemies == len(self.enemies) and self.shoot_cooldown == 12:
                if not hasattr(self, '_missed_shots'):
                    self._missed_shots = 0
                self._missed_shots += 1
        elif action == "dash":
            self.dash()

        self.player_vel[0] += ax
        self.player_vel[1] += ay
        if ax == 0:
            self.player_vel[0] *= friction
        if ay == 0:
            self.player_vel[1] *= friction

        speed = math.hypot(self.player_vel[0], self.player_vel[1])
        max_speed = self.config["maxSpeed"]
        if speed > max_speed:
            self.player_vel[0] = (self.player_vel[0] / speed) * max_speed
            self.player_vel[1] = (self.player_vel[1] / speed) * max_speed

        if abs(self.player_vel[0]) > 0.1 or abs(self.player_vel[1]) > 0.1:
            length = math.hypot(self.player_vel[0], self.player_vel[1])
            self.last_move_dir = [self.player_vel[0] / length, self.player_vel[1] / length]
            self.player_pos[0] += self.player_vel[0]
            self.player_pos = self.check_collision(self.player_pos)
            self.player_pos[1] += self.player_vel[1]
            self.player_pos = self.check_collision(self.player_pos)
            self.energy -= self.config["energyDrain"]

        self.update_pings()
        self.update_bullets()
        for enemy in list(self.enemies):
            enemy.update(self.player_pos, self)
            if math.hypot(enemy.pos[0] - self.player_pos[0], enemy.pos[1] - self.player_pos[1]) < 28:
                self.game_over = True

        self.collect_items()
        # Goal detection — Level mode: reach goal to win
        if self.goal_pos is not None and not self.won:
            goal_dist = math.hypot(
                self.goal_pos[0] - self.player_pos[0],
                self.goal_pos[1] - self.player_pos[1],
            )
            if goal_dist < 30:
                self.won = True
                self.score += 500
        gx, gy, _ = self.current_cell()
        self.visit_counts[(gx, gy)] += 1
        # Compute reward after all state updates
        self.compute_reward()
        if self.energy <= 0:
            self.game_over = True
        return self.get_structured_state()

    def update_pings(self) -> None:
        for ping in list(self.pings):
            ping["radius"] += ping["speed"]
            if ping["radius"] > ping["maxRadius"]:
                self.pings.remove(ping)

    def update_bullets(self) -> None:
        for bullet in list(self.bullets):
            bullet.update(self)
            if bullet.dead:
                if bullet in self.bullets:
                    self.bullets.remove(bullet)
                continue
            for enemy in list(self.enemies):
                if math.hypot(bullet.pos[0] - enemy.pos[0], bullet.pos[1] - enemy.pos[1]) < 20:
                    enemy.hp -= bullet.damage
                    bullet.dead = True
                    if enemy.hp <= 0:
                        if enemy in self.enemies:
                            self.enemies.remove(enemy)
                        self.score += 100
                        self.energy = min(100, self.energy + self.config["killEnergy"])
                        # Track kills for reward
                        if not hasattr(self, '_kills_this_step'):
                            self._kills_this_step = 0
                        self._kills_this_step += 1
                    break

    def compute_reward(self) -> None:
        self.reward = 0.0
        self.last_kill_reward = 0.0
        self.last_ping_reward = 0.0
        self.last_goal_reward = 0.0

        # 1. GOAL PROXIMITY REWARD: closer = bigger reward
        if self.goal_pos is not None:
            current_dist = math.hypot(
                self.goal_pos[0] - self.player_pos[0],
                self.goal_pos[1] - self.player_pos[1]
            )
            if self.prev_goal_dist is not None:
                delta = self.prev_goal_dist - current_dist  # positive = getting closer
                # Normalize: 1 cell (80px) closer = +2.0 reward
                goal_reward = delta / 40.0  # ~2.0 per cell
                goal_reward = max(-1.0, min(goal_reward, 3.0))  # cap
                self.last_goal_reward = round(goal_reward, 3)
                self.reward += goal_reward
            self.prev_goal_dist = current_dist

        # 2. KILL REWARD: small bonus per kill
        kills = getattr(self, '_kills_this_step', 0)
        if kills > 0:
            kill_bonus = kills * 0.5  # 0.5 per kill (small reward)
            self.last_kill_reward = round(kill_bonus, 3)
            self.reward += kill_bonus
        self._kills_this_step = 0

        # 2b. MISS PENALTY: 射击未命中惩罚
        missed = getattr(self, '_missed_shots', 0)
        if missed > 0:
            miss_penalty = min(missed * 2.0, 6.0)  # 每次未命中 -2.0，最多 -6.0
            self.reward -= miss_penalty
            self._missed_shots = 0

        # 3. PING REWARD: reward well-timed pings
        # Good ping = reveals enemies or items, or used after long silence
        if len(self.pings) == 1 and self.steps_since_ping < 5:
            # Just pinged - check what was revealed
            enemies_nearby = sum(
                1 for e in self.enemies
                if math.hypot(e.pos[0] - self.player_pos[0], e.pos[1] - self.player_pos[1]) < self.config["pingRadius"]
            )
            if enemies_nearby >= 2:
                # Great ping - found multiple enemies
                ping_reward = 1.5
            elif enemies_nearby == 1:
                ping_reward = 0.8
            else:
                # Ping used for exploration
                ping_reward = 0.2
            self.last_ping_reward = round(ping_reward, 3)
            self.reward += ping_reward

        # 4. SURVIVAL REWARD: small per-step bonus
        self.reward += 0.01

        # 5. ENERGY MANAGEMENT: penalty for very low energy
        if self.energy < 15:
            self.reward -= 0.5

        # 6. DEATH PENALTY
        if self.game_over and not self.won:
            self.reward -= 5.0

        # 7. WIN BONUS
        if self.won:
            self.reward += 20.0

        self.total_reward += self.reward

    def collect_items(self) -> None:
        gx = floor_div(self.player_pos[0], CELL_SIZE)
        gy = floor_div(self.player_pos[1], CELL_SIZE)
        chunk = self.get_chunk(gx, gy)
        chunk_grid_x = floor_div(self.player_pos[0], CHUNK_SIZE * CELL_SIZE) * CHUNK_SIZE
        chunk_grid_y = floor_div(self.player_pos[1], CHUNK_SIZE * CELL_SIZE) * CHUNK_SIZE
        for item in list(chunk.items):
            ix = (chunk_grid_x + item["pos"][0]) * CELL_SIZE + CELL_SIZE / 2
            iy = (chunk_grid_y + item["pos"][1]) * CELL_SIZE + CELL_SIZE / 2
            if math.hypot(ix - self.player_pos[0], iy - self.player_pos[1]) < 30:
                self.energy = min(100, self.energy + 40)
                self.score += 20
                chunk.items.remove(item)

    def nearby_items(self, limit: int = 6) -> List[Dict[str, float]]:
        items: List[Dict[str, float]] = []
        for chunk in self.chunks.values():
            for item in chunk.items:
                ix = (chunk.cx * CHUNK_SIZE + item["pos"][0]) * CELL_SIZE + CELL_SIZE / 2
                iy = (chunk.cy * CHUNK_SIZE + item["pos"][1]) * CELL_SIZE + CELL_SIZE / 2
                dx = ix - self.player_pos[0]
                dy = iy - self.player_pos[1]
                dist = math.hypot(dx, dy)
                if dist <= 1200:
                    items.append({"rel": [dx, dy], "dist": dist})
        items.sort(key=lambda item: item["dist"])
        return items[:limit]

    def sorted_enemies(self, limit: int = 8) -> List[Dict[str, float]]:
        result: List[Dict[str, float]] = []
        for enemy in self.enemies:
            dx = enemy.pos[0] - self.player_pos[0]
            dy = enemy.pos[1] - self.player_pos[1]
            dist = math.hypot(dx, dy)
            result.append({"rel": [dx, dy], "dist": dist, "hp": enemy.hp, "speed": enemy.speed, "pos": list(enemy.pos)})
        result.sort(key=lambda enemy: enemy["dist"])
        return result[:limit]

    def get_structured_state(self) -> Dict[str, Any]:
        gx, gy, cell = self.current_cell()
        walls = list(cell["walls"])
        frac_x = (self.player_pos[0] - gx * CELL_SIZE) / CELL_SIZE
        frac_y = (self.player_pos[1] - gy * CELL_SIZE) / CELL_SIZE
        return {
            "playerPos": [self.player_pos[0], self.player_pos[1]],
            "playerVel": [self.player_vel[0], self.player_vel[1]],
            "playerEnergy": self.energy,
            "score": self.score,
            "mode": self.mode,
            "difficulty": self.difficulty,
            "gameOver": self.game_over,
            "won": self.won,
            "goalPos": list(self.goal_pos) if self.goal_pos else None,
            "shootCooldown": self.shoot_cooldown,
            "dashCooldown": self.dash_cooldown,
            "lastMoveDir": [self.last_move_dir[0], self.last_move_dir[1]],
            "cell": {"x": gx, "y": gy, "fracX": frac_x, "fracY": frac_y},
            "cellWalls": walls,
            "openDirections": [DIR_NAMES[index] for index, wall in enumerate(walls) if not wall],
            "enemies": self.sorted_enemies(),
            "nearbyItems": self.nearby_items(),
            "bullets": len(self.bullets),
            "pings": len(self.pings),
            "frame": self.frame,
        }


def _rel_and_dist(entity: Dict[str, Any], player_pos: Optional[Sequence[float]] = None) -> Tuple[float, float, float]:
    if "rel" in entity:
        dx, dy = entity.get("rel", [0.0, 0.0])
        dist = entity.get("dist", math.hypot(dx, dy))
        return float(dx), float(dy), float(dist)
    if player_pos is not None and "pos" in entity:
        dx = float(entity["pos"][0]) - float(player_pos[0])
        dy = float(entity["pos"][1]) - float(player_pos[1])
        return dx, dy, math.hypot(dx, dy)
    return 0.0, 0.0, float(entity.get("dist", 0.0))


def state_to_features(state: Dict[str, Any]) -> List[float]:
    player_pos = state.get("playerPos")
    features: List[float] = [
        clamp(float(state.get("playerEnergy", 0.0)) / 100.0, 0.0, 1.5),
        clamp(float(state.get("score", 0.0)) / 2000.0, 0.0, 2.0),
        clamp(float(state.get("shootCooldown", 0.0)) / 60.0, 0.0, 2.0),
        clamp(float(state.get("dashCooldown", 0.0)) / 120.0, 0.0, 2.0),
    ]

    # Goal position features (NEW)
    goal_pos = state.get("goalPos")
    if goal_pos and player_pos:
        goal_dx = float(goal_pos[0]) - float(player_pos[0])
        goal_dy = float(goal_pos[1]) - float(player_pos[1])
        goal_dist = math.hypot(goal_dx, goal_dy)
        features.extend([
            clamp(goal_dx / 1600.0, -4.0, 4.0),
            clamp(goal_dy / 1600.0, -4.0, 4.0),
            clamp(goal_dist / 1600.0, 0.0, 6.0),
        ])
    else:
        features.extend([0.0, 0.0, 6.0])

    player_vel = state.get("playerVel", [0.0, 0.0])
    last_move = state.get("lastMoveDir", [1.0, 0.0])
    features.extend([clamp(float(player_vel[0]) / 3.5, -2.0, 2.0), clamp(float(player_vel[1]) / 3.5, -2.0, 2.0)])
    features.extend([clamp(float(last_move[0]), -1.0, 1.0), clamp(float(last_move[1]), -1.0, 1.0)])

    cell = state.get("cell", {})
    features.extend([float(cell.get("fracX", 0.5)), float(cell.get("fracY", 0.5))])

    walls = state.get("cellWalls", [False, False, False, False])
    open_dirs = state.get("openDirections", [])
    for index, name in enumerate(DIR_NAMES):
        open_value = 1.0 if (index < len(walls) and not walls[index]) or name in open_dirs else 0.0
        features.append(open_value)

    enemies = list(state.get("enemies", []))
    features.append(clamp(len(enemies) / 20.0, 0.0, 2.0))
    enemies.sort(key=lambda enemy: _rel_and_dist(enemy, player_pos)[2])
    for index in range(6):
        if index < len(enemies):
            enemy = enemies[index]
            dx, dy, dist = _rel_and_dist(enemy, player_pos)
            features.extend(
                [
                    clamp(dx / 800.0, -4.0, 4.0),
                    clamp(dy / 800.0, -4.0, 4.0),
                    clamp(dist / 800.0, 0.0, 6.0),
                    clamp(float(enemy.get("hp", 100.0)) / 100.0, 0.0, 2.0),
                    clamp(float(enemy.get("speed", 2.0)) / 3.0, 0.0, 2.0),
                ]
            )
        else:
            features.extend([0.0, 0.0, 6.0, 0.0, 0.0])

    items = list(state.get("nearbyItems", []))
    items.sort(key=lambda item: _rel_and_dist(item, player_pos)[2])
    for index in range(3):
        if index < len(items):
            dx, dy, dist = _rel_and_dist(items[index], player_pos)
            features.extend([clamp(dx / 800.0, -4.0, 4.0), clamp(dy / 800.0, -4.0, 4.0), clamp(dist / 800.0, 0.0, 6.0)])
        else:
            features.extend([0.0, 0.0, 6.0])

    features.extend(
        [
            clamp(float(state.get("pings", 0.0)) / 5.0, 0.0, 2.0),
            clamp(float(state.get("bullets", 0.0)) / 8.0, 0.0, 2.0),
            1.0 if state.get("mode") == "LEVEL" else 0.0,
            1.0 if state.get("difficulty") == "HARD" else 0.0,
        ]
    )
    return features


def enemy_in_shot_corridor(env: EchoMazeEnv, enemy: Dict[str, float]) -> Tuple[bool, float]:
    """判断敌人是否在射击走廊内。返回 (可命中, 命中置信度 0~1)。"""
    dx = enemy["rel"][0]
    dy = enemy["rel"][1]
    dist = enemy["dist"]
    if dist > 420:
        return False, 0.0
    aim_x, aim_y = env.last_move_dir
    aim_len = math.hypot(aim_x, aim_y) or 1.0
    aim_x /= aim_len
    aim_y /= aim_len
    dot = (dx * aim_x + dy * aim_y) / max(dist, 1.0)
    perpendicular = abs(dx * -aim_y + dy * aim_x)
    # 更严格的条件: dot>0.85（近乎直对）, perpendicular<30（偏离小）
    if dot > 0.85 and perpendicular < 30:
        return True, dot  # 高置信度
    elif dot > 0.72 and perpendicular < 36:
        return True, dot * 0.7  # 中等置信度
    return False, 0.0


def will_bullet_hit_enemy(env: EchoMazeEnv, enemy: Dict[str, float]) -> Tuple[bool, float]:
    """模拟弹道：判断子弹沿 last_move_dir 射击是否会命中该敌人。
    考虑反弹——沿4个方向搜索直到反弹次数耗尽。
    返回 (是否命中, 预测飞行距离)。"""
    bullet_x = env.player_pos[0]
    bullet_y = env.player_pos[1]
    bx, by = env.last_move_dir
    length = math.hypot(bx, by) or 1.0
    vx = bx / length * 8  # 简化的子弹速度
    vy = by / length * 8
    bounces = 6
    total_dist = 0.0
    max_dist = 800.0

    ex = enemy["pos"][0] if "pos" in enemy else env.player_pos[0] + enemy["rel"][0]
    ey = enemy["pos"][1] if "pos" in enemy else env.player_pos[1] + enemy["rel"][1]

    while bounces >= 0 and total_dist < max_dist:
        # 检查是否经过敌人附近（20px命中距离）
        # 简化为: 检查子弹路径到敌人的最近距离
        to_enemy = [ex - bullet_x, ey - bullet_y]
        along = (to_enemy[0] * vx + to_enemy[1] * vy) / (vx**2 + vy**2)
        along = max(0, along)
        closest_x = bullet_x + vx * along
        closest_y = bullet_y + vy * along
        closest_dist = math.hypot(ex - closest_x, ey - closest_y)

        if closest_dist < 20:
            return True, total_dist + along * math.hypot(vx, vy)

        # 前进到墙边
        # 简化的碰撞检测
        test_dist = min(400.0, max_dist - total_dist)
        test_x = bullet_x + vx * test_dist / math.hypot(vx, vy)
        test_y = bullet_y + vy * test_dist / math.hypot(vx, vy)

        gx = floor_div(test_x, CELL_SIZE)
        gy = floor_div(test_y, CELL_SIZE)
        lx = gx % CHUNK_SIZE
        ly = gy % CHUNK_SIZE
        cell = env.get_chunk(gx, gy).cells.get((lx, ly))
        walls = cell["walls"] if cell else [False]*4

        if walls[0] and test_y < gx * CELL_SIZE:
            vy *= -1; bounces -= 1
        elif walls[2] and test_y > gy * CELL_SIZE + CELL_SIZE:
            vy *= -1; bounces -= 1
        elif walls[3] and test_x < gx * CELL_SIZE:
            vx *= -1; bounces -= 1
        elif walls[1] and test_x > gx * CELL_SIZE + CELL_SIZE:
            vx *= -1; bounces -= 1
        else:
            total_dist += test_dist
            bullet_x = test_x
            bullet_y = test_y

    return False, total_dist


def expert_action(env: EchoMazeEnv) -> str:
    """优化后的专家决策: 只有确信命中才开枪，未命中会受惩罚"""
    if env.game_over or env.won:
        return "none"

    enemies = env.sorted_enemies()
    nearest = enemies[0] if enemies else None

    # 🎯 SHOOT: 弹道预测——只有确信命中才开枪
    if nearest and env.shoot_cooldown <= 0:
        # 方法1: 快速角度判断
        can_hit, confidence = enemy_in_shot_corridor(env, nearest)
        if can_hit and confidence >= 0.7:
            return "shoot"  # 高置信度射击
        # 方法2: 近距离盲射（>80% 命中可能）
        if nearest["dist"] < 80:
            return "shoot"
        # 未命中惩罚：如果之前射击了但没命中，记录
        if hasattr(env, '_missed_shots'):
            env._missed_shots += 1
        else:
            env._missed_shots = 0

    # DASH: 敌人极近且有能量 → 冲刺逃逸
    if nearest and nearest["dist"] < 90 and env.dash_cooldown <= 0 and env.energy > 40:
        # 向远离敌人的方向冲刺
        if nearest["dist"] > 0:
            env.last_move_dir = [-(nearest["rel"][0]) / nearest["dist"], -(nearest["rel"][1]) / nearest["dist"]]
        return "dash"

    # PING: 智能使用探测
    if env.energy > 30 and len(env.pings) == 0:
        nearby_enemy_count = sum(1 for e in enemies if e["dist"] < env.config["pingRadius"])
        if nearby_enemy_count >= 2:
            return "ping"  # 多个敌人 → 探测追踪
        if env.steps_since_ping > 100:
            return "ping"  # 太久没探测 → 刷新视野

    # 移动决策: 评分每个可行方向
    gx, gy, cell = env.current_cell()
    walls = cell["walls"]
    candidates = []
    for index, (dx, dy) in enumerate(DIRS):
        if walls[index]:
            continue
        action = DIR_NAMES[index]
        test_x = env.player_pos[0] + dx * CELL_SIZE
        test_y = env.player_pos[1] + dy * CELL_SIZE
        score = 0.0

        # 🎯 目标引导 (最高权重)
        if env.goal_pos is not None:
            goal_dx = env.goal_pos[0] - test_x
            goal_dy = env.goal_pos[1] - test_y
            goal_dist = math.hypot(goal_dx, goal_dy)
            score += 5000.0 / max(goal_dist, 1.0)  # 提高至5000

        # 🛡️ 敌人规避
        if enemies:
            min_enemy_dist = min(math.hypot(e["pos"][0] - test_x, e["pos"][1] - test_y) for e in enemies)
            score += min_enemy_dist * (3.0 if nearest and nearest["dist"] < 250 else 0.5)
            if nearest and nearest["dist"] < 150:
                score += min_enemy_dist * 2.0  # 很近时加倍规避

        # 🔍 探索奖励（减少重复走同一条路）
        visit_penalty = env.visit_counts.get((gx + dx, gy + dy), 0)
        score += 100.0 / (1 + visit_penalty)

        # 🏃 惯性（继续走同一方向）
        score += (dx * env.last_move_dir[0] + dy * env.last_move_dir[1]) * 25.0

        # 💎 道具吸引（能量低时）
        if env.energy < 60:
            for item in env.nearby_items(limit=3):
                item_dx, item_dy = item["rel"]
                item_x = env.player_pos[0] + item_dx
                item_y = env.player_pos[1] + item_dy
                score -= 0.3 * math.hypot(item_x - test_x, item_y - test_y)

        # 🎲 随机小幅波动（确保多样性）
        score += random.random() * 8.0
        candidates.append((score, action))

    if not candidates:
        return "none"

    candidates.sort(reverse=True)
    return candidates[0][1]


def write_jsonl(path: str, rows: Iterable[Dict[str, Any]]) -> None:
    with open(path, "w", encoding="utf-8") as handle:
        for row in rows:
            handle.write(json.dumps(row, ensure_ascii=False) + "\n")

