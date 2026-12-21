# This Source Code Form is subject to the terms of the Mozilla Public
# License, v. 2.0. If a copy of the MPL was not distributed with this
# file, You can obtain one at https://mozilla.org/MPL/2.0/.
# SPDX-License-Identifier: MPL-2.0
import os
from pathlib import Path
from unittest.mock import MagicMock

from PySide6 import QtWidgets

from pscad_reader_plugin.main import PscadReaderWindow


def test_pscad_reader_window_loads_and_previews(tmp_path: Path) -> None:
    """
    Verify PscadReaderWindow parses a .pscx file, populates the object tree/table, and enables Accept.
    """
    os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
    app = QtWidgets.QApplication.instance()
    if app is None:
        app = QtWidgets.QApplication([])

    pscx_xml = """<project name="gui_test" Target="EMTDC" version="5.0.2" schema="">
  <definitions>
    <Definition classid="UserCmpDefn" name="Main">
      <schematic classid="UserCanvas">
        <User classid="UserCmp" name="Src" defn="master:source_3" id="1" x="108" y="180" orient="0">
          <paramlist><param name="Name" value="S1" /><param name="View" value="1" /><param name="Vm" value="110.0 [kV]" /></paramlist>
        </User>
        <Wire classid="WireOrthogonal" id="2" x="144" y="180"><vertex x="0" y="0" /><vertex x="36" y="0" /></Wire>
        <User classid="UserCmp" name="Ld" defn="master:fixed_load" id="3" x="180" y="198" orient="0">
          <paramlist><param name="Name" value="L1" /><param name="PO" value="5.0 [MW]" /></paramlist>
        </User>
      </schematic>
    </Definition>
  </definitions>
</project>
"""
    pscx_path = tmp_path / "gui_test.pscx"
    pscx_path.write_text(pscx_xml, encoding="utf-8")

    fake_gui = MagicMock()
    win = PscadReaderWindow(fake_gui)
    assert not win.ui.acceptButton.isEnabled()

    win.ui.sourceEdit.setText(str(pscx_path))
    win.read_pscad()

    assert win.project_data is not None
    assert win.ui.acceptButton.isEnabled()
    tree_model = win.ui.objectsTree.model()
    assert tree_model is not None
    assert tree_model.rowCount() == 3

    # Select Components row and verify table populates
    comp_idx = tree_model.index(1, 0)
    win.select_category(comp_idx)
    table_model = win.ui.objectsTable.model()
    assert table_model is not None
    assert table_model.rowCount() == 2
    win.close()
