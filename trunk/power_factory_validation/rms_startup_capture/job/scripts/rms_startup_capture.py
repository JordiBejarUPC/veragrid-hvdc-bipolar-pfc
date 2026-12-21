"""Capture a PowerFactory 2024 RMS start-up of the uploaded PFD, with every DSL signal.

Runs on VM100 through scripts/run.ps1. The job folder holds one .pfd and a
channels.json with extra (object path, variable) pairs to record. Each variant
writes its files as soon as it finishes, so a watchdog stop keeps the earlier ones.
"""
import csv
import importlib
import json
import os
import sys
import time
import traceback
import uuid
from pathlib import Path
from typing import Any

START: float = time.perf_counter()
# (label, network representation, keep the study case events, stop time in s)
VARIANTS: tuple[tuple[str, str, bool, float], ...] = (("balanced", "sym", False, 3.0), ("three_phase", "rst", True, 5.0))
T_START: float = -1.0
STEP_S: float = 0.001
# Seconds each variant may spend reading the full-precision series through the API.
SERIES_BUDGET_S: float = 120.0
DSL_NAME_LISTS: tuple[str, ...] = ("sInput", "sOutput", "sStates", "sInternal", "sIntern", "sLimInput", "sLimits")
TERMINAL_VARIABLES: tuple[str, ...] = ("m:u", "m:u1", "m:phiu", "m:phiu1", "m:fehz", "m:ur", "m:ui", "m:U1", "m:u2", "m:u0")
SIDES: tuple[str, ...] = ("bus1", "bus2", "bushv", "buslv", "busac", "busdc", "busdm", "busdp")
SIDE_VARIABLES: tuple[str, ...] = ("m:P", "m:Q", "m:Psum", "m:Qsum", "m:i1", "m:I1", "m:u1", "m:phiu1", "m:phii1", "m:ir", "m:ii",
                                   "m:i1P", "m:i1Q", "m:cosphi", "m:u", "m:i", "m:I", "m:U")
ELEMENT_SIGNALS: tuple[str, ...] = (
    "s:xspeed", "s:speed", "s:pgt", "s:pt", "s:xmt", "s:xme", "s:xmem", "s:slip", "s:phi", "s:fref", "s:fe", "s:psir_r", "s:psir_i",
    "s:psird", "s:psirq", "s:psis_r", "s:psis_i", "s:ird", "s:irq", "s:irot", "s:ur", "s:ui", "s:u", "s:id", "s:iq", "s:ir", "s:ii",
    "s:Pmr", "s:Pmi", "s:Pmd", "s:Pmq", "s:Pm_in", "s:dPm_in", "s:f0", "s:F0Hz", "s:u0", "s:dphiu", "s:cosref", "s:sinref", "s:pctrl",
    "s:qctrl", "s:id_ref", "s:iq_ref", "s:idref", "s:iqref", "s:u1r_in", "s:u1i_in", "s:udc", "s:Udc", "s:pdc", "s:idc", "s:U", "s:I",
    "s:Pac", "s:Qac", "s:P", "s:Q", "s:ut", "s:ve", "s:ie", "s:fipol", "s:firel", "s:firot", "s:outofstep", "s:pset", "s:qset",
    "s:Qin", "s:Pin", "s:Pext", "s:Qext", "s:Uac", "s:uac", "s:Iac", "s:iac", "s:usetp", "s:Fmeas", "s:fmeas", "s:Vac", "s:Vdc",
    "s:rrot", "s:xrot", "s:Rrot", "s:u_r", "s:u_i", "s:i_r", "s:i_i", "s:urd", "s:urq", "s:usr", "s:usi", "s:cosphiu", "s:sinphiu",
    "s:cosphim", "s:sinphim", "s:id1", "s:iq1", "s:i1", "s:u1", "s:uref", "s:du", "s:yi", "s:yo", "s:frq", "s:p", "s:q", "s:i",
    "c:firel", "c:fi", "c:xmt", "c:xme", "c:pgt", "c:slip", "c:Pm", "c:uk", "c:Iabs", "n:u1:bus1", "n:fehz:bus1", "n:phiu1:bus1")
