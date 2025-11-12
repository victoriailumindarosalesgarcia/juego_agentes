# render_utils.py
import math
import random
import pygame
from OpenGL.GL import *
from OpenGL.GLU import *

# ---- GLU quadric cache ----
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

def draw_key(radius=0.25, thickness=0.07):
    """Llave simple (fallback) por si no hay OBJ de llave."""
    glColor3f(1.0, 0.85, 0.2)
    glPushMatrix(); glRotatef(90, 1, 0, 0)
    gluDisk(quadric(), radius - thickness, radius + thickness, 24, 1)
    glPopMatrix()
    glPushMatrix(); glScalef(0.6, 0.12, 0.12); glut_box(); glPopMatrix()


# ---------------- Sky / overlays ----------------
def _push_ortho():
    vp = glGetIntegerv(GL_VIEWPORT)
    glMatrixMode(GL_PROJECTION); glPushMatrix(); glLoadIdentity()
    glOrtho(0, vp[2], vp[3], 0, -1, 1)
    glMatrixMode(GL_MODELVIEW); glPushMatrix(); glLoadIdentity()
    glDisable(GL_DEPTH_TEST)
    return vp

def _pop_ortho():
    glEnable(GL_DEPTH_TEST)
    glMatrixMode(GL_MODELVIEW); glPopMatrix()
    glMatrixMode(GL_PROJECTION); glPopMatrix()

def draw_sky_overlay(top=(0.03,0.05,0.10), bottom=(0.00,0.01,0.02)):
    fog_on   = glIsEnabled(GL_FOG)
    light_on = glIsEnabled(GL_LIGHTING)
    blend_on = glIsEnabled(GL_BLEND)
    if fog_on: glDisable(GL_FOG)
    if light_on: glDisable(GL_LIGHTING)
    if not blend_on: glEnable(GL_BLEND)
    glBlendFunc(GL_SRC_ALPHA, GL_ONE_MINUS_SRC_ALPHA)

    vp = _push_ortho(); w, h = vp[2], vp[3]
    glBegin(GL_QUADS)
    glColor4f(top[0],   top[1],   top[2],   1.0); glVertex2f(0,0); glVertex2f(w,0)
    glColor4f(bottom[0],bottom[1],bottom[2],1.0); glVertex2f(w,h); glVertex2f(0,h)
    glEnd()
    _pop_ortho()

    if not blend_on: glDisable(GL_BLEND)
    if light_on: glEnable(GL_LIGHTING)
    if fog_on: glEnable(GL_FOG)

def draw_vignette(intensity=0.18):
    blend_on = glIsEnabled(GL_BLEND)
    light_on = glIsEnabled(GL_LIGHTING)
    if light_on: glDisable(GL_LIGHTING)
    if not blend_on: glEnable(GL_BLEND)
    glBlendFunc(GL_SRC_ALPHA, GL_ONE_MINUS_SRC_ALPHA)

    vp = _push_ortho(); w, h = vp[2], vp[3]
    cx, cy = w*0.5, h*0.5
    r = max(w, h)
    glBegin(GL_TRIANGLE_FAN)
    glColor4f(0,0,0,0.0); glVertex2f(cx, cy)
    for i in range(0, 361, 30):
        a = math.radians(i)
        x = cx + math.cos(a)*r
        y = cy + math.sin(a)*r
        glColor4f(0,0,0,intensity)
        glVertex2f(x,y)
    glEnd()
    _pop_ortho()

    if not blend_on: glDisable(GL_BLEND)
    if light_on: glEnable(GL_LIGHTING)

