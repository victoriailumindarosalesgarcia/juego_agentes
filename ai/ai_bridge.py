# /ai/ai_bridge.py  (reemplaza el archivo completo)
from __future__ import annotations
import os
import math
from typing import Tuple

ASSASSIN_MAX_SPEED = 4.0
ASSASSIN_RUN_SPEED = 6.0
ASSASSIN_ACCEL     = 7.0
ASSASSIN_TURN_RATE = 120.0

def _wrap_angle_deg(a: float) -> float:
    return (a + 180.0) % 360.0 - 180.0

def _clamp(v: float, lo: float, hi: float) -> float:
    return max(lo, min(hi, v))

class AssassinBrain:
    """
    Puente PyJulia → módulo AsesinoAI (asesino.jl).
    Si Julia no está disponible, usa fallback Python.
    """
    def __init__(self, jl_file: str, init_pos=(0.0,0.0,0.0), yaw: float=0.0):
        self.available = False
        self._jl = None
        self._main = None
        self._mod = None
        self._state = None
        self._jl_step = None  # función Julia resuelta (assassin_step o assassin_step_b)

        # Estado espejo para fallback Python
        self._py_pos = [float(init_pos[0]), float(init_pos[1]), float(init_pos[2])]
        self._py_yaw = float(yaw)
        self._py_speed = 0.0

        if os.environ.get("DISABLE_PYJULIA", "").lower() in ("1","true","yes"):
            return

        try:
            from julia.api import Julia
            # por Anaconda: compiled_modules=False evita UnsupportedPythonError
            self._jl = Julia(compiled_modules=False)
            from julia import Main
            self._main = Main
            self._main.include(jl_file)
            self._mod = self._main.AsesinoAI

            # Resolver nombre de la función (PyJulia puede exponer '!' como '_b')
            step_fn = getattr(self._mod, "assassin_step", None)
            if step_fn is None:
                step_fn = getattr(self._mod, "assassin_step_b", None)
            self._jl_step = step_fn

            # Estado inicial
            self._state = self._mod.AssassinState(tuple(self._py_pos), float(self._py_yaw), 0.0)
            self.available = self._jl_step is not None
        except Exception:
            # No cortar la ejecución: fallback Python
            self.available = False

    def backend_name(self) -> str:
        return "Julia" if self.available else "Python (fallback)"

    def step(self, player_pos: Tuple[float,float,float], dt: float, player_running: bool):
        if self.available and self._jl_step is not None:
            # Llamada Julia: retorna AssassinState nuevo
            self._state = self._jl_step(
                self._state,
                tuple(float(v) for v in player_pos),
                float(dt),
                player_running=bool(player_running)
            )
            pos_t = tuple(self._state.pos)  # NTuple{3,Float64}
            yaw = float(self._state.yaw)
            speed = float(self._state.speed)
            return (pos_t, yaw, speed)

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
        return (tuple(self._py_pos), self._py_yaw, self._py_speed)