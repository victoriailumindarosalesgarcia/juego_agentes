# render_utils.py
import math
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

def draw_ground(world_half: float):
    glDisable(GL_LIGHTING)
    glBegin(GL_QUADS)
    glNormal3f(0,1,0)
    glColor3f(0.08,0.12,0.08)
    s = world_half
    glVertex3f(-s,0,-s); glVertex3f(s,0,-s); glVertex3f(s,0,s); glVertex3f(-s,0,s)
    glEnd()
    glEnable(GL_LIGHTING)

def draw_tree():
    glPushMatrix()
    glColor3f(0.25,0.18,0.12); glRotatef(-90,1,0,0)
    gluCylinder(quadric(), 0.15, 0.13, 3.0, 8, 1)
    glPopMatrix()
    glPushMatrix()
    glTranslatef(0,3.0,0); glColor3f(0.06,0.25,0.08); glRotatef(-90,1,0,0)
    gluCylinder(quadric(), 1.0, 0.0, 2.0, 8, 1)
    glPopMatrix()

def draw_key(radius=0.25, thickness=0.07):
    glColor3f(1.0,0.85,0.2)
    glPushMatrix(); glRotatef(90,1,0,0)
    gluDisk(quadric(), radius - thickness, radius + thickness, 24, 1)
    glPopMatrix()
    glPushMatrix(); glScalef(0.6,0.12,0.12); glut_box(); glPopMatrix()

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

def apply_camera(target_pos, target_yaw, cam_dist=8.0, cam_height=2.2):
    tx, _, tz = target_pos
    yaw_back = target_yaw + 180.0
    r = math.radians(yaw_back)
    back_x = math.sin(r); back_z = math.cos(r)
    cam_x = tx + back_x * cam_dist
    cam_z = tz + back_z * cam_dist
    cam_y = cam_height + 2.0
    glMatrixMode(GL_MODELVIEW); glLoadIdentity()
    gluLookAt(cam_x, cam_y, cam_z, tx, 1.2, tz, 0, 1, 0)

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
    glViewport(0, 0, w, h)
    glMatrixMode(GL_PROJECTION); glLoadIdentity()
    gluPerspective(60.0, w/float(h), 0.1, 200.0)
    glMatrixMode(GL_MODELVIEW)

def draw_hud(screen, font, time_left: float, keys_collected: int, total_keys: int,
             state: str, backend: str, sprint_text: str = "", ai_state: str = ""):
    line1 = f"Tiempo: {max(0, int(time_left))}s   Llaves: {keys_collected}/{total_keys}   Estado: {state}"
    line2 = f"IA: {backend}"
    if ai_state:
        line2 += f" [{ai_state}]"
    if sprint_text:
        line2 += f"   {sprint_text}"

    surf1 = font.render(line1, True, (230,230,240))
    surf2 = font.render(line2, True, (200,210,220))
    screen.blit(surf1, (16, 12))
    screen.blit(surf2, (16, 38))
    