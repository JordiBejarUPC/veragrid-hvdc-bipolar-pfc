"""End-to-end checks for the experimental PFD to DGS extraction."""

from pathlib import Path
from collections import Counter
import math
import struct

from trunk.power_factory_api.extract_pfd_objects import Field, Schema, decode_pfd_text, pfd_to_dgs_circuit, read_arrangement_data, read_dip_logic, read_discrete_scale, read_dpl, read_dsl_tail, read_electrical_matrix_data, read_electrical_type_data, read_event_folder, read_external_reference_table, read_fixed_references, read_format_selection, read_generator_references, read_graphic_layer, read_level_visibility, read_monitor_data, read_objects, read_characteristic_matrix, read_outage_data, read_plot_data, read_plot_presentation, read_python_command, read_recloser_data, read_relay_references, read_relay_type, read_result_data, read_protection_data, read_scheme_data, read_selection_data, read_source_root, read_subset_data, read_title_settings, read_visual_text_format, read_window_path, validate_empty_extension
from VeraGridEngine.Devices.multi_circuit import MultiCircuit
from VeraGridEngine.IO.dgs.dgs_circuit import DgsCircuit
from VeraGridEngine.IO.dgs.dgs_to_veragrid import dgs_to_circuit
from VeraGridEngine.IO.dgs.dgs_objects import BlkFrom, ElmBoundary, ElmComp, ElmDsl, ElmNec, ElmOwner, ElmRelay, IntForm, IntGrflayer, IntMat, IntMon, RelFmeas, RelFrq, RelIoc, RelLogic, RelLslogic, RelMeasure, RelTimer, RelToc, RelUlim, SetGrfpage, SetVitxt, TypChatoc, TypFmeas, TypFrq, TypIoc, TypLogic, TypMeasure, TypRelay, TypTimer, TypToc, TypUlim
from VeraGridEngine.IO.dgs.dgs_objects import IntEvt, IntSdel, IntScheme, IntSstage, IntWdt, RelDismho, RelDispoly, RelFdetect, RelLogdip, SetFormat, SetLevelvis, TypDismho, TypDispoly, TypFdetect, TypLogdip
from VeraGridEngine.IO.dgs.dgs_objects import ChaMat, ComDpl, IntFormsel, PltAxis, RelDir, RelDisdir, RelZpol, SetTitm, TriDisc, TypDir, TypDisdir, TypZpol, VisTitle
from VeraGridEngine.IO.dgs.dgs_objects import RelChar, RelCtadapt, RelDisbl, RelDisloadenc, TypChar, TypCtadapt, TypDisbl, TypDisloadenc
from VeraGridEngine.IO.dgs.dgs_objects import IntMonsel, SetSelect, SetFilt, RelRecl, TypRecl
from VeraGridEngine.IO.dgs.dgs_objects import RelBiasidiff, TypBiasidiff, RelFdetsie, TypFdetsie
from VeraGridEngine.IO.dgs.dgs_objects import ComOutage, ElmSamp, ElmRes
from VeraGridEngine.IO.dgs.dgs_objects import SetVilytaxis, SetVilytplot, SetVilytvalue
from VeraGridEngine.IO.dgs.dgs_objects import VisPlot, VisXyplot
from VeraGridEngine.IO.dgs.dgs_objects import IntRunarrange
from VeraGridEngine.IO.dgs.dgs_objects import RelDispspoly, TypDispspoly, RelFdetabb, TypFdetabb, RelSeldir, TypSeldir
from VeraGridEngine.IO.dgs.dgs_objects import ChaPol, TypVtsec, TypBar
from VeraGridEngine.IO.dgs.dgs_objects import PltDataseries, PltLinebarplot, PltLegend, PltTitle
from VeraGridEngine.IO.dgs.dgs_objects import IntSubset, DgsSubsetFieldKind, DgsSubsetRow
from VeraGridEngine.IO.dgs.dgs_objects import ComPython, ElmLne, ElmTr2, IntThrating
from VeraGridEngine.IO.dgs.dgs_events import DgsEventDeclaration, DgsEventKind, DgsEventOrigin
from VeraGridEngine.IO.file_open import FileOpen
from VeraGridEngine.Simulations.PowerFlow.power_flow_driver import PowerFlowDriver
from VeraGridEngine.Simulations.PowerFlow.power_flow_options import PowerFlowOptions


def test_generator_reference_vectors() -> None:
    """Decode variable generator vectors and reject a truncated record.

    :return: None.
    """
    schema: Schema = Schema("ElmSym", [Field("cap_P", 300, 0, 0), Field("desc", 302, 0, 8),
                                       Field("dataExtBlob", 303, 0, 16), Field("root_id", 400, 0, 24),
                                       Field("fold_id", 400, 0, 32), Field("typ_id", 400, 0, 40),
                                       Field("pQlimType", 400, 0, 48), Field("pCharYrMW", 401, 0, 56),
                                       Field("pCharYrWS", 401, 0, 64), Field("charact", 500, 0, 72)])
    payload: bytes = (struct.pack("<IdI", 1, 5.0, 3) + b"abc" + struct.pack("<IQQQI", 0, 10, 20, 30, 0)
                      + struct.pack("<IQ", 1, 42))
    assert read_generator_references(payload, 0, len(payload), schema) == {"typ_id": "20", "pQlimType": "30"}
    assert read_generator_references(payload, 0, len(payload) - 1, schema) is None


def test_gb_reduced_model_generators() -> None:
    """Verify generator links in the GB model's empty-vector encoding.

    :return: None.
    """
    source: Path = Path(__file__).parent / "GB Reduced Model.pfd"
    circuit: DgsCircuit = pfd_to_dgs_circuit(source)
    assert len(circuit.elmterms) == 1414
    assert len(circuit.elmsyms) == 174
    assert len(circuit.elmtr2s) == 318
    assert all(generator.typ_id for generator in circuit.elmsyms)
    assert any(generator.ID == "1955626" and generator.typ_id == "1955630" and
               generator.pQlimType == "1955631" for generator in circuit.elmsyms)
    assert any(generator.ID == "1956425" and "\u00a0" in generator.loc_name for generator in circuit.elmsyms)
    assert any(cubicle.ID == "1978125" and cubicle.obj_id == "1956425" for cubicle in circuit.stacubics)
    assert any(cubicle.ID == "1978124" and cubicle.obj_id == "1978121" for cubicle in circuit.stacubics)
    assert any(dsl.ID == "1956417" for dsl in circuit.elmdsls)
    external_dsl: ElmDsl = next(dsl for dsl in circuit.elmdsls if dsl.ID == "1981401")
    assert external_dsl.typ_id == "835593" and external_dsl.typ_id in circuit.pfd_external_references
    assert len(external_dsl.params) == len(external_dsl.parameter_names) == 33
    assert len(external_dsl.signal) == len(external_dsl.pelm) == 2
    assert len(external_dsl.matrix) == 3
    assert any(graphic.ID == "1955883" for graphic in circuit.intgrfnets)
    assert any(script.ID == "1984801" for script in circuit.comdpls)
    assert len(circuit.intthratings) == 50
    rating: IntThrating = next(item for item in circuit.intthratings if item.ID == "1955842")
    assert rating.raw_pfd_payload is None
    assert len(rating.preload) == 18 and len(rating.duration) == 5
    assert len(rating.MyMatrix) == 18 and all(len(row) == 5 for row in rating.MyMatrix)
    assert rating.preload[:3] == [0.0, 5.0, 10.0]
    assert sum(bool(line.pRating) for line in circuit.elmlnes) == 46
    assert any(line.ID == "1955838" and line.pRating == "1955840" for line in circuit.elmlnes)


def test_sein_external_block_references() -> None:
    """Retain block references to definitions outside the exported project.

    :return: None.
    """
    source: Path = Path(__file__).parent / "Modelo del SEIN 2026.pfd"
    circuit: DgsCircuit = pfd_to_dgs_circuit(source)
    expected: dict[str, str] = {"4630272": "22129", "4630554": "22129", "4630555": "22215",
                                 "4630559": "22129", "4638547": "22286"}
    matched: dict[str, str] = {block.ID: block.typ_id for block in circuit.blkrefs if block.ID in expected}
    assert matched == expected
    assert all(reference in circuit.pfd_external_references for reference in matched.values())


def test_thermal_rating_dgs_scalar_round_trip(tmp_path: Path) -> None:
    """Write rating settings and report the source tables excluded from DGS.

    :param tmp_path: Temporary directory for the DGS file.
    :return: None.
    """
    circuit: DgsCircuit = DgsCircuit()
    rating: IntThrating = IntThrating()
    rating.ID = "42"
    rating.loc_name = "Rating"
    rating.PreRating = 95.0
    rating.preload = [10.0]
    circuit.intthratings.append(rating)
    line: ElmLne = ElmLne()
    line.ID = "43"
    line.pRating = "42"
    circuit.elmlnes.append(line)
    transformer: ElmTr2 = ElmTr2()
    transformer.ID = "44"
    transformer.pRating = "42"
    circuit.elmtr2s.append(transformer)
    destination: Path = tmp_path / "thermal_rating.dgs"
    circuit.write_dgs(str(destination))
    restored: DgsCircuit = DgsCircuit()
    restored.parse_dgs(str(destination))
    assert restored.intthratings[0].ID == "42"
    assert restored.intthratings[0].PreRating == 95.0
    assert restored.elmlnes[0].pRating == "42" and restored.elmtr2s[0].pRating == "42"
    assert "Thermal rating tables and metadata" in str(circuit.logger)


def test_read_folder_header() -> None:
    """Read a folder header with a child count and reject a truncated name.

    :return: None.
    """
    schemas: dict[int, Schema] = {7: Schema("IntFolder", [Field("loc_name", 200, 7, 0)])}
    header: bytes = struct.pack("<IIQQ8sQII", 0, 69, 123, 0, b"\xff\xff\xff\xff\x00\x00\x00\x00", 0, 7, 8)
    records: list[dict] = read_objects(bytes(16) + header + b"folder\x00\x00", schemas)
    assert len(records) == 1
    assert records[0]["id"] == 123
    assert records[0]["attributes"]["loc_name"] == "folder"
    truncated: bytes = struct.pack("<IIQQ8sQII", 0, 69, 123, 0, b"\xff\xff\xff\xff\x00\x00\x00\x00", 0, 7, 3)
    assert not read_objects(bytes(16) + truncated + b"abc", schemas)


def test_large_record_and_native_name() -> None:
    """Extract large records and preserve non-printing names on native headers.

    :return: None.
    """
    schemas: dict[int, Schema] = {7: Schema("IntFolder", [Field("loc_name", 200, 7, 0)])}
    large_size: int = 100001
    header: bytes = struct.pack("<IIQQ8sQII", 25045, 1, 123, 0, b"\xff\xff\xff\xff\x00\x00\x00\x00", 0, 7, large_size)
    records: list[dict] = read_objects(bytes(16) + header + b"a\x1fb\x00" + bytes(large_size - 4), schemas)
    assert len(records) == 1 and records[0]["attributes"]["loc_name"] == "a\x1fb"
    assert not read_objects(bytes(16) + header + b"a\x1fb\x00" + bytes(large_size - 5), schemas)
    uncertain: bytes = struct.pack("<IIQQ8sQII", 0, 69, 123, 0, b"\xff\xff\xff\xff\x00\x00\x00\x00", 0, 7, 8)
    assert not read_objects(bytes(16) + uncertain + b"a\x1fb\x00\x00\x00\x00\x00", schemas)
    unicode_records: list[dict] = read_objects(bytes(16) + uncertain + "a\u00a0b".encode("utf-8") + bytes(4), schemas)
    assert len(unicode_records) == 1 and unicode_records[0]["attributes"]["loc_name"] == "a\u00a0b"


def test_timestamped_record_header() -> None:
    """Extract timestamped native headers without duplicating sentinel records.

    :return: None.
    """
    schemas: dict[int, Schema] = {7: Schema("IntFolder", [Field("loc_name", 200, 7, 0)])}
    header: bytes = struct.pack("<IIQQQQII", 25045, 1, 123, 100, 0x6a0dca70, 42, 7, 8)
    records: list[dict] = read_objects(bytes(16) + header + b"folder\x00\x00", schemas)
    assert len(records) == 1 and records[0]["id"] == 123 and records[0]["parent_id"] == 42
    older_header: bytes = struct.pack("<IIQQQQII", 24037, 1, 124, 100, 0x6a0dca70, 42, 7, 8)
    older_records: list[dict] = read_objects(bytes(16) + older_header + b"older\x00\x00\x00", schemas)
    assert len(older_records) == 1 and older_records[0]["id"] == 124
    sentinel: bytes = struct.pack("<IIQQQQII", 25045, 1, 123, 100, 0xffffffff, 42, 7, 8)
    assert len(read_objects(bytes(16) + sentinel + b"folder\x00\x00", schemas)) == 1
    revisions: list[dict] = read_objects(bytes(16) + header + b"old\x00\x00\x00\x00\x00"
                                         + sentinel + b"current\x00", schemas)
    assert len(revisions) == 1 and revisions[0]["attributes"]["loc_name"] == "current"
    assert not read_objects(bytes(16) + header + b"fold", schemas)


def test_pfd_text_encodings() -> None:
    """Preserve UTF-8 names and older Windows-1252 names.

    :return: None.
    """
    assert decode_pfd_text(b"Capa est\xc3\xa1ndar") == "Capa estándar"
    assert decode_pfd_text(b"Capa est\xe1ndar") == "Capa estándar"
    fields: list[Field] = [Field("loc_name", 200, 15, 0), Field("description", 302, 0, 16)]
    schemas: dict[int, Schema] = {7: Schema("IntFolder", fields)}
    name: bytes = b"Capa est\xc3\xa1ndar".ljust(16, b"\x00")
    description: bytes = b"Regi\xc3\xb3n"
    payload: bytes = name + struct.pack("<I", len(description)) + description
    header: bytes = struct.pack("<IIQQ8sQII", 0, 1, 123, 0, b"\xff\xff\xff\xff\x00\x00\x00\x00", 0, 7, len(payload))
    objects: list[dict] = read_objects(bytes(16) + header + payload, schemas)
    assert objects[0]["attributes"]["loc_name"] == "Capa estándar"
    assert objects[0]["attributes"]["description"] == "Región"


def test_pfd_to_dgs_circuit() -> None:
    """Extract known terminal data and retain cubicle parent relationships.

    :return: None.
    """
    source: Path = Path(__file__).parent / "14 Bus System.pfd"
    circuit: DgsCircuit = pfd_to_dgs_circuit(source)
    assert circuit.pfd_external_references["219"].endswith("Main Toolbar.SetTbarconfig")
    assert len(circuit.elmterms) == 14
    assert len(circuit.elmlnes) == 16
    assert len(circuit.elmnets) == 3
    assert circuit.elmnets[0].loc_name == "Grid"
    assert circuit.elmnets[0].frnom == 60.0
    assert circuit.elmshnts[0].ctech is None
    assert circuit.elmshnts[0].ccap is not None
    assert "shunt connection types are unavailable" in str(circuit.logger)
    assert len(circuit.setgrfpages) == 8
    assert all(page.iDrwFrm == 1 and not page.pDrwFrm for page in circuit.setgrfpages)
    assert "diagram page reference layout could not be validated" not in str(circuit.logger)
    assert len(circuit.intgrflayers) == 28
    assert "diagram layer layouts could not be validated" not in str(circuit.logger)
    assert circuit.intgrflayers[0].loadGenPrioColsR == [118.0, 139.0, 177.0]
    assert circuit.intgrflayers[0].loadGenPrioScalsR == [1.0, 1.0, 1.0]
    assert circuit.intgrflayers[0].filterPtr is None
    assert len(circuit.setlevelvis_settings) == 2
    assert len(circuit.setformats) == 2
    assert len(circuit.intsdels) == 4 and len(circuit.intschemes) == 1 and len(circuit.intsstages) == 1
    assert "scheme layouts could not be validated" not in str(circuit.logger)
    assert len(circuit.vistitles) == 1 and len(circuit.settitms) == 5 and len(circuit.pltaxes) == 24
    assert circuit.vistitles[0].SetTit in {settings.ID for settings in circuit.settitms}
    assert len(circuit.vistitles[0].Position) == 4
    assert math.isclose(circuit.vistitles[0].Position[0], 3.3197558, abs_tol=1e-6)
    assert "graphic title layouts could not be validated" not in str(circuit.logger)
    assert "diagram visibility layouts could not be validated" not in str(circuit.logger)
    assert len(circuit.setvitxts) == 54
    text_object: SetVitxt = next(element for element in circuit.setvitxts if element.ID == "5693552")
    assert text_object.loc_name == "ResElmTermShortTermStrip"
    assert text_object.fold_id == "5693449"
    assert text_object.ifont == 2
    assert text_object.center_x == 0.875
    assert text_object.format_ref == "357"
    assert "diagram text format references are outside" in str(circuit.logger)
    assert all(item.class_name != "SetVitxt" for item in circuit.unmapped_objects)
    assert len(circuit.intforms) == 1
    assert len(circuit.intformsels) == 1
    assert "format selection layouts could not be validated" not in str(circuit.logger)
    assert circuit.intforms[0].loc_name == "ElmTr2_dcldf_sym"
    assert circuit.intforms[0].lstr == "#.# $N,@:m:P:_LOCALBUS"
    assert all(item.class_name != "IntForm" for item in circuit.unmapped_objects)
    terminal = next(element for element in circuit.elmterms if element.loc_name == "Bus_0001")
    assert terminal.uknom == 132.0
    assert any(cubicle.fold_id == terminal.ID for cubicle in circuit.stacubics)
    assert circuit.new_id() not in {element.ID for element in circuit.get_all_elements_iter()}
    assert "incomplete" in str(circuit.logger)
    assert circuit.unmapped_objects
    assert any(item.class_name == "IntPrj" and item.attributes["loc_name"] == "14 Bus System"
               for item in circuit.unmapped_objects)
    assert all(item.ID and item.class_name and item.attributes["loc_name"]
               for item in circuit.unmapped_objects)
    assert "not serialized to DGS" in str(circuit.logger)

    # Compare equipment-to-bus and line-to-type relationships with the export.
    reference: DgsCircuit = DgsCircuit()
    reference.parse_dgs(str(source.parent / "example.dgs"))
    connections: list[set[tuple[str, str]]] = list()
    line_types: list[set[tuple[str, str]]] = list()
    generator_types: list[set[tuple[str, str]]] = list()
    graphic_links: list[set[tuple[str, str]]] = list()
    for case in (circuit, reference):
        names: dict[str, str] = dict()
        for group in (case.elmterms, case.elmlnes, case.elmlods, case.elmsyms, case.elmtr2s, case.typlnes, case.typsyms):
            for element in group:
                names[element.ID] = element.loc_name
        connections.append({(names[cubicle.fold_id], names[cubicle.obj_id])
                            for cubicle in case.stacubics
                            if cubicle.fold_id in names and cubicle.obj_id in names})
        line_types.append({(line.loc_name, names[line.typ_id]) for line in case.elmlnes if line.typ_id in names})
        generator_types.append({(generator.loc_name, names[generator.typ_id])
                                for generator in case.elmsyms if generator.typ_id in names})
        graphic_links.append({(graphic.loc_name, names[graphic.pDataObj])
                              for graphic in case.intgrfs if graphic.pDataObj in names})
    assert len(connections[0]) == 58
    assert connections[0] == connections[1]
    assert len(line_types[0]) == 16
    assert line_types[0] == line_types[1]
    assert len(generator_types[0]) == 5
    assert generator_types[0] == generator_types[1]
    assert len(graphic_links[0]) == 51
    assert graphic_links[0] == graphic_links[1]

    # Compare full connector paths by their parent graphic and connector name.
    connectors: list[dict[tuple[str, str], list[tuple[float, float]]]] = list()
    for case in (circuit, reference):
        graphic_names: dict[str, str] = {graphic.ID: graphic.loc_name for graphic in case.intgrfs}
        paths: dict[tuple[str, str], list[tuple[float, float]]] = dict()
        for connection in case.intgrfcons:
            parent_name: str | None = graphic_names.get(connection.fold_id, None)
            if parent_name is not None:
                if connection.points:
                    paths[(parent_name, connection.loc_name)] = connection.points
                else:
                    paths[(parent_name, connection.loc_name)] = list(zip(connection.rX, connection.rY))
            else:
                pass
        connectors.append(paths)
    assert len(connectors[1]) == 62
    assert connectors[1].keys() <= connectors[0].keys()
    for key, expected in connectors[1].items():
        actual: list[tuple[float, float]] = connectors[0][key]
        assert len(actual) == len(expected)
        for point, expected_point in zip(actual, expected):
            assert math.isclose(point[0], expected_point[0], abs_tol=0.0001)
            assert math.isclose(point[1], expected_point[1], abs_tol=0.0001)


