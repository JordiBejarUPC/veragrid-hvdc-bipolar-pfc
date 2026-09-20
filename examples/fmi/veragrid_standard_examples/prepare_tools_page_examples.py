"""Prepare a fail-closed FMI tools-page candidate from the sealed catalog."""

import argparse
import csv
import hashlib
import json
import math
import re
import shutil
from pathlib import Path
from xml.etree import ElementTree
from zipfile import ZipFile


class CatalogCell:
    """Own the immutable identity of one standard-example catalog cell."""

    __slots__ = (
        "family", "fmi_version", "interface", "model_name",
        "fmu_relative_path", "fmu_sha256",
    )

    def __init__(
        self: "CatalogCell",
        family: str,
        fmi_version: str,
        interface: str,
        model_name: str,
        fmu_relative_path: Path,
        fmu_sha256: str,
    ) -> None:
        """Initialize one catalog cell.

        :param family: Physical model family.
        :param fmi_version: FMI major/minor version.
        :param interface: Lower-case ``cs`` or ``me`` interface identifier.
        :param model_name: Exact FMU model name and archive stem.
        :param fmu_relative_path: Repository-relative path below the catalog.
        :param fmu_sha256: Expected FMU SHA-256 identity.
        :return: ``None``.
        """
        self.family: str = family
        self.fmi_version: str = fmi_version
        self.interface: str = interface
        self.model_name: str = model_name
        self.fmu_relative_path: Path = fmu_relative_path
        self.fmu_sha256: str = fmu_sha256


def load_checksum_inventory(catalog_root: Path) -> dict[str, str]:
    """Load and verify the closed canonical checksum inventory.

    :param catalog_root: Root of the sealed ``published/win64`` catalog.
    :return: Mapping from POSIX relative path to expected SHA-256.
    """
    # Bind control identities before trusting declared catalog paths.
    manifest_path: Path = catalog_root / "manifest.json"
    sums_path: Path = catalog_root / "SHA256SUMS"
    expected_manifest_sha256: str = "7099296e4360555daa1ca14f854f3c6b7f11b1c6b0ba38e5e603b9896e726113"
    expected_sums_sha256: str = "2c86682dbf6f9fc5374b32261907eae87e1cbe8647f80d1ea5c2c53ccce90e4e"
    with manifest_path.open("rb") as manifest_stream:
        manifest_sha256: str = hashlib.file_digest(manifest_stream, "sha256").hexdigest()
    with sums_path.open("rb") as sums_stream:
        sums_sha256: str = hashlib.file_digest(sums_stream, "sha256").hexdigest()
    if manifest_sha256 != expected_manifest_sha256:
        raise ValueError("Canonical manifest identity differs from the sealed contract")
    else:
        pass
    if sums_sha256 != expected_sums_sha256:
        raise ValueError("Canonical SHA256SUMS identity differs from the sealed contract")
    else:
        pass

    inventory: dict[str, str] = dict()
    checksum_line: str
    for checksum_line in sums_path.read_text(encoding="utf-8").splitlines():
        checksum_parts: list[str] = checksum_line.split("  ", maxsplit=1)
        valid_hash: bool = len(checksum_parts) == 2 and re.fullmatch(
            r"[0-9a-f]{64}", checksum_parts[0]
        ) is not None
        if not valid_hash or checksum_parts[1] in inventory:
            raise ValueError("Malformed or duplicate canonical SHA256SUMS entry")
        else:
            inventory[checksum_parts[1]] = checksum_parts[0]

    # Close each inventory so undeclared files cannot enter.
    actual_paths: set[str] = set()
    catalog_file: Path
    for catalog_file in catalog_root.rglob("*"):
        if catalog_file.is_file() and catalog_file != sums_path:
            actual_paths.add(catalog_file.relative_to(catalog_root).as_posix())
        else:
            pass
    if len(inventory) != 94 or set(inventory) != actual_paths:
        raise ValueError("Canonical catalog has missing or extra paths")
    else:
        pass

    relative_name: str
    declared_sha256: str
    for relative_name, declared_sha256 in inventory.items():
        source_path: Path = catalog_root / Path(relative_name)
        with source_path.open("rb") as source_stream:
            actual_sha256: str = hashlib.file_digest(source_stream, "sha256").hexdigest()
        if actual_sha256 != declared_sha256:
            raise ValueError("Canonical file checksum mismatch: " + relative_name)
        else:
            pass
    return inventory