ELEMENT_CLASSES: tuple[str, ...] = ("ElmTr2", "ElmTr3", "ElmLne", "ElmVac", "ElmVdc", "ElmAsm", "ElmAsmsc", "ElmVscmono", "ElmVsc",
                                    "ElmGenstat", "ElmSym", "ElmLod", "ElmShnt", "ElmZpu", "ElmSind", "ElmScap", "ElmXnet", "ElmCoup",
                                    "ElmDcdc", "ElmRec", "ElmRecmono", "ElmPvsys", "ElmDci", "ElmIac", "ElmPhi__pll", "StaVmea",
                                    "StaImea", "StaPqmea", "ElmFilter", "ElmSvs", "ElmMdm__3", "ElmMdm__5", "ElmStactrl", "RelFrq")


def log(message: str) -> None:
    """Print one progress line immediately, so a timeout still shows the last step.

    :param message: Step description.
    :return: None.
    """
    print(f"[{time.perf_counter() - START:7.1f} s] {message}", flush=True)


def read_value(obj: Any, variable: str) -> Any:
    """Read an attribute or signal, or None when PowerFactory has no value for it.

    :param obj: PowerFactory object.
    :param variable: Attribute or variable name.
    :return: The value, or None.
    """
    try:
        return obj.GetAttribute(variable)
    except Exception:
        return None


def set_value(obj: Any, variable: str, value: Any, report: dict[str, Any]) -> None:
    """Set an attribute and record a refusal instead of stopping the capture.

    :param obj: PowerFactory object.
    :param variable: Attribute name.
    :param value: New value.
    :param report: Report receiving refused settings.
    :return: None.
    """
    try:
        obj.SetAttribute(variable, value)
    except Exception as error:
        report.setdefault("refused_settings", list()).append([obj.loc_name, variable, repr(value), repr(error)])


def relative_path(obj: Any) -> str:
    """Give the object path below its project, which is the same in every imported copy.

    :param obj: PowerFactory object.
    :return: Path after the project folder.
    """
    full: str = obj.GetFullName()
    marker: str = ".IntPrj\\"
    position: int = full.find(marker)
    return full[position + len(marker):] if position >= 0 else full


def plain(value: Any) -> Any:
    """Turn a PowerFactory value into something JSON can hold.

    :param value: Number, text, list or PowerFactory object.
    :return: JSON-compatible value.
    """
    if value is None or isinstance(value, (int, float, str, bool)):
        return value
    elif isinstance(value, (list, tuple)):
        return [plain(item) for item in value]
    else:
        try:
            return "<obj>" + value.GetFullName()
        except Exception:
            return repr(value)


def dsl_names(model: Any) -> list[str]:
    """List every named signal and state of one DSL model's definition.

    :param model: ElmDsl instance.
    :return: Names without the s: prefix.
    """
    names: list[str] = list()
    definition: Any = read_value(model, "typ_id")
    if definition is not None:
        for attribute in DSL_NAME_LISTS:
            for group in (read_value(definition, attribute) or list()):
                for name in str(group).split(","):
                    if name.strip() != "" and name.strip() not in names:
                        names.append(name.strip())
                    else:
                        pass
    else:
        pass
    return names


def collect_requests(app: Any, extra: list[list[str]], report: dict[str, Any]) -> list[tuple[Any, str]]:
    """Build the (object, variable) pairs to record and to snapshot.

    :param app: PowerFactory application with an active study case.
    :param extra: (project-relative object path, variable) pairs from earlier captures.
    :param report: Report receiving the counts.
    :return: Unique pairs.
    """
    seen: set[tuple[str, str]] = set()
    pairs: list[tuple[Any, str]] = list()
    by_path: dict[str, Any] = dict()
    relevant: list[Any] = list(app.GetCalcRelevantObjects("*.*"))
    report["relevant_objects"] = len(relevant)
    classes: dict[str, int] = dict()
    for obj in relevant:
        path: str = relative_path(obj)
        by_path[path] = obj
        class_name: str = obj.GetClassName()
        classes[class_name] = classes.get(class_name, 0) + 1
        variables: list[str] = list()
        if class_name == "ElmDsl":
            variables.extend(["s:" + name for name in dsl_names(obj)])
        elif class_name == "ElmTerm":
            variables.extend(TERMINAL_VARIABLES)
        elif class_name in ELEMENT_CLASSES:
            for side in SIDES:
                variables.extend([name + ":" + side for name in SIDE_VARIABLES])
            variables.extend(ELEMENT_SIGNALS)
        else:
            pass
        for variable in variables:
            if (path, variable) not in seen:
                seen.add((path, variable))
                pairs.append((obj, variable))
            else:
                pass
    report["relevant_classes"] = classes
    unmatched: int = 0
    for path, variable in extra:
        obj = by_path.get(path, None)
        if obj is None:
            unmatched += 1
        elif (path, variable) not in seen:
            seen.add((path, variable))
            pairs.append((obj, variable))
        else:
            pass
    report["extra_pairs"] = len(extra)
    report["extra_unmatched_objects"] = unmatched
    report["requested_pairs"] = len(pairs)
    return pairs


