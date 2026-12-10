"""Run the T4 chopper fault in PowerFactory 2024 at several fixed time steps.

Runs on VM100 through scripts/run.ps1. The job folder holds the original
T4_RMS_CSC_Simple_mdlWIP.pfd. For each step size the script runs load flow,
ComInc and ComSim with the three-phase network and the study case events (fault
at 2 s, clearing at 3 s), records only the chopper signals and exports them.
If the chopper pulses are set by the step grid, their width and the DC voltage
dip change with the step; if PowerFactory locates the threshold crossings, they
do not. Each step size writes its files as soon as it finishes, so a watchdog
stop keeps the earlier ones.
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
# (label, fixed step in s, stop time in s): the finest step only covers the first pulses.
STEPS: tuple[tuple[str, float, float], ...] = (("dt_1ms", 1e-3, 3.2), ("dt_100us", 1e-4, 3.2), ("dt_10us", 1e-5, 2.45))
T_START: float = -0.1
GRID: str = "Network Model.IntPrjfolder\\Network Data.IntPrjfolder\\Grid.ElmNet\\FSC_CSC_RMS\\"
# (object path below the project, variable): the same channels as the 1 ms reference capture.
CHANNELS: tuple[tuple[str, str], ...] = (
    (GRID + "GSC_CSC_New.ElmComp\\Chopper_Ctrl.ElmDsl", "s:Vdc"),
    (GRID + "GSC_CSC_New.ElmComp\\Chopper_Ctrl.ElmDsl", "s:gatep"),
    (GRID + "Chopper_pos.ElmSind", "m:P:bus1"),
    (GRID + "DC+.ElmTerm", "m:u"),
    (GRID + "Series Reactor.ElmSind", "m:Psum:bus2"),
    (GRID + "GSC_CSC_New.ElmComp\\Outer_control_loop.ElmDsl", "s:Id_ref_out"),
)
# Integration settings recorded for each run, to document the solver PowerFactory used.
SETTINGS: tuple[str, ...] = ("iopt_sim", "iopt_net", "tstart", "dtgrd", "dtout", "iopt_adapt", "iopt_show", "errseq", "errinc",
                             "itrlx", "itrjx", "iopt_solver", "alpha_rms", "iopt_lt", "iopt_inter", "iopt_ilim", "ifastout",
                             "errmax", "errlf", "dtemt", "iopt_rec")


def log(message: str) -> None:
    """Print one progress line immediately, so a timeout still shows the last step.

    :param message: Step description.
    :return: None.
    """
    print(f"[{time.perf_counter() - START:7.1f} s] {message}", flush=True)


def read_value(obj: Any, variable: str) -> Any:
    """Read an attribute, or None when PowerFactory has no value for it.

    :param obj: PowerFactory object.
    :param variable: Attribute name.
    :return: The value, or None.
    """
    try:
        return obj.GetAttribute(variable)
    except Exception:
        return None


def set_value(obj: Any, variable: str, value: Any, report: dict[str, Any]) -> None:
    """Set an attribute and record a refusal instead of stopping the run.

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
    if position >= 0:
        return full[position + len(marker):]
    else:
        return full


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


def find_channels(app: Any, report: dict[str, Any]) -> list[tuple[Any, str]]:
    """Resolve the recorded channels to PowerFactory objects.

    :param app: PowerFactory application with an active study case.
    :param report: Report receiving the unresolved channels.
    :return: (object, variable) pairs.
    """
    by_path: dict[str, Any] = dict()
    for obj in app.GetCalcRelevantObjects("*.*"):
        by_path[relative_path(obj)] = obj
    pairs: list[tuple[Any, str]] = list()
    missing: list[list[str]] = list()
    for path, variable in CHANNELS:
        obj: Any = by_path.get(path, None)
        if obj is None:
            missing.append([path, variable])
        else:
            pairs.append((obj, variable))
    report["missing_channels"] = missing
    return pairs


def write_series(result: Any, path: Path) -> int:
    """Write the recorded series with full precision.

    :param result: Loaded ElmRes.
    :param path: CSV file to write.
    :return: Number of rows written.
    """
    rows: int = result.GetNumberOfRows()
    columns: int = result.GetNumberOfColumns()
    header: list[str] = ["time_s"]
    for column in range(columns):
        obj: Any = result.GetObject(column)
        owner: str = obj.loc_name if obj is not None else ""
        header.append(owner + "|" + result.GetVariable(column))
    with path.open("w", newline="") as stream:
        writer: Any = csv.writer(stream)
        writer.writerow(header)
        for row in range(rows):
            values: list[str] = [repr(result.GetValue(row, -1)[1])]
            for column in range(columns):
                code, value = result.GetValue(row, column)
                values.append(repr(value) if code == 0 else "")
            writer.writerow(values)
    return rows


