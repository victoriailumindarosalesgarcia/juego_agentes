import math
import sys
import pygame
import requests
import json
from pygame.locals import *
from OpenGL.GL import *
from OpenGL.GLU import *

# ---------- Config ventana y cámara ----------
WIN_W, WIN_H = 1920, 1080
ANIM_FPS = 30.0            
RENDER_FPS = 60            

# Cámara 3ª persona 
CAM_DIST   = 8.0                    
CAM_PITCH  = math.radians(35.0)     
CAM_HEIGHT = 2.2                    
CAM_FOV    = 55.0

# ---------- Variables Globales de Conexión y Agentes IA ----------
JULIA_API_URL = "http://localhost:8000"
SIM_LOCATION = None
ASESINO_DATA = None 
LLAVES_DATA  = []

# ---------- Utilidades ----------
def clamp(x, a, b):
    return max(a, min(b, x))

def length2(x, z):
    # Calcula la magnitud 2D (horizontal)
    return math.sqrt(x*x + z*z)

# ---------- Primitivas 3D ----------

def draw_box(w=1.0, h=1.0, d=1.0):
    """ Dibuja una caja 3D simple con normales. """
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

def draw_key(w=0.1, h=0.1, d=0.3):
    """ Dibuja una llave simple (cilindro y cabeza). """
    glPushMatrix()
    
    # Material y color dorado/amarillo
    glColor3f(1.0, 0.85, 0.0) 
    
    # Traslación/Rotación para un mejor efecto de llave
    glRotatef(90, 0, 1, 0)
    glTranslatef(0.0, 0.0, -d/2)

    # Dientes (palo) de la llave
    draw_box(w*0.5, h, d) 
    
    # Cabeza (mango) de la llave
    glTranslatef(0.0, 0.0, d + h*1.5)
    draw_box(w*2, h, w*2) 

    glPopMatrix()
    
def draw_ground():
    """ Dibuja el plano del suelo y una cuadrícula. """
    size = 50.0
    # Suelo
    glDisable(GL_TEXTURE_2D)
    glColor3f(0.65, 0.72, 0.65)
    glBegin(GL_QUADS)
    glNormal3f(0,1,0)
    glVertex3f(-size, 0, -size)
    glVertex3f( size, 0, -size)
    glVertex3f( size, 0,  size)
    glVertex3f(-size, 0,  size)
    glEnd()
    
    # Líneas de grid
    glDisable(GL_LIGHTING)
    glLineWidth(1.0)
    glColor3f(0.55, 0.60, 0.55)
    glBegin(GL_LINES)
    step = 1.0
    for i in range(-50, 51):
        glVertex3f(i*step, 0.001, -50); glVertex3f(i*step, 0.001,  50)
        glVertex3f(-50,     0.001, i*step); glVertex3f( 50,     0.001, i*step)
    glEnd()
    glEnable(GL_LIGHTING)

# ---------- Clases de Agentes ----------

