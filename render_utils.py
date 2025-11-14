# render_utils.py
import math
import random
import pygame
from OpenGL.GL import *
from OpenGL.GLU import *

from OpenGL.GL import (
    glDisable, glEnable, glBlendFunc, glBegin, glEnd, glVertex2f, glColor4f,
    GL_QUADS, GL_BLEND, GL_SRC_ALPHA, GL_ONE_MINUS_SRC_ALPHA, GL_LIGHTING
)

class ParticleSystem:
    """Partículas simples (puntos) para polvo y destellos."""
    def __init__(self):
        self.items = []  # cada item: {p:[x,y,z], v:[vx,vy,vz], life, max, size, col:(r,g,b), type:"dust"/"glow"}

    def spawn_dust(self, pos, amount=8):
        x, y, z = float(pos[0]), float(pos[1]), float(pos[2])
        for _ in range(int(amount)):
            ang = random.uniform(0.0, 2.0*math.pi)
            speed = random.uniform(0.2, 0.8)
            vx = math.cos(ang)*speed
            vz = math.sin(ang)*speed
            vy = random.uniform(0.6, 1.6)
            life = random.uniform(0.45, 0.80)
            size = random.uniform(4.0, 8.0)
            col  = (0.72, 0.62, 0.42)  # arena/tierra
            self.items.append({"p":[x, y, z], "v":[vx, vy, vz], "life":life, "max":life, "size":size, "col":col, "type":"dust"})

    def spawn_glow_burst(self, pos, amount=16):
        x, y, z = float(pos[0]), float(pos[1]), float(pos[2])
        for _ in range(int(amount)):
            ang = random.uniform(0.0, 2.0*math.pi)
            speed = random.uniform(0.3, 1.2)
            vx = math.cos(ang)*speed
            vz = math.sin(ang)*speed
            vy = random.uniform(0.8, 1.8)
            life = random.uniform(0.60, 1.20)
            size = random.uniform(3.0, 6.0)
            col  = (1.00, 0.88, 0.20)  # dorado brillante
            self.items.append({"p":[x, y, z], "v":[vx, vy, vz], "life":life, "max":life, "size":size, "col":col, "type":"glow"})

    def update(self, dt):
        if not self.items: return
        gravity = -2.8
        drag_xy = 0.96
        new_items = []
        for it in self.items:
            it["life"] -= dt
            if it["life"] <= 0.0:
                continue
            v = it["v"]; p = it["p"]
            # gravedad más suave en glow
            g_factor = 0.4 if it["type"] == "dust" else 0.2
            v[1] += gravity * g_factor * dt
            p[0] += v[0]*dt; p[1] += v[1]*dt; p[2] += v[2]*dt
            v[0] *= drag_xy; v[2] *= drag_xy; v[1] *= 0.98
            if p[1] < 0.02:
                p[1] = 0.02
                v[1] *= -0.25
                v[0] *= 0.60; v[2] *= 0.60
            new_items.append(it)
        # cap para no crecer infinito
        if len(new_items) > 2000:
            new_items = new_items[-2000:]
        self.items = new_items

    def draw(self):
        if not self.items: return
        glDisable(GL_LIGHTING)
        glEnable(GL_BLEND)
        glBlendFunc(GL_SRC_ALPHA, GL_ONE_MINUS_SRC_ALPHA)

        glPointSize(6.0)
        glBegin(GL_POINTS)
        for it in self.items:
            t = it["life"] / it["max"]
            if t <= 0.0: 
                continue
            alpha = max(0.0, min(1.0, t))
            alpha = alpha * alpha  # ease-out
            if it["type"] == "glow":
                alpha = alpha*0.9 + 0.1
            r, g, b = it["col"]
            glColor4f(r, g, b, alpha)
            x, y, z = it["p"]
            glVertex3f(x, y, z)
        glEnd()

        glDisable(GL_BLEND)
        glEnable(GL_LIGHTING)


# ===============================
#      Núcleo GL / Utilidades
# ===============================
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

# ===============================
#           Ortho 2D
# ===============================
def _push_ortho():
    vp = glGetIntegerv(GL_VIEWPORT)
    glMatrixMode(GL_PROJECTION); glPushMatrix(); glLoadIdentity()
    glOrtho(0, vp[2], vp[3], 0, -1, 1)  # (0,0) arriba-izquierda
    glMatrixMode(GL_MODELVIEW); glPushMatrix(); glLoadIdentity()
    glDisable(GL_DEPTH_TEST)
    return vp

def _pop_ortho():
    glEnable(GL_DEPTH_TEST)
    glMatrixMode(GL_MODELVIEW); glPopMatrix()
    glMatrixMode(GL_PROJECTION); glPopMatrix()

# Cache simple de estrellas para no recalcular cada frame
_STAR_CACHE = None

