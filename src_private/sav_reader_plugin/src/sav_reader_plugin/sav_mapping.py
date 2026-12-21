"""Map decoded SAV equipment to VeraGrid's PSS/E RAW objects."""

import math
from typing import Any
from VeraGridEngine.basic_structures import Logger
from VeraGridEngine.Devices.multi_circuit import MultiCircuit
from VeraGridEngine.Devices.Substation.bus import Bus
from VeraGridEngine.Devices.Injections.generator import Generator
from VeraGridEngine.enumerations import GeneratorControlMode, GeneratorType
from VeraGridEngine.IO.raw.psse_circuit import PsseCircuit
from VeraGridEngine.IO.raw.raw_to_veragrid import psse_to_veragrid
from VeraGridEngine.IO.raw.psse_object import RawObject
from VeraGridEngine.IO.raw.psse_property import PsseProperty
from VeraGridEngine.IO.raw.versioned.base.transformer import RawTransformer
from VeraGridEngine.IO.raw.versioned.base.facts import RawFACTS
from VeraGridEngine.IO.raw.versioned.base.induction_machine import RawInductionMachine
from VeraGridEngine.IO.raw.versioned.base.two_terminal_dc_line import RawTwoTerminalDCLine
from VeraGridEngine.IO.raw.versioned.base.vsc_dc_line import RawVscDCLine
from VeraGridEngine.IO.raw.versioned.base.substation import RawSubstation
from VeraGridEngine.IO.raw.versioned.base.node import RawNode
from VeraGridEngine.IO.raw.versioned.v35.substation_switching_device import RawSubstationSwitchingDeviceV35
from VeraGridEngine.IO.raw.versioned.base.equipment_terminal import RawEquipmentTerminal
from VeraGridEngine.IO.raw.versioned.base.impedance_correction_table import RawImpedanceCorrectionTable
from VeraGridEngine.IO.raw.versioned.base.bus import RawBus
from VeraGridEngine.IO.raw.versioned.base.gne_device import RawGneDevice
from VeraGridEngine.IO.raw.versioned.base.multi_section_line import RawMultiLineSection
from VeraGridEngine.IO.raw.versioned.base.branch import RawBranch
from VeraGridEngine.IO.raw.versioned.base.generator import RawGenerator
from VeraGridEngine.IO.raw.versioned.base.multi_terminal_dc import RawMultiTerminalDC, RawMultiTerminalDCConverter, RawMultiTerminalDCBus, RawMultiTerminalDCLink


class SavMultiTerminalDc(RawMultiTerminalDC):
    """Retain SAV source data alongside a PSS/E multi-terminal DC record."""

    __slots__ = ("source_record",)

    def __init__(self, record: dict[str, Any]) -> None:
        """Retain network, converter, DC bus and DC line source records.

        :param record: Validated SAV network and its nested records.
        :return: None.
        """
        super().__init__()
        self.NAME = record["name"]
        self.NCONV = record["converter_count"]
        self.NDCBS = record["dc_bus_count"]
        self.NDCLN = record["dc_line_count"]
        self.MDC = record["control_mode"]
        self.VCONV = record.get("positive_voltage_control_bus") or 0
        self.VCONVN = record.get("negative_voltage_control_bus") or 0
        self.VCMOD = record.get("mode_voltage_kv") or 0.0
        self.source_record: dict[str, Any] = record


class SavMutualCoupling(RawObject):
    """Retain a decoded zero-sequence mutual coupling."""

    __slots__ = ("first_from_bus", "first_to_bus", "first_id", "second_from_bus", "second_to_bus", "second_id", "source_record")
    LOCAL_PROPERTIES: tuple[PsseProperty, ...] = (
        PsseProperty(property_name="first_from_bus", rawx_key="first_from_bus", class_type=int),
        PsseProperty(property_name="first_to_bus", rawx_key="first_to_bus", class_type=int),
        PsseProperty(property_name="first_id", rawx_key="first_id", class_type=str),
        PsseProperty(property_name="second_from_bus", rawx_key="second_from_bus", class_type=int),
        PsseProperty(property_name="second_to_bus", rawx_key="second_to_bus", class_type=int),
        PsseProperty(property_name="second_id", rawx_key="second_id", class_type=str),
        PsseProperty(property_name="source_record", rawx_key="source_record", class_type=dict),
    )

    def __init__(self, record: dict[str, Any]) -> None:
        """Retain the coupling endpoints and their decoded sequence data.

        :param record: Decoded coupling.
        :return: None.
        """
        super().__init__("SAV mutual coupling")
        self.first_from_bus: int = record["first_from_bus"]
        self.first_to_bus: int = record["first_to_bus"]
        self.first_id: str = record["first_id"]
        self.second_from_bus: int = record["second_from_bus"]
        self.second_to_bus: int = record["second_to_bus"]
        self.second_id: str = record["second_id"]
        self.source_record: dict[str, Any] = record


class SavCircuit(PsseCircuit):
    """RAW circuit retaining SAV records without an existing RAW collection."""

    __slots__ = ("mutual_couplings", "extracted_data")
    LOCAL_PROPERTIES: tuple[PsseProperty, ...] = (
        PsseProperty(property_name="mutual_couplings", rawx_key="sav_mutual", class_type=SavMutualCoupling),
    )

    def __init__(self) -> None:
        """Initialize the RAW network and SAV-specific collections.

        :return: None.
        """
        super().__init__()
        self.mutual_couplings: list[SavMutualCoupling] = list()
        self.extracted_data: dict[str, Any] = dict()

    def get_rawx_properties(self) -> list[PsseProperty]:
        """Exclude SAV-only sequence data from the RAWX network schema.

        :return: Standard RAWX network properties.
        """
        return [prop for prop in super().get_rawx_properties() if prop.property_name != "mutual_couplings"]


