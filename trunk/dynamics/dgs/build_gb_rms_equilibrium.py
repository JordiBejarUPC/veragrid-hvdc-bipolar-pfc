"""Build a GB VeraGrid case with a feasible RMS governor operating point."""

from pathlib import Path
import sys

# Running the builder directly does not add the repository's src directory.
sys.path.insert(0, str(Path(__file__).resolve().parents[3] / "src"))

from VeraGridEngine.Devices.Injections.generator import Generator
from VeraGridEngine.Devices.multi_circuit import MultiCircuit
from VeraGridEngine.IO.file_open import FileOpen, FileOpenOptions
from VeraGridEngine.IO.file_save import FileSave, FileSavingOptions
from VeraGridEngine.basic_structures import Logger
from VeraGridEngine.enumerations import DynamicSimulationMode, FileType


def main() -> None:
    """Import GB DGS, widen two governor limits, and save GUI settings.

    :return: None.
    """
    root: Path = Path(__file__).resolve().parents[3]
    source: Path = root / "src/tests/data/grids/DGS/gb_reduced_complete_static_dynamic.dgs"
    target: Path = Path(__file__).resolve().parent / "gb_rms_governor_limit_1_2.veragrid"

    # Import the source equations and equipment before widening the two
    # governor valve limits that are infeasible at the exported dispatch.
    opened: FileOpen = FileOpen(
        file_name=str(source),
        options=FileOpenOptions(
            file_type=FileType.DGS,
            dgs_use_dynamic_information=True,
            dgs_dynamic_simulation_mode=DynamicSimulationMode.RMS,
        ),
    )
    grid: MultiCircuit = opened.open()
    generator: Generator
    for generator in grid.generators:
        if generator.idtag == "4362":
            generator.rms_model.set_parameter_in_model(var_name="gov_GOV__A1U", new_value=1.2)
        elif generator.idtag == "4387":
            generator.rms_model.set_parameter_in_model(var_name="gov_GOV__A1U", new_value=1.2)
        else:
            pass

    # Persist the options needed to reproduce the validated GUI workflow.
    gui_config: dict[str, dict[str, object]] = dict()
    gui_config["power_flow"] = dict(reactive_power_control_mode=True)
    gui_config["dyn"] = dict(
        small_signal_modes_number=80,
        rms_initialization_method="Explicit",
        ss_assessment_time_spinBox_2=0.0,
    )
    json_files: dict[str, dict[str, dict[str, object]]] = dict(gui_config=gui_config)
    options: FileSavingOptions = FileSavingOptions(
        file_type=FileType.VeraGrid,
        dictionary_of_json_files=json_files,
        scn_idx=0,
    )
    logger: Logger = FileSave(circuit=grid, file_name=str(target), options=options).save()
    if len(logger.entries) > 0:
        print(f"Saved {target} with {len(logger.entries)} diagnostics")
    else:
        print(f"Saved {target}")


if __name__ == "__main__":
    main()
else:
    pass
