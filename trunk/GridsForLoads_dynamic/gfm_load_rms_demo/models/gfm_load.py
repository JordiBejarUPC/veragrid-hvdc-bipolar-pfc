"""RMS-envelope model of the grid-forming load."""

import math

from VeraGridEngine.Devices.Dynamic.rms_template import RmsModelTemplate
from VeraGridEngine.Devices.Dynamic.var_factory import VarFactory
from VeraGridEngine.enumerations import DeviceType, VarPowerFlowReferenceType
from VeraGridEngine.Utils.Symbolic.block import Block
from VeraGridEngine.Utils.Symbolic.symbolic import Const, Expr, Var
import VeraGridEngine.Utils.Symbolic.symbolic as sym

from trunk.GridsForLoads_dynamic.complete_GFL_model.models.gfm_load import (
    get_gfm_dc_load_control,
    get_gfm_synchronizer,
)
from trunk.GridsForLoads_dynamic.gfm_load_rms_demo.models.common import (
    build_rms_pll,
    connect_signal,
)


class GfmLoadRmsModel:
    """Contain one GFM-load template and its directly addressable controls."""

    __slots__ = ("template", "power_command", "sync_start", "initially_synchronized",
                 "breaker_closed", "angle", "frequency", "dc_voltage", "dc_power",
                 "external_grid_voltage_magnitude_input", "external_grid_voltage_angle_input",
                 "external_grid_angle", "external_grid_frequency",
                 "synchronization_angle", "current_d", "current_q",
                 "current_reference_d", "current_reference_q",
                 "limited_current_d", "limited_current_q",
                 "converter_voltage_d", "converter_voltage_q", "midpoint_voltage")

    def __init__(self, template: RmsModelTemplate, power_command: Var, sync_start: Var,
                 initially_synchronized: Var, breaker_closed: Var, angle: Var,
                 frequency: Var, dc_voltage: Var, dc_power: Var,
                 external_grid_voltage_magnitude_input: Var,
                 external_grid_voltage_angle_input: Var,
                 external_grid_angle: Var, external_grid_frequency: Var,
                 synchronization_angle: Var, current_d: Var, current_q: Var,
                 current_reference_d: Var, current_reference_q: Var,
                 limited_current_d: Var, limited_current_q: Var,
                 converter_voltage_d: Var, converter_voltage_q: Var,
                 midpoint_voltage: Var) -> None:
        """Store the model and event variables without name-based lookup.

        :param template: Complete hierarchical RMS template.
        :param power_command: DC-process power command on the 2 MVA device base.
        :param sync_start: External-grid synchronization start command.
        :param initially_synchronized: Initial breaker-state selector.
        :param breaker_closed: Synchronism-qualified breaker output.
        :param angle: Internal LAGFM angle relative to the synchronous frame.
        :param frequency: LAGFM angular frequency in rad/s.
        :param dc_voltage: DC-link voltage in per unit.
        :param dc_power: Controlled DC-load power on the system base.
        :param external_grid_voltage_magnitude_input: External-grid PLL magnitude input connected to source ``Vm``.
        :param external_grid_voltage_angle_input: External-grid PLL angle input connected to source ``Va``.
        :param external_grid_angle: Measured external-grid PLL angle relative to the synchronous frame.
        :param external_grid_frequency: Measured external-grid PLL angular frequency in rad/s.
        :param synchronization_angle: GFM-load terminal-PLL angle used by the synchronizer.
        :param current_d: Grid-side d-axis current in peak pu.
        :param current_q: Grid-side q-axis current in peak pu.
        :param current_reference_d: Virtual-admittance d-axis current reference.
        :param current_reference_q: Virtual-admittance q-axis current reference.
        :param limited_current_d: Limited d-axis current reference.
        :param limited_current_q: Limited q-axis current reference.
        :param converter_voltage_d: Current-controller d-axis voltage command.
        :param converter_voltage_q: Current-controller q-axis voltage command.
        :param midpoint_voltage: RMS magnitude at the internal measurement node.
        :return: None.
        """
        self.template: RmsModelTemplate = template
        self.power_command: Var = power_command
        self.sync_start: Var = sync_start
        self.initially_synchronized: Var = initially_synchronized
        self.breaker_closed: Var = breaker_closed
        self.angle: Var = angle
        self.frequency: Var = frequency
        self.dc_voltage: Var = dc_voltage
        self.dc_power: Var = dc_power
        self.external_grid_voltage_magnitude_input: Var = external_grid_voltage_magnitude_input
        self.external_grid_voltage_angle_input: Var = external_grid_voltage_angle_input
        self.external_grid_angle: Var = external_grid_angle
        self.external_grid_frequency: Var = external_grid_frequency
        self.synchronization_angle: Var = synchronization_angle
        self.current_d: Var = current_d
        self.current_q: Var = current_q
        self.current_reference_d: Var = current_reference_d
        self.current_reference_q: Var = current_reference_q
        self.limited_current_d: Var = limited_current_d
        self.limited_current_q: Var = limited_current_q
        self.converter_voltage_d: Var = converter_voltage_d
        self.converter_voltage_q: Var = converter_voltage_q
        self.midpoint_voltage: Var = midpoint_voltage


