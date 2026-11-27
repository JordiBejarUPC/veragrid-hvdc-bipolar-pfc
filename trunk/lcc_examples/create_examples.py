"""Create small native VeraGrid examples for LCC and hybrid converter schematics."""

from pathlib import Path
from VeraGridEngine.Devices.multi_circuit import MultiCircuit
from VeraGridEngine.Devices.Substation.bus import Bus
from VeraGridEngine.Devices.Branches.dc_line import DcLine
from VeraGridEngine.Devices.Branches.lcc import LCC
from VeraGridEngine.Devices.Branches.vsc import VSC
from VeraGridEngine.Devices.Diagrams.schematic_diagram import SchematicDiagram
from VeraGridEngine.IO.file_save import FileSave
from VeraGridEngine.enumerations import ConverterControlType, LccControlType, LccOperatingMode


def make_example(bridges: int, hybrid: bool) -> MultiCircuit:
    """Build a two-station HVDC circuit with a saved three-terminal schematic.

    :param bridges: Number of series six-pulse bridges in the LCC stations.
    :param hybrid: Use a voltage-controlling VSC at the receiving end.
    :return: Circuit containing the devices and schematic.
    """
    circuit: MultiCircuit = MultiCircuit(Sbase=100.0)
    dc_base: float = 250.0 if bridges == 1 else 500.0
    power: float = 40.0 if bridges == 1 else 200.0
    resistance_pu: float = 0.016 if bridges == 1 else 0.018
    reactance: float = 8.0 if bridges == 1 else 12.0
    sending_ac: Bus = circuit.add_bus(Bus(name="Sending AC", Vnom=200.0, is_slack=True))
    sending_dc: Bus = circuit.add_bus(Bus(name="Sending DC+", Vnom=dc_base, is_dc=True))
    receiving_dc: Bus = circuit.add_bus(Bus(name="Receiving DC+", Vnom=dc_base, is_dc=True))
    receiving_ac: Bus = circuit.add_bus(Bus(name="Receiving AC", Vnom=200.0, is_slack=True))
    dc_return: Bus = circuit.add_bus(Bus(name="DC return", Vnom=dc_base, is_dc=True, is_grounded=True))
    rectifier: LCC = LCC(name=f"{6 * bridges}-pulse rectifier", bus_from=sending_dc, bus_to=sending_ac,
                         bus_dc_n=dc_return, bridges=bridges, commutation_reactance=reactance,
                         lcc_control=LccControlType.DcPower, control_setpoint=power, rate=300.0)
    circuit.add_lcc(rectifier)
    if hybrid:
        receiving: VSC = VSC(name="VSC inverter", bus_from=receiving_dc, bus_to=receiving_ac,
                             bus_dc_n=dc_return, alpha1=0.0, alpha2=0.0, alpha3=0.0, rate=300.0,
                             control1=ConverterControlType.Vm_dc, control1_dev=receiving_dc, control1_val=1.0,
                             control2=ConverterControlType.Qac, control2_val=0.0)
        circuit.add_vsc(receiving)
    else:
        receiving = LCC(name=f"{6 * bridges}-pulse inverter", bus_from=receiving_dc, bus_to=receiving_ac,
                        bus_dc_n=dc_return, bridges=bridges, commutation_reactance=reactance,
                        operating_mode=LccOperatingMode.Inverter, lcc_control=LccControlType.DcVoltage,
                        control_setpoint=dc_base, rate=300.0)
        circuit.add_lcc(receiving)
    line: DcLine = DcLine(name="DC cable", bus_from=sending_dc, bus_to=receiving_dc, r=resistance_pu, rate=300.0)
    circuit.add_dc_line(line)
    diagram: SchematicDiagram = SchematicDiagram(name="Converter stations")
    for bus, x, y in ((sending_ac, 0, 80), (sending_dc, 330, 80), (receiving_dc, 680, 80),
                      (receiving_ac, 1010, 80), (dc_return, 505, 430)):
        diagram.update_graphic_location(api_object=bus, x=x, y=y, w=180, h=40)
    diagram.update_graphic_location(api_object=rectifier, x=235, y=230, w=68, h=68)
    diagram.update_graphic_location(api_object=receiving, x=920, y=230, w=68, h=68)
    diagram.update_graphic_location(api_object=line, x=0, y=0, w=0, h=0)
    circuit.add_diagram(diagram)
    return circuit


def main() -> None:
    """Write the example projects alongside the source grids.

    :return: None.
    """
    folder: Path = Path(__file__).resolve().parents[2] / "Grids_and_profiles/grids/LCC examples"
    folder.mkdir(parents=True, exist_ok=True)
    for filename, bridges, hybrid in (("01_6_pulse.veragrid", 1, False),
                                      ("02_12_pulse.veragrid", 2, False),
                                      ("03_hybrid_lcc_vsc.veragrid", 2, True)):
        target: Path = folder / filename
        logger = FileSave(circuit=make_example(bridges, hybrid), file_name=str(target)).save()
        if logger.has_errors():
            raise RuntimeError(f"Could not save example {target}: {logger}")
        else:
            print(target)


if __name__ == "__main__":
    main()
