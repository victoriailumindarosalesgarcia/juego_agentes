module AsesinoAI

export AssassinState, assassin_step!, assassin_step, MOVE_CYCLES, REST_CYCLES, set_cycles!

using LinearAlgebra

# -------------------- Config por defecto (ciclos) --------------------
const MOVE_CYCLES::Int = 5
const REST_CYCLES::Int = 2

# -------------------- Estado del asesino -----------------------------
mutable struct AssassinState
    pos::NTuple{3,Float64}
    yaw::Float64
    speed::Float64
    phase::Symbol        # :MOVE | :REST
    c_move::Int
    c_rest::Int
end

# -------------------- Utilidades numéricas ---------------------------
deg2rad(x) = x * (pi/180)
wrap_angle_deg(a) = (a + 180) % 360 - 180
clamp(v, lo, hi) = max(lo, min(hi, v))

function yaw_to_vec(yaw_deg::Float64)
    r = deg2rad(yaw_deg)
    return (sin(r), cos(r))
end

# -------------------- Parámetros de movimiento -----------------------
const TURN_RATE  = 120.0   # deg/s
const ACCEL      = 7.0     # u/s^2
const MAX_SPEED  = 10.0     # u/s (caminar)
const WORLD_HALF = 40.0

# -------------------- API de estado ---------------------------------
function AssassinState(init_pos::NTuple{3,Float64}, yaw::Float64, speed::Float64=0.0)
    AssassinState(init_pos, yaw, speed, :MOVE, 0, 0)
end

"""
    set_cycles!(st; move_cycles::Int=MOVE_CYCLES, rest_cycles::Int=REST_CYCLES)

Permite ajustar los ciclos MOVE/REST en caliente.
"""
function set_cycles!(st::AssassinState; move_cycles::Int=MOVE_CYCLES, rest_cycles::Int=REST_CYCLES)
    # Guardamos en c_move/c_rest "topes" de cuenta (se reinician en step!)
    st.c_move = -abs(move_cycles)   # valores negativos marcan "tope" interno
    st.c_rest = -abs(rest_cycles)
    return st
end

# -------------------- Lógica MOVE/REST -------------------------------
"""
Mutante: actualiza `st` en sitio. MOVE x5 → REST x2 → repetir.
- En REST: no avanza ni gira (mantiene pos/yaw).
- Retorna el mismo `st` (por conveniencia).
"""
function assassin_step!(st::AssassinState, player_pos::NTuple{3,Float64}, dt::Float64; player_running::Bool=false)
    # Si c_move/c_rest son 0 (no configurados), usa defaults
    move_top = (st.c_move < 0 ? -st.c_move : MOVE_CYCLES)
    rest_top = (st.c_rest < 0 ? -st.c_rest : REST_CYCLES)

    if st.phase === :MOVE
        # perseguir con giro limitado y aceleración
        tx, _, tz = player_pos
        dx = tx - st.pos[1]
        dz = tz - st.pos[3]
        desired_yaw = atan(dx, dz) * 180 / pi
        dyaw = wrap_angle_deg(desired_yaw - st.yaw)
        max_turn = TURN_RATE * dt
        dyaw = clamp(dyaw, -max_turn, max_turn)
        st.yaw = wrap_angle_deg(st.yaw + dyaw)

        # acelerar
        if st.speed < MAX_SPEED
            st.speed = min(MAX_SPEED, st.speed + ACCEL * dt)
        end

        # avanzar
        sx, cz = yaw_to_vec(st.yaw)
        nx = st.pos[1] + sx * st.speed * dt
        nz = st.pos[3] + cz * st.speed * dt
        nx = clamp(nx, -WORLD_HALF+1.5, WORLD_HALF-1.5)
        nz = clamp(nz, -WORLD_HALF+1.5, WORLD_HALF-1.5)
        st.pos = (nx, st.pos[2], nz)

        # contar ciclo
        st.c_move = (st.c_move == 0 ? 1 : st.c_move + 1)
        if st.c_move >= move_top
            st.phase = :REST
            st.c_move = 0
            st.c_rest = 0
        end

    elseif st.phase === :REST
        # reposo: no mueve ni gira
        st.speed = 0.0

        st.c_rest = (st.c_rest == 0 ? 1 : st.c_rest + 1)
        if st.c_rest >= rest_top
            st.phase = :MOVE
            st.c_move = 0
            st.c_rest = 0
        end
    end

    return st
end

# ------------ Wrapper: devuelve tupla para el bridge Python -------------
"""
    assassin_step(st, player_pos, dt; player_running=false) -> (pos, yaw, speed, state)

Envuelve `assassin_step!` y retorna una tupla amigable para PyJulia:
- `pos::NTuple{3,Float64}`
- `yaw::Float64`
- `speed::Float64`
- `state::String`  # "MOVE" o "REST"
"""
function assassin_step(st::AssassinState, player_pos::NTuple{3,Float64}, dt::Float64; player_running=false)
    assassin_step!(st, player_pos, dt; player_running=player_running)
    return (st.pos, st.yaw, st.speed, String(st.phase))
end

end # module
