# This Source Code Form is subject to the terms of the Mozilla Public
# License, v. 2.0. If a copy of the MPL was not distributed with this
# file, You can obtain one at https://mozilla.org/MPL/2.0/.
# SPDX-License-Identifier: MPL-2.0
# SPDX-License-Identifier: MPL-2.0
"""Generate native colored AD sweeps over equivalent RMS model instances."""

import ast
import hashlib
import inspect
from types import FunctionType
import numba as nb
import numpy as np
from numba.core.registry import CPUDispatcher
from numba.core.typing.templates import Signature

from VeraGridEngine.Utils.Symbolic.jit_compiler_rms_numba_comp import (
    RmsEagerEquationCompiler, compile_to_file,
)
from VeraGridEngine.Utils.Symbolic.sparse_ad_jacobian import greedy_color_columns
from VeraGridEngine.Utils.Symbolic.symbolic import BinOp, Expr, Func, Func2, UnOp, Var


_CATEGORY_BODY_CACHE: dict[tuple[str, int], list[str]] = dict()
_CATEGORY_RESIDUAL_KERNEL_CACHE: dict[str, CPUDispatcher] = dict()
_CATEGORY_AD_KERNEL_CACHE: dict[str, CPUDispatcher] = dict()
_CATEGORY_RESIDUAL_COORDINATOR_CACHE: dict[str, CPUDispatcher] = dict()
_CATEGORY_JACOBIAN_COORDINATOR_CACHE: dict[str, CPUDispatcher] = dict()


class CategoryAdArrayBindings(ast.NodeTransformer):
    """Convert scalar residual/AD input slots to per-instance matrix slots."""

    __slots__ = ("_runtime_count",)

    def __init__(self, runtime_count: int) -> None:
        """Record the boundary between variable and constant parameters.

        :param runtime_count: Number of variable parameter rows.
        :return: None.
        """
        self._runtime_count: int = runtime_count

    def visit_Subscript(self, node: ast.Subscript) -> ast.AST:
        """Rewrite only the known scalar kernel inputs, preserving the expression tree.

        :param node: Original scalar array access.
        :return: Equivalent access for the current color and instance.
        """
        if isinstance(node.value, ast.Name) and isinstance(node.slice, ast.Constant):
            name: str = node.value.id
            index: int = int(node.slice.value)
            source: str | None = None
            if name == "states":
                source = f"values[{index}, instance]"
            elif name == "d_history":
                source = f"derivatives[{index}, instance]"
            elif name == "params":
                if index < self._runtime_count:
                    source = f"runtime[{index}, instance]"
                else:
                    source = f"constants[{index - self._runtime_count}, instance]"
            elif name == "seeds":
                source = f"seed_matrix[color, {index}]"
            else:
                pass
            if source is not None:
                return ast.copy_location(ast.parse(source, mode="eval").body, node)
            else:
                pass
        else:
            pass
        return self.generic_visit(node)


def build_category_instance_body(python_function: FunctionType, runtime_count: int) -> list[str]:
    """Reuse scalar code generation while retaining its exact expression parentheses.

    :param python_function: Generated scalar residual or directional derivative.
    :param runtime_count: Boundary between variable and constant parameter slots.
    :return: Statements accessing the current instance's input column.
    """
    cache_key: tuple[str, int] = (python_function.__name__, runtime_count)
    cached_body: list[str] | None = _CATEGORY_BODY_CACHE.get(cache_key, None)
    if cached_body is not None:
        return cached_body
    else:
        pass
    definition: ast.stmt = ast.parse(inspect.getsource(python_function)).body[0]
    if isinstance(definition, ast.FunctionDef):
        pass
    else:
        raise ValueError("The generated RMS kernel must be a function definition")
    transformer: CategoryAdArrayBindings = CategoryAdArrayBindings(runtime_count)
    body: list[str] = list()
    statement: ast.stmt
    # Transform array bindings rather than rewriting mathematical expressions as text.
    for statement in definition.body:
        transformed: ast.AST = transformer.visit(statement)
        body.append(ast.unparse(ast.fix_missing_locations(transformed)))
    _CATEGORY_BODY_CACHE[cache_key] = body
    return body


