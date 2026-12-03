"""Record how PowerFactory handles the two GB gov_GOV valves that start above A1U.

Runs on VM100 with PowerFactory 2024. The GB DGS is uploaded with the job and
imported into a new project, ``VeraGrid GB governor DGS 20261202``; a later run
reuses that project instead of importing again. On it the job runs load flow,
RMS initialisation and a flat 0.1 s RMS simulation twice: with the DGS's own A1U
(1.1) and with A1U = 1.2 on both governors. The first variant leaves A1U as
imported; the second sets 1.2 and restores the original values afterwards.
"""
import csv
import importlib
import json
import os
import sys
import time
import traceback
from pathlib import Path
from typing import Any

# Generator and governor names as they appear in the GB DGS export.
UNITS: tuple[tuple[str, str, str], ...] = (
    ("4362", "Z23 Other", "Z24 GOV OTHER"),
    ("4387", "Z27 Storage", "Z30 GOV PUMP_S"),
)
# Position of A1U in ElmDsl.params (WG..PN, V2B, V2A, A1U, V1B, V1A). The DGS row
# starts with params:SIZEROW, so its 15th number is params[13].
A1U_INDEX: int = 13
# Valve limits to compare, and the RMS run length (s): TL = 0.3 s, so 3 s shows the settled shortfall.
A1U_VALUES: tuple[float, ...] = (1.2,)
SIM_SECONDS: float = 0.1
SYM_SIGNALS: tuple[str, ...] = ("m:P:bus1", "s:pt", "s:xspeed", "s:sgnn", "s:cosn", "s:pgt")
GOV_SIGNALS: tuple[str, ...] = ("s:xhpv", "s:xiv", "s:xR", "s:xL", "s:SG", "s:cosn", "s:speed", "s:pt",
                                 "s:CM", "s:speed_ref", "s:M", "s:M1", "s:M2", "s:M3", "s:P1", "s:P2",
                                 "s:W0", "s:W1", "s:W2", "s:a1", "s:a2", "s:b2", "s:o1", "s:o11", "s:o13",
                                 "s:o18", "s:yi", "s:yi1", "s:yi2", "s:yi3", "s:yi4", "s:yi10")
# Block-reference attributes that carry the parent's parameter names into each macro.
BLKREF_ATTRIBUTES: tuple[str, ...] = ("sParams", "sUpLimPar", "sLowLimPar", "sStates", "sIntern", "param", "state", "cdisName")
GOVERNOR_DEFINITION: str = "gov_GOV"
# Machine-side signals recorded at initialisation for the device-by-device comparison.
MACHINE_SIGNALS: tuple[str, ...] = ("m:P:bus1", "m:Q:bus1", "m:u1", "m:phiu1", "s:xspeed", "s:phi", "s:pt", "s:pgt",
                                    "s:ve", "s:ut", "s:psie", "s:psiD", "s:psix", "s:psiQ", "s:xme", "s:xmt", "s:cosn")


PROJECT_NAME: str = "VeraGrid GB governor DGS 20261202b"
# An earlier run of this job saved frames switched off by mistake into this project.
BROKEN_PROJECT_NAME: str = "VeraGrid GB governor DGS 20261202"
# Q (Mvar) of the two West Coast HVDC terminals in the original load flow, by zone folder.
HVDC_Q_MVAR: dict[str, float] = {"Zone 18": -880.0, "Zone 25": -904.0}
# Replacement for the tqs = 0 that PowerFactory 2024 rejects (s).
TQS_SMALL: float = 0.001
# ComLdf options recorded before and after the reactive-limit change.
LDF_OPTIONS: tuple[str, ...] = ("iopt_net", "iopt_lim", "iopt_at", "iopt_asht", "iopt_plim", "iopt_pq", "iopt_stamode", "errlf", "erreq")
DGS_NAME: str = "gb_reduced_complete_static_dynamic.dgs"
START: float = time.perf_counter()


