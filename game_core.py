# game_core.py
# Lógica de juego (movimiento por polígonos intacto), sprint y puente con IA.

import math
import random
from dataclasses import dataclass
from typing import List, Tuple
from OpenGL.GL import *
from render_utils import draw_tree, draw_key, draw_stickman

# ---------------- Config (idénticos + sprint) ----------------
WORLD_HALF = 40.0
TREE_COUNT = 180
TREE_SEED = 12345

PLAYER_MAX_SPEED = 3.0
PLAYER_ACCEL = 8.0
PLAYER_DECEL = 10.0
PLAYER_TURN_RATE = 150.0
PLAYER_RADIUS = 0.35

# Sprint (configurables)
RUN_TIME = 5.0
RUN_COOLDOWN = 2.0
RUN_FACTOR = 1.6  # velocidad sprint = PLAYER_MAX_SPEED * RUN_FACTOR

ASSASSIN_RADIUS = 0.4
ASSASSIN_HIT_RANGE = 1.1

KEY_PICKUP_RADIUS = 0.8
KEY_ROT_SPEED = 60.0

ROUND_TIME = 120.0

# ---------------- Utils (idénticos) ----------------
def clamp(v: float, lo: float, hi: float) -> float:
    return max(lo, min(hi, v))

def wrap_angle_deg(a: float) -> float:
    return (a + 180.0) % 360.0 - 180.0

def yaw_to_vec(yaw_deg: float) -> Tuple[float, float]:
    r = math.radians(yaw_deg)
    return math.sin(r), math.cos(r)

def dist_xz(a, b) -> float:
    return math.hypot(a[0]-b[0], a[2]-b[2])

# ---------------- GL-independent data + draw wrappers ----------------
@dataclass
class KeyItem:
    pos: List[float]
    yaw: float = 0.0
    collected: bool = False
    def update(self, dt: float):
        self.yaw = (self.yaw + KEY_ROT_SPEED * dt) % 360.0
    def draw(self):
        if self.collected: return
        glPushMatrix()
        glTranslatef(self.pos[0], 0.5, self.pos[2])
        glRotatef(self.yaw, 0, 1, 0)
        draw_key()
        glPopMatrix()

@dataclass
class Tree:
    x: float; z: float; scale: float
    def draw(self):
        glPushMatrix()
        glTranslatef(self.x, 0.0, self.z)
        glScalef(self.scale, self.scale, self.scale)
        draw_tree()
        glPopMatrix()