def compile_category_residual(compiler: RmsEagerEquationCompiler,
                              equations: list[Expr], runtime_count: int) -> CPUDispatcher:
    """Compile value evaluation and signed row accumulation for every instance.

    :param compiler: Representative's established scalar slot bindings.
    :param equations: Differential, device and mapped-terminal expressions.
    :param runtime_count: Number of variable parameter rows.
    :return: Native dispatcher with a fixed in-place signature.
    """
    python_residual: FunctionType
    scalar_signature: Signature
    python_residual, scalar_signature = compiler.compile(equations, use_cse=True)
    body: list[str] = build_category_instance_body(python_residual, runtime_count)
    arguments: str = (
        "values, derivatives, runtime, constants, h, pointers, source_rows, "
        "positions, weights, data_out, output"
    )
    lines: list[str] = list((
        f"def category_residual({arguments}):",
        "    instance: int",
        "    entry: int",
        "    for instance in range(values.shape[1]):",
    ))
    source: str
    for source in body:
        lines.extend("        " + line for line in source.splitlines())
    lines.extend((
        "        for entry in range(pointers[instance], pointers[instance + 1]):",
        "            output[positions[entry]] += weights[entry] * data_out[source_rows[entry]]",
    ))
    source = "\n".join(lines)
    digest: str = hashlib.sha256(source.encode()).hexdigest()[:16]
    cached_kernel: CPUDispatcher | None = _CATEGORY_RESIDUAL_KERNEL_CACHE.get(digest, None)
    if cached_kernel is not None:
        return cached_kernel
    else:
        pass
    name: str = f"rms_category_rhs_{digest}"
    source = source.replace("def category_residual(", f"def {name}(", 1)
    python_kernel: FunctionType = compile_to_file(source, name)
    vector: nb.types.Array = nb.float64[::1]
    matrix: nb.types.Array = nb.float64[:, ::1]
    integers: nb.types.Array = nb.int64[::1]
    signature: Signature = nb.void(matrix, matrix, matrix, matrix, nb.float64,
                              integers, integers, integers, vector, vector, vector)
    # NumPy error semantics allow the existing solver guards to reject invalid candidates.
    native_kernel: CPUDispatcher = nb.njit(signature, cache=True, fastmath=False, error_model="numpy")(python_kernel)
    _CATEGORY_RESIDUAL_KERNEL_CACHE[digest] = native_kernel
    return native_kernel


