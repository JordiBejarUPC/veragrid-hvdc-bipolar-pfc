"""RMS models of the external ideal source and synchronization breaker."""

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
    """Contain the RMS breaker switch template and its close input."""

    __slots__ = ("template", "close_command", "electrical_engagement", "library_blocks")

    def __init__(self, template: RmsModelTemplate, close_command: Var,
                 electrical_engagement: Var, library_blocks: list[Block]) -> None:
        """Store the breaker interface.

        :param template: Fixed-dimension SwitchDevice template.
        :param close_command: Input driven by the GFM-load synchronizer.
        :param electrical_engagement: Rate-limited switch engagement in [0, 1].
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
    frame. Together with the separate ``0.01 + j0.10`` Thevenin line and the
    S0 breaker switch this is the requested Thevenin equivalent without GENCLS
    rotor or machine states. The measurement PLL belongs to the complete
    GFM-load model so the load owns the complete synchronization control
    hierarchy. Its two additional inputs receive this source's terminal ``Vm``
    and ``Va`` through explicit symbolic connections assembled by the case.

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
    that command into the continuous switch engagement used by the RMS
    network. The 20 pu/s rate is a numerical continuation of the topology
    change, not a model of breaker arcing or contact travel. The whole ramp
    lasts 50 ms and the first 0.25 ms step leaves about 20 pu of switch
    resistance, which the Newton solve accepts from the open state. The
    partially engaged switch is a pre-insertion resistance, so a slower ramp
    merges the two networks more gently: in the tests the RES PLL frequency
    excursion at closure shrank monotonically from the 10 ms to the 20 ms and
    the 50 ms ramp. The symbolic block is materialized by the same
    Basic-library builder used by VeraGrid; this function only applies the
    GridForLoads rate values and readable name.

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
    limiter_block.event_dict[limiter_parameters[0]] = vfactory.add_const(20.0)
    limiter_block.event_dict[limiter_parameters[1]] = vfactory.add_const(-20.0)
    return limiter_block


def build_rms_breaker_switch(
        vfactory: VarFactory,
        name: str,
        symbol_prefix: str,
        closing_conductance: float,
        open_conductance: float,
) -> Block:
    """Build the balanced RMS breaker switch with an engagement input.

    The switch is a purely resistive two-terminal element: a breaker has no
    reactance of its own, and the external-grid Thevenin impedance is a
    separate Line. With ``e`` the engagement, ``gc`` the closing-conductance
    reference and ``g0`` the open-state snubber conductance, the switch
    current ``I`` (from the ``from`` to the ``to`` terminal) obeys::

        (1 - e) I = (e gc + (1 - e) g0) (Vf - Vt)

    * ``e = 0``: the switch is the ``g0`` snubber, ``I = g0 (Vf - Vt)``.
    * ``e = 1``: the left-hand side vanishes and the switch is ideal,
      ``Vf = Vt``, with ``I`` fixed by the network balance.
    * ``0 < e < 1``: the switch is the conductance ``g0 + gc e / (1 - e)``,
      i.e. a series resistance ``(1 - e) / (e gc)`` that decays to zero. It
      acts like a pre-insertion resistor: it limits the closing current and
      damps the exchange between the two networks while they merge.

    The partially engaged switch must not be an inductive impedance. A
    quasi-static reactance is an undamped rotation for the retained dq
    current states and control loops, so the closing transient rings and the
    PLL frequencies show large artificial excursions. The current is kept as
    a rectangular algebraic pair so the closed state is a finite,
    non-singular constraint instead of an infinite conductance.

    :param vfactory: Shared symbolic variable factory.
    :param name: Block name shown in the dynamic model editor.
    :param symbol_prefix: Short, instance-unique prefix for symbolic variables.
    :param closing_conductance: Closing-conductance reference ``gc`` in pu.
    :param open_conductance: Open-state snubber conductance ``g0`` in pu.
    :return: Switch electrical block.
    """
    # Terminal symbols keep the standard branch references so the switch is
    # connected to its two buses exactly like any other RMS branch.
    vmf: Var = vfactory.add_var(f"{symbol_prefix}_vmf", reference=VarPowerFlowReferenceType.Vmf)
    vaf: Var = vfactory.add_var(f"{symbol_prefix}_vaf", reference=VarPowerFlowReferenceType.Vaf)
    vmt: Var = vfactory.add_var(f"{symbol_prefix}_vmt", reference=VarPowerFlowReferenceType.Vmt)
    vat: Var = vfactory.add_var(f"{symbol_prefix}_vat", reference=VarPowerFlowReferenceType.Vat)
    engagement_input: Var = vfactory.add_var(f"{symbol_prefix}_eng_in")
    current_real: Var = vfactory.add_var(f"{symbol_prefix}_ir")
    current_imag: Var = vfactory.add_var(f"{symbol_prefix}_ii")
    pf: Var = vfactory.add_var(f"{symbol_prefix}_pf", reference=VarPowerFlowReferenceType.Pf)
    pt: Var = vfactory.add_var(f"{symbol_prefix}_pt", reference=VarPowerFlowReferenceType.Pt)
    qf: Var = vfactory.add_var(f"{symbol_prefix}_qf", reference=VarPowerFlowReferenceType.Qf)
    qt: Var = vfactory.add_var(f"{symbol_prefix}_qt", reference=VarPowerFlowReferenceType.Qt)

    # Switch parameters: open-state snubber conductance and the conductance
    # reference that sets the series resistance during the closing ramp.
    open_g: Var = vfactory.add_var(f"{symbol_prefix}_g_open")
    closing_g: Var = vfactory.add_var(f"{symbol_prefix}_g_close")

    # Rectangular terminal voltages. The switch equation is linear in the
    # phasors, which keeps the closed-state constraint Vf = Vt exact.
    one: Expr = vfactory.add_const(1.0)
    open_fraction: Expr = one - engagement_input
    vf_real: Expr = vmf * sym.cos(vaf)
    vf_imag: Expr = vmf * sym.sin(vaf)
    vt_real: Expr = vmt * sym.cos(vat)
    vt_imag: Expr = vmt * sym.sin(vat)
    dv_real: Expr = vf_real - vt_real
    dv_imag: Expr = vf_imag - vt_imag

    # Engaged conductance e gc + (1 - e) g0. It is real, so the current stays
    # in phase with the voltage across the switch for every engagement. The
    # snubber term vanishes when the switch is closed.
    engaged_g: Expr = engagement_input * closing_g + open_fraction * open_g

    return Block(
        name=name,
        algebraic_vars=list([current_real, current_imag, pf, pt, qf, qt]),
        algebraic_eqs=list([
            # Real and imaginary parts of the resistive switch current law.
            open_fraction * current_real - engaged_g * dv_real,
            open_fraction * current_imag - engaged_g * dv_imag,
            # Terminal powers: Sf = Vf conj(I) and St = -Vt conj(I).
            pf - (vf_real * current_real + vf_imag * current_imag),
            pt + (vt_real * current_real + vt_imag * current_imag),
            qf - (vf_imag * current_real - vf_real * current_imag),
            qt + (vt_imag * current_real - vt_real * current_imag),
        ]),
        in_vars=list([vmf, vaf, vmt, vat, engagement_input]),
        # Public outputs follow the standard line OUTPUT_CONN order
        # (Pf, Qf, Pt, Qt) so editor connections by position stay correct.
        out_vars=list([pf, qf, pt, qt]),
        event_dict=dict({
            open_g: vfactory.add_const(open_conductance),
            closing_g: vfactory.add_const(closing_conductance),
        }),
    )


def get_grid_breaker_rms(vfactory: VarFactory, name: str = "Grid_breaker_RMS",
                         symbol_prefix: str = "brk",
                         closing_conductance: float = 10.0,
                         open_conductance: float = 1e-8) -> BreakerRmsModel:
    """Build the GUI-composable S0 breaker SwitchDevice hierarchy.

    The SwitchDevice contains the breaker switch electrical block and a
    separate rate-limited engagement block. The external-grid Thevenin
    impedance is not part of this device: it is a normal Line with the
    standard RMS line template, connected in series on the source side.
    The switch is independent of that line: none of its parameters has to
    follow the line impedance.

    :param vfactory: Shared symbolic variable factory.
    :param name: Template name.
    :param symbol_prefix: Short, instance-unique prefix for symbolic variables.
    :param closing_conductance: Closing-conductance reference in pu. The switch
        series resistance during the closing ramp is ``(1 - e) / (e gc)``.
    :param open_conductance: Open-state snubber conductance in pu.
    :return: Breaker template and close input.
    """
    template: RmsModelTemplate = RmsModelTemplate(name=name)
    template.tpe = DeviceType.SwitchDevice
    switch_block: Block = build_rms_breaker_switch(
        vfactory=vfactory,
        name="RMS breaker switch",
        symbol_prefix=symbol_prefix,
        closing_conductance=closing_conductance,
        open_conductance=open_conductance,
    )
    engagement_block: Block = build_breaker_gradient_limiter_from_library(
        vfactory=vfactory,
        name="gradlim_const",
        symbol_prefix=symbol_prefix,
    )
    connect_signal(
        vfactory=vfactory,
        target=switch_block.in_vars[4],
        source=engagement_block.out_vars[0],
        shared_name="brk_engagement",
    )

    # The complete SwitchDevice remains a thin interface over two independently
    # reusable GUI blocks: the switch equations and close actuation.
    template.block.children = list([switch_block, engagement_block])
    template.block.in_vars = list([
        switch_block.in_vars[0], switch_block.in_vars[1],
        switch_block.in_vars[2], switch_block.in_vars[3],
        engagement_block.in_vars[0],
    ])
    template.block.out_vars = list([
        switch_block.out_vars[0], switch_block.out_vars[1],
        switch_block.out_vars[2], switch_block.out_vars[3],
        engagement_block.out_vars[0],
    ])
    template.block.external_mapping = dict({
        VarPowerFlowReferenceType.Vmf: switch_block.in_vars[0],
        VarPowerFlowReferenceType.Vaf: switch_block.in_vars[1],
        VarPowerFlowReferenceType.Vmt: switch_block.in_vars[2],
        VarPowerFlowReferenceType.Vat: switch_block.in_vars[3],
        VarPowerFlowReferenceType.Pf: switch_block.out_vars[0],
        VarPowerFlowReferenceType.Qf: switch_block.out_vars[1],
        VarPowerFlowReferenceType.Pt: switch_block.out_vars[2],
        VarPowerFlowReferenceType.Qt: switch_block.out_vars[3],
    })
    return BreakerRmsModel(
        template=template,
        close_command=engagement_block.in_vars[0],
        electrical_engagement=engagement_block.out_vars[0],
        library_blocks=list([engagement_block]),
    )