def log(message: str) -> None:
    """Print one progress line immediately, so a timeout still shows the last step.

    :param message: Step description.
    :return: None.
    """
    print(f"[{time.perf_counter() - START:7.1f} s] {message}", flush=True)


def find_dgs() -> Path:
    """Locate the uploaded GB DGS inside the job folder.

    :return: Absolute path of the DGS.
    """
    matches: list[Path] = sorted(Path(".").resolve().rglob(DGS_NAME))
    if len(matches) == 0:
        raise RuntimeError(DGS_NAME + " was not uploaded with the job")
    else:
        return matches[0]


def import_project(app: Any, report: dict[str, Any]) -> Any:
    """Import the uploaded GB DGS into a fresh project.

    :param app: PowerFactory application.
    :param report: Report receiving the import details.
    :return: The GB project.
    """
    user: Any = app.GetCurrentUser()
    before: dict[str, Any] = dict((item.loc_name, item) for item in user.GetContents("*.IntPrj"))
    # Every run imports afresh, so no change from an earlier run carries over.
    for name in (BROKEN_PROJECT_NAME, PROJECT_NAME):
        previous: Any = before.get(name, None)
        if previous is not None:
            report.setdefault("deleted_projects", list()).append(name)
            previous.Delete()
            log("deleted " + name)
        else:
            pass
    before = dict((item.loc_name, item) for item in user.GetContents("*.IntPrj"))
    dgs: Path = find_dgs()
    log("importing " + str(dgs))
    command: Any = user.CreateObject("ComImport", "VeraGrid GB DGS import")
    # ComImport takes the file in fFile and the folder that receives the new project in targpath.
    command.fFile = str(dgs)
    command.targpath = user
    report["import_attributes"] = dict(fFile=command.fFile, targpath=str(command.targpath))
    report["import_code"] = command.Execute()
    command.Delete()
    log("import code " + str(report["import_code"]))
    created: list[Any] = [item for item in user.GetContents("*.IntPrj") if item.loc_name not in before]
    report["import_created"] = [item.loc_name for item in created]
    if len(created) == 1:
        created[0].SetAttribute("loc_name", PROJECT_NAME)
        return created[0]
    else:
        report["import_messages"] = app.GetOutputWindow().GetContent()[-40:]
        raise RuntimeError("DGS import created " + str(len(created)) + " projects")


def read_value(obj: Any, variable: str) -> Any:
    """Read a result or state variable, or None while PowerFactory has no value for it.

    :param obj: PowerFactory object.
    :param variable: Variable name such as m:P:bus1 or s:xhpv.
    :return: The value, or None.
    """
    try:
        return obj.GetAttribute(variable)
    except AttributeError:
        return None


def read_dgs_tables(dgs: Path) -> dict[str, list[dict[str, str]]]:
    """Read every table of a DGS file as rows keyed by column name.

    :param dgs: The uploaded DGS file.
    :return: Table name to its rows.
    """
    tables: dict[str, list[dict[str, str]]] = dict()
    header: list[str] = list()
    table: str = ""
    for line in dgs.read_text(encoding="latin-1").splitlines():
        if line.startswith("$$"):
            fields: list[str] = line[2:].split(";")
            table = fields[0]
            header = [field.split("(")[0] for field in fields[1:]]
            tables[table] = list()
        elif table != "" and line.strip() != "" and not line.startswith("*"):
            tables[table].append(dict(zip(header, [cell.strip() for cell in line.split(";")])))
        else:
            pass
    return tables


