# /main.py
"""
juego_agentes: bosque 3D, jugador FSM, llaves, asesino IA (Julia via PyJulia / fallback Python).
Controles: W/A/S/D, Shift para correr, ESC para salir.

Requisitos:
  pip install pygame PyOpenGL PyOpenGL_accelerate julia
  python -c "import julia; julia.install()"
Ejecución con Julia (Anaconda-friendly):
  python-jl main.py
"""
import math
import random
import sys
import os
from pathlib import Path
from dataclasses import dataclass
from typing import List, Tuple

import pygame
from pygame.locals import DOUBLEBUF, OPENGL, QUIT, KEYDOWN, K_ESCAPE, K_w, K_a, K_s, K_d, K_LSHIFT
from OpenGL.GL import *
from OpenGL.GLU import *

# --- asegurar que 'ai/' sea importable aunque python-jl cambie el cwd ---
ROOT = Path(__file__).resolve().parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))
JL_FILE = str((ROOT / "ai" / "asesino.jl").resolve())

# ---------------- Config ----------------
WIN_W, WIN_H = 1280, 720
ANIM_FPS = 30.0
RENDER_FPS = 60.0

CAM_DIST = 8.0
CAM_PITCH = math.radians(35.0)
CAM_HEIGHT = 2.2

WORLD_HALF = 40.0
TREE_COUNT = 180
TREE_SEED = 12345

PLAYER_MAX_SPEED = 3.0
PLAYER_RUN_SPEED = 5.0
PLAYER_ACCEL = 8.0
PLAYER_DECEL = 10.0
PLAYER_TURN_RATE = 150.0
PLAYER_RADIUS = 0.35

ASSASSIN_MAX_SPEED = 4.0
ASSASSIN_RUN_SPEED = 6.0
ASSASSIN_ACCEL = 7.0
ASSASSIN_TURN_RATE = 120.0
ASSASSIN_RADIUS = 0.4
ASSASSIN_HIT_RANGE = 1.1

KEY_PICKUP_RADIUS = 0.8
KEY_ROT_SPEED = 60.0

ROUND_TIME = 120.0

# ---------------- Utils ----------------
def clamp(v: float, lo: float, hi: float) -> float:
    return max(lo, min(hi, v))

def wrap_angle_deg(a: float) -> float:
    return (a + 180.0) % 360.0 - 180.0

def yaw_to_vec(yaw_deg: float) -> Tuple[float, float]:
    r = math.radians(yaw_deg)
    return math.sin(r), math.cos(r)

def dist_xz(a, b) -> float:
    return math.hypot(a[0]-b[0], a[2]-b[2])

# ---------------- GL helpers ----------------
_quadric = None
def quadric():
    global _quadric
    if _quadric is None:
        _quadric = gluNewQuadric()
        gluQuadricNormals(_quadric, GLU_SMOOTH)
    return _quadric

def glut_box():
    glBegin(GL_QUADS)
    glNormal3f( 0, 0, 1)
    glVertex3f(-0.5,-0.5, 0.5); glVertex3f(0.5,-0.5,0.5); glVertex3f(0.5,0.5,0.5); glVertex3f(-0.5,0.5,0.5)
    glNormal3f( 0, 0,-1)
    glVertex3f(-0.5,-0.5,-0.5); glVertex3f(-0.5,0.5,-0.5); glVertex3f(0.5,0.5,-0.5); glVertex3f(0.5,-0.5,-0.5)
    glNormal3f( 1, 0, 0)
    glVertex3f(0.5,-0.5,-0.5); glVertex3f(0.5,0.5,-0.5); glVertex3f(0.5,0.5,0.5); glVertex3f(0.5,-0.5,0.5)
    glNormal3f(-1, 0, 0)
    glVertex3f(-0.5,-0.5,-0.5); glVertex3f(-0.5,-0.5,0.5); glVertex3f(-0.5,0.5,0.5); glVertex3f(-0.5,0.5,-0.5)
    glNormal3f( 0, 1, 0)
    glVertex3f(-0.5,0.5,-0.5); glVertex3f(-0.5,0.5,0.5); glVertex3f(0.5,0.5,0.5); glVertex3f(0.5,0.5,-0.5)
    glNormal3f( 0,-1, 0)
    glVertex3f(-0.5,-0.5,-0.5); glVertex3f(0.5,-0.5,-0.5); glVertex3f(0.5,-0.5,0.5); glVertex3f(-0.5,-0.5,0.5)
    glEnd()

