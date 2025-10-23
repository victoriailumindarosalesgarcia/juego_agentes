import math
import sys
import pygame
from pygame.locals import *
from OpenGL.GL import *
from OpenGL.GLU import *

WIN_W, WIN_H = 1920, 1080
FOV = 60.0

def clamp(x, a, b):
    return max(a, min(b, x))

def length2(x, z):
    return math.sqrt(x*x + z*z)

def draw_box(w=1.0, h=1.0, d=1.0):
    hw, hh, hd = w/2.0, h/2.0, d/2.0
    glBegin(GL_QUADS)
    # +X
    glNormal3f(1,0,0)
    glVertex3f(hw,-hh,-hd); glVertex3f(hw,-hh, hd); glVertex3f(hw, hh, hd); glVertex3f(hw, hh,-hd)
    # -X
    glNormal3f(-1,0,0)
    glVertex3f(-hw,-hh, hd); glVertex3f(-hw,-hh,-hd); glVertex3f(-hw, hh,-hd); glVertex3f(-hw, hh, hd)
    # +Y
    glNormal3f(0,1,0)
    glVertex3f(-hw, hh,-hd); glVertex3f(hw, hh,-hd); glVertex3f(hw, hh, hd); glVertex3f(-hw, hh, hd)
    # -Y
    glNormal3f(0,-1,0)
    glVertex3f(-hw,-hh, hd); glVertex3f(hw,-hh, hd); glVertex3f(hw,-hh,-hd); glVertex3f(-hw,-hh,-hd)
    # +Z
    glNormal3f(0,0,1)
    glVertex3f(-hw,-hh, hd); glVertex3f(-hw, hh, hd); glVertex3f(hw, hh, hd); glVertex3f(hw,-hh, hd)
    # -Z
    glNormal3f(0,0,-1)
    glVertex3f(hw,-hh,-hd); glVertex3f(hw, hh,-hd); glVertex3f(-hw, hh,-hd); glVertex3f(-hw,-hh,-hd)
    glEnd()

# --------- Suelo ----------
def draw_ground():
    size = 50.0
    glDisable(GL_TEXTURE_2D)
    glColor3f(0.65, 0.72, 0.65)
    glBegin(GL_QUADS)
    glNormal3f(0,1,0)
    glVertex3f(-size, 0, -size)
    glVertex3f( size, 0, -size)
    glVertex3f( size, 0,  size)
    glVertex3f(-size, 0,  size)
    glEnd()

    glDisable(GL_LIGHTING)
    glColor3f(0.55, 0.60, 0.55)
    glBegin(GL_LINES)
    step = 1.0
    for i in range(-50, 51):
        glVertex3f(i*step, 0.001, -50)
        glVertex3f(i*step, 0.001,  50)
        glVertex3f(-50,     0.001, i*step)
        glVertex3f( 50,     0.001, i*step)
    glEnd()
    glEnable(GL_LIGHTING)

