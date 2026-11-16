# This Source Code Form is subject to the terms of the Mozilla Public
# License, v. 2.0. If a copy of the MPL was not distributed with this
# file, You can obtain one at https://mozilla.org/MPL/2.0/.
# SPDX-License-Identifier: MPL-2.0
from __future__ import annotations

import json
from typing import List, Tuple, Dict, Any
import numpy as np
from VeraGridEngine.basic_structures import Vec, IntVec


class SddpCut:
    """
    Linear Benders optimality cut approximating the Future Cost Function (FCF)
    at the end of an SDDP stage.

    In the stage LP objective (which is expressed in per-unit power base ``Sbase``),
    the cut constrains the future cost scalar variable ``theta`` at the final time step
    ``t_last`` of stage ``stage_idx`` via:

        theta >= lp_intercept
                 + sum_k (lp_pi_battery_pu[k] * e_pu[t_last, k])
                 + sum_m (lp_pi_fluid[m] * current_level[t_last, m])

    where:
    - ``e_pu[t_last, k]`` is the terminal battery energy variable in per-unit (MWh / Sbase).
    - ``current_level[t_last, m]`` is the terminal reservoir fluid level variable in m3.
    - ``water_value[m] = -lp_pi_fluid[m]`` is the marginal water value in LP objective units per m3
      (matching ``FluidNodeVars.fluid_value``).
    - ``battery_value[k] = -lp_pi_battery_pu[k]`` is the marginal battery electricity value in
      currency / MWh (matching ``BatteryVars.energy_value``).
    """

    __slots__ = (
        "stage_idx",
        "iteration",
        "trial_idx",
        "sbase",
        "expected_lp_cost",
        "lp_intercept",
        "lp_pi_battery_pu",
        "lp_pi_fluid",
        "trial_battery_energy_mwh",
        "trial_fluid_level_m3",
    )

    def __init__(
        self,
        stage_idx: int,
        iteration: int,
        trial_idx: int,
        sbase: float,
        expected_lp_cost: float,
        lp_pi_battery_pu: Vec,
        lp_pi_fluid: Vec,
        trial_battery_energy_mwh: Vec,
        trial_fluid_level_m3: Vec,
    ) -> None:
        """
        Construct a Benders cut for the end of ``stage_idx``.

        :param stage_idx: Stage index whose terminal storage state is constrained by this cut.
        :param iteration: SDDP iteration index (0-based) that produced this cut.
        :param trial_idx: Forward trial sample index (0-based) around which this cut was linearized.
        :param sbase: System base power in MVA used to convert battery energy between MWh and p.u.
        :param expected_lp_cost: Risk-weighted expected LP objective value at the trial state.
        :param lp_pi_battery_pu: Subgradient d(f_obj)/d(e_pu) for each battery (shape ``(n_batt,)``).
        :param lp_pi_fluid: Subgradient d(f_obj)/d(level_m3) for each fluid node (shape ``(n_fluid_node,)``).
        :param trial_battery_energy_mwh: Trial battery energies in MWh (shape ``(n_batt,)``).
        :param trial_fluid_level_m3: Trial reservoir fluid levels in m3 (shape ``(n_fluid_node,)``).
        :return: None.
        """
        self.stage_idx: int = int(stage_idx)
        self.iteration: int = int(iteration)
        self.trial_idx: int = int(trial_idx)
        self.sbase: float = float(sbase)
        self.expected_lp_cost: float = float(expected_lp_cost)
        self.lp_pi_battery_pu: Vec = np.array(lp_pi_battery_pu, dtype=float, copy=True)
        self.lp_pi_fluid: Vec = np.array(lp_pi_fluid, dtype=float, copy=True)
        self.trial_battery_energy_mwh: Vec = np.array(trial_battery_energy_mwh, dtype=float, copy=True)
        self.trial_fluid_level_m3: Vec = np.array(trial_fluid_level_m3, dtype=float, copy=True)

        # Precompute the constant intercept of the supporting hyperplane in LP objective units:
        # alpha = Q(x_trial) - sum_k pi_batt_pu[k] * (E_trial[k] / Sbase) - sum_m pi_fluid[m] * V_trial[m]
        batt_term: float = 0.0
        if self.lp_pi_battery_pu.size > 0 and self.sbase > 0.0:
            batt_term = float(np.dot(self.lp_pi_battery_pu, self.trial_battery_energy_mwh / self.sbase))
        else:
            pass

        fluid_term: float = 0.0
        if self.lp_pi_fluid.size > 0:
            fluid_term = float(np.dot(self.lp_pi_fluid, self.trial_fluid_level_m3))
        else:
            pass

        self.lp_intercept: float = self.expected_lp_cost - batt_term - fluid_term

    @property
    def water_values(self) -> Vec:
        """
        Return the marginal water value vector in ``FluidNodeVars.fluid_value`` units (currency / m3).

        :return: Vector of marginal water values of shape ``(n_fluid_node,)``.
        """
        return -self.lp_pi_fluid

    @property
    def battery_values(self) -> Vec:
        """
        Return the marginal battery electricity value vector in currency / MWh.

        :return: Vector of marginal battery values of shape ``(n_batt,)``.
        """
        return -self.lp_pi_battery_pu

    def evaluate_lp_cost(self, battery_energy_mwh: Vec, fluid_level_m3: Vec) -> float:
        """
        Evaluate the affine hyperplane value at a candidate storage state in LP objective units.

        :param battery_energy_mwh: Candidate battery energy vector in MWh.
        :param fluid_level_m3: Candidate reservoir fluid level vector in m3.
        :return: Affine cut value in LP objective units.
        """
        val: float = self.lp_intercept
        if self.lp_pi_battery_pu.size > 0 and self.sbase > 0.0:
            val += float(np.dot(self.lp_pi_battery_pu, battery_energy_mwh / self.sbase))
        else:
            pass

        if self.lp_pi_fluid.size > 0:
            val += float(np.dot(self.lp_pi_fluid, fluid_level_m3))
        else:
            pass

        return val

    def to_dict(self) -> Dict[str, Any]:
        """
        Serialize the Benders cut to a dictionary of plain Python types.

        :return: Dictionary representation of the cut.
        """
        return {
            "stage_idx": int(self.stage_idx),
            "iteration": int(self.iteration),
            "trial_idx": int(self.trial_idx),
            "sbase": float(self.sbase),
            "expected_lp_cost": float(self.expected_lp_cost),
            "lp_intercept": float(self.lp_intercept),
            "lp_pi_battery_pu": self.lp_pi_battery_pu.tolist(),
            "lp_pi_fluid": self.lp_pi_fluid.tolist(),
            "trial_battery_energy_mwh": self.trial_battery_energy_mwh.tolist(),
            "trial_fluid_level_m3": self.trial_fluid_level_m3.tolist(),
        }

    @staticmethod
    def from_dict(data: Dict[str, Any]) -> SddpCut:
        """
        Reconstruct an ``SddpCut`` instance from a dictionary created by ``to_dict()``.

        :param data: Dictionary representation of the cut.
        :return: Reconstructed ``SddpCut`` instance.
        """
        return SddpCut(
            stage_idx=int(data["stage_idx"]),
            iteration=int(data["iteration"]),
            trial_idx=int(data["trial_idx"]),
            sbase=float(data["sbase"]),
            expected_lp_cost=float(data["expected_lp_cost"]),
            lp_pi_battery_pu=np.asarray(data["lp_pi_battery_pu"], dtype=float),
            lp_pi_fluid=np.asarray(data["lp_pi_fluid"], dtype=float),
            trial_battery_energy_mwh=np.asarray(data["trial_battery_energy_mwh"], dtype=float),
            trial_fluid_level_m3=np.asarray(data["trial_fluid_level_m3"], dtype=float),
        )


