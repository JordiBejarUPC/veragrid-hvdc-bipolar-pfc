from __future__ import annotations

import os
import platform
import subprocess
import ctypes
import tempfile
from pathlib import Path

from VeraGridEngine.IO.native_compiler.compiler_interface import NativeCompilerSelection, NativeCompilerToolset
from VeraGridEngine.IO.native_compiler.selected_interface import (
    load_saved_local_llvm_selection,
    resolve_native_compiler_toolset,
)


def find_cpp_compiler() -> NativeCompilerToolset:
    """Resolve the local LLVM installation already selected for VeraGrid.

    :return: Authenticated compiler, linker and platform support contract.
    """
    selection: NativeCompilerSelection | None = load_saved_local_llvm_selection()
    if selection is None:
        raise RuntimeError("Select and remember an external LLVM installation in VeraGrid first")
    else:
        return resolve_native_compiler_toolset(selection)


def run_compiler(args: list[str]) -> None:
    """Execute one explicit compiler command and retain its failure details.

    :param args: Ordered command beginning with an authenticated executable.
    :return: None after successful compilation or linking.
    """
    try:
        subprocess.run(args, check=True, capture_output=True, text=True)
    except subprocess.CalledProcessError as ex:
        details: str = "\n".join(
            part for part in (ex.stdout.strip(), ex.stderr.strip()) if part
        )
        raise RuntimeError(
            f"Compiler command failed with exit code {ex.returncode}:\n"
            f"{' '.join(args)}\n{details}"
        ) from ex
    else:
        pass


def compile_cpp_string_to_dll(cpp_code_string: str, output_dll_path: str | Path) -> None:
    """Compile the example C++ source using the selected local LLVM toolset.

    :param cpp_code_string: Explicit example source to compile.
    :param output_dll_path: Destination shared-library path for the native host.
    :return: None after building the shared library.
    """
    toolset: NativeCompilerToolset = find_cpp_compiler()
    output_path: Path = Path(output_dll_path).resolve()
    with tempfile.TemporaryDirectory(prefix="llvm_example_") as temp_dir:
        temp_path: Path = Path(temp_dir)
        cpp_filename: Path = temp_path / "temp_code.cpp"
        obj_filename: Path = temp_path / ("temp_code.obj" if toolset.package_platform == "win" else "temp_code.o")
        cpp_filename.write_text(cpp_code_string, encoding="utf-8")

        # Compile with the same authenticated target and support roots as VeraGrid.
        compile_args: list[str] = list((
            str(toolset.compiler_path), *toolset.compiler_prefix_arguments,
            "-c", "-O3", str(cpp_filename), "-o", str(obj_filename),
        ))
        if toolset.package_platform != "win":
            compile_args.append("-fPIC")
        else:
            pass
        toolset.assert_unchanged()
        run_compiler(compile_args)

        # Link with the selected linker instead of discovering another installation.
        link_args: list[str] = list((
            str(toolset.compiler_path), *toolset.compiler_prefix_arguments,
            "-dynamiclib" if toolset.package_platform == "darwin" else "-shared",
            str(obj_filename), "-o", str(output_path),
        ))
        run_compiler(link_args)
        toolset.assert_unchanged()
        print(f"Success! Shared library generated at: {output_path}\n")


def load_and_verify_dll(dll_path: str | Path) -> None:
    """Load the example library and exercise its explicitly declared C ABI.

    :param dll_path: Existing shared library created by this example.
    :return: None after verifying that the exported addition returns 100.
    """
    abs_path: Path = Path(dll_path).resolve(strict=True)
    my_lib: ctypes.CDLL = ctypes.CDLL(str(abs_path))

    # Declare the ABI before crossing the example's native boundary.
    my_lib.add_numbers.argtypes = list((ctypes.c_int, ctypes.c_int))
    my_lib.add_numbers.restype = ctypes.c_int
    param_a: int = 85
    param_b: int = 15
    result: int = my_lib.add_numbers(param_a, param_b)
    if result == 100:
        print(f"Execution successful! Result of add_numbers({param_a}, {param_b}) = {result}")
    else:
        raise RuntimeError("The example library returned an unexpected sum")


if __name__ == "__main__":
    # Multi-platform compatible C++ expression structure
    cpp_source: str = """
    extern "C" {
        #if defined(_WIN32) || defined(_WIN64)
            __declspec(dllexport) int add_numbers(int a, int b) { return a + b; }
        #else
            __attribute__((visibility("default"))) int add_numbers(int a, int b) { return a + b; }
        #endif
    }
    """

    # Automatically switch extension type relative to runtime platform context
    if os.name == 'nt':
        shared_lib_filename: str = "my_functions.dll"
    elif platform.system() == "Darwin":
        shared_lib_filename = "my_functions.dylib"
    else:
        shared_lib_filename = "my_functions.so"

    # Compile through the local installation selected and authenticated by VeraGrid.
    compile_cpp_string_to_dll(cpp_source, shared_lib_filename)

    # Step B: Load the file back into memory and verify operations
    load_and_verify_dll(shared_lib_filename)