def rebind_model_parameters(app: Any, tables: dict[str, list[dict[str, str]]]) -> dict[str, Any]:
    """Re-link every ElmDsl to its definition and write the DGS values by name.

    After the PowerFactory 2024 import each ElmDsl holds its DGS values but an
    empty parameterNames, so its model sees every parameter as 0. Setting the
    type again makes PowerFactory rebuild the names from the definition, whose
    order can differ from the DGS (gov_GOV: TR,F,R,... instead of WG,TG,...),
    so the values are then written name by name.

    :param app: PowerFactory application.
    :param tables: DGS tables from read_dgs_tables.
    :return: Counts and per-model details of the rebinding.
    """
    folders: dict[str, str] = dict()
    for rows in tables.values():
        for row in rows:
            if "FID" in row and "loc_name" in row:
                folders[row["FID"]] = row["loc_name"]
            else:
                pass
    # (frame folder name, model name) -> parameter name -> DGS value.
    dgs_values: dict[tuple[str, str], dict[str, float]] = dict()
    for row in tables.get("ElmDsl", list()):
        names: list[str] = [name for name in row.get("parameterNames", "").split(",") if name != ""]
        values: dict[str, float] = dict()
        for index, name in enumerate(names):
            cell: str = row.get("params:" + str(index), "")
            values[name] = float(cell) if cell != "" else 0.0
        dgs_values[(folders.get(row.get("fold_id", ""), ""), row.get("loc_name", ""))] = values
    report: dict[str, Any] = dict(rebound=0, reordered=list(), unnamed_after=list(), missing_in_dgs=list())
    for model in app.GetCalcRelevantObjects("*.ElmDsl"):
        key: tuple[str, str] = (model.GetParent().loc_name, model.loc_name)
        values = dgs_values.get(key, None)
        if values is None or model.typ_id is None:
            report["missing_in_dgs"].append(model.GetFullName())
        else:
            definition: Any = model.typ_id
            model.typ_id = None
            model.typ_id = definition
            raw: Any = read_value(model, "parameterNames")
            joined: str = raw if isinstance(raw, str) else ",".join(raw or list())
            names = [name for name in joined.split(",") if name != ""]
            if len(names) == 0:
                report["unnamed_after"].append(model.GetFullName())
            else:
                model.params = [values.get(name, 0.0) for name in names]
                report["rebound"] += 1
                if names != list(values.keys()):
                    report["reordered"].append(dict(model=model.GetFullName(), pf=names, dgs=list(values.keys())))
                else:
                    pass
    return report


def governor_state(app: Any, units: list[tuple[str, Any, Any]]) -> dict[str, Any]:
    """Initialise RMS and read each governor's names, parameters and signals.

    :param app: PowerFactory application.
    :param units: (DGS id, generator, governor) triples.
    :return: Init code, messages about the governors and their values.
    """
    app.ClearOutputWindow()
    init: Any = app.GetFromStudyCase("ComInc")
    init.iopt_sim = "rms"
    state: dict[str, Any] = dict(inc_code=init.Execute(), units=dict())
    messages: list[str] = list(app.GetOutputWindow().GetContent())
    state["governor_messages"] = [line for line in messages if "GOV OTHER" in line or "GOV PUMP_S" in line]
    state["message_count"] = len(messages)
    state["limit_warnings"] = len([line for line in messages if "exceeds lower limit" in line])
    for uid, sym, dsl in units:
        values: dict[str, Any] = dict(parameterNames=read_value(dsl, "parameterNames"), params=list(dsl.params))
        for variable in GOV_SIGNALS:
            values[variable] = read_value(dsl, variable)
        values["sym s:pt"] = read_value(sym, "s:pt")
        values["sym m:P:bus1"] = read_value(sym, "m:P:bus1")
        state["units"][uid] = values
    return state