class SavMultiSectionLine(RawMultiLineSection):
    """RAW multi-section line with the original textual PSS/E identifier."""

    __slots__ = ("source_record",)
    LOCAL_PROPERTIES: tuple[PsseProperty, ...] = (
        PsseProperty(property_name="ID", rawx_key="mslid", class_type=str),
    )

    def __init__(self, record: dict[str, Any]) -> None:
        """Retain the source sections and assign their shared line identity.

        :param record: Decoded multi-section line.
        :return: None.
        """
        super().__init__()
        self.source_record: dict[str, Any] = record
        self.I = record["from_bus"]
        self.J = record["to_bus"]
        self.ID = record["id"]
        self.MET = 1 if record.get("metered_bus") == self.I else 2
        sections: list[dict[str, Any]] = record["sections"]
        buses: list[int] = [item["to_bus"] for item in sections[:-1]]
        if len(buses) <= 9:
            values: list[int] = buses + [0] * (9 - len(buses))
            self.DUM1, self.DUM2, self.DUM3, self.DUM4, self.DUM5 = values[:5]
            self.DUM6, self.DUM7, self.DUM8, self.DUM9 = values[5:]
        else:
            pass

    @property
    def ID(self) -> str:
        """Return the original textual circuit identifier.

        :return: PSS/E multi-section line ID.
        """
        return self._ID

    @ID.setter
    def ID(self, value: str) -> None:
        """Set the textual circuit identifier.

        :param value: PSS/E multi-section line ID.
        :return: None.
        """
        self._ID = value


class SavGenericNetworkElement(RawGneDevice):
    """RAW generic element retaining any SAV fields beyond RAW's fixed limits."""

    __slots__ = ("source_record",)

    def __init__(self, record: dict[str, Any]) -> None:
        """Retain the complete decoded source record.

        :param record: Decoded generic network element.
        :return: None.
        """
        super().__init__()
        self.source_record: dict[str, Any] = record


class SavInductionMachine(RawInductionMachine):
    """RAW induction machine retaining the saved operating point and source fields."""

    __slots__ = ("source_record",)
    LOCAL_PROPERTIES: tuple[PsseProperty, ...] = (
        PsseProperty(property_name="source_record", rawx_key="sav_source_record", class_type=dict,
                     description="Decoded SAV machine and saved operating point"),
    )

    def __init__(self, record: dict[str, Any]) -> None:
        """Preserve source data that has no corresponding RAW machine field.

        :param record: Decoded SAV induction machine.
        :return: None.
        """
        super().__init__()
        self.source_record: dict[str, Any] = record

    def get_rawx_dict(self) -> dict[str, PsseProperty]:
        """Exclude SAV-only operating data from RAWX fields.

        :return: Standard induction-machine RAWX fields.
        """
        return {key: value for key, value in super().get_rawx_dict().items() if key != "sav_source_record"}


class SavThreeWindingTransformer(RawTransformer):
    """RAW three-winding transformer retaining its decoded SAV star representation."""

    __slots__ = ("source_group", "source_legs", "source_star_bus")
    LOCAL_PROPERTIES: tuple[PsseProperty, ...] = (
        PsseProperty(property_name="source_group", rawx_key="sav_source_group", class_type=dict,
                     description="Decoded SAV star and winding records"),
    )

    def __init__(self, source_group: dict[str, Any], source_legs: list[RawTransformer],
                 source_star_bus: RawBus) -> None:
        """Retain the source representation alongside the native RAW fields.

        :param source_group: Decoded three-winding group and all source fields.
        :param source_legs: Three mapped star-leg transformer objects.
        :param source_star_bus: Original decoded star bus.
        :return: None.
        """
        super().__init__()
        self.source_group: dict[str, Any] = source_group
        self.source_legs: list[RawTransformer] = source_legs
        self.source_star_bus: RawBus = source_star_bus

    def get_rawx_dict(self) -> dict[str, PsseProperty]:
        """Exclude the retained SAV star representation from RAWX fields.

        :return: Standard transformer RAWX fields.
        """
        return {key: value for key, value in super().get_rawx_dict().items() if key != "sav_source_group"}


def map_ownership(record: dict[str, Any], item: RawBranch | RawGenerator | RawTransformer | RawVscDCLine) -> None:
    """Assign the decoded ownership shares without changing their order.

    :param record: Decoded source record.
    :param item: RAW object receiving ownership.
    :return: None.
    """
    owners: list[dict[str, Any]] = record.get("ownership") or list()
    if len(owners) > 0 and owners[0].get("owner") is not None:
        item.O1, item.F1 = owners[0]["owner"], owners[0]["fraction"]
    else:
        pass
    if len(owners) > 1 and owners[1].get("owner") is not None:
        item.O2, item.F2 = owners[1]["owner"], owners[1]["fraction"]
    else:
        pass
    if len(owners) > 2 and owners[2].get("owner") is not None:
        item.O3, item.F3 = owners[2]["owner"], owners[2]["fraction"]
    else:
        pass
    if len(owners) > 3 and owners[3].get("owner") is not None:
        item.O4, item.F4 = owners[3]["owner"], owners[3]["fraction"]
    else:
        pass


def source_number(record: dict[str, Any], name: str, default: float | int) -> float | int:
    """Preserve zero values while substituting for an absent decoded field.

    :param record: Decoded source record.
    :param name: Field name.
    :param default: Value when the field is unavailable.
    :return: Decoded numeric value or the default.
    """
    value: float | int | None = record.get(name, None)
    return default if value is None else value


