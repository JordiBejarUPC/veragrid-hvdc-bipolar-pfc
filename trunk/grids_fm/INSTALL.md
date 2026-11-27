# Installing the VeraGrid foundation-model examples

This directory contains two separate model bridges:

- `benchmark_gridsfm_veragrid.py` compares VeraGrid power flow, Microsoft's GridSFM-Open AC-OPF model, and LF Energy's GridFM power-flow model.
- `lfenergy_gridfm.py` builds LF Energy GridFM GraphKit graphs from VeraGrid circuits and provides in-memory batched power-flow time-series inference. It requires a task-matched checkpoint, YAML config, and normalizer.

Install each model into an existing VeraGrid virtual environment:

```bash
bash trunk/grids_fm/install_gridfm.sh
bash trunk/grids_fm/install_gridsfm.sh
```

The scripts default to the repository's `.venv`; pass another virtual environment's Python executable as the first argument to select it. Both require VeraGridEngine and PyTorch to be installed; GridFM additionally requires PyTorch 2.1 or later, torchvision, and torchaudio. To install both, `bash trunk/grids_fm/install_grid_models.sh` runs the two installers in sequence.

The GridFM installer uses a matching `torch-scatter` wheel when available and otherwise builds it locally. Building the CUDA extension requires a CUDA toolkit matching `torch.version.cuda`; point `CUDA_HOME` to that toolkit if necessary. Both packages declare PyTorch version limits, and GraphKit excludes Python 3.14, so the existing Python 3.14 / PyTorch 2.15 setup is experimental and `pip check` will report version conflicts. The first benchmark run downloads both model checkpoints.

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
python -m pip install 'gridsfm @ git+https://github.com/microsoft/GridSFM.git@1ca775fd436d7ce013a1c0ab946e61ac7ef59ad6#subdirectory=model'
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

At the end, it prints a pandas table and saves all result columns to a timestamped CSV in this directory.

The script loads ten AC Matpower grids, times VeraGrid's nonlinear AC and linear DC power flows, and times both AI models. It downloads the `case500_goc/tiny/seed0` GridFM checkpoint and its normalizer from `gridfm/genco-pf-datakit` on first use. The other benchmark grids are outside that checkpoint's training distribution. GridFM predicts power flow while GridSFM predicts OPF, so the model timings describe different tasks. AI timings include input conversion; the VeraGrid power-flow timings exclude file loading and include compilation inside the driver.

GridSFM-Open is intended for grids with at least 500 buses. The bridge rejects unsupported DC/HVDC/VSC configurations and some bus control modes. If a case is incompatible, the benchmark prints an error for that case and continues to the next one.

The table also reports power mismatch in p.u. VeraGrid's nonlinear solver reports its final solver norm; the linear solution and AI predictions are evaluated against the nonlinear AC equations using the largest active mismatch at non-slack buses or reactive mismatch at PQ buses. The linear DC solve itself does not solve the nonlinear reactive equations. GridSFM uses its predicted generator dispatch, whereas GridFM uses the original power-flow setpoints. A low mismatch alone does not establish OPF feasibility.

## 3. LF Energy GridFM GraphKit

GraphKit is separate from GridSFM and is required by the combined benchmark above. The standalone example builds GraphKit's graph representation; the benchmark also loads and runs a trained power-flow model.

Create a separate Python 3.12 environment, then install VeraGrid and the published GraphKit package:

```bash
python3.12 -m venv .venv-gridfm-graphkit
source .venv-gridfm-graphkit/bin/activate
python -m pip install --upgrade pip setuptools wheel
python -m pip install -e /Users/santi/Git/eRoots/VeraGrid/src
python -m pip install gridfm-graphkit
```

Install the PyTorch/PyTorch Geometric versions required by the particular GraphKit release and hardware using that release's installation instructions. Do not reuse GridSFM's pinned PyTorch environment without checking GraphKit's requirements. The command-line example only builds a graph. For in-memory PowerFlow time-series inference, call the Python function from this directory:

```python
import numpy as np
import VeraGridEngine.api as gce
from benchmark_gridsfm_veragrid import load_gridfm
from lfenergy_gridfm import predict_time_series

grid = gce.open_file("your_grid_with_profiles.gridcal")
task, args, normalizer = load_gridfm()  # Loads the benchmark's case500 checkpoint once.
indices = np.arange(len(grid.time_profile))
voltage, injection, sf, st = predict_time_series(grid, indices, task, args, normalizer)
```

