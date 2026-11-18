# Installing the VeraGrid foundation-model examples

This directory contains two separate model bridges:

- `microsoft_gridsfm.py` and `benchmark_gridsfm_veragrid.py` use Microsoft's GridSFM-Open model for AC optimal power flow (AC-OPF).
- `lfenergy_gridfm.py` builds an LF Energy GridFM GraphKit graph from a VeraGrid `NumericalCircuit`. GraphKit inference still requires a task-matched checkpoint, YAML config, and normalizer; installing GraphKit alone does not provide a ready-to-run pretrained model for this bridge.

The GridSFM setup below is the tested path on macOS. Use Python 3.12: the system Python in the tested environment was 3.15, which did not have a compatible PyTorch wheel. Keep these dependencies in a separate virtual environment.

## 1. Create the GridSFM environment

Install Python 3.12 if needed, then create and activate the environment:

```bash
python3.12 -m venv .venv-gridsfm
source .venv-gridsfm/bin/activate
python -m pip install --upgrade pip setuptools wheel
```

Install the tested CPU build of PyTorch and PyTorch Geometric:

```bash
python -m pip install "torch==2.8.0" "torch-geometric==2.8.1"
```

Install this VeraGrid checkout in editable mode, then Microsoft's model package:

```bash
python -m pip install -e /Users/santi/Git/eRoots/VeraGrid/src
python -m pip install "gridsfm==1.1.0"
```

The model checkpoint is fetched from Hugging Face on the first run and cached locally. Ensure the machine can access Hugging Face, or configure a local checkpoint path in the script.

Confirm the environment before running:

```bash
python -c "import torch, torch_geometric, gridsfm, VeraGridEngine; print('torch', torch.__version__); print('PyG', torch_geometric.__version__); print('GridSFM', gridsfm.__version__); print('VeraGrid', VeraGridEngine.__version__)"
```

The tested versions were Python 3.12.8, PyTorch 2.8.0, PyTorch Geometric 2.8.1, GridSFM 1.1.0, and VeraGridEngine 7.0.0. A CPU device is configured in the benchmark. MPS is not assumed to work; switch to it only after checking `torch.backends.mps.is_available()` in the environment.

## 2. Run the VeraGrid/GridSFM benchmark

The benchmark has no command-line arguments. Edit the explicit case paths, checkpoint, device, or CSV output path in `benchmark_gridsfm_veragrid.py`'s `main()` and run:

```bash
python benchmark_gridsfm_veragrid.py
```

The script loads ten AC Matpower grids from this VeraGrid checkout, compiles each to a `NumericalCircuit`, runs VeraGrid base-case power flow, runs GridSFM inference, then applies the predicted generator active-power dispatch and runs VeraGrid power flow again. The second power flow reports whether the predicted dispatch produces a solvable AC operating point. It does not prove that the model's voltage/flow prediction is feasible or that it is an optimal dispatch.

GridSFM-Open is intended for grids with at least 500 buses. The bridge rejects unsupported DC/HVDC/VSC configurations and some bus control modes. If a case is incompatible, the benchmark prints an error for that case and continues to the next one.

The reported voltage and branch-flow errors are comparisons against the original VeraGrid base-case PF. Those results use a different dispatch from GridSFM's predicted OPF point, so these errors are descriptive only and should not be read as GridSFM OPF accuracy metrics. `SFM feasibility` is the model's own feasibility probability; `Dispatch PF` is VeraGrid's separate convergence result.

## 3. LF Energy GridFM GraphKit (optional)

GraphKit is separate from GridSFM and is not needed to run the benchmark above. The example currently builds GraphKit's graph representation from VeraGrid data; it does not perform trained-model inference on an in-memory circuit.

Create a separate Python 3.12 environment, then install VeraGrid and the published GraphKit package:

```bash
python3.12 -m venv .venv-gridfm-graphkit
source .venv-gridfm-graphkit/bin/activate
python -m pip install --upgrade pip setuptools wheel
python -m pip install -e /Users/santi/Git/eRoots/VeraGrid/src
python -m pip install gridfm-graphkit
```

Install the PyTorch/PyTorch Geometric versions required by the particular GraphKit release and hardware using that release's installation instructions. Do not reuse GridSFM's pinned PyTorch environment without checking GraphKit's requirements. To run a trained PowerFlow or OptimalPowerFlow model, obtain its matching checkpoint, YAML configuration, and normalizer statistics from that model's training release. The present `lfenergy_gridfm.py` is a graph-conversion example; its command-line handoff intentionally stops before inference because the public GraphKit prediction path expects GraphKit scenario data rather than a VeraGrid `NumericalCircuit`.

## Troubleshooting

- **PyTorch install fails on macOS:** check `python --version`; use Python 3.12 and a fresh virtual environment.
- **`No module named gridsfm`:** activate `.venv-gridsfm` and install `gridsfm==1.1.0` there.
- **Checkpoint download fails:** verify Hugging Face network access, or set `gridsfm_checkpoint` to an existing local checkpoint in `benchmark_gridsfm_veragrid.py`.
- **A case reports unsupported HVDC/VSC or control modes:** that grid is outside the current bridge's supported input schema; use an AC-only supported Matpower case.
- **`SFM feasibility` is `0.000`:** this is GridSFM's predicted feasibility probability, not VeraGrid PF convergence. Check the separate `Base PF` and `Dispatch PF` columns for solver convergence.
