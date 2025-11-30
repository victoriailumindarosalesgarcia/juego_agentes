# /ai/ai_bridge.py
from __future__ import annotations
import os, math
from typing import Tuple

ASSASSIN_MAX_SPEED = 4.0
ASSASSIN_RUN_SPEED = 3.0
ASSASSIN_ACCEL     = 7.0
ASSASSIN_TURN_RATE = 120.0

def _wrap_angle_deg(a: float) -> float:
    return (a + 180.0) % 360.0 - 180.0

def _clamp(v: float, lo: float, hi: float) -> float:
    return max(lo, min(hi, v))

class AssassinBrain:
    """
    Puente con AsesinoAI (asesino.jl). Si Julia no está disponible, usa fallback Python.
    Expone:
      - step(player_pos, dt, player_running) -> (pos, yaw, speed)
      - state() -> "MOVE" | "REST"
      - backend_name() -> str
      - set_cycles(move, rest) -> bool (si está disponible en Julia)
    """
    def __init__(self, jl_file: str, init_pos=(0.0,0.0,0.0), yaw: float=0.0):
        self.available = False
        self._jl = None
        self._main = None
        self._mod = None
        self._jl_step = None         # assassin_step ó assassin_step! (como _b)
        self._jl_set_cycles = None   # set_cycles! (como _b)
        self._state_jl = None        # objeto AssassinState (persistente en Julia)
        self._state_str = "MOVE"
        self._backend = "Python (fallback)"

        # Estado espejo para fallback Python
        self._py_pos = [float(init_pos[0]), float(init_pos[1]), float(init_pos[2])]
        self._py_yaw = float(yaw)
        self._py_speed = 0.0

        if os.environ.get("DISABLE_PYJULIA", "").lower() in ("1","true","yes"):
            return

        try:
            from julia.api import Julia
            self._jl = Julia(compiled_modules=False)
            from julia import Main
            self._main = Main
            self._main.include(jl_file)
            self._mod = self._main.AsesinoAI

            # Resolver funciones
            self._jl_step = getattr(self._mod, "assassin_step", None)
            if self._jl_step is None:
                self._jl_step = getattr(self._mod, "assassin_step_b", None)
            self._jl_set_cycles = getattr(self._mod, "set_cycles_b", None)  # set_cycles!

            # Crear estado inicial en Julia
            self._state_jl = self._mod.AssassinState(tuple(self._py_pos), float(self._py_yaw), 0.0)
            self.available = self._jl_step is not None and self._state_jl is not None
            if self.available:
                self._backend = "Julia"
        except Exception:
            self.available = False
            self._backend = "Python (fallback)"

    def backend_name(self) -> str:
        return self._backend

    def state(self) -> str:
        return self._state_str

    def set_cycles(self, move_cycles: int, rest_cycles: int) -> bool:
        if not self.available or self._jl_set_cycles is None or self._state_jl is None:
            return False
        try:
            self._jl_set_cycles(self._state_jl, move_cycles=int(move_cycles), rest_cycles=int(rest_cycles))
            return True
        except Exception:
            return False

    def step(self, player_pos: Tuple[float,float,float], dt: float, player_running: bool):
        if self.available and self._jl_step is not None and self._state_jl is not None:
            # Puede devolver tupla (pos,yaw,speed,state) o el objeto mutado
            res = self._jl_step(self._state_jl,
                                tuple(float(v) for v in player_pos),
                                float(dt),
                                player_running=bool(player_running))
            # A) tupla
            if isinstance(res, tuple) and len(res) >= 3:
                pos_t = tuple(res[0]); yaw = float(res[1]); speed = float(res[2])
                if len(res) >= 4:
                    self._state_str = str(res[3])
                return (pos_t, yaw, speed)
            # B) objeto mutado
            st = res
            try:
                pos_t = tuple(st.pos); yaw = float(st.yaw); speed = float(st.speed)
                self._state_jl = st
                self._state_str = str(st.phase)
                if self._state_str.startswith("Symbol("):
                    self._state_str = self._state_str.split('"')[1]
                return (pos_t, yaw, speed)
            except Exception:
                pass  # caer al fallback

        # ------- Fallback Python (seek XZ) -------
        want_speed = ASSASSIN_RUN_SPEED if player_running else ASSASSIN_MAX_SPEED
        dx = player_pos[0] - self._py_pos[0]
        dz = player_pos[2] - self._py_pos[2]
        if dx != 0.0 or dz != 0.0:
            want_yaw = math.degrees(math.atan2(dx, dz))
            dyaw = _wrap_angle_deg(want_yaw - self._py_yaw)
            max_turn = ASSASSIN_TURN_RATE * dt
            dyaw = _clamp(dyaw, -max_turn, max_turn)
            self._py_yaw = _wrap_angle_deg(self._py_yaw + dyaw)
        self._py_speed = _clamp(self._py_speed + ASSASSIN_ACCEL * dt, 0.0, want_speed)
        r = math.radians(self._py_yaw)
        self._py_pos[0] += math.sin(r) * self._py_speed * dt
        self._py_pos[2] += math.cos(r) * self._py_speed * dt
        self._state_str = "MOVE"  # en fallback no hay REST
        return (tuple(self._py_pos), self._py_yaw, self._py_speed)