To fine-tune the loaded task on the first 80% of the profiles using VeraGrid power-flow solutions, without writing training data or checkpoints:

```python
from lfenergy_gridfm import train_time_series

split = int(0.8 * len(grid.time_profile))
train_indices = np.arange(split)
test_indices = np.arange(split, len(grid.time_profile))
loss = train_time_series(grid, train_indices, task, args, normalizer,
                         epochs=20, batch_size=16, learning_rate=0.001)
voltage, injection, sf, st = predict_time_series(grid, test_indices, task, args, normalizer)
print("Training voltage loss:", loss)
```

`train_time_series` first solves the selected snapshots in VeraGrid, then updates the supplied task in memory and puts it in evaluation mode. It uses a masked voltage MSE, not GraphKit's configured multi-loss training pipeline; generator outputs are not supervised. To start with random weights instead, replace the loaded task and normalizer before training:

```python
from lfenergy_gridfm import create_time_series_task

task, normalizer = create_time_series_task(grid, train_indices, args)
```

This fits the normalizer from training inputs only. It still uses the architecture in `args`; for fine-tuning, retain the original checkpoint's normalizer instead. Save weights and normalizer separately if the trained model must survive the Python process.

The returned arrays have shape `(time, bus)` or `(time, branch)` in the requested time-index order and numerical-circuit order. Voltage is complex p.u.; net bus injections and from/to branch powers are complex MVA, calculated from the predicted voltage and VeraGrid's admittance matrices. Each time step is an independent steady-state prediction, not a temporal forecast. The task and batches run on CPU. The bridge covers the fields in its converter and does not fully represent every VeraGrid device or control; validate results against held-out VeraGrid solutions, especially for networks with other injection devices or solver-controlled taps. OPF training and inference are not implemented.

## Troubleshooting

- **PyTorch install fails on macOS:** check `python --version`; use Python 3.12 and a fresh virtual environment.
- **`No module named gridsfm`:** run the combined installer with the Python executable you use for the benchmark.
- **Checkpoint download fails:** verify Hugging Face network access, or set `gridsfm_checkpoint` to an existing local checkpoint in `benchmark_gridsfm_veragrid.py`.
- **A case reports unsupported HVDC/VSC or control modes:** that grid is outside the current bridge's supported input schema; use an AC-only supported Matpower case.

## EnerGNN

`energnn_grid.py` converts a compiled VeraGrid AC `NumericalCircuit` into an
[EnerGNN](https://github.com/energnn/energnn) NumPy-backed H2MG. Install a
compatible EnerGNN environment separately (upstream requires Python 3.11 or
newer). No dependency is added to VeraGrid by this example.
The graph conversion test passes with EnerGNN 0.5.0, JAX 0.12.1 and Flax
0.12.12. If importing EnerGNN fails with `jax.core.Effect`, upgrade Flax to a
version compatible with the installed JAX; Flax 0.12.4 fails with JAX 0.12.1.

```python
import VeraGridEngine.api as gce
from energnn.graph import JaxBackend
from energnn_grid import numerical_circuit_to_energnn

circuit = gce.open_file("case14.gridcal")
nc = gce.compile_numerical_circuit_at(circuit)
context = numerical_circuit_to_energnn(nc).to_backend(JaxBackend())
```

The bus hyper-edges have one port (`id`), and active branch hyper-edges have
`from_bus` and `to_bus` ports. Bus rows follow numerical-circuit order; branch
rows follow `numpy.flatnonzero(nc.passive_branch_data.active)`. Bus features
include scheduled net P/Q, initial voltage magnitude and angle, mode, status,
nominal kV, and shunt admittance. Branch features include all four complex
terminal admittances, rating, and transformer flag. Power, admittances, and
ratings are per unit; voltage angles are radians. Bus injections are scheduled
values, not solved slack or reactive generation. HVDC, VSC and DC networks are
rejected. Other device controls are not encoded separately.

`energnn_grid.py` also provides `train_power_flow` and `predict_power_flow`.
Training solves the selected profile indices with VeraGrid and fits an EnerGNN
model to bus voltage magnitude and angle; prediction returns complex bus
voltages. `energnn_grid_example.py` trains on IEEE 14 load profiles with the
intact network and two single-line outages, then reports errors for a different
held-out line outage against a VeraGrid power flow. Run it with the
project's Python environment. This small demonstration is not a validated
solver: assess accuracy and power-flow residuals on representative held-out
cases before using the predictions.