def snapshot(pairs: list[tuple[Any, str]], path: Path) -> int:
    """Write the present value of every requested variable that has one.

    :param pairs: (object, variable) pairs.
    :param path: JSON file to write.
    :return: Number of values written.
    """
    rows: list[list[Any]] = list()
    for obj, variable in pairs:
        value: Any = read_value(obj, variable)
        if value is not None:
            rows.append([relative_path(obj), variable, plain(value)])
        else:
            pass
    path.write_text(json.dumps(rows), encoding="utf-8")
    return len(rows)


def dump_dsl_models(app: Any, path: Path) -> int:
    """Write each DSL model's definition name, parameters, signal lists and equations.

    :param app: PowerFactory application.
    :param path: JSON file to write.
    :return: Number of models.
    """
    rows: list[dict[str, Any]] = list()
    for model in app.GetCalcRelevantObjects("*.ElmDsl"):
        definition: Any = read_value(model, "typ_id")
        row: dict[str, Any] = dict(path=relative_path(model), outserv=read_value(model, "outserv"),
                                   params=plain(read_value(model, "params")), parameter_names=plain(read_value(model, "parameterNames")),
                                   iInitCond=plain(read_value(model, "iInitCond")))
        if definition is not None:
            row["definition"] = relative_path(definition)
            for attribute in DSL_NAME_LISTS + ("sParams", "sAddEquat", "sInitEq", "sUnits"):
                row[attribute] = plain(read_value(definition, attribute))
        else:
            pass
        rows.append(row)
    path.write_text(json.dumps(rows), encoding="utf-8")
    return len(rows)


def write_series(result: Any, path: Path, report: dict[str, Any]) -> None:
    """Write the recorded series with full precision, thinning rows to fit the time budget.

    :param result: Loaded ElmRes.
    :param path: CSV file to write.
    :param report: Report receiving the sizes.
    :return: None.
    """
    rows: int = result.GetNumberOfRows()
    columns: int = result.GetNumberOfColumns()
    report["series_rows"] = rows
    report["series_columns"] = columns
    header: list[str] = ["time_s"]
    channels: list[list[Any]] = list()
    for column in range(columns):
        obj: Any = result.GetObject(column)
        variable: str = result.GetVariable(column)
        owner: str = relative_path(obj) if obj is not None else ""
        header.append(owner + "|" + variable)
        channels.append([column, owner, variable, result.GetUnit(column)])
    report["channels"] = channels
    # Time the first rows, then pick the row stride that fits the budget.
    probe_rows: int = min(rows, 20)
    began: float = time.perf_counter()
    for row in range(probe_rows):
        for column in range(columns):
            result.GetValue(row, column)
    per_row: float = (time.perf_counter() - began) / max(probe_rows, 1)
    stride: int = max(1, int(per_row * rows / SERIES_BUDGET_S) + 1) if per_row * rows > SERIES_BUDGET_S else 1
    report["series_seconds_per_row"] = per_row
    report["series_row_stride"] = stride
    with path.open("w", newline="") as stream:
        writer: Any = csv.writer(stream)
        writer.writerow(header)
        for row in range(0, rows, stride):
            values: list[Any] = [result.GetValue(row, -1)[1]]
            for column in range(columns):
                code, value = result.GetValue(row, column)
                values.append(repr(value) if code == 0 else "")
            writer.writerow(values)


