"""Add native benchmark regions with bounded memory and atomic replacement."""

import argparse
import copy
import csv
import gc
import hashlib
import io
import json
import math
import re
import shutil
import zipfile
from pathlib import Path
from typing import BinaryIO, Iterator
from uuid import NAMESPACE_URL, uuid5

import numpy as np
from scipy.io import loadmat


def read_source_buses(path: Path) -> np.ndarray:
    """Read the numeric bus literal supplied by the uploaded benchmark cases.

    :param path: Original MATLAB case file.
    :return: Source bus rows, or an empty table when no literal is present.
    """
    text: str = path.read_text(encoding="utf-8-sig")
    match: re.Match[str] | None = re.search(r"(?ms)^\s*mpc\.bus\s*=\s*\[(.*?)\]\s*;", text)
    if match is not None:
        body: str = re.sub(r"%[^\n]*", "", match.group(1)).replace("...", "").replace(";", "\n").replace(",", " ")
        body = "\n".join(line for line in body.splitlines() if line.strip())
        return np.atleast_2d(np.loadtxt(io.StringIO(body)))
    else:
        return np.empty((0, 13))


def iter_bus_records(stream: BinaryIO) -> Iterator[dict[str, object]]:
    """Decode large bus arrays one record at a time.

    :param stream: Compressed native bus section.
    :return: Successive native bus records.
    """
    decoder: json.JSONDecoder = json.JSONDecoder()
    buffer: str = ""
    position: int = 0
    end: int = 0
    with io.TextIOWrapper(stream, encoding="utf-8") as reader:
        while True:
            fragment: str = reader.read(1024 * 1024)
            buffer = buffer[position:] + fragment
            position = 0
            while position < len(buffer):
                if buffer[position] in " \n\r\t,[":
                    position += 1
                elif buffer[position] == "]":
                    return
                else:
                    try:
                        record: dict[str, object]
                        record, end = decoder.raw_decode(buffer, position)
                    except json.JSONDecodeError:
                        # Retain just the unfinished record across chunk boundaries.
                        assert fragment, "Truncated native bus record"
                        break
                    else:
                        assert isinstance(record, dict)
                        yield record
                        position = end
            assert fragment, "Missing native bus array terminator"


