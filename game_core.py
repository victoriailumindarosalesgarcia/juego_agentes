# game_core.py
import math, random
from dataclasses import dataclass
from typing import List, Tuple
from OpenGL.GL import *
from OpenGL.GLU import gluCylinder
from render_utils import draw_key_halo, draw_tree, quadric, draw_house_unit
from objloader import OBJ

# =============== Config ===============
WORLD_HALF = 40.0
TREE_COUNT = 180
TREE_SEED = 12345

PLAYER_MAX_SPEED = 3.0
PLAYER_ACCEL = 8.0
PLAYER_DECEL = 10.0
PLAYER_TURN_RATE = 150.0
PLAYER_RADIUS = 0.35

RUN_TIME = 5.0
RUN_COOLDOWN = 2.0
RUN_FACTOR = 1.6

ASSASSIN_RADIUS = 0.4
ASSASSIN_HIT_RANGE = 1.1
ASSASSIN_SPEED_FACTOR = 1.35

KEY_PICKUP_RADIUS = 0.8
KEY_ROT_SPEED = 60.0

ROUND_TIME = 120.0

# =============== Utils ===============
def clamp(v: float, lo: float, hi: float) -> float: return max(lo, min(hi, v))
def wrap_angle_deg(a: float) -> float: return (a + 180.0) % 360.0 - 180.0
def yaw_to_vec(yaw_deg: float) -> Tuple[float, float]:
    r = math.radians(yaw_deg); return math.sin(r), math.cos(r)
def dist_xz(a, b) -> float: return math.hypot(a[0]-b[0], a[2]-b[2])

# =============== OBJ helper ===============
class OBJMesh:
    def __init__(self, path):
        self.obj = OBJ(path)
        self._aabb()
    def _aabb(self):
        verts = getattr(self.obj, "vertices", [])
        if not verts: self.aabb_min=[0,0,0]; self.aabb_max=[0,0,0]; return
        xs=[v[0] for v in verts]; ys=[v[1] for v in verts]; zs=[v[2] for v in verts]
        self.aabb_min=[min(xs),min(ys),min(zs)]; self.aabb_max=[max(xs),max(ys),max(zs)]
    @property
    def height(self): return float(self.aabb_max[1]-self.aabb_min[1])
    @property
    def width(self):  return float(self.aabb_max[0]-self.aabb_min[0])
    def draw(self): self.obj.render()

# Llave (OBJ)
_KEY_MESH = None
_KEY_SCALE = 1.0
def set_key_model(mesh, target_height: float = 0.5):
    global _KEY_MESH, _KEY_SCALE
    _KEY_MESH = mesh
    _KEY_SCALE = 1.0 if mesh is None or mesh.height <= 1e-6 else float(target_height / mesh.height)

# --- PATCH A: game_core.py (añadir tras set_key_model) ---
_TREE_MESH = None
_TREE_SCALE = 1.0
_HOUSE_MESH = None
_HOUSE_SCALE = 1.0

def set_tree_model(mesh, target_height: float = 4.8):
    global _TREE_MESH, _TREE_SCALE
    _TREE_MESH = mesh
    if mesh is None or mesh.height <= 1e-6:
        _TREE_SCALE = 1.0
    else:
        _TREE_SCALE = float(target_height / mesh.height)

def set_house_model(mesh, target_height: float = 2.6):
    global _HOUSE_MESH, _HOUSE_SCALE
    _HOUSE_MESH = mesh
    if mesh is None or mesh.height <= 1e-6:
        _HOUSE_SCALE = 1.0
    else:
        _HOUSE_SCALE = float(target_height / mesh.height)

# =============== Rig por piezas ===========
class Part:
    def __init__(self, mesh:OBJMesh, pivot_frac=0.5, offset=(0,0,0), rot=(0,0,0)):
        self.mesh=mesh; self.pivot_frac=float(pivot_frac)
        self.offset=[float(offset[0]), float(offset[1]), float(offset[2])]
        self.rot=[float(rot[0]), float(rot[1]), float(rot[2])]
    def _pivot_y(self): return float(self.mesh.aabb_min[1] + self.pivot_frac * self.mesh.height)
    def draw(self, rx=0, ry=0, rz=0):
        yp=self._pivot_y()
        glPushMatrix()
        glTranslatef(*self.offset); glTranslatef(0, yp, 0)
        glRotatef(self.rot[0]+rx, 1,0,0); glRotatef(self.rot[1]+ry, 0,1,0); glRotatef(self.rot[2]+rz, 0,0,1)
        glTranslatef(0,-yp,0); self.mesh.draw()
        glPopMatrix()

