"""Build an installable VeraGrid plugin archive in the releases directory."""

import os
from pathlib import Path
import shutil
from tempfile import TemporaryDirectory
from VeraGrid.plugins import pack_plugin


def main() -> Path:
    """
    Package the PSCAD Reader plugin without Python caches into the releases directory.

    :return: Path to the built archive.
    """
    root: Path = Path(__file__).resolve().parent
    releases: Path = root / "releases"
    releases.mkdir(exist_ok=True)
    original_directory: Path = Path.cwd()
    with TemporaryDirectory() as folder:
        package: Path = Path(folder) / "pscad_reader_plugin"
        shutil.copytree(
            root / "src" / "pscad_reader_plugin",
            package,
            ignore=shutil.ignore_patterns("__pycache__", "*.pyc"),
        )
        try:
            os.chdir(folder)
            archive: str = pack_plugin(
                name="PSCAD Reader",
                pkg_folder=str(package),
                python_file="main.py",
                main_name="main",
                icon_file="icon.png",
                version="0.1.0",
                call_gui=True,
                veragrid_version="7.0.0",
            )
            shutil.copyfile(Path(folder) / archive, releases / archive)
        finally:
            os.chdir(original_directory)
    return releases / archive


if __name__ == "__main__":
    main()
else:
    pass