def draw_blob_shadow(x, z, radius=0.70, alpha=0.45):
    light_on = glIsEnabled(GL_LIGHTING)
    blend_on = glIsEnabled(GL_BLEND)
    if light_on: glDisable(GL_LIGHTING)
    if not blend_on: glEnable(GL_BLEND)
    glBlendFunc(GL_SRC_ALPHA, GL_ONE_MINUS_SRC_ALPHA)

    glPushMatrix()
    glTranslatef(x, 0.01, z)
    glRotatef(-90, 1, 0, 0)
    glBegin(GL_TRIANGLE_FAN)
    glColor4f(0,0,0,alpha); glVertex2f(0,0)
    steps = 48
    for i in range(steps+1):
        a = (i/steps) * 2*math.pi
        glColor4f(0,0,0,0.0)
        glVertex2f(math.cos(a)*radius, math.sin(a)*radius)
    glEnd()
    glPopMatrix()

    if not blend_on: glDisable(GL_BLEND)
    if light_on: glEnable(GL_LIGHTING)

def draw_key_halo(x, z, outer=0.85, color=(1.0,0.85,0.25)):
    light_on = glIsEnabled(GL_LIGHTING)
    if light_on: glDisable(GL_LIGHTING)
    glEnable(GL_BLEND); glBlendFunc(GL_ONE, GL_ONE)  # aditivo

    glPushMatrix()
    glTranslatef(x, 0.06, z)
    glRotatef(-90, 1, 0, 0)
    glBegin(GL_TRIANGLE_FAN)
    glColor4f(*color, 0.28); glVertex2f(0,0)
    steps = 48
    for i in range(steps+1):
        a = (i/steps) * 2*math.pi
        glColor4f(*color, 0.0)
        glVertex2f(math.cos(a)*outer, math.sin(a)*outer)
    glEnd()
    glPopMatrix()

    glDisable(GL_BLEND)
    if light_on: glEnable(GL_LIGHTING)

# ---------------- Grass (procedural texture) ----------------
def _hash01(x, y, seed=0):
    # hash determinista [0,1)
    return (math.sin((x*127.1 + y*311.7 + seed*17.13)) * 43758.5453) % 1.0