def load_catalog_cells(
    catalog_root: Path, inventory: dict[str, str]
) -> tuple[CatalogCell, ...]:
    """Load the exact 18 FMU identities from the canonical manifest.

    :param catalog_root: Root of the sealed catalog.
    :param inventory: Verified canonical checksum inventory.
    :return: Catalog cells in manifest order.
    """
    manifest_value: object = json.loads(
        (catalog_root / "manifest.json").read_text(encoding="utf-8")
    )
    if not isinstance(manifest_value, dict):
        raise ValueError("Canonical manifest root must be an object")
    else:
        manifest: dict[str, object] = manifest_value
    cell_values: object = manifest.get("cells", None)
    if not isinstance(cell_values, list) or len(cell_values) != 18:
        raise ValueError("Canonical manifest must contain exactly 18 cells")
    else:
        pass

    cells: list[CatalogCell] = list()
    model_names: set[str] = set()
    raw_cell: object
    for raw_cell in cell_values:
        if not isinstance(raw_cell, dict):
            raise ValueError("Canonical manifest cell must be an object")
        else:
            cell_value: dict[str, object] = raw_cell
        family_value: object = cell_value.get("family", None)
        version_value: object = cell_value.get("fmi_version", None)
        interface_value: object = cell_value.get("interface", None)
        model_value: object = cell_value.get("model_name", None)
        path_value: object = cell_value.get("fmu_path", None)
        hash_value: object = cell_value.get("fmu_sha256", None)
        valid_types: bool = (
            isinstance(family_value, str)
            and isinstance(version_value, str)
            and isinstance(interface_value, str)
            and isinstance(model_value, str)
            and isinstance(path_value, str)
            and isinstance(hash_value, str)
        )
        if not valid_types:
            raise ValueError("Canonical manifest cell identity is malformed")
        else:
            family: str = family_value
            fmi_version: str = version_value
            interface: str = interface_value
            model_name: str = model_value
            relative_text: str = path_value
            fmu_sha256: str = hash_value
        relative_path: Path = Path(relative_text)
        absolute_path: Path = (catalog_root / relative_path).resolve()
        safe_path: bool = catalog_root.resolve() in absolute_path.parents
        inventory_sha256: str | None = inventory.get(relative_path.as_posix(), None)
        if (
            not safe_path
            or not absolute_path.is_file()
            or relative_path.stem != model_name
            or inventory_sha256 != fmu_sha256
            or model_name in model_names
            or interface not in ("cs", "me")
            or fmi_version not in ("1.0", "2.0", "3.0")
        ):
            raise ValueError("Canonical manifest cell failed identity validation")
        else:
            model_names.add(model_name)
            cells.append(CatalogCell(
                family, fmi_version, interface, model_name,
                relative_path, fmu_sha256,
            ))
    return tuple(cells)


