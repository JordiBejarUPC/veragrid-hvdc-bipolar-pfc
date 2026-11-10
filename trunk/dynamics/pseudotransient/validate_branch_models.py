"""Audit transformer terminal admittances and ideal VSC PF consistency.

Transformer scope: balanced positive sequence, unit ratio/tap, linear cores.
VSC scope: ideal averaged bridges in active/reactive power control, not the
small-signal admittance of PLL/current-loop/GFM controllers.
"""
import argparse
import json
from pathlib import Path

import numpy as np

from VeraGridEngine.Devices.Dynamic.static_parameter_mapping_unified import compute_transformer_equivalent_circuit_values
from VeraGridEngine.Devices.Dynamic.var_factory import VarFactory
from VeraGridEngine.Templates.Emt.converters.converter_emt_template import get_emt_ideal_converter
from VeraGridEngine.Templates.Emt.converters.converter_emt_multilinear_template import get_emt_ideal_converter_multilinear
from VeraGridEngine.Templates.Emt.transformers.xfmr_emt_template import get_xfmr_emt_template


def coupled_winding_admittance(resistance, reactance, conductance, susceptance, frequency, step):
    omega_base = 2 * np.pi * frequency
    omega = omega_base if step is None else 2 / step * np.tan(omega_base * step / 2)
    r1, r2, l1, l2, mutual, core_conductance = compute_transformer_equivalent_circuit_values(
        omega_base, resistance, reactance, conductance, susceptance, 1., 1., 1e-12)
    leakage_l1, leakage_l2 = l1 - mutual, l2 - mutual
    inductance_determinant = leakage_l1*leakage_l2 + mutual*(leakage_l1+leakage_l2)
    # The template divides its inverse-inductance RHS by det(L) + 1e-12.
    # Include that guard in the equivalent impedance, rather than omit it.
    guard_scale = (inductance_determinant + 1e-12) / inductance_determinant
    l1, l2, mutual = l1*guard_scale, l2*guard_scale, mutual*guard_scale
    # Stable inverse of the coupled-winding impedance: avoid subtracting Lm².
    leakage1 = r1 + 1j * omega * (l1 - mutual)
    leakage2 = r2 + 1j * omega * (l2 - mutual)
    magnetizing = 1j * omega * mutual
    determinant = leakage1 * leakage2 + magnetizing * (leakage1 + leakage2)
    result = np.array([[leakage2 + magnetizing, -magnetizing],
                       [-magnetizing, leakage1 + magnetizing]]) / determinant
    return result + core_conductance / 2 * np.eye(2)


def audit_transformers(tolerance):
    frequency, resistance, reactance = 50., .01, .1
    template = get_xfmr_emt_template(VarFactory())
    events = {variable.name: expression for block in template.block.get_all_blocks()
              for variable, expression in block.event_dict.items()}
    terminal_capacitance = float(events['xfmr_c_term'].eval())
    rows, matrices = [], {}
    for case, conductance, susceptance in (
        ('series_only', 0., 0.), ('core_loss', .002, 0.),
        ('magnetizing', 0., -.02), ('core_loss_and_magnetizing', .002, -.02),
    ):
        series = 1 / complex(resistance, reactance)
        shunt = complex(conductance, susceptance)
        reference = np.array([[series + shunt/2, -series], [-series, series + shunt/2]])
        matrices[case + '_static'] = reference
        for model in ('coupled_winding', 'xfmr_default_capacitance', 'xfmr_zero_capacitance'):
            for step in (None, 1e-5, 5e-6):
                omega = 2*np.pi*frequency if step is None else 2/step*np.tan(np.pi*frequency*step)
                if model == 'coupled_winding':
                    actual = coupled_winding_admittance(resistance, reactance, conductance, susceptance, frequency, step)
                else:
                    # Linear, balanced XFMR: all core admittance at primary,
                    # leakage at secondary; terminal charge states at both ends.
                    capacitance = terminal_capacitance if model == 'xfmr_default_capacitance' else 0.
                    leakage = 1 / (resistance + 1j*omega*reactance/(2*np.pi*frequency))
                    core = conductance + 1j*susceptance*(2*np.pi*frequency)/omega
                    actual = np.array([[leakage + core, -leakage], [-leakage, leakage]])
                    actual += 1j*omega*capacitance*np.eye(2)
                error = float(np.linalg.norm(actual-reference)/np.linalg.norm(reference))
                key = f'{case}_{model}_{step}'
                matrices[key] = actual
                rows.append(dict(case=case, model=model, step_s=step, relative_admittance_error=error,
                                 maximum_entry_error_pu=float(np.max(abs(actual-reference))),
                                 matches=bool(error <= tolerance), matrix_key=key))
    return rows, matrices