def run_variant(app: Any, label: str, net: str, keep_events: bool, t_stop: float, extra: list[list[str]], output: Path) -> dict[str, Any]:
    """Run load flow, initialisation and simulation for one network representation.

    :param app: PowerFactory application.
    :param label: Variant name used in file names.
    :param net: ComInc iopt_net value, sym or rst.
    :param keep_events: False puts every study case event out of service.
    :param t_stop: Simulation end time in s.
    :param extra: Extra (object path, variable) pairs.
    :param output: Output folder.
    :return: Report of the variant.
    """
    report: dict[str, Any] = dict(label=label, net=net, keep_events=keep_events, t_stop=t_stop)
    report_path: Path = output / (label + "_report.json")
    try:
        events_folder: Any = app.GetFromStudyCase("IntEvt")
        report["events"] = list()
        for event in (events_folder.GetContents() if events_folder is not None else list()):
            before: Any = read_value(event, "outserv")
            if not keep_events:
                set_value(event, "outserv", 1, report)
            else:
                pass
            report["events"].append(dict(name=event.loc_name, kind=event.GetClassName(), time=read_value(event, "time"),
                                         outserv_before=before, outserv_now=read_value(event, "outserv"),
                                         target=plain(read_value(event, "p_target")), i_shc=read_value(event, "i_shc"),
                                         R_f=read_value(event, "R_f"), X_f=read_value(event, "X_f")))
        app.ClearOutputWindow()
        load_flow: Any = app.GetFromStudyCase("ComLdf")
        report["lf_iopt_net_before"] = read_value(load_flow, "iopt_net")
        set_value(load_flow, "iopt_net", 0 if net == "sym" else 1, report)
        report["lf_iopt_net"] = read_value(load_flow, "iopt_net")
        report["lf_code"] = load_flow.Execute()
        log(label + " load flow " + str(report["lf_code"]))
        pairs: list[tuple[Any, str]] = collect_requests(app, extra, report)
        report["load_flow_values"] = snapshot(pairs, output / (label + "_load_flow.json"))
        result: Any = app.GetFromStudyCase("ElmRes")
        result.Clear()
        for monitor in result.GetContents("*.IntMon"):
            monitor.Delete()
        accepted: int = 0
        for obj, variable in pairs:
            if result.AddVariable(obj, variable) == 0:
                accepted += 1
            else:
                pass
        report["add_variable_accepted"] = accepted
        log(label + " variables requested " + str(len(pairs)) + ", accepted " + str(accepted))
        init: Any = app.GetFromStudyCase("ComInc")
        for name, value in (("iopt_sim", "rms"), ("iopt_net", net), ("tstart", T_START), ("dtgrd", STEP_S), ("dtout", STEP_S),
                            ("iopt_adapt", 0), ("p_resvar", result)):
            set_value(init, name, value, report)
        report["settings"] = dict((name, plain(read_value(init, name))) for name in
                                  ("iopt_sim", "iopt_net", "tstart", "dtgrd", "dtout", "iopt_adapt", "iopt_show", "iopt_dtgrd",
                                   "errseq", "errinc", "itrlx", "itrjx", "iopt_solver", "alpha_rms", "ifastout"))
        report["inc_code"] = init.Execute()
        log(label + " ComInc " + str(report["inc_code"]))
        report["inc_messages"] = app.GetOutputWindow().GetContent()
        report["post_cominc_values"] = snapshot(pairs, output / (label + "_post_cominc.json"))
        report_path.write_text(json.dumps(report), encoding="utf-8")
        if report["inc_code"] == 0:
            sim: Any = app.GetFromStudyCase("ComSim")
            sim.tstop = t_stop
            report["sim_code"] = sim.Execute()
            log(label + " ComSim " + str(report["sim_code"]))
            report["post_comsim_values"] = snapshot(pairs, output / (label + "_post_comsim.json"))
            report["messages"] = app.GetOutputWindow().GetContent()
            report_path.write_text(json.dumps(report), encoding="utf-8")
            # Native export first: it is fast, so it survives a slow API read.
            export: Any = app.GetFromStudyCase("ComRes")
            for name, value in (("pResult", result), ("iopt_exp", 6), ("f_name", str((output / (label + "_native.csv")).resolve())),
                                ("iopt_sep", 0), ("col_Sep", ","), ("dec_Sep", "."), ("iopt_honly", 0), ("iopt_csel", 0),
                                ("iopt_locn", 3), ("ciopt_head", 0), ("iopt_tsel", 0)):
                set_value(export, name, value, report)
            report["export_code"] = export.Execute()
            log(label + " native export " + str(report["export_code"]))
            report_path.write_text(json.dumps(report), encoding="utf-8")
            result.Load()
            write_series(result, output / (label + "_series.csv"), report)
            result.Release()
            log(label + " series written, stride " + str(report["series_row_stride"]))
        else:
            report["sim_code"] = None
    except Exception as error:
        report["error"] = traceback.format_exc()
        log(label + " failed: " + traceback.format_exc())
    # Put the events back as the study case had them, so the next variant sees the original case.
    restore_folder: Any = app.GetFromStudyCase("IntEvt")
    for event in (restore_folder.GetContents() if restore_folder is not None else list()):
        for row in report.get("events", list()):
            if row["name"] == event.loc_name and row["outserv_before"] is not None:
                set_value(event, "outserv", row["outserv_before"], report)
            else:
                pass
    report_path.write_text(json.dumps(report), encoding="utf-8")
    return report