def draw_ground():
    glDisable(GL_LIGHTING)
    glBegin(GL_QUADS)
    glNormal3f(0,1,0)
    glColor3f(0.08,0.12,0.08)
    s = WORLD_HALF
    glVertex3f(-s,0,-s); glVertex3f(s,0,-s); glVertex3f(s,0,s); glVertex3f(-s,0,s)
    glEnd()
    glEnable(GL_LIGHTING)

def draw_tree():
    glPushMatrix()
    glColor3f(0.25,0.18,0.12)
    glRotatef(-90,1,0,0)
    gluCylinder(quadric(), 0.15, 0.13, 3.0, 8,1)
    glPopMatrix()
    glPushMatrix()
    glTranslatef(0,3.0,0)
    glColor3f(0.06,0.25,0.08)
    glRotatef(-90,1,0,0)
    gluCylinder(quadric(),1.0,0.0,2.0,8,1)
    glPopMatrix()

def draw_key(radius=0.25, thickness=0.07):
    glColor3f(1.0,0.85,0.2)
    glPushMatrix()
    glRotatef(90,1,0,0)
    gluDisk(quadric(), radius - thickness, radius + thickness, 24, 1)
    glPopMatrix()
    glPushMatrix()
    glScalef(0.6,0.12,0.12)
    glut_box()
    glPopMatrix()

def draw_stickman(anim_phase: float, speed_norm: float, with_knife=False):
    arm_swing = math.sin(anim_phase)*25.0*speed_norm
    leg_swing = math.sin(anim_phase)*35.0*speed_norm
    glColor3f(0.85,0.85,0.9)
    glPushMatrix(); glTranslatef(0,1.4,0); glScalef(0.25,0.7,0.15); glut_box(); glPopMatrix()
    glPushMatrix(); glTranslatef(0,2.15,0); glScalef(0.25,0.25,0.25); glut_box(); glPopMatrix()
    glPushMatrix(); glTranslatef(-0.17,0.7,0); glRotatef(-leg_swing,1,0,0); glTranslatef(0,-0.5,0); glScalef(0.12,0.9,0.12); glut_box(); glPopMatrix()
    glPushMatrix(); glTranslatef( 0.17,0.7,0); glRotatef( leg_swing,1,0,0); glTranslatef(0,-0.5,0); glScalef(0.12,0.9,0.12); glut_box(); glPopMatrix()
    glPushMatrix(); glTranslatef(-0.32,1.6,0); glRotatef( arm_swing,1,0,0); glTranslatef(0,-0.4,0); glScalef(0.1,0.8,0.1); glut_box(); glPopMatrix()
    glPushMatrix(); glTranslatef( 0.32,1.6,0); glRotatef(-arm_swing,1,0,0); glTranslatef(0,-0.4,0); glScalef(0.1,0.8,0.1); glut_box()
    if with_knife:
        glPushMatrix(); glTranslatef(0.0,-0.6,0.0); glRotatef(90,0,1,0); glScalef(0.02,0.02,0.35); glColor3f(0.85,0.85,0.85); glut_box(); glPopMatrix()
    glPopMatrix()

# ---------------- Entities ----------------
@dataclass
class KeyItem:
    pos: List[float]
    yaw: float = 0.0
    collected: bool = False
    def update(self, dt: float):
        self.yaw = (self.yaw + KEY_ROT_SPEED * dt) % 360.0
    def draw(self):
        if self.collected: return
        glPushMatrix(); glTranslatef(self.pos[0],0.5,self.pos[2]); glRotatef(self.yaw,0,1,0); draw_key(); glPopMatrix()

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
    def _apply_motion(self, dt: float):
        sx, cz = yaw_to_vec(self.yaw)
        self.pos[0] += sx * self.speed * dt
        self.pos[2] += cz * self.speed * dt
        self.pos[0] = clamp(self.pos[0], -WORLD_HALF+1.5, WORLD_HALF-1.5)
        self.pos[2] = clamp(self.pos[2], -WORLD_HALF+1.5, WORLD_HALF-1.5)
    def move_update(self, dt: float, forward_intent: int, turning: int, run: bool):
        self.max_speed = PLAYER_RUN_SPEED if run else PLAYER_MAX_SPEED
        if turning != 0:
            self.state = "Turning"
            self.yaw += turning * self.turn_rate * dt
        if forward_intent != 0:
            self.state = "Walk"
            self.speed += self.accel * dt * (1 if forward_intent>0 else -1)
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
        step_rate = max(0.6, min(2.4, abs(self.speed)))
        self.anim_phase = (self.anim_phase + dt_anim * step_rate * 6.0) % (math.tau)
    def draw(self, with_knife=False):
        glPushMatrix(); glTranslatef(self.pos[0],0.0,self.pos[2]); glRotatef(self.yaw,0,1,0)
        sp_norm = clamp(abs(self.speed)/PLAYER_RUN_SPEED, 0.0, 1.0)
        draw_stickman(self.anim_phase, sp_norm, with_knife=with_knife)
        glPopMatrix()

