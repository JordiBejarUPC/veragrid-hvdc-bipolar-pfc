# SPDX-License-Identifier: MPL-2.0
"""Recovered model-specific T4 startup seeds and algebraic reconciliation."""
from __future__ import annotations

import cmath
from collections import defaultdict
from graphlib import TopologicalSorter

import numpy as np
from scipy.optimize import least_squares, OptimizeResult

from VeraGridEngine.Devices import MultiCircuit
from VeraGridEngine.Devices.Substation.bus import Bus
from VeraGridEngine.Devices.Injections.load import Load
from VeraGridEngine.Devices.Branches.vsc import VSC
from VeraGridEngine.enumerations import VarPowerFlowReferenceType as Ref
from VeraGridEngine.Simulations.PowerFlow.power_flow_driver import PowerFlowResults
from VeraGridEngine.Simulations.Rms.problems.rms_problem_dae import RmsProblemDae
from VeraGridEngine.Utils.Symbolic.block import Block
from VeraGridEngine.Utils.Symbolic.symbolic import BinOp, Const, Expr, Var, eval_uid


def model_startup_seeds(vsc: VSC, grid: MultiCircuit, pf: PowerFlowResults,
                        seed_feedforward: bool) -> list[tuple[Block, Var, Expr]]:
    """Construct transient seeds using only solved VeraGrid voltages and DGS controls.

    :param vsc: Imported PWM converter before experimental equation substitution.
    :param grid: Imported and corrected T4 network.
    :param pf: Independently solved VeraGrid power flow.
    :param seed_feedforward: Use the bridge voltage for the two feed-forward states.
    :return: Equations to install after the generic substitutions.
    """
    blocks: list[Block] = vsc.rms_model.get_all_blocks()
    # Resolve all startup targets from physical buses in the solved flow.
    voltage: dict[str, complex] = dict((bus.name, complex(volts)) for bus, volts in zip(grid.buses, pf.voltage))
    seed: list[tuple[Block, Var, Expr]] = list()
    blocks_by_name: dict[str, Block] = dict((block.name, block) for block in blocks)
    pll: Block = blocks_by_name['PLL_Uq']
    pll_phase: float = cmath.phase(voltage['LV'])
    child: Block
    state: Var
    dest: Var
    block: Block
    out: Var
    for child in pll.get_all_blocks():
        if child.name=='1/s':
            seed.append((child,child.state_vars[0],Const(pll_phase)))
        elif child.name=='Kp+Ki/s':
            seed.append((child,child.state_vars[0],Const(0.0)))
        else:
            pass

    # Restore the imported physical phase-meter seeds for the WPC measurements.
    phase_meter: Block = blocks_by_name['Phase meter 1532']
    for state in phase_meter.state_vars:
        seed.append((phase_meter,state,phase_meter.init_eqs[state]))

    # Bind the DGS WPC startup command both to its state and to its output UID.
    startup: Block = blocks_by_name['WPC_Init']
    rv: Expr = next(init for var,init in startup.init_eqs.items() if var.name=='RV')
    for child in startup.get_all_blocks():
        if child.name=='1/s':
            seed.append((child,child.state_vars[0],rv))
        else:
            for dest in child.algebraic_vars:
                if dest.name=='RV':
                    seed.append((child,dest,rv))
                else:
                    pass
    wpc_controller: Block = blocks_by_name['WPC_OuterLoop']
    for child in wpc_controller.get_all_blocks():
        if child.name=='PI':
            seed.append((child,child.state_vars[0],Const(0.0)))
        else:
            pass

    # With the current references tied to measured currents at startup, the two
    # PI errors are zero. Explicitly seed their integrals to realize PId=PIq=0.
    current_controller: Block = blocks_by_name['InnerCtrl']
    for child in current_controller.get_all_blocks():
        if any(var.name in ('PId','PIq') for var in child.algebraic_vars):
            seed.append((child,child.state_vars[0],Const(0.0)))
        else:
            pass

    # Keep the original DC voltage controller startup instruction from DGS
    # BlkDef 57 (inc(x)=1) so the state is represented in the explicit vector.
    dc_controller: Block = blocks_by_name['Idpos_ref']
    for child in dc_controller.get_all_blocks():
        if child.name=='PI':
            seed.append((child,child.state_vars[0],Const(1.0)))
        else:
            pass

    if seed_feedforward:
        bridge: Block = next(block for block in blocks
                             if set(var.name for var in block.init_eqs).issuperset(('Pmr','Pmi'))
                             and set(var.name for var in block.algebraic_vars).issuperset(('Pac','Qac','Iac')))
        ac_voltage: complex = voltage[vsc.bus_to.name]
        vp: float = voltage['DC+'].real
        vn: float = voltage['DC-'].real
        flow_indices: dict[int,float] = dict()
        ref: Ref
        value: float
        bus: Bus
        for ref,value in ((Ref.Vm,abs(ac_voltage)),(Ref.Va,cmath.phase(ac_voltage)),(Ref.Vdc,vp)):
            bus = vsc.bus_to if ref!=Ref.Vdc else next(bus for bus in grid.buses if bus.name=='DC+')
            flow_indices[bus.rms_model.external_mapping[ref].uid] = value
        bus_negative: Bus = next(bus for bus in grid.buses if bus.name=='DC-')
        flow_indices[bus_negative.rms_model.external_mapping[Ref.Vdc].uid] = vn
        flow_indices[vsc.rms_model.external_mapping[Ref.Pt].uid] = float(pf.St_vsc[0].real)/grid.Sbase
        flow_indices[vsc.rms_model.external_mapping[Ref.Qt].uid] = float(pf.St_vsc[0].imag)/grid.Sbase
        pmr: float = next(float(eval_uid(eq,flow_indices)) for var,eq in bridge.init_eqs.items()
                          if var.name=='Pmr')
        pmi: float = next(float(eval_uid(eq,flow_indices)) for var,eq in bridge.init_eqs.items()
                          if var.name=='Pmi')
        # Normalize uses 2/3 times the commanded alpha/beta voltage over
        # filtered Vdc. Invert it and rotate to the measured PLL frame.
        filtered_dc: float = (vp-vn)/2.0
        dq: complex = 1.5*filtered_dc*complex(pmr,pmi)*cmath.rect(1.0,-pll_phase)
        print('FLOW BRIDGE TARGET',pmr,pmi,'PLL',pll_phase,'Ed Eq',dq.real,dq.imag,flush=True)
        for block in blocks_by_name['InnerCtrl_FFDT'].get_all_blocks():
            for out in block.algebraic_vars:
                if out.name in ('Ed','Eq'):
                    seed.append((block,block.state_vars[0],Const(dq.real if out.name=='Ed' else dq.imag)))
                else:
                    pass
    else:
        pass
    return seed