def run_step(app: Any, label: str, step: float, t_stop: float, output: Path) -> dict[str, Any]:
    """Run load flow, initialisation and simulation at one fixed step and write the chopper series.

    :param app: PowerFactory application.
    :param label: Run name used in file names.
    :param step: Fixed integration and output step in s.
    :param t_stop: Simulation end time in s.
    :param output: Output folder.
    :return: Report of the run.
    """
    report: dict[str, Any] = dict(label=label, step=step, t_stop=t_stop)
    report_path: Path = output / (label + "_report.json")
    try:
        app.ClearOutputWindow()
        events_folder: Any = app.GetFromStudyCase("IntEvt")
        report["events"] = [dict(name=event.loc_name, kind=event.GetClassName(), time=read_value(event, "time"),
                                 outserv=read_value(event, "outserv"))
                            for event in (events_folder.GetContents() if events_folder is not None else list())]
        load_flow: Any = app.GetFromStudyCase("ComLdf")
        set_value(load_flow, "iopt_net", 1, report)
        report["lf_code"] = load_flow.Execute()
        log(label + " load flow " + str(report["lf_code"]))
        pairs: list[tuple[Any, str]] = find_channels(app, report)
        result: Any = app.GetFromStudyCase("ElmRes")
        result.Clear()
        for monitor in result.GetContents("*.IntMon"):
            monitor.Delete()
        report["add_variable_codes"] = [result.AddVariable(obj, variable) for obj, variable in pairs]
        init: Any = app.GetFromStudyCase("ComInc")
        for name, value in (("iopt_sim", "rms"), ("iopt_net", "rst"), ("tstart", T_START), ("dtgrd", step), ("dtout", step),
                            ("iopt_adapt", 0), ("p_resvar", result)):
            set_value(init, name, value, report)
        report["settings"] = dict((name, plain(read_value(init, name))) for name in SETTINGS)
        report["inc_code"] = init.Execute()
        log(label + " ComInc " + str(report["inc_code"]))
        report_path.write_text(json.dumps(report, indent=1), encoding="utf-8")
        if report["inc_code"] == 0:
            sim: Any = app.GetFromStudyCase("ComSim")
            sim.tstop = t_stop
            began: float = time.perf_counter()
            report["sim_code"] = sim.Execute()
            report["sim_seconds"] = time.perf_counter() - began
            log(label + " ComSim " + str(report["sim_code"]) + " in " + str(round(report["sim_seconds"], 1)) + " s")
            report["messages"] = app.GetOutputWindow().GetContent()
            report_path.write_text(json.dumps(report, indent=1), encoding="utf-8")
            result.Load()
            report["series_rows"] = write_series(result, output / (label + "_series.csv"))
            result.Release()
            log(label + " series rows " + str(report["series_rows"]))
        else:
            report["sim_code"] = None
            report["messages"] = app.GetOutputWindow().GetContent()
    except Exception:
        report["error"] = traceback.format_exc()
        log(label + " failed: " + report["error"])
    report_path.write_text(json.dumps(report, indent=1), encoding="utf-8")
    return report


def main() -> None:
    """Import the uploaded PFD into a private folder and run each step size.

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
        pfd: Path = sorted(Path(".").resolve().rglob("*.pfd"))[0]
        user: Any = app.GetCurrentUser()
        folder: Any = user.CreateObject("IntFolder", "VeraGrid chopper step study " + uuid.uuid4().hex[:10])
        report["folder"] = folder.GetFullName()
        command: Any = user.CreateObject("CompfdImport", "VeraGrid chopper step study import")
        command.SetAttribute("e:g_file", str(pfd))
        command.g_target = folder
        report["import_code"] = command.Execute()
        command.Delete()
        log("import " + str(report["import_code"]))
        project: Any = folder.GetContents("*.IntPrj")[0]
        report["activation_code"] = project.Activate()
        case: Any = app.GetActiveStudyCase()
        if case is None:
            case = app.GetProjectFolder("study").GetContents("*.IntCase", 1)[0]
            report["case_activation_code"] = case.Activate()
        else:
            pass
        report["study_case"] = case.GetFullName()
        log("active " + report["study_case"])
        report["runs"] = list()
        for label, step, t_stop in STEPS:
            row: dict[str, Any] = run_step(app, label, step, t_stop, output)
            report["runs"].append(dict((key, row.get(key, None)) for key in
                                       ("label", "step", "lf_code", "inc_code", "sim_code", "sim_seconds", "series_rows",
                                        "missing_channels", "error")))
            (output / "report.json").write_text(json.dumps(report, indent=1), encoding="utf-8")
    except Exception:
        report["error"] = traceback.format_exc()
        log("failed: " + report["error"])
    (output / "report.json").write_text(json.dumps(report, indent=1), encoding="utf-8")
    log("done")
    del app
    dll.close()


if __name__ == "__main__":
    main()
