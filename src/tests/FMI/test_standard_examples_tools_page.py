"""Focused tests for the FMI tools-page candidate builder."""

import ast
import hashlib
import json
import tempfile
from pathlib import Path

import pytest

from examples.fmi.veragrid_standard_examples.prepare_tools_page_examples import (
    load_catalog_cells,
    load_checksum_inventory,
    prepare_tools_page_examples,
    transform_csv,
)


def _catalog_root() -> Path:
    """Return the adjacent sealed catalog root.

    :return: Absolute path to ``published/win64``.
    """
    return (
        Path(__file__).resolve().parents[3]
        / "examples"
        / "fmi"
        / "veragrid_standard_examples"
        / "published"
        / "win64"
    )


def test_module_imports_only_standard_library() -> None:
    """Keep the formatter independent of FMU-generation runtime imports."""
    module_path: Path = _catalog_root().parents[1] / "prepare_tools_page_examples.py"
    syntax_tree: ast.Module = ast.parse(module_path.read_text(encoding="utf-8"))
    allowed_roots: set[str] = set((
        "argparse", "csv", "hashlib", "json", "math", "re", "shutil",
        "pathlib", "xml", "zipfile",
    ))
    imported_roots: set[str] = set()
    syntax_node: ast.AST
    for syntax_node in ast.walk(syntax_tree):
        if isinstance(syntax_node, ast.Import):
            imported_name: ast.alias
            for imported_name in syntax_node.names:
                imported_roots.add(imported_name.name.split(".", maxsplit=1)[0])
        elif isinstance(syntax_node, ast.ImportFrom) and syntax_node.module is not None:
            imported_roots.add(syntax_node.module.split(".", maxsplit=1)[0])
        else:
            pass
    assert imported_roots == allowed_roots


def test_canonical_inventory_and_cells_are_closed() -> None:
    """Enforce the same sealed identities and 94-entry closure as replay tooling."""
    catalog_root: Path = _catalog_root()
    inventory: dict[str, str] = load_checksum_inventory(catalog_root)
    assert len(inventory) == 94
    assert len(load_catalog_cells(catalog_root, inventory)) == 18


def test_transform_csv_quotes_only_header_and_retains_event_duplicates() -> None:
    """Produce official header syntax without changing right-continuous events."""
    with tempfile.TemporaryDirectory() as temporary_name:
        temporary_root: Path = Path(temporary_name)
        source_path: Path = temporary_root / "source.csv"
        destination_path: Path = temporary_root / "destination.csv"
        source_path.write_text(
            "time,u\n0.0,0\n0.2,0\n0.2,1\n1.0,1\n",
            encoding="utf-8", newline="\n",
        )
        transform_csv(source_path, destination_path, set(("u",)))
        assert destination_path.read_text(encoding="utf-8") == (
            '"time","u"\n0.0,0\n0.2,0\n0.2,1\n1.0,1\n'
        )


def test_transform_csv_rejects_unknown_names_and_decreasing_time() -> None:
    """Reject both model-description drift and non-monotonic samples."""
    with tempfile.TemporaryDirectory() as temporary_name:
        temporary_root: Path = Path(temporary_name)
        source_path: Path = temporary_root / "source.csv"
        destination_path: Path = temporary_root / "destination.csv"
        source_path.write_text(
            "time,wrong\n0.0,0\n1.0,1\n",
            encoding="utf-8", newline="\n",
        )
        with pytest.raises(ValueError, match="header"):
            transform_csv(source_path, destination_path, set(("u",)))
        source_path.write_text(
            "time,u\n0.0,0\n1.0,1\n0.5,2\n",
            encoding="utf-8", newline="\n",
        )
        with pytest.raises(ValueError, match="monotonically"):
            transform_csv(source_path, destination_path, set(("u",)))


