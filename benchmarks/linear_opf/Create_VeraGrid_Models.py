from pathlib import Path
import VeraGridEngine as vge
from VeraGridEngine import OpfDispatchMode, MIPSolvers

# Resolves relative to the current working directory (same as Path("case/Matpower/Base Case"))
folder = Path.cwd() / "cases" / "Matpower" / "Base Case"

# Optional safety check to verify the directory exists
if not folder.is_dir():
    raise FileNotFoundError(f"Directory not found: {folder.resolve()}")

for file_path in folder.glob("*.m"):
    veragrid_file = vge.open_file(str(file_path))
    print(f"Loaded: {file_path.name}")

    vge.OptimalPowerFlowOptions(dispatch_mode=OpfDispatchMode.Normal, mip_solver=MIPSolvers.HIGHS, verbose=True)
    