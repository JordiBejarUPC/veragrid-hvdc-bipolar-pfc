# This Source Code Form is subject to the terms of the Mozilla Public
# License, v. 2.0. If a copy of the MPL was not distributed with this
# file, You can obtain one at https://mozilla.org/MPL/2.0/.
# SPDX-License-Identifier: MPL-2.0

"""Persist version-two block content hashes in the committed RMS fixtures."""

from __future__ import annotations

import json
import os
from pathlib import Path
import tempfile
import zipfile

from VeraGridEngine.Devices.Dynamic.var_factory import VarFactory
from VeraGridEngine.Utils.Symbolic.symbolic_io import BlockParser
from VeraGridEngine.Utils.Symbolic.symbolic_io import BlockSaver


def get_fixture_paths() -> tuple[Path, ...]:
    """Return every committed RMS fixture requiring content-hash persistence.

    :return: Absolute paths to the RMS benchmark archives.
    """
    fixture_directory: Path = Path(__file__).resolve().parents[3] / "src" / "tests" / "data" / "dynamics_andes"
    return (
        fixture_directory / "kundur.veragrid",
        fixture_directory / "ieee14.veragrid",
        fixture_directory / "ieee39.veragrid",
        fixture_directory / "npcc140.veragrid",
        fixture_directory / "wecc179.veragrid",
    )


def load_symbolic_data(archive: zipfile.ZipFile) -> dict[str, object]:
    """Read the symbolic registry members needed by ``BlockParser``.

    :param archive: Open fixture archive.
    :return: Symbolic registry grouped in the parser's expected schema.
    """
    member_names: tuple[str, ...] = (
        "vars",
        "consts",
        "diff_vars",
        "shared_references",
        "connections",
        "blocks",
    )
    symbolic_data: dict[str, object] = dict()
    member_name: str
    for member_name in member_names:
        member_path: str = "symbolic_data/" + member_name + ".symbolic"
        symbolic_data[member_name] = json.loads(archive.read(member_path))
    return symbolic_data


def build_content_hashes(symbolic_data: dict[str, object]) -> dict[int, str]:
    """Parse legacy block records and calculate their current content hashes.

    :param symbolic_data: Raw symbolic registry loaded from one fixture.
    :return: Content hash keyed by persistent block UID.
    """
    var_factory: VarFactory = VarFactory()
    parser: BlockParser = BlockParser(var_factory=var_factory)
    parser.parse(data=symbolic_data)
    saver: BlockSaver = BlockSaver(var_factory=var_factory)
    for block in parser.block_dict.values():
        saver.save_block(block)

    hashes: dict[int, str] = dict()
    block_uid: int
    block_data: dict[str, object]
    for block_uid, block_data in saver.get_blocks().items():
        content_hash: object | None = block_data.get("content_hash", None)
        if isinstance(content_hash, str):
            hashes[block_uid] = content_hash
        else:
            raise AssertionError("Serialized block did not produce a content hash.")
    return hashes


def migrate_fixture(fixture_path: Path) -> int:
    """Add hashes to one archive while preserving every non-block ZIP member.

    :param fixture_path: Existing ``.veragrid`` archive to upgrade in place.
    :return: Number of block records upgraded.
    """
    if fixture_path.is_file():
        pass
    else:
        raise FileNotFoundError("Missing RMS fixture: " + str(fixture_path))

    with zipfile.ZipFile(fixture_path, "r") as source_archive:
        symbolic_data: dict[str, object] = load_symbolic_data(archive=source_archive)
        hashes: dict[int, str] = build_content_hashes(symbolic_data=symbolic_data)
        raw_blocks: object | None = symbolic_data.get("blocks", None)
        if isinstance(raw_blocks, dict):
            pass
        else:
            raise AssertionError("Fixture symbolic blocks must be a UID-keyed dictionary.")

        raw_block: object
        for raw_block in raw_blocks.values():
            if isinstance(raw_block, dict):
                block_uid: object | None = raw_block.get("uid", None)
                if isinstance(block_uid, int):
                    content_hash: str | None = hashes.get(block_uid, None)
                    if content_hash is not None:
                        raw_block["content_hash_version"] = 2
                        raw_block["content_hash"] = content_hash
                    else:
                        raise AssertionError("Parsed block hash is missing for UID " + str(block_uid))
                else:
                    raise AssertionError("Fixture block has no integer persistent UID.")
            else:
                raise AssertionError("Fixture block record must be a dictionary.")

        blocks_payload: bytes = json.dumps(raw_blocks, indent=4).encode("utf-8")
        descriptor, temporary_name = tempfile.mkstemp(
            prefix=fixture_path.stem + ".",
            suffix=".veragrid",
            dir=fixture_path.parent,
        )
        os.close(descriptor)
        temporary_path: Path = Path(temporary_name)
        try:
            with zipfile.ZipFile(temporary_path, "w") as target_archive:
                member: zipfile.ZipInfo
                for member in source_archive.infolist():
                    if member.filename == "symbolic_data/blocks.symbolic":
                        target_archive.writestr(member, blocks_payload)
                    else:
                        target_archive.writestr(member, source_archive.read(member.filename))
            temporary_path.replace(fixture_path)
        finally:
            if temporary_path.is_file():
                temporary_path.unlink()
            else:
                pass

    return len(hashes)


def main() -> None:
    """Persist block content hashes in every benchmark archive.

    :return: None.
    """
    fixture_path: Path
    for fixture_path in get_fixture_paths():
        block_count: int = migrate_fixture(fixture_path=fixture_path)
        print(f"{fixture_path.name}: persisted content hashes for {block_count} blocks")


if __name__ == "__main__":
    main()
else:
    pass