def map_three_winding(data: dict[str, Any], circuit: PsseCircuit, logger: Logger) -> None:
    """Replace verified star legs with native three-winding RAW transformers.

    :param data: Decoded SAV records.
    :param circuit: Circuit containing the initial star-leg representation.
    :param logger: Conversion diagnostics.
    :return: None.
    """
    records: list[dict[str, Any]] = data.get("transformers") or list()
    groups: list[dict[str, Any]] = data.get("three_winding_transformers") or list()
    branch_records: list[dict[str, Any]] = data.get("branches") or list()
    branch_by_index: dict[int, dict[str, Any]] = {branch["record_index"]: branch for branch in branch_records}
    incident: dict[int, set[int]] = dict()
    for branch in branch_records:
        for endpoint in (branch["from_bus"], branch["to_bus"]):
            if endpoint not in incident:
                incident[endpoint] = set()
            else:
                pass
            incident[endpoint].add(branch["record_index"])
    occupied: set[int] = set()
    for category in ("loads", "generators", "fixed_shunts", "switched_shunts", "induction_machines"):
        for item in data.get(category) or list():
            occupied.add(item["bus_number"])
    for item in data.get("substation_nodes") or list():
        if item.get("bus_number") is not None:
            occupied.add(item["bus_number"])
        else:
            pass
    for category, fields in (("facts_devices", ("from_bus", "to_bus", "regulating_bus")),
                             ("two_terminal_dc_lines", ("rectifier_bus", "inverter_bus"))):
        for item in data.get(category) or list():
            for field in fields:
                value: int | None = item.get(field, None)
                if value is not None:
                    occupied.add(value)
                else:
                    pass
    for category in ("vsc_dc_lines", "multi_terminal_dc_networks"):
        for item in data.get(category) or list():
            for converter in item.get("converters") or list():
                if converter.get("bus") is not None:
                    occupied.add(converter["bus"])
                else:
                    pass
    for item in data.get("generic_network_elements") or list():
        for terminal in item.get("terminals") or list():
            if terminal is not None:
                occupied.add(terminal)
            else:
                pass
    legs_by_index: dict[int, RawTransformer] = {record["record_index"]: item
                                               for item, record in zip(circuit.transformers, records)}
    buses_by_number: dict[int, RawBus] = {bus.I: bus for bus in circuit.buses}
    group_legs: set[int] = set()
    stars: set[int] = set()
    converted: list[RawTransformer] = list()
    for group in groups:
        windings: list[dict[str, Any]] = group["windings"]
        pairs: list[dict[str, Any]] = group["derived_pairwise_impedances_pu"]
        star: int = group["star_bus"]
        leg_indices: set[int] = {winding["branch_record_index"] for winding in windings}
        # A star bus may be removed only when no independent source equipment uses it.
        external: bool = bool(incident.get(star, set()).difference(leg_indices)) or star in occupied
        source_star: RawBus | None = buses_by_number.get(star, None)
        source_legs: list[RawTransformer] = [legs_by_index[item["transformer_record_index"]] for item in windings
                                             if item["transformer_record_index"] in legs_by_index]
        if (len(windings) != 3 or len(source_legs) != 3 or source_star is None or len(pairs) != 3
                or group["status"] is None or external
                or any(pair["r_pu"] is None or pair["x_pu"] is None for pair in pairs)):
            logger.add_warning("Three-winding grouping is incomplete; retaining star legs", device=group.get("name") or "")
        else:
            transformer: SavThreeWindingTransformer = SavThreeWindingTransformer(group, source_legs, source_star)
            transformer.version = 35
            transformer.windings = 3
            transformer.I, transformer.J, transformer.K = (windings[0]["bus"], windings[1]["bus"], windings[2]["bus"])
            transformer.CKT = group["id"]
            transformer.NAME = group.get("name") or ""
            transformer.STAT = group["status"]
            transformer.CW = 1
            transformer.CZ = 1
            transformer.CM = 1
            transformer.R1_2, transformer.X1_2 = pairs[0]["r_pu"], pairs[0]["x_pu"]
            transformer.R2_3, transformer.X2_3 = pairs[1]["r_pu"], pairs[1]["x_pu"]
            transformer.R3_1, transformer.X3_1 = pairs[2]["r_pu"], pairs[2]["x_pu"]
            transformer.SBASE1_2 = circuit.SBASE
            transformer.SBASE2_3 = circuit.SBASE
            transformer.SBASE3_1 = circuit.SBASE
            transformer.VMSTAR = source_number(group, "star_voltage_pu", 1.0)
            transformer.ANSTAR = source_number(group, "star_angle_deg", 0.0)
            transformer.MAG1 = source_number(windings[0], "winding_shunt_g_pu", 0.0)
            transformer.MAG2 = source_number(windings[0], "winding_shunt_b_pu", 0.0)
            transformer.VECGRP = group.get("vector_group") or ""
            if group.get("nonmetered_bus") in (transformer.I, transformer.J, transformer.K):
                transformer.NMETR = (transformer.I, transformer.J, transformer.K).index(group["nonmetered_bus"]) + 1
            else:
                pass
            map_ownership(group, transformer)
            for index, winding in enumerate(windings, start=1):
                control_mode: int = winding.get("control_mode") or 0
                # The source retains signed control modes, including disabled controls.
                transformer.set_winding_record(
                    winding_index=index, windv=source_number(winding, "winding_tap_pu", 1.0),
                    nomv=source_number(winding, "winding_nominal_kv", 0.0), ang=source_number(winding, "phase_shift_degrees", 0.0),
                    cod=control_mode, cont=winding.get("controlled_bus") or 0,
                    node=winding.get("stored_control_node") or 0,
                    rma=source_number(winding, "tap_or_angle_max", 1.1), rmi=source_number(winding, "tap_or_angle_min", 0.9),
                    vma=source_number(winding, "controlled_max", 1.1), vmi=source_number(winding, "controlled_min", 0.9),
                    ntp=int(source_number(winding, "tap_positions", 33)), tab=winding.get("stored_correction_table_index") or 0,
                    cr=winding.get("load_drop_compensation_r_pu") or 0.0,
                    cx=winding.get("load_drop_compensation_x_pu") or 0.0, cnxa=0.0)
                branch: dict[str, Any] | None = branch_by_index.get(winding["branch_record_index"], None)
                if branch is not None:
                    for number, value in zip(branch.get("rating_numbers") or list(), branch.get("ratings_mva") or list()):
                        if 1 <= number <= 12:
                            transformer.set_numbered_winding_rating(index, number, value)
                        else:
                            pass
                else:
                    pass
            group_legs.update(winding["transformer_record_index"] for winding in windings)
            stars.add(star)
            converted.append(transformer)
    # The existing list follows the extractor's transformer-record order.
    if converted:
        circuit.transformers = [item for item, record in zip(circuit.transformers, records)
                                if record["record_index"] not in group_legs]
        circuit.transformers.extend(converted)
        circuit.buses = [bus for bus in circuit.buses if bus.I not in stars]
        logger.add_warning("Three-winding impedances are derived from SAV star equivalents on system base",
                           value=len(converted))
    else:
        pass


