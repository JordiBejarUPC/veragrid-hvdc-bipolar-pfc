"""Print PFD conversion statistics for the supplied examples.

Run from the repository root with ``python -m trunk.power_factory_api.pfd_examples_stats``.
Pass PFD paths as arguments to select other models.
"""

import argparse
from pathlib import Path

import pandas as pd

from VeraGridEngine.basic_structures import Logger
from VeraGridEngine.IO.dgs.devices.dgs_circuit import DgsCircuit
from trunk.power_factory_api.extract_pfd_objects import pfd_to_dgs_circuit


def main() -> None:
    """Convert the requested models and print the growing statistics table.

    :return: None.
    """
    # Use paths relative to this script so the examples work from any directory.
    example_dir: Path = Path(__file__).resolve().parent
    dynamics_dir: Path = example_dir.parent / "dynamics"
    examples: list[Path] = [example_dir / "14 Bus System.pfd",
                            example_dir / "GB Reduced Model.pfd",
                            example_dir / "Modelo del SEIN 2026.pfd",
                            example_dir / "Chile_OD.pfd",
                            dynamics_dir / "T4_RMS_CSC_Simple_powerfactory_reference" / "T4_RMS_CSC_Simple_mdlWIP.pfd",
                            dynamics_dir / "DFIG_RMS_v5_powerfactory_reference" / "DFIG_RMS_v5_Export.pfd"]
    parser: argparse.ArgumentParser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("models", nargs="*", type=Path, help="PFD files; defaults to the six supplied models")
    parser.add_argument("--library", type=Path, default=None, help="optional PowerFactory library PFD")
    args: argparse.Namespace = parser.parse_args()
    models: list[Path] = args.models if args.models else examples
    rows: list[dict[str, str | int]] = list()

    # Print each completed pass so long conversions remain visible in the console.
    for path in models:
        print(f"\nConverting {path} ...", flush=True)
        logger: Logger = Logger()
        circuit: DgsCircuit = pfd_to_dgs_circuit(path, library_source=args.library, logger=logger)
        missing: int = int(next(entry.value for entry in logger.entries if entry.msg == "PFD unresolved references"))
        rows.append({"Model": path.name,
                     "Buses": len(circuit.elmterms),
                     "Lines": len(circuit.elmlnes),
                     "Transformers": len(circuit.elmtr2s) + len(circuit.elmtr3s) + len(circuit.elmtr4s),
                     "Loads": len(circuit.elmlods),
                     "Generators": len(circuit.elmsyms) + len(circuit.elmgenstats) + len(circuit.elmasms),
                     "Unmapped": len(circuit.unmapped_objects),
                     "Missing references": missing})
        frame: pd.DataFrame = pd.DataFrame.from_records(rows)
        print(frame.to_string(index=False), flush=True)
        del circuit, logger


if __name__ == "__main__":
    main()