def _build_lagfm_rms(vfactory: VarFactory, name: str, symbol_prefix: str) -> Block:
    """Build the exact slow LAGFM law in a synchronous RMS reference.

    :param vfactory: Shared symbolic variable factory.
    :param name: Block name.
    :param symbol_prefix: Short, instance-unique prefix for symbolic variables.
    :return: LAGFM controller with the same gains and power-base conversions as EMT.
    """
    # Compact symbols keep the controller equations readable in the GUI while
    # the block itself retains the descriptive ``name`` shown in the tree.
    vdc: Var = vfactory.add_var(f"{symbol_prefix}_vdc")
    pac: Var = vfactory.add_var(f"{symbol_prefix}_pac")
    idc: Var = vfactory.add_var(f"{symbol_prefix}_idc")
    sync_adjustment: Var = vfactory.add_var(f"{symbol_prefix}_sync")
    omega_grid: Var = vfactory.add_var(f"{symbol_prefix}_wg")
    theta: Var = vfactory.add_var(f"{symbol_prefix}_th")
    omega: Var = vfactory.add_var(f"{symbol_prefix}_w")
    energy_error: Var = vfactory.add_var(f"{symbol_prefix}_ee")
    power_error: Var = vfactory.add_var(f"{symbol_prefix}_pe")
    normalized_frequency: Var = vfactory.add_var(f"{symbol_prefix}_wn")
    internal_frequency_selected: Var = vfactory.add_var(f"{symbol_prefix}_sel")
    omega_base: Var = vfactory.add_var(f"{symbol_prefix}_wb")
    k_h: Var = vfactory.add_var(f"{symbol_prefix}_kh")
    k_p: Var = vfactory.add_var(f"{symbol_prefix}_kp")
    # Frame angle at rest published by the plant. It is read only by the
    # initialization of the controller angle.
    initial_theta: Var = vfactory.add_var(f"{symbol_prefix}_th0")
    k_h_value: float = (1.0 / 50.0) / (1.0 - 665.0 * 665.0 / (850.0 * 850.0))
    k_p_value: float = (
        0.8 * 2.0 * math.sqrt(k_h_value * 2.0 * (2.0 * math.pi * 50.0) * 2.0 / 0.04)
        / (k_h_value * 2.0 * (2.0 * math.pi * 50.0))
    )
    energy_expression: Expr = vdc * vdc - vfactory.add_const(1.0)
    power_expression: Expr = vfactory.add_const(2.0) * (pac + vdc * idc)
    normalized_expression: Expr = vfactory.add_const(1.0) + k_h * (
        sync_adjustment + energy_error - vfactory.add_const(0.5) * k_p * power_error
    )
    internal_omega: Expr = omega_base * normalized_frequency
    omega_expression: Expr = (
        internal_frequency_selected * internal_omega
        + (vfactory.add_const(1.0) - internal_frequency_selected) * omega_grid
    )
    return Block(
        name=name,
        state_vars=list([theta]),
        state_eqs=list([omega - omega_base]),
        algebraic_vars=list([energy_error, power_error, normalized_frequency, omega]),
        algebraic_eqs=list([
            energy_error - energy_expression,
            power_error - power_expression,
            normalized_frequency - normalized_expression,
            omega - omega_expression,
        ]),
        # The last input carries the initial operating point of the plant
        # and appears only in ``init_eqs``; the control law does not read it.
        in_vars=list([vdc, pac, idc, sync_adjustment, omega_grid, initial_theta]),
        out_vars=list([theta, omega]),
        # The controller starts at nominal frequency. The energy and power
        # feedback quantities belong to the closed electrical loop: their
        # runtime algebraic assignments stay out of the explicit graph so that
        # legitimate feedback loop is not turned into a false initialization
        # dependency cycle. The initial angle is the phase of the internal
        # voltage behind the plant and the virtual impedance; the plant
        # supplies it through the initialization input because it depends on
        # the plant impedance.
        init_eqs=dict({theta: initial_theta, omega: omega_base}),
        event_dict=dict({
            internal_frequency_selected: vfactory.add_const(1.0),
            omega_base: vfactory.add_const(2.0 * math.pi * 50.0),
            k_h: vfactory.add_const(k_h_value),
            k_p: vfactory.add_const(k_p_value),
        }),
    )