def map_facts_and_machines(data: dict[str, Any], circuit: PsseCircuit, logger: Logger) -> None:
    """Map recovered FACTS and induction-machine records to RAW.

    :param data: Decoded SAV records.
    :param circuit: Destination RAW circuit.
    :param logger: Conversion diagnostics.
    :return: None.
    """
    shunt_facts: int = 0
    for record in data.get("facts_devices") or list():
        facts: RawFACTS = RawFACTS()
        facts.NAME = record["name"]
        facts.I = record["from_bus"]
        facts.J = record.get("to_bus") or 0
        facts.MODE = record.get("mode") or 0
        facts.PDES = record.get("desired_p_mw") or 0.0
        facts.QDES = record.get("desired_q_mvar") or 0.0
        facts.VSET = record.get("voltage_setpoint_pu") or 1.0
        facts.VTMX = record.get("voltage_max_pu") or 1.1
        facts.VTMN = record.get("voltage_min_pu") or 0.9
        facts.SHMX = record.get("shunt_limit_mva") or 0.0
        facts.TRMX = record.get("transfer_limit_mw") or 0.0
        facts.VSMX = record.get("max_series_voltage_pu") or 0.0
        facts.IMX = record.get("max_series_current_mva") or 0
        facts.LINX = record.get("series_reactance_pu") or 0.0
        facts.RMPCT = record.get("participation_percent") or 0.0
        facts.OWNER = record.get("owner") or 0
        facts.FCREG = record.get("regulating_bus") or 0
        facts.NREG = record.get("stored_regulating_node") or 0
        facts.MNAME = record.get("master_name") or ""
        circuit.facts.append(facts)
        if facts.J == 0:
            shunt_facts += 1
        else:
            pass
    if shunt_facts:
        logger.add_warning("RAW converter does not currently convert shunt-only FACTS devices", value=shunt_facts)
    else:
        pass
    for record in data.get("induction_machines") or list():
        machine: SavInductionMachine = SavInductionMachine(record)
        machine.I = record["bus_number"]
        machine.ID = record["id"]
        machine.STAT = record["status"]
        machine.SCODE = record["standard_code"]
        machine.DCODE = record["design_code"]
        machine.AREA = record.get("area") or 0
        machine.ZONE = record.get("zone") or 0
        machine.OWNER = record.get("owner") or 0
        machine.TCODE = record["torque_code"]
        machine.BCODE = record["base_power_code"]
        machine.MBASE = record["base_power"]
        machine.RATEKV = record["rated_kv"]
        machine.PCODE = record["power_setpoint_code"]
        machine.PSET = record["power_setpoint"]
        machine.H = record["stored_inertia"]
        machine.A = record["torque_a"]
        machine.B = record["torque_b"]
        machine.D = record["torque_d"]
        machine.E = record["torque_e"]
        machine.RA = record["stator_resistance"]
        machine.XA = record["stator_reactance"]
        machine.XM = record["magnetizing_reactance"]
        machine.R1 = record["rotor_1_resistance"]
        machine.X1 = record["rotor_1_reactance"]
        machine.R2 = record["rotor_2_resistance"]
        machine.X2 = record["rotor_2_reactance"]
        machine.X3 = record["rotor_3_reactance"]
        machine.E1 = record["saturation_e1"]
        machine.SE1 = record["saturation_se1"]
        machine.E2 = record["saturation_e2"]
        machine.SE2 = record["saturation_se2"]
        machine.IA1 = record["current_ia1"]
        machine.IA2 = record["current_ia2"]
        machine.XAMULT = record["reactance_multiplier"]
        circuit.induction_machines.append(machine)