def create_terminal_salvage_cut(
    stage_idx: int,
    sbase: float,
    max_battery_energy_mwh: Vec,
    max_fluid_level_m3: Vec,
    terminal_battery_value: float,
    terminal_water_value: float,
) -> SddpCut:
    """
    Create a boundary Benders cut for the final stage ``stage_idx`` representing a linear
    salvage value for stored water and battery energy at the end of the horizon, anchored
    at zero penalty when storage reaches ``(max_battery_energy_mwh, max_fluid_level_m3)``
    so that the epigraph variable ``theta >= 0`` is never clipped.

    :param stage_idx: Index of the final stage ``S - 1``.
    :param sbase: System base power in MVA.
    :param max_battery_energy_mwh: Maximum deliverable energy vector for batteries in MWh.
    :param max_fluid_level_m3: Maximum reservoir volume vector for fluid nodes in m3.
    :param terminal_battery_value: Terminal marginal battery value in currency / MWh.
    :param terminal_water_value: Terminal marginal water value in LP cost units / m3.
    :return: ``SddpCut`` encoding the terminal storage valuation.
    """
    n_batt: int = int(max_battery_energy_mwh.size)
    n_fluid: int = int(max_fluid_level_m3.size)
    pi_batt: Vec = np.full(n_batt, -float(max(0.0, terminal_battery_value)), dtype=float)
    pi_fluid: Vec = np.full(n_fluid, -float(max(0.0, terminal_water_value)), dtype=float)
    return SddpCut(
        stage_idx=stage_idx,
        iteration=-1,
        trial_idx=0,
        sbase=sbase,
        expected_lp_cost=0.0,
        lp_pi_battery_pu=pi_batt,
        lp_pi_fluid=pi_fluid,
        trial_battery_energy_mwh=max_battery_energy_mwh.copy(),
        trial_fluid_level_m3=max_fluid_level_m3.copy(),
    )