def test_pfd_static_power_flow(tmp_path: Path) -> None:
    """Compare the extracted 14-bus network with the independent IEEE case.

    :param tmp_path: Temporary directory for the intermediate DGS file.
    :return: None.
    """
    source_dir: Path = Path(__file__).parent
    circuit: DgsCircuit = pfd_to_dgs_circuit(source_dir / "14 Bus System.pfd")
    destination: Path = tmp_path / "extracted.dgs"
    circuit.write_dgs(str(destination))
    restored: DgsCircuit = DgsCircuit()
    restored.parse_dgs(str(destination))
    assert restored.elmshnts[0].ctech is None
    assert restored.elmshnts[0].ccap == circuit.elmshnts[0].ccap
    assert len(restored.intgrflayers) == len(circuit.intgrflayers)
    assert all(source.to_dgs_line() == target.to_dgs_line()
               and source.loadGenPrioColsR == target.loadGenPrioColsR
               and source.loadGenPrioScalsR == target.loadGenPrioScalsR
               for source, target in zip(circuit.intgrflayers, restored.intgrflayers))

    # Both models use the same IEEE case, with small source-data differences.
    grid: MultiCircuit = dgs_to_circuit(str(destination))
    reference: MultiCircuit = FileOpen(str(source_dir.parents[1] / "src" / "tests" / "data" / "grids" / "case14.gridcal")).open()
    actual_flow: PowerFlowDriver = PowerFlowDriver(grid, PowerFlowOptions())
    reference_flow: PowerFlowDriver = PowerFlowDriver(reference, PowerFlowOptions())
    actual_flow.run()
    reference_flow.run()
    assert actual_flow.results.converged
    assert reference_flow.results.converged
    assert grid.fBase == 60.0
    assert len(grid.shunts) == 1
    assert math.isclose(grid.shunts[0].B, 19.0, abs_tol=1e-5)
    reference_voltages: dict[int, float] = {int(bus.name): abs(reference_flow.results.voltage[index])
                                            for index, bus in enumerate(reference.buses)}
    assert len(grid.buses) == len(reference_voltages) == 14
    for index, bus in enumerate(grid.buses):
        bus_number: int = int(bus.name.removeprefix("Bus_"))
        assert math.isclose(abs(actual_flow.results.voltage[index]), reference_voltages[bus_number], abs_tol=0.003)


def test_new_dgs_classes_round_trip(tmp_path: Path) -> None:
    """Preserve owner and neutral earthing fields through DGS serialization.

    :param tmp_path: Temporary directory for the DGS file.
    :return: None.
    """
    circuit: DgsCircuit = DgsCircuit()
    owner: ElmOwner = ElmOwner()
    owner.ID = "1"
    owner.loc_name = "Owner"
    owner.icolor = 7
    circuit.elmowners.append(owner)
    neutral: ElmNec = ElmNec()
    neutral.ID = "2"
    neutral.loc_name = "Neutral"
    neutral.R0 = 2.5
    neutral.bus1 = "3"
    circuit.elmnecs.append(neutral)
    boundary: ElmBoundary = ElmBoundary()
    boundary.ID = "4"
    boundary.iNeutral = 1
    circuit.elmboundaries.append(boundary)
    relay: ElmRelay = ElmRelay()
    relay.ID = "5"
    relay.ctprim = 600.0
    circuit.elmrelays.append(relay)
    frequency_type: TypFrq = TypFrq()
    frequency_type.ID = "6"
    frequency_type.rFset = "Fset"
    frequency_type.itype = 2
    circuit.typfrqs.append(frequency_type)
    frequency: RelFrq = RelFrq()
    frequency.ID = "7"
    frequency.typ_id = "6"
    frequency.Fset = 49.5
    frequency.Tdel = 0.2
    circuit.relfrqs.append(frequency)
    logic: TypLogic = TypLogic()
    logic.ID = "8"
    logic.imat = [[1.0, 0.0], [0.0, 1.0]]
    circuit.typlogics.append(logic)
    shedding: RelLslogic = RelLslogic()
    shedding.ID = "9"
    shedding.typ_id = "8"
    shedding.shed = [2.5, 7.0]
    shedding.Tbreak = [0.085]
    shedding.iout = [0.0]
    shedding.pLoad = ["5", None]
    circuit.rellslogics.append(shedding)
    smaller: RelLslogic = RelLslogic()
    smaller.ID = "10"
    smaller.shed = [4.0]
    circuit.rellslogics.append(smaller)
    protection_logic: RelLogic = RelLogic()
    protection_logic.ID = "11"
    protection_logic.typ_id = "8"
    protection_logic.iout = [1.0, 0.0]
    protection_logic.pSwitch = [None, "12"]
    circuit.rellogics.append(protection_logic)
    voltage_type: TypUlim = TypUlim()
    voltage_type.ID = "12"
    voltage_type.rUset = "Uset"
    voltage_type.sfansi = "27"
    circuit.typulims.append(voltage_type)
    voltage: RelUlim = RelUlim()
    voltage.ID = "13"
    voltage.typ_id = "12"
    voltage.Uset = 0.9
    circuit.relulims.append(voltage)
    measurement_type: TypFmeas = TypFmeas()
    measurement_type.ID = "14"
    measurement_type.rFnom = "Fnom"
    circuit.typfmeas.append(measurement_type)
    measurement: RelFmeas = RelFmeas()
    measurement.ID = "15"
    measurement.typ_id = "14"
    measurement.Fnom = 50.0
    circuit.relfmeas.append(measurement)
    text_object: SetVitxt = SetVitxt()
    text_object.ID = "16"
    text_object.loc_name = "Diagram label"
    text_object.ifont = 2
    text_object.center_x = 0.875
    text_object.format_ref = "357"
    circuit.setvitxts.append(text_object)
    page: SetGrfpage = SetGrfpage()
    page.ID = "99"
    page.loc_name = "Page"
    page.iDrwFrm = 1
    page.pDrwFrm = "357"
    circuit.setgrfpages.append(page)
    layer: IntGrflayer = IntGrflayer()
    layer.ID = "98"
    layer.loc_name = "Capa estándar"
    layer.annotationElementsStr = '  $G\nText("S/E Peñón; alta")\n  '
    layer.loadGenPrioColsR = [118.0, None, 177.0]
    layer.loadGenPrioScalsR = [1.0]
    layer.filterPtr = "357"
    circuit.intgrflayers.append(layer)
    diagram_format: IntForm = IntForm()
    diagram_format.ID = "17"
    diagram_format.loc_name = "Format; with quotes"
    diagram_format.modulesym = 2 ** 60 + 3
    diagram_format.lstr = '  value; "quoted"\r\n* not a comment\n$$NotAHeader; still text\n  tail  '
    circuit.intforms.append(diagram_format)
    monitor: IntMon = IntMon()
    monitor.ID = "18"
    monitor.obj_id = "13"
    monitor.classnm = "*"
    monitor.filtvar = "*"
    monitor.filtbus = "*"
    monitor.vars = ["m:u1", "", 'name;"quoted"\n*still a value']
    circuit.intmons.append(monitor)
    shorter_monitor: IntMon = IntMon()
    shorter_monitor.ID = "19"
    shorter_monitor.vars = ["s:P"]
    circuit.intmons.append(shorter_monitor)
    instant_type: TypIoc = TypIoc()
    instant_type.ID = "20"
    instant_type.rIpset = "Ipset"
    instant_type.pIref = "21"
    circuit.typiocs.append(instant_type)
    instant: RelIoc = RelIoc()
    instant.ID = "22"
    instant.typ_id = "20"
    instant.Ipset = 2.5
    circuit.reliocs.append(instant)
    timed_type: TypToc = TypToc()
    timed_type.ID = "23"
    timed_type.pcharac = [None, "24"]
    timed_type.prcharac = ["25"]
    circuit.typtocs.append(timed_type)
    timed: RelToc = RelToc()
    timed.ID = "26"
    timed.typ_id = "23"
    timed.pcharac = "24"
    timed.Tpset = 0.6
    circuit.reltocs.append(timed)
    characteristic: TypChatoc = TypChatoc()
    characteristic.ID = "29"
    characteristic.vmat = [[1.0, 2.0], [3.0, 4.0]]
    characteristic.expr = ' Tp * (I; "quoted")\nsecond line '
    characteristic.typemetadata_changeLog = "  revision \n"
    circuit.typchatocs.append(characteristic)
    relay_type: TypRelay = TypRelay()
    relay_type.ID = "28"
    relay_type.typ_id = "27"
    relay_type.desc = '  first; "test"\nsecond line  '
    relay_type.typemetadata_key = "key"
    relay_type.pblk = ["31", None, "33"]
    relay_type.ptyp = [None, "32"]
    circuit.typrelays.append(relay_type)
    relay_measurement_type: TypMeasure = TypMeasure()
    relay_measurement_type.ID = "30"
    relay_measurement_type.rInom = "rated current"
    relay_measurement_type.measureCurrent = 1
    circuit.typmeasures.append(relay_measurement_type)
    relay_measure: RelMeasure = RelMeasure()
    relay_measure.ID = "31"
    relay_measure.typ_id = "30"
    relay_measure.Inom = 5.0
    circuit.relmeasures.append(relay_measure)
    timer_type: TypTimer = TypTimer()
    timer_type.ID = "32"
    timer_type.rTdelay = "delay"
    circuit.typtimers.append(timer_type)
    timer: RelTimer = RelTimer()
    timer.ID = "33"
    timer.typ_id = "32"
    timer.Tdelay = 0.5
    circuit.reltimers.append(timer)
    destination: Path = tmp_path / "new_classes.dgs"
    circuit.write_dgs(str(destination))
    assert "lstr:SIZEROW(i)" in destination.read_text(encoding="utf-8")
    assert "typemetadata_changeLog:SIZEROW(i)" in destination.read_text(encoding="utf-8")
    restored: DgsCircuit = DgsCircuit()
    restored.parse_dgs(str(destination))
    assert restored.typchatocs[0].vmat == [[1.0, 2.0], [3.0, 4.0]]
    assert restored.typchatocs[0].expr == characteristic.expr
    assert restored.typchatocs[0].typemetadata_changeLog == characteristic.typemetadata_changeLog
    assert restored.typrelays[0].typ_id == "27"
    assert restored.typrelays[0].doc_id is None
    assert restored.typrelays[0].desc == relay_type.desc
    assert restored.typrelays[0].typemetadata_key == "key"
    assert restored.typrelays[0].pblk == ["31", None, "33"]
    assert restored.typrelays[0].ptyp == [None, "32"]
    assert restored.typmeasures[0].rInom == "rated current"
    assert restored.typmeasures[0].measureCurrent == 1
    assert restored.relmeasures[0].typ_id == "30"
    assert restored.relmeasures[0].Inom == 5.0
    assert restored.typtimers[0].rTdelay == "delay"
    assert restored.reltimers[0].typ_id == "32"
    assert restored.reltimers[0].Tdelay == 0.5
    assert restored.elmowners[0].icolor == 7
    assert restored.elmnecs[0].R0 == 2.5
    assert restored.elmnecs[0].bus1 == "3"
    assert restored.elmboundaries[0].iNeutral == 1
    assert restored.elmrelays[0].ctprim == 600.0
    assert restored.typfrqs[0].rFset == "Fset"
    assert restored.typfrqs[0].itype == 2
    assert restored.relfrqs[0].typ_id == "6"
    assert restored.relfrqs[0].Fset == 49.5
    assert restored.relfrqs[0].Tdel == 0.2
    assert restored.typlogics[0].imat == [[1.0, 0.0], [0.0, 1.0]]
    assert restored.rellslogics[0].typ_id == "8"
    assert restored.rellslogics[0].shed == [2.5, 7.0]
    assert restored.rellslogics[0].Tbreak == [0.085]
    assert restored.rellslogics[0].pLoad == ["5", None]
    assert restored.rellslogics[1].shed == [4.0]
    assert restored.rellslogics[1].pLoad == list()
    assert restored.rellogics[0].typ_id == "8"
    assert restored.rellogics[0].iout == [1.0, 0.0]
    assert restored.rellogics[0].pSwitch == [None, "12"]
    assert restored.typulims[0].rUset == "Uset"
    assert restored.typulims[0].sfansi == "27"
    assert restored.relulims[0].typ_id == "12"
    assert restored.relulims[0].Uset == 0.9
    assert restored.typfmeas[0].rFnom == "Fnom"
    assert restored.relfmeas[0].typ_id == "14"
    assert restored.relfmeas[0].Fnom == 50.0
    assert restored.setvitxts[0].loc_name == "Diagram label"
    assert restored.setvitxts[0].ifont == 2
    assert restored.setvitxts[0].center_x == 0.875
    assert restored.setvitxts[0].format_ref == "357"
    assert restored.intforms[0].loc_name == "Format; with quotes"
    assert restored.intforms[0].modulesym == 2 ** 60 + 3
    assert restored.intforms[0].lstr == diagram_format.lstr
    assert restored.setgrfpages[0].iDrwFrm == 1
    assert restored.setgrfpages[0].pDrwFrm == "357"
    assert restored.intgrflayers[0].loc_name == layer.loc_name
    assert restored.intgrflayers[0].annotationElementsStr == layer.annotationElementsStr
    assert restored.intgrflayers[0].loadGenPrioColsR == [118.0, None, 177.0]
    assert restored.intgrflayers[0].loadGenPrioScalsR == [1.0]
    assert restored.intgrflayers[0].filterPtr == "357"
    assert restored.intgrflayers[0].mapProviderUrl is None
    assert restored.intgrflayers[0].pIntGrfnet is None
    assert restored.intmons[0].obj_id == "13"
    assert restored.intmons[0].classnm == "*"
    assert restored.intmons[0].filtvar == "*"
    assert restored.intmons[0].filtbus == "*"
    assert restored.intmons[0].vars == monitor.vars
    assert restored.intmons[1].vars == ["s:P"]
    assert restored.typiocs[0].rIpset == "Ipset"
    assert restored.typiocs[0].pIref == "21"
    assert restored.reliocs[0].typ_id == "20"
    assert restored.reliocs[0].Ipset == 2.5
    assert restored.typtocs[0].pcharac == [None, "24"]
    assert restored.typtocs[0].prcharac == ["25"]
    assert restored.reltocs[0].typ_id == "23"
    assert restored.reltocs[0].pcharac == "24"
    assert restored.reltocs[0].Tpset == 0.6