def draw_moon_and_stars(t: float, star_count: int = 120):
    """Dibuja estrellas (twinkle) y una luna en overlay 2D."""
    vp = _push_ortho()         # devuelve (x, y, w, h)
    W, H = vp[2], vp[3]

    global _STAR_CACHE
    if (_STAR_CACHE is None) or (len(_STAR_CACHE) != star_count):
        import random
        rnd = random.Random(12345)  # determinista
        # (x, y, brillo_base)
        _STAR_CACHE = [(rnd.uniform(0, W), rnd.uniform(0, H*0.7), rnd.uniform(0.6, 1.0))
                       for _ in range(star_count)]

    glDisable(GL_LIGHTING)
    glEnable(GL_BLEND)
    glBlendFunc(GL_SRC_ALPHA, GL_ONE_MINUS_SRC_ALPHA)

    # Estrellas como puntos con parpadeo suave
    glPointSize(2.0)
    glBegin(GL_POINTS)
    import math
    for i, (sx, sy, base) in enumerate(_STAR_CACHE):
        tw = 0.6 + 0.4 * (0.5 + 0.5 * math.sin(t*0.8 + i*3.17))
        a = 0.5 * base * tw
        glColor4f(1.0, 1.0, 1.0, a)
        glVertex2f(sx, sy)
    glEnd()

    # Luna (disco) + pequeña sombra para simular creciente
    mx, my = int(W*0.84), int(H*0.78)
    r = int(min(W, H) * 0.06)
    steps = 36

    # Disco principal
    glBegin(GL_TRIANGLE_FAN)
    glColor4f(1.0, 0.98, 0.90, 0.95)
    glVertex2f(mx, my)
    for k in range(steps+1):
        ang = 2*math.pi*k/steps
        glVertex2f(mx + r*math.cos(ang), my + r*math.sin(ang))
    glEnd()

    # Sombra superpuesta (ligero offset) para dar forma de luna creciente
    glBegin(GL_TRIANGLE_FAN)
    glColor4f(0.0, 0.0, 0.0, 0.40)
    glVertex2f(mx + r*0.35, my)
    for k in range(steps+1):
        ang = 2*math.pi*k/steps
        glVertex2f(mx + r*0.35 + r*math.cos(ang), my + r*math.sin(ang))
    glEnd()

    _pop_ortho()
    glDisable(GL_BLEND)


# ===============================
#           Tipografías
# ===============================
_font_cache = {}
def _get_font(size=22, name="Segoe UI,Montserrat,Inter,Poppins,Roboto,Arial"):
    key = (name, size)
    f = _font_cache.get(key)
    if f is None:
        f = pygame.font.SysFont(name, size)
        _font_cache[key] = f
    return f

def _upload_surface_as_tex(surf):
    data = pygame.image.tostring(surf, "RGBA", False)  # sin flip
    w, h = surf.get_size()
    tex = glGenTextures(1)
    glBindTexture(GL_TEXTURE_2D, tex)
    glTexParameteri(GL_TEXTURE_2D, GL_TEXTURE_MIN_FILTER, GL_LINEAR)
    glTexParameteri(GL_TEXTURE_2D, GL_TEXTURE_MAG_FILTER, GL_LINEAR)
    glTexImage2D(GL_TEXTURE_2D, 0, GL_RGBA, w, h, 0, GL_RGBA, GL_UNSIGNED_BYTE, data)
    glBindTexture(GL_TEXTURE_2D, 0)
    return tex, w, h

# ===============================
#  Dibujado de Texto / Paneles
# ===============================
def draw_text2d(text, x, y, size=22, color=(1,1,1), align="left", shadow=True):
    if not text: return
    rgb = (int(color[0]*255), int(color[1]*255), int(color[2]*255))
    surf = _get_font(size).render(text, True, rgb)
    tex, w, h = _upload_surface_as_tex(surf)

    blend_on = glIsEnabled(GL_BLEND); light_on = glIsEnabled(GL_LIGHTING); cull_on = glIsEnabled(GL_CULL_FACE)
    if light_on: glDisable(GL_LIGHTING)
    if not blend_on: glEnable(GL_BLEND)
    if cull_on: glDisable(GL_CULL_FACE)
    glBlendFunc(GL_SRC_ALPHA, GL_ONE_MINUS_SRC_ALPHA)
    glEnable(GL_TEXTURE_2D); glBindTexture(GL_TEXTURE_2D, tex)

    _push_ortho()
    if align == "center": x -= w//2
    elif align == "right": x -= w
    if shadow:
        glColor4f(0,0,0,0.55)
        sx, sy = x+2, y+2
        glBegin(GL_QUADS)
        glTexCoord2f(0,1); glVertex2f(sx,   sy+h)
        glTexCoord2f(1,1); glVertex2f(sx+w, sy+h)
        glTexCoord2f(1,0); glVertex2f(sx+w, sy)
        glTexCoord2f(0,0); glVertex2f(sx,   sy)
        glEnd()

    glColor4f(1,1,1,1)
    glBegin(GL_QUADS)
    glTexCoord2f(0,1); glVertex2f(x,   y+h)
    glTexCoord2f(1,1); glVertex2f(x+w, y+h)
    glTexCoord2f(1,0); glVertex2f(x+w, y)
    glTexCoord2f(0,0); glVertex2f(x,   y)
    glEnd()
    _pop_ortho()

    glBindTexture(GL_TEXTURE_2D, 0); glDisable(GL_TEXTURE_2D)
    if cull_on:  glEnable(GL_CULL_FACE)
    if not blend_on: glDisable(GL_BLEND)
    if light_on: glEnable(GL_LIGHTING)
    glDeleteTextures([tex])

def draw_panel2d(x, y, w, h, alpha=0.30):
    # panel tipo “glass”
    blend_on = glIsEnabled(GL_BLEND); light_on = glIsEnabled(GL_LIGHTING)
    if light_on: glDisable(GL_LIGHTING)
    if not blend_on: glEnable(GL_BLEND)
    glBlendFunc(GL_SRC_ALPHA, GL_ONE_MINUS_SRC_ALPHA)
    _push_ortho()
    # capa base
    glColor4f(0.06, 0.08, 0.12, alpha)
    glBegin(GL_QUADS)
    glVertex2f(x, y); glVertex2f(x+w, y); glVertex2f(x+w, y+h); glVertex2f(x, y+h)
    glEnd()
    # “brillo” superior
    glBegin(GL_QUADS)
    glColor4f(1,1,1,0.06); glVertex2f(x, y)
    glColor4f(1,1,1,0.00); glVertex2f(x+w, y)
    glColor4f(1,1,1,0.00); glVertex2f(x+w, y+10)
    glColor4f(1,1,1,0.06); glVertex2f(x, y+10)
    glEnd()
    _pop_ortho()
    if not blend_on: glDisable(GL_BLEND)
    if light_on: glEnable(GL_LIGHTING)