def prune_dominated_cuts(
    cuts: List[SddpCut],
    max_cuts: int,
    rel_tol: float = 1e-6,
) -> List[SddpCut]:
    """
    Prune dominated Benders cuts by evaluating all cuts across the set of visited
    trial states and retaining every cut that is active (within ``rel_tol``) at one
    or more trial points, plus the most recent cuts up to ``max_cuts``.

    :param cuts: Current list of Benders cuts for a stage.
    :param max_cuts: Threshold count above which dominated cuts are pruned.
    :param rel_tol: Relative tolerance for considering a cut active at a trial point.
    :return: Pruned list of ``SddpCut`` objects.
    """
    n_cuts: int = len(cuts)
    if max_cuts <= 0 or n_cuts <= max_cuts:
        return list(cuts)
    else:
        # Evaluate matrix V[c, p] = value of cut c at trial point of cut p
        val_matrix: np.ndarray = np.zeros((n_cuts, n_cuts), dtype=float)
        c_idx: int
        p_idx: int
        for c_idx in range(n_cuts):
            cut_c: SddpCut = cuts[c_idx]
            for p_idx in range(n_cuts):
                cut_p: SddpCut = cuts[p_idx]
                val_matrix[c_idx, p_idx] = cut_c.evaluate_lp_cost(
                    battery_energy_mwh=cut_p.trial_battery_energy_mwh,
                    fluid_level_m3=cut_p.trial_fluid_level_m3,
                )

        max_per_point: Vec = np.max(val_matrix, axis=0)
        keep_flags: List[bool] = [False] * n_cuts

        # Always retain boundary/salvage cuts (iteration < 0)
        for c_idx in range(n_cuts):
            if cuts[c_idx].iteration < 0:
                keep_flags[c_idx] = True
            else:
                pass

        # Retain cuts that achieve the envelope maximum at any visited trial point
        for p_idx in range(n_cuts):
            env_val: float = float(max_per_point[p_idx])
            tol: float = max(1e-9, abs(env_val) * rel_tol)
            best_c: int = int(np.argmax(val_matrix[:, p_idx]))
            keep_flags[best_c] = True
            for c_idx in range(n_cuts):
                if val_matrix[c_idx, p_idx] >= env_val - tol:
                    keep_flags[c_idx] = True
                else:
                    pass

        active_indices: List[int] = [i for i in range(n_cuts) if keep_flags[i]]
        if len(active_indices) > max_cuts:
            # Keep the highest-scoring cuts at their own trial points and the newest cuts
            active_indices = active_indices[-max_cuts:]
        elif len(active_indices) < max_cuts:
            # Fill remaining budget with the most recent cuts
            for c_idx in range(n_cuts - 1, -1, -1):
                if len(active_indices) >= max_cuts:
                    break
                else:
                    if not keep_flags[c_idx]:
                        keep_flags[c_idx] = True
                        active_indices.append(c_idx)
                    else:
                        pass
            active_indices.sort()
        else:
            pass

        return [cuts[i] for i in active_indices]


def evaluate_fcf_cuts(
    cuts: List[SddpCut],
    battery_energy_mwh: Vec,
    fluid_level_m3: Vec,
) -> Tuple[float, Vec, Vec]:
    """
    Evaluate the piecewise-linear Future Cost Function (FCF) defined by the upper envelope
    of a collection of Benders cuts at a given storage state, and return the active subgradients
    as marginal water and battery values.

    :param cuts: List of Benders cuts for the target stage.
    :param battery_energy_mwh: Candidate battery energy vector in MWh (shape ``(n_batt,)``).
    :param fluid_level_m3: Candidate reservoir fluid level vector in m3 (shape ``(n_fluid_node,)``).
    :return: Tuple ``(max_lp_cost, active_water_value_vec, active_battery_value_vec)``.
    """
    n_batt: int = int(battery_energy_mwh.size)
    n_fluid: int = int(fluid_level_m3.size)

    if len(cuts) == 0:
        return 0.0, np.zeros(n_fluid, dtype=float), np.zeros(n_batt, dtype=float)
    else:
        best_val: float = -1e30
        best_idx: int = 0
        idx: int
        cut: SddpCut
        for idx, cut in enumerate(cuts):
            val: float = cut.evaluate_lp_cost(
                battery_energy_mwh=battery_energy_mwh,
                fluid_level_m3=fluid_level_m3,
            )
            if val > best_val:
                best_val = val
                best_idx = idx
            else:
                pass

        active_cut: SddpCut = cuts[best_idx]
        return best_val, active_cut.water_values.copy(), active_cut.battery_values.copy()


