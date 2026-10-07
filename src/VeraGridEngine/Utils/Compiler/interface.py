# This Source Code Form is subject to the terms of the Mozilla Public
# License, v. 2.0. If a copy of the MPL was not distributed with this
# file, You can obtain one at https://mozilla.org/MPL/2.0/.
# SPDX-License-Identifier: MPL-2.0
from __future__ import annotations

import platform
import subprocess
import os
import shutil
import glob
from abc import ABC, abstractmethod
from typing import List
from VeraGridEngine.Utils.Compiler.compiler_detection import detect_os, COMPILERS_MAP, check_compiler_availability


# --- Global Utility Functions ---
def get_os_name() -> str:
    """Returns a standardized OS name."""
    if platform.system() == "Darwin":
        return "macOS"
    elif platform.system() == "Linux":
        return "Linux"
    else:  # Windows
        return "Windows"


class CompilerInterface(ABC):
    """
    Defines the interface for all compiler handlers.
    """

    def __init__(self, compiler_name: str):
        if not self._is_setup_valid():
            raise EnvironmentError(f"Cannot initialize {compiler_name}: Setup failed.")

    @abstractmethod
    def compile(self, source_files: List[str], output_dir: str, lib_name: str = "") -> str:
        """
        Core compilation method
        :param source_files:
        :param output_dir:
        :param lib_name:
        :return:
        """
        pass

    @abstractmethod
    def _execute_command(self, command: List[str], cwd: str) -> subprocess.CompletedProcess:
        """
        Execute a shell command (must be implemented).
        :param command:
        :param cwd:
        :return:
        """
        pass

    @abstractmethod
    def _is_setup_valid(self) -> bool:
        """
        Check if the compiler is properly configured.
        :return:
        """
        pass

    def test_compiler(self) -> bool:
        """
        Test that a basic compilation is possible
        """
        # Test compilation with a simple source
        fname = "test.c"
        test_source = "int main() { return 0; }"
        with open(fname, "w") as f:
            f.write(test_source)

        try:
            lib_path = self.compile(source_files=[fname], output_dir="build")
            print(f"Shared library created at: {lib_path}")

            # Verify it exists
            if os.path.exists(lib_path):
                print("✓ Library file exists")
                print(f"✓ File size: {os.path.getsize(lib_path)} bytes")
                return True

            else:
                print("✗ Library file does not exist!")
                return False

        except Exception as e:
            print(f"Compilation failed: {e}")
            return False


class GCCHandler(CompilerInterface):
    """
    Handles compilation for GNU Compiler Collection (GCC) on Linux.
    """

    def __init__(self):
        super().__init__("gcc")
        if not self._is_setup_valid():
            raise EnvironmentError("GCC compiler required but not found.")

    def _execute_command(self, command: List[str], cwd: str) -> subprocess.CompletedProcess:
        """
        Execute command
        :param command:
        :param cwd:
        :return:
        """
        print(f"[GCC] Executing: {' '.join(command)}")
        return subprocess.run(command, cwd=cwd, check=True, capture_output=True)

    def compile(self, source_files: List[str], output_dir: str, lib_name: str = "liboutput.so") -> str:
        """
        Compile source files into a shared library (.so).
        :param source_files:
        :param output_dir:
        :param lib_name:
        :return:
        """

        if not os.path.exists(output_dir):
            os.mkdir(output_dir)

        print(f"\n[GCC] Compiling {len(source_files)} files into shared library...")

        lib_path = os.path.join(output_dir, lib_name)

        obj_files = [os.path.join(output_dir, f"{src[:-3]}.o") for src in source_files]

        # Step 1: Compile each file to object with -fPIC
        for src in source_files:
            self._execute_command(["gcc", "-c", "-fPIC", src, "-o", obj_files[source_files.index(src)]],
                                  cwd=os.getcwd())

        # Step 2: Link objects into shared library
        link_cmd = ["gcc", "-shared"] + obj_files + ["-o", lib_path]
        self._execute_command(link_cmd, cwd=os.getcwd())

        # Verify the library was created
        if not os.path.exists(lib_path):
            raise FileNotFoundError(f"Shared library was not created: {lib_path}")

        # Optional: Verify it's a valid shared library
        try:
            # Try to check if it's a valid ELF file (Linux)
            if platform.system() == "Linux":
                subprocess.run(["readelf", "-h", lib_path], check=True, capture_output=True)
        except (subprocess.CalledProcessError, FileNotFoundError):
            print(f"Warning: Could not verify shared library format for {lib_path}")

        return lib_path

    def _is_setup_valid(self) -> bool:
        try:
            subprocess.run(["gcc", "--version"], check=True)
            return True
        except (subprocess.CalledProcessError, FileNotFoundError):
            return False


