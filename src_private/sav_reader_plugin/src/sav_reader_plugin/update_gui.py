"""Generate the Python view from the Qt Designer file."""

from pathlib import Path
from VeraGrid.Gui.update_gui_common import convert_ui_file


if __name__ == "__main__":
    convert_ui_file(source=str(Path(__file__).with_name("sav_reader.ui")))
else:
    pass
