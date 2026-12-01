# Tight Julia references for the five-second upstream convergence study.
include(joinpath(@__DIR__, "..", "..", "..", "power systems julia", "src", "dynamic_analysis.jl"))
using PowerSystemCaseBuilder
using LinearAlgebra
include(joinpath(@__DIR__, "initialize_limited_wecc.jl"))

"""Solve a fresh reactive-limited WECC case and return whether IDA completed."""
function convergence_reference(output::String, name::String, atol::Float64, rtol::Float64, step::Float64)::Bool
    println("Starting Julia $name")
    flush(stdout)
    started = time_ns()
    sys = build_system(PSIDSystems, "WECC 240 Bus"; runchecks=false)
    for load in get_components(PowerSystems.StandardLoad, sys)
        transform_load_to_constant_impedance(load)
    end
    event = BranchTrip(1.0, Line, "CORONADO    -1101-PALOVRDE    -1401-i_10")
    setup = (time_ns()-started)/1e9
    directory = mktempdir()
    try
        started = time_ns()
        simulation = initialize_limited_wecc(sys, directory; tspan=(0.0, 5.0), perturbations=[event])
        build = (time_ns()-started)/1e9
        started = time_ns()
        status = execute!(simulation, Sundials.IDA(); dtmax=step, saveat=0.01,
                          abstol=atol, reltol=rtol, enable_progress_bar=false)
        integration = (time_ns()-started)/1e9
        if occursin("FINALIZED", string(status))
            nothing
        else
            open(joinpath(output, "julia_failures.csv"), "a") do stream
                println(stream, join((name, atol, rtol, step, string(status), integration), ','))
            end
            println("Julia $name failed: $status after $integration s")
            flush(stdout)
            return false
        end
        times, values = get_voltage_magnitude_series(read_results(simulation), 1101)
        if isempty(times) || !isapprox(last(times), 5.0; atol=1e-9, rtol=0.0) ||
           !all(isfinite, values)
            error("Julia $name did not produce a complete, finite voltage trajectory")
        else
            nothing
        end
        open(joinpath(output, "$(name).csv"), "w") do stream
            println(stream, "time,value")
            writedlm(stream, hcat(times, values), ',')
        end
        open(joinpath(output, "julia.csv"), "a") do stream
            println(stream, join((name, atol, rtol, step, setup, build, integration), ','))
        end
        println("Julia $name: $integration s integration")
        flush(stdout)
    finally
        rm(directory; recursive=true, force=true)
    end
    return true
end

"""Keep output timestamps fixed while tightening both error controls and internal steps."""
function convergence_main()::Nothing
    output::String = abspath(ARGS[1])
    mkpath(output)
    BLAS.set_num_threads(1)
    if length(ARGS) > 1 && ARGS[2] == "single"
        open(joinpath(output, "julia.csv"), "w") do stream
            println(stream, "case,atol,rtol,maximum_step,setup_s,problem_build_s,integration_s")
        end
        convergence_reference(output, "julia_baseline", 1e-6, 1e-3, 0.01) ||
            error("Julia baseline did not complete")
    elseif length(ARGS) > 1 && ARGS[2] == "refine"
        # Preserve successful original references and probe the failed accuracy range.
        convergence_reference(output, "julia_refined", 1e-9, 1e-7, 0.001)
        convergence_reference(output, "julia_small_step", 1e-8, 1e-6, 0.001)
        convergence_reference(output, "julia_very_small_step", 1e-8, 1e-6, 0.0005)
    else
        open(joinpath(output, "julia_failures.csv"), "w") do stream
            println(stream, "case,atol,rtol,maximum_step,status,integration_s")
        end
        open(joinpath(output, "julia.csv"), "w") do stream
            println(stream, "case,atol,rtol,maximum_step,setup_s,problem_build_s,integration_s")
        end
        convergence_reference(output, "julia_warmup", 1e-6, 1e-3, 0.01)
        convergence_reference(output, "julia_baseline", 1e-6, 1e-3, 0.01)
        convergence_reference(output, "julia_tight", 1e-8, 1e-6, 0.0025)
        convergence_reference(output, "julia_finest", 1e-10, 1e-8, 0.001)
    end
    return nothing
end
convergence_main()