class ClangHandler(CompilerInterface):
    """
    Handles compilation for LLVM/Clang on macOS.
    """

    def __init__(self):
        super().__init__("clang")
        if not self._is_setup_valid():
            raise EnvironmentError("Clang compiler required but not found.")

    def _execute_command(self, command: List[str], cwd: str) -> subprocess.CompletedProcess:
        """

        :param command:
        :param cwd:
        :return:
        """
        print(f"[Clang] Executing: {' '.join(command)}")
        return subprocess.run(command, cwd=cwd, check=True, capture_output=True)

    def compile(self, source_files: List[str], output_dir: str, lib_name: str = "liboutput.dylib") -> str:
        """
        Compile source files into a shared library (.dylib).
        :param source_files:
        :param output_dir:
        :param lib_name:
        :return:
        """

        if not os.path.exists(output_dir):
            os.mkdir(output_dir)

        print(f"\n[Clang] Compiling {len(source_files)} files into shared library...")

        lib_path = os.path.join(output_dir, lib_name)

        obj_files = [os.path.join(output_dir, f"{src[:-3]}.o") for src in source_files]

        # Step 1: Compile each file to object with -fPIC
        for src in source_files:
            self._execute_command(
                ["clang", "-c", "-fPIC", src, "-o", obj_files[source_files.index(src)]],
                cwd=os.getcwd()
            )

        # Step 2: Link objects into shared library
        link_cmd = ["clang", "-shared"] + obj_files + ["-o", lib_path]
        self._execute_command(link_cmd, cwd=os.getcwd())

        # Verify the library was created
        if not os.path.exists(lib_path):
            raise FileNotFoundError(f"Shared library was not created: {lib_path}")

        # Optional: Verify it's a valid Mach-O file (macOS)
        try:
            if platform.system() == "Darwin":
                subprocess.run(["otool", "-f", lib_path], check=True, capture_output=True)
        except (subprocess.CalledProcessError, FileNotFoundError):
            print(f"Warning: Could not verify shared library format for {lib_path}")

        return lib_path

    def _is_setup_valid(self) -> bool:
        """

        :return:
        """
        try:
            subprocess.run(["clang", "--version"], check=True)
            return True
        except (subprocess.CalledProcessError, FileNotFoundError):
            return False


class MSVCHandler(CompilerInterface):
    """
    Handles compilation for Microsoft Visual C++ (MSVC) on Windows.
    """

    def __init__(self):
        super().__init__("cl.exe")
        if not self._is_setup_valid():
            raise EnvironmentError(
                "MSVC compiler required. Ensure 'vcvarsall.bat' is run first in a Developer Command Prompt."
            )

    def _execute_command(self, command: List[str], cwd: str) -> subprocess.CompletedProcess:
        """
        Execute MSVC commands with warnings about environment setup.
        :param command:
        :param cwd:
        :return:
        """
        print(f"[MSVC] Executing (requires 'vcvarsall.bat'): {' '.join(command)}")
        # Note: On Windows, MSVC often requires running in a Developer Command Prompt.
        return subprocess.run(command, cwd=cwd, check=True)

    def compile(self, source_files: List[str], output_dir: str, lib_name: str = "output.dll") -> str:
        """
        Compile source files into a shared library (.dll).
        :param source_files:
        :param output_dir:
        :param lib_name:
        :return:
        """

        if not os.path.exists(output_dir):
            os.mkdir(output_dir)

        print(f"\n[MSVC] Compiling {len(source_files)} files into shared library...")

        lib_path = os.path.join(output_dir, lib_name)

        obj_files = [os.path.join(output_dir, f"{os.path.splitext(os.path.basename(src))[0]}.obj")
                     for src in source_files]

        # Step 1: Compile each file to object
        for src in source_files:
            obj_path = obj_files[source_files.index(src)]
            self._execute_command(["cl", "/nologo", "/c", f"/Fo{obj_path}", src], cwd=os.getcwd())

        # Step 2: Link objects into shared library
        link_cmd = ["cl", "/nologo", "/LD"] + obj_files + [f"/Fe{lib_path}"]
        self._execute_command(link_cmd, cwd=os.getcwd())

        # Verify the library was created
        if not os.path.exists(lib_path):
            raise FileNotFoundError(f"Shared library was not created: {lib_path}")

        # Optional: Verify it's a valid PE file (Windows)
        try:
            # Use dumpbin to verify (if available)
            subprocess.run(["dumpbin", "/headers", lib_path], check=True, capture_output=True)
        except (subprocess.CalledProcessError, FileNotFoundError):
            print(f"Warning: Could not verify shared library format for {lib_path}")

        return lib_path

    def _is_setup_valid(self) -> bool:
        """

        :return:
        """
        try:
            # A normal Python/IDE process may inherit `cl.exe` but not the
            # INCLUDE/LIB variables required by the linker. Bootstrap the
            # native x64 tool environment when those variables are absent.
            if not os.environ.get("VCToolsInstallDir") or not os.environ.get("LIB"):
                self._load_visual_studio_environment()

            subprocess.run(
                ["cl", "/?"],
                capture_output=True,
                text=True,
                check=True,
            )
            return True
        except (subprocess.CalledProcessError, FileNotFoundError):
            return False

    @staticmethod
    def _load_visual_studio_environment() -> None:
        """Import the x64 MSVC environment from Visual Studio's batch setup."""
        if platform.system() != "Windows":
            return

        vswhere = shutil.which("vswhere.exe")
        if vswhere is None:
            program_files_x86 = os.environ.get("ProgramFiles(x86)", r"C:\Program Files (x86)")
            candidate = os.path.join(
                program_files_x86, "Microsoft Visual Studio", "Installer", "vswhere.exe"
            )
            if os.path.isfile(candidate):
                vswhere = candidate

        installation_path = ""
        if vswhere:
            result = subprocess.run(
                [vswhere, "-latest", "-products", "*",
                 "-requires", "Microsoft.VisualStudio.Component.VC.Tools.x86.x64",
                 "-property", "installationPath"],
                capture_output=True, text=True, check=False,
            )
            installation_path = result.stdout.strip().splitlines()[0] if result.stdout.strip() else ""

        if not installation_path:
            roots = [
                os.environ.get("ProgramFiles", r"C:\Program Files"),
                os.environ.get("ProgramFiles(x86)", r"C:\Program Files (x86)"),
            ]
            candidates = []
            for root in roots:
                candidates.extend(glob.glob(os.path.join(
                    root, "Microsoft Visual Studio", "**", "vcvars64.bat"), recursive=True
                ))
            if candidates:
                vcvars = candidates[0]
            else:
                return
        else:
            vcvars = os.path.join(installation_path, "VC", "Auxiliary", "Build", "vcvars64.bat")

        if not os.path.isfile(vcvars):
            return

        result = subprocess.run(
            f'call "{vcvars}" >nul && set',
            capture_output=True, text=True, check=False, shell=True,
        )
        if result.returncode != 0:
            return

        for line in result.stdout.splitlines():
            if "=" in line:
                key, value = line.split("=", 1)
                os.environ[key] = value