def _circle(x, y, r, a=1.0, col=(1,1,1)):
    glBegin(GL_TRIANGLE_FAN)
    glColor4f(col[0], col[1], col[2], a); glVertex2f(x, y)
    seg = 48
    for i in range(seg+1):
        t = (i/seg) * 2*math.pi
        glVertex2f(x + math.cos(t)*r, y + math.sin(t)*r)
    glEnd()

# ===============================
#      HUD Modernizado
# ===============================
def draw_key_icon(cx, cy, scale=1.0, active=False):
    # icono vectorial de llave (2D)
    a = 0.95 if active else 0.35
    col = (1.0,0.88,0.42) if active else (0.75,0.80,0.88)
    _circle(cx-7*scale, cy-2*scale, 6*scale, a, col)
    glBegin(GL_QUADS)
    glColor4f(*col, a)
    glVertex2f(cx-1*scale, cy-3*scale); glVertex2f(cx+13*scale, cy-3*scale)
    glVertex2f(cx+13*scale, cy+3*scale); glVertex2f(cx-1*scale, cy+3*scale)
    glEnd()
    glBegin(GL_QUADS)
    glVertex2f(cx+13*scale, cy-2*scale); glVertex2f(cx+17*scale, cy-2*scale)
    glVertex2f(cx+17*scale, cy+2*scale); glVertex2f(cx+13*scale, cy+2*scale)
    glEnd()

def draw_key_slots(collected:int, total:int=5, y=72):
    blend_on = glIsEnabled(GL_BLEND); light_on = glIsEnabled(GL_LIGHTING)
    if light_on: glDisable(GL_LIGHTING)
    if not blend_on: glEnable(GL_BLEND)
    glBlendFunc(GL_SRC_ALPHA, GL_ONE_MINUS_SRC_ALPHA)
    vp = _push_ortho(); w = vp[2]
    gap = 26; scale = 1.2
    width = total * 34 + (total-1)*gap
    x0 = (w - width)//2 + 16
    for i in range(total):
        cx = x0 + i*(34+gap) + 12
        # base “chip”
        draw_panel2d(cx-18, y-16, 36, 28, alpha=0.22)
        draw_key_icon(cx, y-2, scale=scale, active=(i<collected))
    _pop_ortho()
    if not blend_on: glDisable(GL_BLEND)
    if light_on: glEnable(GL_LIGHTING)

def draw_sprint_bar(frac_run:float, frac_cd:float, is_running:bool, x=16, y=70, w=260, h=14):
    # estilo pill / glass
    blend_on = glIsEnabled(GL_BLEND); light_on = glIsEnabled(GL_LIGHTING)
    if light_on: glDisable(GL_LIGHTING)
    if not blend_on: glEnable(GL_BLEND)
    glBlendFunc(GL_SRC_ALPHA, GL_ONE_MINUS_SRC_ALPHA)
    _push_ortho()
    draw_panel2d(x-2, y-2, w+4, h+4, alpha=0.38)
    fill = int(w * max(0.0, min(1.0, frac_run)))
    col = (0.25,0.85,0.95) if is_running else (0.18,0.75,0.84)
    glColor4f(col[0], col[1], col[2], 0.95)
    glBegin(GL_QUADS); glVertex2f(x,y); glVertex2f(x+fill,y); glVertex2f(x+fill,y+h); glVertex2f(x,y+h); glEnd()
    if frac_cd > 0.0:
        glColor4f(1.0,0.45,0.35, 0.40)
        glBegin(GL_QUADS); glVertex2f(x,y); glVertex2f(x+w,y); glVertex2f(x+w,y+h); glVertex2f(x,y+h); glEnd()
        draw_text2d("Cooldown", x+w+10, y+h-2, size=16, color=(1,0.75,0.65), align="left")
    _pop_ortho()
    if not blend_on: glDisable(GL_BLEND)
    if light_on: glEnable(GL_LIGHTING)

def draw_compass_mini(angle_deg:float, screen_pos=(0.88,0.16), r=36):
    # compás con aro y marcas
    blend_on = glIsEnabled(GL_BLEND); light_on = glIsEnabled(GL_LIGHTING)
    if light_on: glDisable(GL_LIGHTING)
    if not blend_on: glEnable(GL_BLEND)
    glBlendFunc(GL_SRC_ALPHA, GL_ONE_MINUS_SRC_ALPHA)
    vp = _push_ortho(); w, h = vp[2], vp[3]
    cx, cy = int(screen_pos[0]*w), int(screen_pos[1]*h)

    # disco
    _circle(cx, cy, r+8, 0.28, (0,0,0))
    _circle(cx, cy, r+2, 0.35, (0.90,0.95,1.00))
    _circle(cx, cy, r-10, 0.18, (0.30,0.36,0.50))
    # ticks
    glColor4f(1,1,1,0.35)
    glBegin(GL_LINES)
    for i in range(24):
        a = (i/24.0) * 2*math.pi
        x1 = cx + math.cos(a)*(r-8); y1 = cy + math.sin(a)*(r-8)
        x2 = cx + math.cos(a)*(r-4); y2 = cy + math.sin(a)*(r-4)
        glVertex2f(x1,y1); glVertex2f(x2,y2)
    glEnd()
    # flecha
    glTranslatef(cx, cy, 0); glRotatef(angle_deg, 0,0,1)
    glBegin(GL_TRIANGLES)
    glColor4f(1.0, 0.95, 0.50, 0.98); glVertex2f(0, -(r-4))
    glColor4f(1.0, 0.80, 0.20, 0.98); glVertex2f(-12, 12); glVertex2f(+12, 12)
    glEnd()
    _pop_ortho()
    if not blend_on: glDisable(GL_BLEND)
    if light_on: glEnable(GL_LIGHTING)