def test_legacy_connector_geometry() -> None:
    """Compare legacy fixed-array connectors against the DFIG DGS export.

    :return: None.
    """
    source_dir: Path = Path(__file__).parents[1] / "dynamics" / "DFIG_RMS_v5_powerfactory_reference"
    circuit: DgsCircuit = pfd_to_dgs_circuit(source_dir / "DFIG_RMS_v5_Export.pfd")
    reference: DgsCircuit = DgsCircuit()
    reference.parse_dgs(str(source_dir / "DFIG_RMS_v5_Export_complete.dgs"))
    assert circuit.elmnets[0].loc_name == reference.elmnets[0].loc_name
    assert circuit.elmnets[0].frnom == reference.elmnets[0].frnom
    names: dict[str, str] = {graphic.ID: graphic.loc_name for graphic in circuit.intgrfs}
    reference_names: dict[str, str] = {graphic.ID: graphic.loc_name for graphic in reference.intgrfs}
    compared: int = 0
    for expected in reference.intgrfcons:
        parent: str | None = reference_names.get(expected.fold_id, None)
        if parent is not None:
            expected_points: list[tuple[float, float]] = list(zip(expected.rX, expected.rY))
            matched: bool = False
            for candidate in circuit.intgrfcons:
                if names.get(candidate.fold_id, None) == parent and candidate.loc_name == expected.loc_name:
                    actual_points: list[tuple[float, float]] = list(zip(candidate.rX, candidate.rY))
                    if (len(actual_points) == len(expected_points)
                            and all(math.isclose(value, expected_value, abs_tol=0.0001)
                                    for point, expected_point in zip(actual_points, expected_points)
                                    for value, expected_value in zip(point, expected_point))):
                        matched = True
                    else:
                        pass
                else:
                    pass
            assert matched
            compared += 1
        else:
            pass
    assert compared == 35

    # Validate the decoded interface and initialization text of every exported block.
    assert len(reference.blkdefs) == 92
    for expected_block in reference.blkdefs:
        assert any(block.loc_name == expected_block.loc_name
                   and block.outputs == expected_block.outputs
                   and block.inputs == expected_block.inputs
                   and block.states == expected_block.states
                   and block.params == expected_block.params
                   and block.equations_raw == expected_block.equations_raw
                   for block in circuit.blkdefs)

    # Compare signal endpoints by names because PFD and DGS use different IDs.
    signal_links: list[set[tuple[str, str, str, str, int, int, int, int]]] = list()
    for case in (circuit, reference):
        object_names: dict[str, str] = dict()
        for element in case.get_all_elements_iter():
            if any(prop.name == "loc_name" for prop in element.properties_list):
                object_names[element.ID] = element.loc_name
            else:
                pass
        for unmapped in case.unmapped_objects:
            object_names[unmapped.ID] = unmapped.attributes["loc_name"]
        links: set[tuple[str, str, str, str, int, int, int, int]] = set()
        for signal in case.blksigs:
            parent_name: str | None = object_names.get(signal.fold_id, None)
            from_name: str | None = object_names.get(signal.pnodfrom, None)
            to_name: str | None = object_names.get(signal.pnodto, None)
            if parent_name and from_name and to_name:
                links.add((parent_name, signal.loc_name, from_name, to_name,
                           signal.inodfrom, signal.inodto, signal.iconfrom, signal.iconto))
            else:
                pass
        signal_links.append(links)
    assert len(signal_links[1]) == 156
    assert signal_links[1] <= signal_links[0]

    # Dynamic instances must retain the parameter vectors used by their blocks.
    assert len(reference.elmdsls) == 16
    block_names: dict[str, str] = {block.ID: block.loc_name for block in circuit.blkdefs}
    reference_block_names: dict[str, str] = {block.ID: block.loc_name for block in reference.blkdefs}
    block_links: Counter[tuple[str, str, str]] = Counter()
    reference_block_links: Counter[tuple[str, str, str]] = Counter()
    for block_ref in circuit.blkrefs:
        parent_name: str | None = block_names.get(block_ref.fold_id, None)
        type_name: str | None = block_names.get(block_ref.typ_id, None)
        if parent_name and type_name:
            block_links[(parent_name, type_name, block_ref.cdisName)] += 1
        else:
            pass
    for block_ref in reference.blkrefs:
        parent_name = reference_block_names.get(block_ref.fold_id, None)
        type_name = reference_block_names.get(block_ref.typ_id, None)
        if parent_name and type_name:
            reference_block_links[(parent_name, type_name, block_ref.cdisName)] += 1
        else:
            pass
    assert reference_block_links.total() == 143
    assert not reference_block_links - block_links
    for expected_dsl in reference.elmdsls:
        assert any(dsl.loc_name == expected_dsl.loc_name
                   and block_names.get(dsl.typ_id, None) == reference_block_names.get(expected_dsl.typ_id, None)
                   and dsl.parameter_names == expected_dsl.parameter_names
                   and dsl.pelm == expected_dsl.pelm
                   and dsl.signal == expected_dsl.signal
                   and dsl.matrix == expected_dsl.matrix
                   and dsl.matrix2 == expected_dsl.matrix2
                   and len(dsl.params) == len(expected_dsl.params)
                   and all(isinstance(value, (int, float)) and isinstance(expected_value, (int, float))
                           and math.isclose(value, expected_value, rel_tol=1e-7, abs_tol=1e-8)
                           for value, expected_value in zip(dsl.params, expected_dsl.params))
                   for dsl in circuit.elmdsls)


def test_quoted_dynamic_rows() -> None:
    """Retain quoted delimiters and newlines in dynamic-object names.

    :return: None.
    """
    line: str = '1;"name;with\nnewline";owner'
    header: dict[str, int] = {"ID": 0, "loc_name": 1, "fold_id": 2}
    component: ElmComp = ElmComp.parse_line(line, header)
    matrix: IntMat = IntMat.parse_line(line, header)
    source: BlkFrom = BlkFrom.parse_line(line, header)
    assert component.loc_name == matrix.loc_name == source.loc_name == "name;with\nnewline"
    assert component.fold_id == matrix.fold_id == source.fold_id == "owner"
    instance: ElmDsl = ElmDsl.parse_line("1;3;left;;right", {
        "ID": 0, "signal:SIZEROW": 1, "signal:0": 2, "signal:1": 3, "signal:2": 4,
    })
    assert instance.signal == ["left", "", "right"]
    malformed_logic: RelLogic = RelLogic.parse_line("1;1;0", {
        "ID": 0, "iout:SIZEROW": 1, "iout:999999999": 2,
    })
    malformed_shedding: RelLslogic = RelLslogic.parse_line("1;1;0", {
        "ID": 0, "shed:SIZEROW": 1, "shed:999999999": 2,
    })
    malformed_type: TypLogic = TypLogic.parse_line("1;999999999;0", {
        "ID": 0, "imat:SIZEROW": 1, "imat:SIZECOL": 2,
    })
    malformed_monitor: IntMon = IntMon.parse_line("1;1;value", {
        "ID": 0, "vars:SIZEROW": 1, "vars:999999999": 2,
    })
    assert malformed_logic.iout == list()
    assert malformed_shedding.shed == list()
    assert malformed_type.imat == list()
    assert malformed_monitor.vars == list()
    vector_format: IntForm = IntForm.parse_line('1;3;"  first";;"last  "', {
        "ID": 0, "lstr:SIZEROW": 1, "lstr:0": 2, "lstr:1": 3, "lstr:2": 4,
    })
    assert vector_format.lstr == "  first\n\nlast  "


def test_dsl_tail_bounds_and_references() -> None:
    """Reject impossible dimensions, truncation and unidentified references.

    :return: None.
    """
    descriptions: list[tuple[str, int]] = [("params", 300), ("matrix", 301), ("matrix2", 301),
                                            ("desc", 302), ("signal", 302), ("parnam", 302),
                                            ("dataExtBlob", 303), ("root_id", 400), ("fold_id", 400),
                                            ("typ_id", 400), ("pelm", 401)]
    schema: Schema = Schema("ElmDsl", [Field(name, kind, 0, 0) for name, kind in descriptions])
    payload: bytes = (struct.pack("<I", 0) + struct.pack("<IIII", 0, 0, 0, 0)
                      + struct.pack("<III", 0, 0, 0) + bytes(12)
                      + struct.pack("<QIQQ", 7, 2, 8, 0))
    decoded: dict[str, object] | None = read_dsl_tail(payload, 0, len(payload), schema, 0, {7, 8})
    assert decoded is not None
    assert decoded["typ_id"] == "7"
    assert decoded["pelm:0"] == "8"
    assert decoded["pelm:1"] == ""
    assert read_dsl_tail(payload, 0, len(payload) - 1, schema, 0, {7, 8}) is None
    assert read_dsl_tail(payload, 0, len(payload) + 1, schema, 0, {7, 8}) is None
    assert read_dsl_tail(payload, 0, len(payload), schema, 0, {7}) is None
    oversized: bytes = payload[:4] + struct.pack("<II", 0xffffffff, 0xffffffff) + payload[12:]
    assert read_dsl_tail(oversized, 0, len(oversized), schema, 0, {7, 8}) is None
    oversized_empty: bytes = payload[:4] + struct.pack("<II", 0xffffffff, 0) + payload[12:]
    assert read_dsl_tail(oversized_empty, 0, len(oversized_empty), schema, 0, {7, 8}) is None

    modern_descriptions: list[tuple[str, int]] = [("params", 300), ("matrix", 301), ("matrix2", 301),
                                                   ("desc", 302), ("parnam", 302), ("signal", 306),
                                                   ("dataExtBlob", 303), ("root_id", 400), ("fold_id", 400),
                                                   ("typ_id", 400), ("pelm", 401)]
    modern_schema: Schema = Schema("ElmDsl", [Field(name, kind, 0, 0) for name, kind in modern_descriptions])
    modern_payload: bytes = (struct.pack("<IIIII", 0, 0, 0, 0, 0) + struct.pack("<II", 0, 4) + b"gain"
                             + struct.pack("<II", 2, 3) + b"abc" + struct.pack("<I", 0)
                             + struct.pack("<IQ", 0, 8) + struct.pack("<QIQQ", 7, 2, 8, 0))
    modern: dict[str, object] | None = read_dsl_tail(modern_payload, 0, len(modern_payload), modern_schema, 0, {7, 8})
    assert modern is not None
    assert modern["parameterNames"] == "gain"
    assert modern["signal:SIZEROW"] == 2
    assert modern["signal:0"] == "abc"
    assert modern["signal:1"] == ""
    assert modern["typ_id"] == "7"


def test_t4_dynamic_instances_against_dgs() -> None:
    """Compare a second project's dynamic instances with its native export.

    :return: None.
    """
    source_dir: Path = Path(__file__).parents[1] / "dynamics" / "T4_RMS_CSC_Simple_powerfactory_reference"
    circuit: DgsCircuit = pfd_to_dgs_circuit(source_dir / "T4_RMS_CSC_Simple_mdlWIP.pfd")
    reference: DgsCircuit = DgsCircuit()
    reference.parse_dgs(str(source_dir / "T4_RMS_CSC_Simple_mdlWIP_complete.dgs"))
    assert circuit.elmnets[0].loc_name == reference.elmnets[0].loc_name
    assert circuit.elmnets[0].frnom == reference.elmnets[0].frnom
    block_names: dict[str, str] = {block.ID: block.loc_name for block in circuit.blkdefs}
    reference_names: dict[str, str] = {block.ID: block.loc_name for block in reference.blkdefs}
    assert len(reference.elmdsls) == 37
    for expected in reference.elmdsls:
        assert any(instance.loc_name == expected.loc_name
                   and block_names.get(instance.typ_id, None) == reference_names.get(expected.typ_id, None)
                   and instance.parameter_names == expected.parameter_names
                   and instance.signal == expected.signal
                   and instance.matrix == expected.matrix
                   and instance.matrix2 == expected.matrix2
                   and len(instance.params) == len(expected.params)
                   and all(isinstance(value, (int, float)) and isinstance(expected_value, (int, float))
                           and math.isclose(value, expected_value, rel_tol=1e-6, abs_tol=1e-6)
                           for value, expected_value in zip(instance.params, expected.params))
                   for instance in circuit.elmdsls)


def test_protection_variable_fields() -> None:
    """Decode protection settings and reject truncated or invalid references.

    :return: None.
    """
    descriptions: list[tuple[str, int]] = [("shed", 300), ("Tbreak", 300), ("iout", 300),
                                            ("dataExtBlob", 303), ("root_id", 400), ("fold_id", 400),
                                            ("typ_id", 400), ("pLoad", 401), ("charact", 500)]
    schema: Schema = Schema("RelLslogic", [Field(name, kind, 0, 0) for name, kind in descriptions])
    payload: bytes = (struct.pack("<IdIdId", 1, 2.5, 1, 0.085, 1, 0.0)
                      + struct.pack("<IQQIQQ", 0, 7, 8, 2, 9, 0))
    fields: dict[str, object] | None = read_protection_data(payload, 0, len(payload), schema, {7, 8, 9})
    assert fields is not None
    assert fields["shed:0"] == 2.5
    assert fields["Tbreak:0"] == 0.085
    assert fields["typ_id"] == "8"
    assert fields["pLoad:0"] == "9"
    assert fields["pLoad:1"] == ""
    assert read_protection_data(payload, 0, len(payload) - 1, schema, {7, 8, 9}) is None
    assert read_protection_data(payload, 0, len(payload) + 1, schema, {7, 8, 9}) is None
    assert read_protection_data(payload, 0, len(payload), schema, {7, 8}) is None
    oversized: bytes = struct.pack("<I", 0xffffffff) + payload[4:]
    assert read_protection_data(oversized, 0, len(oversized), schema, {7, 8, 9}) is None

    matrix_schema: Schema = Schema("TypLogic", [Field("imat", 301, 0, 0), Field("dataExtBlob", 303, 0, 0),
                                                Field("root_id", 400, 0, 0), Field("fold_id", 400, 0, 0),
                                                Field("charact", 500, 0, 0)])
    matrix_payload: bytes = struct.pack("<IIddddIQ", 2, 2, 1.0, 0.0, 0.0, 1.0, 0, 7)
    matrix: dict[str, object] | None = read_protection_data(matrix_payload, 0, len(matrix_payload), matrix_schema, {7})
    assert matrix is not None
    assert matrix["imat:0:0"] == 1.0
    assert matrix["imat:1:1"] == 1.0

    logic_schema: Schema = Schema("RelLogic", [Field("iout", 300, 0, 0), Field("dataExtBlob", 303, 0, 0),
                                              Field("root_id", 400, 0, 0), Field("fold_id", 400, 0, 0),
                                              Field("typ_id", 400, 0, 0), Field("pSwitch", 401, 0, 0),
                                              Field("charact", 500, 0, 0)])
    logic_payload: bytes = struct.pack("<IdIQQIQQ", 1, 1.0, 0, 7, 8, 2, 0, 9)
    logic_fields: dict[str, object] | None = read_protection_data(logic_payload, 0, len(logic_payload), logic_schema, {7, 8, 9})
    assert logic_fields is not None
    assert logic_fields["iout:0"] == 1.0
    assert logic_fields["typ_id"] == "8"
    assert logic_fields["pSwitch:0"] == ""
    assert logic_fields["pSwitch:1"] == "9"


def test_diagram_text_format_bounds() -> None:
    """Retain external format IDs and reject unvalidated record layouts.

    :return: None.
    """
    schema: Schema = Schema("SetVitxt", [Field("root_id", 400, 0, 0), Field("fold_id", 400, 0, 0),
                                         Field("format", 400, 0, 0), Field("charact", 500, 0, 0)])
    payload: bytes = struct.pack("<QQ", 7, 357)
    assert read_visual_text_format(payload, 0, len(payload), schema, {7}) == 357
    assert read_visual_text_format(payload, 0, len(payload), schema, set()) is None
    assert read_visual_text_format(payload, 0, len(payload) - 1, schema, {7}) is None
    assert read_visual_text_format(payload, 0, len(payload) + 1, schema, {7}) is None


def test_monitor_variable_fields() -> None:
    """Decode monitor strings and retain empty slots and target references.

    :return: None.
    """
    schema: Schema = Schema("IntMon", [Field("vars", 306, 0, 0), Field("root_id", 400, 0, 0),
                                      Field("fold_id", 400, 0, 0), Field("obj_id", 400, 0, 0),
                                      Field("setFilt", 400, 0, 0), Field("charact", 500, 0, 0)])
    payload: bytes = struct.pack("<II", 3, 4) + b"m:u1" + struct.pack("<II", 0, 1) + b"\xf1" + struct.pack("<QQQ", 7, 8, 0)
    fields: dict[str, object] | None = read_monitor_data(payload, 0, len(payload), schema, {7, 8})
    assert fields is not None
    assert fields["vars:SIZEROW"] == 3
    assert fields["vars:0"] == "m:u1"
    assert fields["vars:1"] == ""
    assert fields["vars:2"] == "ñ"
    assert fields["obj_id"] == "8"
    assert read_monitor_data(payload, 0, len(payload) - 1, schema, {7, 8}) is None
    assert read_monitor_data(payload, 0, len(payload) + 1, schema, {7, 8}) is None
    external: dict[str, object] | None = read_monitor_data(payload, 0, len(payload), schema, {7})
    assert external is not None
    assert external["obj_id"] == "8"
    assert read_monitor_data(payload, 0, len(payload), schema, set()) is None
    oversized: bytes = struct.pack("<I", 0xffffffff) + payload[4:]
    assert read_monitor_data(oversized, 0, len(oversized), schema, {7, 8}) is None