# --- Factory Function to Dynamically Select Compiler ---
def get_compiler(compiler_name: str) -> GCCHandler | ClangHandler | MSVCHandler | None:
    """
    Factory function to instantiate the correct compiler handler.
    :param compiler_name:
    :return:
    """
    os_type = get_os_name()

    if os_type == "Linux":
        if compiler_name.lower() == "gcc":
            return GCCHandler()
        elif compiler_name.lower() == "clang":
            return ClangHandler()
        else:
            raise ValueError(f"Unsupported compiler: {compiler_name}.")

    elif os_type == "macOS":
        if compiler_name.lower() == "clang":
            return ClangHandler()
        else:
            raise ValueError(f"Unsupported compiler: {compiler_name}.")

    elif os_type == "Windows":
        if compiler_name.lower() == "msvc":
            return MSVCHandler()
        elif compiler_name.lower() == "gcc":
            return GCCHandler()
        elif compiler_name.lower() == "clang":
            return ClangHandler()
        else:
            raise ValueError(f"Unsupported compiler: {compiler_name}.")

    else:
        raise ValueError(f"Unsupported OS: {os_type}.")


def get_preferred_compiler() -> GCCHandler | ClangHandler | MSVCHandler | None:
    """
    Detects and returns the first available compiler for the current OS.
    Returns a CompilerInterface object if found; otherwise raises ValueError.

    Assumes you have defined these classes (e.g., GCCHandler, ClangHandler):
    class GCCHandler: ...
    class ClangHandler: ...
    class MSVCHandler: ...

    Example usage:
        try:
            compiler = get_preferred_compiler()
            print(f"Selected compiler: {compiler.__class__.__name__}")
        except ValueError as e:
            print(f"Compiler not found: {e}")
    """
    os_name = detect_os().lower()

    # --- Linux ---
    if os_name == "linux":
        compilers_data = COMPILERS_MAP["linux"]
        status = check_compiler_availability(os_name)

        if status.get("Primary", {}).get("available"):
            return GCCHandler()  # Default to GCC on Linux

        # Check alternatives
        for alt in compilers_data.get("alternatives", []):
            if alt in status and status[alt].get("available"):
                return ClangHandler()  # Fallback to clang if gcc not found
        return None

    # --- macOS ---
    elif os_name == "darwin":
        compilers_data = COMPILERS_MAP["darwin"]
        status = check_compiler_availability(os_name)

        if status.get("Primary", {}).get("available"):
            return ClangHandler()  # Default to clang on macOS

        for alt in compilers_data.get("alternatives", []):
            if alt in status and status[alt].get("available"):
                return GCCHandler()  # Fallback to gcc if clang not found
        return None

    # --- Windows ---
    elif os_name == "windows":
        compilers_data = COMPILERS_MAP["windows"]
        status = check_compiler_availability(os_name)

        if status.get("Primary", {}).get("available"):
            return MSVCHandler()  # Default to MSVC on Windows
        return None

    else:
        return None


# --- Example Usage ---
if __name__ == "__main__":

    #
    compiler = get_preferred_compiler()

    if compiler is not None:
        print(f"Selected Compiler: {compiler.__class__.__name__}")

        compiler.test_compiler()
    else:
        print("No compiler found :(")