def draw_center_banner(text, win=True, screen_w=1280, screen_h=720):
    bw, bh = int(screen_w*0.46), 106
    bx, by = (screen_w - bw)//2, int(screen_h*0.42)
    draw_panel2d(bx, by, bw, bh, alpha=0.50)
    draw_text2d(text, screen_w//2, by + bh//2 - 8, size=52,
                color=(1.0,0.92,0.35) if win else (1.0,0.62,0.55),
                align="center")

def draw_hud(screen, font, time_left, keys_collected, total_needed, state, backend,
             sprint_text="", ai_state=""):
    l1 = f"Tiempo {max(0, int(time_left))}s  •  Llaves {keys_collected}/{total_needed}  •  {state}"
    l2 = f"{backend}" + (f"  [{ai_state}]" if ai_state else "") + (f"  •  {sprint_text}" if sprint_text else "")
    draw_panel2d(12, 12, 540, 60, alpha=0.30)
    draw_text2d(l1, 26, 38, size=22, color=(0.92,0.96,1.0))
    draw_text2d(l2, 26, 60, size=18, color=(0.80,0.87,0.98))

# ===============================
#   Cielo / VFX / Sombra / Halo
# ===============================
def draw_sky_overlay(top=(0.05,0.07,0.12), bottom=(0.00,0.01,0.02), brightness=1.0):
    fog_on = glIsEnabled(GL_FOG); light_on = glIsEnabled(GL_LIGHTING); blend_on = glIsEnabled(GL_BLEND)
    if fog_on: glDisable(GL_FOG)
    if light_on: glDisable(GL_LIGHTING)
    if not blend_on: glEnable(GL_BLEND)
    glBlendFunc(GL_SRC_ALPHA, GL_ONE_MINUS_SRC_ALPHA)

    top = tuple(min(1.0, max(0.0, c*brightness)) for c in top)
    bottom = tuple(min(1.0, max(0.0, c*brightness)) for c in bottom)

    vp = _push_ortho(); w, h = vp[2], vp[3]
    glBegin(GL_QUADS)
    glColor4f(*top,   1.0); glVertex2f(0,0); glVertex2f(w,0)
    glColor4f(*bottom,1.0); glVertex2f(w,h); glVertex2f(0,h)
    glEnd()
    _pop_ortho()

    if not blend_on: glDisable(GL_BLEND)
    if light_on: glEnable(GL_LIGHTING)
    if fog_on: glEnable(GL_FOG)

def draw_vignette(intensity=0.22):
    blend_on = glIsEnabled(GL_BLEND); light_on = glIsEnabled(GL_LIGHTING)
    if light_on: glDisable(GL_LIGHTING)
    if not blend_on: glEnable(GL_BLEND)
    glBlendFunc(GL_SRC_ALPHA, GL_ONE_MINUS_SRC_ALPHA)
    vp = _push_ortho(); w, h = vp[2], vp[3]
    cx, cy = w*0.5, h*0.5; r = max(w, h)
    glBegin(GL_TRIANGLE_FAN)
    glColor4f(0,0,0,0.0); glVertex2f(cx, cy)
    for i in range(0, 361, 30):
        a = math.radians(i); x = cx + math.cos(a)*r; y = cy + math.sin(a)*r
        glColor4f(0,0,0,intensity); glVertex2f(x,y)
    glEnd()
    _pop_ortho()
    if not blend_on: glDisable(GL_BLEND)
    if light_on: glEnable(GL_LIGHTING)

def draw_blob_shadow(x, z, radius=0.70, alpha=0.45):
    light_on = glIsEnabled(GL_LIGHTING); blend_on = glIsEnabled(GL_BLEND)
    if light_on: glDisable(GL_LIGHTING)
    if not blend_on: glEnable(GL_BLEND)
    glBlendFunc(GL_SRC_ALPHA, GL_ONE_MINUS_SRC_ALPHA)
    glPushMatrix(); glTranslatef(x, 0.01, z); glRotatef(-90, 1, 0, 0)
    glBegin(GL_TRIANGLE_FAN)
    glColor4f(0,0,0,alpha); glVertex2f(0,0)
    steps = 48
    for i in range(steps+1):
        a = (i/steps) * 2*math.pi
        glColor4f(0,0,0,0.0); glVertex2f(math.cos(a)*radius, math.sin(a)*radius)
    glEnd()
    glPopMatrix()
    if not blend_on: glDisable(GL_BLEND)
    if light_on: glEnable(GL_LIGHTING)

