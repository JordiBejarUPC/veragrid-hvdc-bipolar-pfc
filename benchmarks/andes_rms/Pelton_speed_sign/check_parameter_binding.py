"""Inspect same-named Pelton parameter declarations and symbolic bindings."""
from pathlib import Path

import matplotlib.pyplot as plt
import numpy as np
import pandas as pd

from VeraGridEngine.Devices.Dynamic.var_factory import VarFactory
from VeraGridEngine.Devices.Dynamic.rms_template import RmsModelTemplate
from VeraGridEngine.Devices.Events.rms_event import RmsEvent
from VeraGridEngine.IO.cim.cgmes.dynamics.conversion import copy_cgmes_parameters
from VeraGridEngine.IO.cim.cgmes.dynamics.schema import GovHydroPelton
from VeraGridEngine.Simulations.Rms.problems.rms_problem_dae import RmsProblemDae
from VeraGridEngine.Templates.Rms.governors.gov_hydro_pelton import build_gov_hydro_pelton_template
from VeraGridEngine.Utils.Symbolic.block import Block
from VeraGridEngine.Utils.Symbolic.symbolic import Const, Expr, Var


def main() -> None:
    """Compare the outer parameter record and runtime droop identity.

    :return: None.
    """
    plt.switch_backend('Agg')
    factory: VarFactory = VarFactory()
    template: RmsModelTemplate = build_gov_hydro_pelton_template(factory)
    block: Block = template.block
    outer: Var = next(var for var in block.event_dict if var.name == 'GovHydroPelton.bp_GovHydroPelton')
    inner: Var = next(var for var in block.children[0].event_dict if var.name == outer.name)
    assert outer.uid != inner.uid
    source: GovHydroPelton = GovHydroPelton(rdfid='_parameter_binding_check')
    source.bp = 0.13
    copy_cgmes_parameters(source, template, factory)
    assert isinstance(block.event_dict[outer], Const)
    assert isinstance(block.children[0].event_dict[inner], Const)
    assert block.event_dict[outer].value == 0.13
    assert block.children[0].event_dict[inner].value == 0.13
    block.unify_blocks()
    assert outer in block.event_dict and inner in block.event_dict
    derivative: Expr = next(eq for var, eq in zip(block.state_vars, block.state_eqs)
                            if var.name.startswith('PeltonGovernorIntegralPu_'))
    variables: dict[str, Var] = dict((var.name, var) for var in derivative.get_vars())
    assert variables[inner.name].uid == inner.uid
    values: dict[int, float] = dict((var.uid, 0.0) for var in derivative.get_vars())
    values[variables['OmegaPu_GovHydroPelton'].uid] = 1.0
    values[variables['PeltonGovernorIntegralPu_GovHydroPelton'].uid] = 0.2
    values[variables['GovHydroPelton.tx_GovHydroPelton'].uid] = 0.5
    values[inner.uid] = 0.05
    assigned: np.ndarray = np.linspace(0.0, 0.2, 101)
    rates: np.ndarray = np.empty_like(assigned)
    for sample in range(assigned.size):
        block.event_dict[outer] = Const(float(assigned[sample]))
        values[outer.uid] = float(assigned[sample])
        rates[sample] = float(derivative.eval_uid(values))
    assert np.allclose(rates, -0.02, atol=1e-12)
    destination: Path = Path(__file__).resolve().parent
    pd.DataFrame(dict(outer_droop=assigned, runtime_droop=np.full_like(assigned, 0.05), derivative=rates,
                      copied_outer_and_inner=np.full_like(assigned, 0.13))).to_csv(
        destination / 'parameter_binding_sweep.csv', index=False)
    figure, axes = plt.subplots(figsize=(7, 4))
    axes.plot(assigned, rates, label='Governor integral derivative')
    axes.set(xlabel='Outer record droop', ylabel='Derivative (pu/s)', title='Pelton same-named parameter identities')
    axes.grid(True)
    axes.legend()
    figure.tight_layout()
    figure.savefig(destination / 'parameter_binding_sweep.png', dpi=160)
    plt.close(figure)

    # Route an event by actual symbolic UID using the scalar problem's event logic.
    problem: RmsProblemDae = RmsProblemDae.__new__(RmsProblemDae)
    problem._runtime_all_eqs_source0 = [Const(0.13), Const(0.13)]
    problem._runtime_all_parameters_source = [outer, inner]
    problem._continuous_event_parameter_uids = {outer.uid, inner.uid}
    problem._discrete_event_parameter_uids = set()
    problem._event_parameter_device_idtags = dict([(outer.uid, 'device'), (inner.uid, 'device')])
    problem._glob_time = factory.add_var('benchmark_time')
    event: RmsEvent = RmsEvent(parameter=outer, time=0.2, value=0.2)
    routed: list[Expr | Const]
    scheduled: dict[int, list[tuple[float, float, bool]]]
    routed, scheduled = problem._route_rms_events([event])
    assert len(scheduled) == 0
    sample_times: np.ndarray = np.array([0.1, 0.3])
    outer_values: np.ndarray = np.empty_like(sample_times)
    inner_values: np.ndarray = np.empty_like(sample_times)
    for sample in range(sample_times.size):
        outer_values[sample] = float(routed[0].eval_uid(dict([(problem._glob_time.uid, float(sample_times[sample]))])))
        inner_values[sample] = float(routed[1].eval_uid(dict([(problem._glob_time.uid, float(sample_times[sample]))])))
    assert np.allclose(outer_values, [0.13, 0.2])
    assert np.allclose(inner_values, [0.13, 0.13])
    event.parameter = inner
    routed, scheduled = problem._route_rms_events([event])
    assert len(scheduled) == 0
    switched_outer: np.ndarray = np.empty_like(sample_times)
    switched_inner: np.ndarray = np.empty_like(sample_times)
    for sample in range(sample_times.size):
        switched_outer[sample] = float(routed[0].eval_uid(dict([(problem._glob_time.uid, float(sample_times[sample]))])))
        switched_inner[sample] = float(routed[1].eval_uid(dict([(problem._glob_time.uid, float(sample_times[sample]))])))
    assert np.allclose(switched_outer, [0.13, 0.13])
    assert np.allclose(switched_inner, [0.13, 0.2])
    pd.DataFrame(dict(time=sample_times, outer_event_outer=outer_values, outer_event_inner=inner_values,
                      inner_event_outer=switched_outer, inner_event_inner=switched_inner)).to_csv(
        destination / 'event_routing.csv', index=False)


if __name__ == '__main__':
    main()
else:
    pass