def read_model_variable_names(
    fmu_path: Path, cell: CatalogCell,
) -> tuple[set[str], set[str], set[str]]:
    """Read all, input, and output variable names from one FMU.

    :param fmu_path: FMU archive to inspect without execution.
    :param cell: Manifest identity expected in ``modelDescription.xml``.
    :return: All variable names, input names, and output names.
    """
    # Read metadata only; no FMU binary is loaded or executed.
    with ZipFile(fmu_path, mode="r") as archive:
        description_bytes: bytes = archive.read("modelDescription.xml")
    description: ElementTree.Element = ElementTree.fromstring(description_bytes)
    interface_name: str = "CoSimulation" if cell.interface == "cs" else "ModelExchange"
    interface_element: ElementTree.Element | None = description.find(interface_name)
    if cell.fmi_version == "1.0":
        model_identifier: str | None = description.get("modelIdentifier")
    elif interface_element is not None:
        model_identifier = interface_element.get("modelIdentifier")
    else:
        model_identifier = None
    if (
        description.get("fmiVersion") != cell.fmi_version
        or model_identifier != cell.model_name
    ):
        raise ValueError("FMU metadata identity differs from the canonical manifest")
    else:
        pass
    variables_element: ElementTree.Element | None = description.find("ModelVariables")
    if variables_element is None:
        raise ValueError("FMU has no ModelVariables: " + fmu_path.name)
    else:
        pass
    all_names: set[str] = set()
    input_names: set[str] = set()
    output_names: set[str] = set()
    variable: ElementTree.Element
    for variable in variables_element:
        variable_name: str | None = variable.get("name")
        causality: str | None = variable.get("causality")
        if variable_name is None or variable_name in all_names:
            raise ValueError("FMU variable name is missing or duplicated")
        else:
            all_names.add(variable_name)
        if causality == "input":
            input_names.add(variable_name)
        elif causality == "output":
            output_names.add(variable_name)
        else:
            pass
    return all_names, input_names, output_names


def transform_csv(
    source_path: Path, destination_path: Path, expected_names: set[str]
) -> tuple[float, float]:
    """Validate one numeric companion CSV and quote only its header.

    :param source_path: Canonical CSV input.
    :param destination_path: New derived CSV path.
    :param expected_names: Exact model-variable set after the time column.
    :return: First and last time values.
    """
    # Apply the pinned tools-page constraints before deriving content.
    maximum_size_bytes: int = 1_000_000
    numeric_pattern: str = r"[+-]?(?:(?:\d+\.\d*|\.\d+|\d+)(?:[eE][+-]?\d+)?)"
    if source_path.stat().st_size >= maximum_size_bytes:
        raise ValueError("CSV is not below one megabyte: " + source_path.name)
    else:
        pass
    with source_path.open("r", encoding="utf-8", newline="") as source_stream:
        rows: list[list[str]] = list(csv.reader(source_stream, strict=True))
    if len(rows) < 2:
        raise ValueError("CSV must contain a header and data")
    else:
        header: list[str] = rows[0]
    header_names: list[str] = header[1:]
    if (
        len(header) < 2
        or header[0] != "time"
        or len(set(header)) != len(header)
        or set(header_names) != expected_names
    ):
        raise ValueError("CSV header does not match the FMU variables")
    else:
        pass

    output_lines: list[str] = list()
    quoted_header: list[str] = list()
    header_name: str
    for header_name in header:
        quoted_header.append('"' + header_name.replace('"', '""') + '"')
    output_lines.append(",".join(quoted_header))
    # Repeated event instants are valid, but time cannot decrease.
    previous_time: float | None = None
    row: list[str]
    for row in rows[1:]:
        if len(row) != len(header):
            raise ValueError("CSV row width differs from its header")
        else:
            pass
        cell: str
        for cell in row:
            if re.fullmatch(numeric_pattern, cell) is None:
                raise ValueError("CSV contains a non-C-style numeric cell")
            else:
                pass
        current_time: float = float(row[0])
        if not math.isfinite(current_time):
            raise ValueError("CSV time must be finite")
        elif previous_time is not None and current_time < previous_time:
            raise ValueError("CSV time must be monotonically increasing")
        else:
            previous_time = current_time
        output_lines.append(",".join(row))
    destination_path.write_text(
        "\n".join(output_lines) + "\n", encoding="utf-8", newline="\n"
    )
    if destination_path.stat().st_size >= maximum_size_bytes:
        raise ValueError("Derived CSV is not below one megabyte")
    else:
        pass
    first_time: float = float(rows[1][0])
    last_time: float = float(rows[-1][0])
    return first_time, last_time