def map_dc_lines(data: dict[str, Any], circuit: PsseCircuit, logger: Logger) -> None:
    """Map two-terminal LCC and VSC DC lines to their RAW structures.

    :param data: Decoded SAV records.
    :param circuit: Destination RAW circuit.
    :param logger: Conversion diagnostics.
    :return: None.
    """
    for record in data.get("two_terminal_dc_lines") or list():
        line: RawTwoTerminalDCLine = RawTwoTerminalDCLine()
        line.NAME = record["name"]
        line.MDC = record["stored_mode"]
        line.RDC = record["line_resistance_ohm"]
        line.SETVL = record["setpoint"]
        line.VSCHD = record["scheduled_voltage_kv"]
        line.VCMOD = record["mode_voltage_kv"]
        line.RCOMP = record["compensating_resistance_ohm"]
        line.DELTI = record.get("current_margin") or 0.0
        line.METER = "R" if record.get("metered_end") == "rectifier" else "I"
        line.DCVMIN = record.get("minimum_compounded_voltage_kv") or 0.0
        line.CCCITMX = record.get("ccc_iteration_limit") or 20
        line.CCCACC = record.get("ccc_acceleration_factor") or 1.0
        line.IPR = record["rectifier_bus"]
        line.NBR = record["rectifier_bridges"]
        line.ANMXR = record.get("rectifier_max_angle_degrees") or 0.0
        line.ANMNR = record.get("rectifier_min_angle_degrees") or 0.0
        line.RCR = record.get("rectifier_commutating_resistance_ohm") or 0.0
        line.XCR = record.get("rectifier_commutating_reactance_ohm") or 0.0
        line.EBASR = record.get("rectifier_base_voltage_kv") or 0.0
        line.TRR = record.get("rectifier_transformer_ratio") or 0.0
        line.TAPR = record.get("rectifier_tap_pu") or 0.0
        line.TMXR = record.get("rectifier_max_tap_pu") or 0.0
        line.TMNR = record.get("rectifier_min_tap_pu") or 0.0
        line.STPR = record.get("rectifier_tap_step_pu") or 0.0
        line.ICR = record.get("rectifier_commutating_bus") or 0
        line.NDR = record.get("rectifier_commutating_node") or 0
        line.IFR = record.get("rectifier_transformer_from_bus") or 0
        line.ITR = record.get("rectifier_transformer_to_bus") or 0
        line.IDR = record.get("rectifier_transformer_id") or "1"
        line.XCAPR = record.get("rectifier_capacitor_reactance_ohm") or 0.0
        line.IPI = record["inverter_bus"]
        line.NBI = record["inverter_bridges"]
        line.ANMXI = record.get("inverter_max_angle_degrees") or 0.0
        line.ANMNI = record.get("inverter_min_angle_degrees") or 0.0
        line.RCI = record.get("inverter_commutating_resistance_ohm") or 0.0
        line.XCI = record.get("inverter_commutating_reactance_ohm") or 0.0
        line.EBASI = record.get("inverter_base_voltage_kv") or 0.0
        line.TRI = record.get("inverter_transformer_ratio") or 0.0
        line.TAPI = record.get("inverter_tap_pu") or 0.0
        line.TMXI = record.get("inverter_max_tap_pu") or 0.0
        line.TMNI = record.get("inverter_min_tap_pu") or 0.0
        line.STPI = record.get("inverter_tap_step_pu") or 0.0
        line.ICI = record.get("inverter_commutating_bus") or 0
        line.NDI = record.get("inverter_commutating_node") or 0
        line.IFI = record.get("inverter_transformer_from_bus") or 0
        line.ITI = record.get("inverter_transformer_to_bus") or 0
        line.IDI = record.get("inverter_transformer_id") or "1"
        line.XCAPI = record.get("inverter_capacitor_reactance_ohm") or 0.0
        circuit.two_terminal_dc_lines.append(line)
    for record in data.get("vsc_dc_lines") or list():
        converters: list[dict[str, Any]] = record["converters"]
        if len(converters) != 2:
            logger.add_warning("VSC DC line has an unsupported converter count", device=record["name"], value=len(converters))
        else:
            vsc: RawVscDCLine = RawVscDCLine()
            vsc.NAME = record["name"]
            vsc.MDC = record["stored_mode"]
            vsc.RDC = record["line_resistance_ohm"]
            map_ownership(record, vsc)
            first: dict[str, Any] = converters[0]
            second: dict[str, Any] = converters[1]
            vsc.IBUS1 = first["bus"]
            vsc.TYPE1 = first["stored_type"]
            vsc.MODE1 = first["stored_mode"]
            vsc.DCSET1 = first["dc_setpoint"]
            vsc.ACSET1 = first["ac_setpoint"]
            vsc.ALOSS1 = first["loss_constant_kw"]
            vsc.BLOSS1 = first["loss_linear"]
            vsc.MINLOSS1 = first["min_loss_kw"]
            vsc.SMAX1 = first["max_mva"]
            vsc.IMAX1 = first["max_current_a"]
            vsc.PWF1 = first["power_factor"]
            vsc.MAXQ1 = first["max_q_pu"] * circuit.SBASE
            vsc.MINQ1 = first["min_q_pu"] * circuit.SBASE
            vsc.VSREG1 = first.get("regulating_bus") or 0
            vsc.NREG1 = first.get("stored_regulating_node") or 0
            vsc.RMPCT1 = first["participation_percent"]
            vsc.IBUS2 = second["bus"]
            vsc.TYPE2 = second["stored_type"]
            vsc.MODE2 = second["stored_mode"]
            vsc.DCSET2 = second["dc_setpoint"]
            vsc.ACSET2 = second["ac_setpoint"]
            vsc.ALOSS2 = second["loss_constant_kw"]
            vsc.BLOSS2 = second["loss_linear"]
            vsc.MINLOSS2 = second["min_loss_kw"]
            vsc.SMAX2 = second["max_mva"]
            vsc.IMAX2 = second["max_current_a"]
            vsc.PWF2 = second["power_factor"]
            vsc.MAXQ2 = second["max_q_pu"] * circuit.SBASE
            vsc.MINQ2 = second["min_q_pu"] * circuit.SBASE
            vsc.VSREG2 = second.get("regulating_bus") or 0
            vsc.NREG2 = second.get("stored_regulating_node") or 0
            vsc.RMPCT2 = second["participation_percent"]
            circuit.vsc_dc_lines.append(vsc)