def audit_converter(factory, active_power, reactive_power, sbase):
    template = factory(VarFactory())
    block = template.block.children[0] if template.block.children else template.block
    voltage, angle0, dc_voltage, loss = .97, .23, 1.05, .01
    omega = 2*np.pi*50.
    ac_power = active_power + loss
    bindings = dict(sbase=sbase, omega_base=omega, P_loss=loss*sbase,
                    P0=active_power*sbase, control1=5., control2=4.,
                    control1_val=active_power, control2_val=reactive_power,
                    Vdc_nom=dc_voltage, Vdc_ref=dc_voltage, v_dc=dc_voltage,
                    phi_v=angle0, Vpk=np.sqrt(2)*voltage,
                    P_ref=active_power*sbase, Q_ref=reactive_power*sbase,
                    P=ac_power, Q=reactive_power, i_dc=-active_power/dc_voltage,
                    i_d_cmd=-np.sqrt(2)*reactive_power/voltage,
                    i_q_cmd=np.sqrt(2)*ac_power/voltage)
    shifts = np.array([0., -2*np.pi/3, 2*np.pi/3])
    voltage_phasors = voltage*np.exp(1j*(angle0+shifts))
    current_phasors = np.conj((ac_power+1j*reactive_power)/voltage_phasors)
    algebraic_error = derivative_error = initialization_error = power_error = 0.
    for index, time in enumerate(np.linspace(0., .02, 65)):
        angle = angle0+omega*time
        voltages = np.sqrt(2)*np.imag(voltage_phasors*np.exp(1j*omega*time))
        currents = np.sqrt(2)*np.imag(current_phasors*np.exp(1j*omega*time))
        bindings.update(theta=angle, u_cos=np.cos(angle), u_sin=np.sin(angle))
        for phase, v, i in zip('ABC', voltages, currents):
            bindings['v_'+phase], bindings['i_'+phase] = v, i
        algebraic_error = max(algebraic_error, *(abs(float(eq.eval(**bindings))) for eq in block.algebraic_eqs))
        expected = dict(theta=omega, u_cos=-omega*np.sin(angle), u_sin=omega*np.cos(angle))
        for state, eq in zip(block.state_vars, block.state_eqs):
            derivative_error = max(derivative_error, abs(float(eq.eval(**bindings))-expected[state.name]))
        if index == 0:
            for var, eq in block.init_eqs.items():
                initialization_error = max(initialization_error, abs(float(eq.eval(**bindings))-bindings[var.name]))
        power_error = max(power_error, abs(float(voltages@currents/3 + dc_voltage*bindings['i_dc'] - loss)))
    return dict(model=factory.__name__, active_power_pu=active_power, reactive_power_pu=reactive_power,
                system_base_mva=sbase, algebraic_residual=algebraic_error,
                derivative_residual=derivative_error, initialization_error=initialization_error,
                power_balance_error_pu=power_error,
                matches=bool(max(algebraic_error, derivative_error, initialization_error, power_error)<1e-9))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--output', type=Path, default=Path(__file__).parent/'results_branch_models')
    parser.add_argument('--tolerance', type=float, default=1e-5)
    args = parser.parse_args()
    if args.tolerance <= 0:
        parser.error('Use a strictly positive relative admittance tolerance')
    transformers, matrices = audit_transformers(args.tolerance)
    converters = [audit_converter(factory, p, q, base)
                  for factory in (get_emt_ideal_converter, get_emt_ideal_converter_multilinear)
                  for p in (-.6, .6) for q in (-.2, .2) for base in (1., 100.)]
    args.output.mkdir(exist_ok=True, parents=True)
    (args.output/'summary.json').write_text(json.dumps(dict(transformers=transformers, converters=converters), indent=2)+'\n')
    np.savez_compressed(args.output/'matrices.npz', **matrices)
    lines = ['# Transformer and converter consistency audit', '', __doc__, '',
             'Transformer mismatch: relative Frobenius terminal-admittance error. Positive sequence, 50 Hz, unit tap.', '',
             '| Case | EMT model | Step (us) | Mismatch (%) | Match |', '| --- | --- | ---: | ---: | --- |']
    for row in transformers:
        step = 'continuous' if row['step_s'] is None else f"{row['step_s']*1e6:g}"
        lines.append(f"| {row['case']} | {row['model']} | {step} | {100*row['relative_admittance_error']:.6g} | {row['matches']} |")
    lines += ['', f"Ideal VSC checks: {sum(row['matches'] for row in converters)}/{len(converters)} passed.",
              'Both P directions, both Q signs, 1 and 100 MVA bases, 0.01 pu losses; 65 samples over one cycle.',
              'Evaluate the actual symbolic algebraic, differential and initialization equations on PF-derived currents.',
              'These are operating-point consistency checks, not a fixed admittance or converter control-loop stability test.',
              'Transformer results use the linear equivalent circuits of the current templates. They do not validate saturation, vector groups, nonunit taps or unbalanced operation.']
    (args.output/'README.md').write_text('\n'.join(lines)+'\n')
    print('\n'.join(lines))


if __name__ == '__main__':
    main()