# --- IA Julia Bridge ---
from ai.ai_bridge import AssassinBrain

class Assassin(Character):
    def __init__(self, pos=(3.0,0.0,3.0), yaw=180.0):
        super().__init__(pos, yaw)
        self.max_speed = ASSASSIN_MAX_SPEED
        self.accel = ASSASSIN_ACCEL
        self.turn_rate = ASSASSIN_TURN_RATE
        self.attack_timer = 0.0
        self.brain = AssassinBrain(JL_FILE, init_pos=pos, yaw=yaw)
    def ai_update(self, dt: float, target_pos: Tuple[float,float,float], target_running: bool):
        pos, yaw, speed = self.brain.step(tuple(target_pos), float(dt), bool(target_running))
        self.pos[0], self.pos[1], self.pos[2] = pos
        self.yaw = yaw
        self.speed = speed
        if dist_xz(self.pos, target_pos) <= ASSASSIN_HIT_RANGE:
            self.attack_timer = 0.25
        else:
            self.attack_timer = max(0.0, self.attack_timer - dt)
    def draw(self):
        glPushMatrix(); glTranslatef(self.pos[0],0.0,self.pos[2]); glRotatef(self.yaw,0,1,0)
        sp_norm = clamp(self.speed/ASSASSIN_RUN_SPEED, 0.0, 1.0)
        if self.attack_timer > 0.0: glRotatef(10.0,0,0,1)
        draw_stickman(self.anim_phase, sp_norm, with_knife=True)
        glPopMatrix()

# ---------------- Forest / Keys ----------------
@dataclass
class Tree:
    x: float; z: float; scale: float
    def draw(self):
        glPushMatrix(); glTranslatef(self.x,0.0,self.z); glScalef(self.scale,self.scale,self.scale); draw_tree(); glPopMatrix()

def make_forest(seed: int, n: int) -> List[Tree]:
    rng = random.Random(seed)
    out: List[Tree] = []
    for _ in range(n):
        x = rng.uniform(-WORLD_HALF+2.0, WORLD_HALF-2.0)
        z = rng.uniform(-WORLD_HALF+2.0, WORLD_HALF-2.0)
        if math.hypot(x, z) < 4.0: continue
        out.append(Tree(x,z, rng.uniform(0.7,1.3)))
    return out

def make_keys_grid() -> List[KeyItem]:
    coords = [(-10,-10), (-5,8), (0,-12), (7,-4), (12,10), (-14,14), (15,-15), (-18,2), (4,15), (-3,-17)]
    return [KeyItem([x,0.0,z]) for (x,z) in coords]

# ---------------- Camera / GL setup ----------------
def apply_camera(target_pos: Tuple[float,float,float], target_yaw: float):
    tx,_,tz = target_pos
    back_x, back_z = yaw_to_vec(target_yaw + 180.0)
    cam_x = tx + back_x * CAM_DIST
    cam_z = tz + back_z * CAM_DIST
    cam_y = CAM_HEIGHT + 2.0
    glMatrixMode(GL_MODELVIEW); glLoadIdentity()
    gluLookAt(cam_x, cam_y, cam_z, tx, 1.2, tz, 0,1,0)

