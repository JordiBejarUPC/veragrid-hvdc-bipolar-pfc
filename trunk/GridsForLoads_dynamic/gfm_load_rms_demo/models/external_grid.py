"""RMS models of the external ideal source and synchronization breaker."""

import math

from VeraGridEngine.Devices.Dynamic.emt_template import EmtModelTemplate
from VeraGridEngine.Devices.Dynamic.rms_template import RmsModelTemplate
from VeraGridEngine.Devices.Dynamic.var_factory import VarFactory
from VeraGridEngine.enumerations import DeviceType, VarPowerFlowReferenceType
from VeraGridEngine.Templates.Rms.common.voltage_source_template import VoltageSourceBuild
from VeraGridEngine.Templates.Functions.limits_and_nonlinearities.rate_limiter.typ_69__gradlim_const import (
    build_typ_69__gradlim_const_template,
)
from VeraGridEngine.Utils.Symbolic.block import Block
from VeraGridEngine.Utils.Symbolic.symbolic import Expr, Var
import VeraGridEngine.Utils.Symbolic.symbolic as sym
from trunk.GridsForLoads_dynamic.gfm_load_rms_demo.models.common import connect_signal


class BreakerRmsModel:
    """Contain the RMS breaker template and its close input."""

    __slots__ = ("template", "close_command", "electrical_engagement", "library_blocks")

    def __init__(self, template: RmsModelTemplate, close_command: Var,
                 electrical_engagement: Var, library_blocks: list[Block]) -> None:
        """Store the breaker interface.

        :param template: Fixed-dimension branch template.
        :param close_command: Input driven by the GFM-load synchronizer.
        :param electrical_engagement: Applied Thevenin-admittance fraction.
        :param library_blocks: Official library blocks embedded in the complete hierarchy.
        :return: None.
        """
        self.template: RmsModelTemplate = template
        self.close_command: Var = close_command
        self.electrical_engagement: Var = electrical_engagement
        self.library_blocks: list[Block] = library_blocks


def get_external_grid_rms(
        vfactory: VarFactory,
        name: str = "External_grid_RMS",
) -> RmsModelTemplate:
    """Build the official constant-phasor external voltage source.

    The source fixes its terminal magnitude and angle in the 50 Hz synchronous
    frame. Together with the separately switched ``0.01 + j0.10`` branch this
    is the requested Thevenin equivalent without GENCLS rotor or machine states.
    The measurement PLL belongs to the complete GFM-load model so the load owns
    the complete synchronization control hierarchy. Its two additional inputs
    receive this source's terminal ``Vm`` and ``Va`` through explicit symbolic
    connections assembled by the case.

    :param vfactory: Shared symbolic variable factory.
    :param name: Source model name.
    :return: Official ideal-source RMS template.
    """
    template: RmsModelTemplate = VoltageSourceBuild(vfactory=vfactory, name=name)
    template.name = name
    template.block.name = name
    return template


def build_breaker_gradient_limiter_from_library(
        vfactory: VarFactory,
        name: str,
        symbol_prefix: str,
) -> Block:
    """Configure the official gradient limiter for breaker engagement.

    The synchronizer supplies a latched binary close command. This block turns
    that command into the continuous branch-admittance fraction used by the
    RMS network. The 100 pu/s rate is a numerical continuation of the topology
    change, not a model of breaker arcing or contact travel. The symbolic block
    is materialized by the same Basic-library builder used by VeraGrid; this
    function only applies the GridForLoads rate values and readable name.

    :param vfactory: Shared symbolic variable factory.
    :param name: Block name shown in the dynamic model editor.
    :param symbol_prefix: Short, instance-unique prefix for symbolic variables.
    :return: Configured official gradient-limiter block.
    """
    limiter_template: EmtModelTemplate = build_typ_69__gradlim_const_template(
        vf=vfactory,
        name=f"{symbol_prefix}_engagement",
    )
    limiter_block: Block = limiter_template.block
    limiter_block.name = name
    limiter_parameters: list[Var] = list(limiter_block.event_dict.keys())
    # The official builder declares gradmax first and gradmin second. Keeping
    # those declarations intact preserves the library block's symbolic contract.
    limiter_block.event_dict[limiter_parameters[0]] = vfactory.add_const(100.0)
    limiter_block.event_dict[limiter_parameters[1]] = vfactory.add_const(-100.0)
    return limiter_block


