# This Source Code Form is subject to the terms of the Mozilla Public
# License, v. 2.0. If a copy of the MPL was not distributed with this
# file, You can obtain one at https://mozilla.org/MPL/2.0/.
# SPDX-License-Identifier: MPL-2.0

"""
Structural affinity classification of the residual rows of an EMT problem.

Rows follow the solver order: one ``d_x - f(x, y)`` row per state equation,
then one row per algebraic equation. The classification is metadata only and
does not modify the problem.
"""

from __future__ import annotations

from typing import TYPE_CHECKING, FrozenSet, List, Set, Tuple

from VeraGridEngine.enumerations import ExpressionAffinity
from VeraGridEngine.Utils.Symbolic.structural_affinity import StructuralAffinityAnalyzer
from VeraGridEngine.Utils.Symbolic.symbolic import Var

if TYPE_CHECKING:
    from VeraGridEngine.Simulations.EMT.problems.emt_problem_template import EmtProblemTemplate
else:
    pass


class EmtResidualRowClassification:
    """
    Immutable per-row structural affinity of an EMT residual system.
    """

    __slots__ = (
        "_row_affinities",
        "_state_row_count",
        "_opaque_row_indices",
        "_nonlinear_support_uids",
    )

    def __init__(self,
                 row_affinities: Tuple[ExpressionAffinity, ...],
                 state_row_count: int,
                 opaque_row_indices: Tuple[int, ...],
                 nonlinear_support_uids: FrozenSet[int]) -> None:
        """
        Store the classification of one residual system.

        :param row_affinities: Affinity of every residual row in solver order.
        :param state_row_count: Number of leading state rows.
        :param opaque_row_indices: Rows whose support could not be determined structurally.
        :param nonlinear_support_uids: Union of the unknown supports of the NONLINEAR rows.
        """
        self._row_affinities: Tuple[ExpressionAffinity, ...] = row_affinities
        self._state_row_count: int = state_row_count
        self._opaque_row_indices: Tuple[int, ...] = opaque_row_indices
        self._nonlinear_support_uids: FrozenSet[int] = nonlinear_support_uids

    def _indices_of(self, affinities: Tuple[ExpressionAffinity, ...]) -> Tuple[int, ...]:
        """
        Return the rows whose affinity is one of the given values.

        :param affinities: Accepted affinities.
        :return: Row indices in ascending order.
        """
        indices: List[int] = list()
        for row_index, affinity in enumerate(self._row_affinities):
            if affinity in affinities:
                indices.append(row_index)
            else:
                pass
        return tuple(indices)

    def get_row_affinities(self) -> Tuple[ExpressionAffinity, ...]:
        """
        Return the affinity of every residual row.

        :return: Affinities in solver row order.
        """
        return self._row_affinities

    def get_state_row_count(self) -> int:
        """
        Return the number of leading state rows.

        :return: Number of state equations.
        """
        return self._state_row_count

    def get_affine_row_indices(self) -> Tuple[int, ...]:
        """
        Return the rows classified exactly AFFINE.

        :return: Row indices in ascending order.
        """
        return self._indices_of((ExpressionAffinity.AFFINE,))

    def get_nonlinear_row_indices(self) -> Tuple[int, ...]:
        """
        Return the rows classified NONLINEAR.

        :return: Row indices in ascending order.
        """
        return self._indices_of((ExpressionAffinity.NONLINEAR,))

    def get_unknown_free_row_indices(self) -> Tuple[int, ...]:
        """
        Return the rows classified CONSTANT or EXCITATION.

        :return: Row indices in ascending order.
        """
        return self._indices_of((ExpressionAffinity.CONSTANT, ExpressionAffinity.EXCITATION))

    def get_opaque_row_indices(self) -> Tuple[int, ...]:
        """
        Return the rows containing nodes outside the supported operator set.

        :return: Row indices in ascending order.
        """
        return self._opaque_row_indices

    def get_nonlinear_support_uids(self) -> FrozenSet[int]:
        """
        Return the unknowns referenced by the NONLINEAR rows (the set N).

        :return: Unknown uids, derivative placeholders mapped to their origin.
        """
        return self._nonlinear_support_uids


def classify_emt_residual_rows(problem: EmtProblemTemplate) -> EmtResidualRowClassification:
    """
    Classify every residual row of an EMT problem by structural affinity.

    Unknowns are the state and algebraic variables; derivative placeholders are
    never unknowns. Constant parameters and the step size ``h`` are epoch
    constants; runtime parameters and time are excitations. A state row
    ``d_x - f`` is classified analytically without constructing variables.

    :param problem: EMT problem to classify.
    :return: Classification in solver row order.
    """
    state_vars: List[Var] = problem.get_state_vars()
    state_eqs: List[object] = problem.get_state_eqs()
    algebraic_eqs: List[object] = problem.get_algebraic_eqs()

    unknown_uids: Set[int] = set()
    for var in state_vars:
        unknown_uids.add(var.uid)
    for var in problem.get_algebraic_vars():
        unknown_uids.add(var.uid)

    epoch_constant_uids: Set[int] = set()
    for var in problem.get_constant_parameters():
        epoch_constant_uids.add(var.uid)

    excitation_uids: Set[int] = {problem.glob_time.uid}
    for var in problem.get_variable_parameters():
        excitation_uids.add(var.uid)

    analyzer: StructuralAffinityAnalyzer = StructuralAffinityAnalyzer(
        unknown_uids=unknown_uids,
        epoch_constant_uids=epoch_constant_uids,
        excitation_uids=excitation_uids,
        excitation_names={"time", problem.TIME_NAME},
        epoch_constant_names={"h"},
    )

    affinities: List[ExpressionAffinity] = list()
    opaque_rows: List[int] = list()
    nonlinear_support: Set[int] = set()

    for row_index, state_eq in enumerate(state_eqs):
        # The derivative term is discretised through the root of the state's base_var chain.
        origin: Var = state_vars[row_index]
        while origin.base_var is not None:
            origin = origin.base_var

        rhs_affinity: ExpressionAffinity = analyzer.classify(state_eq)
        support: Set[int] = set(analyzer.get_unknown_support(state_eq))
        if origin.uid in unknown_uids and rhs_affinity != ExpressionAffinity.NONLINEAR:
            affinity: ExpressionAffinity = ExpressionAffinity.AFFINE
            support.add(origin.uid)
        elif origin.uid in unknown_uids:
            affinity = ExpressionAffinity.NONLINEAR
            support.add(origin.uid)
        else:
            affinity = ExpressionAffinity.NONLINEAR

        affinities.append(affinity)
        if analyzer.is_opaque(state_eq):
            opaque_rows.append(row_index)
        else:
            pass
        if affinity == ExpressionAffinity.NONLINEAR:
            nonlinear_support.update(support)
        else:
            pass

    for algebraic_index, algebraic_eq in enumerate(algebraic_eqs):
        row_index = len(state_eqs) + algebraic_index
        affinity = analyzer.classify(algebraic_eq)
        affinities.append(affinity)
        if analyzer.is_opaque(algebraic_eq):
            opaque_rows.append(row_index)
        else:
            pass
        if affinity == ExpressionAffinity.NONLINEAR:
            nonlinear_support.update(analyzer.get_unknown_support(algebraic_eq))
        else:
            pass

    return EmtResidualRowClassification(
        row_affinities=tuple(affinities),
        state_row_count=len(state_eqs),
        opaque_row_indices=tuple(opaque_rows),
        nonlinear_support_uids=frozenset(nonlinear_support),
    )