def _octave(x, y, cell, seed):
    # ruido por celdas (bloques suaves)
    return _hash01(int(x//cell), int(y//cell), seed)

def create_procedural_grass(tile=128):
    """Genera textura RGBA procedural de pasto y la sube a OpenGL. Devuelve tex_id."""
    surf = pygame.Surface((tile, tile), flags=pygame.SRCALPHA, depth=32)
    lock = pygame.PixelArray(surf)
    base = (0.06, 0.25, 0.08)
    seed = 1337
    for y in range(tile):
        for x in range(tile):
            n = 0.0
            n += _octave(x, y, 4,  seed+0)*0.55
            n += _octave(x, y, 8,  seed+1)*0.30
            n += _octave(x, y, 16, seed+2)*0.15
            factor = 0.85 + 0.30 * n  # 0.85..1.15
            r = max(0, min(255, int(base[0]*255*factor)))
            g = max(0, min(255, int(base[1]*255*factor)))
            b = max(0, min(255, int(base[2]*255*factor)))
            lock[x,y] = (r<<16)|(g<<8)|(b)
    del lock
    data = pygame.image.tostring(surf, "RGBA", True)
    w, h = surf.get_size()
    tex_id = glGenTextures(1)
    glBindTexture(GL_TEXTURE_2D, tex_id)
    glPixelStorei(GL_UNPACK_ALIGNMENT, 1)
    glTexParameteri(GL_TEXTURE_2D, GL_TEXTURE_MIN_FILTER, GL_LINEAR_MIPMAP_LINEAR)
    glTexParameteri(GL_TEXTURE_2D, GL_TEXTURE_MAG_FILTER, GL_LINEAR)
    glTexParameteri(GL_TEXTURE_2D, GL_TEXTURE_WRAP_S, GL_REPEAT)
    glTexParameteri(GL_TEXTURE_2D, GL_TEXTURE_WRAP_T, GL_REPEAT)
    glTexImage2D(GL_TEXTURE_2D, 0, GL_RGBA, w, h, 0, GL_RGBA, GL_UNSIGNED_BYTE, data)
    gluBuild2DMipmaps(GL_TEXTURE_2D, GL_RGBA, w, h, GL_RGBA, GL_UNSIGNED_BYTE, data)
    glBindTexture(GL_TEXTURE_2D, 0)
    return tex_id

def draw_textured_ground(world_half: float, tex_id: int, repeat=64):
    """Plano con textura procedural tileada. Se dibuja sin FOG/Lighting para mantener color."""
    fog_on   = glIsEnabled(GL_FOG)
    cull_on  = glIsEnabled(GL_CULL_FACE)
    light_on = glIsEnabled(GL_LIGHTING)

    if fog_on:   glDisable(GL_FOG)
    if cull_on:  glDisable(GL_CULL_FACE)
    if light_on: glDisable(GL_LIGHTING)

    glEnable(GL_TEXTURE_2D)
    glBindTexture(GL_TEXTURE_2D, tex_id)
    glTexEnvf(GL_TEXTURE_ENV, GL_TEXTURE_ENV_MODE, GL_MODULATE)
    glColor3f(1,1,1)

    s = world_half
    glBegin(GL_QUADS)
    glNormal3f(0,1,0)
    glTexCoord2f(0,0);           glVertex3f(-s,0,-s)
    glTexCoord2f(repeat,0);      glVertex3f( s,0,-s)
    glTexCoord2f(repeat,repeat); glVertex3f( s,0, s)
    glTexCoord2f(0,repeat);      glVertex3f(-s,0, s)
    glEnd()

    glBindTexture(GL_TEXTURE_2D, 0)
    glDisable(GL_TEXTURE_2D)

    if light_on: glEnable(GL_LIGHTING)
    if cull_on:  glEnable(GL_CULL_FACE)
    if fog_on:   glEnable(GL_FOG)

# ---------------- Árbol y setup GL ----------------
def draw_tree(trunk=(0.25,0.18,0.12), canopy=(0.06,0.25,0.08), scale=1.0, sway_deg=0.0):
    # Tronco
    glPushMatrix()
    glColor3f(*trunk); glRotatef(-90,1,0,0)
    gluCylinder(quadric(), 0.15*scale, 0.13*scale, 3.0*scale, 10, 1)
    glPopMatrix()
    # Copa con sway
    glPushMatrix()
    glTranslatef(0,3.0*scale,0)
    if abs(sway_deg) > 1e-6:
        glRotatef(sway_deg, 0, 0, 1)  # leve mecido
    glColor3f(*canopy); glRotatef(-90,1,0,0)
    gluCylinder(quadric(), 1.0*scale, 0.0, 2.0*scale, 10, 1)
    glPopMatrix()

def setup_gl():
    glEnable(GL_DEPTH_TEST)
    glEnable(GL_CULL_FACE); glCullFace(GL_BACK)
    glEnable(GL_DITHER)
    glEnable(GL_MULTISAMPLE)

    # Luces: key + fill + (linterna en GL_LIGHT2, se activa dinámicamente)
    glEnable(GL_LIGHTING); glEnable(GL_LIGHT0); glEnable(GL_LIGHT1)

    # Key (cálida)
    glLightfv(GL_LIGHT0, GL_POSITION, ( 0.8, 1.2, 0.6, 0.0))
    glLightfv(GL_LIGHT0, GL_DIFFUSE,  ( 0.80, 0.78, 0.70, 1.0))
    glLightfv(GL_LIGHT0, GL_SPECULAR, ( 0.30, 0.28, 0.25, 1.0))

    # Fill luna (azul)
    glLightfv(GL_LIGHT1, GL_POSITION, (-0.3, 1.0,-0.6, 0.0))
    glLightfv(GL_LIGHT1, GL_DIFFUSE,  ( 0.25, 0.30, 0.45, 1.0))
    glLightfv(GL_LIGHT1, GL_SPECULAR, ( 0.15, 0.20, 0.25, 1.0))

    glDisable(GL_LIGHT2)  # Linterna OFF por defecto

    # Material/ambient
    glLightModelfv(GL_LIGHT_MODEL_AMBIENT, (0.06, 0.06, 0.07, 1.0))
    glEnable(GL_COLOR_MATERIAL); glColorMaterial(GL_FRONT_AND_BACK, GL_AMBIENT_AND_DIFFUSE)
    glMaterialfv(GL_FRONT_AND_BACK, GL_SPECULAR, (0.22, 0.22, 0.22, 1.0))
    glMaterialf(GL_FRONT_AND_BACK, GL_SHININESS, 18.0)
    glEnable(GL_NORMALIZE)

    # Niebla verde oscura (no afecta suelo, lo dibujamos sin FOG)
    glEnable(GL_FOG); glFogi(GL_FOG_MODE, GL_EXP2)
    glFogfv(GL_FOG_COLOR, (GLfloat*4)(0.06, 0.25, 0.08, 1.0))
    glFogf(GL_FOG_DENSITY, 0.012)

    glClearColor(0.02,0.03,0.04,1.0)

def setup_projection(w: int, h: int):
    glViewport(0, 0, w, h)
    glMatrixMode(GL_PROJECTION); glLoadIdentity()
    gluPerspective(60.0, w/float(h), 0.1, 200.0)
    glMatrixMode(GL_MODELVIEW)

def apply_camera(target_pos, target_yaw, cam_dist=8.0, cam_height=2.2):
    tx, _, tz = target_pos
    r = math.radians(target_yaw + 180.0)
    back_x, back_z = math.sin(r), math.cos(r)
    cam_x = tx + back_x * cam_dist
    cam_z = tz + back_z * cam_dist
    cam_y = cam_height + 2.0
    glMatrixMode(GL_MODELVIEW); glLoadIdentity()
    gluLookAt(cam_x, cam_y, cam_z, tx, 1.2, tz, 0, 1, 0)

def draw_hud(screen, font, time_left: float, keys_collected: int, total_keys: int,
             state: str, backend: str, sprint_text: str = "", ai_state: str = ""):
    line1 = f"Tiempo: {max(0, int(time_left))}s   Llaves: {keys_collected}/{total_keys}   Estado: {state}"
    line2 = f"IA: {backend}"
    if ai_state: line2 += f" [{ai_state}]"
    if sprint_text: line2 += f"   {sprint_text}"
    surf1 = font.render(line1, True, (230,230,240))
    surf2 = font.render(line2, True, (200,210,220))
    screen.blit(surf1, (16, 12))
    screen.blit(surf2, (16, 38))

# ---------------- Linterna dinámica ----------------
def update_flashlight(player_pos, player_yaw_deg, on: bool):
    """Configura GL_LIGHT2 como spotlight anclado al jugador."""
    if on:
        glEnable(GL_LIGHT2)
        x, y, z = player_pos[0], 1.45, player_pos[2]
        yaw = math.radians(player_yaw_deg)
        dx, dz = math.sin(yaw), math.cos(yaw)
        dirv = (dx, -0.25, dz)
        glLightfv(GL_LIGHT2, GL_POSITION,  (x, y, z, 1.0))
        glLightfv(GL_LIGHT2, GL_SPOT_DIRECTION, dirv)
        glLightf (GL_LIGHT2, GL_SPOT_CUTOFF, 25.0)
        glLightf (GL_LIGHT2, GL_SPOT_EXPONENT, 10.0)
        glLightfv(GL_LIGHT2, GL_DIFFUSE,  (0.95, 0.92, 0.82, 1.0))
        glLightfv(GL_LIGHT2, GL_SPECULAR, (0.30, 0.28, 0.25, 1.0))
        glLightf (GL_LIGHT2, GL_CONSTANT_ATTENUATION, 0.9)
        glLightf (GL_LIGHT2, GL_LINEAR_ATTENUATION,   0.06)
        glLightf (GL_LIGHT2, GL_QUADRATIC_ATTENUATION,0.01)
    else:
        glDisable(GL_LIGHT2)
