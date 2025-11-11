# objloader.py
# Loader ligero de OBJ+MTL con texturas (map_Kd) usando PyOpenGL + pygame.
# - Soporta v/vt/vn, f en formatos v, v/vt, v//vn, v/vt/vn; mtllib/usemtl; Kd/map_Kd.
# - Compila un display-list para dibujado rápido.
# - Expone .vertices para AABB.

import os
import pygame
from OpenGL.GL import *

def _load_texture(path):
    surface = pygame.image.load(path)
    surface = surface.convert_alpha()
    data = pygame.image.tostring(surface, "RGBA", True)
    w, h = surface.get_size()
    tex_id = glGenTextures(1)
    glBindTexture(GL_TEXTURE_2D, tex_id)
    glPixelStorei(GL_UNPACK_ALIGNMENT, 1)
    glTexParameteri(GL_TEXTURE_2D, GL_TEXTURE_MIN_FILTER, GL_LINEAR)
    glTexParameteri(GL_TEXTURE_2D, GL_TEXTURE_MAG_FILTER, GL_LINEAR)
    glTexParameteri(GL_TEXTURE_2D, GL_TEXTURE_WRAP_S, GL_REPEAT)
    glTexParameteri(GL_TEXTURE_2D, GL_TEXTURE_WRAP_T, GL_REPEAT)
    glTexImage2D(GL_TEXTURE_2D, 0, GL_RGBA, w, h, 0, GL_RGBA, GL_UNSIGNED_BYTE, data)
    glBindTexture(GL_TEXTURE_2D, 0)
    return tex_id

def _load_mtl(mtl_path):
    materials = {}
    cur = None
    if not os.path.isfile(mtl_path):
        return materials
    base_dir = os.path.dirname(mtl_path)
    with open(mtl_path, "r", encoding="utf-8", errors="ignore") as f:
        for raw in f:
            s = raw.strip()
            if not s or s.startswith("#"): continue
            toks = s.split()
            op = toks[0].lower()
            if op == "newmtl" and len(toks) >= 2:
                name = toks[1]
                cur = {"name": name, "Kd": (0.8, 0.8, 0.8), "map_Kd": None, "texture_Kd": None}
                materials[name] = cur
            elif cur is not None:
                if op == "kd" and len(toks) >= 4:
                    try: cur["Kd"] = (float(toks[1]), float(toks[2]), float(toks[3]))
                    except: pass
                elif op == "map_kd" and len(toks) >= 2:
                    tex_rel = " ".join(toks[1:])
                    cur["map_Kd"] = os.path.normpath(os.path.join(base_dir, tex_rel))
    return materials

class OBJ:
    def __init__(self, filename, swapyz=False):
        self.path = filename
        self.dir = os.path.dirname(filename)
        self.swapyz = bool(swapyz)

        self.vertices = []
        self.normals = []
        self.texcoords = []
        self.faces = []     # [(mat_name, [(vi,ti,ni)...]), ...]

        self.materials = {}
        self.gl_list = None
        self._parse()

    def _parse(self):
        if not os.path.isfile(self.path):
            raise IOError(f"OBJ no encontrado: {self.path}")
        cur_mtl = None
        mtl_file = None
        with open(self.path, "r", encoding="utf-8", errors="ignore") as f:
            for raw in f:
                s = raw.strip()
                if not s or s.startswith("#"): continue
                toks = s.split()
                op = toks[0].lower()
                if op == "v" and len(toks) >= 4:
                    x, y, z = float(toks[1]), float(toks[2]), float(toks[3])
                    self.vertices.append([x, z, y] if self.swapyz else [x, y, z])
                elif op == "vn" and len(toks) >= 4:
                    nx, ny, nz = float(toks[1]), float(toks[2]), float(toks[3])
                    self.normals.append([nx, nz, ny] if self.swapyz else [nx, ny, nz])
                elif op == "vt" and len(toks) >= 3:
                    self.texcoords.append([float(toks[1]), float(toks[2])])
                elif op == "mtllib" and len(toks) >= 2:
                    mtl_rel = " ".join(toks[1:])
                    mtl_file = os.path.normpath(os.path.join(self.dir, mtl_rel))
                elif op == "usemtl" and len(toks) >= 2:
                    cur_mtl = toks[1]
                elif op == "f" and len(toks) >= 4:
                    face = []
                    for w in toks[1:]:
                        vi=ti=ni=None
                        parts = w.split("/")
                        try:
                            if len(parts)==1:
                                vi = int(parts[0])-1
                            elif len(parts)==2:
                                vi = int(parts[0])-1; ti = int(parts[1])-1 if parts[1] else None
                            elif len(parts)==3:
                                vi = int(parts[0])-1
                                ti = int(parts[1])-1 if parts[1] else None
                                ni = int(parts[2])-1 if parts[2] else None
                        except: continue
                        face.append((vi,ti,ni))
                    if len(face)>=3:
                        self.faces.append((cur_mtl, face))
        if mtl_file:
            self.materials = _load_mtl(mtl_file)
        self._generate()

    def _ensure_mat_texture(self, mat):
        if not mat: return
        if mat.get("texture_Kd") is not None: return
        tex_path = mat.get("map_Kd")
        if tex_path and os.path.isfile(tex_path):
            try: mat["texture_Kd"] = _load_texture(tex_path)
            except: mat["texture_Kd"] = None

    def _generate(self):
        self.gl_list = glGenLists(1)
        glNewList(self.gl_list, GL_COMPILE)
        glFrontFace(GL_CCW)
        last_mat_name = object()
        current_mat = None
        for mat_name, face in self.faces:
            if mat_name != last_mat_name:
                current_mat = self.materials.get(mat_name) if mat_name else None
                if current_mat:
                    self._ensure_mat_texture(current_mat)
                    tex_id = current_mat.get("texture_Kd")
                    if tex_id:
                        glEnable(GL_TEXTURE_2D)
                        glBindTexture(GL_TEXTURE_2D, tex_id)
                    else:
                        glBindTexture(GL_TEXTURE_2D, 0)
                        glDisable(GL_TEXTURE_2D)
                        kd = current_mat.get("Kd", (0.8,0.8,0.8))
                        glColor3f(*kd)
                else:
                    glBindTexture(GL_TEXTURE_2D, 0)
                    glDisable(GL_TEXTURE_2D)
                    glColor3f(0.8,0.8,0.8)
                last_mat_name = mat_name

            glBegin(GL_POLYGON)
            for (vi, ti, ni) in face:
                if ni is not None and 0 <= ni < len(self.normals):
                    glNormal3f(*self.normals[ni])
                if ti is not None and 0 <= ti < len(self.texcoords):
                    u, v = self.texcoords[ti]
                    glTexCoord2f(u, v)
                if vi is not None and 0 <= vi < len(self.vertices):
                    glVertex3f(*self.vertices[vi])
            glEnd()
        glBindTexture(GL_TEXTURE_2D, 0)
        glDisable(GL_TEXTURE_2D)
        glEndList()

    def render(self):
        if self.gl_list: glCallList(self.gl_list)

    def free(self):
        if self.gl_list:
            try: glDeleteLists(self.gl_list, 1)
            except: pass
            self.gl_list = None