class RigOBJ:
    def __init__(self, assets_dir:str, target_height=1.8, orient_fix=(0,0,0), tint=(1,1,1)):
        from pathlib import Path
        p = Path(assets_dir)
        self.h = float(target_height); self.orient_fix = tuple(float(a) for a in orient_fix); self.tint=tint

        self.torso_m = OBJMesh(str(p/"Torso.obj"))
        self.head_m  = OBJMesh(str(p/"Cabeza.obj"))
        self.armL_m  = OBJMesh(str(p/"Brazo_I.obj"))
        self.armR_m  = OBJMesh(str(p/"Brazo_D.obj"))
        self.legL_m  = OBJMesh(str(p/"Pierna_I.obj"))
        self.legR_m  = OBJMesh(str(p/"Pierna_D.obj"))

        self.leg_len   = self.h * 0.50; self.torso_len = self.h * 0.50
        torso_h = max(1e-6, self.torso_m.height); self.model_scale = self.torso_len / torso_h
        s = self.model_scale

        pelvis_y = self.leg_len
        tmin_y = self.torso_m.aabb_min[1]; tmax_y = self.torso_m.aabb_max[1]
        torso_y_world = pelvis_y - (tmin_y * s); torso_top = (tmax_y*s) + torso_y_world

        torso_w = max(1e-6, self.torso_m.width * s)
        arm_gap = 0.03 * self.h; off_arm_x = torso_w * 0.5 + arm_gap; off_leg_x = min(torso_w * 0.35, 0.12 * self.h)

        aL_max_y = self.armL_m.aabb_max[1]; aR_max_y = self.armR_m.aabb_max[1]
        off_armL_y = torso_top - (aL_max_y*s); off_armR_y = torso_top - (aR_max_y*s)
        lL_max_y = self.legL_m.aabb_max[1]; lR_max_y = self.legR_m.aabb_max[1]
        off_legL_y = pelvis_y - (lL_max_y*s); off_legR_y = pelvis_y - (lR_max_y*s)

        head_gap = -0.05 * self.h
        h_min_y = self.head_m.aabb_min[1]; off_head_y = (torso_top + head_gap) - (h_min_y*s)

        def inv(v): return v / s
        self.torso = Part(self.torso_m, pivot_frac=0.5, offset=(0, inv(torso_y_world), 0))
        self.head  = Part(self.head_m,  pivot_frac=0.0, offset=(0, inv(off_head_y), 0))
        self.armL  = Part(self.armL_m,  pivot_frac=1.0, offset=(-inv(off_arm_x), inv(off_armL_y), 0))
        self.armR  = Part(self.armR_m,  pivot_frac=1.0, offset=(+inv(off_arm_x), inv(off_armR_y), 0))
        self.legL  = Part(self.legL_m,  pivot_frac=1.0, offset=(-inv(off_leg_x), inv(off_legL_y), 0))
        self.legR  = Part(self.legR_m,  pivot_frac=1.0, offset=(+inv(off_leg_x), inv(off_legR_y), 0))

    def _draw_parts(self, arm_swing, leg_swing):
        self.legL.draw(rx=-leg_swing); self.legR.draw(rx=+leg_swing)
        self.torso.draw()
        self.armL.draw(rx=+arm_swing); self.armR.draw(rx=-arm_swing)
        self.head.draw()

    def draw(self, anim_phase:float, speed_norm:float, outline:bool=True):
        arm_swing = math.sin(anim_phase) * 25.0 * speed_norm
        leg_swing = math.sin(anim_phase) * 35.0 * speed_norm
        glPushMatrix()
        if any(abs(a) > 1e-6 for a in self.orient_fix):
            glRotatef(self.orient_fix[0], 1,0,0); glRotatef(self.orient_fix[1], 0,1,0); glRotatef(self.orient_fix[2], 0,0,1)
        glScalef(self.model_scale, self.model_scale, self.model_scale)
        bob = 0.015 * speed_norm; glTranslatef(0, bob / max(1e-6, self.model_scale), 0)

        if outline:
            glPushAttrib(GL_ENABLE_BIT | GL_POLYGON_BIT | GL_CURRENT_BIT | GL_LIGHTING_BIT | GL_TEXTURE_BIT)
            glDisable(GL_LIGHTING); glDisable(GL_TEXTURE_2D)
            glColor3f(0,0,0); glEnable(GL_CULL_FACE); glCullFace(GL_FRONT)
            glScalef(1.03, 1.03, 1.03); self._draw_parts(arm_swing, leg_swing)
            glPopAttrib()

        glColor3f(1,1,1); self._draw_parts(arm_swing, leg_swing)
        glPopMatrix()

