# PSCAD Reader

Build an installable `.vgplugin` by running `make_plugin.py` with the VeraGrid Python environment. The archive is written to `releases/`. Run `build_and_deploy.py` to build and install it in the local VeraGrid plugins folder in one step. Restart VeraGrid to load the plugin.

## Capabilities
- Parses PSCAD `.pscx` (case), `.pslx` (library), and `.pswx` (workspace) XML files using bundled `master_library.json` port and default parameter metadata.
- Resolves 8-way component orientations, orthogonal wire/bus T-junctions, `xnode`/`pin`/`ground`/`multimeter`/`ammeter` connectivity, and hierarchical sub-pages.
- Converts buses, sources, synchronous/induction/PM machines, fixed loads, passive RLC elements, 2W/3W transformers, transmission lines/cables, breakers, and shunts into a VeraGrid `MultiCircuit`.
- Attaches VeraGrid EMT templates (`src/pscad_reader_plugin/templates/`) matching PSCAD EMTDC models (sources, loads, machines, transformers, exciters, governors, PSS, power electronics/FACTS, PV/BESS/wind, faults/filters/arresters, and CSMF control blocks).