class Stickman:
    """ Agente controlado por el usuario (Humano 1). FSM: Idle -> Walk -> Turning. """
    def __init__(self, height=1.8, color=(0.85, 0.85, 0.85)):
        self.h = height
        self.color = color

        # Proporciones
        self.leg_len   = self.h * 0.50
        self.torso_len = self.h * 0.50
        self.head_size = self.h * 0.18
        self.arm_len   = self.h * 0.42
        self.thickness = self.h * 0.06

        # Estado Cinemático
        self.pos = [0.0, 0.0, 0.0]   # X,Y,Z
        self.yaw = 0.0               # grados (orientación actual)
        self.target_yaw = 0.0        # grados (orientación deseada)
        self.state = "Idle"

        # Movimiento
        self.speed = 0.0             # u/s (velocidad actual)
        self.max_speed = 2.0
        self.accel = 6.0             # Aceleración (unidad/s^2)
        self.decel = 8.0             # Desaceleración (unidad/s^2)

        # Animación
        self.step_phase = 0.0        # Fase del ciclo de pasos (en radianes)

    def move_update(self, dt, input_dir):
        """ Actualiza la cinemática del agente (posición y ángulo) con aceleración/giro suave. """
        sx, fz = input_dir
        mag = length2(sx, fz)

        # Determinar si el agente está recibiendo input de movimiento
        if mag > 0.0:
            dx, dz = sx, -fz 
            dlen = length2(dx, dz) or 1.0
            dx, dz = dx/dlen, dz/dlen

            # 1. Suavizar Orientación (Giro)
            self.target_yaw = math.degrees(math.atan2(dx, dz))
            dyaw = (self.target_yaw - self.yaw + 540.0) % 360.0 - 180.0
            self.yaw += clamp(dyaw, -360.0 * dt, 360.0 * dt) # Velocidad de giro más alta

            # 2. Acelerar
            self.speed += self.accel * dt
            self.speed = clamp(self.speed, 0.0, self.max_speed)

            # 3. Mover Posición (Trigonometría usando el yaw)
            rad = math.radians(self.yaw)
            vx = math.sin(rad) * self.speed
            vz = math.cos(rad) * self.speed
            self.pos[0] += vx * dt
            self.pos[2] += vz * dt

            self.state = "Walk"
        else:
            # 4. Frenado (Desaceleración)
            self.speed -= self.decel * dt
            if self.speed <= 0.05:
                self.speed = 0.0
                self.state = "Idle"
            else:
                self.state = "Walk" 

    def anim_update(self, anim_dt):
        """ Actualiza la fase de la animación (movimiento de brazos y piernas). """
        if self.state == "Walk":
            step_hz = 1.2 + 0.5*(self.speed/self.max_speed)*2.0
            self.step_phase += (2*math.pi*step_hz) * anim_dt

    def draw(self):
        """ Dibuja el Stickman con animación jerárquica. """
        glPushMatrix()
        glTranslatef(self.pos[0], 0.0, self.pos[2])
        glRotatef(self.yaw, 0,1,0)
        glColor3f(*self.color)

        # Bob vertical suave
        bob = 0.02 * math.sin(2.0*self.step_phase) if self.state == "Walk" else 0.0
        glTranslatef(0.0, bob, 0.0)

        # Parámetros de pose (Kinematics)
        if self.state == "Walk":
            hip_L = 30.0 * math.sin(self.step_phase)
            hip_R = -30.0 * math.sin(self.step_phase)
            knee_L = 25.0 * max(0.0, -math.sin(self.step_phase))
            knee_R = 25.0 * max(0.0,  math.sin(self.step_phase))
            arm_L = -25.0 * math.sin(self.step_phase)
            arm_R =  25.0 * math.sin(self.step_phase)
            torso_tilt = 3.0 * math.sin(self.step_phase)
        else:
            hip_L = hip_R = knee_L = knee_R = arm_L = arm_R = torso_tilt = 0.0

        pelvis_y = self.leg_len
        shoulder_y = pelvis_y + self.torso_len

        # Piernas (left/right)
        self._draw_leg(x=-self.thickness*0.6, hip_y=pelvis_y, upper_len=self.leg_len*0.55, lower_len=self.leg_len*0.45, hip_ang=hip_L, knee_ang=knee_L)
        self._draw_leg(x= self.thickness*0.6, hip_y=pelvis_y, upper_len=self.leg_len*0.55, lower_len=self.leg_len*0.45, hip_ang=hip_R, knee_ang=knee_R)

        # Torso
        glPushMatrix()
        glTranslatef(0.0, pelvis_y + self.torso_len*0.5, 0.0)
        glRotatef(torso_tilt, 0,0,1)
        draw_box(w=self.thickness*1.2, h=self.torso_len, d=self.thickness*0.8)
        glPopMatrix()

        # Brazos (with rotation for the chase scene)
        self._draw_arm(x=-self.thickness*0.9, shoulder_y=shoulder_y, upper_len=self.arm_len*0.55, lower_len=self.arm_len*0.45, shoulder_ang=arm_L, elbow_ang=10.0*max(0.0, math.sin(self.step_phase)))
        self._draw_arm(x= self.thickness*0.9, shoulder_y=shoulder_y, upper_len=self.arm_len*0.55, lower_len=self.arm_len*0.45, shoulder_ang=arm_R, elbow_ang=10.0*max(0.0, -math.sin(self.step_phase)))

        # Cabeza
        glPushMatrix()
        glTranslatef(0.0, shoulder_y + self.head_size*0.9, 0.0)
        draw_box(w=self.head_size*0.8, h=self.head_size, d=self.head_size*0.8)
        glPopMatrix()

        glPopMatrix()

    def _draw_leg(self, x, hip_y, upper_len, lower_len, hip_ang=0.0, knee_ang=0.0):
        # Lógica de dibujo de pierna (se mantiene)
        glPushMatrix()
        glTranslatef(x, hip_y, 0.0)
        glRotatef(hip_ang, 1,0,0)
        glTranslatef(0.0, -upper_len*0.5, 0.0)
        draw_box(w=self.thickness*0.6, h=upper_len, d=self.thickness*0.6)
        glTranslatef(0.0, -upper_len*0.5, 0.0)
        glRotatef(-knee_ang, 1,0,0)
        glTranslatef(0.0, -lower_len*0.5, 0.0)
        draw_box(w=self.thickness*0.55, h=lower_len, d=self.thickness*0.55)
        glTranslatef(0.0, -lower_len*0.5, self.thickness*0.25)
        draw_box(w=self.thickness*0.75, h=self.thickness*0.25, d=self.thickness*1.4)
        glPopMatrix()

    def _draw_arm(self, x, shoulder_y, upper_len, lower_len, shoulder_ang=0.0, elbow_ang=0.0):
        # Lógica de dibujo de brazo (se mantiene)
        glPushMatrix()
        glTranslatef(x, shoulder_y, 0.0)
        glRotatef(shoulder_ang, 1,0,0)
        glTranslatef(0.0, -upper_len*0.5, 0.0)
        draw_box(w=self.thickness*0.5, h=upper_len, d=self.thickness*0.5)
        glTranslatef(0.0, -upper_len*0.5, 0.0)
        glRotatef(-elbow_ang, 1,0,0)
        glTranslatef(0.0, -lower_len*0.5, 0.0)
        draw_box(w=self.thickness*0.45, h=lower_len, d=self.thickness*0.45)
        glTranslatef(0.0, -lower_len*0.5 - self.thickness*0.15, 0.0)
        draw_box(w=self.thickness*0.45, h=self.thickness*0.3, d=self.thickness*0.45)
        glPopMatrix()