def draw_key_halo(x, z, outer=0.90, color=(1.0,0.88,0.35)):
    light_on = glIsEnabled(GL_LIGHTING)
    if light_on: glDisable(GL_LIGHTING)
    glEnable(GL_BLEND); glBlendFunc(GL_ONE, GL_ONE)  # aditivo
    glPushMatrix(); glTranslatef(x, 0.06, z); glRotatef(-90, 1, 0, 0)
    glBegin(GL_TRIANGLE_FAN)
    glColor4f(color[0], color[1], color[2], 0.28); glVertex2f(0,0)
    steps = 48
    for i in range(steps+1):
        a = (i/steps) * 2*math.pi
        glColor4f(color[0], color[1], color[2], 0.0)
        glVertex2f(math.cos(a)*outer, math.sin(a)*outer)
    glEnd()
    glPopMatrix()
    glDisable(GL_BLEND)
    if light_on: glEnable(GL_LIGHTING)

# ===============================
#   Mundo / Cámara / Iluminación
# ===============================
def create_procedural_grass(tile=256):
    # textura procedural más definida y saturada
    surf = pygame.Surface((tile, tile), flags=pygame.SRCALPHA, depth=32)
    px = pygame.PixelArray(surf)
    base = (0.08, 0.34, 0.14)
    seed = 1337
    for y in range(tile):
        for x in range(tile):
            # “ruido” armónico (sin librerías extra)
            n = 0.0
            n += (math.sin((x*0.12 + y*0.08 + seed)*1.15) + 1.0)*0.45
            n += (math.sin((x*0.05 + y*0.13 + seed)*0.65) + 1.0)*0.35
            n += (math.sin((x*0.02 + y*0.03 + seed)*0.45) + 1.0)*0.20
            n = n/2.0
            sat = 0.90 + 0.30*(n%1.0)
            r = max(0, min(255, int(base[0]*255*sat)))
            g = max(0, min(255, int(base[1]*255*sat)))
            b = max(0, min(255, int(base[2]*255*sat)))
            px[x,y] = (r<<16)|(g<<8)|(b)
    del px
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

def draw_textured_ground(world_half: float, tex_id: int, repeat=72):
    fog_on = glIsEnabled(GL_FOG); cull_on = glIsEnabled(GL_CULL_FACE); light_on = glIsEnabled(GL_LIGHTING)
    if fog_on:   glDisable(GL_FOG)
    if cull_on:  glDisable(GL_CULL_FACE)
    if light_on: glDisable(GL_LIGHTING)
    glEnable(GL_TEXTURE_2D); glBindTexture(GL_TEXTURE_2D, tex_id)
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
    glBindTexture(GL_TEXTURE_2D, 0); glDisable(GL_TEXTURE_2D)
    if light_on: glEnable(GL_LIGHTING)
    if cull_on:  glEnable(GL_CULL_FACE)
    if fog_on:   glEnable(GL_FOG)

def draw_tree(trunk=(0.28,0.20,0.14), canopy=(0.10,0.40,0.18), scale=1.0, sway_deg=0.0):
    # tronco
    glPushMatrix()
    glColor3f(*trunk)
    glRotatef(-90, 1, 0, 0)
    gluCylinder(quadric(), 0.16*scale, 0.13*scale, 3.1*scale, 12, 1)
    glPopMatrix()
    # copa en capas (más “pino”)
    glPushMatrix(); glTranslatef(0, 3.0*scale, 0)
    if abs(sway_deg) > 1e-6: glRotatef(sway_deg, 0, 0, 1)
    glColor3f(*canopy)
    glRotatef(-90, 1, 0, 0)
    gluCylinder(quadric(), 1.1*scale, 0.0, 1.9*scale, 12, 1)
    glTranslatef(0, 0.9*scale, 0)
    gluCylinder(quadric(), 0.9*scale, 0.0, 1.6*scale, 12, 1)
    glPopMatrix()

def setup_gl():
    glEnable(GL_DEPTH_TEST)
    glEnable(GL_CULL_FACE); glCullFace(GL_BACK)
    glEnable(GL_DITHER)
    glEnable(GL_MULTISAMPLE)

    glEnable(GL_LIGHTING); glEnable(GL_LIGHT0); glEnable(GL_LIGHT1)
    # key-light fría + fill cálida (look moderno)
    glLightfv(GL_LIGHT0, GL_POSITION, ( 0.8, 1.3, 0.7, 0.0))
    glLightfv(GL_LIGHT0, GL_DIFFUSE,  ( 0.95, 0.98, 1.00, 1.0))
    glLightfv(GL_LIGHT0, GL_SPECULAR, ( 0.42, 0.46, 0.50, 1.0))
    glLightfv(GL_LIGHT1, GL_POSITION, (-0.3, 1.0,-0.6, 0.0))
    glLightfv(GL_LIGHT1, GL_DIFFUSE,  ( 0.55, 0.48, 0.40, 1.0))
    glLightfv(GL_LIGHT1, GL_SPECULAR, ( 0.30, 0.26, 0.20, 1.0))
    glDisable(GL_LIGHT2)  # linterna OFF por defecto

    glLightModelfv(GL_LIGHT_MODEL_AMBIENT, (0.18, 0.20, 0.22, 1.0))
    glEnable(GL_COLOR_MATERIAL); glColorMaterial(GL_FRONT_AND_BACK, GL_AMBIENT_AND_DIFFUSE)
    glMaterialfv(GL_FRONT_AND_BACK, GL_SPECULAR, (0.28, 0.28, 0.30, 1.0))
    glMaterialf(GL_FRONT_AND_BACK, GL_SHININESS, 22.0)
    glEnable(GL_NORMALIZE)

    glEnable(GL_FOG); glFogi(GL_FOG_MODE, GL_EXP2)
    glFogfv(GL_FOG_COLOR, (0.03, 0.08, 0.10, 1.0))
    glFogf(GL_FOG_DENSITY, 0.0085)

    glClearColor(0.02,0.03,0.05,1.0)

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

