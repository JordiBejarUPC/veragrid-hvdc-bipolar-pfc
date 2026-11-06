from pathlib import Path
from typing import Dict, List

from VeraGridEngine.Devices.Dynamic.emt_template import EmtModelTemplate
from VeraGridEngine.Devices.Dynamic.rms_template import RmsModelTemplate
from VeraGridEngine.Devices.Dynamic.var_factory import VarFactory
from VeraGridEngine.Devices.Injections.battery import Battery
from VeraGridEngine.Devices.Injections.generator import Generator
from VeraGridEngine.Devices.Substation.bus import Bus
from VeraGridEngine.Devices.multi_circuit import MultiCircuit
from VeraGridEngine.IO.dgs.dgs_circuit import DgsCircuit
from VeraGridEngine.IO.dgs.dgs_import_metadata import assign_import_template
from VeraGridEngine.IO.dgs.dgs_to_veragrid import _set_generators_nominal_frequency
from VeraGridEngine.IO.dgs.dynamic_models.dynamic_model_import import DynamicModelImport
from VeraGridEngine.IO.file_open import FileOpen, FileOpenOptions
from VeraGridEngine.Utils.Symbolic.block import Block
from VeraGridEngine.Utils.Symbolic.symbolic import Var
from VeraGridEngine.basic_structures import Logger
from VeraGridEngine.enumerations import DeviceType, DynamicSimulationMode, FileType, VarPowerFlowReferenceType

import pytest

DGS_FOLDER: Path = Path(__file__).parents[2] / "data" / "grids" / "DGS"


def test_gb_dgs_activates_its_controllers_when_opened() -> None:
    """Assign every controller of the GB export through the user file-open path.

    :return: None.
    """
    path: Path = DGS_FOLDER / "gb_reduced_complete_static_dynamic.dgs"
    grid: MultiCircuit = FileOpen(
        file_name=str(path),
        options=FileOpenOptions(
            file_type=FileType.DGS,
            dgs_use_dynamic_information=True,
            dgs_dynamic_simulation_mode=DynamicSimulationMode.RMS,
        ),
    ).open()
    counts: Dict[str, int] = dict()
    for generator in grid.generators:
        if generator.rms_template is not None:
            name: str = generator.rms_template.name.split(" [")[0]
            counts[name] = counts.get(name, 0) + 1
        else:
            pass
    assert counts.get("WECC BESS Control System", 0) == 28
    assert counts.get("WECC WT Control System Type 4B", 0) == 28
    assert counts.get("Gen Control-Sync Condenser", 0) == 6
    assert sum(count for name, count in counts.items() if name.startswith("WECC HVDC")) == 7
    assert grid.fBase == 50.0
    assert all(generator.freq == 50.0 for generator in grid.generators)


def _open_with_nominal_frequency(frequency: str, folder: Path) -> MultiCircuit:
    """Open a small repository DGS after rewriting the ``frnom`` of its ElmNet.

    :param frequency: Text written in the ``frnom`` column.
    :param folder: Temporary folder receiving the rewritten file.
    :return: Opened circuit.
    """
    text: str = (DGS_FOLDER / "SinglePhasePowerGroundedStar.dgs").read_bytes().decode("utf-8")
    lines: List[str] = text.split("\n")
    header: int = [index for index, line in enumerate(lines) if line.startswith("$$ElmNet;")][0]
    fields: List[str] = lines[header + 1].split(";")
    fields[4] = frequency
    lines[header + 1] = ";".join(fields)
    path: Path = folder / "frequency.dgs"
    path.write_bytes("\n".join(lines).encode("utf-8"))
    return FileOpen(file_name=str(path), options=FileOpenOptions(file_type=FileType.DGS)).open()


@pytest.mark.parametrize("frnom, expected", [("60", 60.0), ("0", 50.0)])
def test_elmnet_frequency_owns_the_system_frequency(tmp_path: Path, frnom: str, expected: float) -> None:
    """Take the system frequency from the ElmNet, and refuse a null one.

    :param tmp_path: Temporary folder fixture.
    :param frnom: Text written in the ``frnom`` column.
    :param expected: Expected system frequency in Hz.
    :return: None.
    """
    assert _open_with_nominal_frequency(frnom, tmp_path).fBase == expected


