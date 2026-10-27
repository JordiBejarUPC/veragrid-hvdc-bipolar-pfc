# This Source Code Form is subject to the terms of the Mozilla Public
# License, v. 2.0. If a copy of the MPL was not distributed with this
# file, You can obtain one at https://mozilla.org/MPL/2.0/.
# SPDX-License-Identifier: MPL-2.0

"""Equal-benefit common-subexpression temporaries are numbered in equation order, so generated kernels are reproducible."""

from __future__ import annotations

import inspect
from collections.abc import Callable
from typing import Any, Dict, List, Tuple

from VeraGridEngine.enumerations import DynamicIntegrationMethod
from VeraGridEngine.Utils.Symbolic.jit_compiler import EagerEquationCompiler, EquationCompiler
from VeraGridEngine.Utils.Symbolic.symbolic import BinOp, Expr, Func, Var


def _tied_system(prefix: str, pairs: int) -> Tuple[List[Var], List[Expr]]:
    """
    Build fresh variables (new random uids) and equations with equal-benefit common subexpressions.

    Pair k contributes sin(x_{2k} * x_{2k+1}) to two equations, so all sin candidates share one benefit and only the
    tie-break decides their temporary numbers.

    :param prefix: Variable-name prefix.
    :param pairs: Number of tied pairs.
    :return: Variables in compiler order and equations.
    """
    variables: List[Var] = list(Var(f"{prefix}{index}") for index in range(2 * pairs + 1))
    equations: List[Expr] = list()
    pair: int
    for pair in range(pairs):
        product: Expr = BinOp(variables[2 * pair], "*", variables[2 * pair + 1])
        equations.append(BinOp(Func(product, "sin"), "+", variables[2 * pair + 2]))
        equations.append(BinOp(Func(product, "sin"), "-", variables[2 * pair + 2]))
    return variables, equations


def _temporary_definitions(source: str) -> Dict[str, str]:
    """
    Collect the right-hand side of every ``_t<n> = ...`` line of a generated kernel.

    :param source: Generated kernel source.
    :return: Right-hand side per temporary name.
    """
    definitions: Dict[str, str] = dict()
    line: str
    for line in source.splitlines():
        stripped: str = line.strip()
        if stripped.startswith("_t") and " = " in stripped:
            name: str
            value: str
            name, value = stripped.split(" = ", 1)
            definitions[name] = value
        else:
            pass
    return definitions


def _assert_sin_temporaries_in_equation_order(source: str, pairs: int) -> None:
    """
    Check that the sin temporaries _t0.._t<pairs-1> follow the order of the pairs in the equations.

    :param source: Generated kernel source.
    :param pairs: Number of tied pairs.
    :return: None.
    """
    definitions: Dict[str, str] = _temporary_definitions(source)
    pair: int
    for pair in range(pairs):
        value: str = definitions[f"_t{pair}"]
        assert "sin" in value, (pair, value)
        assert f"states[{2 * pair}]" in value and f"states[{2 * pair + 1}]" in value, (pair, value)


def test_compiled_residual_numbers_tied_temporaries_in_equation_order() -> None:
    """
    EquationCompiler.compile numbers equal-benefit temporaries by first occurrence, independently of the uids.

    :return: None.
    """
    pairs: int = 8
    variables: List[Var]
    equations: List[Expr]
    variables, equations = _tied_system("cdr_x", pairs)
    compiler: EquationCompiler = EquationCompiler(variables, list(), list(), DynamicIntegrationMethod.DaeTrapezoidal)
    kernel: Callable[..., Any] = compiler.compile(equations, func_name="tied_residual", use_cse=True)
    _assert_sin_temporaries_in_equation_order(inspect.getsource(kernel), pairs)


def test_eager_ad_kernel_numbers_tied_temporaries_in_equation_order() -> None:
    """
    EagerEquationCompiler.compile_ad_kernel numbers equal-benefit temporaries by first occurrence.

    :return: None.
    """
    pairs: int = 7
    variables: List[Var]
    equations: List[Expr]
    variables, equations = _tied_system("cda_x", pairs)
    compiler: EagerEquationCompiler = EagerEquationCompiler(variables=variables, parameters=list(),
                                                            method=DynamicIntegrationMethod.DaeTrapezoidal)
    python_function: Callable[..., Any]
    signature: object
    python_function, signature = compiler.compile_ad_kernel(equations, func_name="tied_ad", use_cse=True, active_indices=None)
    _assert_sin_temporaries_in_equation_order(inspect.getsource(python_function), pairs)
