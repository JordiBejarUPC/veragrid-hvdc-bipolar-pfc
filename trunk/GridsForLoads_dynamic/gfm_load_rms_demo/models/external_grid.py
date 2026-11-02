"""RMS model of the external-grid synchronization breaker."""

import math

from VeraGridEngine.Devices.Dynamic.rms_template import RmsModelTemplate
from VeraGridEngine.Devices.Dynamic.var_factory import VarFactory
from VeraGridEngine.enumerations import DeviceType, VarPowerFlowReferenceType
from VeraGridEngine.Utils.Symbolic.block import Block
from VeraGridEngine.Utils.Symbolic.symbolic import Expr, Var
import VeraGridEngine.Utils.Symbolic.symbolic as sym


class BreakerRmsModel:
    """Contain the RMS breaker template and its close input."""

    __slots__ = ("template", "close_command")

    def __init__(self, template: RmsModelTemplate, close_command: Var) -> None:
        """Store the breaker interface.

        :param template: Fixed-dimension branch template.
        :param close_command: Input driven by the GFM-load synchronizer.
        :return: None.
        """
        self.template: RmsModelTemplate = template
        self.close_command: Var = close_command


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
    pf: Var = vfactory.add_var(f"{symbol_prefix}_pf", reference=VarPowerFlowReferenceType.Pf)
    pt: Var = vfactory.add_var(f"{symbol_prefix}_pt", reference=VarPowerFlowReferenceType.Pt)
    qf: Var = vfactory.add_var(f"{symbol_prefix}_qf", reference=VarPowerFlowReferenceType.Qf)
    qt: Var = vfactory.add_var(f"{symbol_prefix}_qt", reference=VarPowerFlowReferenceType.Qt)
    # The closed state is the admittance of 0.01 + j0.10 pu. The open state
    # retains only a negligible conductance so the symbolic DAE dimension does
    # not change when the breaker operates.
    thevenin_conductance: float = 0.01 / (0.01 * 0.01 + 0.10 * 0.10)
    thevenin_susceptance: float = -0.10 / (0.01 * 0.01 + 0.10 * 0.10)
    conductance: Expr = close * vfactory.add_const(thevenin_conductance) + (
        vfactory.add_const(1.0) - close
    ) * vfactory.add_const(1e-8)
    susceptance: Expr = close * vfactory.add_const(thevenin_susceptance)
    angle: Expr = vaf - vat
    reverse_angle: Expr = vat - vaf
    quadrature: Expr = vfactory.add_const(math.pi / 2.0)
    block: Block = Block(
        name=name,
        algebraic_vars=list([pf, pt, qf, qt]),
        algebraic_eqs=list([
            pf - (vmf ** 2 * conductance - conductance * vmf * vmt * sym.cos(angle)
                  + susceptance * vmf * vmt * sym.cos(angle + quadrature)),
            qf - (-susceptance * vmf ** 2 - conductance * vmf * vmt * sym.sin(angle)
                  + susceptance * vmf * vmt * sym.sin(angle + quadrature)),
            pt - (vmt ** 2 * conductance - conductance * vmt * vmf * sym.cos(reverse_angle)
                  + susceptance * vmt * vmf * sym.cos(reverse_angle + quadrature)),
            qt - (-susceptance * vmt ** 2 - conductance * vmt * vmf * sym.sin(reverse_angle)
                  + susceptance * vmt * vmf * sym.sin(reverse_angle + quadrature)),
        ]),
        in_vars=list([vmf, vaf, vmt, vat, close]), out_vars=list([pf, pt, qf, qt]),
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
    return BreakerRmsModel(template, close)