# =============== Entidades ===============
@dataclass
class KeyItem:
    pos: List[float]; yaw: float = 0.0; collected: bool = False
    def update(self, dt: float): self.yaw = (self.yaw + KEY_ROT_SPEED * dt) % 360.0
    def draw(self):
        if self.collected: return
        draw_key_halo(self.pos[0], self.pos[2], outer=0.85)
        glPushMatrix(); glTranslatef(self.pos[0], 0.5, self.pos[2]); glRotatef(self.yaw, 0, 1, 0)
        glMaterialfv(GL_FRONT_AND_BACK, GL_EMISSION, (0.35, 0.25, 0.05, 1.0))
        if _KEY_MESH is not None:
            glScalef(_KEY_SCALE, _KEY_SCALE, _KEY_SCALE); _KEY_MESH.draw()
        else:
            glColor3f(1.0,0.85,0.2); glScalef(0.2,0.05,0.05); from render_utils import glut_box; glut_box()
        glMaterialfv(GL_FRONT_AND_BACK, GL_EMISSION, (0.0,0.0,0.0,1.0))
        glPopMatrix()

@dataclass
class Tree:
    x: float; z: float; scale: float
    trunk: Tuple[float,float,float]; canopy: Tuple[float,float,float]; phase: float
    def draw(self, t: float = 0.0):
        glPushMatrix(); glTranslatef(self.x, 0.0, self.z)
        if _TREE_MESH is not None:
            sway = math.sin(t*0.6 + self.phase) * 2.5
            glRotatef(sway, 0, 0, 1)
            glScalef(_TREE_SCALE*self.scale, _TREE_SCALE*self.scale, _TREE_SCALE*self.scale)
            _TREE_MESH.draw()
        else:
            sway = math.sin(t*0.6 + self.phase) * 2.5
            draw_tree(trunk=self.trunk, canopy=self.canopy, scale=self.scale, sway_deg=sway)
        glPopMatrix()

# -------------- Casa --------------
@dataclass
class House:
    x: float; z: float; w: float = 3.0; d: float = 3.0; h: float = 2.2; entry_half: float = 1.8
    def draw(self):
        glPushMatrix(); glTranslatef(self.x, 0.0, self.z)
        if _HOUSE_MESH is not None:
            glScalef(_HOUSE_SCALE, _HOUSE_SCALE, _HOUSE_SCALE)
            _HOUSE_MESH.draw()
        else:
            draw_house_unit(self.w, self.h, self.d)
        glPopMatrix()
    def inside_entry(self, pos) -> bool:
        return (abs(pos[0] - self.x) <= self.entry_half) and (abs(pos[2] - self.z) <= self.entry_half)

def make_house(world_half: float) -> House: return House(x=0.0, z=-(world_half - 5.0))

# -------------- IA Bridge --------------
from ai.ai_bridge import AssassinBrain

class Character:
    def __init__(self, pos=(0,0,0), yaw=0.0, rig:RigOBJ|None=None):
        self.pos = [pos[0], pos[1], pos[2]]; self.yaw = yaw; self.speed = 0.0
        self.max_speed = PLAYER_MAX_SPEED; self.accel = PLAYER_ACCEL; self.decel = PLAYER_DECEL
        self.turn_rate = PLAYER_TURN_RATE; self.state = "Idle"; self.anim_phase = 0.0
        self._sprint_time = RUN_TIME; self._cooldown = 0.0; self._sprinting = False
        self.rig = rig

    # Exposición para HUD (sin cambiar lógica)
    def sprint_fraction(self) -> float:
        return 0.0 if RUN_TIME <= 0 else max(0.0, min(1.0, self._sprint_time / RUN_TIME))
    def cooldown_fraction(self) -> float:
        return 0.0 if RUN_COOLDOWN <= 0 else max(0.0, min(1.0, self._cooldown / RUN_COOLDOWN))
    def is_sprinting(self) -> bool:
        return bool(self._sprinting)

    def _apply_motion(self, dt: float):
        sx, cz = yaw_to_vec(self.yaw)
        self.pos[0] += sx * self.speed * dt; self.pos[2] += cz * self.speed * dt
        self.pos[0] = clamp(self.pos[0], -WORLD_HALF+1.5, WORLD_HALF-1.5)
        self.pos[2] = clamp(self.pos[2], -WORLD_HALF+1.5, WORLD_HALF-1.5)

    def _update_sprint(self, run_pressed: bool, dt: float):
        if self._cooldown > 0.0:
            self._cooldown = max(0.0, self._cooldown - dt)
            if self._cooldown == 0.0: self._sprint_time = RUN_TIME
        if run_pressed and self._cooldown == 0.0 and self._sprint_time > 0.0:
            self._sprinting = True; self._sprint_time = max(0.0, self._sprint_time - dt)
            if self._sprint_time == 0.0: self._sprinting = False; self._cooldown = RUN_COOLDOWN
        else:
            if not run_pressed: self._sprinting = False
        self.max_speed = PLAYER_MAX_SPEED * (RUN_FACTOR if self._sprinting else 1.0)

    def sprint_status_text(self) -> str:
        if self._cooldown > 0.0: return f"Sprint CD: {self._cooldown:0.1f}s"
        if self._sprinting: return f"Sprint: {self._sprint_time:0.1f}s"
        return f"Sprint listo ({self._sprint_time:0.1f}s)"

    def move_update(self, dt: float, forward_intent: int, turning: int, run: bool):
        self._update_sprint(bool(run), dt)
        if turning != 0:
            self.state = "Turning"; self.yaw += turning * self.turn_rate * dt
        if forward_intent != 0:
            self.state = "Walk"; self.speed += self.accel * dt * (1 if forward_intent > 0 else -1)
        else:
            if abs(self.speed) > 1e-3:
                self.state = "Idle" if abs(self.speed) < 0.2 else "Walk"
                sign = 1.0 if self.speed > 0 else -1.0
                self.speed -= sign * self.decel * dt
            else:
                self.speed = 0.0; self.state = "Idle"
        self.speed = clamp(self.speed, -self.max_speed, self.max_speed)
        self.yaw = wrap_angle_deg(self.yaw); self._apply_motion(dt)

    def anim_update(self, dt_anim: float):
        base = max(0.6, min(2.4, abs(self.speed)))
        if self._sprinting: base *= 1.30
        self.anim_phase = (self.anim_phase + dt_anim * base * 6.0) % (math.tau)

    def draw(self, with_knife=False):
        glPushMatrix(); glTranslatef(self.pos[0], 0.0, self.pos[2]); glRotatef(self.yaw, 0,1,0)
        sp_norm = clamp(abs(self.speed)/(PLAYER_MAX_SPEED*RUN_FACTOR), 0.0, 1.0)
        if self.rig is not None: self.rig.draw(self.anim_phase, sp_norm, outline=True)
        else:
            from render_utils import glut_box
            glColor3f(0.85,0.85,0.9); glScalef(0.5,0.5,0.5); glut_box()
        glPopMatrix()

