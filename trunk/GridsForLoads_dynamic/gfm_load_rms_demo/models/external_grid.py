"""RMS model of the external-grid synchronization breaker."""

import math

from VeraGridEngine.Devices.Dynamic.rms_template import RmsModelTemplate
from VeraGridEngine.Devices.Dynamic.var_factory import VarFactory
from VeraGridEngine.enumerations import DeviceType, VarPowerFlowReferenceType
from VeraGridEngine.Templates.Rms.common.voltage_source_template import VoltageSourceBuild
from VeraGridEngine.Utils.Symbolic.block import Block
from VeraGridEngine.Utils.Symbolic.symbolic import Expr, Var
import VeraGridEngine.Utils.Symbolic.symbolic as sym
from VeraGridEngine.Utils.procedural_logic import gradlim_const

from trunk.GridsForLoads_dynamic.gfm_load_rms_demo.models.common import (
    build_rms_pll,
    connect_signal,
)


class ExternalGridRmsModel:
    """Contain the ideal external voltage source and its measurement PLL."""

    __slots__ = ("template", "angle", "frequency")

    def __init__(self, template: RmsModelTemplate, angle: Var, frequency: Var) -> None:
        """Store the fixed source model and synchronization measurements.

        :param template: Ideal constant-voltage RMS source template.
        :param angle: External-grid PLL angle relative to the synchronous frame.
        :param frequency: External-grid PLL angular frequency in rad/s.
        :return: None.
        """
        self.template: RmsModelTemplate = template
        self.angle: Var = angle
        self.frequency: Var = frequency


class BreakerRmsModel:
    """Contain the RMS breaker template and its close input."""

    __slots__ = ("template", "close_command", "electrical_engagement")

    def __init__(self, template: RmsModelTemplate, close_command: Var,
                 electrical_engagement: Var) -> None:
        """Store the breaker interface.

        :param template: Fixed-dimension branch template.
        :param close_command: Input driven by the GFM-load synchronizer.
        :param electrical_engagement: Applied Thevenin-admittance fraction.
        :return: None.
        """
        self.template: RmsModelTemplate = template
        self.close_command: Var = close_command
        self.electrical_engagement: Var = electrical_engagement


def get_external_grid_rms(
        vfactory: VarFactory,
        name: str = "External_grid_RMS",
) -> ExternalGridRmsModel:
    """Build a constant phasor source and the retained external-grid PLL.

    The source fixes its terminal magnitude and angle in the 50 Hz synchronous
    frame. Together with the separately switched ``0.01 + j0.10`` branch this
    is the requested Thevenin equivalent without GENCLS rotor or machine states.
    The PLL is retained because the EMT synchronizer acts on measured grid angle
    and frequency rather than bypassing that measurement dynamics.

    :param vfactory: Shared symbolic variable factory.
    :param name: Source model name.
    :return: Ideal source template and direct PLL output handles.
    """
    template: RmsModelTemplate = VoltageSourceBuild(vfactory=vfactory, name=name)
    template.name = name
    template.block.name = name
    pll: Block = build_rms_pll(vfactory, "External-grid RMS PLL", "grid_pll")
    voltage_magnitude: Var = template.block.external_mapping[VarPowerFlowReferenceType.Vm]
    voltage_angle: Var = template.block.external_mapping[VarPowerFlowReferenceType.Va]
    connect_signal(vfactory, pll.in_vars[0], voltage_magnitude, "grid_vm")
    connect_signal(vfactory, pll.in_vars[1], voltage_angle, "grid_va")
    # The voltage-source builder creates exactly one equation child. Replace
    # the root collection in one assignment so the final hierarchy is explicit
    # and no already-owned list changes size after construction.
    source_equations: Block = template.block.children[0]
    template.block.children = list([source_equations, pll])
    return ExternalGridRmsModel(
        template=template,
        angle=pll.out_vars[0],
        frequency=pll.out_vars[1],
    )


