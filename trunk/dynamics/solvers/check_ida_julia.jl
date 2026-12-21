# Reference check with the sibling project's existing Sundials installation.
# julia --project='../power systems julia' trunk/dynamics/solvers/check_ida_julia.jl /tmp/ida_reference.csv
using Sundials
using DelimitedFiles

function residual!(out, yp, y, p, t)
    out[1] = yp[1] + y[1]
    out[2] = y[2] - y[1]^2
end
function jacobian!(J, yp, y, p, cj, t)
    J[1,1] = cj + 1
    J[1,2] = 0
    J[2,1] = -2*y[1]
    J[2,2] = 1
end
f = DAEFunction(residual!; jac=jacobian!)
p = DAEProblem(f, [-1.,0.], [1.,1.], (0.,1.); differential_vars=[true,false])
integrator = init(p, IDA(); abstol=1e-8, reltol=1e-7, dt=1e-5, dtmax=.01,
          saveat=.01, save_everystep=false)
s = solve!(integrator)
steps, residuals, jacobians, errors = Ref{Clong}(0), Ref{Clong}(0), Ref{Clong}(0), Ref{Clong}(0)
Sundials.IDAGetNumSteps(integrator.mem, steps)
Sundials.IDAGetNumResEvals(integrator.mem, residuals)
Sundials.IDAGetNumJacEvals(integrator.mem, jacobians)
Sundials.IDAGetNumErrTestFails(integrator.mem, errors)
println("Native IDA: steps=$(steps[]), residuals=$(residuals[]), jacobians=$(jacobians[]), error_failures=$(errors[])")
println(s.retcode)
println(s.destats)
open(ARGS[1], "w") do io
    println(io, "time,x,z")
    writedlm(io, hcat(s.t, reduce(hcat,s.u)'), ',')
end