class DiagnosticProjection:
    """Evaluate the original algebraic DAE at fixed differential coordinates."""

    __slots__ = ('problem','state','dot','initial','gauge','gauge_value')

    def __init__(self, problem: RmsProblemDae, seed: np.ndarray) -> None:
        """Keep the original equation rows and the solved electrical frame.

        :param problem: Compiled RMS problem.
        :param seed: Vector from explicit transient initialization.
        :return: None.
        """
        self.problem: RmsProblemDae = problem
        count: int = problem.get_states_number()
        self.state: np.ndarray = seed[:count].copy()
        self.dot: np.ndarray = np.zeros(problem.get_diff_var_number())
        self.initial: np.ndarray = seed[count:].copy()
        indices: tuple[int,int] | None = problem.get_small_signal_reference_indices()
        self.gauge: int | None = None if indices is None else int(indices[1])-count
        self.gauge_value: float = 0.0 if self.gauge is None else float(self.initial[self.gauge])

    def residual(self, y: np.ndarray) -> np.ndarray:
        """Append a gauge constraint without replacing a physical equation.

        :param y: Trial algebraic coordinates.
        :return: Algebraic equation residuals.
        """
        residual: np.ndarray = self.problem.rhs_algebraic(np.concatenate((self.state,y)),self.dot).copy()
        if self.gauge is None:
            return residual
        else:
            return np.append(residual,y[self.gauge]-self.gauge_value)

    def jacobian(self, y: np.ndarray) -> np.ndarray:
        """Return the algebraic Jacobian used for the rank-tolerant solve.

        :param y: Trial algebraic coordinates.
        :return: Dense Jacobian of the original residuals and optional gauge.
        """
        jacobian: np.ndarray = self.problem.get_j22(np.concatenate((self.state,y)),self.dot,1.0).toarray()
        if self.gauge is None:
            return jacobian
        else:
            gauge_row: np.ndarray = np.zeros(len(y))
            gauge_row[self.gauge] = 1.0
            return np.vstack((jacobian,gauge_row))

    def solve(self) -> np.ndarray:
        """Test the reachability of a consistent algebraic point.

        :return: Best algebraic solution joined with the original states.
        """
        # Keep every physical residual row and fix the differential coordinates.
        solution: OptimizeResult = least_squares(self.residual,self.initial,jac=self.jacobian,
                                 method='trf',tr_solver='exact',x_scale='jac',
                                 max_nfev=160,ftol=1e-11,gtol=1e-11,xtol=1e-11)
        print('DIAGNOSTIC LEAST SQUARES',solution.message,solution.nfev,
              float(np.max(np.abs(solution.fun))),solution.cost,solution.optimality,flush=True)
        return np.concatenate((self.state,solution.x))

