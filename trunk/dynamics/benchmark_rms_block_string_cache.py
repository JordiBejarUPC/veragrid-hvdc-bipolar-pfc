# This Source Code Form is subject to the terms of the Mozilla Public
# License, v. 2.0. If a copy of the MPL was not distributed with this
# file, You can obtain one at https://mozilla.org/MPL/2.0/.
# SPDX-License-Identifier: MPL-2.0

"""Measure source-string caching for repeated RMS PI-controller blocks."""

from pathlib import Path
import statistics
import tempfile
import time

from VeraGridEngine.Devices.Dynamic.var_factory import VarFactory
from VeraGridEngine.Templates.Rms.common.basic_devices import get_pi_current_controller
from VeraGridEngine.Utils.Symbolic.block import Block
from VeraGridEngine.Utils.Symbolic.blocks_cache import BlockStringCache
from VeraGridEngine.Utils.Symbolic.symbolic import Expr, Var, expression2numba


def build_rms_pi_controller_blocks(controller_count: int) -> tuple[list[Block], dict[int, str]]:
    """Build the equation-bearing blocks from repeated RMS PI controllers.

    :param controller_count: Number of independent RMS PI-controller templates.
    :return: Primitive blocks and the compiler names needed to render their equations.
    """
    blocks: list[Block] = list()
    compiler_names: dict[int, str] = dict()
    variable_index: int = 0
    controller_index: int

    # Independent factories reproduce the separate variable namespaces of devices in a grid.
    for controller_index in range(controller_count):
        variable_factory: VarFactory = VarFactory()
        template = get_pi_current_controller(
            vfactory=variable_factory,
            name=f"cached_pi_controller_{controller_index}",
        )
        candidate_block: Block
        for candidate_block in template.block.get_all_blocks():
            equations: list[Expr] = candidate_block.get_all_equations_list()
            if equations:
                blocks.append(candidate_block)
                equation: Expr
                for equation in equations:
                    variable: Var
                    for variable in equation.get_vars():
                        existing_name: str | None = compiler_names.get(variable.uid, None)
                        if existing_name is None:
                            compiler_names[variable.uid] = f"vars[{variable_index}]"
                            variable_index += 1
                        else:
                            pass
            else:
                pass

    return blocks, compiler_names


def render_block_source(block: Block, compiler_names: dict[int, str]) -> str:
    """Render one primitive block into the RHS assignments emitted by RMS compilation.

    :param block: Equation-bearing RMS block to convert to source text.
    :param compiler_names: Symbolic variable UID to generated-array-access mapping.
    :return: Generated source assignments for every equation in ``block``.
    """
    lines: list[str] = list()
    equations: list[Expr] = block.get_all_equations_list()
    equation_index: int
    equation: Expr

    # This is the same expression-to-string step used by the RMS RHS compiler.
    for equation_index, equation in enumerate(equations):
        expression_source: str = expression2numba(
            expr=equation,
            compiler_names_dict=compiler_names,
        )
        lines.append(f"    out[{equation_index}] = {expression_source}")

    return "\n".join(lines)


def render_all_block_sources(blocks: list[Block], compiler_names: dict[int, str]) -> list[str]:
    """Render the complete source set without consulting a cache.

    :param blocks: Primitive RMS blocks in compiler order.
    :param compiler_names: Symbolic variable UID to generated-array-access mapping.
    :return: Generated source for each block in the supplied order.
    """
    rendered_sources: list[str] = list()
    block: Block

    # Each conversion traverses the symbolic tree, which is the work the cache avoids.
    for block in blocks:
        rendered_sources.append(render_block_source(block, compiler_names))

    return rendered_sources


def read_cached_block_sources(cache: BlockStringCache, block_ids: list[str]) -> list[str]:
    """Read block sources in compiler order using either lazy or prefetched cache state.

    :param cache: Source cache already connected to its persistent backing store.
    :param block_ids: Persistent source identifiers in compiler order.
    :return: Cached source for every requested block.
    """
    cached_sources: list[str] = list()
    block_id: str

    # ``__getitem__`` lazily loads one source when prefetch has not filled local memory.
    for block_id in block_ids:
        cached_sources.append(cache[block_id])

    return cached_sources


def main() -> None:
    """Run direct, lazy-cache, and prefetched-cache source rendering timings.

    :return: Nothing.
    """
    controller_count: int = 32
    sample_count: int = 7
    blocks: list[Block]
    compiler_names: dict[int, str]
    blocks, compiler_names = build_rms_pi_controller_blocks(controller_count)
    block_ids: list[str] = list(f"rms.pi_controller.block.{index}" for index in range(len(blocks)))
    database_directory: tempfile.TemporaryDirectory[str] = tempfile.TemporaryDirectory()
    database_path: Path = Path(database_directory.name) / "rms_block_source.sqlite"
    initial_sources: list[str] = render_all_block_sources(blocks, compiler_names)
    writer: BlockStringCache = BlockStringCache(str(database_path))
    block_index: int

    # Populate the persistent store once, representing the first compiler pass.
    for block_index, block_id in enumerate(block_ids):
        writer[block_id] = initial_sources[block_index]
    writer.close()

    direct_samples_ns: list[int] = list()
    lazy_samples_ns: list[int] = list()
    prefetched_samples_ns: list[int] = list()
    sample_index: int
    for sample_index in range(sample_count):
        # Baseline: regenerate every block source from its symbolic expression tree.
        start_ns: int = time.perf_counter_ns()
        direct_sources: list[str] = render_all_block_sources(blocks, compiler_names)
        direct_samples_ns.append(time.perf_counter_ns() - start_ns)

        # Lazy mode makes one SQLite lookup per block as each source is requested.
        lazy_cache: BlockStringCache = BlockStringCache(str(database_path))
        start_ns = time.perf_counter_ns()
        lazy_sources: list[str] = read_cached_block_sources(lazy_cache, block_ids)
        lazy_samples_ns.append(time.perf_counter_ns() - start_ns)
        lazy_cache.close()

        # Prefetch mode uses one batched SQLite query before the compiler requests sources.
        prefetched_cache: BlockStringCache = BlockStringCache(str(database_path))
        start_ns = time.perf_counter_ns()
        prefetched_cache.prefetch(block_ids)
        prefetched_sources: list[str] = read_cached_block_sources(prefetched_cache, block_ids)
        prefetched_samples_ns.append(time.perf_counter_ns() - start_ns)
        prefetched_cache.close()

        # Cached source must be byte-for-byte identical to newly generated source.
        assert direct_sources == lazy_sources
        assert direct_sources == prefetched_sources

    direct_milliseconds: float = statistics.median(direct_samples_ns) / 1_000_000.0
    lazy_milliseconds: float = statistics.median(lazy_samples_ns) / 1_000_000.0
    prefetched_milliseconds: float = statistics.median(prefetched_samples_ns) / 1_000_000.0
    block_count: int = len(blocks)

    print(f"RMS PI controllers: {controller_count}; equation-bearing blocks: {block_count}")
    print(f"Direct source generation: {direct_milliseconds:.3f} ms")
    print(f"Lazy cache reads: {lazy_milliseconds:.3f} ms")
    print(f"Prefetched cache reads: {prefetched_milliseconds:.3f} ms")
    print(f"Lazy speedup: {direct_milliseconds / lazy_milliseconds:.1f}x")
    print(f"Prefetched speedup: {direct_milliseconds / prefetched_milliseconds:.1f}x")

    # The temporary directory keeps benchmarking isolated from any user cache database.
    database_directory.cleanup()


if __name__ == "__main__":
    main()
else:
    pass