# --------- Stickman procedural ----------
class Stickman:
    """
    Stickman jerárquico con animación de caminar (Walk) o reposo (Idle).
    Altura total ~1.8 unidades. Segmentos aproximados con cajas delgadas.
    """
    def __init__(self, height=1.8, color=(0.85, 0.85, 0.85)):
        self.h = height
        self.color = color
        self.leg_len   = self.h * 0.50
        self.torso_len = self.h * 0.50
        self.head_size = self.h * 0.18
        self.arm_len   = self.h * 0.42

        self.thickness = self.h * 0.06
        self.pos = [0.0, 0.0, 0.0]
        self.yaw = 0.0
        self.state = "Idle"

        # Animación:
        self.step_phase = 0.0
        self.anim_rate = 2.2
        self.speed = 0.0
        self.target_yaw = 0.0

    def update(self, dt, input_dir):
        sx, fz = input_dir
        mag = length2(sx, fz)

        # Movimiento en plano XZ:
        max_speed = 2.0  # u/s
        accel = 6.0
        decel = 8.0

        if mag > 0.0:
            # Dirección deseada en mundo (relativa a cámara simple frontal)
            dx, dz = sx, -fz  # mapear W (adelante) a -Z
            dlen = length2(dx, dz)
            dx /= (dlen if dlen>0 else 1.0)
            dz /= (dlen if dlen>0 else 1.0)

            # Orientación lisa hacia el movimiento
            self.target_yaw = math.degrees(math.atan2(dx, dz))  # yaw 0 mira -Z
            # LERP de yaw
            dyaw = (self.target_yaw - self.yaw + 540.0) % 360.0 - 180.0
            self.yaw += clamp(dyaw, -180*dt, 180*dt)

            # Acelerar
            self.speed += accel * dt
            self.speed = clamp(self.speed, 0.0, max_speed)

            # Avanzar
            rad = math.radians(self.yaw)
            vx = math.sin(rad) * self.speed
            vz = math.cos(rad) * self.speed
            self.pos[0] += vx * dt
            self.pos[2] += vz * dt

            # Estado/animación
            self.state = "Walk"
            # La frecuencia de paso escala con velocidad (mínimo ~1.2Hz)
            step_hz = 1.2 + 0.5*(self.speed/max_speed)*2.0
            self.step_phase += (2*math.pi*step_hz) * dt
        else:
            # Sin input: frenar
            self.speed -= decel * dt
            self.speed = clamp(self.speed, 0.0, max(0.0, self.speed))
            if self.speed < 0.05:
                self.speed = 0.0
                self.state = "Idle"
            else:
                # deslizamiento ligero mantiene Walk corto
                self.state = "Walk"
                step_hz = 1.2 + 0.5*(self.speed/2.0)*2.0
                self.step_phase += (2*math.pi*step_hz) * dt

    def draw(self):
        glPushMatrix()
        glTranslatef(self.pos[0], 0.0, self.pos[2])
        glRotatef(self.yaw, 0,1,0)

        glColor3f(*self.color)

        # Ligerísimo "bob" vertical al caminar
        bob = 0.0
        if self.state == "Walk":
            bob = 0.02 * math.sin(2.0*self.step_phase)

        glTranslatef(0.0, bob, 0.0)

        # ---------- Pelvis (origen de piernas) ----------
        # Pequeño "tilt" de torso al caminar
        torso_tilt = 3.0 * math.sin(self.step_phase) if self.state == "Walk" else 0.0

        # ---------- Piernas ----------
        # Hips swing (±30°) y rodilla (0..25°)
        if self.state == "Walk":
            hip_angle_L = 30.0 * math.sin(self.step_phase)
            hip_angle_R = -30.0 * math.sin(self.step_phase)
            knee_L = 25.0 * max(0.0, -math.sin(self.step_phase))
            knee_R = 25.0 * max(0.0,  math.sin(self.step_phase))
            arm_swing_L = -25.0 * math.sin(self.step_phase)
            arm_swing_R =  25.0 * math.sin(self.step_phase)
        else:
            hip_angle_L = hip_angle_R = 0.0
            knee_L = knee_R = 0.0
            arm_swing_L = arm_swing_R = 0.0

        # Alturas referencia
        pelvis_y = self.leg_len
        shoulder_y = pelvis_y + self.torso_len

        # Pierna izquierda (X negativa)
        self._draw_leg(x=-self.thickness*0.6, hip_y=pelvis_y, upper_len=self.leg_len*0.55,
                       lower_len=self.leg_len*0.45, hip_ang=hip_angle_L, knee_ang=knee_L)

        # Pierna derecha (X positiva)
        self._draw_leg(x= self.thickness*0.6, hip_y=pelvis_y, upper_len=self.leg_len*0.55,
                       lower_len=self.leg_len*0.45, hip_ang=hip_angle_R, knee_ang=knee_R)

        # ---------- Torso ----------
        glPushMatrix()
        glTranslatef(0.0, pelvis_y + self.torso_len*0.5, 0.0)
        glRotatef(torso_tilt, 0,0,1)  # leve inclinación lateral
        draw_box(w=self.thickness*1.2, h=self.torso_len, d=self.thickness*0.8)
        glPopMatrix()

        # ---------- Hombros (para brazos) ----------
        # Brazos (swing opuesto a piernas)
        self._draw_arm(x=-self.thickness*0.9, shoulder_y=shoulder_y,
                       upper_len=self.arm_len*0.55, lower_len=self.arm_len*0.45,
                       shoulder_ang=arm_swing_L, elbow_ang=10.0*max(0.0, math.sin(self.step_phase)))

        self._draw_arm(x= self.thickness*0.9, shoulder_y=shoulder_y,
                       upper_len=self.arm_len*0.55, lower_len=self.arm_len*0.45,
                       shoulder_ang=arm_swing_R, elbow_ang=10.0*max(0.0,-math.sin(self.step_phase)))

        # ---------- Cabeza ----------
        glPushMatrix()
        glTranslatef(0.0, shoulder_y + self.head_size*0.9, 0.0)
        draw_box(w=self.head_size*0.8, h=self.head_size, d=self.head_size*0.8)
        glPopMatrix()

        glPopMatrix()

    def _draw_leg(self, x, hip_y, upper_len, lower_len, hip_ang=0.0, knee_ang=0.0):
        # Muslo
        glPushMatrix()
        glTranslatef(x, hip_y, 0.0)
        glRotatef(hip_ang, 1,0,0)
        # Muslo: caja vertical
        glTranslatef(0.0, -upper_len*0.5, 0.0)
        draw_box(w=self.thickness*0.6, h=upper_len, d=self.thickness*0.6)

        # Rodilla (al final del muslo)
        glTranslatef(0.0, -upper_len*0.5, 0.0)
        glRotatef(-knee_ang, 1,0,0)
        # Pantorrilla
        glTranslatef(0.0, -lower_len*0.5, 0.0)
        draw_box(w=self.thickness*0.55, h=lower_len, d=self.thickness*0.55)

        # Pie
        glTranslatef(0.0, -lower_len*0.5, self.thickness*0.25)
        draw_box(w=self.thickness*0.75, h=self.thickness*0.25, d=self.thickness*1.4)

        glPopMatrix()

    def _draw_arm(self, x, shoulder_y, upper_len, lower_len, shoulder_ang=0.0, elbow_ang=0.0):
        glPushMatrix()
        glTranslatef(x, shoulder_y, 0.0)
        glRotatef(shoulder_ang, 1,0,0)
        # Brazo superior
        glTranslatef(0.0, -upper_len*0.5, 0.0)
        draw_box(w=self.thickness*0.5, h=upper_len, d=self.thickness*0.5)

        # Codo
        glTranslatef(0.0, -upper_len*0.5, 0.0)
        glRotatef(-elbow_ang, 1,0,0)
        # Antebrazo
        glTranslatef(0.0, -lower_len*0.5, 0.0)
        draw_box(w=self.thickness*0.45, h=lower_len, d=self.thickness*0.45)

        # Mano simple
        glTranslatef(0.0, -lower_len*0.5 - self.thickness*0.15, 0.0)
        draw_box(w=self.thickness*0.45, h=self.thickness*0.3, d=self.thickness*0.45)

        glPopMatrix()