def reconcile_current_pi(problem: RmsProblemDae, model: Block, snapshot: np.ndarray) -> np.ndarray:
    """Match the two PI outputs at startup after the limiter has settled.

    :param problem: Compiled RMS problem and parameter indexes.
    :param model: Imported VSC with both current controllers.
    :param snapshot: Algebraically projected solution.
    :return: Snapshot with adjusted current PI states.
    """
    # Bind runtime coordinates and parameters before evaluating PI outputs.
    values: dict[int,float] = dict((uid, float(snapshot[idx])) for uid,idx in problem.uid2idx_vars.items())
    uid: int
    idx: int
    block: Block
    for uid,idx in problem._uid2idx_params.items():
        values[uid] = float(problem._constant_params[idx])
    for uid,idx in problem._uid2idx_event_params.items():
        values[uid] = float(problem._variable_parameters_values[idx])
    result: np.ndarray = snapshot.copy()
    changed: set[int] = set()
    for block in model.get_all_blocks():
        output: str | None = next((var.name for var in block.algebraic_vars if var.name in ('PId','PIq')),None)
        if output is not None:
            state: Var = block.state_vars[0]
            variable: Var = next(var for var in block.algebraic_vars if var.name=='PI__yo')
            expression: Expr = block.init_eqs[variable]
            values[state.uid] = 0.0
            proportional: float = float(eval_uid(expression,values))
            index: int = problem.uid2idx_vars[state.uid]
            result[index] = -proportional
            changed.add(state.uid)
            print('RECONCILED CURRENT PI',output,'state',snapshot[index],'->',result[index],
                  'initial output',float(snapshot[problem.uid2idx_vars[variable.uid]]),flush=True)
        else:
            pass
    return propagate_direct_algebraics(problem, result, values, changed)


def propagate_direct_algebraics(problem: RmsProblemDae, snapshot: np.ndarray,
                                values: dict[int,float], changed: set[int]) -> np.ndarray:
    """Evaluate the exact acyclic algebraic descendants of the edited states.

    :param problem: Compiled RMS problem and runtime coordinate mapping.
    :param snapshot: Initial vector with changed differential states.
    :param values: Numeric bindings for parameters and starting algebraics.
    :param changed: Differential state UIDs edited by reconciliation.
    :return: Snapshot with the descendant assignments updated.
    """
    uid: int
    index: int
    other: int
    for uid in changed:
        values[uid] = float(snapshot[problem.uid2idx_vars[uid]])
    # Follow only explicit algebraic descendants of the edited PI states.
    offset: int = problem.get_states_number()
    assignments: dict[int, tuple[Expr,set[int]]] = dict()
    consumers: dict[int,set[int]] = defaultdict(set)
    for index in range(offset,problem.get_all_vars_number()):
        equation: Expr = problem.get_equation_at(index)
        if isinstance(equation,BinOp) and equation.op=='-' and isinstance(equation.left,Var):
            uid = equation.left.uid
            dependencies: set[int] = set(var.uid for var in equation.right.get_vars())
            if uid in problem.uid2idx_vars and uid not in dependencies:
                assignments[uid] = (equation.right,dependencies)
                for other in dependencies:
                    consumers[other].add(uid)
            else:
                pass
        else:
            pass
    descendants: set[int] = set()
    pending: list[int] = list(changed)
    while pending:
        for uid in consumers[pending.pop()]:
            if uid not in descendants:
                descendants.add(uid)
                pending.append(uid)
            else:
                pass
    graph: dict[int,set[int]] = dict((uid, assignments[uid][1] & descendants) for uid in descendants)
    for uid in TopologicalSorter(graph).static_order():
        updated: float = float(eval_uid(assignments[uid][0],values))
        values[uid] = updated
        snapshot[problem.uid2idx_vars[uid]] = updated
    print('DIRECT DESCENDANTS RECONCILED',len(descendants),flush=True)
    return snapshot


