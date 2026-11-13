# This Source Code Form is subject to the terms of the Mozilla Public
# License, v. 2.0. If a copy of the MPL was not distributed with this
# file, You can obtain one at https://mozilla.org/MPL/2.0/.
# SPDX-License-Identifier: MPL-2.0

"""Tests for the persistent two-level symbolic block cache."""

from pathlib import Path

import pytest

from VeraGridEngine.Utils.Symbolic.blocks_cache import BlockStringCache
from VeraGridEngine.Utils.Symbolic.block import Block
import VeraGridEngine.Utils.Symbolic.symbolic as sym


def test_memory_lookup_and_missing_key_behavior(tmp_path: Path) -> None:
    """Verify in-memory values, defaults, membership, and missing-item errors.

    :param tmp_path: Temporary directory provided by pytest.
    :return: Nothing.
    """
    database_path: Path = tmp_path / "blocks.sqlite"
    cache: BlockStringCache = BlockStringCache(str(database_path))

    # Empty strings are valid cached code, so lookups must distinguish them from misses.
    cache["empty"] = ""
    cache["equation"] = "x = y"

    assert cache["empty"] == ""
    assert cache.get("equation", None) == "x = y"
    assert "equation" in cache
    assert cache.get("unknown", "default") == "default"
    assert "unknown" not in cache

    # The mapping interface must retain the standard missing-key contract.
    with pytest.raises(KeyError):
        cache["unknown"]

    cache.close()


def test_flush_persists_entries_for_a_new_cache_instance(tmp_path: Path) -> None:
    """Verify that buffered writes survive cache recreation.

    :param tmp_path: Temporary directory provided by pytest.
    :return: Nothing.
    """
    database_path: Path = tmp_path / "blocks.sqlite"
    writer: BlockStringCache = BlockStringCache(str(database_path))

    # Stage multiple values before one transaction writes the persistent cache.
    writer["first"] = "a = b"
    writer["second"] = "c = d"
    writer.flush()
    writer.close()

    reader: BlockStringCache = BlockStringCache(str(database_path))
    assert reader["first"] == "a = b"
    assert reader.get("second", None) == "c = d"
    reader.close()


def test_write_replaces_a_negative_cache_entry(tmp_path: Path) -> None:
    """Verify that assigning an absent identifier makes it immediately readable.

    :param tmp_path: Temporary directory provided by pytest.
    :return: Nothing.
    """
    database_path: Path = tmp_path / "blocks.sqlite"
    cache: BlockStringCache = BlockStringCache(str(database_path))

    # First record the miss, then ensure a later write invalidates that negative cache.
    assert cache.get("new-entry", None) is None
    cache["new-entry"] = "stored after miss"

    assert cache["new-entry"] == "stored after miss"
    assert "new-entry" in cache
    cache.close()


def test_prefetch_loads_persisted_entries_and_remembers_absent_ones(tmp_path: Path) -> None:
    """Verify batched loading handles duplicates, hits, and misses together.

    :param tmp_path: Temporary directory provided by pytest.
    :return: Nothing.
    """
    database_path: Path = tmp_path / "blocks.sqlite"
    writer: BlockStringCache = BlockStringCache(str(database_path))

    # Populate persistent data so prefetch exercises SQLite rather than local writes.
    writer["one"] = "1"
    writer["two"] = "2"
    writer["three"] = "3"
    writer.flush()
    writer.close()

    reader: BlockStringCache = BlockStringCache(str(database_path))
    block_ids: list[str] = list(("one", "two", "two", "missing", "three"))
    reader.prefetch(block_ids, chunk_size=2)

    expected_entries: dict[str, str] = dict(one="1", two="2", three="3")
    assert reader.cache == expected_entries
    assert reader.get("missing", None) is None
    assert "missing" in reader._missing
    reader.close()


def test_block_source_compilation_reuses_prefetched_equations(tmp_path: Path) -> None:
    """Model the two-pass cache contract for symbolic block source compilation.

    :param tmp_path: Temporary directory provided by pytest.
    :return: Nothing.
    """
    database_path: Path = tmp_path / "blocks.sqlite"
    current: sym.Var = sym.Var("current")
    voltage: sym.Var = sym.Var("voltage")
    current_reference: sym.Var = sym.Var("current_reference")
    voltage_reference: sym.Var = sym.Var("voltage_reference")
    current_controller: Block = Block(
        name="rms.current_controller",
        algebraic_vars=list((current,)),
        algebraic_eqs=list((current - current_reference,)),
    )
    voltage_controller: Block = Block(
        name="rms.voltage_controller",
        algebraic_vars=list((voltage,)),
        algebraic_eqs=list((voltage - voltage_reference,)),
    )
    compiler_names: dict[int, str] = dict(
        ((current.uid, "x[0]"), (voltage.uid, "x[1]"),
         (current_reference.uid, "p[0]"), (voltage_reference.uid, "p[1]")),
    )
    current_controller_code: str = sym.expression2numba(
        expr=current_controller.algebraic_eqs[0],
        compiler_names_dict=compiler_names,
    )
    voltage_controller_code: str = sym.expression2numba(
        expr=voltage_controller.algebraic_eqs[0],
        compiler_names_dict=compiler_names,
    )

    # The first compiler pass renders the equations and persists them by block ID.
    writer: BlockStringCache = BlockStringCache(str(database_path))
    writer[current_controller.name] = current_controller_code
    writer[voltage_controller.name] = voltage_controller_code
    writer.close()

    # A later compiler pass must batch the block IDs and reuse the exact source.
    reader: BlockStringCache = BlockStringCache(str(database_path))
    assembly_order: list[str] = list((
        voltage_controller.name,
        current_controller.name,
        voltage_controller.name,
    ))
    reader.prefetch(assembly_order)
    assembled_code: list[str] = list()
    block_name: str
    for block_name in assembly_order:
        assembled_code.append(reader[block_name])

    assert assembled_code == list((
        voltage_controller_code,
        current_controller_code,
        voltage_controller_code,
    ))
    reader.close()


def test_context_manager_flushes_pending_entries(tmp_path: Path) -> None:
    """Verify context exit flushes pending writes before closing the connection.

    :param tmp_path: Temporary directory provided by pytest.
    :return: Nothing.
    """
    database_path: Path = tmp_path / "blocks.sqlite"

    # Exercise the public context-manager lifecycle without calling flush explicitly.
    with BlockStringCache(str(database_path)) as writer:
        writer["managed"] = "context value"

    reader: BlockStringCache = BlockStringCache(str(database_path))
    assert reader["managed"] == "context value"
    reader.close()
