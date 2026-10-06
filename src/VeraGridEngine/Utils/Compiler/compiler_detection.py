# This Source Code Form is subject to the terms of the Mozilla Public
# License, v. 2.0. If a copy of the MPL was not distributed with this
# file, You can obtain one at https://mozilla.org/MPL/2.0/.
# SPDX-License-Identifier: MPL-2.0
import platform
import subprocess
from typing import Dict, Any

# --- Compiler Definitions (Based on Platform) ---

COMPILERS_MAP = {
    "linux": {
        "name": "gcc",  # Common GNU compiler
        "check_command": ["gcc", "--version"],
        "alternatives": ["clang"]  # Sometimes clang is preferred/installed alongside gcc
    },
    "darwin": {  # macOS uses 'darwin' for its system identifier
        "name": "clang",  # Default Apple compiler
        "check_command": ["clang", "--version"],
        "alternatives": ["gcc"]  # Older systems or manual installs might use this
    },
    "windows": {
        "name": "cl.exe",  # Visual Studio C++ Compiler (MSVC) - Requires specific environment setup!
        "check_command": ["cl", "/?"],
        "alternatives": []  # MSVC is often managed by vcvarsall.bat, making simple detection hard.
    },
}


def detect_os() -> str:
    """Determines the primary operating system."""
    system = platform.system()
    return system


def check_compiler_availability(os_name: str) -> Dict[str, Any]:
    """
    Checks if required compilers are available in the system PATH
    for a given OS.
    """
    compilers_data = COMPILERS_MAP.get(os_name)
    if not compilers_data:
        return {"success": False, "message": f"Unsupported operating system: {os_name}"}

    results = {}
    print("-" * 40)
    print(f"Checking for compilers on detected OS: {os_name}")

    # 1. Check the primary compiler (e.g., gcc, clang)
    primary_compiler = compilers_data["name"]
    try:
        # Run a harmless version check command
        subprocess.run(
            compilers_data["check_command"],
            capture_output=True, text=True, check=True
        )
        results['Primary'] = {
            "available": True,
            "name": primary_compiler,
            "message": f"{primary_compiler} detected successfully."
        }
    except FileNotFoundError:
        results['Primary'] = {"available": False, "name": primary_compiler,
                              "message": f"Error: {primary_compiler} command not found in PATH."}
    except subprocess.CalledProcessError as e:
        # This handles cases where the compiler exists but requires specific flags (e.g., linking errors)
        results['Primary'] = {"available": False, "name": primary_compiler,
                              "message": f"Error running {primary_compiler}: {e.stderr.strip()}"}

    # 2. Check for alternatives (if provided)
    print("\n--- Detail Checks ---")
    for alt in compilers_data.get("alternatives", []):
        try:
            subprocess.run(
                [alt, "--version"],
                capture_output=True, text=True, check=True
            )
            results[f"Alternative ({alt})"] = {"available": True}
        except (FileNotFoundError, subprocess.CalledProcessError):
            results[f"Alternative ({alt})"] = {"available": False}

    return results


def main_detection():
    """Main function to orchestrate the detection process."""
    os_name = detect_os().lower()

    print(f"Detected OS: {os_name}")

    compiler_status = check_compiler_availability(os_name)

    full_report = {
        "OperatingSystem": os_name,
        "CompilerStatus": compiler_status
    }

    return full_report




# --- Execution ---
if __name__ == "__main__":
    report = main_detection()

    print("\n=============================================")
    print("           FULL DETECTION REPORT             ")
    print("=============================================")

    print(f"\nOS: {report['OperatingSystem']}")
    print("-" * 35)

    for key, status in report['CompilerStatus'].items():
        if isinstance(status, dict):
            status_text = "✅ FOUND" if status.get("available") else "❌ MISSING"
            print(f"{key:<20} | {status_text}")
            if 'message' in status:
                print(f"   -> Details: {status['message']}")
        else:
            # Handle non-dict entries if they were added later
            pass