def map_substations(data: dict[str, Any], circuit: PsseCircuit, logger: Logger) -> None:
    """Map validated substation nodes, switches and equipment terminal links.

    :param data: Decoded SAV records.
    :param circuit: Destination RAW circuit.
    :param logger: Conversion diagnostics.
    :return: None.
    """
    for record in data.get("substations") or list():
        substation: RawSubstation = RawSubstation()
        substation.IS = record["number"]
        substation.NAME = record["name"]
        substation.LATI = record["latitude"]
        substation.LONG = record["longitude"]
        substation.SGR = record["grounding_resistance_ohm"]
        circuit.substations.append(substation)
    missing_nodes: int = 0
    for record in data.get("substation_nodes") or list():
        if record.get("bus_number") is None:
            missing_nodes += 1
        else:
            node: RawNode = RawNode()
            node.ISUB = record["substation"]
            node.NI = record["number"]
            node.NAME = record["name"]
            node.I = record["bus_number"]
            node.STATUS = record["status"]
            node.VM = record.get("section_voltage_pu") or 0.0
            node.VA = record.get("section_angle_deg") or 0.0
            circuit.nodes.append(node)
    if missing_nodes:
        logger.add_warning("Substation nodes lack resolved bus numbers", value=missing_nodes)
    else:
        pass
    for record in data.get("substation_switches") or list():
        switch: RawSubstationSwitchingDeviceV35 = RawSubstationSwitchingDeviceV35()
        switch.ISUB = record["substation"]
        switch.NI = record["from_node"]
        switch.NJ = record["to_node"]
        switch.CKT = record["id"]
        switch.NAME = record["name"]
        switch.TYPE = record["switching_type"]
        switch.STATUS = record["status"]
        switch.NSTAT = record["normal_status"]
        switch.X = record["reactance_pu"]
        ratings: list[float] = record.get("ratings_mva") or list()
        if len(ratings) >= 3:
            switch.RATE1, switch.RATE2, switch.RATE3 = ratings[:3]
        else:
            pass
        circuit.substation_switching_devices.append(switch)
    # Map a source branch index to either a normal line, 2W transformer, or grouped 3W transformer.
    transformer_branches: set[int] = {record["branch_record_index"] for record in data.get("transformers") or list()}
    grouped: dict[int, dict[str, Any]] = dict()
    native_three: set[tuple[int, int, int, str]] = {(item.I, item.J, item.K, item.CKT)
                                                  for item in circuit.transformers if item.K != 0}
    for group in data.get("three_winding_transformers") or list():
        windings: list[dict[str, Any]] = group["windings"]
        if len(windings) == 3 and (windings[0]["bus"], windings[1]["bus"], windings[2]["bus"], group["id"]) in native_three:
            for winding in windings:
                grouped[winding["branch_record_index"]] = group
        else:
            pass
    types: dict[str, str] = dict(load="L", generator="M", fixed_shunt="F", switched_shunt="S",
                                 two_terminal_dc="D", vsc_dc="V", induction_machine="I", facts="A",
                                 multi_terminal_dc="N")
    unresolved: int = 0
    for record in data.get("substation_terminals") or list():
        category: str | None = record.get("equipment_category", None)
        terminal_type: str | None = types.get(category, None)
        identifier: str = record.get("equipment_id") or record.get("equipment_name") or ""
        bus: int | None = record.get("bus_number", None)
        other: int = 0
        third: int = 0
        if category in ("branch_from", "branch_to"):
            branch_index: int = record["stored_equipment_index"]
            group = grouped.get(branch_index, None)
            if group is not None:
                winding_buses: list[int] = [item["bus"] for item in group["windings"]]
                others: list[int] = [value for value in winding_buses if value != bus]
                if len(others) == 2:
                    terminal_type = "3"
                    other, third = others
                    identifier = group["id"]
                else:
                    terminal_type = None
            else:
                terminal_type = "2" if branch_index in transformer_branches else "B"
                from_bus: int | None = record.get("equipment_from_bus", None)
                to_bus: int | None = record.get("equipment_to_bus", None)
                if bus == from_bus and to_bus is not None:
                    other = to_bus
                elif bus == to_bus and from_bus is not None:
                    other = from_bus
                else:
                    terminal_type = None
        else:
            pass
        if terminal_type is None or bus is None or not identifier:
            unresolved += 1
        else:
            terminal: RawEquipmentTerminal = RawEquipmentTerminal()
            terminal.ISUB = record["substation"]
            terminal.NI = record["node"]
            terminal.TYPE = terminal_type
            terminal.EQID = identifier
            terminal.IBUS = bus
            terminal.JBUS = other
            terminal.KBUS = third
            circuit.equipment_terminals.append(terminal)
    if unresolved:
        logger.add_warning("SAV substation equipment terminals could not be mapped", value=unresolved)
    else:
        pass
    if circuit.nodes:
        logger.add_warning("Node-breaker terminal mapping is experimental; verify topology against PSS/E")
    else:
        pass


def map_correction_tables(data: dict[str, Any], circuit: PsseCircuit) -> None:
    """Retain decoded transformer impedance correction points as RAW objects.

    :param data: Decoded SAV records.
    :param circuit: Destination RAW circuit.
    :return: None.
    """
    for record in data.get("impedance_correction_tables") or list():
        table: RawImpedanceCorrectionTable = RawImpedanceCorrectionTable()
        table.I = record["stored_index"]
        table.T = [point["tap_or_angle"] for point in record["points"]]
        table.F_re = [point["real"] for point in record["points"]]
        table.F_im = [point["imaginary"] for point in record["points"]]
        circuit.indiction_tables.append(table)