def _build_gfm_rms_plant(vfactory: VarFactory, name: str, symbol_prefix: str) -> Block:
    """Build the balanced dq form of the complete two-section EMT plant.

    The conversion removes duplicated phase coordinates and the differential
    current mode of the 1 MOhm branch, whose 0.087 microsecond time constant is
    outside the RMS bandwidth. Both RL sections, both reconstructed section
    currents, the active parallel branch, the internal measurement node and the
    DC-link energy state remain represented.

    The plant also publishes the initial operating point needed by the
    controls: the frame angle at which the control is at rest (``th0``) and
    the converter voltage that holds the reactor currents steady (``ed0``,
    ``eq0``). They are plain outputs that feed nothing back; the controls
    read them only in their initialization equations. Each block can
    therefore be initialized from its own ports, which is what allows the
    device to be assembled block by block.

    :param vfactory: Shared symbolic variable factory.
    :param name: Block name.
    :param symbol_prefix: Short, instance-unique prefix for symbolic variables.
    :return: RMS dq plant retaining the control-relevant EMT electrical and DC dynamics.
    """
    # Terminal voltage is supplied as a positive-sequence RMS phasor. Internal
    # controller voltages and currents use peak-valued voltage-aligned dq axes.
    vm: Var = vfactory.add_var(f"{symbol_prefix}_vm", reference=VarPowerFlowReferenceType.Vm)
    va: Var = vfactory.add_var(f"{symbol_prefix}_va", reference=VarPowerFlowReferenceType.Va)
    theta: Var = vfactory.add_var(f"{symbol_prefix}_th")
    omega: Var = vfactory.add_var(f"{symbol_prefix}_w")
    converter_voltage_d: Var = vfactory.add_var(f"{symbol_prefix}_ed")
    converter_voltage_q: Var = vfactory.add_var(f"{symbol_prefix}_eq")
    idc_load: Var = vfactory.add_var(f"{symbol_prefix}_idl")

    common_current_d: Var = vfactory.add_var(f"{symbol_prefix}_id")
    common_current_q: Var = vfactory.add_var(f"{symbol_prefix}_iq")
    grid_current_d: Var = vfactory.add_var(f"{symbol_prefix}_igd")
    grid_current_q: Var = vfactory.add_var(f"{symbol_prefix}_igq")
    converter_current_d: Var = vfactory.add_var(f"{symbol_prefix}_icd")
    converter_current_q: Var = vfactory.add_var(f"{symbol_prefix}_icq")
    vdc: Var = vfactory.add_var(f"{symbol_prefix}_vdc")
    midpoint_d: Var = vfactory.add_var(f"{symbol_prefix}_md")
    midpoint_q: Var = vfactory.add_var(f"{symbol_prefix}_mq")
    midpoint_vm: Var = vfactory.add_var(f"{symbol_prefix}_mvm")
    midpoint_va: Var = vfactory.add_var(f"{symbol_prefix}_mva")
    p_terminal: Var = vfactory.add_var(f"{symbol_prefix}_p", reference=VarPowerFlowReferenceType.P)
    q_terminal: Var = vfactory.add_var(f"{symbol_prefix}_q", reference=VarPowerFlowReferenceType.Q)
    p_converter: Var = vfactory.add_var(f"{symbol_prefix}_pc")
    idc_converter: Var = vfactory.add_var(f"{symbol_prefix}_idc")
    section_resistance: Var = vfactory.add_var(f"{symbol_prefix}_r")
    section_reactance: Var = vfactory.add_var(f"{symbol_prefix}_x")
    parallel_conductance: Var = vfactory.add_var(f"{symbol_prefix}_g")
    dc_capacitance: Var = vfactory.add_var(f"{symbol_prefix}_c")
    omega_base: Expr = vfactory.add_const(2.0 * math.pi * 50.0)
    section_inductance: Expr = section_reactance / omega_base
    terminal_d: Expr = (
        vfactory.add_const(math.sqrt(2.0)) * vm * sym.cos(va - theta)
    )
    terminal_q: Expr = (
        vfactory.add_const(math.sqrt(2.0)) * vm * sym.sin(theta - va)
    )
    midpoint_voltage_squared: Expr = midpoint_d * midpoint_d + midpoint_q * midpoint_q
    minimum_peak_voltage_squared: Expr = vfactory.add_const(1.0e-12)
    midpoint_is_energized: Expr = (
        midpoint_voltage_squared >= minimum_peak_voltage_squared
    ).to_expression()
    safe_midpoint_d_for_angle: Expr = (
        midpoint_is_energized * midpoint_d
        + (vfactory.add_const(1.0) - midpoint_is_energized)
        * vfactory.add_const(1.0e-6)
    )

    # The two EMT section currents contain one common RMS current and one
    # differential current through the 1 MOhm parallel branch. The latter has
    # an approximately 0.087 microsecond time constant, far outside the RMS
    # bandwidth. Eliminate only that fast mode by imposing its exact rotating-
    # frame steady manifold. The shunt current and both section currents remain
    # available algebraically to the measurements and controls.
    differential_resistance: Expr = (
        vfactory.add_const(2.0) / parallel_conductance + section_resistance
    )
    rotational_reactance: Expr = section_inductance * omega
    differential_denominator: Expr = (
        differential_resistance * differential_resistance
        + rotational_reactance * rotational_reactance
    )
    differential_voltage_d: Expr = converter_voltage_d - terminal_d
    differential_voltage_q: Expr = converter_voltage_q - terminal_q
    differential_current_d: Expr = (
        differential_resistance * differential_voltage_d
        - rotational_reactance * differential_voltage_q
    ) / differential_denominator
    differential_current_q: Expr = (
        rotational_reactance * differential_voltage_d
        + differential_resistance * differential_voltage_q
    ) / differential_denominator
    grid_current_d_expression: Expr = (
        common_current_d + vfactory.add_const(0.5) * differential_current_d
    )
    grid_current_q_expression: Expr = (
        common_current_q + vfactory.add_const(0.5) * differential_current_q
    )
    converter_current_d_expression: Expr = (
        common_current_d - vfactory.add_const(0.5) * differential_current_d
    )
    converter_current_q_expression: Expr = (
        common_current_q - vfactory.add_const(0.5) * differential_current_q
    )
    midpoint_d_expression: Expr = (
        converter_voltage_d - differential_current_d / parallel_conductance
    )
    midpoint_q_expression: Expr = (
        converter_voltage_q - differential_current_q / parallel_conductance
    )
    common_current_d_derivative: Expr = (
        converter_voltage_d - terminal_d
        - vfactory.add_const(2.0) * section_resistance * common_current_d
    ) / (vfactory.add_const(2.0) * section_inductance) - omega * common_current_q
    common_current_q_derivative: Expr = (
        converter_voltage_q - terminal_q
        - vfactory.add_const(2.0) * section_resistance * common_current_q
    ) / (vfactory.add_const(2.0) * section_inductance) + omega * common_current_d

    p_terminal_expression: Expr = vfactory.add_const(0.5) * (
        terminal_d * grid_current_d + terminal_q * grid_current_q
    )
    # Injected complex power S = V conj(I) / 2 with the phasors of the reactor
    # equations above, V = d - j q and I = id - j iq. The same phasor
    # convention must be used here: with the opposite sign of Q the network
    # would see the series reactors as capacitors.
    q_terminal_expression: Expr = vfactory.add_const(0.5) * (
        terminal_d * grid_current_q - terminal_q * grid_current_d
    )
    # Simulink's Pac meter multiplies converter voltage by the grid-side current.
    # Retaining that exact measurement avoids changing the LAGFM feedback signal.
    p_converter_expression: Expr = vfactory.add_const(0.5) * (
        converter_voltage_d * grid_current_d + converter_voltage_q * grid_current_q
    )

    # ----- Explicit initialization from the power-flow operating point -----
    # Every expression below is the steady-state form of an equation of this
    # block, so the plant starts at rest when the power flow describes the
    # operating point of the controls. The terminal powers are inverted first:
    # they are the two algebraic power equations solved for the grid current.
    terminal_voltage_squared: Expr = terminal_d * terminal_d + terminal_q * terminal_q
    grid_current_d_initial: Expr = vfactory.add_const(2.0) * (
        p_terminal * terminal_d - q_terminal * terminal_q
    ) / terminal_voltage_squared
    grid_current_q_initial: Expr = vfactory.add_const(2.0) * (
        p_terminal * terminal_q + q_terminal * terminal_d
    ) / terminal_voltage_squared
    # The grid current is the common current plus half the current of the
    # parallel branch, and at rest that branch current is itself proportional
    # to the common current. ``grid = gain * common`` is therefore a constant
    # rotation and scaling, inverted here to obtain the two current states.
    gain_parallel: Expr = vfactory.add_const(1.0) + (
        differential_resistance * section_resistance
        + rotational_reactance * rotational_reactance
    ) / differential_denominator
    gain_quadrature: Expr = rotational_reactance * (
        section_resistance - differential_resistance
    ) / differential_denominator
    gain_squared: Expr = gain_parallel * gain_parallel + gain_quadrature * gain_quadrature
    common_current_d_initial: Expr = (
        gain_parallel * grid_current_d + gain_quadrature * grid_current_q
    ) / gain_squared
    common_current_q_initial: Expr = (
        gain_parallel * grid_current_q - gain_quadrature * grid_current_d
    ) / gain_squared

    # ----- Initial operating point published to the controls -----
    initial_frame_angle: Var = vfactory.add_var(f"{symbol_prefix}_th0")
    steady_voltage_d: Var = vfactory.add_var(f"{symbol_prefix}_ed0")
    steady_voltage_q: Var = vfactory.add_var(f"{symbol_prefix}_eq0")
    # Copies of the virtual-admittance reference voltage and impedance. The
    # frame angle at rest depends on them, and the plant cannot read the
    # parameters of another block, so they are declared here as well. They
    # are used only by ``th0`` and must equal the virtual-admittance values;
    # a mismatch only makes the simulation start with a small transient.
    initial_reference_d: Var = vfactory.add_var(f"{symbol_prefix}_ini_vdr")
    initial_reference_q: Var = vfactory.add_var(f"{symbol_prefix}_ini_vqr")
    initial_virtual_resistance: Var = vfactory.add_var(f"{symbol_prefix}_ini_r")
    initial_virtual_reactance: Var = vfactory.add_var(f"{symbol_prefix}_ini_x")
    # Frame angle. In its own frame the virtual admittance holds the
    # reference voltage behind the virtual impedance plus the grid-side
    # reactor section. Building that internal voltage in the frame aligned
    # with the terminal voltage gives its phase relative to the terminal,
    # which is the frame angle at which the control is in steady state. The
    # reactor reactance is taken at nominal frequency, the initial frequency
    # of the controller. Only power-flow quantities enter, so the angle does
    # not depend on the control frame itself.
    internal_resistance: Expr = section_resistance + initial_virtual_resistance
    internal_reactance: Expr = section_reactance + initial_virtual_reactance
    terminal_peak: Expr = vfactory.add_const(math.sqrt(2.0)) * vm
    aligned_current_d: Expr = vfactory.add_const(math.sqrt(2.0)) * p_terminal / vm
    aligned_current_q: Expr = vfactory.add_const(math.sqrt(2.0)) * q_terminal / vm
    internal_voltage_d: Expr = (
        terminal_peak
        + internal_resistance * aligned_current_d + internal_reactance * aligned_current_q
    )
    internal_voltage_q: Expr = (
        internal_resistance * aligned_current_q - internal_reactance * aligned_current_d
    )
    # The last term is the angle of the reference voltage inside the control
    # frame; it is zero for the default reference (d = sqrt(2), q = 0).
    initial_frame_angle_expression: Expr = (
        va + sym.atan2(-internal_voltage_q, internal_voltage_d)
        - sym.atan2(-initial_reference_q, initial_reference_d)
    )
    # Converter voltage that keeps the reactor currents steady: the
    # internal-node voltage plus the drop of the converter-side reactor
    # section, which carries the converter-side current.
    steady_voltage_d_expression: Expr = (
        midpoint_d + section_resistance * converter_current_d
        + rotational_reactance * converter_current_q
    )
    steady_voltage_q_expression: Expr = (
        midpoint_q + section_resistance * converter_current_q
        - rotational_reactance * converter_current_d
    )
    return Block(
        name=name,
        state_vars=list([common_current_d, common_current_q, vdc]),
        state_eqs=list([
            common_current_d_derivative,
            common_current_q_derivative,
            (idc_converter - idc_load) / dc_capacitance,
        ]),
        algebraic_vars=list([
            grid_current_d, grid_current_q,
            converter_current_d, converter_current_q,
            midpoint_d, midpoint_q, midpoint_vm, midpoint_va,
            p_terminal, q_terminal, p_converter, idc_converter,
            initial_frame_angle, steady_voltage_d, steady_voltage_q,
        ]),
        algebraic_eqs=list([
            grid_current_d - grid_current_d_expression,
            grid_current_q - grid_current_q_expression,
            converter_current_d - converter_current_d_expression,
            converter_current_q - converter_current_q_expression,
            midpoint_d - midpoint_d_expression,
            midpoint_q - midpoint_q_expression,
            # Newton evaluates the initialization Jacobian before the internal
            # node has acquired its energized solution. At exactly (0, 0), the
            # derivatives of both sqrt(d^2+q^2) and atan2(q,d) are undefined.
            # The lower branch is used only for that unenergized numerical
            # seed; above 1e-12 peak-voltage-squared these are the exact polar
            # transformations used by the physical RMS model.
            midpoint_vm - sym.sqrt(
                sym.max(midpoint_voltage_squared, minimum_peak_voltage_squared)
                / vfactory.add_const(2.0)
            ),
            midpoint_va - (
                theta + sym.atan2(-midpoint_q, safe_midpoint_d_for_angle)
            ),
            p_terminal - p_terminal_expression,
            q_terminal - q_terminal_expression,
            p_converter - p_converter_expression,
            idc_converter + p_converter / sym.max(vdc, vfactory.add_const(1e-8)),
            # Operating-point outputs. They are explicit functions of the
            # variables above and are not used by any equation of the plant.
            initial_frame_angle - initial_frame_angle_expression,
            steady_voltage_d - steady_voltage_d_expression,
            steady_voltage_q - steady_voltage_q_expression,
        ]),
        in_vars=list([
            vm, va, theta, omega,
            converter_voltage_d, converter_voltage_q, idc_load,
        ]),
        out_vars=list([
            p_terminal, q_terminal, vdc, p_converter,
            midpoint_d, midpoint_q, midpoint_vm, midpoint_va,
            grid_current_d, grid_current_q,
            converter_current_d, converter_current_q,
            initial_frame_angle, steady_voltage_d, steady_voltage_q,
        ]),
        # Vdc starts at its nominal value, as required by the energized-island
        # startup. The currents start at the power-flow consumption and the
        # internal-node voltage follows from the steady drop of the grid-side
        # reactor section, which carries the grid current.
        init_eqs=dict({
            vdc: vfactory.add_const(1.0),
            grid_current_d: grid_current_d_initial,
            grid_current_q: grid_current_q_initial,
            common_current_d: common_current_d_initial,
            common_current_q: common_current_q_initial,
            # The two section currents are ``common -/+ half the parallel
            # current``, so the converter-side one is ``2 common - grid``.
            converter_current_d: vfactory.add_const(2.0) * common_current_d - grid_current_d,
            converter_current_q: vfactory.add_const(2.0) * common_current_q - grid_current_q,
            midpoint_d: (
                terminal_d + section_resistance * grid_current_d
                + rotational_reactance * grid_current_q
            ),
            midpoint_q: (
                terminal_q + section_resistance * grid_current_q
                - rotational_reactance * grid_current_d
            ),
            # Operating point handed to the LAGFM controller and to the
            # current controller.
            initial_frame_angle: initial_frame_angle_expression,
            steady_voltage_d: steady_voltage_d_expression,
            steady_voltage_q: steady_voltage_q_expression,
        }),
        event_dict=dict({
            section_resistance: vfactory.add_const(0.02),
            section_reactance: vfactory.add_const(0.20),
            parallel_conductance: vfactory.add_const(
                (33.0e3 * 33.0e3 / 4.0e6) / 1.0e6
            ),
            dc_capacitance: vfactory.add_const(0.02),
            initial_reference_d: vfactory.add_const(math.sqrt(2.0)),
            initial_reference_q: vfactory.add_const(0.0),
            initial_virtual_resistance: vfactory.add_const(0.04),
            initial_virtual_reactance: vfactory.add_const(0.40),
        }),
    )