def validate_reference_options(path: Path) -> tuple[float, float]:
    """Validate the required reference options before copying them.

    :param path: Canonical ``_ref.opt`` file.
    :return: Required reference start and stop times.
    """
    required_names: set[str] = set(("StartTime", "StopTime", "StepSize", "RelTol"))
    allowed_names: set[str] = set((
        "StartTime", "StopTime", "StepSize", "RelTol", "AbsTol",
        "SolverType", "OutputIntervalLength",
    ))
    option_values: dict[str, str] = dict()
    with path.open("r", encoding="utf-8", newline="") as options_stream:
        rows: list[list[str]] = list(csv.reader(options_stream, strict=True))
    row: list[str]
    for row in rows:
        if len(row) != 2 or row[0] not in allowed_names or row[0] in option_values:
            raise ValueError("Malformed or duplicate reference option")
        else:
            option_values[row[0]] = row[1]
    if not required_names.issubset(set(option_values)):
        raise ValueError("Reference options omit a required value")
    else:
        pass
    numeric_name: str
    for numeric_name in required_names.union(set(("AbsTol", "OutputIntervalLength"))):
        numeric_value: str | None = option_values.get(numeric_name, None)
        if numeric_value is not None and not math.isfinite(float(numeric_value)):
            raise ValueError("Reference option must be finite: " + numeric_name)
        else:
            pass
    start_time: float = float(option_values["StartTime"])
    stop_time: float = float(option_values["StopTime"])
    if stop_time < start_time:
        raise ValueError("Reference StopTime precedes StartTime")
    else:
        pass
    return start_time, stop_time

def write_cell_readme(path: Path, cell: CatalogCell) -> None:
    """Write the official-name companion notice for one FMU.

    :param path: Destination ``Readme.txt`` path.
    :param cell: Catalog identity represented by the folder.
    :return: ``None``.
    """
    interface_name: str = "Co-Simulation" if cell.interface == "cs" else "Model Exchange"
    content: str = (
        cell.model_name + "\n\n"
        + "VeraGrid " + cell.family + " standard electrical example exported as FMI "
        + cell.fmi_version + " " + interface_name + " for win64.\n\n"
        + "The input trajectory exercises physical events and the reference solution contains "
        + "the expected VeraGrid/FMPy response. The exact archive was also imported by "
        + "MATLAB/Simulink R2025b Update 1; FMI 2.0 and 3.0 variants were additionally "
        + "imported by DIgSILENT PowerFactory 2025 SP4.\n\n"
        + "Publication status: READY_FOR_PUBLICATION. External distribution status: "
        + "PENDING_PUBLIC_URL_ACTIVATION_AFTER_INTEGRATION. This is vendor-provided "
        + "compatibility evidence, not official certification by the Modelica Association "
        + "or FMI Project.\n"
        + "Certification: NOT_OFFICIAL_FMI_CERTIFICATION.\n\n"
        + "See the root LICENSE.md and SOURCE.md for licensing and corresponding-source information.\n"
    )
    path.write_text(content, encoding="utf-8", newline="\n")


