# This Source Code Form is subject to the terms of the Mozilla Public
# License, v. 2.0. If a copy of the MPL was not distributed with this
# file, You can obtain one at https://mozilla.org/MPL/2.0/.
# SPDX-License-Identifier: MPL-2.0
from __future__ import annotations

from argparse import ArgumentParser
from importlib.util import module_from_spec, spec_from_file_location
from pathlib import Path
import subprocess
import sys

from VeraGridEngine.enumerations import NativeCompilerFramework
from VeraGridEngine.IO.fmu.compiler import FmuCompilerSession, fmu_compiler_available
from VeraGridEngine.IO.fmu.exporter_me.api import export_fmu_me
from VeraGridEngine.IO.fmu.exporter_me.config import ExportConfig
from VeraGridEngine.IO.native_compiler.compiler_interface import NativeCompilerSelection
from VeraGridEngine.IO.native_compiler.selected_interface import save_local_llvm_selection


def _load_module(module_path: Path):
    spec = spec_from_file_location(module_path.stem, module_path)
    if spec is None or spec.loader is None:
        raise ImportError(f"Could not import module from {module_path}")
    module = module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def build_parser() -> ArgumentParser:
    parser = ArgumentParser(description="Export a VeraGrid Block model as FMI 2.0 Model Exchange")
    parser.add_argument("--module", required=True, help="Path to a Python module that builds the model")
    parser.add_argument("--factory", required=True, help="Factory callable that returns the Block model")
    parser.add_argument("--model-name", required=True)
    parser.add_argument("--output", required=True)
    parser.add_argument("--relative-tolerance", type=float, default=1e-6)
    parser.add_argument("--llvm-bin-dir", help="Absolute bin directory of installed LLVM")
    parser.add_argument("--llvm-support-dir", help="Absolute MinGW/UCRT support root on Windows")
    parser.add_argument("--llvm-sdk-dir", help="Absolute native macOS SDK root")
    parser.add_argument("--remember-llvm", action="store_true", help="Save this validated LLVM selection for later runs")
    return parser


def main(argv: list[str] | None = None) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)
    compiler_selection: NativeCompilerSelection | None = None
    if args.llvm_bin_dir is None:
        if args.llvm_support_dir is not None or args.llvm_sdk_dir is not None or args.remember_llvm:
            parser.error("--llvm-support-dir, --llvm-sdk-dir and --remember-llvm require --llvm-bin-dir")
        else:
            pass
    else:
        binary_root: Path = Path(args.llvm_bin_dir)
        if sys.platform == "win32":
            support_root: Path | None = Path(args.llvm_support_dir) if args.llvm_support_dir else binary_root.parent
            sdk_root: Path | None = None
        else:
            support_root = Path(args.llvm_support_dir) if args.llvm_support_dir else None
            if sys.platform == "darwin" and args.llvm_sdk_dir is None:
                sdk_result: subprocess.CompletedProcess[str] = subprocess.run(
                    ("/usr/bin/xcrun", "--sdk", "macosx", "--show-sdk-path"),
                    check=False, capture_output=True, text=True, timeout=10.0, shell=False,
                )
                if sdk_result.returncode == 0:
                    sdk_root = Path(sdk_result.stdout.strip())
                else:
                    parser.error("A native macOS SDK is required; pass --llvm-sdk-dir")
            else:
                sdk_root = Path(args.llvm_sdk_dir) if args.llvm_sdk_dir else None
        compiler_selection = NativeCompilerSelection(
            NativeCompilerFramework.LOCAL_LLVM,
            binary_root=binary_root,
            support_root=support_root,
            sdk_root=sdk_root,
        )
        if fmu_compiler_available(compiler_selection):
            pass
        else:
            parser.error("The selected LLVM installation cannot link a native shared library")
    module = _load_module(Path(args.module))
    factory = getattr(module, args.factory)
    model = factory()
    compiler_session: FmuCompilerSession | None = (
        FmuCompilerSession(compiler_selection) if compiler_selection is not None else None
    )
    try:
        output = export_fmu_me(
            model,
            ExportConfig(
                model_name=args.model_name,
                output_path=Path(args.output),
                relative_tolerance=args.relative_tolerance,
            ),
            compiler_session=compiler_session,
        )
    finally:
        if compiler_session is not None:
            compiler_session.close()
        else:
            pass
    if args.remember_llvm and compiler_selection is not None:
        save_local_llvm_selection(compiler_selection)
    else:
        pass
    print(output)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