def build_rms_switched_thevenin_impedance(
        vfactory: VarFactory,
        name: str,
        symbol_prefix: str,
) -> Block:
    """Build the balanced RMS Thévenin impedance with an engagement input.

    The block owns only the two-terminal electrical equations. Its engagement
    input selects continuously between the negligible open-state conductance
    and the full ``0.01 + j0.10 pu`` Thévenin series admittance.

    :param vfactory: Shared symbolic variable factory.
    :param name: Block name shown in the dynamic model editor.
    :param symbol_prefix: Short, instance-unique prefix for symbolic variables.
    :return: Switched Thévenin electrical block.
    """
    # Branch terminal symbols remain recognizable without repeating the full
    # template name in every power-balance equation.
    vmf: Var = vfactory.add_var(f"{symbol_prefix}_vmf", reference=VarPowerFlowReferenceType.Vmf)
    vaf: Var = vfactory.add_var(f"{symbol_prefix}_vaf", reference=VarPowerFlowReferenceType.Vaf)
    vmt: Var = vfactory.add_var(f"{symbol_prefix}_vmt", reference=VarPowerFlowReferenceType.Vmt)
    vat: Var = vfactory.add_var(f"{symbol_prefix}_vat", reference=VarPowerFlowReferenceType.Vat)
    engagement_input: Var = vfactory.add_var(f"{symbol_prefix}_eng_in")
    pf: Var = vfactory.add_var(f"{symbol_prefix}_pf", reference=VarPowerFlowReferenceType.Pf)
    pt: Var = vfactory.add_var(f"{symbol_prefix}_pt", reference=VarPowerFlowReferenceType.Pt)
    qf: Var = vfactory.add_var(f"{symbol_prefix}_qf", reference=VarPowerFlowReferenceType.Qf)
    qt: Var = vfactory.add_var(f"{symbol_prefix}_qt", reference=VarPowerFlowReferenceType.Qt)

    # The closed state is the admittance of 0.01 + j0.10 pu. The open state
    # retains only a negligible conductance so the symbolic DAE dimension does
    # not change when the breaker operates.
    thevenin_conductance: float = 0.01 / (0.01 * 0.01 + 0.10 * 0.10)
    thevenin_susceptance: float = -0.10 / (0.01 * 0.01 + 0.10 * 0.10)
    conductance: Expr = engagement_input * vfactory.add_const(thevenin_conductance) + (
        vfactory.add_const(1.0) - engagement_input
    ) * vfactory.add_const(1e-8)
    susceptance: Expr = engagement_input * vfactory.add_const(thevenin_susceptance)
    angle: Expr = vaf - vat
    reverse_angle: Expr = vat - vaf
    quadrature: Expr = vfactory.add_const(math.pi / 2.0)
    return Block(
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
        in_vars=list([vmf, vaf, vmt, vat, engagement_input]),
        out_vars=list([pf, pt, qf, qt]),
    )


def get_grid_breaker_rms(vfactory: VarFactory, name: str = "Grid_breaker_RMS",
                         symbol_prefix: str = "brk") -> BreakerRmsModel:
    """Build the GUI-composable external-grid breaker device hierarchy.

    The LineDevice contains a switched Thévenin electrical block and a
    separate rate-limited engagement block. Keeping the network dimension
    fixed avoids approximating a topology merge with an extremely large
    closed-state admittance, while the two children can still be imported and
    connected individually in the dynamic model editor.

    :param vfactory: Shared symbolic variable factory.
    :param name: Template name.
    :param symbol_prefix: Short, instance-unique prefix for symbolic variables.
    :return: Breaker template and close input.
    """
    template: RmsModelTemplate = RmsModelTemplate(name=name)
    template.tpe = DeviceType.LineDevice
    electrical_block: Block = build_rms_switched_thevenin_impedance(
        vfactory=vfactory,
        name="RMS switched Thevenin impedance",
        symbol_prefix=symbol_prefix,
    )
    engagement_block: Block = build_breaker_gradient_limiter_from_library(
        vfactory=vfactory,
        name="gradlim_const",
        symbol_prefix=symbol_prefix,
    )
    connect_signal(
        vfactory=vfactory,
        target=electrical_block.in_vars[4],
        source=engagement_block.out_vars[0],
        shared_name="brk_engagement",
    )

    # The complete LineDevice remains a thin interface over two independently
    # reusable GUI blocks: the physical branch equations and close actuation.
    template.block.children = list([electrical_block, engagement_block])
    template.block.in_vars = list([
        electrical_block.in_vars[0], electrical_block.in_vars[1],
        electrical_block.in_vars[2], electrical_block.in_vars[3],
        engagement_block.in_vars[0],
    ])
    template.block.out_vars = list([
        electrical_block.out_vars[0], electrical_block.out_vars[1],
        electrical_block.out_vars[2], electrical_block.out_vars[3],
        engagement_block.out_vars[0],
    ])
    template.block.external_mapping = dict({
        VarPowerFlowReferenceType.Vmf: electrical_block.in_vars[0],
        VarPowerFlowReferenceType.Vaf: electrical_block.in_vars[1],
        VarPowerFlowReferenceType.Vmt: electrical_block.in_vars[2],
        VarPowerFlowReferenceType.Vat: electrical_block.in_vars[3],
        VarPowerFlowReferenceType.Pf: electrical_block.out_vars[0],
        VarPowerFlowReferenceType.Pt: electrical_block.out_vars[1],
        VarPowerFlowReferenceType.Qf: electrical_block.out_vars[2],
        VarPowerFlowReferenceType.Qt: electrical_block.out_vars[3],
    })
    return BreakerRmsModel(
        template=template,
        close_command=engagement_block.in_vars[0],
        electrical_engagement=engagement_block.out_vars[0],
        library_blocks=list([engagement_block]),
    )