def main() -> None:
    """Import the uploaded PFD into a private folder and capture each variant.

    :return: None.
    """
    log("starting PowerFactory 2024")
    root: Path = Path(r"C:\Program Files\DIgSILENT\PowerFactory 2024")
    dll: Any = os.add_dll_directory(str(root))
    sys.path.insert(0, str(root / "Python/3.12"))
    powerfactory: Any = importlib.import_module("powerfactory")
    app: Any = powerfactory.GetApplicationExt("PC")
    log("PowerFactory started")
    output: Path = Path("output")
    output.mkdir(exist_ok=True)
    report: dict[str, Any] = dict()
    try:
        report["job_files"] = [str(item) for item in Path(".").resolve().rglob("*") if "output" not in item.parts][:60]
        pfd: Path = sorted(Path(".").resolve().rglob("*.pfd"))[0]
        extra: list[list[str]] = json.loads(sorted(Path(".").resolve().rglob("channels.json"))[0].read_text(encoding="utf-8"))
        user: Any = app.GetCurrentUser()
        folder: Any = user.CreateObject("IntFolder", "VeraGrid startup capture " + uuid.uuid4().hex[:10])
        report["folder"] = folder.GetFullName()
        command: Any = user.CreateObject("CompfdImport", "VeraGrid startup capture import")
        command.SetAttribute("e:g_file", str(pfd))
        command.g_target = folder
        report["import_code"] = command.Execute()
        command.Delete()
        log("import " + str(report["import_code"]))
        project: Any = folder.GetContents("*.IntPrj")[0]
        report["project"] = project.GetFullName()
        report["activation_code"] = project.Activate()
        case: Any = app.GetActiveStudyCase()
        if case is None:
            case = app.GetProjectFolder("study").GetContents("*.IntCase", 1)[0]
            report["case_activation_code"] = case.Activate()
        else:
            pass
        report["study_case"] = case.GetFullName()
        log("active " + report["study_case"])
        report["dsl_models"] = dump_dsl_models(app, output / "dsl_models.json")
        report["variants"] = list()
        for label, net, keep_events, t_stop in VARIANTS:
            row: dict[str, Any] = run_variant(app, label, net, keep_events, t_stop, extra, output)
            report["variants"].append(dict((key, row.get(key, None)) for key in
                                           ("label", "lf_code", "inc_code", "sim_code", "export_code", "series_rows", "series_columns",
                                            "series_row_stride", "add_variable_accepted", "requested_pairs", "error")))
            (output / "report.json").write_text(json.dumps(report, indent=1), encoding="utf-8")
    except Exception as error:
        report["error"] = traceback.format_exc()
        log("failed: " + traceback.format_exc())
    (output / "report.json").write_text(json.dumps(report, indent=1), encoding="utf-8")
    log("done")
    del app
    dll.close()


if __name__ == "__main__":
    main()