def compute_cvar_weights(
    base_probabilities: Vec,
    scenario_costs: Vec,
    risk_lambda: float,
    cvar_alpha: float,
) -> Vec:
    """
    Compute risk-adjusted scenario probability weights for the nested coherent risk measure:

        rho(Z) = (1 - lambda) * E[Z] + lambda * CVaR_alpha(Z)

    By duality of Conditional Value-at-Risk (Shapiro et al., 2013), the subgradient of
    ``rho(Z)`` with respect to scenario realizations is obtained by re-weighting the worst
    ``alpha`` tail of scenarios without introducing any extra LP variables.

    :param base_probabilities: Normalized nominal scenario probabilities of shape ``(n_scn,)``.
    :param scenario_costs: Realized stage objective costs for each scenario of shape ``(n_scn,)``.
    :param risk_lambda: Weight in ``[0, 1]`` blending expectation (0.0) and CVaR (1.0).
    :param cvar_alpha: Tail probability mass in ``(0, 1]`` defining the worst-cost quantile.
    :return: Risk-adjusted probability vector of shape ``(n_scn,)`` summing to 1.0.
    """
    n_scn: int = int(base_probabilities.size)
    if n_scn == 0:
        return np.zeros(0, dtype=float)
    else:
        pass

    prob_sum: float = float(np.sum(base_probabilities))
    if prob_sum <= 0.0:
        nominal_probs: Vec = np.ones(n_scn, dtype=float) / float(n_scn)
    else:
        nominal_probs = base_probabilities / prob_sum

    clamped_lambda: float = float(np.clip(risk_lambda, 0.0, 1.0))
    clamped_alpha: float = float(np.clip(cvar_alpha, 1e-6, 1.0))

    if clamped_lambda <= 0.0 or clamped_alpha >= 1.0 or n_scn == 1:
        return nominal_probs.copy()
    else:
        # Sort scenarios in descending order of cost (worst/highest costs first).
        desc_order: IntVec = np.argsort(-scenario_costs)
        cvar_probs: Vec = np.zeros(n_scn, dtype=float)
        remaining_alpha: float = clamped_alpha

        pos: int
        for pos in range(n_scn):
            scn_i: int = int(desc_order[pos])
            p_i: float = float(nominal_probs[scn_i])
            if remaining_alpha > 0.0:
                allocated: float = min(p_i, remaining_alpha)
                cvar_probs[scn_i] = allocated / clamped_alpha
                remaining_alpha -= allocated
            else:
                pass

        return (1.0 - clamped_lambda) * nominal_probs + clamped_lambda * cvar_probs


def save_cuts_to_json(
    stage_cuts: List[List[SddpCut]],
    file_path: str,
) -> None:
    """
    Serialize a per-stage list of ``SddpCut`` objects to a JSON file for warm-starting
    subsequent SDDP or short-term OPF time-series runs.

    :param stage_cuts: Nested list ``stage_cuts[stage_idx]`` of ``SddpCut`` objects.
    :param file_path: Destination JSON file path.
    :return: None.
    """
    payload: Dict[str, Any] = {
        "n_stages": len(stage_cuts),
        "stage_cuts": [
            [cut.to_dict() for cut in stage_list]
            for stage_list in stage_cuts
        ],
    }
    with open(file_path, "w", encoding="utf-8") as fp:
        json.dump(payload, fp, indent=2)


def load_cuts_from_json(file_path: str) -> List[List[SddpCut]]:
    """
    Load a per-stage list of ``SddpCut`` objects from a JSON file written by
    ``save_cuts_to_json()``.

    :param file_path: Source JSON file path.
    :return: Nested list ``stage_cuts[stage_idx]`` of reconstructed ``SddpCut`` objects.
    """
    with open(file_path, "r", encoding="utf-8") as fp:
        payload: Dict[str, Any] = json.load(fp)

    raw_stages: List[List[Dict[str, Any]]] = payload.get("stage_cuts", list())
    stage_cuts: List[List[SddpCut]] = list()
    stage_list: List[Dict[str, Any]]
    for stage_list in raw_stages:
        reconstructed_stage: List[SddpCut] = list()
        cut_dict: Dict[str, Any]
        for cut_dict in stage_list:
            reconstructed_stage.append(SddpCut.from_dict(cut_dict))
        stage_cuts.append(reconstructed_stage)
    return stage_cuts