def dead_machines_from_dgs(dgs: Path) -> set[tuple[str, str]]:
    """Read which machines the original load flow left out, from the DGS itself.

    A machine is out when the DGS marks it out of service or stores no load-flow
    result for it (m:P:bus1 empty), which is how PowerFactory 2025 exported it.

    :param dgs: The uploaded DGS file.
    :return: (zone folder name, machine name) pairs.
    """
    names: dict[str, str] = dict()
    machines: list[dict[str, str]] = list()
    header: list[str] = list()
    table: str = ""
    for line in dgs.read_text(encoding="latin-1").splitlines():
        if line.startswith("$$"):
            fields: list[str] = line[2:].split(";")
            table = fields[0]
            header = [field.split("(")[0] for field in fields[1:]]
        elif table != "" and line.strip() != "" and not line.startswith("*"):
            row: dict[str, str] = dict(zip(header, [cell.strip() for cell in line.split(";")]))
            if "FID" in row and "loc_name" in row:
                names[row["FID"]] = row["loc_name"]
            else:
                pass
            if table in ("ElmSym", "ElmGenstat", "ElmPvsys"):
                machines.append(row)
            else:
                pass
        else:
            pass
    dead: set[tuple[str, str]] = set()
    for row in machines:
        if row.get("outserv", "0") == "1" or row.get("m:P:bus1", "") == "":
            dead.add((names.get(row.get("fold_id", ""), ""), row.get("loc_name", "")))
        else:
            pass
    return dead


def dump_definition(app: Any, project: Any, name: str) -> dict[str, Any]:
    """Record how PowerFactory 2024 holds one imported block diagram.

    The governor sub-blocks warn that TR, PN, WC, TG, TL, TC and WG are below
    their lower limit 0, although the ElmDsl holds positive values. This dump
    shows which parameter names each block reference passes to its macro, how
    the signals connect, and what the definition's own check reports.

    :param app: PowerFactory application.
    :param project: Active project.
    :param name: Block definition name.
    :return: References, signals and check output of every definition with that name.
    """
    found: list[dict[str, Any]] = list()
    for definition in project.GetContents("*.BlkDef", 1):
        if definition.loc_name == name:
            entry: dict[str, Any] = dict(full_name=definition.GetFullName(), references=list(), signals=list())
            for attribute in ("sParams", "sUpLimPar", "sLowLimPar", "sInput", "sOutput", "sStates", "sIntern", "sAddEquat"):
                entry[attribute] = read_value(definition, attribute)
            for reference in definition.GetContents("*.BlkRef"):
                values: dict[str, Any] = dict(loc_name=reference.loc_name, typ=str(reference.typ_id.loc_name) if reference.typ_id is not None else None)
                for attribute in BLKREF_ATTRIBUTES:
                    values[attribute] = read_value(reference, attribute)
                entry["references"].append(values)
            for signal in definition.GetContents("*.BlkSig"):
                source: Any = read_value(signal, "pnodfrom")
                target: Any = read_value(signal, "pnodto")
                entry["signals"].append(dict(name=signal.loc_name,
                                             source=source.loc_name if source is not None else None,
                                             target=target.loc_name if target is not None else None))
            app.ClearOutputWindow()
            try:
                entry["check_code"] = definition.Check()
            except AttributeError as error:
                entry["check_code"] = "no Check(): " + str(error)
            entry["check_messages"] = app.GetOutputWindow().GetContent()
            found.append(entry)
        else:
            pass
    return dict(name=name, definitions=found)


def dump_initial_states(app: Any, path: Path) -> int:
    """Write the initial value of every machine signal and controller state and output.

    Each controller row names the machine of its frame, so the values can be
    matched with VeraGrid's starting vector device by device.

    :param app: PowerFactory application, right after a successful ComInc.
    :param path: CSV file to write.
    :return: Number of rows written.
    """
    rows: list[tuple[Any, ...]] = list()
    for class_name in ("ElmSym", "ElmGenstat", "ElmSvs", "ElmLod"):
        for element in app.GetCalcRelevantObjects("*." + class_name):
            for variable in MACHINE_SIGNALS:
                value: Any = read_value(element, variable)
                if value is not None:
                    rows.append((class_name, element.loc_name, element.loc_name, element.GetParent().loc_name, variable, value))
                else:
                    pass
    for model in app.GetCalcRelevantObjects("*.ElmDsl"):
        frame: Any = model.GetParent()
        machines: list[str] = [item.loc_name for item in (read_value(frame, "pelm") or list())
                               if item is not None and item.GetClassName() in ("ElmSym", "ElmGenstat", "ElmSvs", "ElmPvsys")]
        machine: str = machines[0] if len(machines) > 0 else ""
        definition: Any = model.typ_id
        names: list[str] = list()
        for attribute in ("sStates", "sOutput"):
            for group in (read_value(definition, attribute) or list()) if definition is not None else list():
                names.extend([name.strip() for name in str(group).split(",") if name.strip() != ""])
        for name in names:
            value = read_value(model, "s:" + name)
            rows.append(("ElmDsl", model.loc_name, machine, frame.GetParent().loc_name, "s:" + name, value))
    with path.open("w", newline="") as stream:
        writer: Any = csv.writer(stream)
        writer.writerow(("class", "name", "machine", "zone", "variable", "value"))
        writer.writerows(rows)
    return len(rows)


