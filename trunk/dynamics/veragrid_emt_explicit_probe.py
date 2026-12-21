"""Run the two-bus EMT initialization probe using Explicit initialization.

Run with::

    QT_QPA_PLATFORM=offscreen /home/pablo/myenv/bin/python \
        trunk/dynamics/veragrid_emt_explicit_probe.py

Additional arguments (for example ``--output-dir`` and ``--power-flow``) are
forwarded to ``veragrid_emt_previous_probe.py``. Its output includes the full
assembled algebraic residual, which Explicit's own report does not compute.
"""

import runpy
import sys
from pathlib import Path


if __name__ == "__main__":
    probe = Path(__file__).with_name("veragrid_emt_previous_probe.py")
    sys.argv = [str(probe), "--method", "explicit", *sys.argv[1:]]
    runpy.run_path(str(probe), run_name="__main__")
