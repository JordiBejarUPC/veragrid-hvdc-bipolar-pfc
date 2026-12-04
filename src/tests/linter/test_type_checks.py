# This Source Code Form is subject to the terms of the Mozilla Public
# License, v. 2.0. If a copy of the MPL was not distributed with this
# file, You can obtain one at https://mozilla.org/MPL/2.0/.
# SPDX-License-Identifier: MPL-2.0
from __future__ import annotations

import ast
import json
import subprocess
from pathlib import Path
from typing import Any

import pyright
import pytest

REPO_ROOT: Path = Path(__file__).resolve().parents[3]
PYRIGHT_CONFIG: Path = REPO_ROOT / "pyrightconfig.json"

# Modules in VeraGrid / VeraGridEngine kept strictly free of static pyright errors and missing annotations.
PYRIGHT_TARGETS: tuple[str, ...] = (
    "src/VeraGrid/Gui/Main/window_manager.py",
    "src/VeraGrid/Gui/DataBase/__init__.py",
    "src/VeraGrid/Gui/Diagrams/__init__.py",
    "src/VeraGrid/Gui/Results/__init__.py",
    "src/VeraGrid/Gui/DataBase/update_gui_file.py",
    "src/VeraGrid/Gui/Diagrams/update_gui_file.py",
    "src/VeraGrid/Gui/Results/update_gui_file.py",
)


@pytest.mark.parametrize("target", PYRIGHT_TARGETS)
def test_pyright_module_type_checks(target: str) -> None:
    """
    Run ``pyright`` static type analysis on ``target`` via the Python API.

    :param target: Repository-relative Python module path to type-check.
    :return: None.
    """
    assert PYRIGHT_CONFIG.exists(), f"Missing pyright configuration at {PYRIGHT_CONFIG}"

    target_path: Path = REPO_ROOT / target
    completed: subprocess.CompletedProcess[str] | subprocess.CompletedProcess[bytes] = pyright.run(
        "--project",
        str(PYRIGHT_CONFIG),
        "--outputjson",
        str(target_path),
        capture_output=True,
        text=True,
    )

    stdout_text: str = completed.stdout if isinstance(completed.stdout, str) else completed.stdout.decode("utf-8")
    assert stdout_text.strip(), (
        f"pyright produced no JSON output for {target} (exit={completed.returncode})"
    )

    payload: dict[str, Any] = json.loads(stdout_text)
    diagnostics: list[dict[str, Any]] = payload.get("generalDiagnostics", list())
    errors: list[str] = list()
    diag: dict[str, Any]
    for diag in diagnostics:
        if diag.get("severity") == "error":
            file_path: str = str(diag.get("file", "<unknown>"))
            start: dict[str, Any] = diag.get("range", dict()).get("start", dict())
            line: int = int(start.get("line", 0)) + 1
            col: int = int(start.get("character", 0)) + 1
            rule: str = str(diag.get("rule", "pyright"))
            message: str = str(diag.get("message", ""))
            errors.append(f"{file_path}:{line}:{col}: [{rule}] {message}")
        else:
            pass

    assert not errors, f"Pyright static type errors in {target}:\n" + "\n".join(errors)


@pytest.mark.parametrize("target", PYRIGHT_TARGETS)
def test_function_annotations_complete(target: str) -> None:
    """
    Verify every function in ``target`` declares parameter and return type annotations.

    :param target: Repository-relative Python module path to inspect.
    :return: None.
    """
    target_path: Path = REPO_ROOT / target
    tree: ast.AST = ast.parse(target_path.read_text(encoding="utf-8"), filename=str(target_path))
    missing: list[str] = list()

    node: ast.AST
    for node in ast.walk(tree):
        if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)):
            all_args: list[ast.arg] = list()
            all_args.extend(node.args.posonlyargs)
            all_args.extend(node.args.args)
            all_args.extend(node.args.kwonlyargs)

            arg: ast.arg
            for arg in all_args:
                if arg.arg in ("self", "cls"):
                    pass
                elif arg.annotation is None:
                    missing.append(f"{target}:{node.lineno}: {node.name}() missing annotation on '{arg.arg}'")
                else:
                    pass

            if node.args.vararg is not None and node.args.vararg.annotation is None:
                missing.append(f"{target}:{node.lineno}: {node.name}() missing annotation on '*{node.args.vararg.arg}'")
            else:
                pass

            if node.args.kwarg is not None and node.args.kwarg.annotation is None:
                missing.append(f"{target}:{node.lineno}: {node.name}() missing annotation on '**{node.args.kwarg.arg}'")
            else:
                pass

            if node.returns is None:
                missing.append(f"{target}:{node.lineno}: {node.name}() missing return annotation")
            else:
                pass
        else:
            pass

    assert not missing, f"Missing type annotations in {target}:\n" + "\n".join(missing)