def validate_publication_tree(
    publication_root: Path, cells: tuple[CatalogCell, ...]
) -> None:
    """Validate the closed derived tree after every file has been written.

    :param publication_root: Staged or published candidate root.
    :param cells: Expected catalog cells.
    :return: ``None``.
    """
    sums_path: Path = publication_root / "SHA256SUMS"
    inventory: dict[str, str] = dict()
    line: str
    for line in sums_path.read_text(encoding="utf-8").splitlines():
        parts: list[str] = line.split("  ", maxsplit=1)
        if len(parts) != 2 or parts[1] in inventory:
            raise ValueError("Malformed derived SHA256SUMS")
        else:
            inventory[parts[1]] = parts[0]
    # Close each inventory so undeclared files cannot enter.
    actual_paths: set[str] = set()
    file_path: Path
    for file_path in publication_root.rglob("*"):
        if file_path.is_file() and file_path != sums_path:
            actual_paths.add(file_path.relative_to(publication_root).as_posix())
        else:
            pass
    if set(inventory) != actual_paths:
        raise ValueError("Derived SHA256SUMS does not close the publication tree")
    else:
        pass
    relative_name: str
    expected_hash: str
    for relative_name, expected_hash in inventory.items():
        with (publication_root / relative_name).open("rb") as derived_stream:
            actual_hash: str = hashlib.file_digest(derived_stream, "sha256").hexdigest()
        if actual_hash != expected_hash:
            raise ValueError("Derived checksum mismatch: " + relative_name)
        else:
            pass
    if len(cells) != 18:
        raise ValueError("Derived publication does not contain 18 cells")
    else:
        pass
    required_publication_notice: str = "READY_FOR_PUBLICATION"
    required_distribution_notice: str = "PENDING_PUBLIC_URL_ACTIVATION_AFTER_INTEGRATION"
    root_readme: str = (publication_root / "README.md").read_text(encoding="utf-8")
    if (
        required_publication_notice not in root_readme
        or required_distribution_notice not in root_readme
        or "NOT_OFFICIAL_FMI_CERTIFICATION" not in root_readme
    ):
        raise ValueError("Root publication status is incomplete")
    else:
        pass
    source_notice: str = (publication_root / "SOURCE.md").read_text(encoding="utf-8")
    if (
        "https://github.com/SanPen/VeraGrid" not in source_notice
        or "1814ed5f77e0f162df6b9c0809ef2fb97ddda9fd" not in source_notice
        or "419bba882def3c6a6514f0a17b41cee19dfd4a94aff72dc6ecbe230fcdfd6189" not in source_notice
        or required_publication_notice not in source_notice
        or required_distribution_notice not in source_notice
    ):
        raise ValueError("Derived source provenance is incomplete")
    else:
        pass
    cell: CatalogCell
    for cell in cells:
        cell_root: Path = publication_root / cell.fmu_relative_path.parent
        cell_readme: str = (cell_root / "Readme.txt").read_text(encoding="utf-8")
        if (
            required_publication_notice not in cell_readme
            or required_distribution_notice not in cell_readme
            or "NOT_OFFICIAL_FMI_CERTIFICATION" not in cell_readme
        ):
            raise ValueError("Cell publication status is incomplete")
        else:
            pass