def replay_startup_modes(problem: RmsProblemDae, snapshot: np.ndarray) -> None:
    """Prepare procedural memory for the existing RMS startup time.

    :param problem: Compiled RMS problem with its procedural updater.
    :param snapshot: Projected solution with actual limiter outputs.
    :return: None.
    """
    uid: int
    idx: int
    for uid,idx in problem.uid2idx_vars.items():
        problem.init_guess[uid] = float(snapshot[idx])
    problem.reset_boundary_update_state(0.0)
    problem.update_variable_params(t=0.0,x_snapshot=snapshot,scheduled_t=0.0)
    problem.update_with_current_parameters(0.0,snapshot)

def affine_initializer(variable: Var, equation: Expr) -> Expr | None:
    """Isolate a coordinate in an original residual when it is affine.

    :param variable: State or algebraic coordinate to initialize.
    :param equation: Original algebraic residual or differential RHS.
    :return: Equilibrium assignment, or None when isolation is not possible.
    """
    if (isinstance(equation, BinOp) and equation.op == '-'
            and isinstance(equation.left, Var) and equation.left.uid == variable.uid
            and not equation.right.contains_var(variable)):
        return equation.right
    elif not equation.contains_var(variable):
        return None
    else:
        slope: Expr = equation.diff(variable).simplify()
        if (isinstance(slope, Const) and slope.value == 0) or slope.contains_var(variable):
            return None
        else:
            intercept: Expr = equation.subs(dict(((variable, Const(0.0)),))).simplify()
            return (-intercept / slope).simplify()


def prepare_initializers(grid: MultiCircuit, pf: PowerFlowResults) -> None:
    """Reproduce the audited T4 startup without changing runtime equations.

    :param grid: Freshly imported T4 network, modified in memory.
    :param pf: Solved VeraGrid operating point.
    :return: None.
    """
    converter: VSC
    converter, = grid.get_vsc()
    # Capture imported WPC instructions and bridge seeds before replacing them.
    replacements: list[tuple[Block, Var, Expr]] = model_startup_seeds(converter, grid, pf, True)
    models: list[Block] = list(bus.rms_model for bus in grid.buses)
    # Modern ElmVac models derive their internal phasor from the solved flow;
    # retain those initializers to avoid a P/Q/internal-voltage feedback cycle.
    models.extend(device.rms_model for device in grid.get_injection_devices()
                  if device.name != 'AC Voltage Source')
    models.extend(device.rms_model for device in
                  grid.get_branches_iter(add_vsc=True, add_hvdc=True, add_switch=True)
                  if device.name != 'Cdc')
    model: Block
    block: Block
    variable: Var
    equation: Expr
    expression: Expr | None
    variables: list[Var]
    equations: list[Expr]
    load: Load
    for model in models:
        for block in model.get_all_blocks():
            # Keep the physical Cdc startup intact; other states use f(x,y)=0
            # where the state can be isolated, followed by explicit overrides.
            block.init_eqs.clear()
            block.post_init_seed_eqs.clear()
            block.diff_init_eqs.clear()
            for variables, equations in ((block.algebraic_vars, block.algebraic_eqs),
                                         (block.state_vars, block.state_eqs)):
                for variable, equation in zip(variables, equations):
                    expression = affine_initializer(variable, equation)
                    if expression is not None:
                        block.init_eqs[variable] = expression
                    else:
                        pass
            for variable in block.diff_vars:
                block.diff_init_eqs[variable] = Const(0.0)
    for block, variable, equation in replacements:
        block.init_eqs[variable] = equation
    # Break the current limiter cycle with the flow-derived measured currents.
    measures: dict[str, Var] = dict((variable.name, variable)
        for block in converter.rms_model.get_all_blocks() for variable in block.algebraic_vars
        if variable.name in ('Id_out', 'Iq_out'))
    targets: dict[str, Var] = dict((('Id_ref_out', measures['Id_out']),
                                    ('Iq_ref_out', measures['Iq_out'])))
    for block in converter.rms_model.get_all_blocks():
        for variable in block.init_eqs:
            measured: Var | None = targets.get(variable.name, None)
            if measured is not None:
                block.init_eqs[variable] = measured
            else:
                pass
    # P and Q must retain the solved load operating point rather than defaults.
    for load in grid.loads:
        for block in load.rms_model.get_all_blocks():
            for variable in tuple(block.init_eqs):
                if variable.name in ('P', 'Q'):
                    block.init_eqs.pop(variable)
                else:
                    pass