class Asesino:
    """ Agente controlado por IA (Julia). Se actualiza por red. """
    def __init__(self, initial_data=None):
        self.pos = [0.0, 0.0, 0.0]
        self.velocidad = 0.0
        if initial_data:
            self.update_from_json(initial_data)

    def update_from_json(self, data):
        """ Actualiza la posición del Asesino con los datos recibidos del servidor de Julia. """
        if data:
            self.pos = data["pos"]
            self.velocidad = data["velocidad"]
            
    def draw(self):
        """ Dibuja el modelo del Asesino (una figura roja simple). """
        glPushMatrix()
        # Posición y rotación (ajusta el Y para que esté sobre el suelo)
        glTranslatef(self.pos[0], self.pos[1], self.pos[2]) 
        
        # Color rojo (Asesino)
        glColor3f(1.0, 0.0, 0.0) 
        
        # Dibuja un cuerpo simple (puedes reemplazar esto con un modelo más complejo)
        draw_box(w=0.7, h=2.0, d=0.7) 
        
        # Dibuja el cuchillo (Elemento pasivo vinculado)
        glPushMatrix()
        # Mueve la matriz al "hombro" o posición de la mano
        glTranslatef(0.3, 0.6, 0.0)
        glRotatef(45, 0, 0, 1) # Lo gira para simular que lo sostiene
        
        # Dibuja el cuchillo (una caja fina)
        glColor3f(0.5, 0.5, 0.5)
        draw_box(w=0.1, h=0.1, d=1.0)
        glPopMatrix()
        
        glPopMatrix()


# ---------- Funciones de Conexión HTTP (Nuevas) ----------

def initialize_simulation(initial_keys_count=5):
    """
    1. Llama a POST /simulations para iniciar el modelo en Julia.
    2. Devuelve True si la conexión fue exitosa.
    """
    global SIM_LOCATION
    global ASESINO_DATA
    global LLAVES_DATA
    
    try:
        print(f"Intentando conectar con el servidor de Julia en {JULIA_API_URL}...")
        response = requests.post(f"{JULIA_API_URL}/simulations", timeout=5, json={"num_llaves": initial_keys_count})
        response.raise_for_status() 
        data = response.json()
        
        SIM_LOCATION = data["Location"]
        
        # Buscar y actualizar los datos iniciales
        agentes = data["agentes"]
        ASESINO_DATA = agentes["asesino"]
        LLAVES_DATA = agentes["llaves"]
        
        print(f"Simulación iniciada con éxito. ID: {SIM_LOCATION}")
        return True
        
    except requests.exceptions.RequestException as e:
        print(f"ERROR: No se pudo conectar con el servidor de Julia en {JULIA_API_URL}")
        print(f"Asegúrate de que webapi.jl está corriendo. Error: {e}")
        return False


def update_simulation(jugador_pos):
    """
    1. Llama a POST /simulations/:id para avanzar 1 tick en Julia, enviando la pos. del jugador.
    2. Actualiza las variables globales con el nuevo estado del mundo.
    """
    global ASESINO_DATA
    global LLAVES_DATA
    
    if not SIM_LOCATION:
        return

    try:
        # 1. Preparar y enviar los datos del Jugador (solo X, Y, Z)
        pos_payload = {
            "jugador_pos": [float(jugador_pos[0]), float(jugador_pos[1]), float(jugador_pos[2])]
        }
        
        response = requests.post(f"{JULIA_API_URL}{SIM_LOCATION}", timeout=2, json=pos_payload)
        response.raise_for_status()
        data = response.json()
        
        # 2. Actualizar las variables globales con la respuesta de Julia
        agentes = data["agentes"]
        ASESINO_DATA = agentes["asesino"]
        LLAVES_DATA = agentes["llaves"]
        
    except requests.exceptions.RequestException:
        # Ignorar errores de conexión transitorios para no detener el loop
        pass


