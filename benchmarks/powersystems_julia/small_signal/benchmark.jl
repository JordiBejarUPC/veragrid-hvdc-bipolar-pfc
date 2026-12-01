using DelimitedFiles
using LinearAlgebra
using Logging
using PowerSystems
using PowerSystemCaseBuilder
using PowerSimulationsDynamics

include(joinpath(@__DIR__, "..", "initialize_limited_wecc.jl"))

"""Write the reactive sharing chosen by the limited power flow in system per unit."""
function write_wecc_dispatch(system::System, directory::String)::Nothing
    PowerSystems.with_units_base(system, PowerSystems.UnitSystem.SYSTEM_BASE) do
        open(joinpath(directory, "wecc_240_julia_dispatch.csv"), "w") do stream
            println(stream, "name,Q")
            for generator in get_components(Generator, system)
                println(stream, join((get_name(generator), get_reactive_power(generator)), ','))
            end
        end
    end
    return nothing
end

"""
    benchmark_case(name, output)

Initialize a residual model once, then time a first analysis and five repeated
analyses on the same operating point. Save the independently computed modes.
"""
function benchmark_case(name::String, output::IO, directory::String)::Nothing
    started::UInt64 = time_ns()
    if name == "2_bus"
        system = build_system(PSIDSystems, "OMIB System")
    elseif name == "3_bus"
        system = build_system(PSIDSystems, "Three Bus Dynamic data Example System")
    elseif name == "ieee9"
        system = build_system(PSIDTestSystems, "psid_test_ieee_9bus")
    else
        system = build_system(PSIDSystems, "WECC 240 Bus"; runchecks=false)
    end
    # Match the saved RMS references for the two cases with standard loads.
    if name in ("ieee9", "wecc_240")
        for load in get_components(StandardLoad, system)
            transform_load_to_constant_impedance(load)
        end
    else
        nothing
    end
    mktempdir() do scratch
        if name == "wecc_240"
            simulation = initialize_limited_wecc(system, scratch)
        else
            simulation = Simulation(ResidualModel, system, scratch, (0.0, 2.0);
                                    console_level=Logging.Error)
        end
        setup_seconds::Float64 = (time_ns() - started) / 1e9
        if name == "wecc_240"
            write_wecc_dispatch(system, directory)
        else
            nothing
        end
        # The first analysis warms the solver and is recorded separately.
        for repetition in 0:5
            analysis_started::UInt64 = time_ns()
            result = small_signal_analysis(simulation)
            analysis_seconds::Float64 = (time_ns() - analysis_started) / 1e9
            modes = result.eigenvalues
            all(isfinite, modes) || error("Nonfinite modes for $name")
            println(output, join((name, repetition, setup_seconds, analysis_seconds, length(modes)), ','))
            flush(output)
            if repetition == 0
                open(joinpath(directory, name * "_julia_modes.csv"), "w") do stream
                    println(stream, "real,imag")
                    writedlm(stream, hcat(real.(modes), imag.(modes)), ',')
                end
            else
                nothing
            end
        end
    end
    println("Completed ", name)
    flush(stdout)
    return nothing
end

"""Run the four cases sequentially with one BLAS thread."""
function main(directory::String, cases::Vector{String})::Nothing
    BLAS.set_num_threads(1)
    mkpath(directory)
    open(joinpath(directory, "julia_timings.csv"), "w") do stream
        println(stream, "case,repetition,setup_seconds,analysis_seconds,mode_count")
        for name in cases
            benchmark_case(name, stream, directory)
        end
    end
    return nothing
end

main(abspath(first(ARGS)), length(ARGS) == 1 ? ["2_bus", "3_bus", "ieee9", "wecc_240"] : ARGS[2:end])
