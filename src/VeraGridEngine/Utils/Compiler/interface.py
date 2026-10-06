# This Source Code Form is subject to the terms of the Mozilla Public
# License, v. 2.0. If a copy of the MPL was not distributed with this
# file, You can obtain one at https://mozilla.org/MPL/2.0/.
# SPDX-License-Identifier: MPL-2.0
from __future__ import annotations

import platform
import subprocess
import os
from abc import ABC, abstractmethod
from typing import List, Dict, Any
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

# --- Compiler Interface (Abstract Base Class) ---
class CompilerInterface(ABC):
    """Defines the interface for all compiler handlers."""

    def __init__(self, compiler_name: str):
        if not self._is_setup_valid():
            raise EnvironmentError(f"Cannot initialize {compiler_name}: Setup failed.")

    @abstractmethod
    def compile(self, source_files: List[str], output_dir: str) -> subprocess.CompletedProcess:
        """Core compilation method."""
        pass

    @abstractmethod
    def _execute_command(self, command: List[str], cwd: str) -> subprocess.CompletedProcess:
        """Execute a shell command (must be implemented)."""
        pass

    @abstractmethod
    def _is_setup_valid(self) -> bool:
        """Check if the compiler is properly configured."""
        pass

# --- Concrete Implementations ---
class GCCHandler(CompilerInterface):
    """Handles compilation for GNU Compiler Collection (GCC) on Linux."""

    def __init__(self):
        super().__init__("gcc")
        if not self._is_setup_valid():
            raise EnvironmentError("GCC compiler required but not found.")

    def _execute_command(self, command: List[str], cwd: str) -> subprocess.CompletedProcess:
        print(f"[GCC] Executing: {' '.join(command)}")
        return subprocess.run(command, cwd=cwd, check=True, capture_output=True)

    def compile(self, source_files: List[str], output_dir: str) -> subprocess.CompletedProcess:
        """Compile source files into an executable."""
        print(f"\n[GCC] Compiling {len(source_files)} files...")
        obj_files = [os.path.join(output_dir, f"{src[:-3]}.o") for src in source_files]

        # Step 1: Compile each file to object
        for src in source_files:
            self._execute_command(["gcc", "-c", src, "-o", os.path.join(output_dir, f"{src[:-3]}.o")], cwd=os.getcwd())

        # Step 2: Link objects into executable
        link_cmd = ["gcc"] + obj_files + ["-o", "output_program"]
        return self._execute_command(link_cmd, cwd=os.getcwd())

    def _is_setup_valid(self) -> bool:
        try:
            subprocess.run(["gcc", "--version"], check=True)
            return True
        except (subprocess.CalledProcessError, FileNotFoundError):
            return False

class ClangHandler(CompilerInterface):
    """Handles compilation for LLVM/Clang on macOS."""

    def __init__(self):
        super().__init__("clang")
        if not self._is_setup_valid():
            raise EnvironmentError("Clang compiler required but not found.")

    def _execute_command(self, command: List[str], cwd: str) -> subprocess.CompletedProcess:
        print(f"[Clang] Executing: {' '.join(command)}")
        return subprocess.run(command, cwd=cwd, check=True, capture_output=True)

    def compile(self, source_files: List[str], output_dir: str) -> subprocess.CompletedProcess:
        """Compile source files into an executable."""
        print(f"\n[Clang] Compiling {len(source_files)} files...")
        obj_files = [os.path.join(output_dir, f"{src[:-3]}.o") for src in source_files]

        # Step 1: Compile each file to object
        for src in source_files:
            self._execute_command(["clang", "-c", src, "-o", os.path.join(output_dir, f"{src[:-3]}.o")], cwd=os.getcwd())

        # Step 2: Link objects into executable
        link_cmd = ["clang"] + obj_files + ["-o", "output_program"]
        return self._execute_command(link_cmd, cwd=os.getcwd())

    def _is_setup_valid(self) -> bool:
        try:
            subprocess.run(["clang", "--version"], check=True)
            return True
        except (subprocess.CalledProcessError, FileNotFoundError):
            return False

class MSVCHandler(CompilerInterface):
    """Handles compilation for Microsoft Visual C++ (MSVC) on Windows."""

    def __init__(self):
        super().__init__("cl.exe")
        if not self._is_setup_valid():
            raise EnvironmentError(
                "MSVC compiler required. Ensure 'vcvarsall.bat' is run first in a Developer Command Prompt."
            )

    def _execute_command(self, command: List[str], cwd: str) -> subprocess.CompletedProcess:
        """Execute MSVC commands with warnings about environment setup."""
        print(f"[MSVC] Executing (requires 'vcvarsall.bat'): {' '.join(command)}")
        # Note: On Windows, MSVC often requires running in a Developer Command Prompt.
        return subprocess.run(command, cwd=cwd, check=True)

    def compile(self, source_files: List[str], output_dir: str) -> subprocess.CompletedProcess:
        """Compile source files into an executable (MSVC-specific)."""
        print(f"\n[MSVC] Compiling {len(source_files)} files...")
        obj_files = [os.path.join(output_dir, f"{src[:-3]}.obj") for src in source_files]

        # Step 1: Compile each file to object
        for src in source_files:
            self._execute_command(["cl", "/c", src], cwd=os.getcwd())

        # Step 2: Link objects into executable (MSVC uses /link)
        link_cmd = ["cl"] + obj_files + ["/out:output_program.exe"]
        return self._execute_command(link_cmd, cwd=os.getcwd())

    def _is_setup_valid(self) -> bool:
        try:
            # Check if 'vcvarsall.bat' is in PATH (simplified check)
            subprocess.run(["where", "vcvarsall.bat"], capture_output=True).check_returncode()
            return True
        except (subprocess.CalledProcessError, FileNotFoundError):
            return False

# --- Factory Function to Dynamically Select Compiler ---
def get_compiler(compiler_name: str) -> CompilerInterface:
    """Factory function to instantiate the correct compiler handler."""
    os_type = get_os_name()

    if os_type == "Linux":
        if compiler_name.lower() == "gcc":
            return GCCHandler()
        elif compiler_name.lower() == "clang":
            raise ValueError("Clang is not supported on Linux.")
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
    else:
        print("No compiler found :(")