def run_variant(app: Any, label: str, a1u: float | None, units: list[tuple[str, Any, Any]], output: Path) -> dict[str, Any]:
    """Run load flow, initialisation and a flat simulation for one A1U value.

    :param app: PowerFactory application.
    :param label: Variant name used for the CSV file.
    :param a1u: A1U value to set on both governors, or None to keep the project's.
    :param units: (DGS id, generator, governor) triples.
    :param output: Output folder.
    :return: Return codes, initial states and messages of the variant.
    """
    row: dict[str, Any] = dict(label=label, a1u=a1u, units=dict())
    for uid, sym, dsl in units:
        params: list[float] = list(dsl.params)
        if a1u is not None:
            params[A1U_INDEX] = a1u
            dsl.params = params
        else:
            pass
        row["units"][uid] = dict(params=list(dsl.params))
    result: Any = app.GetFromStudyCase("ElmRes")
    result.Clear()
    columns: list[tuple[str, Any, str]] = list()
    for uid, sym, dsl in units:
        for variable in SYM_SIGNALS:
            columns.append((uid + " " + variable, sym, variable))
        for variable in GOV_SIGNALS:
            columns.append((uid + " " + variable, dsl, variable))
    for name, obj, variable in columns:
        result.AddVariable(obj, variable)
    app.ClearOutputWindow()
    load_flow: Any = app.GetFromStudyCase("ComLdf")
    row["lf_code"] = load_flow.Execute()
    init: Any = app.GetFromStudyCase("ComInc")
    init.iopt_sim = "rms"
    init.tstart = 0.0
    init.p_resvar = result
    row["inc_code"] = init.Execute() if row["lf_code"] == 0 else None
    if row["inc_code"] == 0:
        row["initial_rows"] = dump_initial_states(app, output / (label + "_initial_states.csv"))
    else:
        row["initial_rows"] = 0
    for uid, sym, dsl in units:
        initial: dict[str, Any] = dict()
        for variable in SYM_SIGNALS:
            initial[variable] = read_value(sym, variable)
        for variable in GOV_SIGNALS:
            initial[variable] = read_value(dsl, variable)
        row["units"][uid]["initial"] = initial
    if row["inc_code"] == 0:
        sim: Any = app.GetFromStudyCase("ComSim")
        sim.tstop = SIM_SECONDS
        row["sim_code"] = sim.Execute()
        app.ResLoadData(result)
        indices: list[int] = [app.ResGetIndex(result, obj, variable) for name, obj, variable in columns]
        row["indices"] = indices
        count: int = app.ResGetValueCount(result, 0)
        row["samples"] = count
        with (output / (label + "_powerfactory.csv")).open("w", newline="") as stream:
            writer: Any = csv.writer(stream)
            writer.writerow(["time_s"] + [name for name, obj, variable in columns])
            for index in range(count):
                values: list[Any] = [app.ResGetData(result, index, -1)[1]]
                for column in indices:
                    values.append(app.ResGetData(result, index, column)[1] if column >= 0 else None)
                writer.writerow(values)
        app.ResReleaseData(result)
    else:
        row["sim_code"] = None
    row["messages"] = app.GetOutputWindow().GetContent()
    return row


