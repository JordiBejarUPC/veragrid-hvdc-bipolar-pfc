# SPDX-License-Identifier: MPL-2.0
"""Coordinate bounded scalar groups without linking their generated kernel bodies."""

from typing import Any

import numpy as np
from numba import njit, types
from numba.typed import List as NumbaList

from VeraGridEngine.Simulations.Rms.numerical.rms_numba_compile_worker import (
    KernelCompileJob, LoadedKernel, kernel_compile_job, prepare_kernel_group,
)


@njit(cache=True, fastmath=False, error_model="numpy")
def retain_native_kernels(kernels: tuple[Any, ...]) -> Any:
    """Unbox function references once into a persistent native typed list.

    :param kernels: Cache-loaded functions sharing one explicit ABI.
    :return: Native list whose runtime unboxing does not revisit every function.
    """
    # Tuple arguments require expensive per-dispatcher wrapper lookup at every
    # Python entry. A native list retains those addresses once for the group.
    return NumbaList(kernels)


@njit(cache=True, fastmath=False, error_model="numpy")
def coordinate_residual(kernels: Any, values: np.ndarray, parameters: np.ndarray,
                        previous: np.ndarray, derivatives: np.ndarray, h: float,
                        output: np.ndarray) -> None:
    """Evaluate every batch in one native group into its disjoint global rows.

    :param kernels: Explicitly typed native functions, passed at runtime.
    :param values: Current global candidate.
    :param parameters: Runtime and constant parameters.
    :param previous: Accepted preceding candidate.
    :param derivatives: Existing derivative inputs.
    :param h: Effective local step.
    :param output: Borrowed global residual storage.
    :return: None.
    """
    # FunctionType arguments deliberately hide kernel bodies from the compiler.
    # Indirect native calls keep LLVM work independent of symbolic batch size.
    index: int
    for index in range(len(kernels)):
        kernels[index](values, parameters, previous, derivatives, h, output, previous)


@njit(cache=True, fastmath=False, error_model="numpy")
def coordinate_jacobian(kernels: Any, colors: tuple[np.ndarray, ...],
                        pointers: tuple[np.ndarray, ...], rows: tuple[np.ndarray, ...],
                        positions: tuple[np.ndarray, ...], sizes: np.ndarray,
                        seeds: np.ndarray, values: np.ndarray, parameters: np.ndarray,
                        previous: np.ndarray, derivatives: np.ndarray, h: float,
                        work: np.ndarray, output: np.ndarray) -> None:
    """Run colors and scatter inside Numba while sharing one bounded JVP buffer.

    :param kernels: Native JVP functions with explicit signatures.
    :param colors: Global seed colors needed by each batch.
    :param pointers: Per-color ranges in each batch's scatter arrays.
    :param rows: Local JVP row indices.
    :param positions: Corresponding global CSC positions.
    :param sizes: Equation count in each batch.
    :param seeds: Shared global coloring seed matrix.
    :param values: Current global candidate.
    :param parameters: Runtime and constant parameters.
    :param previous: Accepted preceding candidate.
    :param derivatives: Existing derivative inputs.
    :param h: Effective local step.
    :param work: Shared batch-sized directional derivative buffer.
    :param output: Borrowed global CSC numeric storage.
    :return: None.
    """
    # Sequential groups preserve bounded storage and overwrite structural zeros.
    batch: int
    color_index: int
    entry: int
    for batch in range(len(kernels)):
        for color_index in range(colors[batch].size):
            kernels[batch](values, seeds[colors[batch][color_index]], parameters,
                           previous, derivatives, h, work[:sizes[batch]], previous)
            for entry in range(pointers[batch][color_index], pointers[batch][color_index + 1]):
                output[positions[batch][entry]] = work[rows[batch][entry]]