def test_python_command_and_round_trip(tmp_path: Path) -> None:
    """Retain Python source, interface entries, paths and sparse references.

    :param tmp_path: Temporary directory for the DGS file.
    :return: None.
    """
    text_names: tuple[str, ...] = ("typemetadata_version", "typemetadata_key", "typemetadata_changeLog",
                                   "xScript", "xDesc", "xNotes")
    array_names: tuple[str, ...] = ("IntType", "IntName", "IntExpr", "IntUnit", "IntDesc", "obj_name", "obj_desc",
                                    "IntResType", "IntResName", "IntResExpr", "IntResUnit", "IntResDesc")
    fields: list[Field] = [Field(name, 302, 0, 0) for name in text_names]
    fields.extend(Field(name, 306, 0, 0) for name in array_names)
    fields.extend((Field("filePath", 307, 0, 0), Field("dataExtBlob", 303, 0, 0), Field("root_id", 400, 0, 0),
                   Field("fold_id", 400, 0, 0), Field("script_id", 400, 0, 0), Field("obj_id", 401, 0, 0),
                   Field("charact", 500, 0, 0), Field("contents", 500, 0, 0)))
    schema: Schema = Schema("ComPython", fields)
    script: bytes = b"a = 1\nprint(a)\n"
    payload: bytes = bytes(12) + struct.pack("<I", len(script)) + script + bytes(8)
    payload += struct.pack("<II", 2, 3) + b"int" + struct.pack("<I", 0) + bytes(44)
    payload += struct.pack("<I", 6) + b"run.py" + struct.pack("<I", 3) + b"xyz"
    payload += struct.pack("<QQIQQ", 7, 8, 2, 9, 0)
    decoded: tuple[dict[str, object], bytes] | None = read_python_command(payload, 0, len(payload), schema)
    assert decoded is not None and decoded[0]["xScript"] == script.decode() and decoded[0]["filePath"] == "run.py"
    assert decoded[0]["IntType:0"] == "int" and decoded[0]["IntType:1"] == ""
    assert decoded[0]["obj_id:0"] == "9" and decoded[0]["obj_id:1"] == "" and decoded[1] == b"xyz"
    assert read_python_command(payload, 0, len(payload) - 1, schema) is None
    circuit: DgsCircuit = DgsCircuit()
    command: ComPython = ComPython()
    command.ID = "1"
    command.xScript = script.decode()
    command.IntType = ["int", ""]
    command.obj_id = ["9", None]
    command.filePath = "run.py"
    command.dataExtBlob = b"xyz"
    circuit.compythons.append(command)
    destination: Path = tmp_path / "python.dgs"
    circuit.write_dgs(str(destination))
    assert "Opaque PFD Python command data cannot be serialized" in str(circuit.logger)
    restored: DgsCircuit = DgsCircuit()
    restored.parse_dgs(str(destination))
    assert restored.compythons[0].xScript == command.xScript and restored.compythons[0].IntType == ["int", ""]
    assert restored.compythons[0].obj_id == ["9", None] and restored.compythons[0].filePath == "run.py"


def test_subset_decoded_row() -> None:
    """Decode typed subset values and preserve unknown string storage.

    :return: None.
    """
    subset: IntSubset = IntSubset()
    subset.pOpd_label = "ElmTest;state,i;voltage,r;power,d;name,a,2;comment,s;target,p"
    subset.pOpd = ["7"]
    subset.pOpd_values = [struct.pack("<Hifd", 0, -2, 1.5, 2.5) + "ñ".encode("utf-8") + b"\x00" + b"X" + bytes(7)]
    subset.pOpd_links = [["9"]]
    row: DgsSubsetRow | None = subset.decode_pfd_row(0)
    assert row is not None and row.object_id == "7" and row.class_name == "ElmTest"
    assert [field.name for field in row.fields] == ["state", "voltage", "power", "name", "comment", "target"]
    assert [field.value for field in row.fields] == [-2, 1.5, 2.5, "ñ", b"X" + bytes(7), "9"]
    assert row.fields[4].kind is DgsSubsetFieldKind.StringStorage
    assert row.fields[5].kind is DgsSubsetFieldKind.ObjectReference
    assert subset.decode_pfd_row(-1) is None and subset.decode_pfd_row(1) is None
    subset.pOpd_values[0] = subset.pOpd_values[0][:-1]
    assert subset.decode_pfd_row(0) is None


def test_subset_source_data_and_reference_round_trip(tmp_path: Path) -> None:
    """Retain subset references and opaque source values without guessing their type.

    :param tmp_path: Temporary directory for the DGS file.
    :return: None.
    """
    names: list[tuple[str, int]] = [("desc", 302), ("paraminfo", 302), ("dataExtBlob", 303),
                                    ("root_id", 400), ("fold_id", 400), ("pGrid", 400), ("pOpd", 402),
                                    ("charact", 500)]
    schema: Schema = Schema("IntSubset", [Field(name, kind, 0, 0) for name, kind in names])
    payload: bytes = struct.pack("<I", 3) + b"a\nb" + struct.pack("<I", 1) + b"x"
    payload += struct.pack("<IQQiII", 0, 7, 8, -1, 100, 3) + b"a,i"
    payload += struct.pack("<IQQI", 2, 9, 0, 3) + b"\x00\x01\x02" + struct.pack("<I", 0)
    payload += struct.pack("<IQQI", 2, 10, 0, 0)
    decoded: dict[str, object] | None = read_subset_data(payload, 0, len(payload), schema)
    assert decoded is not None and decoded["pOpd"] == ["9", None] and decoded["pGrid"] == "8"
    assert decoded["pOpd_values"] == [b"\x00\x01\x02", b""] and decoded["pOpd_links"] == [["10", None], []]
    assert read_subset_data(payload, 0, 20, schema) is None
    circuit: DgsCircuit = DgsCircuit()
    subset: IntSubset = IntSubset()
    subset.ID = "1"
    subset.desc = "a\nb"
    subset.paraminfo = "x"
    subset.pGrid = "8"
    subset.pOpd = ["9", None]
    subset.pOpd_values = [b"\x00\x01\x02", b""]
    circuit.intsubsets.append(subset)
    destination: Path = tmp_path / "subset.dgs"
    circuit.write_dgs(str(destination))
    restored: DgsCircuit = DgsCircuit()
    restored.parse_dgs(str(destination))
    assert restored.intsubsets[0].desc == "a\nb" and restored.intsubsets[0].pGrid == "8"
    assert restored.intsubsets[0].pOpd == ["9", None] and not restored.intsubsets[0].pOpd_values


def test_electrical_matrix_data() -> None:
    """Decode capability arrays and matrix labels while rejecting truncated values.

    :return: None.
    """
    matrix_names: list[tuple[str, int]] = [("M", 301), ("RowLabels", 302), ("ColLabels", 302),
                                           ("dataExtBlob", 303), ("root_id", 400), ("fold_id", 400),
                                           ("charact", 500)]
    matrix_schema: Schema = Schema("IntMat", [Field(name, kind, 0, 0) for name, kind in matrix_names])
    matrix_payload: bytes = struct.pack("<II4dI", 2, 2, 1, 2, 3, 4, 3) + b"a\nb"
    matrix_payload += struct.pack("<I", 1) + b"x" + struct.pack("<IQ", 0, 7)
    matrix: dict[str, object] | None = read_electrical_matrix_data(matrix_payload, 0, len(matrix_payload), matrix_schema)
    assert matrix is not None and matrix["M"] == [[1.0, 2.0], [3.0, 4.0]]
    assert matrix["RowLabels"] == "a\nb" and matrix["ColLabels"] == "x" and matrix["root_id"] == "7"
    assert read_electrical_matrix_data(matrix_payload, 0, len(matrix_payload) - 1, matrix_schema) is None
    vector_names: tuple[str, ...] = ("cap_P", "cap_Qmn", "cap_Qmx", "cap_Ppu", "cap_Qmnpu", "cap_Qmxpu",
                                     "volevel", "volevelpu", "psetpoin", "psetpoinpu")
    matrix_names_qlim: tuple[str, ...] = ("MatrixQmax", "MatQmaxpu", "MatrixQmin", "MatQminpu")
    fields: list[Field] = [Field(name, 300, 0, 0) for name in vector_names]
    fields.extend(Field(name, 301, 0, 0) for name in matrix_names_qlim)
    fields.extend((Field("desc", 302, 0, 0), Field("dataExtBlob", 303, 0, 0), Field("root_id", 400, 0, 0),
                   Field("fold_id", 400, 0, 0), Field("charact", 500, 0, 0)))
    schema: Schema = Schema("IntQlim", fields)
    payload: bytes = struct.pack("<I2d", 2, 10.0, 20.0) + struct.pack("<I2d", 2, -2.0, -3.0)
    payload += struct.pack("<I2d", 2, 2.0, 3.0) + bytes(28) + bytes(32) + bytes(8) + struct.pack("<Q", 0)
    decoded: dict[str, object] | None = read_electrical_matrix_data(payload, 0, len(payload), schema)
    assert decoded is not None and decoded["cap_P"] == [10.0, 20.0]
    assert decoded["cap_Qmn"] == [-2.0, -3.0] and decoded["cap_Qmx"] == [2.0, 3.0]
    assert read_electrical_matrix_data(payload, 0, len(payload) - 1, schema) is None


def test_plot_series_and_presentation_round_trip(tmp_path: Path) -> None:
    """Retain curve arrays, result references, title and plot ownership.

    :param tmp_path: Temporary directory for the DGS file.
    :return: None.
    """
    numeric: tuple[str, ...] = ("curveTableVisible", "curveTableNormalise", "curveTableNormValue", "curveTableAxisIndexY",
                                "curveTableNormaliseX", "curveTableNormValueX", "curveTableAxisIndexX", "curveTableColor",
                                "curveTableLineStyle", "curveTableLineWidth", "curveTableSampleMarker", "curveTableShape",
                                "curveTableFillStyle")
    text_arrays: tuple[str, ...] = ("curveVariableStore", "curveAngleStore", "curveVariableStoreX", "curveTableLabel")
    refs: tuple[str, ...] = ("curveTableResultFile", "curveTableElement", "curveFunctionStore", "curveTableElementX",
                             "discreteBarAxisElements")
    fields: list[Field] = [Field(name, 300, 0, 0) for name in numeric]
    fields.extend(Field(name, 302, 0, 0) for name in ("harmonicStandard", "harmonicLimits"))
    fields.extend(Field(name, 306, 0, 0) for name in text_arrays)
    fields.append(Field("dataExtBlob", 303, 0, 0))
    fields.extend(Field(name, 400, 0, 0) for name in ("root_id", "fold_id", "userSelectedResultFile",
                                                      "discreteBarAxisPath", "colourPalette"))
    fields.extend(Field(name, 401, 0, 0) for name in refs)
    fields.extend((Field("charact", 500, 0, 0), Field("Internals", 500, 0, 0)))
    schema: Schema = Schema("PltDataseries", fields)
    payload: bytes = struct.pack("<I2d", 2, 1.0, 0.0) + bytes(48) + struct.pack("<I", 3) + b"a\nb" + bytes(4)
    payload += struct.pack("<II", 2, 3) + b"m:u" + struct.pack("<I", 0) + bytes(12)
    payload += struct.pack("<IQQQQIQQ", 0, 7, 8, 0, 0, 2, 9, 0) + bytes(16)
    decoded: dict[str, object] | None = read_plot_data(payload, 0, len(payload), schema)
    assert decoded is not None and decoded["curveTableVisible:1"] == 0.0 and decoded["harmonicStandard:1"] == "b"
    assert decoded["curveVariableStore:0"] == "m:u" and decoded["curveVariableStore:1"] == ""
    assert decoded["curveTableResultFile:0"] == "9" and decoded["curveTableResultFile:1"] == ""
    assert read_plot_data(payload, 0, len(payload) - 1, schema) is None
    title_schema: Schema = Schema("PltTitle", [Field("titleString", 302, 0, 0), Field("dataExtBlob", 303, 0, 0),
                                               Field("root_id", 400, 0, 0), Field("fold_id", 400, 0, 0),
                                               Field("charact", 500, 0, 0), Field("Internals", 500, 0, 0)])
    title_payload: bytes = struct.pack("<I", 3) + b"a\nb" + struct.pack("<IQ", 0, 7)
    title_fields: dict[str, object] | None = read_plot_presentation(title_payload, 0, len(title_payload), title_schema)
    assert title_fields is not None and title_fields["titleString:1"] == "b" and title_fields["root_id"] == "7"
    circuit: DgsCircuit = DgsCircuit()
    series: PltDataseries = PltDataseries()
    series.ID = "1"
    series.curveTableVisible = [1.0, 0.0]
    series.curveVariableStore = ["m:u", ""]
    series.curveTableResultFile = ["9", None]
    series.harmonicStandard = "a\nb"
    circuit.pltdataseries.append(series)
    title: PltTitle = PltTitle()
    title.ID = "2"
    title.titleString = "Title\nother"
    circuit.plttitles.append(title)
    plot: PltLinebarplot = PltLinebarplot()
    plot.ID = "3"
    circuit.pltlinebarplots.append(plot)
    legend: PltLegend = PltLegend()
    legend.ID = "4"
    circuit.pltlegends.append(legend)
    destination: Path = tmp_path / "plot_series.dgs"
    circuit.write_dgs(str(destination))
    restored: DgsCircuit = DgsCircuit()
    restored.parse_dgs(str(destination))
    assert restored.pltdataseries[0].curveTableVisible == [1.0, 0.0]
    assert restored.pltdataseries[0].curveVariableStore == ["m:u", ""]
    assert restored.pltdataseries[0].curveTableResultFile == ["9", None]
    assert restored.pltdataseries[0].harmonicStandard == "a\nb" and restored.plttitles[0].titleString == "Title\nother"
    assert restored.pltlinebarplots[0].ID == "3" and restored.pltlegends[0].ID == "4"


def test_electrical_types_round_trip(tmp_path: Path) -> None:
    """Retain tap values, type metadata and electrical characteristic fields.

    :param tmp_path: Temporary directory for the DGS file.
    :return: None.
    """
    names: list[tuple[str, int]] = [("sectaps", 300), ("typemetadata_version", 302),
                                    ("typemetadata_key", 302), ("typemetadata_changeLog", 302), ("desc", 302),
                                    ("dataExtBlob", 303), ("root_id", 400), ("fold_id", 400),
                                    ("doc_id", 400), ("charact", 500)]
    schema: Schema = Schema("TypVtsec", [Field(name, kind, 0, 0) for name, kind in names])
    payload: bytes = struct.pack("<I2d", 2, 0.5, 1.0) + bytes(12) + struct.pack("<I", 3) + b"a\nb"
    payload += struct.pack("<IQQ", 0, 7, 8)
    decoded: dict[str, object] | None = read_electrical_type_data(payload, 0, len(payload), schema)
    assert decoded is not None and decoded["sectaps:0"] == 0.5 and decoded["sectaps:1"] == 1.0
    assert decoded["desc:1"] == "b" and decoded["root_id"] == "7" and decoded["doc_id"] == "8"
    assert read_electrical_type_data(payload, 0, len(payload) - 1, schema) is None
    assert read_electrical_type_data(struct.pack("<I", 0xffffffff) + payload[4:], 0, len(payload), schema) is None
    circuit: DgsCircuit = DgsCircuit()
    characteristic: ChaPol = ChaPol()
    characteristic.ID = "1"
    characteristic.a = 1.25
    characteristic.desc = "a\nb"
    circuit.chapols.append(characteristic)
    voltage_type: TypVtsec = TypVtsec()
    voltage_type.ID = "2"
    voltage_type.sectaps = [0.5, 1.0]
    voltage_type.doc_id = "8"
    circuit.typvtsecs.append(voltage_type)
    bar_type: TypBar = TypBar()
    bar_type.ID = "3"
    bar_type.uknom = 220.0
    bar_type.pStoch = "9"
    circuit.typbars.append(bar_type)
    destination: Path = tmp_path / "electrical_types.dgs"
    circuit.write_dgs(str(destination))
    restored: DgsCircuit = DgsCircuit()
    restored.parse_dgs(str(destination))
    assert restored.chapols[0].a == 1.25 and restored.chapols[0].desc == "a\nb"
    assert restored.typvtsecs[0].sectaps == [0.5, 1.0] and restored.typvtsecs[0].doc_id == "8"
    assert restored.typbars[0].uknom == 220.0 and restored.typbars[0].pStoch == "9"


def test_distance_fault_direction_round_trip(tmp_path: Path) -> None:
    """Retain distance, fault detector and directional settings with type links.

    :param tmp_path: Temporary directory for the DGS file.
    :return: None.
    """
    schema: Schema = Schema("RelSeldir", [Field("dataExtBlob", 303, 0, 0), Field("root_id", 400, 0, 0),
                                         Field("fold_id", 400, 0, 0), Field("typ_id", 400, 0, 0),
                                         Field("charact", 500, 0, 0)])
    payload: bytes = struct.pack("<IQQ", 0, 7, 8)
    assert read_relay_references(payload, 0, len(payload), schema, set()) == {"root_id": "7", "typ_id": "8"}
    assert read_relay_references(payload, 0, len(payload) - 1, schema, set()) is None
    circuit: DgsCircuit = DgsCircuit()
    distance: RelDispspoly = RelDispspoly()
    distance.ID = "1"
    distance.typ_id = "2"
    distance.Rtilt = 1.25
    circuit.reldispspolys.append(distance)
    distance_type: TypDispspoly = TypDispspoly()
    distance_type.ID = "2"
    distance_type.Ts = 0.5
    circuit.typdispspolys.append(distance_type)
    fault: RelFdetabb = RelFdetabb()
    fault.ID = "3"
    fault.typ_id = "4"
    fault.X1PE = 2.5
    circuit.relfdetabbs.append(fault)
    fault_type: TypFdetabb = TypFdetabb()
    fault_type.ID = "4"
    fault_type.rX1PE = "X1;PE"
    circuit.typfdetabbs.append(fault_type)
    directional: RelSeldir = RelSeldir()
    directional.ID = "5"
    directional.typ_id = "6"
    directional.phi = 30.0
    circuit.relseldirs.append(directional)
    directional_type: TypSeldir = TypSeldir()
    directional_type.ID = "6"
    directional_type.rphi = "phi"
    circuit.typseldirs.append(directional_type)
    destination: Path = tmp_path / "protection.dgs"
    circuit.write_dgs(str(destination))
    restored: DgsCircuit = DgsCircuit()
    restored.parse_dgs(str(destination))
    assert restored.reldispspolys[0].typ_id == "2" and restored.reldispspolys[0].Rtilt == 1.25
    assert restored.typdispspolys[0].Ts == 0.5 and restored.relfdetabbs[0].X1PE == 2.5
    assert restored.typfdetabbs[0].rX1PE == "X1;PE" and restored.relseldirs[0].typ_id == "6"
    assert restored.relseldirs[0].phi == 30.0 and restored.typseldirs[0].rphi == "phi"