# --------- OpenGL init ----------
def init_gl():
    glViewport(0,0,WIN_W,WIN_H)
    glMatrixMode(GL_PROJECTION)
    glLoadIdentity()
    gluPerspective(FOV, WIN_W/float(WIN_H), 0.1, 200.0)
    glMatrixMode(GL_MODELVIEW)

    glEnable(GL_DEPTH_TEST)

    # Luz básica
    glEnable(GL_LIGHTING)
    glEnable(GL_LIGHT0)
    # Posición direccional (w=0)
    glLightfv(GL_LIGHT0, GL_POSITION, (0.5, 1.0, 0.3, 0.0))
    glLightfv(GL_LIGHT0, GL_DIFFUSE,  (1.0, 1.0, 1.0, 1.0))
    glLightfv(GL_LIGHT0, GL_SPECULAR, (0.3, 0.3, 0.3, 1.0))

    glEnable(GL_COLOR_MATERIAL)
    glColorMaterial(GL_FRONT_AND_BACK, GL_AMBIENT_AND_DIFFUSE)

    glClearColor(0.62, 0.70, 0.80, 1.0)  # cielo tenue

def main():
    pygame.init()
    pygame.display.set_mode((WIN_W, WIN_H), DOUBLEBUF | OPENGL)
    pygame.display.set_caption("Demo Actividad 1 — Stickman Walk (PyOpenGL + Pygame)")
    clock = pygame.time.Clock()

    init_gl()
    stick = Stickman(height=1.8, color=(0.85, 0.85, 0.85))

    running = True
    while running:
        dt = clock.tick(60)/1000.0  # render a 60 FPS
        for e in pygame.event.get():
            if e.type == QUIT:
                running = False
            elif e.type == KEYDOWN and e.key == K_ESCAPE:
                running = False

        keys = pygame.key.get_pressed()
        fwd = 1.0 if keys[K_w] else 0.0
        back = 1.0 if keys[K_s] else 0.0
        left = 1.0 if keys[K_a] else 0.0
        right = 1.0 if keys[K_d] else 0.0
        input_dir = (right - left, fwd - back)

        # Actualiza personaje (incluye FSM y animación)
        stick.update(dt, input_dir)

        # Cámara simple (mira hacia el personaje desde atrás)
        glClear(GL_COLOR_BUFFER_BIT | GL_DEPTH_BUFFER_BIT)
        glLoadIdentity()
        eye_x = stick.pos[0] + 0.0
        eye_y = 1.6
        eye_z = stick.pos[2] + 6.0
        gluLookAt(eye_x, eye_y, eye_z,  stick.pos[0], 1.0, stick.pos[2],  0,1,0)

        draw_ground()
        stick.draw()

        pygame.display.set_caption(f"Demo — State:{stick.state}  FPS:{clock.get_fps():.1f}")
        pygame.display.flip()

    pygame.quit()
    sys.exit(0)

if __name__ == "__main__":
    main()