def prepare_tools_page_examples(catalog_root: Path, output_root: Path) -> Path:
    """Create and atomically publish the derived tools-page candidate tree.

    :param catalog_root: Root of the sealed canonical win64 catalog.
    :param output_root: Absent destination for the derived candidate.
    :return: Published derived root.
    """
    # Resolve roots once so staging uses stable identities.
    source_root: Path = catalog_root.resolve()
    destination_root: Path = output_root.resolve()
    stage_root: Path = destination_root.parent / ("." + destination_root.name + "-stage")
    if destination_root.exists() or stage_root.exists():
        raise FileExistsError("Output and staging roots must both be absent")
    else:
        pass
    canonical_manifest_before: bytes = (source_root / "manifest.json").read_bytes()
    canonical_sums_before: bytes = (source_root / "SHA256SUMS").read_bytes()
    inventory: dict[str, str] = load_checksum_inventory(source_root)
    cells: tuple[CatalogCell, ...] = load_catalog_cells(source_root, inventory)
    # Build privately and expose the result only after validation.
    publication_succeeded: bool = False
    try:
        stage_root.mkdir(parents=True)
        # Preserve the canonical license while deriving truthful public source provenance.
        shutil.copyfile(source_root / "LICENSE.md", stage_root / "LICENSE.md")
        derived_source_notice: str = (
            "# Corresponding source\n\n"
            "This FMU is a pre-publication executable built from VeraGrid source under MPL-2.0.\n\n"
            "Target public origin: https://github.com/SanPen/VeraGrid\n"
            "Base source commit: 1814ed5f77e0f162df6b9c0809ef2fb97ddda9fd\n"
            "Recipe SHA-256: 419bba882def3c6a6514f0a17b41cee19dfd4a94aff72dc6ecbe230fcdfd6189\n"
            "Relevant source: src/VeraGridEngine/IO/fmu and "
            "src/VeraGridEngine/Templates/Rms/international_standards.\n"
            "Recipe: examples/fmi/veragrid_standard_examples/"
            "generate_standard_examples.py\n\n"
            "Publication status: READY_FOR_PUBLICATION.\n"
            "External distribution status: "
            "PENDING_PUBLIC_URL_ACTIVATION_AFTER_INTEGRATION.\n"
            "Activation condition: the exact source commit, recipe, and examples must be "
            "available together at the selected public URL after CTO integration before "
            "distribution.\n"
        )
        (stage_root / "SOURCE.md").write_text(
            derived_source_notice, encoding="utf-8", newline="\n"
        )
        root_readme: str = (
            "# VeraGrid FMI tools-page candidate examples\n\n"
            "Publication status: **READY_FOR_PUBLICATION**. External distribution status: "
            "**PENDING_PUBLIC_URL_ACTIVATION_AFTER_INTEGRATION**. The numerical and "
            "formatting evidence is complete; publication awaits activation of the selected "
            "public URL after CTO integration. This derived view is not an official "
            "FMI certification or accepted tools-list entry.\n\n"
            "Certification: NOT_OFFICIAL_FMI_CERTIFICATION.\n\n"
            "It contains 18 win64 FMUs: GENSAL, TGOV1 and ESDC2A as FMI 1.0, 2.0 and "
            "3.0 Co-Simulation and Model Exchange. FMU bytes, licensing and source notices "
            "are identical to the sealed canonical catalog; only companion CSV headers and "
            "per-cell Readme.txt files are derived for the pinned tools-page format.\n"
        )
        (stage_root / "README.md").write_text(root_readme, encoding="utf-8", newline="\n")
        # Derive each folder from one authenticated canonical cell.
        manifest_cells: list[dict[str, str]] = list()
        cell: CatalogCell
        for cell in cells:
            source_cell_root: Path = source_root / cell.fmu_relative_path.parent
            target_cell_root: Path = stage_root / cell.fmu_relative_path.parent
            target_cell_root.mkdir(parents=True)
            source_fmu: Path = source_root / cell.fmu_relative_path
            target_fmu: Path = stage_root / cell.fmu_relative_path
            shutil.copyfile(source_fmu, target_fmu)
            with target_fmu.open("rb") as target_stream:
                target_hash: str = hashlib.file_digest(target_stream, "sha256").hexdigest()
            if target_hash != cell.fmu_sha256:
                raise ValueError("Derived FMU identity changed")
            else:
                pass
            all_names: set[str]
            input_names: set[str]
            output_names: set[str]
            all_names, input_names, output_names = read_model_variable_names(source_fmu, cell)
            if not input_names.issubset(all_names) or not output_names.issubset(all_names):
                raise ValueError("FMU port classification is inconsistent")
            else:
                pass
            stem: str = cell.model_name
            input_source: Path = source_cell_root / (stem + "_in.csv")
            reference_source: Path = source_cell_root / (stem + "_ref.csv")
            options_source: Path = source_cell_root / (stem + "_ref.opt")
            if input_source.is_file():
                transform_csv(input_source, target_cell_root / input_source.name, input_names)
            elif len(input_names) == 0:
                pass
            else:
                raise ValueError("FMU inputs exist but _in.csv is missing")
            reference_times: tuple[float, float] = transform_csv(
                reference_source, target_cell_root / reference_source.name, output_names
            )
            option_times: tuple[float, float] = validate_reference_options(options_source)
            if reference_times != option_times:
                raise ValueError("Reference CSV does not span StartTime through StopTime")
            else:
                pass
            shutil.copyfile(options_source, target_cell_root / options_source.name)
            write_cell_readme(target_cell_root / "Readme.txt", cell)
            manifest_cell: dict[str, str] = dict()
            manifest_cell["family"] = cell.family
            manifest_cell["fmi_version"] = cell.fmi_version
            manifest_cell["interface"] = cell.interface
            manifest_cell["model_name"] = cell.model_name
            manifest_cell["fmu_path"] = cell.fmu_relative_path.as_posix()
            manifest_cell["fmu_sha256"] = cell.fmu_sha256
            manifest_cells.append(manifest_cell)
        derived_manifest: dict[str, object] = dict()
        derived_manifest["schema"] = "veragrid.fmi-tools-page-candidate/1"
        derived_manifest["status"] = "READY_FOR_PUBLICATION"
        derived_manifest["distribution_status"] = "PENDING_PUBLIC_URL_ACTIVATION_AFTER_INTEGRATION"
        derived_manifest["sealed_dossier_sha256"] = "2f03730c0c05f1148bac2f86a3ab26e5a0d2562e6a839c0e8017fa7feb097d72"
        derived_manifest["canonical_manifest_sha256"] = "7099296e4360555daa1ca14f854f3c6b7f11b1c6b0ba38e5e603b9896e726113"
        derived_manifest["canonical_sha256sums_sha256"] = "2c86682dbf6f9fc5374b32261907eae87e1cbe8647f80d1ea5c2c53ccce90e4e"
        derived_manifest["cells"] = manifest_cells
        (stage_root / "manifest.json").write_text(
            json.dumps(derived_manifest, indent=2, sort_keys=True) + "\n",
            encoding="utf-8", newline="\n",
        )
        # Close outputs deterministically before atomic publication.
        checksum_lines: list[str] = list()
        staged_file: Path
        for staged_file in sorted(stage_root.rglob("*")):
            if staged_file.is_file() and staged_file.name != "SHA256SUMS":
                with staged_file.open("rb") as staged_stream:
                    staged_hash: str = hashlib.file_digest(staged_stream, "sha256").hexdigest()
                staged_name: str = staged_file.relative_to(stage_root).as_posix()
                checksum_lines.append(staged_hash + "  " + staged_name)
            else:
                pass
        (stage_root / "SHA256SUMS").write_text(
            "\n".join(checksum_lines) + "\n", encoding="utf-8", newline="\n"
        )
        # Atomic rename is the only operation that exposes the candidate.
        validate_publication_tree(stage_root, cells)
        stage_root.rename(destination_root)
        publication_succeeded = True
    finally:
        if not publication_succeeded and stage_root.exists():
            shutil.rmtree(stage_root)
        else:
            pass
    if canonical_manifest_before != (source_root / "manifest.json").read_bytes():
        raise RuntimeError("Canonical manifest changed during derivation")
    elif canonical_sums_before != (source_root / "SHA256SUMS").read_bytes():
        raise RuntimeError("Canonical SHA256SUMS changed during derivation")
    else:
        pass
    return destination_root


def build_argument_parser() -> argparse.ArgumentParser:
    """Build the explicit command-line parser.

    :return: Configured argument parser.
    """
    parser: argparse.ArgumentParser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--catalog-root", required=True, type=Path)
    parser.add_argument("--output-root", required=True, type=Path)
    return parser


def main() -> None:
    """Prepare one derived candidate from explicit command-line paths.

    :return: ``None``.
    """
    parser: argparse.ArgumentParser = build_argument_parser()
    arguments: argparse.Namespace = parser.parse_args()
    published_root: Path = prepare_tools_page_examples(
        arguments.catalog_root, arguments.output_root
    )
    print("Prepared READY_FOR_PUBLICATION candidate at " + str(published_root))


if __name__ == "__main__":
    main()
else:
    pass