class RmsBatchCoordinator:
    """Bind native group dispatch to fixed kernels, scatter metadata and cache jobs."""

    __slots__ = ("_residual", "_jacobian", "_residual_kernels", "_ad_kernels", "_colors",
                 "_pointers", "_rows", "_positions", "_sizes", "compile_seconds")

    def __init__(self, residual_kernels: tuple[Any, ...], ad_kernels: tuple[Any, ...],
                 residual_signature: Any, ad_signature: Any, colors: tuple[np.ndarray, ...],
                 pointers: tuple[np.ndarray, ...], rows: tuple[np.ndarray, ...],
                 positions: tuple[np.ndarray, ...], sizes: np.ndarray) -> None:
        """Compile generic coordination in an auxiliary and require cache-only loading.

        :param residual_kernels: Cache-loaded generated value kernels.
        :param ad_kernels: Cache-loaded generated JVP kernels.
        :param residual_signature: Common generated value-kernel ABI.
        :param ad_signature: Common generated JVP-kernel ABI.
        :param colors: Global colors per batch.
        :param pointers: Per-color scatter offsets.
        :param rows: Local row indices per batch.
        :param positions: Global CSC positions per batch.
        :param sizes: Equation count per batch.
        :return: None.
        """
        count: int = len(residual_kernels)
        vector: Any = types.float64[::1]
        integer_arrays: Any = types.UniTuple(types.int64[::1], count)
        residual_functions: Any = types.ListType(types.FunctionType(residual_signature))
        ad_functions: Any = types.ListType(types.FunctionType(ad_signature))
        # Passing typed functions at runtime prevents Numba/LLVM from expanding
        # generated code into this reusable coordinator or embedding addresses
        # in its persistent cache. Only the group length changes its signature.
        jobs: tuple[KernelCompileJob, ...] = (
            kernel_compile_job(coordinate_residual, types.void(
                residual_functions,
                vector, vector, vector, vector, types.float64, vector,
            )),
            kernel_compile_job(coordinate_jacobian, types.void(
                ad_functions,
                types.UniTuple(types.int32[::1], count), integer_arrays,
                integer_arrays, integer_arrays, types.int64[::1], types.float64[:, ::1],
                vector, vector, vector, vector, types.float64, vector, vector,
            )),
            kernel_compile_job(retain_native_kernels, residual_functions(
                types.UniTuple(types.FunctionType(residual_signature), count),
            )),
            kernel_compile_job(retain_native_kernels, ad_functions(
                types.UniTuple(types.FunctionType(ad_signature), count),
            )),
        )
        loaded: tuple[LoadedKernel, ...] = prepare_kernel_group(jobs)
        self._residual: Any = loaded[0].dispatcher
        self._jacobian: Any = loaded[1].dispatcher
        self._residual_kernels: Any = loaded[2].dispatcher(residual_kernels)
        self._ad_kernels: Any = loaded[3].dispatcher(ad_kernels)
        self._colors: tuple[np.ndarray, ...] = colors
        self._pointers: tuple[np.ndarray, ...] = pointers
        self._rows: tuple[np.ndarray, ...] = rows
        self._positions: tuple[np.ndarray, ...] = positions
        self._sizes: np.ndarray = sizes
        self.compile_seconds: float = sum(kernel.compile_seconds for kernel in loaded)

    def evaluate_residual(self, values: np.ndarray, parameters: np.ndarray,
                          previous: np.ndarray, derivatives: np.ndarray,
                          h: float, output: np.ndarray) -> None:
        """Dispatch one group using bound kernels and caller-owned residual storage.

        :param values: Current candidate.
        :param parameters: Global parameters.
        :param previous: Preceding candidate.
        :param derivatives: Derivative inputs.
        :param h: Effective step.
        :param output: Global residual storage.
        :return: None.
        """
        self._residual(self._residual_kernels, values, parameters, previous, derivatives, h, output)

    def evaluate_jacobian(self, seeds: np.ndarray, values: np.ndarray, parameters: np.ndarray,
                          previous: np.ndarray, derivatives: np.ndarray, h: float,
                          work: np.ndarray, output: np.ndarray) -> None:
        """Dispatch all group colors and scatter through one native call.

        :param seeds: Global coloring seeds.
        :param values: Current candidate.
        :param parameters: Global parameters.
        :param previous: Preceding candidate.
        :param derivatives: Derivative inputs.
        :param h: Effective step.
        :param work: Shared JVP scratch.
        :param output: Global CSC numeric storage.
        :return: None.
        """
        self._jacobian(self._ad_kernels, self._colors, self._pointers, self._rows,
                       self._positions, self._sizes, seeds, values, parameters,
                       previous, derivatives, h, work, output)
