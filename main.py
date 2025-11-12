# main.py
import sys, math, os
from pathlib import Path
import pygame
from pygame.locals import (
    DOUBLEBUF, OPENGL, QUIT, KEYDOWN, K_ESCAPE, K_w, K_a, K_s, K_d, K_LSHIFT, K_f
)

from render_utils import (
    setup_gl, setup_projection, apply_camera,
    draw_sky_overlay, draw_vignette,
    draw_blob_shadow, draw_textured_ground, create_procedural_grass, draw_hud,
    update_flashlight
)
from game_core import (
    WORLD_HALF, TREE_COUNT, TREE_SEED, ROUND_TIME,
    Character, Assassin, RigOBJ, make_forest, make_keys_grid,
    dist_xz, KEY_PICKUP_RADIUS, PLAYER_RADIUS, ASSASSIN_RADIUS, ASSASSIN_HIT_RANGE,
    OBJMesh, set_key_model
)

ROOT = Path(__file__).resolve().parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

# Julia
JL_FILE = str((ROOT / "ai" / "asesino.jl").resolve())

# Rutas modelos
ASSETS_PLAYER = str((ROOT / "assets" / "player").resolve())
ASSETS_ENEMY  = str((ROOT / "assets" / "enemy").resolve())
KEY_OBJ_PATH  = str((ROOT / "assets" / "props" / "Key.obj").resolve())

# Orient fixes si tus OBJ vienen Z-up
ORIENT_FIX_PLAYER = (0, 0, 0)
ORIENT_FIX_ENEMY  = (0, 0, 0)

WIN_W, WIN_H = 1280, 720
ANIM_FPS = 30.0
RENDER_FPS = 60.0

def main():
    pygame.init()
    pygame.display.set_caption("juego_agentes — estética pro")

    # Atributos GL (MSAA 4x + depth)
    try:
        pygame.display.gl_set_attribute(pygame.GL_MULTISAMPLEBUFFERS, 1)
        pygame.display.gl_set_attribute(pygame.GL_MULTISAMPLESAMPLES, 4)
        pygame.display.gl_set_attribute(pygame.GL_DEPTH_SIZE, 24)
        pygame.display.gl_set_attribute(pygame.GL_DOUBLEBUFFER, 1)
    except Exception:
        pass

    screen = pygame.display.set_mode((WIN_W, WIN_H), DOUBLEBUF | OPENGL)
    clock = pygame.time.Clock()
    font = pygame.font.SysFont("consolas,monospace", 22)

    setup_gl(); setup_projection(WIN_W, WIN_H)

    # Mundo
    trees = make_forest(TREE_SEED, TREE_COUNT)
    keys  = make_keys_grid()

    # Rigs personajes
    rig_player = RigOBJ(ASSETS_PLAYER, target_height=1.8, orient_fix=ORIENT_FIX_PLAYER, tint=(1,1,1))
    rig_enemy  = RigOBJ(ASSETS_ENEMY,  target_height=1.8, orient_fix=ORIENT_FIX_ENEMY,  tint=(1,1,1))

    # Llave OBJ (si existe)
    if os.path.isfile(KEY_OBJ_PATH):
        try:
            key_mesh = OBJMesh(KEY_OBJ_PATH)
            set_key_model(key_mesh, target_height=0.5)  # ~50 cm
        except Exception:
            set_key_model(None)
    else:
        set_key_model(None)

    # Entidades
    player   = Character(pos=(0.0,0.0,0.0), yaw=0.0, rig=rig_player)
    assassin = Assassin(pos=(6.0,0.0,-6.0), yaw=180.0, jl_file=JL_FILE, rig=rig_enemy)

    time_left = ROUND_TIME
    keys_collected = 0
    game_over = False
    win = False

    # Estética
    grass_tex = create_procedural_grass(tile=128)
    scene_t = 0.0
    flashlight_on = False

    anim_accum = 0.0
    anim_dt = 1.0 / ANIM_FPS

    running = True
    while running:
        dt = clock.tick(RENDER_FPS) / 1000.0
        scene_t += dt

        for e in pygame.event.get():
            if e.type == QUIT:
                running = False
            elif e.type == KEYDOWN:
                if e.key == K_ESCAPE:
                    running = False
                elif e.key == K_f:
                    flashlight_on = not flashlight_on

        ks = pygame.key.get_pressed()
        forward = (1 if ks[K_w] else 0) + (-1 if ks[K_s] else 0)
        # Tu swap A↔D (más natural)
        turn    = (1 if ks[K_a] else 0) + (-1 if ks[K_d] else 0)
        run_key = ks[K_LSHIFT]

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
            if dist_xz(player.pos, assassin.pos) <= (PLAYER_RADIUS+ASSASSIN_RADIUS) or \
               dist_xz(player.pos, assassin.pos) <= ASSASSIN_HIT_RANGE:
                game_over = True; win = False

        if not game_over:
            time_left -= dt
            if time_left <= 0.0:
                game_over = True; win = True

        from OpenGL.GL import glClear, GL_COLOR_BUFFER_BIT, GL_DEPTH_BUFFER_BIT
        glClear(GL_COLOR_BUFFER_BIT | GL_DEPTH_BUFFER_BIT)

        # 0) Cielo 2D con gradiente
        draw_sky_overlay()

        # 1) Cámara 3D
        apply_camera(tuple(player.pos), player.yaw)

        # 2) Suelo texturizado procedural (tileado)
        draw_textured_ground(WORLD_HALF, grass_tex, repeat=64)

        # 3) Árboles (con sway suave)
        for t in trees: t.draw(scene_t)

        # 4) Llaves
        for k in keys:
            if not k.collected: k.draw()

        # 5) Sombras “blob” en piso
        draw_blob_shadow(player.pos[0],   player.pos[2], radius=0.70, alpha=0.45)
        draw_blob_shadow(assassin.pos[0], assassin.pos[2], radius=0.70, alpha=0.45)

        # 6) Linterna dinámica (tecla F)
        update_flashlight(player.pos, player.yaw, flashlight_on)

        # 7) Personajes con outline
        player.draw(with_knife=False)
        assassin.draw()

        # 8) HUD + Vignette
        backend = assassin.brain.backend_name()
        ai_state = assassin.ai_state()
        state_text = "GAME OVER: GANASTE" if game_over and win else \
                     "GAME OVER: PERDISTE" if game_over and not win else player.state
        draw_hud(screen, font, time_left, keys_collected, len(keys), state_text, backend,
                 sprint_text=player.sprint_status_text(), ai_state=ai_state)
        draw_vignette(intensity=0.18)

        pygame.display.flip()

    pygame.quit()

if __name__ == "__main__":
    main()