def _build_gfm_virtual_admittance_rms(
        vfactory: VarFactory,
        name: str,
        symbol_prefix: str,
) -> Block:
    """Build the minimal dq realization of the validated virtual admittance.

    The EMT implementation realizes four second-order transfer paths separately.
    Under the balanced positive-sequence assumption their transfer matrix has an
    exact two-state coupled realization, retaining the same poles, zeros and
    steady-state gain without retaining redundant phase coordinates.

    :param vfactory: Shared symbolic variable factory.
    :param name: Block name.
    :param symbol_prefix: Short, instance-unique prefix for symbolic variables.
    :return: Two-state virtual-admittance controller.
    """
    voltage_d: Var = vfactory.add_var(f"{symbol_prefix}_vd")
    voltage_q: Var = vfactory.add_var(f"{symbol_prefix}_vq")
    current_d_reference: Var = vfactory.add_var(f"{symbol_prefix}_idr")
    current_q_reference: Var = vfactory.add_var(f"{symbol_prefix}_iqr")
    voltage_d_reference: Var = vfactory.add_var(f"{symbol_prefix}_vdr")
    voltage_q_reference: Var = vfactory.add_var(f"{symbol_prefix}_vqr")
    virtual_resistance: Var = vfactory.add_var(f"{symbol_prefix}_r")
    virtual_reactance: Var = vfactory.add_var(f"{symbol_prefix}_x")
    omega_base: Expr = vfactory.add_const(2.0 * math.pi * 50.0)
    virtual_inductance: Expr = virtual_reactance / omega_base
    voltage_error_d: Expr = voltage_d_reference - voltage_d
    voltage_error_q: Expr = voltage_q_reference - voltage_q
    # Steady-state solution of the two state equations below for the current
    # references: the static virtual admittance applied to the voltage error.
    admittance_denominator: Expr = (
        virtual_resistance * virtual_resistance + virtual_reactance * virtual_reactance
    )
    current_d_initial: Expr = (
        virtual_resistance * voltage_error_d - virtual_reactance * voltage_error_q
    ) / admittance_denominator
    current_q_initial: Expr = (
        virtual_reactance * voltage_error_d + virtual_resistance * voltage_error_q
    ) / admittance_denominator
    return Block(
        name=name,
        state_vars=list([current_d_reference, current_q_reference]),
        state_eqs=list([
            (
                voltage_error_d
                - virtual_resistance * current_d_reference
                - virtual_reactance * current_q_reference
            ) / virtual_inductance,
            (
                voltage_error_q
                - virtual_resistance * current_q_reference
                + virtual_reactance * current_d_reference
            ) / virtual_inductance,
        ]),
        in_vars=list([voltage_d, voltage_q]),
        out_vars=list([current_d_reference, current_q_reference]),
        # These controller states close the voltage/current feedback loop.
        # They start at the steady state of the control law for the initial
        # internal-node voltage; the control law itself is unchanged.
        init_eqs=dict({
            current_d_reference: current_d_initial,
            current_q_reference: current_q_initial,
        }),
        event_dict=dict({
            voltage_d_reference: vfactory.add_const(math.sqrt(2.0)),
            voltage_q_reference: vfactory.add_const(0.0),
            # The generic source template defaults to 0.18 + j1.80 pu, but
            # every validated complete-GridForLoads case replaces it with the
            # 4 MVA system-base values below before simulation.
            virtual_resistance: vfactory.add_const(0.04),
            virtual_reactance: vfactory.add_const(0.40),
        }),
    )


