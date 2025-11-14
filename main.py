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
    glClear, GL_COLOR_BUFFER_BIT, GL_DEPTH_BUFFER_BIT,   # ← falta glClear y sus flags
    glDisable, glEnable, glBlendFunc,                    # usado en fades/HUD
    glBegin, glEnd, glVertex2f, GL_QUADS,                # quad de fade
    glColor4f,                                           # color en overlays
    glFogf, GL_FOG_DENSITY,                              # niebla dinámica
    GL_BLEND, GL_SRC_ALPHA, GL_ONE_MINUS_SRC_ALPHA,      # blending
    GL_LIGHTING                                          # activar/desactivar luz
)

from render_utils import (
    setup_gl, setup_projection, create_procedural_grass, draw_textured_ground,
    draw_menu_list, draw_options_panel, draw_sky_overlay, draw_moon_and_stars,
    draw_vignette, draw_compass_mini, draw_hud, draw_key_slots, draw_center_banner,
    update_flashlight, draw_blob_shadow, _push_ortho, _pop_ortho,
    ParticleSystem, env_brightness_and_fog, set_ambient_brightness,
    apply_camera,                      # ya añadido antes
    draw_sprint_bar                    # ← añade esto
)

from game_core import (
    WORLD_HALF, TREE_COUNT, TREE_SEED, ROUND_TIME,
    Character, Assassin, RigOBJ, make_forest, make_keys_grid,
    dist_xz, KEY_PICKUP_RADIUS, PLAYER_RADIUS, ASSASSIN_RADIUS, ASSASSIN_HIT_RANGE,
    OBJMesh, set_key_model, make_house, PLAYER_TURN_RATE,
    set_tree_model, set_house_model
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
# --- PATCH C2.2: main.py (catálogo de skins) ---
SKINS = ["Stickman", "Groot", "Gentleman", "Link"]


# --- PATCH C2.1: main.py (amplía CFG_DEFAULT) ---
CFG_DEFAULT = {
    "turn_factor": 1.00,
    "brightness": 1.08,
    "sfx_volume": 0.80,
    "player_skin": "Stickman"   # NUEVO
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
        # --- PATCH C2.3: main.py (en load_config, al final del try/except) ---
    cfg["player_skin"] = cfg.get("player_skin", CFG_DEFAULT["player_skin"])

    return cfg

def save_config(cfg):
    try:
        with open(CONFIG_PATH, "w", encoding="utf-8") as f:
            json.dump(cfg, f, indent=2)
    except Exception:
        pass

# --- PATCH C1: main.py (añadir arriba, antes de main()) ---
class Audio:
    def __init__(self, base):
        self.base = Path(base)
        self.sfx = {}
        self.music_loaded = False

    def _load(self, name, file):
        try:
            snd = pygame.mixer.Sound(str(self.base / file))
            self.sfx[name] = snd
        except Exception:
            pass

    def init(self):
        try:
            pygame.mixer.pre_init(44100, -16, 2, 512)
            pygame.mixer.init()
        except Exception:
            return
        # SFX esperados
        self._load("step",      "step_soft.wav")
        self._load("step_run",  "step_fast.wav")  # si no existe, usaremos alias
        self._load("key",       "key_pick.wav")
        self._load("win",       "win_echo.wav")
        self._load("lose",      "lose_hit.wav")
        # alias si no hay step_run
        if "step_run" not in self.sfx and "step" in self.sfx:
            self.sfx["step_run"] = self.sfx["step"]

    def play(self, name, volume=0.6):
        s = self.sfx.get(name)
        if not s: return
        s.set_volume(max(0.0, min(1.0, volume)))
        s.play()

    def music(self, file, volume=0.35, loop=True):
        try:
            pygame.mixer.music.load(str(self.base / file))
            pygame.mixer.music.set_volume(volume)
            pygame.mixer.music.play(-1 if loop else 0)
            self.music_loaded = True
        except Exception:
            self.music_loaded = False

    def music_stop(self):
        try: pygame.mixer.music.stop()
        except: pass


def main():
    pygame.init()
    pygame.display.set_caption("juego_agentes")

    # Atributos GL (MSAA/Depth/DoubleBuffer)
    try:
        pygame.display.gl_set_attribute(pygame.GL_MULTISAMPLEBUFFERS, 1)
        pygame.display.gl_set_attribute(pygame.GL_MULTISAMPLESAMPLES, 4)
        pygame.display.gl_set_attribute(pygame.GL_DEPTH_SIZE, 24)
        pygame.display.gl_set_attribute(pygame.GL_DOUBLEBUFFER, 1)
    except Exception:
        pass

    pygame.display.set_mode((WIN_W, WIN_H), DOUBLEBUF | OPENGL)
    clock = pygame.time.Clock()

    # OpenGL base
    setup_gl()
    setup_projection(WIN_W, WIN_H)

    # Config
    cfg = load_config()
    cfg["player_skin"] = cfg.get("player_skin", CFG_DEFAULT.get("player_skin", "Stickman"))

    # Audio
    audio = Audio(ROOT / "assets" / "sfx")
    audio.init()
    audio.music("music_ambient.ogg", volume=0.30)  # si no existe, no suena y no truena

    # Assets de escenario (textures & OBJ opcionales)
    grass_tex = create_procedural_grass(tile=256)

    # Clave (llave .obj) opcional
    try:
        key_path = (ROOT / "assets" / "props" / "Key.obj")
        if key_path.exists():
            set_key_model(OBJMesh(str(key_path)), target_height=0.5)
        else:
            set_key_model(None)
    except Exception:
        set_key_model(None)

    # Árbol / Casa como OBJ (con fallback procedural)
    try:
        tree_path  = (ROOT / "assets" / "props" / "Tree_A.obj")
        house_path = (ROOT / "assets" / "props" / "House.obj")
        set_tree_model(OBJMesh(str(tree_path))  if tree_path.exists()  else None,  target_height=4.8)
        set_house_model(OBJMesh(str(house_path)) if house_path.exists() else None, target_height=2.6)
    except Exception:
        set_tree_model(None)
        set_house_model(None)

    # Mundo procedural base
    trees = make_forest(TREE_SEED, TREE_COUNT)
    house = make_house(WORLD_HALF)

    # Rigs (player según skin; enemigo fijo Hellboy)
    player_dir = str((ROOT / "assets" / "player" / cfg["player_skin"]).resolve())
    enemy_dir  = str((ROOT / "assets" / "enemy").resolve())
    rig_player = RigOBJ(player_dir, target_height=1.8, orient_fix=ORIENT_FIX_PLAYER, tint=(1,1,1))
    rig_enemy  = RigOBJ(enemy_dir,  target_height=1.8, orient_fix=ORIENT_FIX_ENEMY,  tint=(1,1,1))

    # Partículas
    particles = ParticleSystem()

    # Estado de ronda
    player = None
    assassin = None
    keys = []
    time_left = ROUND_TIME
    keys_collected = 0
    game_over = False
    win = False
    flashlight_on = False

    step_timer = 0.0
    scene_t = 0.0
    anim_accum = 0.0
    anim_dt = 1.0 / ANIM_FPS
    toast_text = ""
    toast_timer = 0.0

    def start_round():
        nonlocal player, assassin, keys, time_left, keys_collected, game_over, win, flashlight_on, step_timer, anim_accum, toast_timer
        player = Character(pos=(0.0, 0.0, 0.0), yaw=0.0, rig=rig_player)
        player.turn_rate = PLAYER_TURN_RATE * cfg["turn_factor"]
        assassin = Assassin(pos=(6.0, 0.0, -6.0), yaw=180.0, jl_file=str(ROOT / "ai" / "asesino.jl"), rig=rig_enemy)
        keys = make_keys_grid()
        time_left = ROUND_TIME
        keys_collected = 0
        game_over = False
        win = False
        flashlight_on = False
        step_timer = 0.0
        anim_accum = 0.0
        toast_timer = 0.0
        if not audio.music_loaded:
            audio.music("music_ambient.ogg", volume=0.30)

    # Máquina de estados UI
    state = "MENU"  # MENU | PLAY | PAUSE | OPTIONS
    menu_sel = 0
    pause_sel = 0
    opt_sel = 0
    options_return = "MENU"

    # Fades
    intro_alpha = 1.0
    state_fade = 0.0

    running = True
    while running:
        dt = clock.tick(RENDER_FPS) / 1000.0
        dt = min(dt, 1/30)
        scene_t += dt
        if intro_alpha > 0.0:
            intro_alpha = max(0.0, intro_alpha - dt * 0.6)

        # Input
        for e in pygame.event.get():
            if e.type == QUIT:
                running = False

            elif e.type == KEYDOWN:
                if state == "MENU":
                    if e.key in (K_UP, K_w):   menu_sel = (menu_sel - 1) % 3
                    if e.key in (K_DOWN, K_s): menu_sel = (menu_sel + 1) % 3
                    if e.key in (K_RETURN, K_SPACE):
                        if menu_sel == 0:
                            start_round(); state = "PLAY"; state_fade = 1.0
                        elif menu_sel == 1:
                            options_return = "MENU"; opt_sel = 0; state = "OPTIONS"; state_fade = 1.0
                        elif menu_sel == 2:
                            running = False
                    if e.key == K_ESCAPE:
                        running = False

                elif state == "PLAY":
                    if e.key == K_ESCAPE: state = "PAUSE"; state_fade = 1.0
                    elif e.key == K_f:    flashlight_on = not flashlight_on

                elif state == "PAUSE":
                    if e.key in (K_UP, K_w):   pause_sel = (pause_sel - 1) % 3
                    if e.key in (K_DOWN, K_s): pause_sel = (pause_sel + 1) % 3
                    if e.key in (K_RETURN, K_SPACE):
                        if pause_sel == 0:
                            state = "PLAY"; state_fade = 1.0
                        elif pause_sel == 1:
                            options_return = "PAUSE"; opt_sel = 0; state = "OPTIONS"; state_fade = 1.0
                        elif pause_sel == 2:
                            state = "MENU"; state_fade = 1.0
                    if e.key == K_ESCAPE:
                        state = "PLAY"; state_fade = 1.0

                elif state == "OPTIONS":
                    # Navegación (5 items: 0..4)
                    if e.key in (K_UP, K_w):   opt_sel = (opt_sel - 1) % 5
                    if e.key in (K_DOWN, K_s): opt_sel = (opt_sel + 1) % 5
                    # Ajustes según fila seleccionada
                    if opt_sel == 0:
                        if e.key == K_LEFT:  cfg["turn_factor"] = _clamp(cfg["turn_factor"] - 0.05, 0.5, 2.0)
                        if e.key == K_RIGHT: cfg["turn_factor"] = _clamp(cfg["turn_factor"] + 0.05, 0.5, 2.0)
                        if player is not None:
                            player.turn_rate = PLAYER_TURN_RATE * cfg["turn_factor"]
                    elif opt_sel == 1:
                        if e.key == K_LEFT:  cfg["brightness"] = _clamp(cfg["brightness"] - 0.05, 0.8, 1.3)
                        if e.key == K_RIGHT: cfg["brightness"] = _clamp(cfg["brightness"] + 0.05, 0.8, 1.3)
                    elif opt_sel == 2:
                        if e.key == K_LEFT:  cfg["sfx_volume"] = _clamp(cfg["sfx_volume"] - 0.05, 0.0, 1.0)
                        if e.key == K_RIGHT: cfg["sfx_volume"] = _clamp(cfg["sfx_volume"] + 0.05, 0.0, 1.0)
                    elif opt_sel == 3:
                        # Selector de personaje
                        cur = cfg.get("player_skin", SKINS[0])
                        idx = SKINS.index(cur) if cur in SKINS else 0
                        if e.key == K_LEFT:  idx = (idx - 1) % len(SKINS)
                        if e.key == K_RIGHT: idx = (idx + 1) % len(SKINS)
                        cfg["player_skin"] = SKINS[idx]
                    # Volver / Guardar
                    if opt_sel == 4 and e.key in (K_RETURN, K_SPACE, K_ESCAPE):
                        save_config(cfg)
                        state = options_return
                        state_fade = 1.0
                    elif e.key == K_ESCAPE:
                        save_config(cfg); state = options_return; state_fade = 1.0

        # UPDATE
        if state == "PLAY" and not game_over:
            ks = pygame.key.get_pressed()
            forward = (1 if ks[K_w] else 0) + (-1 if ks[K_s] else 0)
            turn    = (1 if ks[K_a] else 0) + (-1 if ks[K_d] else 0)
            run_key = ks[K_LSHIFT]

            # Movimiento (tu lógica interna de Character)
            player.move_update(dt, forward, turn, run_key)

            # Pasos (ritmo + volumen)
            moving = (abs(player.speed) > 0.25)
            step_rate = 0.42 if not player.is_sprinting() else 0.25
            step_timer += dt
            if moving and step_timer >= step_rate:
                step_timer = 0.0
                vol = (0.55 if not player.is_sprinting() else 0.70) * cfg["sfx_volume"]
                audio.play("step_run" if player.is_sprinting() else "step", volume=vol)
                particles.spawn_dust((player.pos[0], 0.05, player.pos[2]),
                                     amount=6 if not player.is_sprinting() else 12)

            # Animaciones (player/assassin/keys)
            anim_accum += dt
            while anim_accum >= anim_dt:
                player.anim_update(anim_dt)
                assassin.anim_update(anim_dt)
                for k in keys: k.update(anim_dt)
                anim_accum -= anim_dt

            # Pickups de llaves
            for k in keys:
                if not k.collected and dist_xz(player.pos, k.pos) <= KEY_PICKUP_RADIUS:
                    k.collected = True
                    keys_collected += 1
                    audio.play("key", volume=0.75 * cfg["sfx_volume"])
                    particles.spawn_glow_burst(k.pos, amount=18)

            # IA del asesino
            assassin.ai_update(dt, tuple(player.pos), run_key)

            # Colisiones / fin
            distA = dist_xz(player.pos, assassin.pos)
            if distA <= (PLAYER_RADIUS + ASSASSIN_RADIUS) or distA <= ASSASSIN_HIT_RANGE:
                game_over = True; win = False
                audio.play("lose", volume=0.85 * cfg["sfx_volume"])

            # Casa
            if house.inside_entry(player.pos):
                if keys_collected >= REQUIRED_KEYS:
                    game_over = True; win = True
                    audio.play("win", volume=0.85 * cfg["sfx_volume"])
                elif toast_timer <= 0.0:
                    toast_text = f"Faltan {REQUIRED_KEYS - keys_collected} llaves"
                    toast_timer = 1.4

            # Tiempo
            time_left = max(0.0, time_left - dt)

            # Partículas
            particles.update(dt)

        if toast_timer > 0.0:
            toast_timer = max(0.0, toast_timer - dt)

        if state_fade > 0.0:
            state_fade = max(0.0, state_fade - dt * 1.8)

        # RENDER
        glClear(GL_COLOR_BUFFER_BIT | GL_DEPTH_BUFFER_BIT)

        # Brillo y niebla dinámicos
        dyn_bright, dyn_fog = env_brightness_and_fog(scene_t)
        set_ambient_brightness(cfg["brightness"] * dyn_bright)
        glFogf(GL_FOG_DENSITY, float(dyn_fog))

        if state == "MENU":
            draw_sky_overlay(brightness=cfg["brightness"] * dyn_bright)
            draw_moon_and_stars(scene_t)
            draw_vignette(0.26)
            draw_menu_list(
                "Juego de Escape",
                ["Jugar", "Opciones", "Salir"],
                menu_sel,
                subtitle="W/S o ↑/↓ para mover  •  Enter para seleccionar"
            )
            if intro_alpha > 0.0:
                glDisable(GL_LIGHTING); glEnable(GL_BLEND); glBlendFunc(GL_SRC_ALPHA, GL_ONE_MINUS_SRC_ALPHA)
                _push_ortho()
                glColor4f(0, 0, 0, intro_alpha * 0.8)
                glBegin(GL_QUADS)
                glVertex2f(0, 0); glVertex2f(WIN_W, 0); glVertex2f(WIN_W, WIN_H); glVertex2f(0, WIN_H)
                glEnd()
                _pop_ortho(); glDisable(GL_BLEND)

        else:
            draw_sky_overlay(brightness=cfg["brightness"] * dyn_bright)
            draw_moon_and_stars(scene_t)

            # Cámara y mundo
            apply_camera(tuple(player.pos) if player else (0,0,0), player.yaw if player else 0.0)
            draw_textured_ground(WORLD_HALF, grass_tex, repeat=72)

            house.draw()
            for t in trees: t.draw(scene_t)

            for k in keys:
                if not k.collected: k.draw()

            if player:   draw_blob_shadow(player.pos[0],   player.pos[2], radius=0.70, alpha=0.45)
            if assassin: draw_blob_shadow(assassin.pos[0], assassin.pos[2], radius=0.70, alpha=0.45)

            if player:
                update_flashlight(player.pos, player.yaw, flashlight_on)
                player.draw(with_knife=False)
            if assassin:
                assassin.draw()

            particles.draw()

            # HUD / Estados UI
            if state == "PLAY":
                if keys_collected >= REQUIRED_KEYS and not game_over and player:
                    dx = house.x - player.pos[0]; dz = house.z - player.pos[2]
                    want_yaw = math.degrees(math.atan2(dx, dz))
                    angle_delta = (want_yaw - player.yaw + 540.0) % 360.0 - 180.0
                    draw_compass_mini(angle_deg=angle_delta, screen_pos=(0.88, 0.16), r=36)

                backend = assassin.brain.backend_name() if assassin else "Julia"
                ai_state = assassin.ai_state() if assassin else ""

                state_text = "En juego" if not game_over else ("GANASTE" if win else "GAME OVER")
                draw_hud(None, None, time_left, keys_collected, REQUIRED_KEYS,
                         state_text if not game_over else "GAME OVER",
                         backend,
                         sprint_text=player.sprint_status_text() if player else "",
                         ai_state=ai_state)

                if not game_over and player:
                    draw_key_slots(keys_collected, REQUIRED_KEYS, y=76)
                    draw_sprint_bar(player.sprint_fraction(), player.cooldown_fraction(), player.is_sprinting(),
                                    x=16, y=72, w=260, h=14)

                if game_over:
                    draw_center_banner("GANASTE" if win else "GAME OVER", win, WIN_W, WIN_H)

                if toast_timer > 0.0:
                    draw_text2d(toast_text, WIN_W // 2, int(WIN_H * 0.82), size=26, color=(1.0, 0.86, 0.47), align="center")

            if state == "PAUSE":
                draw_vignette(0.40)
                draw_menu_list("Pausa", ["Reanudar", "Opciones", "Salir a Título"], pause_sel)

            if state == "OPTIONS":
                draw_vignette(0.36)
                draw_options_panel(cfg["turn_factor"], cfg["brightness"], cfg["sfx_volume"], opt_sel, cfg["player_skin"])

        # Fade de cambio de estado
        if state_fade > 0.0:
            glDisable(GL_LIGHTING); glEnable(GL_BLEND); glBlendFunc(GL_SRC_ALPHA, GL_ONE_MINUS_SRC_ALPHA)
            _push_ortho()
            glColor4f(0, 0, 0, state_fade * 0.5)
            glBegin(GL_QUADS)
            glVertex2f(0, 0); glVertex2f(WIN_W, 0); glVertex2f(WIN_W, WIN_H); glVertex2f(0, WIN_H)
            glEnd()
            _pop_ortho(); glDisable(GL_BLEND)

        pygame.display.flip()

    save_config(cfg)
    audio.music_stop()
    pygame.quit()


if __name__ == "__main__":
    main()
