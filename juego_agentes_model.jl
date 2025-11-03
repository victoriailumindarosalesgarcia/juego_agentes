using Agents, Random
using StaticArrays: SVector # Para movimiento 3D continuo

# --- Agentes y Objetos en Julia ---
@agent struct Asesino(ContinuousAgent{3, Float64}) # Posición (x, y, z)
    # Propiedades del Asesino
    estado::Symbol # :Patrullando, :Persiguiendo
    velocidad::Float64
end

# Llave: Agente pasivo que existe en el mundo
@agent struct Llave(ContinuousAgent{3, Float64})
    # La posición ya la define ContinuousAgent
    recogida::Bool = false
end


# --- Lógica de Movimiento del Asesino (Persecución) ---
function agent_step!(asesino::Asesino, model)
    # 1. Obtener la posición del Jugador (enviada por Python a model.properties)
    jugador_pos = model.jugador_pos # Esperamos que Python envíe [x, y, z]

    # 2. Calcular la dirección (vector del Asesino al Jugador)
    diff = jugador_pos .- asesino.pos

    # 3. Normalizar y establecer la velocidad (Cálculo simple de Persecución)
    dist = sqrt(sum(diff .^ 2))
    
    if dist > 0.5 # Si está lejos, persigue
        dir_vector = diff ./ dist # Vector unitario
        
        # Simula un movimiento, similar a como lo hace el Stickman en Python
        target_vel = asesino.velocidad # Usa su velocidad base
        
        # En Agents.jl para ContinuousSpace, movemos por la velocidad
        asesino.vel = SVector{3, Float64}(dir_vector .* target_vel) 
    else
        # Si está muy cerca, se detiene o ataca
        asesino.vel = SVector{3, Float64}(0.0, 0.0, 0.0)
    end
    
    move_agent!(asesino, model, 1.0) # El '1.0' es el factor de tiempo, puede ser 0.1, etc.
end


# --- Lógica de recolección de Llaves (En el modelo, no en el agente) ---
function model_step!(model)
    # Aquí es donde el Jugador (pos. conocida) interactúa con las Llaves
    
    if !haskey(model.properties, :jugador_pos) # Si Python aún no ha enviado la posición, salir
        return
    end

    jugador_pos = model.jugador_pos
    recolectado = Int64[] # IDs de las llaves a eliminar
    col_radio_sq = 0.8^2
    
    for agente in allagents(model)
        if agente isa Llave && !agente.recogida
            # Calcular distancia 3D al Jugador
            diff = jugador_pos .- agente.pos
            dist_sq = sum(diff .^ 2)
            
            if dist_sq < col_radio_sq
                push!(recolectado, agente.id)
            end
        end
    end
    
    # Eliminar las llaves que fueron recolectadas
    for id in recolectado
        kill_agent!(model[id], model)
    end
end


function initialize_model(num_llaves=4)
    # Usaremos 3 dimensiones (x, y, z)
    space = ContinuousSpace((50.0, 50.0, 50.0); periodic = false)
    rng = Random.MersenneTwister(123)

    model = StandardABM(Union{Asesino, Llave}, space;
        agent_step! = agent_step!,
        model_step! = model_step!,
        properties = Dict(:jugador_pos => SVector{3, Float64}(0.0, 0.0, 0.0)),
        rng = rng
    )

    # 1. Añadir al Asesino
    add_agent!(SVector{3, Float64}(40.0, 1.0, 40.0), Asesino, model; 
               velocidad = 1.5, estado = :Patrullando)

    # 2. Añadir las Llaves (ejemplo)
    for i in 1:num_llaves
        pos = SVector{3, Float64}(rand(rng, -15:15), 0.5, rand(rng, -15:15))
        add_agent!(pos, Llave, model)
    end

    return model
end