class Assassin(Character):
    def __init__(self, pos=(6.0,0.0,-6.0), yaw=180.0, jl_file:str="", rig:RigOBJ|None=None):
        super().__init__(pos, yaw, rig=rig)
        self.brain = AssassinBrain(jl_file, init_pos=pos, yaw=yaw); self._ai_state = "MOVE"
    def ai_update(self, dt: float, target_pos: Tuple[float,float,float], target_running: bool):
        old_pos = tuple(self.pos)
        pos, yaw, speed = self.brain.step(tuple(target_pos), float(dt), bool(target_running))
        dx, dz = (pos[0] - old_pos[0], pos[2] - old_pos[2])
        if abs(dx) > 1e-6 or abs(dz) > 1e-6:  # MOVE
            factor = max(1.0, ASSASSIN_SPEED_FACTOR)
            pos = (old_pos[0] + dx*factor, pos[1], old_pos[2] + dz*factor)
        self.pos[0], self.pos[1], self.pos[2] = (
            clamp(pos[0], -WORLD_HALF+1.5, WORLD_HALF-1.5), pos[1],
            clamp(pos[2], -WORLD_HALF+1.5, WORLD_HALF-1.5)
        )
        self.yaw = yaw; self.speed = speed * (ASSASSIN_SPEED_FACTOR if (abs(dx)>1e-6 or abs(dz)>1e-6) else 1.0)
        self._ai_state = self.brain.state()
    def ai_state(self) -> str: return self._ai_state

# =============== Mundo ===============
def _vary(color, rng, amt=0.12):
    return tuple(max(0.0, min(1.0, c * (1.0 + rng.uniform(-amt, amt)))) for c in color)

def make_forest(seed: int, n: int) -> List['Tree']:
    rng = random.Random(seed); out: List[Tree] = []
    base_trunk = (0.25,0.18,0.12); base_canop = (0.06,0.25,0.08)
    for _ in range(n):
        x = rng.uniform(-WORLD_HALF+2.0, WORLD_HALF-2.0)
        z = rng.uniform(-WORLD_HALF+2.0, WORLD_HALF-2.0)
        if math.hypot(x, z) < 4.0: continue
        scl = rng.uniform(0.7, 1.3); phase = rng.uniform(0, math.tau)
        out.append(Tree(x, z, scl, _vary(base_trunk, rng), _vary(base_canop, rng), phase))
    return out

def make_keys_grid() -> List[KeyItem]:
    coords = [(-10,-10), (-5,8), (0,-12), (7,-4), (12,10),
              (-14,14), (15,-15), (-18,2), (4,15), (-3,-17)]
    return [KeyItem([x, 0.0, z]) for (x, z) in coords]