def map_remaining_records(data: dict[str, Any], circuit: SavCircuit, logger: Logger) -> None:
    """Retain multi-terminal DC, multi-section lines, couplings and generic devices.

    :param data: Decoded SAV records.
    :param circuit: Destination RAW circuit and SAV-specific collections.
    :param logger: Conversion diagnostics.
    :return: None.
    """
    for record in data.get("multi_terminal_dc_networks") or list():
        circuit.multi_terminal_dc_networks.append(SavMultiTerminalDc(record))
        for source in record["converters"]:
            converter: RawMultiTerminalDCConverter = RawMultiTerminalDCConverter()
            converter.NAME = record["name"]
            converter.IB = source["bus"]
            converter.N = source["bridges"]
            converter.ANGMX = source["max_angle_degrees"]
            converter.ANGMN = source["min_angle_degrees"]
            converter.RC = source["commutating_resistance_ohm"]
            converter.XC = source["commutating_reactance_ohm"]
            converter.EBAS = source["base_voltage_kv"]
            converter.TR = source["transformer_ratio"]
            converter.TAP = source["tap_pu"]
            converter.TPMX = source["max_tap_pu"]
            converter.TPMN = source["min_tap_pu"]
            converter.TSTP = source["tap_step_pu"]
            converter.SETVL = source["setpoint"]
            converter.DCPF = source["participation_factor"]
            converter.MARG = source["margin"]
            converter.CNVCOD = source["stored_control_code"]
            converter.saved_p_mw = source["active_power_mw"]
            converter.saved_q_mvar = source["reactive_power_mvar"]
            converter.saved_dc_bus_index = source.get("stored_dc_bus_index", None)
            node: dict[str, Any] | None = source.get("candidate_substation_node", None)
            converter.saved_ac_node = node["number"] if node is not None else None
            circuit.multi_terminal_dc_converters.append(converter)
        for source in record.get("dc_buses") or list():
            dc_bus: RawMultiTerminalDCBus = RawMultiTerminalDCBus()
            dc_bus.NAME = record["name"]
            dc_bus.IDC = source["record_index"]
            dc_bus.IB = source.get("converter_bus") or 0
            dc_bus.AREA = source.get("area") or 1
            dc_bus.ZONE = source.get("zone") or 1
            dc_bus.OWNER = source.get("owner") or 1
            dc_bus.DCNAME = source["name"]
            dc_bus.RGRND = source["grounding_resistance"]
            dc_bus.saved_voltage_kv = source.get("candidate_voltage_kv", None)
            circuit.multi_terminal_dc_buses.append(dc_bus)
        for source in record.get("dc_lines") or list():
            link: RawMultiTerminalDCLink = RawMultiTerminalDCLink()
            link.NAME = record["name"]
            link.IDC = source["from_dc_bus_index"]
            link.JDC = source["to_dc_bus_index"]
            link.CKT = source["circuit_id"]
            link.MET = 1 if source["metered_dc_bus_index"] == link.IDC else 2
            link.RDC = source["resistance_ohm"]
            link.LDC = source["inductance_mh"]
            circuit.multi_terminal_dc_links.append(link)
    for record in data.get("mutual_couplings") or list():
        circuit.mutual_couplings.append(SavMutualCoupling(record))
    for record in data.get("multisection_lines") or list():
        line: SavMultiSectionLine = SavMultiSectionLine(record)
        circuit.multi_line_sections.append(line)
        if len(record["sections"]) > 10:
            logger.add_warning("Multi-section line exceeds the nine RAW dummy-bus fields", device=record["id"])
        else:
            pass
    for record in data.get("generic_network_elements") or list():
        terminals: list[int] = [value for value in record["terminals"] if value is not None]
        reals: list[float] = record["real_parameters"]
        integers: list[int] = record["stored_integer_parameters"]
        chars: list[str] = record["character_parameters"]
        element: SavGenericNetworkElement = SavGenericNetworkElement(record)
        element.NAME = record["name"]
        element.MODEL = record["model"]
        element.STATUS = record["status"]
        element.OWNER = record.get("owner") or 0
        element.NTERM = len(terminals)
        if len(terminals) > 0:
            element.BUS1 = terminals[0]
        else:
            pass
        if len(terminals) > 1:
            element.BUS2 = terminals[1]
        else:
            pass
        element.NREAL = len(reals)
        element.NINTG = len(integers)
        element.NCHAR = len(chars)
        element.NMETR = record.get("nonmetered_bus") or 0
        for index, value in enumerate(reals[:10], start=1):
            element.set_real_value(index, value)
        for index, value in enumerate(integers[:10], start=1):
            element.set_intg_value(index, value)
        for index, value in enumerate(chars[:10], start=1):
            element.set_char_value(index, value)
        circuit.gne.append(element)
        if len(terminals) > 2 or len(reals) > 10 or len(integers) > 10 or len(chars) > 10:
            logger.add_warning("Generic network element exceeds available RAW fields; source retained", device=record["name"])
        else:
            pass
    # These RAW/source records are inspectable, but the existing native converter ignores them.
    if circuit.mutual_couplings:
        logger.add_warning("RAW converter does not currently convert mutual coupling records",
                           value=len(circuit.mutual_couplings))
    else:
        pass
    if circuit.gne:
        logger.add_warning("RAW converter does not currently convert generic network elements", value=len(circuit.gne))
    else:
        pass
    if circuit.multi_line_sections:
        logger.add_info("Multi-section line metadata retained; electrical sections are converted individually",
                        value=len(circuit.multi_line_sections))
    else:
        pass
    if circuit.indiction_tables:
        logger.add_warning("RAW converter does not currently apply impedance correction tables",
                           value=len(circuit.indiction_tables))
    else:
        pass



