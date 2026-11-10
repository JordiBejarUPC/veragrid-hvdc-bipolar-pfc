# This Source Code Form is subject to the terms of the Mozilla Public
# License, v. 2.0. If a copy of the MPL was not distributed with this
# file, You can obtain one at https://mozilla.org/MPL/2.0/.
# SPDX-License-Identifier: MPL-2.0
"""Discover standalone RMS and EMT template builders for the catalogue."""

from __future__ import annotations

import ast
import importlib
from collections.abc import Callable
from pathlib import Path

from VeraGridEngine.Devices.Dynamic.var_factory import VarFactory


def get_standalone_template_builders(mode_name: str) -> list[tuple[str, str, Callable[[VarFactory], object]]]:
    """Return importable top-level builders that need only a variable factory.

    :param mode_name: ``Rms`` or ``Emt`` template directory name.
    :return: Module label, builder name, and callable for each eligible model.
    """
    package_name: str = f"VeraGridEngine.Templates.{mode_name}"
    package_module: object = importlib.import_module(package_name)
    package_path: object | None = package_module.__dict__.get("__path__", None)
    builders: list[tuple[str, str, Callable[[VarFactory], object]]] = list()
    if isinstance(package_path, list) or isinstance(package_path, tuple):
        package_directory: Path = Path(package_path[0])
        source_path: Path
        for source_path in sorted(package_directory.glob("*_template.py")):
            module_name: str = source_path.stem
            qualified_module_name: str = f"{package_name}.{module_name}"
            module_builders: list[str] = get_standalone_builder_names(
                source_path=source_path,
                result_type_name=f"{mode_name}ModelTemplate",
            )
            module: object = importlib.import_module(qualified_module_name)
            builder_name: str
            for builder_name in module_builders:
                builder: object | None = module.__dict__.get(builder_name, None)
                if callable(builder):
                    builders.append((module_name, builder_name, builder))
                else:
                    pass
    else:
        pass
    return builders


def get_standalone_builder_names(source_path: Path, result_type_name: str) -> list[str]:
    """Select standalone builder definitions from one template source file.

    :param source_path: Python template module to inspect without executing it.
    :param result_type_name: Required RMS or EMT template return annotation.
    :return: Builder names accepting a variable factory and optional arguments.
    """
    source_text: str = source_path.read_text(encoding="utf-8")
    module_tree: ast.Module = ast.parse(source_text, filename=str(source_path))
    builder_names: list[str] = list()
    node: ast.stmt
    for node in module_tree.body:
        if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)):
            return_annotation: str = ast.unparse(node.returns) if node.returns is not None else ""
            if is_standalone_builder(function_node=node, result_type_name=result_type_name,
                                     return_annotation=return_annotation):
                builder_names.append(node.name)
            else:
                pass
        else:
            pass
    return builder_names


def is_standalone_builder(function_node: ast.FunctionDef | ast.AsyncFunctionDef, result_type_name: str,
                          return_annotation: str) -> bool:
    """Check whether one definition is a directly instantiable device model.

    :param function_node: Parsed function declaration.
    :param result_type_name: Required RMS or EMT template return annotation.
    :param return_annotation: Unparsed return annotation.
    :return: ``True`` when the builder has only a factory plus optional inputs.
    """
    excluded_tokens: tuple[str, ...] = ("governor", "exciter", "stabilizer", "empty")
    parameter_names: list[str] = list(argument.arg for argument in function_node.args.args)
    is_template_builder: bool = (
        (function_node.name.startswith("get_") or function_node.name.startswith("build_"))
        and "template" in function_node.name
        and result_type_name in return_annotation
    )
    is_control: bool = any(token in function_node.name.lower() for token in excluded_tokens)
    has_factory: bool = len(parameter_names) > 0 and parameter_names[0] in ("vf", "vfactory", "var_factory")
    optional_parameter_count: int = len(function_node.args.defaults)
    required_parameter_count: int = len(parameter_names) - optional_parameter_count
    if is_template_builder and not is_control and has_factory and required_parameter_count == 1:
        return True
    else:
        return False