def _build_gfm_current_limiter_rms(
        vfactory: VarFactory,
        name: str,
        symbol_prefix: str,
) -> Block:
    """Build the d-aligned form of the validated GFM-load current limiter.

    The source model gives priority to its axis named ``d``. After converting
    its voltage-aligned qd convention to conventional voltage-aligned dq, that
    physical priority belongs to the new q axis.

    :param vfactory: Shared symbolic variable factory.
    :param name: Block name.
    :param symbol_prefix: Short, instance-unique prefix for symbolic variables.
    :return: Algebraic circular limiter with the original physical priority.
    """
    current_d_reference: Var = vfactory.add_var(f"{symbol_prefix}_idr")
    current_q_reference: Var = vfactory.add_var(f"{symbol_prefix}_iqr")
    current_d_limited: Var = vfactory.add_var(f"{symbol_prefix}_idl")
    current_q_limited: Var = vfactory.add_var(f"{symbol_prefix}_iql")
    maximum_current: Var = vfactory.add_var(f"{symbol_prefix}_imax")
    current_q_expression: Expr = sym.max(
        -maximum_current,
        sym.min(current_q_reference, maximum_current),
    )
    current_d_capacity: Expr = sym.sqrt(sym.max(
        maximum_current * maximum_current
        - current_q_expression * current_q_expression,
        vfactory.add_const(0.0),
    ))
    current_d_expression: Expr = sym.max(
        -current_d_capacity,
        sym.min(current_d_reference, current_d_capacity),
    )
    return Block(
        name=name,
        algebraic_vars=list([current_d_limited, current_q_limited]),
        algebraic_eqs=list([
            current_d_limited - current_d_expression,
            current_q_limited - current_q_expression,
        ]),
        in_vars=list([current_d_reference, current_q_reference]),
        out_vars=list([current_d_limited, current_q_limited]),
        # Limiter outputs are algebraic members of the closed loop and are
        # still defined by their ordinary algebraic residuals. Their explicit
        # expressions are listed so the current-controller integrators, which
        # depend on the limited references, can be initialized explicitly.
        init_eqs=dict({
            current_d_limited: current_d_expression,
            current_q_limited: current_q_expression,
        }),
        event_dict=dict({
            # Use the effective 4 MVA system-base setting from the complete EMT
            # benchmark. The lower 1.1*sqrt(2)/3 value is only the generic
            # template default and is overridden in every validated case.
            maximum_current: vfactory.add_const(0.5 * 1.1 * math.sqrt(2.0)),
        }),
    )