def sav_to_veragrid(circuit: PsseCircuit, logger: Logger) -> MultiCircuit:
    """Convert the RAW network and add SAV induction machines at their saved operating points.

    :param circuit: Inspected circuit containing decoded SAV source records.
    :param logger: Receives conversion diagnostics.
    :return: VeraGrid circuit.
    """
    grid: MultiCircuit = psse_to_veragrid(circuit, logger)
    buses: dict[str, Bus] = {bus.code: bus for bus in grid.buses}
    terminals: dict[tuple[int, str], int] = dict()
    for terminal in circuit.equipment_terminals:
        if terminal.TYPE == "I" and terminal.NI > 0:
            terminals[(terminal.IBUS, terminal.EQID.strip())] = terminal.NI
        else:
            pass
    # Node-breaker circuits replace electrical buses with numbered node buses.
    representative: dict[int, Bus] = dict()
    for bus in grid.buses:
        pieces: list[str] = bus.code.split(":", 1)
        if len(pieces) == 2 and pieces[0].isdecimal():
            number: int = int(pieces[0])
            if number not in representative:
                representative[number] = bus
            else:
                pass
        else:
            pass
    imported: int = 0
    for machine in circuit.induction_machines:
        if isinstance(machine, SavInductionMachine):
            record: dict[str, Any] = machine.source_record
            active_pu: float | None = record.get("stored_active_power_pu", None)
            reactive_pu: float | None = record.get("stored_reactive_power_pu", None)
            node: int | None = terminals.get((machine.I, str(machine.ID).strip()), None)
            bus: Bus | None = buses.get(f"{machine.I}:{node}", None) if node is not None else buses.get(str(machine.I), None)
            if bus is None and node is None:
                bus = representative.get(machine.I, None)
                if bus is not None:
                    logger.add_warning("Induction machine terminal not resolved; using representative bus",
                                       device=machine.ID, value=machine.I)
                else:
                    pass
            else:
                pass
            if bus is None:
                logger.add_error("Induction machine bus or node is missing", device=machine.ID, value=machine.I)
            elif (active_pu is None or reactive_pu is None or not math.isfinite(active_pu)
                  or not math.isfinite(reactive_pu)):
                logger.add_warning("Induction machine saved operating point is unavailable; machine not converted",
                                   device=machine.ID, value=machine.I)
            elif (not all(math.isfinite(value) for value in (machine.MBASE, machine.RA, machine.XA,
                                                              machine.XM, machine.R1, machine.X1))
                  or machine.MBASE <= 0 or machine.XM <= 0 or machine.R1 <= 0):
                logger.add_warning("Induction machine parameters cannot be used by the asynchronous model; machine not converted",
                                   device=machine.ID, value=machine.I)
            else:
                # SAV stores demand as positive; VeraGrid uses positive injections.
                gen: Generator = Generator(name=f"Induction {machine.I}_{machine.ID}",
                                           code=f"{machine.I}_{machine.ID}",
                                           P=-active_pu * circuit.SBASE, Q=-reactive_pu * circuit.SBASE,
                                           control_mode=GeneratorControlMode.Q,
                                           Snom=machine.MBASE, Sbase=machine.MBASE,
                                           active=bool(machine.STAT), enabled_dispatch=False,
                                           Rs=machine.RA, Xs=machine.XA, Xm=machine.XM,
                                           Rr=machine.R1, Xr=machine.X1, tpe=GeneratorType.Asynchronous)
                grid.add_generator(bus=bus, api_obj=gen)
                imported += 1
                if machine.BCODE == 1:
                    logger.add_warning("Induction machine mechanical base used as apparent-power base",
                                       device=machine.ID, value=machine.I)
                else:
                    pass
                if (machine.R2 < 999.0 or machine.X3 != 0.0 or machine.SE1 != 0.0 or machine.SE2 != 0.0
                        or machine.XAMULT != 1.0):
                    logger.add_warning("Induction machine reduced to unsaturated single-cage model",
                                       device=machine.ID, value=machine.I)
                else:
                    pass
        else:
            logger.add_warning("Induction machine has no SAV operating point; machine not converted",
                               device=machine.ID, value=machine.I)
    if imported:
        logger.add_info("Induction machines imported as asynchronous generators using saved terminal power", value=imported)
    else:
        pass
    _apply_sav_sequence_data(circuit, grid, logger)
    return grid


def _apply_sav_sequence_data(circuit: PsseCircuit, grid: MultiCircuit, logger: Logger) -> None:
    """Apply decoded SAV sequence impedances to converted generators and branches.

    :param circuit: Source SAV circuit with ``extracted_data``.
    :param grid: Converted VeraGrid circuit.
    :param logger: Diagnostic logger.
    :return: None.
    """
    if not isinstance(circuit, SavCircuit) or not circuit.extracted_data:
        return
    else:
        pass
    data: dict[str, Any] = circuit.extracted_data
    sbase: float = float(grid.Sbase) if grid.Sbase > 0 else 100.0
    gen_records: dict[str, dict[str, Any]] = dict()
    for rec in data.get("generators") or list():
        key: str = f"{rec['bus_number']}_{str(rec['id']).strip()}"
        gen_records[key] = rec
    seq_gens: int = 0
    for gen in grid.generators:
        rec_g: dict[str, Any] | None = gen_records.get(str(gen.code), None)
        if rec_g is not None and "sequence_positive_resistance_pu" in rec_g:
            mbase: float = float(rec_g.get("machine_base_mva") or sbase)
            scale: float = sbase / mbase if mbase > 0 else 1.0
            gen.R1 = float(rec_g["sequence_positive_resistance_pu"]) * scale
            x1: float = float(rec_g.get("sequence_subtransient_reactance_pu") or rec_g.get("source_x") or 0.0)
            gen.X1 = x1 * scale
            z2: list[float] | None = rec_g.get("sequence_negative_impedance_pu", None)
            if isinstance(z2, list) and len(z2) == 2:
                gen.R2 = float(z2[0]) * scale
                gen.X2 = float(z2[1]) * scale
            else:
                pass
            z0: list[float] | None = rec_g.get("sequence_zero_impedance_pu", None)
            if isinstance(z0, list) and len(z0) == 2:
                gen.R0 = float(z0[0]) * scale
                gen.X0 = float(z0[1]) * scale
            else:
                pass
            seq_gens += 1
        else:
            pass
    branch_records: dict[tuple[int, int, str], dict[str, Any]] = dict()
    for rec_b in data.get("branches") or list():
        fb: int = int(rec_b["from_bus"])
        tb: int = int(rec_b["to_bus"])
        ckt: str = str(rec_b["id"]).strip()
        branch_records[(fb, tb, ckt)] = rec_b
        branch_records[(tb, fb, ckt)] = rec_b
    seq_lines: int = 0
    for line in grid.lines:
        if line.bus_from is not None and line.bus_to is not None:
            parts: list[str] = str(line.code).split("_")
            if len(parts) >= 3 and parts[0].isdigit() and parts[1].isdigit():
                lkey: tuple[int, int, str] = (int(parts[0]), int(parts[1]), parts[2].strip())
                rec_l: dict[str, Any] | None = branch_records.get(lkey, None)
                if rec_l is not None and "zero_sequence_charging_pu" in rec_l:
                    line.B0 = float(rec_l["zero_sequence_charging_pu"])
                    z0_br: list[float] | None = rec_l.get("zero_sequence_impedance_pu", None)
                    if isinstance(z0_br, list) and len(z0_br) == 2:
                        line.R0 = float(z0_br[0])
                        line.X0 = float(z0_br[1])
                    else:
                        pass
                    seq_lines += 1
                else:
                    pass
            else:
                pass
        else:
            pass
    if seq_gens or seq_lines:
        logger.add_info("Applied SAV sequence data", value=f"generators={seq_gens}, lines={seq_lines}")
    else:
        pass

