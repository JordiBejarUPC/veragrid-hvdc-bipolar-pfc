# This Source Code Form is subject to the terms of the Mozilla Public
# License, v. 2.0. If a copy of the MPL was not distributed with this
# file, You can obtain one at https://mozilla.org/MPL/2.0/.
# SPDX-License-Identifier: MPL-2.0
"""Global Backward Euler residual and colored AD Jacobian for experimental RMS."""

from typing import Any, List

import numpy as np
from numba import njit
from scipy.sparse import csc_matrix

from VeraGridEngine.enumerations import DynamicIntegrationMethod
from VeraGridEngine.Utils.Symbolic.symbolic import Expr, Var
from VeraGridEngine.Utils.Symbolic.jit_compiler_rms_to_try import RmsEagerEquationCompiler
from VeraGridEngine.Utils.Symbolic.sparse_ad_jacobian import SparseADJacobian


class RmsBackwardEulerAdEvaluator:
    """Own fixed buffers and one compiled global residual/JVP pair per RMS problem."""

    __slots__ = ("_jacobian", "_residual_kernel", "_parameters", "_residual",
                 "_runtime_count", "_constant_count", "_state_count")

    def __init__(self, state_vars: List[Var], algebraic_vars: List[Var],
                 state_equations: List[Expr], algebraic_equations: List[Expr],
                 diff_vars: List[Var], runtime_parameters: List[Var],
                 constant_parameters: List[Var]) -> None:
        """Compile the exact RMS-scaled residual with the EMT colored AD machinery.

        :param state_vars: Differential variables in solver order.
        :param algebraic_vars: Algebraic variables following the states.
        :param state_equations: Differential right-hand sides.
        :param algebraic_equations: Algebraic residual equations.
        :param diff_vars: Derivative vector bindings used by the existing RMS solver.
        :param runtime_parameters: Variable parameter vector bindings.
        :param constant_parameters: Constant parameter vector bindings.
        :return: None.
        """
        self._runtime_count: int = len(runtime_parameters)
        self._constant_count: int = len(constant_parameters)
        self._state_count: int = len(state_vars)
        variables: List[Var] = list(state_vars)
        variables.extend(algebraic_vars)
        parameters: List[Var] = list(runtime_parameters)
        parameters.extend(constant_parameters)
        equations: List[Expr] = list()
        step_parameter: Var = Var("rms_ad_step")
        previous: Var
        variable: Var
        index: int
        # Previous states are fixed parameters, so AD differentiates only the candidate.
        for index, variable in enumerate(state_vars):
            previous = Var(f"rms_ad_previous_{index}")
            parameters.append(previous)
            equations.append(variable - previous - step_parameter * state_equations[index])
        parameters.append(step_parameter)
        equations.extend(algebraic_equations)
        self._parameters: np.ndarray = np.zeros(len(parameters), dtype=np.float64)
        self._residual: np.ndarray = np.zeros(len(equations), dtype=np.float64)

        compiler: RmsEagerEquationCompiler = RmsEagerEquationCompiler(variables, parameters, diff_vars)
        python_kernel: Any
        signature: Any
        python_kernel, signature = compiler.compile(equations, use_cse=True)
        # Keep IEEE non-finite behavior explicit; arithmetic reassociation is unnecessary here.
        self._residual_kernel: Any = njit(
            signature, cache=True, fastmath=False, error_model="numpy",
        )(python_kernel)
        self._jacobian: SparseADJacobian = SparseADJacobian(
            equations=equations, variables=variables, parameters=parameters,
            method=DynamicIntegrationMethod.DaeBackEuler, use_cse=True, compiler=compiler,
        )

    def _fill_parameters(self, runtime_values: np.ndarray, constant_values: np.ndarray,
                         previous_values: np.ndarray, h: float) -> None:
        """Refresh the fixed-size kernel input buffer without changing symbolic bindings.

        :param runtime_values: Current variable parameters.
        :param constant_values: Current constant parameters.
        :param previous_values: Previous accepted state-then-algebraic vector.
        :param h: Effective local step.
        :return: None.
        """
        constant_end: int = self._runtime_count + self._constant_count
        history_end: int = constant_end + self._state_count
        self._parameters[:self._runtime_count] = runtime_values
        self._parameters[self._runtime_count:constant_end] = constant_values
        self._parameters[constant_end:history_end] = previous_values[:self._state_count]
        self._parameters[history_end] = h

    def evaluate_residual(self, values: np.ndarray, derivatives: np.ndarray,
                          previous_values: np.ndarray, runtime_values: np.ndarray,
                          constant_values: np.ndarray, h: float) -> np.ndarray:
        """Evaluate the global residual into a reusable buffer.

        :param values: Current Newton candidate.
        :param derivatives: Existing RMS derivative values for this candidate.
        :param previous_values: Previous accepted state and algebraic values.
        :param runtime_values: Current runtime parameters.
        :param constant_values: Current constant parameters.
        :param h: Effective local step.
        :return: Borrowed residual vector, overwritten by the next evaluation.
        """
        self._fill_parameters(runtime_values, constant_values, previous_values, h)
        self._residual_kernel(values, self._parameters, previous_values, derivatives,
                              h, self._residual, previous_values)
        return self._residual

    def evaluate_jacobian(self, values: np.ndarray, derivatives: np.ndarray,
                          previous_values: np.ndarray, runtime_values: np.ndarray,
                          constant_values: np.ndarray, h: float) -> csc_matrix:
        """Refresh the numeric data of the reusable global CSC Jacobian.

        :param values: Current Newton candidate.
        :param derivatives: Existing RMS derivative values for this candidate.
        :param previous_values: Previous accepted state and algebraic values.
        :param runtime_values: Current runtime parameters.
        :param constant_values: Current constant parameters.
        :param h: Effective local step.
        :return: Borrowed global Jacobian, overwritten by the next evaluation.
        """
        self._fill_parameters(runtime_values, constant_values, previous_values, h)
        return self._jacobian(values, self._parameters, previous_values, derivatives,
                              h, previous_values)

    def get_color_count(self) -> int:
        """Report the number of directional sweeps used for one Jacobian.

        :return: Number of graph colors.
        """
        color_count: int = self._jacobian.n_colors
        return color_count
