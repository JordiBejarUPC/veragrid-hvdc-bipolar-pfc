"""Store the Julia reactive-power dispatch in the WECC small-signal fixture."""

import argparse
import csv
import json
from pathlib import Path
from tempfile import TemporaryDirectory
from typing import Any
from zipfile import ZipFile, ZipInfo

from run_small_signal import DATA
from VeraGridEngine.Devices.multi_circuit import MultiCircuit
from VeraGridEngine.Devices.Injections.generator import Generator
from VeraGridEngine.IO.file_open import FileOpen


def store_wecc_dispatch(grid: MultiCircuit, dispatch_path: Path) -> None:
    """Set the saved generator reactive dispatch in MVAr.

    :param grid: WECC small-signal benchmark grid.
    :param dispatch_path: Julia dispatch export in system per unit.
    :returns: None.
    """
    with dispatch_path.open(newline="", encoding="utf-8") as stream:
        dispatch: dict[str, float] = {
            row["name"]: float(row["Q"]) * grid.Sbase for row in csv.DictReader(stream)
        }

    # Validate the complete source before changing any generator record.
    generator: Generator
    for generator in grid.generators:
        if generator.active:
            source_name: str = "generator-" + generator.name.replace("_", "-")
            reactive_power: float | None = dispatch.get(source_name, None)
            if reactive_power is None or not generator.Qmin - 1e-4 <= reactive_power <= generator.Qmax + 1e-4:
                raise ValueError(f"{generator.name}: missing or out-of-limit Julia reactive dispatch")
            else:
                pass
        else:
            pass

    for generator in grid.generators:
        if generator.active:
            generator.Q = dispatch["generator-" + generator.name.replace("_", "-")]
        else:
            pass


def update_wecc_dispatch(fixture: Path, dispatch_path: Path) -> None:
    """Update one saved fixture atomically after validating the dispatch.

    :param fixture: Existing WECC small-signal archive.
    :param dispatch_path: Julia dispatch export.
    :returns: None.
    """
    grid: MultiCircuit = FileOpen(file_name=str(fixture)).open()
    store_wecc_dispatch(grid, dispatch_path)
    dispatch: dict[str, float] = {generator.name: generator.Q for generator in grid.generators
                                  if generator.active}
    with TemporaryDirectory(dir=fixture.parent) as scratch:
        temporary_path: Path = Path(scratch) / fixture.name
        # Preserve every other archive member, including the symbolic models.
        with ZipFile(fixture) as source, ZipFile(temporary_path, mode="w") as destination:
            destination.comment = source.comment
            member: ZipInfo
            for member in source.infolist():
                payload: bytes = source.read(member)
                if member.filename == "model_data/generator.model":
                    records: list[dict[str, Any]] = json.loads(payload)
                    record: dict[str, Any]
                    for record in records:
                        setpoint: float | None = dispatch.get(record["name"], None)
                        if setpoint is not None:
                            record["Q"] = setpoint
                        else:
                            pass
                    payload = json.dumps(records, ensure_ascii=False).encode("utf-8")
                else:
                    pass
                destination.writestr(member, payload)
        temporary_path.replace(fixture)


def main() -> None:
    """Read the fixture and dispatch paths from the command line.

    :returns: None.
    """
    parser: argparse.ArgumentParser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--dispatch", type=Path, required=True)
    parser.add_argument("--fixture", type=Path, default=DATA / "wecc_240.veragrid")
    args: argparse.Namespace = parser.parse_args()
    update_wecc_dispatch(args.fixture.resolve(), args.dispatch)


if __name__ == "__main__":
    main()
else:
    pass
