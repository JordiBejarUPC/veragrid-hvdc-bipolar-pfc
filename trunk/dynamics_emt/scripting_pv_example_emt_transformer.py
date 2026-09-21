"""Run the two-bus PV EMT initialization case with a series transformer."""

import os

from scripting_pv_example_emt import main


if __name__ == "__main__":
    os.environ["VERAGRID_PV_GRID_BRANCH"] = "transformer"
    main()
