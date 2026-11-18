"""Audit final held-versus-solved signal ownership through production DGS import."""
import argparse
import json
from pathlib import Path
import traceback

from VeraGridEngine.Devices.multi_circuit import MultiCircuit
from VeraGridEngine.Devices.Parents.dynamic_parent import DynamicDevice
from VeraGridEngine.Utils.Symbolic.block import Block
from VeraGridEngine.IO.dgs.dgs_to_veragrid import dgs_to_circuit
from VeraGridEngine.enumerations import DynamicSimulationMode
from VeraGridEngine.basic_structures import Logger
from VeraGridEngine.Utils.Symbolic.symbolic import BinOp, Expr, Var


def conflicts(model: Block) -> list[dict[str, object]]:
    """Find held variables also produced by solved equations.

    :param model: Imported runtime block tree.
    :return: Conflicting held and solved owners.
    """
    # Record solved producers before checking whether a held owner duplicates one.
    blocks: list[Block] = model.get_all_blocks()
    producers: dict[int, list[dict[str, str]]] = dict()
    block: Block
    variable: Var
    for block in blocks:
        for variable in block.state_vars:
            producers.setdefault(variable.uid, list()).append(dict(block=block.name, kind="state"))
        equation: Expr
        for equation in block.algebraic_eqs:
            if isinstance(equation, BinOp) and equation.op == '-' and isinstance(equation.left, Var):
                producers.setdefault(equation.left.uid, list()).append(
                    dict(block=block.name, kind="algebraic", equation=str(equation)))
            else:
                pass
    found: list[dict[str, object]] = list()
    for block in blocks:
        expression: Expr
        for variable, expression in block.event_dict.items():
            if variable.uid in producers:
                found.append(dict(signal=variable.name, held_by=block.name,
                                  held_expression=str(expression), producers=producers[variable.uid]))
            else:
                pass
    return found


def main() -> None:
    """Audit final ownership through the production DGS import.

    :return: None. Write the requested JSON audit report.
    """
    parser: argparse.ArgumentParser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, required=True)
    args: argparse.Namespace = parser.parse_args()
    root: Path = Path("src/tests/data/grids/DGS")
    paths: list[Path] = sorted(path for directory in root.glob("native_*")
                               if directory.is_dir() for path in directory.rglob("*.dgs"))
    paths.extend(sorted(root.glob("hvdc_vsc_v*_complete_static_dynamic.dgs")))
    report: dict[str, object] = dict(scope=__doc__, files=list())
    rows: list[dict[str, object]] = list()
    path: Path
    for path in paths:
        logger: Logger = Logger()
        row: dict[str, object] = dict(file=str(path))
        try:
            grid: MultiCircuit = dgs_to_circuit(
                str(path), use_dynamic_information=True,
                dynamic_simulation_mode=DynamicSimulationMode.RMS, logger_=logger)
            devices: list[DynamicDevice] = list(device for device in grid.get_all_elements_iter()
                                                if isinstance(device, DynamicDevice) and not device.rms_model.empty())
            conflict_rows: list[dict[str, object]] = list()
            device: DynamicDevice
            for device in devices:
                conflict: dict[str, object]
                for conflict in conflicts(device.rms_model):
                    conflict_row: dict[str, object] = dict(device=device.name)
                    conflict_row.update(conflict)
                    conflict_rows.append(conflict_row)
            row["after_final_cleanup"] = conflict_rows
            row["dynamic_devices"] = len(devices)
            row["import_gaps"] = sorted(set(entry.msg for entry in logger.entries
                                            if any(word in entry.msg.lower()
                                                   for word in ("could not", "unsupported", "unavailable", "unresolved"))))
        except (ValueError, KeyError, TypeError, RuntimeError) as error:
            row["error"] = str(error)
            row["traceback"] = traceback.format_exc(limit=3)
        else:
            pass
        rows.append(row)
        print(path.name, row.get("error", "audited"), flush=True)
    report["files"] = rows
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(json.dumps(report, indent=2) + "\n")


if __name__=='__main__':
    main()