def test_every_machine_takes_the_nominal_frequency() -> None:
    """Give generators and batteries the same nominal frequency.

    :return: None.
    """
    grid: MultiCircuit = MultiCircuit()
    bus: Bus = Bus(name="Bus")
    grid.add_bus(bus)
    generator: Generator = Generator(name="Machine", freq=50.0)
    battery: Battery = Battery(name="Storage")
    grid.add_generator(bus=bus, api_obj=generator)
    grid.add_battery(bus=bus, api_obj=battery)
    _set_generators_nominal_frequency(grid=grid, frequency=60.0)
    assert generator.freq == 60.0
    assert battery.freq == 60.0


def _build_unbuildable_block(name: str) -> Block:
    """Build a block that declares a generator interface but cannot build a model.

    :param name: Block name.
    :return: Block rejected by the template setters.
    """
    block: Block = Block(name=name)
    block.in_vars = [Var(name="Vm", reference=VarPowerFlowReferenceType.Vm),
                     Var(name="Va", reference=VarPowerFlowReferenceType.Va)]
    block.external_mapping = {VarPowerFlowReferenceType.P: Var(name="Pg"), VarPowerFlowReferenceType.Q: Var(name="Qg")}
    block.out_vars = None
    return block


def test_rejected_rms_template_is_not_left_on_its_host() -> None:
    """Leave the host empty when its RMS template cannot build a model.

    :return: None.
    """
    host: Generator = Generator(name="Host")
    host.set_var_factory(VarFactory())
    template: RmsModelTemplate = RmsModelTemplate(name="Broken")
    template.block = _build_unbuildable_block("Broken")
    with pytest.raises((TypeError, ValueError, KeyError)):
        assign_import_template(host, template)
    assert host.rms_template is None


class _UnattachableGenerator(Generator):
    """Generator whose bus refuses the attachment that follows the model publication."""

    @property
    def bus(self) -> Bus:
        """Refuse every read of the connection bus.

        :return: Never returns.
        """
        raise ValueError("Bus refuses the attachment")

    @bus.setter
    def bus(self, val: Bus | None) -> None:
        """Ignore the connection bus.

        :param val: Connection bus.
        :return: None.
        """
        pass


def test_rejected_emt_template_restores_the_previous_model() -> None:
    """Bring back the previous EMT model when attaching the new one fails.

    The EMT setter publishes the new model before it attaches it to the bus.

    :return: None.
    """
    host: Generator = _UnattachableGenerator(name="Host")
    host.set_var_factory(VarFactory())
    previous_model: Block = host.emt_model
    template: EmtModelTemplate = EmtModelTemplate(name="Unattachable")
    template.block = Block(name="Unattachable")
    with pytest.raises(ValueError):
        assign_import_template(host, template)
    assert host.emt_template is None
    assert host.emt_model is previous_model


def test_host_rejection_warns_and_retires_the_template() -> None:
    """Report a rejected template and keep it out of the assignable catalogue.

    :return: None.
    """
    grid: MultiCircuit = MultiCircuit()
    bus: Bus = Bus(name="Bus")
    grid.add_bus(bus)
    host: Generator = Generator(name="Host", idtag="GEN_FID")
    grid.add_generator(bus=bus, api_obj=host)
    logger: Logger = Logger()
    importer: DynamicModelImport = DynamicModelImport(DgsCircuit(), grid, DynamicSimulationMode.RMS, logger)
    template: RmsModelTemplate = RmsModelTemplate(name="Broken")
    template.block = _build_unbuildable_block("Broken")
    template.tpe = DeviceType.GeneratorDevice
    activated: bool = importer._activate_dgs_direct_template(
        template_obj=template,
        host_identity=("GEN_FID", DeviceType.GeneratorDevice, "ElmGenstat", "Host"),
        adapter_kind=None,
    )
    assert not activated
    assert host.rms_template is None
    assert template.tpe == DeviceType.DynamicModelHostDevice
    assert any("rejected its template" in entry.msg for entry in logger.entries)