def test_arrangement_states_and_round_trip(tmp_path: Path) -> None:
    """Decode ordered switch states and retain references in a DGS round-trip.

    :param tmp_path: Temporary directory for the DGS file.
    :return: None.
    """
    names: list[tuple[str, int]] = [("desc", 302), ("dataExtBlob", 303), ("root_id", 400),
                                    ("fold_id", 400), ("pSubstat", 400), ("pOpd", 402), ("charact", 500)]
    schema: Schema = Schema("IntRunarrange", [Field(name, kind, 0, 0) for name, kind in names])
    label: bytes = b"ElmCoup;on_off,i\nStaSwitch;on_off,i"
    payload: bytes = struct.pack("<I", 3) + b"a\nb" + struct.pack("<IQQiII", 0, 7, 8, -1, 100, len(label)) + label
    payload += struct.pack("<IQQ", 2, 9, 0) + struct.pack("<IHiIHi", 6, 0, 1, 6, 0, 0) + bytes(8)
    fields: dict[str, object] | None = read_arrangement_data(payload, 0, len(payload), schema)
    assert fields is not None and fields["pSubstat"] == "8" and fields["pOpd:0"] == "9"
    assert fields["pOpd:1"] == "" and fields["pOpd_on_off"] == [1, 0]
    assert read_arrangement_data(payload, 0, len(payload) - 1, schema) is None
    assert read_arrangement_data(payload.replace(label, b"X" * len(label)), 0, len(payload), schema) is None
    circuit: DgsCircuit = DgsCircuit()
    arrangement: IntRunarrange = IntRunarrange()
    arrangement.ID = "1"
    arrangement.desc = "a\nb"
    arrangement.pSubstat = "8"
    arrangement.pOpd = ["9", None]
    arrangement.pOpd_on_off = [1, 0]
    circuit.intrunarranges.append(arrangement)
    destination: Path = tmp_path / "arrangement.dgs"
    circuit.write_dgs(str(destination))
    restored: DgsCircuit = DgsCircuit()
    restored.parse_dgs(str(destination))
    assert restored.intrunarranges[0].desc == arrangement.desc and restored.intrunarranges[0].pOpd == ["9", None]
    assert not restored.intrunarranges[0].pOpd_on_off


def test_plot_data_and_round_trip(tmp_path: Path) -> None:
    """Preserve plot curve vectors, position, text and sparse references.

    :param tmp_path: Temporary directory for the DGS file.
    :return: None.
    """
    numeric: tuple[str, ...] = ("Color", "Style", "Width", "Height", "Brush", "dIsNom", "dValNom", "cIdx")
    texts: tuple[str, ...] = ("Variable", "Objectx", "Variablex", "userdesc", "descx", "fullLimits")
    references: tuple[str, ...] = ("ResFile", "funObj", "Elements", "pObjs")
    fields: list[Field] = [Field("Position", 202, 4, 0)]
    fields.extend(Field(name, 300, 0, 16) for name in numeric)
    fields.extend(Field(name, 302, 0, 0) for name in texts)
    fields.extend(Field(name, 400, 0, 0) for name in ("root_id", "fold_id", "typ_id", "pObjx", "vPath", "commonResults"))
    fields.extend(Field(name, 401, 0, 0) for name in references)
    fields.extend((Field("charact", 500, 0, 0), Field("Utils", 500, 0, 0)))
    schema: Schema = Schema("VisPlot", fields)
    payload: bytes = struct.pack("<4fI2d", 1, 2, 3, 4, 2, 5, 6) + bytes(28)
    payload += struct.pack("<I", 3) + b"P\nQ" + bytes(20)
    payload += struct.pack("<QQQQQIQQ", 7, 8, 0, 0, 0, 2, 9, 0) + bytes(12)
    decoded: dict[str, object] | None = read_plot_data(payload, 0, len(payload), schema)
    assert decoded is not None and decoded["Position:2"] == 3.0 and decoded["Color:1"] == 6.0
    assert decoded["Variable:1"] == "Q" and decoded["root_id"] == "7" and decoded["ResFile:0"] == "9"
    assert read_plot_data(payload, 0, len(payload) - 1, schema) is None
    circuit: DgsCircuit = DgsCircuit()
    plot: VisPlot = VisPlot()
    plot.ID = "1"
    plot.Position = [1.0, 2.0, 3.0, 4.0]
    plot.Color = [5.0, 6.0]
    plot.Variable = "P\nQ"
    plot.ResFile = ["9", None]
    circuit.visplots.append(plot)
    xy: VisXyplot = VisXyplot()
    xy.ID = "2"
    xy.Position = [0.0, 1.0, 2.0, 3.0]
    xy.x_min = [0.5]
    xy.xVar = "m:u"
    xy.pyObj = ["12", None]
    circuit.visxyplots.append(xy)
    destination: Path = tmp_path / "plots.dgs"
    circuit.write_dgs(str(destination))
    restored: DgsCircuit = DgsCircuit()
    restored.parse_dgs(str(destination))
    assert restored.visplots[0].Position == plot.Position and restored.visplots[0].Color == plot.Color
    assert restored.visplots[0].Variable == plot.Variable and restored.visplots[0].ResFile == ["9", None]
    assert restored.visxyplots[0].x_min == [0.5] and restored.visxyplots[0].xVar == "m:u"
    assert restored.visxyplots[0].pyObj == ["12", None]
    oversized: VisPlot = VisPlot.parse_line("1000000000;1000000000", {"Position:SIZEROW": 0, "Color:SIZEROW": 1})
    assert not oversized.Position and not oversized.Color
    sparse: VisPlot = VisPlot.parse_line("1", {"Color:999999999": 0})
    assert not sparse.Color
    fractional: VisPlot = VisPlot.parse_line("1000000000.5", {"Color:SIZEROW": 0})
    assert not fractional.Color


def test_plot_settings_round_trip(tmp_path: Path) -> None:
    """Preserve plot layout fields and validate their source-object tail.

    :param tmp_path: Temporary directory for the DGS file.
    :return: None.
    """
    schema: Schema = Schema("SetVilytaxis", [Field("dataExtBlob", 303, 0, 0), Field("root_id", 400, 0, 0),
                                             Field("fold_id", 400, 0, 0), Field("charact", 500, 0, 0)])
    payload: bytes = struct.pack("<IQ", 0, 7)
    assert read_relay_references(payload, 0, len(payload), schema, set()) == {"root_id": "7"}
    assert read_relay_references(payload, 0, len(payload) - 1, schema, set()) is None
    assert read_relay_references(b"\x01" + payload[1:], 0, len(payload), schema, set()) is None
    circuit: DgsCircuit = DgsCircuit()
    axis: SetVilytaxis = SetVilytaxis()
    axis.ID = "1"
    axis.fold_id = "4"
    axis.root_id = "7"
    axis.Ticks = 5
    axis.DistText = 1.5
    circuit.setvilytaxes.append(axis)
    plot: SetVilytplot = SetVilytplot()
    plot.ID = "2"
    plot.fold_id = "4"
    plot.ColorMain = 3
    circuit.setvilytplots.append(plot)
    value: SetVilytvalue = SetVilytvalue()
    value.ID = "3"
    value.Precision = 4
    circuit.setvilytvalues.append(value)
    destination: Path = tmp_path / "plot_settings.dgs"
    circuit.write_dgs(str(destination))
    restored: DgsCircuit = DgsCircuit()
    restored.parse_dgs(str(destination))
    assert restored.setvilytaxes[0].root_id == "7" and restored.setvilytaxes[0].fold_id == "4"
    assert restored.setvilytaxes[0].Ticks == 5 and restored.setvilytaxes[0].DistText == 1.5
    assert restored.setvilytplots[0].ColorMain == 3 and restored.setvilytvalues[0].Precision == 4


def test_external_reference_table() -> None:
    """Retain named and unnamed external references and reject truncated tables.

    :return: None.
    """
    schema: Schema = Schema("IntPrj", [Field("loc_name", 200, 80, 0)])
    path: bytes = "Database.IntFolder\\Red eléctrica.ElmNet".encode("utf-8")
    payload: bytes = struct.pack("<IQI", 1, 7, 3) + b"abc" + struct.pack("<IIQI", 0, 2, 8, len(path))
    payload += path + struct.pack("<QIII", 9, 0, 1, 6) + b"IntPrj"
    references: dict[str, str] | None = read_external_reference_table(payload, 0, {1: schema})
    assert references == {"8": path.decode("utf-8"), "9": ""}
    assert read_external_reference_table(payload[:-1], 0, {1: schema}) is None
    assert read_external_reference_table(struct.pack("<I", 0xffffffff) + payload[4:], 0, {1: schema}) is None


def test_result_references_and_round_trip(tmp_path: Path) -> None:
    """Preserve result references, empty slots and text while checking the trailer.

    :param tmp_path: Temporary directory for the DGS file.
    :return: None.
    """
    names: list[tuple[str, int]] = [("desc", 302), ("cases", 302), ("header", 302), ("f_name", 307),
                                    ("f_pcl", 307), ("dataExtBlob", 303), ("root_id", 400),
                                    ("fold_id", 400), ("pResElm", 400), ("pResElm2", 400),
                                    ("dbOdbcSettings", 400), ("pXObjs", 401), ("pObjs", 401),
                                    ("pObjects", 402), ("pXObjects", 402), ("charact", 500), ("contents", 500)]
    schema: Schema = Schema("ElmRes", [Field(name, kind, 0, 0) for name, kind in names])
    payload: bytes = struct.pack("<I", 3) + b"a\nb" + bytes(20) + struct.pack("<QQQQ", 7, 8, 0, 0)
    payload += struct.pack("<IQI", 1, 10, 0)
    payload += struct.pack("<iII", -1, 100, 1) + b"X" + struct.pack("<IQQ", 2, 9, 0) + bytes(16)
    payload += struct.pack("<iIII", -1, 100, 0, 0)
    fields: dict[str, object] | None = read_result_data(payload, 0, len(payload), schema)
    assert fields is not None and fields["desc:1"] == "b" and fields["pXObjs:0"] == "10"
    assert fields["pObjects_label"] == "X" and fields["pObjects:0"] == "9" and fields["pObjects:1"] == ""
    assert read_result_data(payload, 0, len(payload) - 1, schema) is None
    corrupted: bytes = payload[:-17] + b"\x01" + payload[-16:]
    assert read_result_data(corrupted, 0, len(corrupted), schema) is None
    circuit: DgsCircuit = DgsCircuit()
    result: ElmRes = ElmRes()
    result.ID = "1"
    result.desc = "a\nb"
    result.pXObjs = ["10"]
    result.pObjects = ["9", None]
    circuit.elmresults.append(result)
    destination: Path = tmp_path / "result.dgs"
    circuit.write_dgs(str(destination))
    restored: DgsCircuit = DgsCircuit()
    restored.parse_dgs(str(destination))
    assert restored.elmresults[0].desc == "a\nb" and restored.elmresults[0].pXObjs == ["10"]
    assert restored.elmresults[0].pObjects == ["9", None]


def test_outage_and_sampling_round_trip(tmp_path: Path) -> None:
    """Preserve outage state, sparse references, and sampling type links.

    :param tmp_path: Temporary directory for the DGS file.
    :return: None.
    """
    names: list[tuple[str, int]] = [("IntState", 300), ("dataExtBlob", 303), ("root_id", 400),
                                    ("fold_id", 400), ("pCase", 400), ("Elms", 401), ("Nodes", 401),
                                    ("Couplers", 401), ("CouplersClose", 401), ("Faults", 401),
                                    ("pSWSC", 401), ("charact", 500), ("contents", 500)]
    schema: Schema = Schema("ComOutage", [Field(name, kind, 0, 0) for name, kind in names])
    payload: bytes = struct.pack("<I2dIQQIQQ", 2, 1.0, 0.0, 0, 7, 8, 2, 9, 0)
    payload += struct.pack("<I", 1) + struct.pack("<Q", 10) + bytes(16)
    fields: dict[str, object] | None = read_outage_data(payload, 0, len(payload), schema)
    assert fields is not None and fields["root_id"] == "7" and fields["pCase"] == "8"
    assert fields["Elms:0"] == "9" and fields["Elms:1"] == "" and fields["Nodes:0"] == "10"
    assert read_outage_data(payload, 0, len(payload) - 1, schema) is None
    assert read_outage_data(struct.pack("<I", 0xffffffff) + payload[4:], 0, len(payload), schema) is None
    circuit: DgsCircuit = DgsCircuit()
    outage: ComOutage = ComOutage()
    outage.ID = "1"
    outage.pCase = "8"
    outage.IntState = [1.0, 0.0]
    outage.Elms = ["9", None]
    outage.Nodes = ["10"]
    circuit.comoutages.append(outage)
    sample: ElmSamp = ElmSamp()
    sample.ID = "2"
    sample.typ_id = "11"
    sample.nphase = 3
    circuit.elmsamps.append(sample)
    destination: Path = tmp_path / "outage.dgs"
    circuit.write_dgs(str(destination))
    restored: DgsCircuit = DgsCircuit()
    restored.parse_dgs(str(destination))
    assert restored.comoutages[0].IntState == [1.0, 0.0] and restored.comoutages[0].Elms == ["9", None]
    assert restored.comoutages[0].Nodes == ["10"] and restored.comoutages[0].pCase == "8"
    assert restored.elmsamps[0].typ_id == "11" and restored.elmsamps[0].nphase == 3


def test_differential_protection_round_trip(tmp_path: Path) -> None:
    """Retain differential and fault detector settings and their references.

    :param tmp_path: Temporary directory for the DGS file.
    :return: None.
    """
    names: list[tuple[str, int]] = [("dataExtBlob", 303), ("root_id", 400), ("fold_id", 400),
                                    ("pIref", 400), ("ptref", 400), ("charact", 500)]
    schema: Schema = Schema("TypBiasidiff", [Field(name, kind, 0, 0) for name, kind in names])
    payload: bytes = struct.pack("<IQQQ", 0, 7, 8, 9)
    assert read_relay_references(payload, 0, len(payload), schema, {7}) == {
        "root_id": "7", "pIref": "8", "ptref": "9"}
    assert read_relay_references(payload, 0, len(payload), schema, set()) == {
        "root_id": "7", "pIref": "8", "ptref": "9"}
    assert read_relay_references(payload, 0, len(payload) - 1, schema, {7}) is None
    circuit: DgsCircuit = DgsCircuit()
    differential: RelBiasidiff = RelBiasidiff()
    differential.ID = "1"
    differential.typ_id = "2"
    differential.Idiff = 1.25
    differential.root_id = "7"
    circuit.relbiasidiffs.append(differential)
    differential_type: TypBiasidiff = TypBiasidiff()
    differential_type.ID = "2"
    differential_type.pIref = "8"
    differential_type.ptref = "9"
    differential_type.rIdiff = "Idiff; setting"
    circuit.typbiasidiffs.append(differential_type)
    detector: RelFdetsie = RelFdetsie()
    detector.ID = "3"
    detector.typ_id = "4"
    detector.Ieg = 0.3
    circuit.relfdetsies.append(detector)
    detector_type: TypFdetsie = TypFdetsie()
    detector_type.ID = "4"
    detector_type.rIeg = "Ieg"
    circuit.typfdetsies.append(detector_type)
    destination: Path = tmp_path / "differential.dgs"
    circuit.write_dgs(str(destination))
    restored: DgsCircuit = DgsCircuit()
    restored.parse_dgs(str(destination))
    assert restored.relbiasidiffs[0].typ_id == "2" and restored.relbiasidiffs[0].Idiff == 1.25
    assert restored.relbiasidiffs[0].root_id == "7"
    assert restored.typbiasidiffs[0].pIref == "8" and restored.typbiasidiffs[0].rIdiff == "Idiff; setting"
    assert restored.relfdetsies[0].typ_id == "4" and restored.relfdetsies[0].Ieg == 0.3
    assert restored.typfdetsies[0].rIeg == "Ieg"


