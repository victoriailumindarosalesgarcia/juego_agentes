# main.py
import sys, math, os, json, random
from pathlib import Path
import pygame
from pygame.locals import (
    DOUBLEBUF, OPENGL, QUIT, KEYDOWN,
    K_ESCAPE, K_w, K_a, K_s, K_d, K_LSHIFT, K_f,
    K_UP, K_DOWN, K_LEFT, K_RIGHT, K_RETURN, K_SPACE
)
from OpenGL.GL import (
    glClear, glDisable, glEnable, glBlendFunc, glColor4f,
    glBegin, glEnd, glVertex2f,
    GL_COLOR_BUFFER_BIT, GL_DEPTH_BUFFER_BIT,
    GL_BLEND, GL_SRC_ALPHA, GL_ONE_MINUS_SRC_ALPHA, GL_LIGHTING,
    GL_QUADS
)



from render_utils import (
    setup_gl, setup_projection, apply_camera,
    draw_sky_overlay, draw_vignette,
    draw_blob_shadow, draw_textured_ground, create_procedural_grass,
    draw_hud, update_flashlight, draw_compass_mini, draw_text2d, draw_center_banner,
    draw_key_slots, draw_sprint_bar,
    draw_menu_list, draw_options_panel, set_ambient_brightness
)
from game_core import (
    WORLD_HALF, TREE_COUNT, TREE_SEED, ROUND_TIME,
    Character, Assassin, RigOBJ, make_forest, make_keys_grid,
    dist_xz, KEY_PICKUP_RADIUS, PLAYER_RADIUS, ASSASSIN_RADIUS, ASSASSIN_HIT_RANGE,
    OBJMesh, set_key_model, make_house, PLAYER_TURN_RATE
)

ROOT = Path(__file__).resolve().parent
if str(ROOT) not in sys.path: sys.path.insert(0, str(ROOT))

JL_FILE = str((ROOT / "ai" / "asesino.jl").resolve())
ASSETS_PLAYER = str((ROOT / "assets" / "player").resolve())
ASSETS_ENEMY  = str((ROOT / "assets" / "enemy").resolve())
KEY_OBJ_PATH  = str((ROOT / "assets" / "props" / "Key.obj").resolve())
CONFIG_PATH   = (ROOT / "config.json")

ORIENT_FIX_PLAYER = (0, 0, 0)
ORIENT_FIX_ENEMY  = (0, 0, 0)

WIN_W, WIN_H = 1280, 720
ANIM_FPS = 30.0
RENDER_FPS = 60.0
REQUIRED_KEYS = 5

# -------- Config persistente (UI) --------
CFG_DEFAULT = {
    "turn_factor": 1.00,
    "brightness": 1.08,  # un poco más brillante por look moderno
    "sfx_volume": 0.80
}
def _clamp(v,a,b): return max(a,min(b,v))

def load_config():
    try:
        with open(CONFIG_PATH, "r", encoding="utf-8") as f:
            cfg = json.load(f)
    except Exception:
        cfg = dict(CFG_DEFAULT)
    cfg["turn_factor"] = _clamp(float(cfg.get("turn_factor", CFG_DEFAULT["turn_factor"])), 0.5, 2.0)
    cfg["brightness"]  = _clamp(float(cfg.get("brightness",  CFG_DEFAULT["brightness"])),  0.8, 1.3)
    cfg["sfx_volume"]  = _clamp(float(cfg.get("sfx_volume",  CFG_DEFAULT["sfx_volume"])),  0.0, 1.0)
    return cfg

def save_config(cfg):
    try:
        with open(CONFIG_PATH, "w", encoding="utf-8") as f:
            json.dump(cfg, f, indent=2)
    except Exception:
        pass