class Character:
    def __init__(self, pos=(0.0,0.0,0.0), yaw=0.0):
        self.pos = [pos[0], pos[1], pos[2]]
        self.yaw = yaw
        self.speed = 0.0
        self.max_speed = PLAYER_MAX_SPEED
        self.accel = PLAYER_ACCEL
        self.decel = PLAYER_DECEL
        self.turn_rate = PLAYER_TURN_RATE
        self.state = "Idle"
        self.anim_phase = 0.0
        # Sprint
        self._sprint_time = RUN_TIME
        self._cooldown = 0.0
        self._sprinting = False

    # --- misma cinemática de traslación/giro ---
    def _apply_motion(self, dt: float):
        sx, cz = yaw_to_vec(self.yaw)
        self.pos[0] += sx * self.speed * dt
        self.pos[2] += cz * self.speed * dt
        self.pos[0] = clamp(self.pos[0], -WORLD_HALF+1.5, WORLD_HALF-1.5)
        self.pos[2] = clamp(self.pos[2], -WORLD_HALF+1.5, WORLD_HALF-1.5)

    # Máquina de estados de sprint (no altera ecuaciones base)
    def _update_sprint(self, run_pressed: bool, dt: float):
        if self._cooldown > 0.0:
            self._cooldown = max(0.0, self._cooldown - dt)
            if self._cooldown == 0.0:
                self._sprint_time = RUN_TIME  # recarga al terminar cooldown

        if run_pressed and self._cooldown == 0.0 and self._sprint_time > 0.0:
            self._sprinting = True
            self._sprint_time = max(0.0, self._sprint_time - dt)
            if self._sprint_time == 0.0:
                self._sprinting = False
                self._cooldown = RUN_COOLDOWN
        else:
            if not run_pressed:
                self._sprinting = False

        self.max_speed = PLAYER_MAX_SPEED * (RUN_FACTOR if self._sprinting else 1.0)

    def sprint_status_text(self) -> str:
        if self._cooldown > 0.0:
            return f"Sprint CD: {self._cooldown:0.1f}s"
        if self._sprinting:
            return f"Sprint: {self._sprint_time:0.1f}s"
        return f"Sprint listo ({self._sprint_time:0.1f}s)"

    def move_update(self, dt: float, forward_intent: int, turning: int, run: bool):
        self._update_sprint(bool(run), dt)

        if turning != 0:
            self.state = "Turning"
            self.yaw += turning * self.turn_rate * dt
        if forward_intent != 0:
            self.state = "Walk"
            self.speed += self.accel * dt * (1 if forward_intent > 0 else -1)
        else:
            if abs(self.speed) > 1e-3:
                self.state = "Idle" if abs(self.speed) < 0.2 else "Walk"
                sign = 1.0 if self.speed > 0 else -1.0
                self.speed -= sign * self.decel * dt
            else:
                self.speed = 0.0
                self.state = "Idle"

        self.speed = clamp(self.speed, -self.max_speed, self.max_speed)
        self.yaw = wrap_angle_deg(self.yaw)
        self._apply_motion(dt)

    def anim_update(self, dt_anim: float):
        base_rate = max(0.6, min(2.4, abs(self.speed)))
        if self._sprinting:
            base_rate *= 1.30   # animación 30% más rápida mientras corre
        self.anim_phase = (self.anim_phase + dt_anim * base_rate * 6.0) % (math.tau)

    def draw(self, with_knife=False):
        glPushMatrix()
        glTranslatef(self.pos[0], 0.0, self.pos[2])
        glRotatef(self.yaw, 0, 1, 0)
        sp_norm = clamp(abs(self.speed)/(PLAYER_MAX_SPEED*RUN_FACTOR), 0.0, 1.0)
        draw_stickman(self.anim_phase, sp_norm, with_knife=with_knife)
        glPopMatrix()

# --- IA Julia Bridge ---
from ai.ai_bridge import AssassinBrain

class Assassin(Character):
    def __init__(self, pos=(6.0,0.0,-6.0), yaw=180.0, jl_file: str = ""):
        super().__init__(pos, yaw)
        self.brain = AssassinBrain(jl_file, init_pos=pos, yaw=yaw)
        self._ai_state = "MOVE"

    def ai_update(self, dt: float, target_pos: Tuple[float,float,float], target_running: bool):
        pos, yaw, speed = self.brain.step(tuple(target_pos), float(dt), bool(target_running))
        self.pos[0], self.pos[1], self.pos[2] = pos
        self.yaw = yaw
        self.speed = speed
        self._ai_state = self.brain.state()

    def ai_state(self) -> str:
        return self._ai_state

    def set_cycles(self, move_cycles: int, rest_cycles: int) -> bool:
        return self.brain.set_cycles(move_cycles, rest_cycles)

# ---------------- World generators ----------------
def make_forest(seed: int, n: int) -> List[Tree]:
    rng = random.Random(seed)
    out: List[Tree] = []
    for _ in range(n):
        x = rng.uniform(-WORLD_HALF+2.0, WORLD_HALF-2.0)
        z = rng.uniform(-WORLD_HALF+2.0, WORLD_HALF-2.0)
        if math.hypot(x, z) < 4.0:
            continue
        out.append(Tree(x, z, rng.uniform(0.7, 1.3)))
    return out

def make_keys_grid() -> List[KeyItem]:
    coords = [(-10,-10), (-5,8), (0,-12), (7,-4), (12,10),
              (-14,14), (15,-15), (-18,2), (4,15), (-3,-17)]
    return [KeyItem([x, 0.0, z]) for (x, z) in coords]