def test_recloser_fields_and_round_trip(tmp_path: Path) -> None:
    """Preserve recloser matrices, block names and source references.

    :param tmp_path: Temporary directory for the DGS file.
    :return: None.
    """
    names: list[tuple[str, int]] = [("ilogicpos", 301), ("blockid", 302), ("dataExtBlob", 303),
                                    ("root_id", 400), ("fold_id", 400), ("prefblock", 400), ("charact", 500)]
    schema: Schema = Schema("TypRecl", [Field(name, kind, 0, 0) for name, kind in names])
    payload: bytes = struct.pack("<II4dI", 2, 2, 4.0, 5.0, 6.0, 7.0, 8) + b"Z1\nZ2;X\n"
    payload += struct.pack("<IQQ", 0, 7, 9)
    decoded: dict[str, object] | None = read_recloser_data(payload, 0, len(payload), schema)
    assert decoded is not None and decoded["ilogicpos:1:0"] == 6.0
    assert decoded["blockid:1"] == "Z2;X" and decoded["prefblock"] == "9" and decoded["root_id"] == "7"
    assert read_recloser_data(payload, 0, len(payload) - 1, schema) is None
    assert read_recloser_data(struct.pack("<II", 0xffffffff, 2) + payload[8:], 0, len(payload), schema) is None
    relay_schema: Schema = Schema("RelRecl", [Field(name, kind, 0, 0) for name, kind in
                                               [("ilogic", 301), ("dataExtBlob", 303), ("root_id", 400),
                                                ("fold_id", 400), ("typ_id", 400), ("charact", 500)]])
    relay_payload: bytes = struct.pack("<II2dIQQ", 1, 2, 1.0, 2.0, 0, 0, 42)
    relay_fields: dict[str, object] | None = read_recloser_data(relay_payload, 0, len(relay_payload), relay_schema)
    assert relay_fields is not None and relay_fields["typ_id"] == "42" and relay_fields["ilogic:0:1"] == 2.0
    circuit: DgsCircuit = DgsCircuit()
    relay: RelRecl = RelRecl()
    relay.ID = "1"
    relay.typ_id = "42"
    relay.ilogic = [[1.0, 2.0], [3.0, 4.0]]
    circuit.relrecls.append(relay)
    relay_type: TypRecl = TypRecl()
    relay_type.ID = "42"
    relay_type.ilogicpos = [[4.0, 5.0], [6.0, 7.0]]
    relay_type.blockid = "Z1\nZ2;X\n"
    relay_type.prefblock = "9"
    circuit.typrecls.append(relay_type)
    destination: Path = tmp_path / "recloser.dgs"
    circuit.write_dgs(str(destination))
    restored: DgsCircuit = DgsCircuit()
    restored.parse_dgs(str(destination))
    assert restored.relrecls[0].ilogic == relay.ilogic and restored.relrecls[0].typ_id == "42"
    assert restored.typrecls[0].ilogicpos == relay_type.ilogicpos
    assert restored.typrecls[0].blockid == relay_type.blockid and restored.typrecls[0].prefblock == "9"


def test_selection_fields_and_round_trip(tmp_path: Path) -> None:
    """Preserve filter expressions and sparse monitor reference arrays.

    :param tmp_path: Temporary directory for the DGS file.
    :return: None.
    """
    names: list[tuple[str, int]] = [("root_id", 400), ("fold_id", 400), ("mon_ptrs", 401),
                                    ("charact", 500), ("contents", 500)]
    schema: Schema = Schema("IntMonsel", [Field(name, kind, 0, 0) for name, kind in names])
    payload: bytes = struct.pack("<QIQQQ", 7, 3, 8, 0, 9)
    fields: dict[str, object] | None = read_selection_data(payload, 0, len(payload), schema)
    assert fields == {"root_id": "7", "mon_ptrs:SIZEROW": 3, "mon_ptrs:0": "8",
                      "mon_ptrs:1": "", "mon_ptrs:2": "9"}
    assert read_selection_data(payload, 0, len(payload) - 1, schema) is None
    filter_names: list[tuple[str, int]] = [("objset", 302), ("expr", 302), ("sInFold", 302),
                                          ("ptrName", 302), ("dataExtBlob", 303), ("root_id", 400),
                                          ("fold_id", 400), ("pstart", 400), ("pGraphic", 400),
                                          ("cmpObj", 400), ("charact", 500), ("contents", 500)]
    filter_schema: Schema = Schema("SetFilt", [Field(name, kind, 0, 0) for name, kind in filter_names])
    expression: bytes = "{e:uknom=220}; ñ\nsecond".encode("utf-8")
    filter_payload: bytes = struct.pack("<I", 4) + b"*.Xx" + struct.pack("<I", len(expression)) + expression
    filter_payload += bytes(12) + struct.pack("<QQQQ", 0, 8, 0, 9)
    filter_fields: dict[str, object] | None = read_selection_data(filter_payload, 0, len(filter_payload), filter_schema)
    assert filter_fields is not None and filter_fields["expr:1"] == "second" and filter_fields["cmpObj"] == "9"
    assert read_selection_data(filter_payload, 0, len(filter_payload) - 1, filter_schema) is None
    circuit: DgsCircuit = DgsCircuit()
    selection: IntMonsel = IntMonsel()
    selection.ID = "1"
    selection.mon_ptrs = ["8", None, "9"]
    circuit.intmonsels.append(selection)
    filt: SetFilt = SetFilt()
    filt.ID = "2"
    filt.objset = "*.Xx"
    filt.expr = expression.decode("utf-8")
    filt.cmpObj = "9"
    circuit.setfilts.append(filt)
    selected: SetSelect = SetSelect()
    selected.ID = "3"
    selected.iused = 1
    circuit.setselects.append(selected)
    destination: Path = tmp_path / "selections.dgs"
    circuit.write_dgs(str(destination))
    restored: DgsCircuit = DgsCircuit()
    restored.parse_dgs(str(destination))
    assert restored.intmonsels[0].mon_ptrs == ["8", None, "9"]
    assert restored.setfilts[0].expr == filt.expr and restored.setfilts[0].cmpObj == "9"
    assert restored.setselects[0].iused == 1


def test_source_root_layout_and_round_trip(tmp_path: Path) -> None:
    """Retain variation source links and reject incomplete reference tails.

    :param tmp_path: Temporary directory for the DGS file.
    :return: None.
    """
    schema: Schema = Schema("RelFrq", [Field("dataExtBlob", 303, 0, 0), Field("root_id", 400, 0, 0),
                                     Field("fold_id", 400, 0, 0), Field("typ_id", 400, 0, 0),
                                     Field("charact", 500, 0, 0)])
    payload: bytes = struct.pack("<I", 3) + b"abc" + struct.pack("<QQ", 4566851, 9)
    assert read_source_root(payload, 0, len(payload), schema) == 4566851
    assert read_source_root(payload, 0, len(payload) - 1, schema) is None
    assert read_source_root(struct.pack("<I", 0xffffffff) + payload[4:], 0, len(payload), schema) is None
    fixed_schema: Schema = Schema("SetVitxt", [Field("root_id", 400, 0, 0), Field("fold_id", 400, 0, 0),
                                             Field("format", 400, 0, 0), Field("charact", 500, 0, 0)])
    assert read_source_root(struct.pack("<QQ", 7, 8), 0, 16, fixed_schema) == 7
    circuit: DgsCircuit = DgsCircuit()
    relay: RelFrq = RelFrq()
    relay.ID = "4566949"
    relay.root_id = "4566851"
    circuit.relfrqs.append(relay)
    destination: Path = tmp_path / "variation.dgs"
    circuit.write_dgs(str(destination))
    restored: DgsCircuit = DgsCircuit()
    restored.parse_dgs(str(destination))
    assert restored.relfrqs[0].root_id == "4566851"


def test_scheme_round_trip(tmp_path: Path) -> None:
    """Retain scheme ownership, affected objects and planning metadata.

    :param tmp_path: Temporary directory for the DGS file.
    :return: None.
    """
    circuit: DgsCircuit = DgsCircuit()
    scheme: IntScheme = IntScheme()
    scheme.ID = "1"
    scheme.iStartTime = 2 ** 60 + 3
    scheme.desc = "  historial; proyecto\nsegunda línea  "
    scheme.sRepres = "cambio de línea\n"
    circuit.intschemes.append(scheme)
    stage: IntSstage = IntSstage()
    stage.ID = "2"
    stage.fold_id = "1"
    stage.doc_id = "4"
    stage.InvCosts = 123.5
    stage.desc = "  etapa  "
    circuit.intsstages.append(stage)
    deletion: IntSdel = IntSdel()
    deletion.ID = "3"
    deletion.fold_id = "2"
    deletion.root_id = "4506726"
    circuit.intsdels.append(deletion)
    destination: Path = tmp_path / "schemes.dgs"
    circuit.write_dgs(str(destination))
    restored: DgsCircuit = DgsCircuit()
    restored.parse_dgs(str(destination))
    assert restored.intschemes[0].iStartTime == scheme.iStartTime
    assert restored.intschemes[0].desc == scheme.desc and restored.intschemes[0].sRepres == scheme.sRepres
    assert restored.intsstages[0].fold_id == "1" and restored.intsstages[0].doc_id == "4"
    assert restored.intsstages[0].InvCosts == 123.5 and restored.intsstages[0].desc == stage.desc
    assert restored.intsdels[0].fold_id == "2" and restored.intsdels[0].root_id == "4506726"


def test_scheme_fields() -> None:
    """Decode scheme roots and document references without requiring local targets.

    :return: None.
    """
    deletion_names: list[tuple[str, int]] = [("dataExtBlob", 303), ("root_id", 400), ("fold_id", 400),
                                             ("charact", 500)]
    deletion_schema: Schema = Schema("IntSdel", [Field(name, kind, 0, 0) for name, kind in deletion_names])
    deletion_payload: bytes = struct.pack("<IQ", 0, 4506726)
    assert read_scheme_data(deletion_payload, 0, len(deletion_payload), deletion_schema) == {"root_id": "4506726"}
    assert read_scheme_data(deletion_payload, 0, len(deletion_payload) - 1, deletion_schema) is None
    stage_names: list[tuple[str, int]] = [("desc", 302), ("dataExtBlob", 303), ("root_id", 400),
                                          ("fold_id", 400), ("doc_id", 400), ("charact", 500), ("contents", 500)]
    stage_schema: Schema = Schema("IntSstage", [Field(name, kind, 0, 0) for name, kind in stage_names])
    description: bytes = "etapa ñ".encode("utf-8")
    stage_payload: bytes = struct.pack("<I", len(description)) + description + struct.pack("<IQQ", 0, 7, 8)
    assert read_scheme_data(stage_payload, 0, len(stage_payload), stage_schema) == {
        "desc": "etapa ñ", "root_id": "7", "doc_id": "8"}
    assert read_scheme_data(stage_payload, 0, len(stage_payload) - 1, stage_schema) is None


def test_additional_protection_round_trip(tmp_path: Path) -> None:
    """Preserve protection settings, type links and characteristic slots.

    :param tmp_path: Temporary directory for the DGS file.
    :return: None.
    """
    circuit: DgsCircuit = DgsCircuit()
    characteristic: RelChar = RelChar()
    characteristic.ID = "1"
    characteristic.typ_id = "2"
    characteristic.pcharac = "3"
    characteristic.Ipset = 1.5
    circuit.relchars.append(characteristic)
    characteristic_type: TypChar = TypChar()
    characteristic_type.ID = "2"
    characteristic_type.pref = "4"
    characteristic_type.pcharac = [None, "3"]
    characteristic_type.prcharac = ["5"]
    circuit.typchars.append(characteristic_type)
    adapter: RelCtadapt = RelCtadapt()
    adapter.ID = "6"
    adapter.typ_id = "7"
    adapter.CTratio = 100.0
    circuit.relctadapts.append(adapter)
    adapter_type: TypCtadapt = TypCtadapt()
    adapter_type.ID = "7"
    adapter_type.prefblock = "8"
    adapter_type.rCTratio = "ratio"
    circuit.typctadapts.append(adapter_type)
    blocking: RelDisbl = RelDisbl()
    blocking.ID = "9"
    blocking.typ_id = "10"
    blocking.X = 0.5
    circuit.reldisbls.append(blocking)
    blocking_type: TypDisbl = TypDisbl()
    blocking_type.ID = "10"
    blocking_type.rX = "reactance"
    circuit.typdisbls.append(blocking_type)
    encroachment: RelDisloadenc = RelDisloadenc()
    encroachment.ID = "11"
    encroachment.typ_id = "12"
    encroachment.ZLF = 3.0
    circuit.reldisloadencs.append(encroachment)
    encroachment_type: TypDisloadenc = TypDisloadenc()
    encroachment_type.ID = "12"
    encroachment_type.rZLF = "reach"
    circuit.typdisloadencs.append(encroachment_type)
    destination: Path = tmp_path / "additional_protection.dgs"
    circuit.write_dgs(str(destination))
    restored: DgsCircuit = DgsCircuit()
    restored.parse_dgs(str(destination))
    assert restored.relchars[0].typ_id == "2" and restored.relchars[0].pcharac == "3"
    assert restored.relchars[0].Ipset == 1.5
    assert restored.typchars[0].pref == "4"
    assert restored.typchars[0].pcharac == [None, "3"] and restored.typchars[0].prcharac == ["5"]
    assert restored.relctadapts[0].typ_id == "7" and restored.relctadapts[0].CTratio == 100.0
    assert restored.typctadapts[0].prefblock == "8" and restored.typctadapts[0].rCTratio == "ratio"
    assert restored.reldisbls[0].typ_id == "10" and restored.reldisbls[0].X == 0.5
    assert restored.typdisbls[0].rX == "reactance"
    assert restored.reldisloadencs[0].typ_id == "12" and restored.reldisloadencs[0].ZLF == 3.0
    assert restored.typdisloadencs[0].rZLF == "reach"


def test_title_and_axis_round_trip(tmp_path: Path) -> None:
    """Retain title positions, settings links, paths and plot axis fields.

    :param tmp_path: Temporary directory for the DGS file.
    :return: None.
    """
    circuit: DgsCircuit = DgsCircuit()
    title: VisTitle = VisTitle()
    title.ID = "1"
    title.SetTit = "2"
    title.Position = [1.5, None, 3.25, 4.0]
    circuit.vistitles.append(title)
    settings: SetTitm = SetTitm()
    settings.ID = "2"
    settings.FileName = "  imágenes; título.bmp  "
    settings.tit_bmp = "  first\nsecond  "
    circuit.settitms.append(settings)
    axis: PltAxis = PltAxis()
    axis.ID = "3"
    axis.rangeMin = -2.5
    axis.rangeMax = 8.0
    axis.majorTickCount = 5
    circuit.pltaxes.append(axis)
    destination: Path = tmp_path / "title_axis.dgs"
    circuit.write_dgs(str(destination))
    restored: DgsCircuit = DgsCircuit()
    restored.parse_dgs(str(destination))
    assert restored.vistitles[0].Position == title.Position
    assert restored.vistitles[0].SetTit == "2"
    assert restored.settitms[0].FileName == settings.FileName
    assert restored.settitms[0].tit_bmp == settings.tit_bmp
    assert restored.pltaxes[0].rangeMin == -2.5
    assert restored.pltaxes[0].rangeMax == 8.0
    assert restored.pltaxes[0].majorTickCount == 5


def test_title_settings_fields() -> None:
    """Decode title bitmap text and a Windows-1252 image path safely.

    :return: None.
    """
    names: list[tuple[str, int]] = [("tit_bmp", 302), ("FileName", 307), ("dataExtBlob", 303),
                                    ("root_id", 400), ("fold_id", 400), ("charact", 500)]
    schema: Schema = Schema("SetTitm", [Field(name, kind, 0, 0) for name, kind in names])
    bitmap: bytes = "título".encode("utf-8")
    image_path: bytes = b"Mis im\xe1genes\\colbun.bmp"
    payload: bytes = (struct.pack("<I", len(bitmap)) + bitmap + struct.pack("<I", len(image_path)) + image_path
                      + struct.pack("<IQ", 0, 7))
    fields: dict[str, str] | None = read_title_settings(payload, 0, len(payload), schema, {7})
    assert fields == {"tit_bmp": "título", "FileName": "Mis imágenes\\colbun.bmp"}
    assert read_title_settings(payload, 0, len(payload) - 1, schema, {7}) is None
    assert read_title_settings(payload, 0, len(payload), schema, set()) is None


def test_dpl_round_trip(tmp_path: Path) -> None:
    """Retain script text, string-array cells and object-reference slots.

    :param tmp_path: Temporary directory for the DGS file.
    :return: None.
    """
    circuit: DgsCircuit = DgsCircuit()
    script: ComDpl = ComDpl()
    script.ID = "1"
    script.loc_name = "Cálculo"
    script.xScript = '  printf("x;y");\n\nreturn;  '
    script.xDesc = "  description \n"
    script.IntName = ["input", "", "  another name  "]
    script.IntExpr = ["first\nsecond", '"quoted; value"']
    script.obj_id = ["2", None, "3"]
    script.encScript = b"\x00\xff"
    circuit.comdpls.append(script)
    destination: Path = tmp_path / "scripts.dgs"
    circuit.write_dgs(str(destination))
    assert "Opaque PFD script data cannot be serialized" in str(circuit.logger)
    restored: DgsCircuit = DgsCircuit()
    restored.parse_dgs(str(destination))
    assert restored.comdpls[0].xScript == script.xScript
    assert restored.comdpls[0].xDesc == script.xDesc
    assert restored.comdpls[0].IntName == script.IntName
    assert restored.comdpls[0].IntExpr == script.IntExpr
    assert restored.comdpls[0].obj_id == script.obj_id
    assert restored.comdpls[0].encScript == bytes()


