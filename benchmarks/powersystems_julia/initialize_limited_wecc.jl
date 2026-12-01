using Logging
using PowerSystems
using PowerSimulationsDynamics

"""
    initialize_limited_wecc(system, scratch; tspan, perturbations)

Build the WECC simulation at a reactive-limited equilibrium. Use the same
load conversion and device-state refinement as PowerSimulationsDynamics.
"""
function initialize_limited_wecc(
    system::System,
    scratch::String;
    tspan::Tuple{Float64, Float64}=(0.0, 2.0),
    perturbations::Vector{<:PowerSimulationsDynamics.Perturbation}=PowerSimulationsDynamics.Perturbation[],
)::Simulation
    psd::Module = PowerSimulationsDynamics
    pf::Module = psd.PF
    solver = pf.ACPowerFlow{pf.TrustRegionACPowerFlow}(; check_reactive_power_limits=true)
    # The RMS initializer solves with constant-power loads, then initializes the
    # dynamic impedance model at the resulting bus voltages.
    set_units_base_system!(system, "SYSTEM_BASE")
    data = pf.PowerFlowData(solver, system)
    psd._transform_load_data_to_constant_power!(data)
    pf.solve_power_flow!(data) || error("Reactive-limited WECC power flow failed")
    lookup = pf.get_bus_lookup(data)
    # PowerFlows writes voltage at switched PQ buses but only redistributes
    # reactive generation at PV and reference buses. Save the clamped dispatch
    # explicitly before initializing the dynamic devices.
    for bus in get_components(ACBus, system)
        index::Int = lookup[get_number(bus)]
        if get_bustype(bus) == ACBusTypes.PV && data.bus_type[index, 1] == ACBusTypes.PQ
            pf._reactive_power_redistribution_pv(
                system, data.bus_reactive_power_injections[index, 1], bus,
                pf.DEFAULT_NR_MAX_ITER)
            println("Reactive limit enforced at bus ", get_number(bus))
        else
            nothing
        end
    end
    pf.write_power_flow_solution!(system, solver, data, pf.DEFAULT_NR_MAX_ITER)

    simulation = Simulation(ResidualModel, system; tspan=tspan,
        initial_conditions=Float64[], initialize_simulation=true,
        perturbations=perturbations, simulation_folder=scratch,
        console_level=Logging.Error, file_level=Logging.Error,
        frequency_reference=psd.ReferenceBus())
    # Keep these initialized inputs for linearization. The standard build
    # would repeat the power flow with its default reactive-limit policy.
    psd._build_inputs!(simulation)
    inputs = psd.get_simulation_inputs(simulation)
    simulation.multimachine = psd.get_global_vars_update_pointers(inputs)[psd.GLOBAL_VAR_SYS_FREQ_INDEX] != 0
    state = psd.get_flat_start(inputs)
    simulation.x0_init = state
    bus_count::Int = psd.get_bus_count(inputs)
    for bus in get_components(ACBus, system)
        index::Int = psd.get_lookup(inputs)[get_number(bus)]
        state[index] = get_magnitude(bus) * cos(get_angle(bus))
        state[index + bus_count] = get_magnitude(bus) * sin(get_angle(bus))
    end
    set_units_base_system!(system, "DEVICE_BASE")
    psd.initialize_static_injection!(inputs) == psd.BUILD_FAILED && error("WECC static initialization failed")
    psd.initialize_dynamic_injection!(state, inputs, system) == psd.BUILD_FAILED && error("WECC dynamic initialization failed")
    simulation.status = psd.check_valid_values(state, inputs)
    simulation.status == psd.BUILD_FAILED && error("Invalid WECC initialization")
    model = ResidualModel(inputs, state, psd.SimCache)
    jacobian = psd._get_jacobian(simulation)
    psd.refine_initial_condition!(simulation, model, jacobian)
    residual = similar(state)
    model(residual, zeros(length(state)), state, inputs, 0.0)
    differential = psd.get_DAE_vector(inputs)
    algebraic_max::Float64 = maximum(abs, residual[.!differential])
    differential_max::Float64 = maximum(abs, residual[differential])
    println("WECC equilibrium residuals: differential=", differential_max, ", algebraic=", algebraic_max)
    max(algebraic_max, differential_max) <= 1e-8 || error("WECC equilibrium residual exceeds 1e-8 pu")
    simulation.initialized = true
    # Attach the trip and construct IDA's problem without rerunning power flow.
    if isempty(perturbations)
        nothing
    else
        psd._build_perturbations!(simulation)
        psd._get_diffeq_problem(simulation, model, jacobian)
    end
    return simulation
end