def get_grid_breaker_rms(vfactory: VarFactory, name: str = "Grid_breaker_RMS",
                         symbol_prefix: str = "brk") -> BreakerRmsModel:
    """Build the switched external-grid Thevenin branch.

    The compact RMS network combines the ideal synchronization breaker and
    the external-grid Thevenin impedance in one fixed-dimension branch. This
    is electrically equivalent at the island PCC and avoids approximating a
    topology merge with an extremely large closed-state admittance.

    :param vfactory: Shared symbolic variable factory.
    :param name: Template name.
    :param symbol_prefix: Short, instance-unique prefix for symbolic variables.
    :return: Breaker template and close input.
    """
    template: RmsModelTemplate = RmsModelTemplate(name=name)
    template.tpe = DeviceType.LineDevice
    # Branch terminal symbols remain recognizable without repeating the full
    # template name in every power-balance equation.
    vmf: Var = vfactory.add_var(f"{symbol_prefix}_vmf", reference=VarPowerFlowReferenceType.Vmf)
    vaf: Var = vfactory.add_var(f"{symbol_prefix}_vaf", reference=VarPowerFlowReferenceType.Vaf)
    vmt: Var = vfactory.add_var(f"{symbol_prefix}_vmt", reference=VarPowerFlowReferenceType.Vmt)
    vat: Var = vfactory.add_var(f"{symbol_prefix}_vat", reference=VarPowerFlowReferenceType.Vat)
    close: Var = vfactory.add_var(f"{symbol_prefix}_close")
    engagement: Var = vfactory.add_var(f"{symbol_prefix}_eng")
    engagement_output: Var = vfactory.add_var(f"{symbol_prefix}_eng_out")
    engagement_rate: Var = vfactory.add_var(f"{symbol_prefix}_eng_rate")
    pf: Var = vfactory.add_var(f"{symbol_prefix}_pf", reference=VarPowerFlowReferenceType.Pf)
    pt: Var = vfactory.add_var(f"{symbol_prefix}_pt", reference=VarPowerFlowReferenceType.Pt)
    qf: Var = vfactory.add_var(f"{symbol_prefix}_qf", reference=VarPowerFlowReferenceType.Qf)
    qt: Var = vfactory.add_var(f"{symbol_prefix}_qt", reference=VarPowerFlowReferenceType.Qt)
    # The closed state is the admittance of 0.01 + j0.10 pu. The open state
    # retains only a negligible conductance so the symbolic DAE dimension does
    # not change when the breaker operates.
    thevenin_conductance: float = 0.01 / (0.01 * 0.01 + 0.10 * 0.10)
    thevenin_susceptance: float = -0.10 / (0.01 * 0.01 + 0.10 * 0.10)
    conductance: Expr = engagement * vfactory.add_const(thevenin_conductance) + (
        vfactory.add_const(1.0) - engagement
    ) * vfactory.add_const(1e-8)
    susceptance: Expr = engagement * vfactory.add_const(thevenin_susceptance)
    angle: Expr = vaf - vat
    reverse_angle: Expr = vat - vaf
    quadrature: Expr = vfactory.add_const(math.pi / 2.0)
    block: Block = Block(
        name=name,
        algebraic_vars=list([pf, pt, qf, qt, engagement_output]),
        algebraic_eqs=list([
            pf - (vmf ** 2 * conductance - conductance * vmf * vmt * sym.cos(angle)
                  + susceptance * vmf * vmt * sym.cos(angle + quadrature)),
            qf - (-susceptance * vmf ** 2 - conductance * vmf * vmt * sym.sin(angle)
                  + susceptance * vmf * vmt * sym.sin(angle + quadrature)),
            pt - (vmt ** 2 * conductance - conductance * vmt * vmf * sym.cos(reverse_angle)
                  + susceptance * vmt * vmf * sym.cos(reverse_angle + quadrature)),
            qt - (-susceptance * vmt ** 2 - conductance * vmt * vmf * sym.sin(reverse_angle)
                  + susceptance * vmt * vmf * sym.sin(reverse_angle + quadrature)),
            engagement_output - engagement,
        ]),
        in_vars=list([vmf, vaf, vmt, vat, close]),
        out_vars=list([pf, pt, qf, qt, engagement_output]),
        event_dict=dict({engagement_rate: vfactory.add_const(100.0)}),
        mode_dict=dict({engagement: vfactory.add_const(0.0)}),
        procedural_logic=list([
            # The RMS solver does not run a separate network-consistency
            # initialization after this internally qualified topology event.
            # Apply the already qualified branch through a 10 ms numerical
            # continuation so each accepted point seeds the next Newton solve.
            gradlim_const(
                input_expr=close,
                gradmin=-engagement_rate,
                gradmax=engagement_rate,
                output=engagement,
                name=f"{symbol_prefix}_electrical_engagement",
            ),
        ]),
    )
    template.block.children = list([block])
    template.block.in_vars = list(block.in_vars)
    template.block.out_vars = list(block.out_vars)
    template.block.external_mapping = dict({
        VarPowerFlowReferenceType.Vmf: vmf, VarPowerFlowReferenceType.Vaf: vaf,
        VarPowerFlowReferenceType.Vmt: vmt, VarPowerFlowReferenceType.Vat: vat,
        VarPowerFlowReferenceType.Pf: pf, VarPowerFlowReferenceType.Pt: pt,
        VarPowerFlowReferenceType.Qf: qf, VarPowerFlowReferenceType.Qt: qt,
    })
    return BreakerRmsModel(template, close, engagement_output)
