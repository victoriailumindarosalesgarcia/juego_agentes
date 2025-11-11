# main.py
import sys, math, os
from pathlib import Path
import pygame
from pygame.locals import DOUBLEBUF, OPENGL, QUIT, KEYDOWN, K_ESCAPE, K_w, K_a, K_s, K_d, K_LSHIFT

from render_utils import setup_gl, setup_projection, apply_camera, draw_ground, draw_hud
from game_core import (WORLD_HALF, TREE_COUNT, TREE_SEED, ROUND_TIME,
                       Character, Assassin, RigOBJ, make_forest, make_keys_grid,
                       dist_xz, KEY_PICKUP_RADIUS, PLAYER_RADIUS, ASSASSIN_RADIUS, ASSASSIN_HIT_RANGE,
                       OBJMesh, set_key_model)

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
    pygame.display.set_caption("juego_agentes — piso visible, OBJ llave")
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

    anim_accum = 0.0
    anim_dt = 1.0 / ANIM_FPS

    running = True
    while running:
        dt = clock.tick(RENDER_FPS) / 1000.0
        for e in pygame.event.get():
            if e.type == QUIT: running = False
            elif e.type == KEYDOWN and e.key == K_ESCAPE: running = False

        ks = pygame.key.get_pressed()
        forward = (1 if ks[K_w] else 0) + (-1 if ks[K_s] else 0)
        turn    = (-1 if ks[K_d] else 0) + ( 1 if ks[K_a] else 0)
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
        apply_camera(tuple(player.pos), player.yaw)

        # Suelo verde (fog desactivado localmente en draw_ground)
        draw_ground(WORLD_HALF)

        # Escena
        for t in trees: t.draw()
        for k in keys:
            if not k.collected: k.draw()
        player.draw(with_knife=False)
        assassin.draw()

        backend = assassin.brain.backend_name()
        ai_state = assassin.ai_state()
        state_text = "GAME OVER: GANASTE" if game_over and win else \
                     "GAME OVER: PERDISTE" if game_over and not win else player.state
        draw_hud(screen, font, time_left, keys_collected, len(keys), state_text, backend,
                 sprint_text=player.sprint_status_text(), ai_state=ai_state)

        pygame.display.flip()

    pygame.quit()

if __name__ == "__main__":
    main()
