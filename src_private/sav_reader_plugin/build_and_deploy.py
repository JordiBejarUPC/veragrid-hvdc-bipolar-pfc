"""Build and install the SAV Reader into the local VeraGrid plugin folder."""

from pathlib import Path
from VeraGrid.plugins import install_plugin
from VeraGridEngine.IO.file_system import plugins_path
from make_plugin import main as build_plugin


def main() -> None:
    """Build the archive and install it using VeraGrid's plugin installer.

    :return: None.
    """
    archive: Path = build_plugin()
    # VeraGrid's installer replaces the existing plugin folder with the archive.
    install_plugin(plugin_file=str(archive))
    print(f"Installed {archive.name} in {plugins_path()}")


if __name__ == "__main__":
    main()
else:
    pass
