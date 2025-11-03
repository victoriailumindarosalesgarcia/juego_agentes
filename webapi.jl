include("juego_agentes_model.jl") # Importa el modelo

using Genie, Genie.Renderer.Json, Genie.Requests, HTTP
using UUIDs
using StaticArrays: SVector # Necesario para procesar la posición del jugador

sim_store = isdefined(@__MODULE__, :sim_store) ? sim_store : Dict{String, Any}()


# --- Serialización de Agentes para JSON ---
function serialize_agent(a::Asesino)
    return Dict(
        "id"       => a.id,
        "pos"      => [a.pos[1], a.pos[2], a.pos[2]], # Posición 3D
        "type"     => "Asesino",
        "velocidad" => a.velocidad
    )
end

function serialize_agent(a::Llave)
    return Dict(
        "id"    => a.id,
        "pos"   => [a.pos[1], a.pos[2], a.pos[2]], # Posición 3D
        "type"  => "Llave",
        "recogida" => a.recogida
    )
end

function gather_data(model)
    # Recolecta todos los datos para enviar a Python
    data = Dict("asesino" => nothing, "llaves" => [])
    for a in allagents(model)
        if a isa Asesino
            data["asesino"] = serialize_agent(a)
        elseif a isa Llave
            push!(data["llaves"], serialize_agent(a))
        end
    end
    return data
end


# --- Rutas del API ---

route("/simulations", method = POST) do
    # Crea la simulación (POST)
    payload = jsonpayload()
    num_llaves = haskey(payload, "num_llaves") ? Int(payload["num_llaves"]) : 4
    
    model = initialize_model(num_llaves)
    id = string(uuid1())
    sim_store[id] = model
    
    data = gather_data(model)

    json(Dict(
        "Location" => "/simulations/$id",
        "agentes"  => data
    ))
end

route("/simulations/:id", method = POST) do
    # Avanza 1 tick y actualiza la posición del jugador (POST para enviar datos)
    sim_id = payload(:id)
    if !haskey(sim_store, sim_id)
        return json(Dict("error" => "simulation not found"), status = 404)
    end
    
    model = sim_store[sim_id]
    payload = jsonpayload()
    
    # 1. Actualizar la posición del jugador en el modelo (recibida de Python)
    jugador_pos = payload["jugador_pos"] # Esperamos [x, y, z]
    model.jugador_pos = SVector{3, Float64}(jugador_pos) # Actualiza la propiedad
    
    # 2. Correr 1 tick del modelo (esto mueve al Asesino y recoge llaves)
    run!(model, 1) 
    
    # 3. Recolectar los nuevos estados
    data = gather_data(model)

    json(Dict(
        "agentes" => data
    ))
end


Genie.config.run_as_server = true
Genie.config.cors_headers["Access-Control-Allow-Origin"]  = "*"
Genie.config.cors_headers["Access-Control-Allow-Headers"] = "Content-Type"
Genie.config.cors_headers["Access-Control-Allow-Methods"] = "GET,POST,PUT,DELETE,OPTIONS"
Genie.config.cors_allowed_origins = ["*"]

# Iniciar el servidor
up()