def update_flashlight(player_pos, player_yaw_deg, on: bool):
    if on:
        glEnable(GL_LIGHT2)
        x, y, z = player_pos[0], 1.45, player_pos[2]
        yaw = math.radians(player_yaw_deg)
        dx, dz = math.sin(yaw), math.cos(yaw)
        glLightfv(GL_LIGHT2, GL_POSITION,  (x, y, z, 1.0))
        glLightfv(GL_LIGHT2, GL_SPOT_DIRECTION, (dx, -0.25, dz))
        glLightf (GL_LIGHT2, GL_SPOT_CUTOFF, 25.0)
        glLightf (GL_LIGHT2, GL_SPOT_EXPONENT, 10.0)
        glLightfv(GL_LIGHT2, GL_DIFFUSE,  (0.98, 0.95, 0.88, 1.0))
        glLightfv(GL_LIGHT2, GL_SPECULAR, (0.40, 0.38, 0.35, 1.0))
        glLightf (GL_LIGHT2, GL_CONSTANT_ATTENUATION, 0.9)
        glLightf (GL_LIGHT2, GL_LINEAR_ATTENUATION,   0.06)
        glLightf (GL_LIGHT2, GL_QUADRATIC_ATTENUATION,0.01)
    else:
        glDisable(GL_LIGHT2)

def draw_house_unit(w=3.0, h=2.2, d=3.0):
    # cuerpo
    glPushMatrix()
    glColor3f(0.62, 0.56, 0.52); glScalef(w, h, d)
    glBegin(GL_QUADS)
    glNormal3f(0,0,1)
    glVertex3f(-0.5,0.0,0.5); glVertex3f(0.5,0.0,0.5); glVertex3f(0.5,1.0,0.5); glVertex3f(-0.5,1.0,0.5)
    glNormal3f(0,0,-1)
    glVertex3f(-0.5,0.0,-0.5); glVertex3f(-0.5,1.0,-0.5); glVertex3f(0.5,1.0,-0.5); glVertex3f(0.5,0.0,-0.5)
    glNormal3f(1,0,0)
    glVertex3f(0.5,0.0,-0.5); glVertex3f(0.5,1.0,-0.5); glVertex3f(0.5,1.0,0.5); glVertex3f(0.5,0.0,0.5)
    glNormal3f(-1, 0, 0)
    glVertex3f(-0.5,0.0,-0.5); glVertex3f(-0.5,0.0,0.5); glVertex3f(-0.5,1.0,0.5); glVertex3f(-0.5,1.0,-0.5)
    glNormal3f(0,1,0)
    glVertex3f(-0.5,1.0,-0.5); glVertex3f(-0.5,1.0,0.5); glVertex3f(0.5,1.0,0.5); glVertex3f(0.5,1.0,-0.5)
    glNormal3f(0,-1,0)
    glVertex3f(-0.5,0.0,-0.5); glVertex3f(0.5,0.0,-0.5); glVertex3f(0.5,0.0,0.5); glVertex3f(-0.5,0.0,0.5)
    glEnd()
    glPopMatrix()
    # techo
    glPushMatrix(); glTranslatef(0, h, 0)
    glColor3f(0.34, 0.20, 0.18); ridge_h = 0.9
    glBegin(GL_TRIANGLES)
    glNormal3f(0,0,1)
    glVertex3f(-w*0.5,0, d*0.5); glVertex3f(w*0.5,0,d*0.5); glVertex3f(0,ridge_h,d*0.5)
    glNormal3f(0,0,-1)
    glVertex3f(-w*0.5,0,-d*0.5); glVertex3f(0,ridge_h,-d*0.5); glVertex3f(w*0.5,0,-d*0.5)
    glEnd()
    glBegin(GL_QUADS)
    glNormal3f(0.0, 0.7, 0.7)
    glVertex3f(-w*0.5,0,-d*0.5); glVertex3f(-w*0.5,0,d*0.5); glVertex3f(0,ridge_h,d*0.5); glVertex3f(0,ridge_h,-d*0.5)
    glNormal3f(0.0, 0.7,-0.7)
    glVertex3f(0,ridge_h,-d*0.5); glVertex3f(0,ridge_h,d*0.5); glVertex3f(w*0.5,0,d*0.5); glVertex3f(w*0.5,0,-d*0.5)
    glEnd()
    glPopMatrix()
    # puerta
    glDisable(GL_LIGHTING)
    glColor3f(0.18, 0.12, 0.08)
    glBegin(GL_QUADS)
    pw, ph = w*0.22, h*0.48; zf = d*0.5 + 0.001
    glVertex3f(-pw, 0.0, zf); glVertex3f(pw, 0.0, zf); glVertex3f(pw, ph, zf); glVertex3f(-pw, ph, zf)
    glEnd()
    glEnable(GL_LIGHTING)