def test_real_catalog_derivation_preserves_identities_and_status() -> None:
    """Replay the complete 18-cell derivation against the committed catalog."""
    catalog_root: Path = _catalog_root()
    manifest_before: bytes = (catalog_root / "manifest.json").read_bytes()
    sums_before: bytes = (catalog_root / "SHA256SUMS").read_bytes()
    with tempfile.TemporaryDirectory() as temporary_name:
        output_root: Path = Path(temporary_name) / "win64"
        prepare_tools_page_examples(catalog_root, output_root)
        derived_manifest: dict[str, object] = json.loads(
            (output_root / "manifest.json").read_text(encoding="utf-8")
        )
        cells_value: object = derived_manifest.get("cells", None)
        assert derived_manifest["status"] == "READY_FOR_PUBLICATION"
        assert derived_manifest["distribution_status"] == (
            "PENDING_PUBLIC_URL_ACTIVATION_AFTER_INTEGRATION"
        )
        assert derived_manifest["sealed_dossier_sha256"] == (
            "2f03730c0c05f1148bac2f86a3ab26e5a0d2562e6a839c0e8017fa7feb097d72"
        )
        assert isinstance(cells_value, list)
        assert len(cells_value) == 18
        assert (output_root / "LICENSE.md").read_bytes() == (
            catalog_root / "LICENSE.md"
        ).read_bytes()
        source_notice: str = (output_root / "SOURCE.md").read_text(encoding="utf-8")
        assert "https://github.com/SanPen/VeraGrid" in source_notice
        assert "1814ed5f77e0f162df6b9c0809ef2fb97ddda9fd" in source_notice
        assert "419bba882def3c6a6514f0a17b41cee19dfd4a94aff72dc6ecbe230fcdfd6189" in source_notice
        assert "READY_FOR_PUBLICATION" in source_notice
        assert "PENDING_PUBLIC_URL_ACTIVATION_AFTER_INTEGRATION" in source_notice
        readme_paths: list[Path] = list(output_root.rglob("Readme.txt"))
        assert len(readme_paths) == 18
        readme_path: Path
        for readme_path in readme_paths:
            readme_text: str = readme_path.read_text(encoding="utf-8")
            assert "READY_FOR_PUBLICATION" in readme_text
            assert (
                "PENDING_PUBLIC_URL_ACTIVATION_AFTER_INTEGRATION" in readme_text
            )
            assert "NOT_OFFICIAL_FMI_CERTIFICATION" in readme_text
        csv_path: Path
        for csv_path in output_root.rglob("*.csv"):
            first_line: str = csv_path.read_text(encoding="utf-8").splitlines()[0]
            assert first_line.startswith('"time",')
            assert first_line.endswith('"')
        with pytest.raises(FileExistsError):
            prepare_tools_page_examples(catalog_root, output_root)
    assert manifest_before == (catalog_root / "manifest.json").read_bytes()
    assert sums_before == (catalog_root / "SHA256SUMS").read_bytes()


def test_tools_entry_candidate_is_ready_pending_stable_public_location() -> None:
    """Keep integration and native-platform publication gates explicit."""
    tools_root: Path = _catalog_root().parents[1] / "tools_page"
    entry_value: object = json.loads(
        (tools_root / "tools-list-entry.candidate.json").read_text(encoding="utf-8")
    )
    gate_value: object = json.loads(
        (tools_root / "submission-gates.json").read_text(encoding="utf-8")
    )
    assert isinstance(entry_value, dict)
    expected_keys: set[str] = set((
        "name", "license", "url", "logo", "vendor", "vendorURL",
        "description", "features", "platforms", "interfaces", "fmiVersions",
        "fmuExport", "fmuImport", "layeredStandards", "examplesURL",
    ))
    assert set(entry_value) == expected_keys
    assert entry_value["vendor"] == "eRoots Analytics"
    assert entry_value["url"] == "https://github.com/SanPen/VeraGrid"
    assert entry_value["platforms"] == [
        "macOS", "Linux", "Windows", "Source Code",
    ]
    assert entry_value["logo"] == "eroots-analytics.svg"
    assert entry_value["examplesURL"] == (
        "https://github.com/SanPen/VeraGrid/tree/master/examples/fmi"
    )
    logo_path: Path = tools_root / entry_value["logo"]
    with logo_path.open("rb") as logo_stream:
        logo_sha256: str = hashlib.file_digest(logo_stream, "sha256").hexdigest()
    assert logo_sha256 == "28d5a48d00f6b523dd7199b3d0eb90b2e0455a5cc9d054b917addfc2a86a6d60"
    assert isinstance(gate_value, dict)
    assert gate_value["status"] == "READY_FOR_CTO_INTEGRATION"
    assert gate_value["distribution_status"] == (
        "PENDING_PUBLIC_URL_ACTIVATION_AFTER_INTEGRATION"
    )
    unresolved_gates: object = gate_value["unresolved_gates"]
    assert isinstance(unresolved_gates, list)
    assert unresolved_gates == [
        "PUBLIC_URL_ACTIVATION_AFTER_INTEGRATION",
        "NATIVE_LINUX_AND_MACOS_EXAMPLE_PACKAGES",
    ]
    assert gate_value["deferred_actions"] == [
        "NATIVE_PLATFORM_PUBLICATION_CASE",
        "UPSTREAM_PULL_REQUEST_AUTHORIZATION",
    ]