def _build_gfm_current_controller_rms(
        vfactory: VarFactory,
        name: str,
        symbol_prefix: str,
) -> Block:
    """Build the continuous dq form of the validated GFM current PI.

    Feed-forward, cross-coupling compensation, enable gates and gains are kept.
    Only the EMT inverse dq/abc transform and its 10 microsecond sample delay are
    removed; retaining that delay at the RMS step would enlarge it artificially.

    :param vfactory: Shared symbolic variable factory.
    :param name: Block name.
    :param symbol_prefix: Short, instance-unique prefix for symbolic variables.
    :return: Two-state d-aligned current controller.
    """
    current_d: Var = vfactory.add_var(f"{symbol_prefix}_id")
    current_q: Var = vfactory.add_var(f"{symbol_prefix}_iq")
    omega: Var = vfactory.add_var(f"{symbol_prefix}_w")
    current_d_limited: Var = vfactory.add_var(f"{symbol_prefix}_idl")
    current_q_limited: Var = vfactory.add_var(f"{symbol_prefix}_iql")
    integrator_d: Var = vfactory.add_var(f"{symbol_prefix}_xd")
    integrator_q: Var = vfactory.add_var(f"{symbol_prefix}_xq")
    converter_voltage_d: Var = vfactory.add_var(f"{symbol_prefix}_ed")
    converter_voltage_q: Var = vfactory.add_var(f"{symbol_prefix}_eq")
    filter_resistance: Var = vfactory.add_var(f"{symbol_prefix}_r")
    filter_reactance: Var = vfactory.add_var(f"{symbol_prefix}_x")
    voltage_feedforward_d: Var = vfactory.add_var(f"{symbol_prefix}_ffd")
    voltage_feedforward_q: Var = vfactory.add_var(f"{symbol_prefix}_ffq")
    pi_enable: Var = vfactory.add_var(f"{symbol_prefix}_pie")
    output_enable: Var = vfactory.add_var(f"{symbol_prefix}_oute")
    # Converter voltage that holds the plant currents steady. The plant
    # publishes it; it is read only by the initialization equations below.
    converter_voltage_d_initial: Var = vfactory.add_var(f"{symbol_prefix}_ed0")
    converter_voltage_q_initial: Var = vfactory.add_var(f"{symbol_prefix}_eq0")
    omega_base: Expr = vfactory.add_const(2.0 * math.pi * 50.0)
    filter_inductance: Expr = filter_reactance / omega_base
    control_time_constant: Expr = vfactory.add_const(0.001)
    proportional_gain: Expr = filter_inductance / control_time_constant
    integral_gain: Expr = filter_resistance / control_time_constant
    error_d: Expr = pi_enable * (current_d_limited - current_d)
    error_q: Expr = pi_enable * (current_q_limited - current_q)
    converter_voltage_d_expression: Expr = output_enable * (
        voltage_feedforward_d
        + proportional_gain * error_d
        + integrator_d
        + omega * filter_inductance * current_q
    )
    converter_voltage_q_expression: Expr = output_enable * (
        voltage_feedforward_q
        + proportional_gain * error_q
        + integrator_q
        - omega * filter_inductance * current_d
    )
    return Block(
        name=name,
        state_vars=list([integrator_d, integrator_q]),
        state_eqs=list([integral_gain * error_d, integral_gain * error_q]),
        algebraic_vars=list([converter_voltage_d, converter_voltage_q]),
        algebraic_eqs=list([
            converter_voltage_d - converter_voltage_d_expression,
            converter_voltage_q - converter_voltage_q_expression,
        ]),
        # The last two inputs carry the initial operating point of the plant
        # and appear only in ``init_eqs``; no control equation reads them.
        in_vars=list([
            current_d, current_q, omega,
            current_d_limited, current_q_limited,
            converter_voltage_d_initial, converter_voltage_q_initial,
        ]),
        out_vars=list([converter_voltage_d, converter_voltage_q]),
        # Each PI integrator starts at the value that reproduces the initial
        # voltage command: the enabled output equation solved for the
        # integrator. The voltage command itself starts at the converter
        # voltage required by the plant at the power-flow operating point,
        # which the plant supplies through the two initialization inputs
        # because it depends on the plant impedance.
        init_eqs=dict({
            converter_voltage_d: converter_voltage_d_initial,
            converter_voltage_q: converter_voltage_q_initial,
            integrator_d: (
                converter_voltage_d - voltage_feedforward_d
                - proportional_gain * error_d - omega * filter_inductance * current_q
            ),
            integrator_q: (
                converter_voltage_q - voltage_feedforward_q
                - proportional_gain * error_q + omega * filter_inductance * current_d
            ),
        }),
        event_dict=dict({
            filter_resistance: vfactory.add_const(0.02),
            filter_reactance: vfactory.add_const(0.20),
            voltage_feedforward_d: vfactory.add_const(math.sqrt(2.0)),
            voltage_feedforward_q: vfactory.add_const(0.0),
            pi_enable: vfactory.add_const(1.0),
            output_enable: vfactory.add_const(1.0),
        }),
    )