# ===============================
#         Opciones / Menú
# ===============================
def draw_menu_list(title: str, items: list[str], selected_idx: int, subtitle: str|None=None):
    vp = _push_ortho(); W, H = vp[2], vp[3]
    bw, bh = int(W*0.42), int(H*0.52)
    bx, by = (W-bw)//2, (H-bh)//2
    draw_panel2d(bx, by, bw, bh, alpha=0.46)
    draw_text2d(title, W//2, by+56, size=42, color=(1.0,0.94,0.60), align="center")
    if subtitle:
        draw_text2d(subtitle, W//2, by+88, size=17, color=(0.82,0.90,0.98), align="center")
    y = by + 138
    for i, it in enumerate(items):
        col = (1.0,0.96,0.88) if i == selected_idx else (0.86,0.90,0.96)
        draw_text2d(it, W//2, y, size=28, color=col, align="center")
        if i == selected_idx:
            # barra glow
            glEnable(GL_BLEND); glBlendFunc(GL_SRC_ALPHA, GL_ONE)
            glColor4f(1.0, 0.85, 0.35, 0.20)
            glBegin(GL_QUADS)
            glVertex2f(W//2-90, y+6); glVertex2f(W//2+90, y+6)
            glVertex2f(W//2+90, y+10); glVertex2f(W//2-90, y+10)
            glEnd()
            glBlendFunc(GL_SRC_ALPHA, GL_ONE_MINUS_SRC_ALPHA)
        y += 48
    _pop_ortho()

def _slider_row(label, norm01, value_txt, x, y, w, h, active=False):
    draw_panel2d(x, y, w, h, alpha=0.34 if not active else 0.50)
    draw_text2d(label, x+16, y+int(h*0.65), size=22, color=(1,0.95,0.85) if active else (0.86,0.90,0.96))
    bx, by, bw, bh = x+220, y+int(h*0.35), w-260, 10
    blend_on = glIsEnabled(GL_BLEND); light_on = glIsEnabled(GL_LIGHTING)
    if light_on: glDisable(GL_LIGHTING)
    if not blend_on: glEnable(GL_BLEND)
    glBlendFunc(GL_SRC_ALPHA, GL_ONE_MINUS_SRC_ALPHA)
    _push_ortho()
    glColor4f(0,0,0,0.45); glBegin(GL_QUADS); glVertex2f(bx-2,by-2); glVertex2f(bx+bw+2,by-2); glVertex2f(bx+bw+2,by+bh+2); glVertex2f(bx-2,by+bh+2); glEnd()
    glColor4f(0.08,0.12,0.18,0.90); glBegin(GL_QUADS); glVertex2f(bx,by); glVertex2f(bx+bw,by); glVertex2f(bx+bw,by+bh); glVertex2f(bx,by+bh); glEnd()
    fill = int(bw * max(0.0, min(1.0, norm01)))
    col = (0.25,0.85,0.95) if active else (0.18,0.75,0.84)
    glColor4f(col[0], col[1], col[2], 0.98); glBegin(GL_QUADS); glVertex2f(bx,by); glVertex2f(bx+fill,by); glVertex2f(bx+fill,by+bh); glVertex2f(bx,by+bh); glEnd()
    _pop_ortho()
    if not blend_on: glDisable(GL_BLEND)
    if light_on: glEnable(GL_LIGHTING)
    draw_text2d(value_txt, bx+bw+12, y+int(h*0.65), size=20, color=(0.92,0.96,1.0))

# --- PATCH B: render_utils.py (reemplazar draw_options_panel) ---
def draw_options_panel(turn_factor: float, brightness: float, sfx_volume: float, selected_idx: int, player_skin: str):
    vp = _push_ortho(); W, H = vp[2], vp[3]
    bw, bh = int(W*0.58), int(H*0.66)
    bx, by = (W-bw)//2, (H-bh)//2
    draw_panel2d(bx, by, bw, bh, alpha=0.50)
    draw_text2d("Opciones", W//2, by+56, size=42, color=(1.0,0.94,0.60), align="center")
    draw_text2d("↑/↓ para mover • ←/→ para ajustar • Enter/Esc para volver", W//2, by+92, size=16, color=(0.82,0.90,0.98), align="center")

    row_h = 62
    _slider_row("Sensibilidad de giro", (turn_factor-0.5)/(2.0-0.5), f"{turn_factor:0.2f}x", bx+26, by+138, bw-52, row_h, active=(selected_idx==0))
    _slider_row("Brillo / Iluminación", (brightness-0.8)/(1.3-0.8), f"{brightness:0.2f}", bx+26, by+138+row_h+12, bw-52, row_h, active=(selected_idx==1))
    _slider_row("Volumen SFX", sfx_volume, f"{int(sfx_volume*100)}%", bx+26, by+138+(row_h+12)*2, bw-52, row_h, active=(selected_idx==2))

    # Fila nueva: Personaje (ciclo con ←/→)
    y_skin = by+138+(row_h+12)*3
    draw_panel2d(bx+26, y_skin, bw-52, row_h, alpha=0.34 if selected_idx!=3 else 0.50)
    draw_text2d("Personaje", bx+42, y_skin+int(row_h*0.65), size=22, color=(1,0.95,0.85) if selected_idx==3 else (0.86,0.90,0.96))
    draw_text2d(player_skin, bx+bw-52-140, y_skin+int(row_h*0.65), size=22, color=(0.92,0.96,1.0), align="right")

    col = (1.0,0.96,0.88) if selected_idx==4 else (0.86,0.90,0.96)
    draw_text2d("Volver", W//2, y_skin + row_h + 28, size=26, color=col, align="center")
    _pop_ortho()


# ===============================
#        Brillo global
# ===============================
def set_ambient_brightness(brightness: float):
    base = (0.18, 0.20, 0.22)
    amb = (min(1.0, base[0]*brightness),
           min(1.0, base[1]*brightness),
           min(1.0, base[2]*brightness), 1.0)
    glLightModelfv(GL_LIGHT_MODEL_AMBIENT, amb)

# --- PATCH R1: render_utils.py ---
# Dinámica simple de brillo/nubosidad/niebla en función del tiempo (t en segundos)
def env_brightness_and_fog(t: float):
    """
    Devuelve (brightness_factor, fog_density).
    - brightness_factor ~ [0.90, 1.10]
    - fog_density ~ [0.012, 0.030] (más densa cuando está oscuro)
    """
    # s oscila entre 0 y 1
    s = 0.5 * (1.0 + math.sin(t * 0.25))
    brightness = 0.90 + 0.20 * s          # 0.90 .. 1.10
    fog = 0.012 + (1.0 - s) * 0.018       # 0.030 en “noche”, 0.012 en “día”
    return brightness, fog

    # --- PATCH RENDER_UTILS: imports requeridos (si faltan) ---


# --- PATCH RENDER_UTILS: función nueva ---
def set_ambient_brightness(factor: float):
    """
    Ajusta la luz ambiental global del fixed-function pipeline y armoniza el color de la niebla.
    factor: multiplicador de brillo (por ejemplo cfg['brightness'] * dyn_bright).
    """
    # clamp defensivo
    b = max(0.1, min(2.0, float(factor)))

    # Luz ambiental base (gris oscuro) escalada por b
    base = 0.12
    amb = min(1.0, base * b)
    glLightModelfv(GL_LIGHT_MODEL_AMBIENT, (amb, amb, amb, 1.0))

    # Color de niebla acorde (ligeramente más claro que la ambient)
    fog = min(1.0, amb * 1.2)
    glFogfv(GL_FOG_COLOR, (fog, fog, fog, 1.0))

def apply_camera(target_pos, yaw_deg, dist=6.0, height=2.2, pitch_deg=15.0):
    """
    Coloca una cámara en tercera persona, detrás del jugador.
    - target_pos: (x, y, z) del jugador
    - yaw_deg: rumbo del jugador en grados (0 = +Z)
    - dist/height: offset de cámara
    """
    tx, ty, tz = float(target_pos[0]), float(target_pos[1]), float(target_pos[2])
    yaw = math.radians(yaw_deg)

    # Vector "atrás" respecto al yaw del jugador
    back_x = math.sin(yaw)
    back_z = math.cos(yaw)

    # Posición de cámara: detrás y arriba
    cx = tx - dist * back_x
    cz = tz - dist * back_z
    cy = ty + height

    # Punto de mira: ligeramente por delante y a la altura del torso
    fx = -back_x
    fz = -back_z
    look_x = tx + 0.6 * fx
    look_z = tz + 0.6 * fz
    look_y = ty + 0.9

    glMatrixMode(GL_MODELVIEW)
    glLoadIdentity()
    gluLookAt(cx, cy, cz, look_x, look_y, look_z, 0.0, 1.0, 0.0)

def draw_sprint_bar(frac: float, cd_frac: float, is_running: bool, x: int, y: int, w: int, h: int):
    """
    Barra de sprint con overlay de cooldown:
    - frac     ∈ [0..1]: energía disponible
    - cd_frac  ∈ [0..1]: cooldown restante (pinta rojo de derecha a izquierda)
    - is_running: cambia el color del fill para dar “feedback”
    - x,y,w,h: posición/tamaño en píxeles (coordenadas de pantalla)
    """
    def _clamp(v, a=0.0, b=1.0):
        return a if v < a else (b if v > b else v)

    frac    = _clamp(float(frac))
    cd_frac = _clamp(float(cd_frac))

    vp = _push_ortho()
    glDisable(GL_LIGHTING)
    glEnable(GL_BLEND)
    glBlendFunc(GL_SRC_ALPHA, GL_ONE_MINUS_SRC_ALPHA)

    # Fondo
    glColor4f(0.05, 0.06, 0.08, 0.55)
    glBegin(GL_QUADS)
    glVertex2f(x, y);         glVertex2f(x+w, y)
    glVertex2f(x+w, y+h);     glVertex2f(x, y+h)
    glEnd()

    # Relleno de sprint
    fill_w = int(w * frac)
    if fill_w > 0:
        c = (0.30, 0.85, 1.00, 0.95) if is_running else (0.55, 0.90, 1.00, 0.85)
        glColor4f(*c)
        glBegin(GL_QUADS)
        glVertex2f(x, y);           glVertex2f(x+fill_w, y)
        glVertex2f(x+fill_w, y+h);  glVertex2f(x, y+h)
        glEnd()

    # Overlay de cooldown (rojo, de derecha a izquierda)
    cd_w = int(w * cd_frac)
    if cd_w > 0:
        glColor4f(1.00, 0.35, 0.35, 0.35)
        glBegin(GL_QUADS)
        glVertex2f(x+w-cd_w, y);    glVertex2f(x+w, y)
        glVertex2f(x+w, y+h);       glVertex2f(x+w-cd_w, y+h)
        glEnd()

    # Borde sutil
    glColor4f(1, 1, 1, 0.10)
    glBegin(GL_QUADS)
    # top
    glVertex2f(x, y);         glVertex2f(x+w, y)
    glVertex2f(x+w, y+1);     glVertex2f(x, y+1)
    # bottom
    glVertex2f(x, y+h-1);     glVertex2f(x+w, y+h-1)
    glVertex2f(x+w, y+h);     glVertex2f(x, y+h)
    # left
    glVertex2f(x, y);         glVertex2f(x+1, y)
    glVertex2f(x+1, y+h);     glVertex2f(x, y+h)
    # right
    glVertex2f(x+w-1, y);     glVertex2f(x+w, y)
    glVertex2f(x+w, y+h);     glVertex2f(x+w-1, y+h)
    glEnd()

    glDisable(GL_BLEND)
    _pop_ortho()