def test_dpl_fields() -> None:
    """Decode bounded script arrays, opaque blobs and references.

    :return: None.
    """
    texts: tuple[str, ...] = ("typemetadata_version", "typemetadata_key", "typemetadata_changeLog",
                              "xDesc", "xScript", "xNotes")
    arrays: tuple[str, ...] = ("obj_name", "obj_desc", "IntType", "IntName", "IntExpr", "IntUnit", "IntDesc",
                               "IntResType", "IntResName", "IntResExpr", "IntResDynModPar", "IntResUnit", "IntResDesc")
    fields: list[Field] = [Field(name, 302, 0, 0) for name in texts]
    fields.extend(Field(name, 306, 0, 0) for name in arrays)
    fields.extend((Field("encScript", 303, 0, 0), Field("encScriptExt", 303, 0, 0),
                   Field("dataExtBlob", 303, 0, 0), Field("root_id", 400, 0, 0), Field("fold_id", 400, 0, 0),
                   Field("script_id", 400, 0, 0), Field("sel_id", 400, 0, 0), Field("obj", 400, 0, 0),
                   Field("obj_id", 401, 0, 0), Field("charact", 500, 0, 0), Field("contents", 500, 0, 0)))
    schema: Schema = Schema("ComDpl", fields)
    script_text: bytes = "print(ñ)".encode("utf-8")
    payload: bytearray = bytearray(bytes(4 * 4) + struct.pack("<I", len(script_text)) + script_text + bytes(4))
    payload.extend(struct.pack("<II", 2, 3) + b"abc" + bytes(4))
    payload.extend(bytes(12 * 4))
    payload.extend(struct.pack("<I", 2) + b"\x00\xff" + bytes(8))
    payload.extend(struct.pack("<QQQQIQQ", 7, 8, 0, 0, 2, 0, 9))
    decoded: tuple[dict[str, object], tuple[bytes, bytes, bytes]] | None = read_dpl(
        bytes(payload), 0, len(payload), schema, {7})
    assert decoded is not None
    values: dict[str, object]
    blobs: tuple[bytes, bytes, bytes]
    values, blobs = decoded
    assert values["xScript"] == "print(ñ)"
    assert values["obj_name:SIZEROW"] == 2
    assert values["obj_name:0"] == "abc" and values["obj_name:1"] == ""
    assert values["script_id"] == "8" and values["obj_id:1"] == "9"
    assert blobs == (b"\x00\xff", b"", b"")
    assert read_dpl(bytes(payload), 0, len(payload) - 1, schema, {7}) is None
    assert read_dpl(bytes(payload), 0, len(payload), schema, set()) is None


def test_format_selection_round_trip(tmp_path: Path) -> None:
    """Preserve selected result formats, vector slots and selection text.

    :param tmp_path: Temporary directory for the DGS file.
    :return: None.
    """
    circuit: DgsCircuit = DgsCircuit()
    selection: IntFormsel = IntFormsel()
    selection.ID = "1"
    selection.otar_ldf_s = '  target; "quoted"\n second  '
    selection.form_ldf_s = ["5", None, "7"]
    selection.all_forms = [None, "5"]
    selection.form_s613_s = ["8"]
    circuit.intformsels.append(selection)
    destination: Path = tmp_path / "format_selection.dgs"
    circuit.write_dgs(str(destination))
    restored: DgsCircuit = DgsCircuit()
    restored.parse_dgs(str(destination))
    assert restored.intformsels[0].otar_ldf_s == selection.otar_ldf_s
    assert restored.intformsels[0].form_ldf_s == ["5", None, "7"]
    assert restored.intformsels[0].all_forms == [None, "5"]
    assert restored.intformsels[0].form_s613_s == ["8"]


def test_format_selection_fields() -> None:
    """Decode bounded selection strings and positional form references.

    :return: None.
    """
    texts: tuple[str, ...] = ("otar_bas_s", "otar_ldf_s", "otar_ldf_r", "otar_shc_s", "otar_shc_r",
                              "otar_pro_s", "otar_pro_r", "otar_hrm_s", "otar_hrm_r", "otar_rms_s",
                              "otar_rms_r", "otar_emt_r", "otar_opf_s", "otar_opf_r", "otar_shcf_s",
                              "otar_shcf_r", "otar_rel_s", "otar_sans_s", "otar_sans_r", "otar_s613_s")
    refs: tuple[str, ...] = ("form_bas_s", "form_ldf_s", "form_ldf_r", "form_shc_s", "form_shc_r",
                             "form_pro_s", "form_pro_r", "form_hrm_s", "form_hrm_r", "form_rms_s",
                             "form_rms_r", "form_emt_r", "form_opf_s", "form_opf_r", "form_shcf_s",
                             "form_shcf_r", "all_forms", "brc_forms", "nod_forms", "form_this",
                             "form_rel_s", "form_sans_s", "form_sans_r", "form_s613_s")
    fields: list[Field] = [Field(name, 302, 0, 0) for name in texts]
    fields.extend((Field("root_id", 400, 0, 0), Field("fold_id", 400, 0, 0)))
    fields.extend(Field(name, 401, 0, 0) for name in refs)
    fields.extend((Field("charact", 500, 0, 0), Field("contents", 500, 0, 0)))
    schema: Schema = Schema("IntFormsel", fields)
    label: bytes = "  energía ".encode("utf-8")
    payload: bytearray = bytearray(struct.pack("<I", len(label)) + label + bytes(19 * 4) + struct.pack("<Q", 7))
    payload.extend(struct.pack("<IQQ", 2, 0, 8))
    payload.extend(bytes(23 * 4))
    result: dict[str, object] | None = read_format_selection(bytes(payload), 0, len(payload), schema, {7})
    assert result is not None
    assert result["otar_bas_s"] == "  energía "
    assert result["form_bas_s:SIZEROW"] == 2
    assert result["form_bas_s:0"] == "" and result["form_bas_s:1"] == "8"
    assert read_format_selection(bytes(payload), 0, len(payload) - 1, schema, {7}) is None
    assert read_format_selection(bytes(payload), 0, len(payload), schema, set()) is None


def test_matrix_characteristic_round_trip(tmp_path: Path) -> None:
    """Retain matrix values, discrete scale references and spaced case labels.

    :param tmp_path: Temporary directory for the DGS file.
    :return: None.
    """
    circuit: DgsCircuit = DgsCircuit()
    scale: TriDisc = TriDisc()
    scale.ID = "1"
    scale.cases = "  0.0\n  2.5\n5.0"
    scale.desc = "Temperatura °C"
    circuit.tridiscs.append(scale)
    characteristic: ChaMat = ChaMat()
    characteristic.ID = "2"
    characteristic.scalecol = "1"
    characteristic.scalerow = "1"
    characteristic.matrix = [[0.339, 0.334], [0.327, 0.322]]
    characteristic.desc = "  values; by temperature  "
    circuit.chamats.append(characteristic)
    destination: Path = tmp_path / "matrix_characteristic.dgs"
    circuit.write_dgs(str(destination))
    restored: DgsCircuit = DgsCircuit()
    restored.parse_dgs(str(destination))
    assert restored.tridiscs[0].cases == scale.cases
    assert restored.tridiscs[0].desc == scale.desc
    assert restored.chamats[0].matrix == characteristic.matrix
    assert restored.chamats[0].scalecol == "1" and restored.chamats[0].scalerow == "1"
    assert restored.chamats[0].desc == characteristic.desc


def test_characteristic_scale_fields() -> None:
    """Decode matrix dimensions and both scale references with strict bounds.

    :return: None.
    """
    matrix_names: list[tuple[str, int]] = [("matrix", 301), ("typemetadata_version", 302),
                                            ("typemetadata_key", 302), ("typemetadata_changeLog", 302),
                                            ("desc", 302), ("root_id", 400), ("fold_id", 400),
                                            ("scalecol", 400), ("scalerow", 400), ("charact", 500)]
    schema: Schema = Schema("ChaMat", [Field(name, kind, 0, 0) for name, kind in matrix_names])
    payload: bytes = struct.pack("<II4dIIIIQQQ", 2, 2, 1.0, 2.0, 3.0, 4.0, 0, 0, 0, 0, 7, 8, 9)
    fields: dict[str, object] | None = read_characteristic_matrix(payload, 0, len(payload), schema, {7})
    assert fields is not None
    assert fields["matrix:1:0"] == 3.0
    assert fields["scalecol"] == "8" and fields["scalerow"] == "9"
    assert read_characteristic_matrix(payload, 0, len(payload) - 1, schema, {7}) is None
    assert read_characteristic_matrix(payload, 0, len(payload), schema, set()) is None
    scale_names: list[tuple[str, int]] = [("cases", 302), ("desc", 302), ("dataExtBlob", 303),
                                          ("root_id", 400), ("fold_id", 400), ("charact", 500)]
    scale_schema: Schema = Schema("TriDisc", [Field(name, kind, 0, 0) for name, kind in scale_names])
    cases: bytes = "  0.0\n  2.5\nñ".encode("utf-8")
    scale_payload: bytes = struct.pack("<I", len(cases)) + cases + struct.pack("<IIQ", 0, 0, 7)
    scale_fields: dict[str, str] | None = read_discrete_scale(scale_payload, 0, len(scale_payload), scale_schema, {7})
    assert scale_fields is not None and scale_fields["cases"] == "  0.0\n  2.5\nñ"
    assert read_discrete_scale(scale_payload, 0, len(scale_payload) - 1, scale_schema, {7}) is None


def test_directional_protection_round_trip(tmp_path: Path) -> None:
    """Preserve directional and impedance-polarization settings and type links.

    :param tmp_path: Temporary directory for the DGS file.
    :return: None.
    """
    circuit: DgsCircuit = DgsCircuit()
    directional: RelDir = RelDir()
    directional.ID = "1"
    directional.typ_id = "2"
    directional.mtau = 30.0
    circuit.reldirs.append(directional)
    directional_type: TypDir = TypDir()
    directional_type.ID = "2"
    directional_type.rmtau = "angle setting"
    circuit.typdirs.append(directional_type)
    distance: RelDisdir = RelDisdir()
    distance.ID = "3"
    distance.typ_id = "4"
    distance.phi = 45.0
    circuit.reldisdirs.append(distance)
    distance_type: TypDisdir = TypDisdir()
    distance_type.ID = "4"
    distance_type.rphi = "distance angle"
    circuit.typdisdirs.append(distance_type)
    polarization: RelZpol = RelZpol()
    polarization.ID = "5"
    polarization.typ_id = "6"
    polarization.k0 = 0.5
    circuit.relzpols.append(polarization)
    polarization_type: TypZpol = TypZpol()
    polarization_type.ID = "6"
    polarization_type.rk0 = "zero sequence"
    circuit.typzpols.append(polarization_type)
    destination: Path = tmp_path / "directional.dgs"
    circuit.write_dgs(str(destination))
    restored: DgsCircuit = DgsCircuit()
    restored.parse_dgs(str(destination))
    assert restored.reldirs[0].typ_id == "2" and restored.reldirs[0].mtau == 30.0
    assert restored.typdirs[0].rmtau == "angle setting"
    assert restored.reldisdirs[0].typ_id == "4" and restored.reldisdirs[0].phi == 45.0
    assert restored.typdisdirs[0].rphi == "distance angle"
    assert restored.relzpols[0].typ_id == "6" and restored.relzpols[0].k0 == 0.5
    assert restored.typzpols[0].rk0 == "zero sequence"


def test_visibility_round_trip(tmp_path: Path) -> None:
    """Retain diagram visibility settings, background path and priority vectors.

    :param tmp_path: Temporary directory for the DGS file.
    :return: None.
    """
    circuit: DgsCircuit = DgsCircuit()
    visibility: SetLevelvis = SetLevelvis()
    visibility.ID = "1"
    visibility.iMapProvider = 2
    visibility.sBackFilNam = "  mapa; fondo.png  "
    visibility.rPrioCols = [118.0, None, 177.0]
    visibility.rPrioScals = [1.0, 2.0]
    circuit.setlevelvis_settings.append(visibility)
    window: IntWdt = IntWdt()
    window.ID = "2"
    window.loc_name = "NavigationPane"
    window.f_name = "  pane; window  "
    window.isplit = 0.5
    circuit.intwdts.append(window)
    page_format: SetFormat = SetFormat()
    page_format.ID = "3"
    page_format.iSizeX = 420
    page_format.iTop = 15
    circuit.setformats.append(page_format)
    destination: Path = tmp_path / "visibility.dgs"
    circuit.write_dgs(str(destination))
    restored: DgsCircuit = DgsCircuit()
    restored.parse_dgs(str(destination))
    assert restored.setlevelvis_settings[0].iMapProvider == 2
    assert restored.setlevelvis_settings[0].sBackFilNam == visibility.sBackFilNam
    assert restored.setlevelvis_settings[0].rPrioCols == [118.0, None, 177.0]
    assert restored.setlevelvis_settings[0].rPrioScals == [1.0, 2.0]
    assert restored.intwdts[0].f_name == window.f_name
    assert restored.intwdts[0].isplit == 0.5
    assert restored.setformats[0].iSizeX == 420
    assert restored.setformats[0].iTop == 15


def test_visibility_fields() -> None:
    """Decode bounded priority vectors and length-prefixed path data.

    :return: None.
    """
    names: list[tuple[str, int]] = [("rPrioCols", 300), ("rPrioScals", 300), ("sBackFilNam", 307),
                                    ("dataExtBlob", 303), ("root_id", 400), ("fold_id", 400),
                                    ("charact", 500), ("Internals", 500)]
    schema: Schema = Schema("SetLevelvis", [Field(name, kind, 0, 0) for name, kind in names])
    payload: bytes = struct.pack("<I2dIdIIQ", 2, 118.0, 139.0, 1, 1.0, 0, 0, 7)
    fields: dict[str, object] | None = read_level_visibility(payload, 0, len(payload), schema, {7})
    assert fields is not None
    assert fields["rPrioCols:1"] == 139.0
    assert fields["rPrioScals:0"] == 1.0
    assert read_level_visibility(payload, 0, len(payload) - 1, schema, {7}) is None
    assert read_level_visibility(payload, 0, len(payload), schema, set()) is None
    with_path: bytes = payload[:-16] + struct.pack("<I", 4) + b"pane" + payload[-12:]
    path_fields: dict[str, object] | None = read_level_visibility(with_path, 0, len(with_path), schema, {7})
    assert path_fields is not None and path_fields["sBackFilNam"] == "pane"
    oversized: bytes = payload[:-16] + struct.pack("<I", 0xffffffff) + payload[-12:]
    assert read_level_visibility(oversized, 0, len(oversized), schema, {7}) is None
    window_names: list[tuple[str, int]] = [("f_name", 307), ("dataExtBlob", 303), ("root_id", 400),
                                           ("fold_id", 400), ("charact", 500)]
    window_schema: Schema = Schema("IntWdt", [Field(name, kind, 0, 0) for name, kind in window_names])
    window_payload: bytes = struct.pack("<I", 4) + b"pane" + struct.pack("<IQ", 0, 7)
    assert read_window_path(window_payload, 0, len(window_payload), window_schema, {7}) == "pane"
    assert read_window_path(window_payload, 0, len(window_payload) - 1, window_schema, {7}) is None
    assert read_window_path(window_payload, 0, len(window_payload), window_schema, set()) is None
    assert read_window_path(struct.pack("<I", 0xffffffff) + window_payload[4:],
                            0, len(window_payload), window_schema, {7}) is None
    drawing_names: list[tuple[str, int]] = [("dataExtBlob", 303), ("root_id", 400),
                                            ("fold_id", 400), ("charact", 500)]
    drawing_schema: Schema = Schema("SetFormat", [Field(name, kind, 0, 0) for name, kind in drawing_names])
    drawing_payload: bytes = struct.pack("<IQ", 0, 7)
    assert validate_empty_extension(drawing_payload, 0, len(drawing_payload), drawing_schema, {7})
    assert not validate_empty_extension(drawing_payload, 0, len(drawing_payload) - 1, drawing_schema, {7})
    assert not validate_empty_extension(drawing_payload, 0, len(drawing_payload), drawing_schema, set())


def test_dip_logic_round_trip(tmp_path: Path) -> None:
    """Retain logic expression lines and ordered relay outputs.

    :param tmp_path: Temporary directory for the DGS file.
    :return: None.
    """
    circuit: DgsCircuit = DgsCircuit()
    logic_type: TypLogdip = TypLogdip()
    logic_type.ID = "1"
    logic_type.sInput = "y1,y2"
    logic_type.sDefLogic = '  trip = y1; "quoted"\n  output = y2  '
    logic_type.prefblock1 = "4"
    circuit.typlogdips.append(logic_type)
    logic: RelLogdip = RelLogdip()
    logic.ID = "2"
    logic.typ_id = "1"
    logic.iout = [1.0, None]
    logic.pSwitch = [None, "3"]
    logic.sLogic = "first\n  second  "
    circuit.rellogdips.append(logic)
    destination: Path = tmp_path / "dip_logic.dgs"
    circuit.write_dgs(str(destination))
    restored: DgsCircuit = DgsCircuit()
    restored.parse_dgs(str(destination))
    assert restored.typlogdips[0].sDefLogic == logic_type.sDefLogic
    assert restored.typlogdips[0].sInput == "y1,y2"
    assert restored.typlogdips[0].prefblock1 == "4"
    assert restored.rellogdips[0].typ_id == "1"
    assert restored.rellogdips[0].iout == [1.0, None]
    assert restored.rellogdips[0].pSwitch == [None, "3"]
    assert restored.rellogdips[0].sLogic == logic.sLogic