class RmsCategoryAdCompiler:
    """Compile a representative's residual and colored AD instance loops."""

    __slots__ = ("rows", "columns", "colors", "seeds", "equation_count", "kernel", "residual_kernel")

    def __init__(self, equations: list[Expr], variables: list[Var],
                 derivatives: list[Var], runtime: list[Var], constants: list[Var]) -> None:
        """Prepare one kernel reused by all members of a structural category.

        :param equations: State, device algebraic and mapped terminal equations.
        :param variables: Local inputs in gather-matrix row order.
        :param derivatives: Local derivative slots.
        :param runtime: Local variable parameter slots.
        :param constants: Local constant parameter slots.
        :return: None.
        """
        variable_positions: dict[int, int] = dict()
        column_rows: list[list[int]] = list(list() for _ in variables)
        index: int
        variable: Var
        for index, variable in enumerate(variables):
            variable_positions[variable.uid] = index
        row: int
        equation: Expr
        # A local pattern includes external inputs and complete derivative base chains.
        for row, equation in enumerate(equations):
            pending: list[Expr] = list((equation,))
            seen: set[int] = set()
            columns: set[int] = set()
            while pending:
                expression: Expr = pending.pop()
                if id(expression) not in seen:
                    seen.add(id(expression))
                    if isinstance(expression, Var):
                        base: Var | None = expression
                        while base is not None:
                            column: int | None = variable_positions.get(base.uid, None)
                            if column is not None:
                                columns.add(column)
                            else:
                                pass
                            base = base.base_var
                    elif isinstance(expression, BinOp):
                        pending.append(expression.left)
                        pending.append(expression.right)
                    elif isinstance(expression, UnOp):
                        pending.append(expression.operand)
                    elif isinstance(expression, Func):
                        pending.append(expression.arg)
                    elif isinstance(expression, Func2):
                        pending.append(expression.arg1)
                        pending.append(expression.arg2)
                    else:
                        pass
                else:
                    pass
            for index in sorted(columns):
                column_rows[index].append(row)

        color_count: int
        self.colors, color_count = greedy_color_columns(column_rows, len(equations))
        nnz: int = sum(len(entries) for entries in column_rows)
        self.rows: np.ndarray = np.empty(nnz, dtype=np.int64)
        self.columns: np.ndarray = np.empty(nnz, dtype=np.int64)
        position: int = 0
        for index, entries in enumerate(column_rows):
            for row in entries:
                self.rows[position] = row
                self.columns[position] = index
                position += 1
        self.seeds: np.ndarray = np.zeros((color_count, len(variables)), dtype=np.float64)
        for index in range(len(variables)):
            self.seeds[self.colors[index], index] = 1.0
        self.equation_count: int = len(equations)

        parameters: list[Var] = list(runtime)
        parameters.extend(constants)
        compiler: RmsEagerEquationCompiler = RmsEagerEquationCompiler(variables, parameters, derivatives)
        python_ad: FunctionType
        scalar_signature: Signature
        python_ad, scalar_signature = compiler.compile_ad_kernel(equations)
        body: list[str] = build_category_instance_body(python_ad, len(runtime))

        # One native call covers every local color and every equivalent instance.
        arguments: str = (
            "values, derivatives, runtime, constants, h, seed_matrix, pointers, "
            "source_rows, block_ids, positions, weights, data_out, j11, j12, j21, j22"
        )
        lines: list[str] = list((
            f"def category_kernel({arguments}):",
            "    for color in range(seed_matrix.shape[0]):",
            "        for instance in range(values.shape[1]):",
        ))
        for source in body:
            lines.extend("            " + line for line in source.splitlines())
        lines.extend((
            "            for entry in range(pointers[color, instance], pointers[color, instance + 1]):",
            "                value = weights[entry] * data_out[source_rows[entry]]",
            "                position = positions[entry]",
            "                block = block_ids[entry]",
            "                if block == 0:",
            "                    j11[position] += value",
            "                elif block == 1:",
            "                    j12[position] += value",
            "                elif block == 2:",
            "                    j21[position] += value",
            "                else:",
            "                    j22[position] += value",
        ))
        source: str = "\n".join(lines)
        digest: str = hashlib.sha256(source.encode()).hexdigest()[:16]
        cached_ad_kernel: CPUDispatcher | None = _CATEGORY_AD_KERNEL_CACHE.get(digest, None)
        if cached_ad_kernel is not None:
            self.kernel: CPUDispatcher = cached_ad_kernel
        else:
            name: str = f"rms_category_ad_{digest}"
            source = source.replace("def category_kernel(", f"def {name}(", 1)
            python_kernel: FunctionType = compile_to_file(source, name)
            vector: nb.types.Array = nb.float64[::1]
            matrix: nb.types.Array = nb.float64[:, ::1]
            integers: nb.types.Array = nb.int64[::1]
            signature: Signature = nb.void(
                matrix, matrix, matrix, matrix, nb.float64, matrix, nb.int64[:, ::1],
                integers, nb.int8[::1], integers, vector, vector, vector, vector, vector, vector,
            )
            self.kernel = nb.njit(signature, cache=True, fastmath=False, error_model="numpy")(python_kernel)
            _CATEGORY_AD_KERNEL_CACHE[digest] = self.kernel
        self.residual_kernel: CPUDispatcher = compile_category_residual(compiler, equations, len(runtime))