def main():
    pygame.init()
    pygame.display.set_caption("juego_agentes — Modern UI/Look")

    # MSAA + Depth
    try:
        pygame.display.gl_set_attribute(pygame.GL_MULTISAMPLEBUFFERS, 1)
        pygame.display.gl_set_attribute(pygame.GL_MULTISAMPLESAMPLES, 4)
        pygame.display.gl_set_attribute(pygame.GL_DEPTH_SIZE, 24)
        pygame.display.gl_set_attribute(pygame.GL_DOUBLEBUFFER, 1)
    except Exception:
        pass

    pygame.display.set_mode((WIN_W, WIN_H), DOUBLEBUF | OPENGL)
    clock = pygame.time.Clock()

    setup_gl()
    setup_projection(WIN_W, WIN_H)

    cfg = load_config()

    # Mundo
    trees = make_forest(TREE_SEED, TREE_COUNT)
    house = make_house(WORLD_HALF)
    grass_tex = create_procedural_grass(tile=256)

    # Rigs + llave
    rig_player = RigOBJ(ASSETS_PLAYER, target_height=1.8, orient_fix=ORIENT_FIX_PLAYER, tint=(1,1,1))
    rig_enemy  = RigOBJ(ASSETS_ENEMY,  target_height=1.8, orient_fix=ORIENT_FIX_ENEMY,  tint=(1,1,1))
    if os.path.isfile(KEY_OBJ_PATH):
        try: set_key_model(OBJMesh(KEY_OBJ_PATH), target_height=0.5)
        except Exception: set_key_model(None)
    else:
        set_key_model(None)

    # Variables de ronda
    player = None
    assassin = None
    keys = []
    time_left = ROUND_TIME
    keys_collected = 0
    game_over = False; win = False
    flashlight_on = False

    def start_round():
        nonlocal player, assassin, keys, time_left, keys_collected, game_over, win, flashlight_on
        player   = Character(pos=(0.0,0.0,0.0), yaw=0.0, rig=rig_player)
        player.turn_rate = PLAYER_TURN_RATE * cfg["turn_factor"]  # respeta tu ajuste
        assassin = Assassin(pos=(6.0,0.0,-6.0), yaw=180.0, jl_file=JL_FILE, rig=rig_enemy)
        keys  = make_keys_grid()
        time_left = ROUND_TIME
        keys_collected = 0
        game_over = False; win = False
        flashlight_on = False

    scene_t = 0.0
    anim_accum = 0.0; anim_dt = 1.0 / ANIM_FPS
    toast_text = ""; toast_timer = 0.0

    # Máquina de estados
    state = "MENU"    # MENU | PLAY | PAUSE | OPTIONS
    menu_sel = 0
    pause_sel = 0
    opt_sel = 0
    options_return = "MENU"

    # “intro fade”
    intro_alpha = 1.0

    running = True
    while running:
        dt = clock.tick(RENDER_FPS) / 1000.0
        dt = min(dt, 1/30)
        scene_t += dt
        if intro_alpha > 0.0:
            intro_alpha = max(0.0, intro_alpha - dt*0.6)

        for e in pygame.event.get():
            if e.type == QUIT:
                running = False
            elif e.type == KEYDOWN:
                if state == "MENU":
                    if e.key in (K_UP, K_w):   menu_sel = (menu_sel - 1) % 3
                    if e.key in (K_DOWN, K_s): menu_sel = (menu_sel + 1) % 3
                    if e.key in (K_RETURN, K_SPACE):
                        if menu_sel == 0:
                            start_round(); state = "PLAY"
                        elif menu_sel == 1:
                            options_return = "MENU"; opt_sel = 0; state = "OPTIONS"
                        elif menu_sel == 2:
                            running = False
                    if e.key == K_ESCAPE: running = False

                elif state == "PLAY":
                    if e.key == K_ESCAPE: state = "PAUSE"
                    elif e.key == K_f:    flashlight_on = not flashlight_on

                elif state == "PAUSE":
                    if e.key in (K_UP, K_w):   pause_sel = (pause_sel - 1) % 3
                    if e.key in (K_DOWN, K_s): pause_sel = (pause_sel + 1) % 3
                    if e.key in (K_RETURN, K_SPACE):
                        if pause_sel == 0:   state = "PLAY"
                        elif pause_sel == 1: options_return = "PAUSE"; opt_sel = 0; state = "OPTIONS"
                        elif pause_sel == 2: state = "MENU"
                    if e.key == K_ESCAPE: state = "PLAY"

                elif state == "OPTIONS":
                    if e.key in (K_UP, K_w):   opt_sel = (opt_sel - 1) % 4
                    if e.key in (K_DOWN, K_s): opt_sel = (opt_sel + 1) % 4
                    if opt_sel == 0:
                        if e.key == K_LEFT:  cfg["turn_factor"] = _clamp(cfg["turn_factor"] - 0.05, 0.5, 2.0)
                        if e.key == K_RIGHT: cfg["turn_factor"] = _clamp(cfg["turn_factor"] + 0.05, 0.5, 2.0)
                        if player is not None: player.turn_rate = PLAYER_TURN_RATE * cfg["turn_factor"]
                    elif opt_sel == 1:
                        if e.key == K_LEFT:  cfg["brightness"] = _clamp(cfg["brightness"] - 0.05, 0.8, 1.3)
                        if e.key == K_RIGHT: cfg["brightness"] = _clamp(cfg["brightness"] + 0.05, 0.8, 1.3)
                    elif opt_sel == 2:
                        if e.key == K_LEFT:  cfg["sfx_volume"] = _clamp(cfg["sfx_volume"] - 0.05, 0.0, 1.0)
                        if e.key == K_RIGHT: cfg["sfx_volume"] = _clamp(cfg["sfx_volume"] + 0.05, 0.0, 1.0)
                    if opt_sel == 3 and e.key in (K_RETURN, K_SPACE, K_ESCAPE):
                        save_config(cfg); state = options_return
                    elif e.key == K_ESCAPE:
                        save_config(cfg); state = options_return

        # UPDATE
        if state == "PLAY" and not game_over:
            ks = pygame.key.get_pressed()
            forward = (1 if ks[K_w] else 0) + (-1 if ks[K_s] else 0)
            turn    = (1 if ks[K_a] else 0) + (-1 if ks[K_d] else 0)  # A/D como pediste (natural)
            run_key = ks[K_LSHIFT]
            player.move_update(dt, forward, turn, run_key)

            anim_accum += dt
            while anim_accum >= anim_dt:
                player.anim_update(anim_dt); assassin.anim_update(anim_dt)
                for k in keys: k.update(anim_dt)
                anim_accum -= anim_dt

            # pickups
            for k in keys:
                if not k.collected and dist_xz(player.pos, k.pos) <= KEY_PICKUP_RADIUS:
                    k.collected = True; keys_collected += 1

            # IA + colisión
            assassin.ai_update(dt, tuple(player.pos), run_key)
            if dist_xz(player.pos, assassin.pos) <= (PLAYER_RADIUS+ASSASSIN_RADIUS) or \
               dist_xz(player.pos, assassin.pos) <= ASSASSIN_HIT_RANGE:
                game_over = True; win = False

            # Casa + llaves
            if house.inside_entry(player.pos):
                if keys_collected >= REQUIRED_KEYS:
                    game_over = True; win = True
                elif toast_timer <= 0.0:
                    toast_text = f"Faltan {REQUIRED_KEYS - keys_collected} llaves"; toast_timer = 1.5

            time_left = max(0.0, time_left - dt)

        if 'toast_timer' in locals() and toast_timer > 0.0:
            toast_timer = max(0.0, toast_timer - dt)

        # RENDER
        glClear(GL_COLOR_BUFFER_BIT | GL_DEPTH_BUFFER_BIT)
        set_ambient_brightness(cfg["brightness"])

        if state == "MENU":
            draw_sky_overlay(brightness=cfg["brightness"])
            draw_vignette(0.26)
            draw_menu_list(
                "Juego de Escape",
                ["Jugar", "Opciones", "Salir"],
                menu_sel,
                subtitle="W/S o ↑/↓ para mover  •  Enter para seleccionar"
            )
            if intro_alpha > 0.0:
                # cortina de entrada sutil
                vp = pygame.display.get_surface().get_size()
                glDisable(GL_LIGHTING); glEnable(GL_BLEND); glBlendFunc(GL_SRC_ALPHA, GL_ONE_MINUS_SRC_ALPHA)
                _w,_h = vp
                from render_utils import _push_ortho, _pop_ortho
                _push_ortho()
                glColor4f(0,0,0,intro_alpha*0.8)
                glBegin(GL_QUADS); glVertex2f(0,0); glVertex2f(_w,0); glVertex2f(_w,_h); glVertex2f(0,_h); glEnd()
                _pop_ortho(); glDisable(GL_BLEND)

        else:
            draw_sky_overlay(brightness=cfg["brightness"])
            apply_camera(tuple(player.pos) if player else (0,0,0), player.yaw if player else 0.0)
            draw_textured_ground(WORLD_HALF, grass_tex, repeat=72)
            house.draw()
            for t in trees: t.draw(scene_t)
            if keys:
                for k in keys:
                    if not k.collected: k.draw()
            if player:   draw_blob_shadow(player.pos[0],   player.pos[2], radius=0.70, alpha=0.45)
            if assassin: draw_blob_shadow(assassin.pos[0], assassin.pos[2], radius=0.70, alpha=0.45)
            if player:
                update_flashlight(player.pos, player.yaw, flashlight_on)
                player.draw(with_knife=False)
            if assassin:
                assassin.draw()

            if state == "PLAY":
                if keys_collected >= REQUIRED_KEYS and not game_over:
                    dx = house.x - player.pos[0]; dz = house.z - player.pos[2]
                    want_yaw = math.degrees(math.atan2(dx, dz))
                    angle_delta = (want_yaw - player.yaw + 540.0) % 360.0 - 180.0
                    draw_compass_mini(angle_deg=angle_delta, screen_pos=(0.88, 0.16), r=36)

                backend = assassin.brain.backend_name() if assassin else "Julia"
                ai_state = assassin.ai_state() if assassin else ""
                state_text = "En juego" if not game_over else ("GANASTE" if win else "GAME OVER")
                draw_hud(None, None, time_left, keys_collected, REQUIRED_KEYS,
                         state_text if not game_over else "GAME OVER",
                         backend, sprint_text=player.sprint_status_text() if player else "", ai_state=ai_state)

                if not game_over and player:
                    draw_key_slots(keys_collected, REQUIRED_KEYS, y=76)
                    draw_sprint_bar(player.sprint_fraction(), player.cooldown_fraction(), player.is_sprinting(),
                                    x=16, y=72, w=260, h=14)

                if game_over:
                    draw_center_banner("GANASTE" if win else "GAME OVER", win, WIN_W, WIN_H)

                if toast_timer > 0.0:
                    draw_text2d(toast_text, WIN_W//2, int(WIN_H*0.82), size=26, color=(1.0,0.86,0.47), align="center")

            if state == "PAUSE":
                draw_vignette(0.40)
                draw_menu_list("Pausa", ["Reanudar", "Opciones", "Salir a Título"], pause_sel)

            if state == "OPTIONS":
                draw_vignette(0.36)
                draw_options_panel(cfg["turn_factor"], cfg["brightness"], cfg["sfx_volume"], opt_sel)

        pygame.display.flip()

    save_config(cfg)
    pygame.quit()

if __name__ == "__main__":
    main()