def test_dip_logic_fields() -> None:
    """Decode logic text, outputs and references with bounded lengths.

    :return: None.
    """
    names: list[tuple[str, int]] = [("iout", 300), ("sTripsig", 302), ("sLogic", 302),
                                    ("dataExtBlob", 303), ("root_id", 400), ("fold_id", 400),
                                    ("typ_id", 400), ("pSwitch", 401), ("charact", 500)]
    schema: Schema = Schema("RelLogdip", [Field(name, kind, 0, 0) for name, kind in names])
    expression: bytes = "  y = ñ ".encode("utf-8")
    payload: bytes = (struct.pack("<IdII", 1, 1.0, 0, len(expression)) + expression
                      + struct.pack("<IQQIQQ", 0, 7, 8, 2, 0, 9))
    fields: dict[str, object] | None = read_dip_logic(payload, 0, len(payload), schema, {7, 8})
    assert fields is not None
    assert fields["sLogic"] == "  y = ñ "
    assert fields["iout:0"] == 1.0
    assert fields["typ_id"] == "8"
    assert fields["pSwitch:0"] == "" and fields["pSwitch:1"] == "9"
    assert read_dip_logic(payload, 0, len(payload) - 1, schema, {7, 8}) is None
    assert read_dip_logic(payload, 0, len(payload), schema, {8}) is None
    type_names: list[tuple[str, int]] = [("sInput", 302), ("sOutput", 302), ("sOutTrip", 302),
                                         ("sDefLogic", 302), ("dataExtBlob", 303), ("root_id", 400),
                                         ("fold_id", 400), ("prefblock1", 400), ("prefblock2", 400),
                                         ("charact", 500)]
    type_schema: Schema = Schema("TypLogdip", [Field(name, kind, 0, 0) for name, kind in type_names])
    type_payload: bytes = (struct.pack("<I", len(expression)) + expression + bytes(12)
                           + struct.pack("<IQQQ", 0, 7, 8, 9))
    type_fields: dict[str, object] | None = read_dip_logic(type_payload, 0, len(type_payload), type_schema, {7})
    assert type_fields is not None
    assert type_fields["sInput"] == "  y = ñ "
    assert type_fields["prefblock1"] == "8" and type_fields["prefblock2"] == "9"


def test_event_round_trip(tmp_path: Path) -> None:
    """Retain scheduled event ownership, field types and folder description.

    :param tmp_path: Temporary directory for the DGS file.
    :return: None.
    """
    source: DgsCircuit = DgsCircuit()
    folder: IntEvt = IntEvt()
    folder.ID = "10"
    folder.loc_name = "Events"
    folder.fold_id = "1"
    folder.desc = "  first line\nsecond line  "
    source.intevts.append(folder)
    source.simulation_event_folders.update({"10", "11"})
    source.event_folder_parents.update({"10": "1", "11": "2"})
    fields: dict[str, str] = {"ID": "20", "fold_id": "10", "loc_name": "Load; event ", "p_target": "30",
                              "time": "2.5", "dP": "-10", "iopt_type": "0"}
    types: dict[str, str] = {"ID": "a:40", "fold_id": "p", "loc_name": "a:80", "p_target": "p",
                             "time": "r", "dP": "r", "iopt_type": "i"}
    source.events.append(DgsEventDeclaration(DgsEventKind.Load, fields, field_types=types))
    source.events.append(DgsEventDeclaration(DgsEventKind.Parameter,
                                              {"ID": "21", "fold_id": "11", "variable": "gain", "value": "2"}))
    source.events.append(DgsEventDeclaration(DgsEventKind.Generator,
                                              {"ID": "23", "fold_id": "10", "powerChange": "1"}))
    source.events.append(DgsEventDeclaration(DgsEventKind.Outage,
                                              {"ID": "24", "fold_id": "10", "i_what": "1", "p_target": "30"}))
    source.events.append(DgsEventDeclaration(DgsEventKind.ShortCircuit,
                                              {"ID": "25", "fold_id": "10", "R_f": "0.1", "i_shc": "2"}))
    source.events.append(DgsEventDeclaration(DgsEventKind.Load, {"ID": "22"}, origin=DgsEventOrigin.Dsl))
    destination: Path = tmp_path / "events.dgs"
    source.write_dgs(str(destination))
    restored: DgsCircuit = DgsCircuit()
    restored.parse_dgs(str(destination))
    assert restored.simulation_event_folders == {"10", "11"}
    assert restored.event_folder_parents == {"10": "1", "11": "2"}
    restored_folders: dict[str, IntEvt] = {item.ID: item for item in restored.intevts}
    assert restored_folders["10"].desc == folder.desc
    assert len(restored.events) == 5
    restored_events: dict[str, DgsEventDeclaration] = {item.fields["ID"]: item for item in restored.events}
    assert all(restored_events["20"].fields[name] == value for name, value in fields.items())
    assert all(restored_events["20"].field_types[name] == value for name, value in types.items())
    assert restored_events["21"].fields["value"] == "2"
    assert restored_events["23"].field_types["powerChange"] == "i"
    assert restored_events["24"].kind == DgsEventKind.Outage
    assert restored_events["24"].field_types["i_what"] == "i"
    assert restored_events["25"].kind == DgsEventKind.ShortCircuit
    assert restored_events["25"].field_types["R_f"] == "r"


def test_event_reference_fields() -> None:
    """Decode event targets and reject truncated or shifted layouts.

    :return: None.
    """
    schema: Schema = Schema("EvtLod", [Field("root_id", 400, 0, 0), Field("fold_id", 400, 0, 8),
                                      Field("p_target", 400, 0, 16), Field("p_from", 400, 0, 24),
                                      Field("charact", 500, 0, 32), Field("contents", 500, 0, 40)])
    payload: bytes = struct.pack("<QQQ", 7, 8, 9)
    assert read_fixed_references(payload, 0, len(payload), schema, {7}) == {"p_target": "8", "p_from": "9"}
    assert read_fixed_references(payload, 0, len(payload), Schema("EvtOutage", schema.fields), {7}) == {
        "p_target": "8", "p_from": "9"}
    assert read_fixed_references(payload, 0, len(payload), Schema("EvtShc", schema.fields), {7}) == {
        "p_target": "8", "p_from": "9"}
    assert read_fixed_references(payload, 0, len(payload) - 1, schema, {7}) is None
    assert read_fixed_references(payload, 0, len(payload), schema, set()) is None
    folder_schema: Schema = Schema("IntEvt", [Field("desc", 302, 0, 0), Field("dataExtBlob", 303, 0, 8),
                                             Field("root_id", 400, 0, 40), Field("fold_id", 400, 0, 48),
                                             Field("charact", 500, 0, 56), Field("contents", 500, 0, 64)])
    description: bytes = "Energía".encode("utf-8")
    folder_payload: bytes = struct.pack("<I", len(description)) + description + struct.pack("<IQ", 0, 7)
    assert read_event_folder(folder_payload, 0, len(folder_payload), folder_schema, {7}) == "Energía"
    assert read_event_folder(folder_payload, 0, len(folder_payload) - 1, folder_schema, {7}) is None
    assert read_event_folder(folder_payload, 0, len(folder_payload), folder_schema, set()) is None


def test_distance_and_fault_protection_round_trip(tmp_path: Path) -> None:
    """Preserve distance and fault-detection settings and their type references.

    :param tmp_path: Temporary directory for the DGS file.
    :return: None.
    """
    source: DgsCircuit = DgsCircuit()
    mho: RelDismho = RelDismho()
    mho.ID = "1"
    mho.typ_id = "2"
    mho.Zm = 3.5
    source.reldismhos.append(mho)
    mho_type: TypDismho = TypDismho()
    mho_type.ID = "2"
    mho_type.rZm = "mho reach"
    mho_type.prefblock = "3"
    source.typdismhos.append(mho_type)
    polygon: RelDispoly = RelDispoly()
    polygon.ID = "4"
    polygon.typ_id = "5"
    polygon.Xmax = 6.5
    source.reldispolys.append(polygon)
    polygon_type: TypDispoly = TypDispoly()
    polygon_type.ID = "5"
    polygon_type.rXmax = "maximum reach"
    source.typdispolys.append(polygon_type)
    detector: RelFdetect = RelFdetect()
    detector.ID = "6"
    detector.typ_id = "7"
    detector.Ip2 = 1.5
    source.relfdetects.append(detector)
    detector_type: TypFdetect = TypFdetect()
    detector_type.ID = "7"
    detector_type.rIp2 = "current threshold"
    source.typfdetects.append(detector_type)
    destination: Path = tmp_path / "distance_protection.dgs"
    source.write_dgs(str(destination))
    restored: DgsCircuit = DgsCircuit()
    restored.parse_dgs(str(destination))
    assert restored.reldismhos[0].typ_id == "2" and restored.reldismhos[0].Zm == 3.5
    assert restored.typdismhos[0].rZm == "mho reach" and restored.typdismhos[0].prefblock == "3"
    assert restored.reldispolys[0].typ_id == "5" and restored.reldispolys[0].Xmax == 6.5
    assert restored.typdispolys[0].rXmax == "maximum reach"
    assert restored.relfdetects[0].typ_id == "7" and restored.relfdetects[0].Ip2 == 1.5
    assert restored.typfdetects[0].rIp2 == "current threshold"


def test_relay_type_fields() -> None:
    """Decode relay metadata, type references and sparse ordered vectors.

    :return: None.
    """
    names: list[tuple[str, int]] = [
        ("typemetadata_version", 302), ("typemetadata_key", 302), ("typemetadata_changeLog", 302),
        ("sCopyright", 302), ("desc", 302), ("dataExtBlob", 303), ("root_id", 400), ("fold_id", 400),
        ("typ_id", 400), ("doc_id", 400), ("pblk", 401), ("ptyp", 401), ("charact", 500), ("contents", 500),
    ]
    schema: Schema = Schema("TypRelay", [Field(name, kind, 0, 0) for name, kind in names])
    description: bytes = "relé".encode("utf-8")
    payload: bytes = (bytes(16) + struct.pack("<I", len(description)) + description
                      + struct.pack("<IQQQIQQIQ", 0, 7, 8, 0, 2, 0, 9, 1, 10))
    fields: dict[str, object] | None = read_relay_type(payload, 0, len(payload), schema, {7, 8})
    assert fields is not None
    assert fields["desc"] == "relé"
    assert fields["typ_id"] == "8"
    assert fields["pblk:0"] == ""
    assert fields["pblk:1"] == "9"
    assert fields["ptyp:0"] == "10"
    assert read_relay_type(payload, 0, len(payload) - 1, schema, {7, 8}) is None
    assert read_relay_type(payload, 0, len(payload), schema, {8}) is None


def test_overcurrent_characteristic_fields() -> None:
    """Decode a characteristic matrix and compare a native DGS curve.

    :return: None.
    """
    names: list[tuple[str, int]] = [
        ("vmat", 301), ("typemetadata_version", 302), ("typemetadata_key", 302),
        ("typemetadata_changeLog", 302), ("expr", 302), ("dataExtBlob", 303),
        ("root_id", 400), ("fold_id", 400), ("charact", 500),
    ]
    schema: Schema = Schema("TypChatoc", [Field(name, kind, 0, 0) for name, kind in names])
    expression: bytes = "curva ñ".encode("utf-8")
    payload: bytes = (struct.pack("<II4d", 2, 2, 1.0, 2.0, 3.0, 4.0) + bytes(12)
                      + struct.pack("<I", len(expression)) + expression + struct.pack("<IQ", 0, 7))
    fields: dict[str, object] | None = read_characteristic_matrix(payload, 0, len(payload), schema, {7})
    assert fields is not None
    assert fields["vmat:SIZEROW"] == 2
    assert fields["vmat:1:0"] == 3.0
    assert fields["expr"] == "curva ñ"
    assert read_characteristic_matrix(payload, 0, len(payload) - 1, schema, {7}) is None
    assert read_characteristic_matrix(payload, 0, len(payload), schema, set()) is None
    assert read_characteristic_matrix(struct.pack("<I", 0xffffffff) + payload[4:], 0, len(payload), schema, {7}) is None

    # The vendor export supplies an independent IEC curve and expression.
    source: Path = Path(__file__).parents[2] / "src" / "tests" / "data" / "grids" / "DGS" / "COES_dgs.dgs"
    header: dict[str, int] = dict()
    with source.open(encoding="utf-8") as stream:
        for line in stream:
            if line.startswith("$$TypChatoc;"):
                columns: list[str] = line.strip().split(";")[1:]
                header = {column.split("(", 1)[0]: index for index, column in enumerate(columns)}
            elif header and ";IEC Normal inverse;" in line:
                native: TypChatoc = TypChatoc.parse_line(line, header)
                assert native.vmat == [[0.14], [0.02], [1.0]]
                assert native.expr == "(((Tp*14)-5)/9)*((0.0086/(pow(Ip,0.02)-1))+0.0185)"
                break
            else:
                pass
        else:
            assert False, "Native IEC characteristic not found"


def test_graphic_layer_fields() -> None:
    """Decode layer vectors, UTF-8 annotations and bounded references.

    :return: None.
    """
    names: list[tuple[str, int]] = [
        ("loadGenPrioColsR", 300), ("loadGenPrioScalsR", 300), ("multiMapLayerConfStr", 302),
        ("annotationElementsStr", 302), ("localMapCatalogFile", 307), ("backgroundImageFile", 307),
        ("sObjs", 303), ("root_id", 400), ("fold_id", 400), ("filterPtr", 400),
        ("mapProviderUrl", 400), ("pIntGrfnet", 400), ("charact", 500), ("contents", 500),
    ]
    schema: Schema = Schema("IntGrflayer", [Field(name, kind, 0, 0) for name, kind in names])
    annotation: bytes = "S/E Peñón".encode("utf-8")
    payload: bytes = (struct.pack("<I2dIdI", 2, 118.0, 139.0, 1, 1.0, 0)
                      + struct.pack("<I", len(annotation)) + annotation
                      + struct.pack("<I", 4) + b"pane" + bytes(8) + struct.pack("<QQQQ", 7, 8, 0, 9))
    fields: dict[str, object] | None = read_graphic_layer(payload, 0, len(payload), schema, {7, 8, 9})
    assert fields is not None
    assert fields["loadGenPrioColsR:SIZEROW"] == 2
    assert fields["loadGenPrioColsR:1"] == 139.0
    assert fields["loadGenPrioScalsR:0"] == 1.0
    assert fields["annotationElementsStr"] == "S/E Peñón"
    assert fields["localMapCatalogFile"] == "pane"
    assert fields["filterPtr"] == "8"
    assert fields["pIntGrfnet"] == "9"
    assert read_graphic_layer(payload, 0, len(payload) - 1, schema, {7, 8, 9}) is None
    assert read_graphic_layer(payload, 0, len(payload), schema, {8, 9}) is None
    assert read_graphic_layer(struct.pack("<I", 0xffffffff) + payload[4:], 0, len(payload), schema, {7}) is None


def test_overcurrent_reference_fields() -> None:
    """Decode scalar and vector references with bounded lengths.

    :return: None.
    """
    schema: Schema = Schema("TypToc", [Field("dataExtBlob", 303, 0, 0), Field("root_id", 400, 0, 0),
                                      Field("fold_id", 400, 0, 0), Field("pIref", 400, 0, 0),
                                      Field("pcharac", 401, 0, 0), Field("prcharac", 401, 0, 0),
                                      Field("charact", 500, 0, 0)])
    payload: bytes = struct.pack("<IQQIQQIQ", 0, 7, 8, 2, 0, 9, 1, 10)
    fields: dict[str, object] | None = read_relay_references(payload, 0, len(payload), schema, {7, 8})
    assert fields is not None
    assert fields["pIref"] == "8"
    assert fields["pcharac:SIZEROW"] == 2
    assert fields["pcharac:0"] == ""
    assert fields["pcharac:1"] == "9"
    assert fields["prcharac:0"] == "10"
    assert read_relay_references(payload, 0, len(payload) - 1, schema, {7, 8}) is None
    assert read_relay_references(payload, 0, len(payload) + 1, schema, {7, 8}) is None
    assert read_relay_references(payload, 0, len(payload), schema, set()) is None
    char_schema: Schema = Schema("TypChar", [Field("dataExtBlob", 303, 0, 0), Field("root_id", 400, 0, 0),
                                              Field("fold_id", 400, 0, 0), Field("pref", 400, 0, 0),
                                              Field("pcharac", 401, 0, 0), Field("prcharac", 401, 0, 0),
                                              Field("charact", 500, 0, 0)])
    char_fields: dict[str, object] | None = read_relay_references(payload, 0, len(payload), char_schema, {7, 8})
    assert char_fields is not None and char_fields["pref"] == "8" and char_fields["pcharac:1"] == "9"
    relay_schema: Schema = Schema("RelMeasure", [Field("dataExtBlob", 303, 0, 0), Field("root_id", 400, 0, 0),
                                                Field("fold_id", 400, 0, 0), Field("typ_id", 400, 0, 0),
                                                Field("charact", 500, 0, 0)])
    relay_payload: bytes = struct.pack("<IQQ", 0, 7, 9)
    relay_fields: dict[str, object] | None = read_relay_references(
        relay_payload, 0, len(relay_payload), relay_schema, {7, 9})
    assert relay_fields == {"typ_id": "9"}
    assert read_relay_references(relay_payload, 0, len(relay_payload) - 1, relay_schema, {7, 9}) is None
    distance_schema: Schema = Schema("TypDismho", [Field("dataExtBlob", 303, 0, 0), Field("root_id", 400, 0, 0),
                                                   Field("fold_id", 400, 0, 0), Field("prefblock", 400, 0, 0),
                                                   Field("charact", 500, 0, 0)])
    assert read_relay_references(relay_payload, 0, len(relay_payload), distance_schema, {7, 9}) == {"prefblock": "9"}
    directional_schema: Schema = Schema("RelZpol", relay_schema.fields)
    assert read_relay_references(relay_payload, 0, len(relay_payload), directional_schema, {7, 9}) == {"typ_id": "9"}