def update_archive(model: Path, source: Path, reference: Path) -> dict[str, object]:
    """Validate or enrich native regions without importing the full engine.

    :param model: Existing native model.
    :param source: Original numeric benchmark case.
    :param reference: Current canonical checkpoint directory.
    :return: Source mapping and archive validation evidence.
    """
    buses: np.ndarray = read_source_buses(source)
    buses = buses[buses[:, 1] != 4]
    with source.open("rb") as source_stream:
        source_hash: str = hashlib.file_digest(source_stream, "sha256").hexdigest()
    result: dict[str, object] = dict(case=model.stem, status="unmapped", buses=len(buses),
        areas=len(np.unique(buses[:, 6])), zones=len(np.unique(buses[:, 10])),
        source_sha256=source_hash, canonical_input_verified=False)
    canonical_path: Path = reference / model.stem / "input.mat"
    if canonical_path.exists():
        canonical: np.ndarray = np.atleast_2d(loadmat(canonical_path, simplify_cells=True)["mpc"]["bus"])
        np.testing.assert_allclose(buses[:, 1:13], canonical[:, 1:13], rtol=1e-10, atol=1e-10)
        result["canonical_input_verified"] = True
    else:
        pass
    temporary: Path = model.with_suffix(".veragrid.regions.tmp")
    with zipfile.ZipFile(model) as original:
        # Resume only after matching every source assignment, not just group counts.
        old_areas: dict[str, int] = dict((row["idtag"], int(row["code"]))
            for row in json.loads(original.read("model_data/area.model")))
        old_zones: dict[str, int] = dict((row["idtag"], int(row["code"]))
            for row in json.loads(original.read("model_data/zone.model")))
        count: int = 0
        matches: bool = True
        with original.open("model_data/bus.model") as reader:
            for index, record in enumerate(iter_bus_records(reader)):
                if index >= len(buses) or old_areas.get(record.get("area", None), None) != int(buses[index, 6]) or old_zones.get(record.get("zone", None), None) != int(buses[index, 10]):
                    matches = False
                    break
                else:
                    count += 1
        if matches and count == len(buses):
            result["status"] = "verified_existing"
            return result
        else:
            pass
        # Native templates retain serializer defaults without loading large object graphs.
        with zipfile.ZipFile(model.parent / "pglib_opf_case89_pegase.veragrid") as template:
            area_template: dict = json.loads(template.read("model_data/area.model"))[0]
            zone_template: dict = json.loads(template.read("model_data/zone.model"))[0]
        areas: list[dict] = list()
        zones: list[dict] = list()
        area_ids: dict[int, str] = dict()
        zone_ids: dict[int, str] = dict()
        for number in np.unique(buses[:, 6].astype(int)):
            identifier: str = uuid5(NAMESPACE_URL, f"pglib:{model.stem}:area:{number}").hex
            area: dict = copy.deepcopy(area_template)
            area.update(dict(idtag=identifier, code=str(number), name=f"Area {number}", color=f"#{identifier[:6]}"))
            areas.append(area)
            area_ids[int(number)] = identifier
        for number in np.unique(buses[:, 10].astype(int)):
            identifier = uuid5(NAMESPACE_URL, f"pglib:{model.stem}:zone:{number}").hex
            parents: np.ndarray = np.unique(buses[buses[:, 10] == number, 6].astype(int))
            zone: dict = copy.deepcopy(zone_template)
            zone.update(dict(idtag=identifier, code=str(number), name=f"Zone {number}", color=f"#{identifier[:6]}",
                area=area_ids[int(parents[0])] if len(parents) == 1 else None))
            zones.append(zone)
            zone_ids[int(number)] = identifier
        count = 0
        modified: set[str] = set(("model_data/bus.model", "model_data/area.model", "model_data/zone.model"))
        with zipfile.ZipFile(temporary, "w", compression=zipfile.ZIP_DEFLATED, compresslevel=6) as destination:
            for member in original.infolist():
                if member.filename == "model_data/bus.model":
                    with original.open(member) as reader, destination.open(member.filename, "w", force_zip64=True) as writer:
                        writer.write(b"[")
                        for index, record in enumerate(iter_bus_records(reader)):
                            assert index < len(buses)
                            assert record["name"] == f"bus_{index}" and int(str(record["code"])) == index + 1
                            nominal: float = float(buses[index, 9]) if buses[index, 9] > 0 else 1.0
                            assert math.isclose(float(record["Vnom"]), nominal, rel_tol=1e-10)
                            record["area"] = area_ids[int(buses[index, 6])]
                            record["zone"] = zone_ids[int(buses[index, 10])]
                            if index > 0:
                                writer.write(b",")
                            else:
                                pass
                            writer.write(json.dumps(record, separators=(",", ":")).encode("utf-8"))
                            count += 1
                        writer.write(b"]")
                elif member.filename not in modified:
                    with original.open(member) as reader, destination.open(copy.copy(member), "w", force_zip64=True) as writer:
                        shutil.copyfileobj(reader, writer, length=1024 * 1024)
                else:
                    pass
            destination.writestr("model_data/area.model", json.dumps(areas))
            destination.writestr("model_data/zone.model", json.dumps(zones))
        assert count == len(buses)
        with zipfile.ZipFile(temporary) as updated:
            assert updated.testzip() is None
            for member in original.infolist():
                if member.filename not in modified:
                    copied: zipfile.ZipInfo = updated.getinfo(member.filename)
                    assert copied.CRC == member.CRC and copied.file_size == member.file_size
                else:
                    pass
    # The original is preserved until the replacement passes every check.
    temporary.replace(model)
    result["status"] = "updated"
    return result

def main(root: Path, case_name: str) -> None:
    """Enrich selected existing models and record mapping checks in a CSV inventory.

    :param root: Linear OPF benchmark directory.
    :param case_name: Exact source stem, or all models.
    :return: None.
    """
    sources: dict[str, Path] = dict((path.stem, path) for path in (root / "cases" / "Matpower").rglob("*.m"))
    reference_name: str = (root / "current_1a_run.txt").read_text(encoding="utf-8").strip()
    reference: Path = root / reference_name
    rows: list[dict[str, object]] = list()
    for model in sorted((root / "cases" / "VeraGrid").glob("*.veragrid")):
        if case_name in ("all", model.stem):
            source: Path | None = sources.get(model.stem, None)
            if source is not None:
                result: dict[str, object] = update_archive(model, source, reference)
                rows.append(result)
                print(f"{model.stem}: {result['status']} ({result['areas']} areas, {result['zones']} zones)", flush=True)
            else:
                rows.append(dict(case=model.stem, status="source_missing"))
            gc.collect()
        else:
            pass
    inventory: Path = root / ("model_regions_inventory.csv" if case_name == "all" else f"model_regions_{case_name}.csv")
    with inventory.open("w", newline="", encoding="utf-8") as stream:
        writer: csv.DictWriter = csv.DictWriter(stream,
            fieldnames=("case", "status", "buses", "areas", "zones", "source_sha256", "canonical_input_verified"))
        writer.writeheader()
        writer.writerows(rows)


if __name__ == "__main__":
    parser: argparse.ArgumentParser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--root", type=Path, default=Path(__file__).resolve().parent)
    parser.add_argument("--case", default="all")
    arguments: argparse.Namespace = parser.parse_args()
    main(arguments.root, arguments.case)
else:
    pass
