"""Read where the T4 PWM converter controls its reactive power, from the original PFD.

Runs on VM100 through scripts/run.ps1; the job's data/ folder holds
T4_RMS_CSC_Simple_mdlWIP.pfd. The T4 DGS was exported without ElmVsc.p_pctrl and
iQorient, so VeraGrid holds Q at the converter terminal while PowerFactory's load
flow lands on Q = 0 at the POI breaker. This job reads the remote Q control fields
of every ElmVsc and ElmVscmono, resolves the controlled cubicle to its terminal and
branch, runs the balanced load flow and records the flows at that cubicle, so the
DGS export contract can be checked against the native model. It changes nothing in
the model and exports no DGS.
"""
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
# Control fields read on each converter; unknown names are recorded as refused, not fatal.
VSC_FIELDS: tuple[str, ...] = ("loc_name", "outserv", "i_acdc", "qsetp", "psetp", "usetp", "usetpdc", "p_pctrl",
                               "iQorient", "i_ctrl", "c_pmod", "pQPcurve", "iQcontr", "p_cub", "Kq", "Tq")
# Load-flow results read on the controlled cubicle's branch at both ends.
FLOW_FIELDS: tuple[str, ...] = ("m:Psum:bus1", "m:Qsum:bus1", "m:Psum:bus2", "m:Qsum:bus2")


def log(message: str) -> None:
    """Print one progress line immediately, so a timeout still shows the last step.

    :param message: Step description.
    :return: None.
    """
    print(f"[{time.perf_counter() - START:7.1f} s] {message}", flush=True)


def read_value(obj: Any, variable: str, refused: list[list[str]]) -> Any:
    """Read an attribute, recording the names PowerFactory refuses.

    :param obj: PowerFactory object.
    :param variable: Attribute name.
    :param refused: List receiving [object, attribute, error] for refused names.
    :return: The value, or None when refused.
    """
    try:
        return obj.GetAttribute(variable)
    except Exception as error:
        refused.append([obj.loc_name, variable, repr(error)])
        return None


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


def describe_cubicle(cubicle: Any, refused: list[list[str]]) -> dict[str, Any]:
    """Resolve a cubicle to its terminal, connected element and element side, with load-flow flows.

    :param cubicle: StaCubic object, or None.
    :param refused: List receiving refused attribute reads.
    :return: Description of the cubicle; empty when there is none.
    """
    if cubicle is None:
        return dict()
    else:
        terminal: Any = cubicle.GetParent()
        element: Any = read_value(cubicle, "obj_id", refused)
        description: dict[str, Any] = dict(
            cubicle=cubicle.GetFullName(), cubicle_class=cubicle.GetClassName(),
            terminal=plain(terminal), element=plain(element),
            element_class=None if element is None else element.GetClassName(),
            obj_bus=read_value(cubicle, "obj_bus", refused))
        if element is None:
            description["flows"] = dict()
        else:
            description["flows"] = dict((name, plain(read_value(element, name, refused))) for name in FLOW_FIELDS)
        return description


def main() -> None:
    """Import the uploaded PFD into a private folder, run the load flow and read the converter Q control.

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
    refused: list[list[str]] = list()
    try:
        # Import into a uniquely named folder so no state from earlier jobs is reused.
        pfd: Path = sorted(Path(".").resolve().rglob("*.pfd"))[0]
        user: Any = app.GetCurrentUser()
        folder: Any = user.CreateObject("IntFolder", "VeraGrid T4 VSC Q control " + uuid.uuid4().hex[:10])
        report["folder"] = folder.GetFullName()
        command: Any = user.CreateObject("CompfdImport", "VeraGrid T4 VSC Q control import")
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

        # Balanced load flow, as in the reference capture, so the flows at the controlled cubicle are comparable.
        load_flow: Any = app.GetFromStudyCase("ComLdf")
        load_flow.SetAttribute("iopt_net", 0)
        report["lf_code"] = load_flow.Execute()
        log("load flow " + str(report["lf_code"]))

        report["converters"] = list()
        for pattern in ("*.ElmVsc", "*.ElmVscmono"):
            for converter in app.GetCalcRelevantObjects(pattern):
                fields: dict[str, Any] = dict((name, plain(read_value(converter, name, refused))) for name in VSC_FIELDS)
                controlled: Any = read_value(converter, "p_pctrl", refused)
                report["converters"].append(dict(
                    name=converter.GetFullName(), cls=converter.GetClassName(), fields=fields,
                    controlled_cubicle=describe_cubicle(controlled, refused),
                    own_ac_flow=dict((name, plain(read_value(converter, name, refused)))
                                     for name in ("m:P:busac", "m:Q:busac", "m:Psum:busac", "m:Qsum:busac"))))
                log("read " + converter.loc_name)
        report["messages"] = app.GetOutputWindow().GetContent()
    except Exception:
        report["error"] = traceback.format_exc()
        log("failed: " + report["error"])
    report["refused_reads"] = refused
    (output / "report.json").write_text(json.dumps(report, indent=1), encoding="utf-8")
    log("done")
    del app
    dll.close()


if __name__ == "__main__":
    main()