def _emit_category_subkernels(kernels: tuple[CPUDispatcher, ...], prefix: str) -> list[str]:
    """Emit standalone Numba-decorated subkernels for static coordinator unrolling.

    Design decision:
    Each structural category keeps its own compiled function rather than being
    merged into one monolithic expression tree or stored in a ``numba.typed.List``.
    Appending ``CPUDispatcher`` objects into a ``numba.typed.List(FunctionType)``
    forces Numba to JIT-compile dynamic unboxing wrappers on every fresh Python
    process startup (bypassing disk caching). Literal tuple indexing inside a
    generated coordinator lets Numba resolve every category statically and cache
    the entire native binary on disk via ``cache=True``.

    :param kernels: Prepared category dispatchers in stable order.
    :param prefix: Unique local function prefix for each emitted subkernel.
    :return: Python source lines defining all subkernels.
    """
    lines: list[str] = list(("import numba as nb",))
    index: int
    kernel: CPUDispatcher
    for index, kernel in enumerate(kernels):
        source: str = inspect.getsource(kernel.py_func)
        source = source.replace("def " + kernel.py_func.__name__ + "(", f"def {prefix}_{index}(", 1)
        lines.append('@nb.njit(cache=True, fastmath=False, error_model="numpy")')
        lines.append(source)
    return lines


def compile_category_coordinator(kernels: tuple[CPUDispatcher, ...]) -> CPUDispatcher:
    """Generate explicit native calls while retaining each category's own kernel.

    :param kernels: Prepared category residual dispatchers in stable order.
    :return: Numba coordinator; specialized once when its fixed buffers are bound.
    """
    lines: list[str] = _emit_category_subkernels(kernels, "category")
    lines.extend((
        "def category_coordinator(values, derivatives, previous, h, categories, runtime_global,",
        "                         raw, output, fixed_rows, fixed_columns, fixed_weights, constant_rhs, state_count,",
        "                         refresh_runtime, gather_values, evaluate_values, implicit):",
        '    """Gather persistent category inputs and evaluate the requested equations."""',
        "    if evaluate_values:",
        "        raw[:] = constant_rhs",
        "    else:",
        "        pass",
    ))
    index: int
    for index in range(len(kernels)):
        # Literal tuple indexing lets Numba resolve every category statically.
        lines.extend((
            f"    data = categories[{index}]",
            "    if gather_values:",
            "        for row in range(data[4].shape[0]):",
            "            for instance in range(data[4].shape[1]):",
            "                data[0][row, instance] = values[data[4][row, instance]]",
            "        for row in range(data[5].shape[0]):",
            "            for instance in range(data[5].shape[1]):",
            "                data[1][row, instance] = derivatives[data[5][row, instance]]",
            "    else:",
            "        pass",
            "    if refresh_runtime:",
            "        for row in range(data[6].shape[0]):",
            "            for instance in range(data[6].shape[1]):",
            "                data[2][row, instance] = runtime_global[data[6][row, instance]]",
            "    else:",
            "        pass",
            "    if evaluate_values:",
            f"        category_{index}(data[0], data[1], data[2], data[3], h,",
            "                         data[7], data[8], data[9], data[10], data[11], raw)",
            "    else:",
            "        pass",
        ))
    lines.extend((
        "    if evaluate_values:",
        "        for entry in range(fixed_rows.size):",
        "            raw[fixed_rows[entry]] += fixed_weights[entry] * values[fixed_columns[entry]]",
        "        if implicit:",
        "            for row in range(state_count):",
        "                output[row] = values[row] - previous[row] - h * raw[row]",
        "            for row in range(state_count, raw.size):",
        "                output[row] = raw[row]",
        "        else:",
        "            pass",
        "    else:",
        "        pass",
    ))
    source: str = "\n".join(lines)
    digest: str = hashlib.sha256(source.encode()).hexdigest()[:16]
    cached: CPUDispatcher | None = _CATEGORY_RESIDUAL_COORDINATOR_CACHE.get(digest, None)
    if cached is not None:
        return cached
    else:
        pass
    name: str = f"rms_category_coordinator_{digest}"
    source = source.replace("def category_coordinator(", f"def {name}(", 1)
    function: FunctionType = compile_to_file(source, name)
    compiled: CPUDispatcher = nb.njit(cache=True, fastmath=False, error_model="numpy")(function)
    _CATEGORY_RESIDUAL_COORDINATOR_CACHE[digest] = compiled
    return compiled


