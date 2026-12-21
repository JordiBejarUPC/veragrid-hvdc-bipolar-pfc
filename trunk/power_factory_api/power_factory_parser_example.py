
from VeraGridEngine.IO.dgs.devices.dgs_circuit import DgsCircuit

import VeraGridEngine.IO.dgs.devices as dgs_dev



fname = "IEEE_14.dgs"

dgs_grid = DgsCircuit()
dgs_grid.parse_dgs(fname)
dgs_grid.write_dgs("example.dgs")

grid = dgs_grid.to_veragrid()

print()