def setup_gl():
    glEnable(GL_DEPTH_TEST)
    glEnable(GL_CULL_FACE); glCullFace(GL_BACK)
    glEnable(GL_LIGHTING); glEnable(GL_LIGHT0)
    glLightfv(GL_LIGHT0, GL_POSITION, (1.0,3.0,1.0,0.0))
    glLightfv(GL_LIGHT0, GL_DIFFUSE, (0.8,0.8,0.8,1.0))
    glLightfv(GL_LIGHT0, GL_AMBIENT, (0.15,0.15,0.2,1.0))
    glEnable(GL_COLOR_MATERIAL); glColorMaterial(GL_FRONT_AND_BACK, GL_AMBIENT_AND_DIFFUSE)
    glEnable(GL_FOG); glFogi(GL_FOG_MODE, GL_EXP2)
    glFogfv(GL_FOG_COLOR, (GLfloat*4)(0.03,0.05,0.05,1.0))
    glFogf(GL_FOG_DENSITY, 0.02)
    glClearColor(0.02,0.03,0.04,1.0)

def setup_projection(w: int, h: int):
    glViewport(0,0,w,h)
    glMatrixMode(GL_PROJECTION); glLoadIdentity()
    gluPerspective(60.0, w/float(h), 0.1, 200.0)
    glMatrixMode(GL_MODELVIEW)

# ---------------- HUD ----------------
def draw_hud(screen, font, time_left: float, keys_collected: int, total_keys: int, state: str, backend: str):
    text = f"Tiempo: {max(0, int(time_left))}s   Llaves: {keys_collected}/{total_keys}   Estado: {state}   IA: {backend}"
    surf = font.render(text, True, (230,230,240))
    screen.blit(surf, (16,12))

# ---------------- Game Loop ----------------
def main():
    pygame.init()
    pygame.display.set_caption("juego_agentes — bosque 3D (Julia AI)")
    screen = pygame.display.set_mode((WIN_W, WIN_H), DOUBLEBUF | OPENGL)
    clock = pygame.time.Clock()
    font = pygame.font.SysFont("consolas,monospace", 22)

    setup_gl(); setup_projection(WIN_W, WIN_H)

    trees = make_forest(TREE_SEED, TREE_COUNT)
    keys = make_keys_grid()

    player = Character(pos=(0.0,0.0,0.0), yaw=0.0)
    assassin = Assassin(pos=(6.0,0.0,-6.0), yaw=180.0)

    time_left = ROUND_TIME
    keys_collected = 0
    game_over = False
    win = False

    anim_accum = 0.0
    anim_dt = 1.0 / ANIM_FPS

    running = True
    while running:
        dt = clock.tick(RENDER_FPS) / 1000.0
        for event in pygame.event.get():
            if event.type == QUIT: running = False
            elif event.type == KEYDOWN and event.key == K_ESCAPE: running = False

        keystate = pygame.key.get_pressed()
        forward = (1 if keystate[K_w] else 0) + (-1 if keystate[K_s] else 0)
        turn = (-1 if keystate[K_a] else 0) + (1 if keystate[K_d] else 0)
        run_key = keystate[K_LSHIFT]

        if not game_over:
            player.move_update(dt, forward, turn, run_key)

        anim_accum += dt
        while anim_accum >= anim_dt:
            player.anim_update(anim_dt)
            assassin.anim_update(anim_dt)
            for k in keys: k.update(anim_dt)
            anim_accum -= anim_dt

        if not game_over:
            for k in keys:
                if not k.collected and dist_xz(player.pos, k.pos) <= KEY_PICKUP_RADIUS:
                    k.collected = True
                    keys_collected += 1

        if not game_over:
            assassin.ai_update(dt, tuple(player.pos), run_key)
            if dist_xz(player.pos, assassin.pos) <= (PLAYER_RADIUS + ASSASSIN_RADIUS) or \
               dist_xz(player.pos, assassin.pos) <= ASSASSIN_HIT_RANGE:
                game_over = True; win = False

        if not game_over:
            time_left -= dt
            if time_left <= 0.0:
                game_over = True; win = True

        glClear(GL_COLOR_BUFFER_BIT | GL_DEPTH_BUFFER_BIT)
        apply_camera(tuple(player.pos), player.yaw)
        draw_ground()
        for t in trees: t.draw()
        for k in keys:
            if not k.collected: k.draw()
        player.draw(with_knife=False)
        assassin.draw()

        backend = assassin.brain.backend_name()
        draw_hud(screen, font, time_left, keys_collected, len(keys),
                 "GAME OVER: GANASTE" if game_over and win else
                 "GAME OVER: PERDISTE" if game_over and not win else player.state,
                 backend)

        pygame.display.flip()

    pygame.quit()
    sys.exit(0)

if __name__ == "__main__":
    main()