def main() -> None:
    """Import or reuse the GB project, run both variants and write the results.

    :return: None.
    """
    log("starting PowerFactory 2024")
    root: Path = Path(r"C:\Program Files\DIgSILENT\PowerFactory 2024")
    dll: Any = os.add_dll_directory(str(root))
    sys.path.insert(0, str(root / "Python/3.12"))
    powerfactory: Any = importlib.import_module("powerfactory")
    app: Any = powerfactory.GetApplicationExt("PC")
    log("PowerFactory started")
    previous_project: Any = app.GetActiveProject()
    previous_case: Any = app.GetActiveStudyCase()
    output: Path = Path("output")
    output.mkdir(exist_ok=True)
    report: dict[str, Any] = dict(variants=list())
    try:
        project: Any = import_project(app, report)
        project.Activate()
        case: Any = app.GetActiveStudyCase()
        if case is None:
            case = project.GetContents("*.IntCase", 1)[0]
            case.Activate()
        else:
            pass
        report["study_case"] = case.loc_name
        log("project active, study case " + case.loc_name)
        # The DGS carries no Q(P) curve, so the two HVDC terminals imported with
        # av_mode=qpchar cannot run a load flow. Hold the Q their curve gave in the
        # original PowerFactory 2025 load flow (m:Q:bus1 in the DGS) instead.
        report["hvdc_constq"] = list()
        for genstat in app.GetCalcRelevantObjects("*.ElmGenstat"):
            full_name: str = genstat.GetFullName()
            zone: str = next((name for name in HVDC_Q_MVAR if "\\" + name + ".ElmSubstat\\" in full_name), "")
            if genstat.loc_name == "West Coast HVDC" and zone != "":
                genstat.av_mode = "constq"
                genstat.qgini = HVDC_Q_MVAR[zone]
                report["hvdc_constq"].append(dict(name=full_name, av_mode=genstat.av_mode, qgini=genstat.qgini))
            else:
                pass
        log("HVDC terminals held at recorded Q: " + str(len(report["hvdc_constq"])))
        # PowerFactory 2024 rejects tqs = 0, which the 2025 export uses on every
        # machine type to mean "no q-axis transient winding" (VeraGrid reads it so).
        # A tiny tqs instead adds a winding faster than the subtransient one, so
        # make those types salient-pole, whose q axis has only the subtransient
        # winding; tqs is then unused and only has to pass the type check.
        report["tqs_fixed"] = list()
        for machine_type in app.GetProjectFolder("equip").GetContents("*.TypSym", 1):
            if machine_type.tqs <= 0.0:
                rotor_before: Any = read_value(machine_type, "iturbo")
                machine_type.tqs = TQS_SMALL
                machine_type.iturbo = 0
                report["tqs_fixed"].append(dict(name=machine_type.loc_name, iturbo_before=rotor_before,
                                                iturbo_now=read_value(machine_type, "iturbo")))
            else:
                pass
        log("TypSym made salient-pole for tqs = 0: " + str(len(report["tqs_fixed"])) + ", first: " + str(report["tqs_fixed"][:1]))
        # The DGS holds avr_AVR's interface but not its block diagram, so the one
        # AVR that uses it (Z01 AVR Hydro) cannot initialise. avr_AVR_wPSSinput is
        # the same model plus a PSS input upss initialised to 0; in a frame without
        # a PSS slot that input stays 0, so it stands in for avr_AVR.
        report["avr_retyped"] = list()
        definitions: list[Any] = list(project.GetContents("*.BlkDef", 1))
        replacement: Any = next((item for item in definitions if item.loc_name == "avr_AVR_wPSSinput"), None)
        for model in app.GetCalcRelevantObjects("*.ElmDsl"):
            if model.typ_id is not None and model.typ_id.loc_name == "avr_AVR" and replacement is not None:
                model.typ_id = replacement
                report["avr_retyped"].append(model.GetFullName())
            else:
                pass
        log("AVRs moved from avr_AVR to avr_AVR_wPSSinput: " + str(len(report["avr_retyped"])))
        # PowerFactory 2025 exports the PV plants as ElmGenstat, but the PV frame
        # type's Generator slot still filters ElmPvsys*, so 2024 leaves that slot
        # empty. Accept ElmGenstat in the slot and put each plant's generator back.
        report["pv_slots"] = dict(filters=list(), assigned=list(), missing=list())
        pv_slots: list[Any] = list()
        for slot in project.GetContents("*.BlkSlot", 1):
            if slot.loc_name == "Generator" and read_value(slot, "filtmod") == "ElmPvsys*":
                slot.filtmod = "ElmGenstat*"
                pv_slots.append(slot)
                report["pv_slots"]["filters"].append(slot.GetFullName())
            else:
                pass
        for frame in app.GetCalcRelevantObjects("*.ElmComp"):
            slots: list[Any] = list(read_value(frame, "pblk") or list())
            index: int = next((i for i, slot in enumerate(slots) if slot in pv_slots), -1)
            if index >= 0:
                solar: list[Any] = [item for item in frame.GetParent().GetContents("*.ElmGenstat")
                                    if item.loc_name.endswith(" Solar")]
                if len(solar) == 1:
                    elements: list[Any] = list(frame.pelm)
                    elements[index] = solar[0]
                    frame.pelm = elements
                    report["pv_slots"]["assigned"].append(frame.GetFullName())
                else:
                    report["pv_slots"]["missing"].append(frame.GetFullName() + " candidates=" + str(len(solar)))
            else:
                pass
        log("PV slot filters widened: " + str(len(report["pv_slots"]["filters"])) + ", generators assigned: "
            + str(len(report["pv_slots"]["assigned"])) + ", missing: " + str(len(report["pv_slots"]["missing"])))
        # Frames whose machine the original case left out of the load flow keep their
        # controllers in service, which PowerFactory 2024 cannot initialise. Take those
        # frames and their controllers out; the machine is outside the calculation.
        dead: set[tuple[str, str]] = dead_machines_from_dgs(find_dgs())
        report["dead_machines_in_dgs"] = len(dead)
        report["frames_out"] = list()
        # Decide every frame before switching any off.
        frames_to_switch_off: list[tuple[Any, list[Any]]] = list()
        for frame in app.GetCalcRelevantObjects("*.ElmComp"):
            elements = [item for item in (read_value(frame, "pelm") or list()) if item is not None]
            machines: list[Any] = [item for item in elements if item.GetClassName() in ("ElmSym", "ElmGenstat", "ElmPvsys")]
            if len(machines) > 0 and all((item.GetParent().loc_name, item.loc_name) in dead for item in machines):
                frames_to_switch_off.append((frame, elements))
            else:
                pass
        for frame, elements in frames_to_switch_off:
            frame.outserv = 1
            for item in elements:
                if item.GetClassName() == "ElmDsl":
                    item.outserv = 1
                else:
                    pass
            report["frames_out"].append(frame.GetFullName())
        log("frames taken out with their out-of-service machine: " + str(len(report["frames_out"])))
        # Load flow once and record every terminal and machine, to compare with
        # the original PowerFactory 2025 results stored in the DGS.
        load_flow: Any = app.GetFromStudyCase("ComLdf")
        # The DGS does not carry study-case settings. The original load flow kept
        # machines at their reactive limits (c:i_qlim = 1 in the DGS), so enable that.
        report["ldf_options_as_imported"] = dict((name, read_value(load_flow, name)) for name in LDF_OPTIONS)
        load_flow.iopt_lim = 1
        report["ldf_options_used"] = dict((name, read_value(load_flow, name)) for name in LDF_OPTIONS)
        # Run the check load flow twice, with the imported tolerances and with tight
        # ones, so the comparison with the DGS shows how much is solver tolerance.
        for label, node_error_kva, equation_error_percent in (("default", None, None), ("tight", 1e-4, 1e-5)):
            if node_error_kva is not None:
                load_flow.errlf = node_error_kva
                load_flow.erreq = equation_error_percent
            else:
                pass
            report["check_lf_code_" + label] = load_flow.Execute()
            report["ldf_options_" + label] = dict((name, read_value(load_flow, name)) for name in LDF_OPTIONS)
            suffix: str = "" if label == "default" else "_tight"
            with (output / ("load_flow_powerfactory2024" + suffix + ".csv")).open("w", newline="") as stream:
                writer: Any = csv.writer(stream)
                writer.writerow(("class", "name", "full_name", "u_pu", "phi_deg", "p_mw", "q_mvar"))
                for terminal in app.GetCalcRelevantObjects("*.ElmTerm"):
                    writer.writerow(("ElmTerm", terminal.loc_name, terminal.GetFullName(),
                                     read_value(terminal, "m:u"), read_value(terminal, "m:phiu"), None, None))
                for class_name in ("ElmSym", "ElmGenstat"):
                    for machine in app.GetCalcRelevantObjects("*." + class_name):
                        writer.writerow((class_name, machine.loc_name, machine.GetFullName(), None, None,
                                         read_value(machine, "m:P:bus1"), read_value(machine, "m:Q:bus1")))
        report["check_lf_code"] = report["check_lf_code_tight"]
        log("check load flow code " + str(report["check_lf_code"]) + ", results written")
        # Flat runs: remove the case's own events.
        events: Any = app.GetFromStudyCase("IntEvt")
        for old_event in events.GetContents():
            old_event.Delete()
        relevant_syms: list[Any] = list(app.GetCalcRelevantObjects("*.ElmSym"))
        relevant_dsls: list[Any] = list(app.GetCalcRelevantObjects("*.ElmDsl"))
        units: list[tuple[str, Any, Any]] = list()
        for uid, sym_name, dsl_name in UNITS:
            sym: Any = next((item for item in relevant_syms if item.loc_name == sym_name), None)
            dsl: Any = next((item for item in relevant_dsls if item.loc_name == dsl_name), None)
            report[uid] = dict(sym_in_calculation=sym is not None, gov_in_calculation=dsl is not None)
            if sym is not None and dsl is not None:
                report[uid]["sgn"] = sym.typ_id.sgn
                report[uid]["cosn"] = sym.typ_id.cosn
                report[uid]["pgini"] = sym.pgini
                report[uid]["params"] = list(dsl.params)
                units.append((uid, sym, dsl))
            else:
                pass
        log("units found: " + str([uid for uid, sym, dsl in units]))
        # Every ElmDsl imports with empty parameterNames, so all DSL parameters would
        # evaluate as 0: re-link each model to its definition and write the DGS values by name.
        rebind: dict[str, Any] = rebind_model_parameters(app, read_dgs_tables(find_dgs()))
        report["rebind"] = rebind
        log("models rebound: " + str(rebind["rebound"]) + ", reordered: " + str(len(rebind["reordered"]))
            + ", still unnamed: " + str(len(rebind["unnamed_after"])) + ", not in DGS: " + str(len(rebind["missing_in_dgs"])))
        # Sweep the valve limit; the project is imported afresh on every run, so no restore is needed.
        for a1u in A1U_VALUES:
            label: str = "a1u_" + str(a1u).replace(".", "_")
            report["variants"].append(run_variant(app, label, a1u, units, output))
            log("variant " + label + " done, sim code " + str(report["variants"][-1]["sim_code"]))
    except Exception as error:
        report["error"] = str(error)
        log("error: " + str(error))
        report["traceback"] = traceback.format_exc()
    finally:
        if previous_project is not None:
            previous_project.Activate()
            if previous_case is not None:
                previous_case.Activate()
            else:
                pass
        else:
            current: Any = app.GetActiveProject()
            if current is not None:
                current.Deactivate()
            else:
                pass
        (output / "manifest.json").write_text(json.dumps(report, indent=2, default=str))
        del app
        dll.close()


if __name__ == "__main__":
    main()
else:
    pass
