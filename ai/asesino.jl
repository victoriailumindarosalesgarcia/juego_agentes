module AsesinoAI

export AssassinState, assassin_step!

using LinearAlgebra

mutable struct AssassinState
    pos::NTuple{3,Float64}
    yaw::Float64
    speed::Float64
end

"""
    assassin_step!(state::AssassinState, player_pos::NTuple{3,Float64}, dt::Float64; player_running=false)

Lógica principal del asesino: persigue al jugador.
"""
function assassin_step!(st::AssassinState, player_pos::NTuple{3,Float64}, dt::Float64; player_running=false)
    # Configuración
    max_speed = player_running ? 6.0 : 4.0
    accel     = 7.0
    turn_rate = 120.0

    # Dirección hacia el jugador
    dx = player_pos[1] - st.pos[1]
    dz = player_pos[3] - st.pos[3]
    want_yaw = atan(dx, dz) * (180.0 / π)
    dyaw = mod(want_yaw - st.yaw + 540.0, 360.0) - 180.0

    # Giro limitado
    max_turn = turn_rate * dt
    dyaw = clamp(dyaw, -max_turn, max_turn)
    st.yaw = mod(st.yaw + dyaw + 180.0, 360.0) - 180.0

    # Aceleración
    st.speed += accel * dt
    st.speed = clamp(st.speed, 0.0, max_speed)

    # Movimiento
    rad = st.yaw * (π / 180.0)
    vx = sin(rad) * st.speed
    vz = cos(rad) * st.speed
    st.pos = (st.pos[1] + vx * dt, st.pos[2], st.pos[3] + vz * dt)

    return st
end

# ⚙️ Wrapper compatible con PyJulia (sin el signo '!')
# Esto es lo que necesitas añadir debajo de la función anterior
assassin_step(st::AssassinState, player_pos::NTuple{3,Float64}, dt::Float64; player_running=false) =
    assassin_step!(st, player_pos, dt; player_running=player_running)

end # module