def compile_category_jacobian_coordinator(kernels: tuple[CPUDispatcher, ...]) -> CPUDispatcher:
    """Generate a disk-cached native Jacobian coordinator for all structural categories.

    Design decision:
    Mirroring ``compile_category_coordinator``, this helper unrolls the per-category
    AD sweep as static calls over a plain Python tuple of category records instead
    of storing ``CPUDispatcher`` items in a ``numba.typed.List(FunctionType)``.
    That makes Numba's on-disk ``cache=True`` fully effective across fresh Python
    processes, eliminating multi-second LLVM wrapper compilation on cold start.

    :param kernels: Prepared category AD dispatchers in stable order.
    :return: Disk-cached Numba dispatcher for evaluating blocks and assembling Newton.
    """
    lines: list[str] = _emit_category_subkernels(kernels, "category_jac")
    lines.extend((
        "def category_jacobian_coordinator(categories, blocks, fixed_blocks, fixed_positions,",
        "                                  fixed_weights, h, assemble, positions, offsets, diagonal, output):",
        '    """Evaluate all category AD sweeps and optionally assemble the Newton CSC matrix."""',
        "    # Block 1: Clear persistent derivative arrays before accumulating.",
        "    blocks[0][:] = 0.0",
        "    blocks[1][:] = 0.0",
        "    blocks[2][:] = 0.0",
        "    blocks[3][:] = 0.0",
        "    # Block 2: Add direct nodal derivative terms (e.g. fixed-voltage / capacitive DC).",
        "    for entry in range(fixed_weights.size):",
        "        blocks[fixed_blocks[entry]][fixed_positions[entry]] += fixed_weights[entry]",
        "    # Block 3: Evaluate each category statically via literal tuple indexing.",
    ))
    index: int
    for index in range(len(kernels)):
        lines.extend((
            f"    data = categories[{index}]",
            f"    category_jac_{index}(data[0], data[1], data[2], data[3], h, data[4], data[5],",
            "                        data[6], data[7], data[8], data[9], data[10],",
            "                        blocks[0], blocks[1], blocks[2], blocks[3])",
        ))
    lines.extend((
        "    # Block 4: Assemble global Backward Euler Newton CSC storage when requested.",
        "    if assemble:",
        "        output[:] = 0.0",
        "        for index in range(blocks[0].size):",
        "            output[positions[offsets[0] + index]] = -h * blocks[0][index]",
        "        for index in range(blocks[1].size):",
        "            output[positions[offsets[1] + index]] = -h * blocks[1][index]",
        "        for index in range(blocks[2].size):",
        "            output[positions[offsets[2] + index]] = blocks[2][index]",
        "        for index in range(blocks[3].size):",
        "            output[positions[offsets[3] + index]] = blocks[3][index]",
        "        for index in range(diagonal.size):",
        "            output[diagonal[index]] += 1.0",
        "    else:",
        "        pass",
    ))
    source: str = "\n".join(lines)
    digest: str = hashlib.sha256(source.encode()).hexdigest()[:16]
    cached: CPUDispatcher | None = _CATEGORY_JACOBIAN_COORDINATOR_CACHE.get(digest, None)
    if cached is not None:
        return cached
    else:
        pass
    name: str = f"rms_category_jac_coordinator_{digest}"
    source = source.replace("def category_jacobian_coordinator(", f"def {name}(", 1)
    function: FunctionType = compile_to_file(source, name)
    compiled: CPUDispatcher = nb.njit(cache=True, fastmath=False, error_model="numpy")(function)
    _CATEGORY_JACOBIAN_COORDINATOR_CACHE[digest] = compiled
    return compiled