def get_complete_gfm_load_rms(vfactory: VarFactory, name: str = "GFM_complete_load_RMS") -> GfmLoadRmsModel:
    """Assemble the RMS-envelope GFM load from the validated EMT controllers.

    :param vfactory: Shared symbolic variable factory.
    :param name: Composite template name.
    :return: Complete GFM-load model and direct control handles.
    """
    template: RmsModelTemplate = RmsModelTemplate(name=name)
    template.tpe = DeviceType.LoadDevice
    plant: Block = _build_gfm_rms_plant(vfactory, "GFM RMS electrical plant", "gfl")
    dc_control: Block = get_gfm_dc_load_control(vfactory, "dc").block
    dc_control.name = "GFM RMS DC-load control"
    pll: Block = build_rms_pll(vfactory, "GFM RMS terminal PLL", "gfl_pll")
    external_pll: Block = build_rms_pll(
        vfactory, "External-grid RMS PLL", "grid_pll",
    )
    synchronizer: Block = get_gfm_synchronizer(vfactory, "sy").block
    synchronizer.name = "GFM RMS synchronizer"
    lagfm: Block = _build_lagfm_rms(vfactory, "GFM RMS LAGFM controller", "gfl_lag")
    virtual_admittance: Block = _build_gfm_virtual_admittance_rms(
        vfactory, "GFM RMS virtual admittance", "gfl_va",
    )
    limiter: Block = _build_gfm_current_limiter_rms(
        vfactory, "GFM RMS current limiter", "gfl_lim",
    )
    current_controller: Block = _build_gfm_current_controller_rms(
        vfactory, "GFM RMS current controller", "gfl_cc",
    )

    # The webinar starts from a low energized operating point rather than the
    # EMT operational endpoint. Only initial command values change; controller
    # equations, limits and ramp rate remain exactly those of the EMT model.
    dc_parameters: list[Var] = list(dc_control.event_dict.keys())
    dc_modes: list[Var] = list(dc_control.mode_dict.keys())

    dc_control.event_dict[dc_parameters[0]] = vfactory.add_const(0.20)
    dc_control.mode_dict = dict({dc_modes[0]: vfactory.add_const(0.20)})
    # The EMT Delay2 is exactly 10 microseconds. Reusing accepted-step
    # ``sampled_value`` at 0.25 ms would enlarge that physical delay by 25.
    # The RMS envelope therefore exposes the continuous calculated current and
    # retains only the original command ramp procedural entry.
    dc_control.out_vars = list([dc_control.algebraic_vars[2], dc_control.out_vars[1]])
    dc_control.procedural_logic = list([dc_control.procedural_logic[0]])

    synchronizer_parameters: list[Var] = list(synchronizer.event_dict.keys())
    synchronizer_modes: list[Var] = list(synchronizer.mode_dict.keys())

    synchronizer.event_dict[synchronizer_parameters[0]] = vfactory.add_const(0.0)
    synchronizer.event_dict[synchronizer_parameters[1]] = vfactory.add_const(0.0)
    synchronizer.mode_dict[synchronizer_modes[0]] = vfactory.add_const(0.0)

    # Simulink's ``Load PLL`` receives ``v_abc_lag`` from the three-phase
    # measurement immediately outside the GFM-load subsystem. In the RMS
    # network this is the load-terminal bus phasor, not the midpoint between
    # the two retained RL sections.
    connect_signal(vfactory, pll.in_vars[0], plant.in_vars[0], "gfl_vm")
    connect_signal(vfactory, pll.in_vars[1], plant.in_vars[1], "gfl_va")
    connect_signal(vfactory, virtual_admittance.in_vars[0], plant.out_vars[4], "gfl_md")
    connect_signal(vfactory, virtual_admittance.in_vars[1], plant.out_vars[5], "gfl_mq")
    connect_signal(
        vfactory, limiter.in_vars[0], virtual_admittance.out_vars[0], "gfl_idr",
    )
    connect_signal(
        vfactory, limiter.in_vars[1], virtual_admittance.out_vars[1], "gfl_iqr",
    )

    # The source Simulink subsystem receives ``lag_angle`` and ``lag_w`` from
    # the two outputs of its terminal-voltage ``Load PLL``. They are not the
    # internal LAGFM oscillator angle and frequency. This distinction matters
    # under load because the retained RL sections create a physical angle drop
    # between the controlled internal voltage and the breaker-side voltage.
    # The external PLL is part of the GFM-load hierarchy, but its voltage
    # measurement comes from the remote source bus. The case connects its two
    # explicit root inputs to the official voltage-source ``Vm`` and ``Va``
    # variables. This prevents the synchronizer from accidentally comparing
    # the load-terminal PLL with a second measurement of the same load bus.
    connect_signal(
        vfactory, synchronizer.in_vars[0], external_pll.out_vars[0], "gfl_th_grid",
    )
    connect_signal(vfactory, synchronizer.in_vars[1], pll.out_vars[0], "gfl_pll_th")
    connect_signal(
        vfactory, synchronizer.in_vars[2], external_pll.out_vars[1], "gfl_w_grid",
    )
    connect_signal(vfactory, synchronizer.in_vars[3], pll.out_vars[1], "gfl_pll_w")

    connect_signal(vfactory, dc_control.in_vars[0], plant.out_vars[2], "gfl_vdc")
    connect_signal(vfactory, plant.in_vars[6], dc_control.out_vars[0], "gfl_idl")
    connect_signal(vfactory, lagfm.in_vars[0], plant.out_vars[2], "gfl_vdc")
    connect_signal(vfactory, lagfm.in_vars[1], plant.out_vars[3], "gfl_pc")
    connect_signal(vfactory, lagfm.in_vars[2], dc_control.out_vars[0], "gfl_idl")
    connect_signal(vfactory, lagfm.in_vars[3], synchronizer.out_vars[1], "gfl_sync")
    connect_signal(vfactory, lagfm.in_vars[4], pll.out_vars[1], "gfl_pll_w")
    connect_signal(vfactory, plant.in_vars[2], lagfm.out_vars[0], "gfl_th")
    connect_signal(vfactory, plant.in_vars[3], lagfm.out_vars[1], "gfl_w")

    connect_signal(vfactory, current_controller.in_vars[0], plant.out_vars[8], "gfl_igd")
    connect_signal(vfactory, current_controller.in_vars[1], plant.out_vars[9], "gfl_igq")
    connect_signal(vfactory, current_controller.in_vars[2], lagfm.out_vars[1], "gfl_w")
    connect_signal(
        vfactory, current_controller.in_vars[3], limiter.out_vars[0], "gfl_idl_ref",
    )
    connect_signal(
        vfactory, current_controller.in_vars[4], limiter.out_vars[1], "gfl_iql_ref",
    )
    connect_signal(vfactory, plant.in_vars[4], current_controller.out_vars[0], "gfl_ed")
    connect_signal(vfactory, plant.in_vars[5], current_controller.out_vars[1], "gfl_eq")

    # ----- Initialization signals -----
    # The plant publishes the operating point and the two blocks that need it
    # read it through ordinary inputs. Every initialization equation therefore
    # uses only variables of its own block, so the same blocks can be imported
    # one by one and connected by hand. No control equation reads these
    # signals.
    connect_signal(vfactory, lagfm.in_vars[5], plant.out_vars[12], "gfl_th0")
    connect_signal(vfactory, current_controller.in_vars[5], plant.out_vars[13], "gfl_ed0")
    connect_signal(vfactory, current_controller.in_vars[6], plant.out_vars[14], "gfl_eq0")

    # The plant keeps its own copy of the virtual-admittance reference and
    # impedance for the frame angle at rest. This assembly takes the values
    # from the virtual admittance itself, so both always agree here. The four
    # copies follow the four electrical parameters of the plant.
    plant_parameters: list[Var] = list(plant.event_dict.keys())
    virtual_admittance_parameters: list[Var] = list(virtual_admittance.event_dict.keys())
    parameter_index: int
    for parameter_index in range(4):
        control_value: Expr = virtual_admittance.event_dict[
            virtual_admittance_parameters[parameter_index]
        ]
        if isinstance(control_value, Const):
            plant.event_dict[plant_parameters[4 + parameter_index]] = vfactory.add_const(
                control_value.value
            )
        else:
            # A non-constant reference keeps the default copy of the plant.
            pass

    template.block.children = list([
        plant, dc_control, pll, external_pll, synchronizer, lagfm,
        virtual_admittance, limiter, current_controller,
    ])
    # The first two root ports are the load terminal. The final two ports are
    # the remote external-grid voltage measurement required before S0 closes.
    template.block.in_vars = list([
        plant.in_vars[0], plant.in_vars[1],
        external_pll.in_vars[0], external_pll.in_vars[1],
    ])
    template.block.out_vars = list([plant.out_vars[0], plant.out_vars[1], synchronizer.out_vars[0]])
    template.block.external_mapping = dict({
        VarPowerFlowReferenceType.Vm: plant.in_vars[0],
        VarPowerFlowReferenceType.Va: plant.in_vars[1],
        VarPowerFlowReferenceType.P: plant.out_vars[0],
        VarPowerFlowReferenceType.Q: plant.out_vars[1],
    })
    return GfmLoadRmsModel(
        template, dc_parameters[0], synchronizer_parameters[0],
        synchronizer_parameters[1], synchronizer.out_vars[0],
        lagfm.out_vars[0], lagfm.out_vars[1], plant.out_vars[2],
        dc_control.out_vars[1], external_pll.in_vars[0], external_pll.in_vars[1],
        external_pll.out_vars[0], external_pll.out_vars[1],
        pll.out_vars[0], plant.out_vars[8], plant.out_vars[9],
        virtual_admittance.out_vars[0], virtual_admittance.out_vars[1],
        limiter.out_vars[0], limiter.out_vars[1],
        current_controller.out_vars[0], current_controller.out_vars[1],
        plant.out_vars[6],
    )