# ---------- Inicialización y Bucle Principal ----------

def init_gl():
    """ Configuración inicial de OpenGL. """
    glViewport(0,0,WIN_W,WIN_H)
    glMatrixMode(GL_PROJECTION)
    glLoadIdentity()
    gluPerspective(CAM_FOV, WIN_W/float(WIN_H), 0.1, 200.0)
    glMatrixMode(GL_MODELVIEW)
    glEnable(GL_DEPTH_TEST)
    glEnable(GL_LIGHTING)
    glEnable(GL_LIGHT0)
    glLightfv(GL_LIGHT0, GL_POSITION, (0.5, 1.0, 0.3, 0.0))
    glLightfv(GL_LIGHT0, GL_DIFFUSE,  (1.0, 1.0, 1.0, 1.0))
    glLightfv(GL_LIGHT0, GL_SPECULAR, (0.3, 0.3, 0.3, 1.0))
    glEnable(GL_COLOR_MATERIAL)
    glColorMaterial(GL_FRONT_AND_BACK, GL_AMBIENT_AND_DIFFUSE)
    glClearColor(0.62, 0.70, 0.80, 1.0) 

def setup_window():
    """ Configuración inicial de Pygame. """
    pygame.init()
    pygame.display.set_mode((WIN_W, WIN_H), DOUBLEBUF | OPENGL)
    pygame.display.set_caption("Juego Agentes (Cliente Python)")
    pygame.mouse.set_visible(True)

def apply_camera(stick):
    """ Coloca la cámara en tercera persona siguiendo al Stickman. """
    glClear(GL_COLOR_BUFFER_BIT | GL_DEPTH_BUFFER_BIT)
    glLoadIdentity()
    yaw_rad = math.radians(stick.yaw)
    
    # Cálculo del offset de la cámara (detrás y arriba)
    off_x = -math.sin(yaw_rad) * CAM_DIST * math.cos(CAM_PITCH)
    off_z = -math.cos(yaw_rad) * CAM_DIST * math.cos(CAM_PITCH)
    off_y = CAM_DIST * math.sin(CAM_PITCH) + CAM_HEIGHT

    eye_x, eye_y, eye_z = stick.pos[0] + off_x, 1.0 + off_y, stick.pos[2] + off_z
    target_x, target_y, target_z = stick.pos[0], 1.0, stick.pos[2]

    gluLookAt(eye_x, eye_y, eye_z,  target_x, target_y, target_z,  0,1,0)


def main():
    setup_window()
    clock = pygame.time.Clock()
    init_gl()
    
    # 1. INICIALIZACIÓN DE LA CONEXIÓN (se intenta una sola vez)
    if not initialize_simulation(initial_keys_count=5):
        print("Finalizando ejecución.")
        pygame.quit()
        sys.exit(1)
        
    # 2. INICIALIZACIÓN DE AGENTES LOCALES
    stick = Stickman(height=1.8, color=(0.85, 0.85, 0.85))
    asesino = Asesino(ASESINO_DATA) 

    anim_accum = 0.0
    anim_dt = 1.0 / ANIM_FPS

    running = True
    while running:
        dt = clock.tick(RENDER_FPS) / 1000.0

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

        # A) LÓGICA LOCAL (Jugador)
        stick.move_update(dt, input_dir)
        
        # B) COMUNICACIÓN CON JULIA (Agentes IA)
        update_simulation(stick.pos)
        
        # C) ACTUALIZACIÓN DE ESTADOS
        asesino.update_from_json(ASESINO_DATA) # Sincroniza la posición del Asesino con Julia

        # D) ANIMACIÓN LOCAL
        anim_accum += dt
        while anim_accum >= anim_dt:
            stick.anim_update(anim_dt)
            anim_accum -= anim_dt

        # E) RENDERIZADO
        apply_camera(stick)
        draw_ground()
        
        # Dibujar Llaves restantes (solo las que Julia devolvió)
        for llave in LLAVES_DATA:
            pos = llave["pos"]
            glPushMatrix()
            # Pos[1] es la coordenada Y (altura)
            glTranslatef(pos[0], pos[1], pos[2]) 
            draw_key() 
            glPopMatrix()

        # Dibujar Agentes
        stick.draw()
        asesino.draw()

        # Actualizar Título y Pantalla
        fps_text = f"FPS:{clock.get_fps():.1f}"
        keys_count = len(LLAVES_DATA) # Número de llaves restantes en Julia
        pygame.display.set_caption(f"Juego Agentes | Estado: {stick.state} | Llaves Restantes: {keys_count} | {fps_text}")
        
        pygame.display.flip()

    pygame.quit()
    sys.exit(0)

if __name__ == "__main__":
    main()