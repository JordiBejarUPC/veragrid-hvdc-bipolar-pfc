"""Manually regenerate the power import dialog after editing it in Qt Designer."""
import os
from pathlib import Path

from VeraGrid.Gui.update_gui_common import convert_ui_file


if __name__ == '__main__':
    directory: Path = Path(__file__).resolve().parent
    source: Path = directory / 'power_import_dialog.ui'
    target: Path = directory / 'ui_power_import_dialog.py'
    uic_cmd: str = 'pyside6-uic.exe' if os.name == 'nt' else 'pyside6-uic'
    if convert_ui_file(source=str(source), uic_cmd=uic_cmd, target_file_name=str(target)):
        target.write_text(target.read_text(encoding='utf-8').rstrip() + '\n', encoding='utf-8')
    else:
        pass
