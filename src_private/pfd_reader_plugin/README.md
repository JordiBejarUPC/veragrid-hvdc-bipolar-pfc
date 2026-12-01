# PFD Reader

Build an installable `.vgplugin` by running `make_plugin.py` with the VeraGrid Python environment. The archive is written to `releases/`. Install it using VeraGrid's plugin manager and restart VeraGrid. The plugin includes its own copy of the experimental PFD extractor and requires the matching VeraGrid DGS implementation and its existing dependencies.

To build and install locally in one step, run `build_and_deploy.py` with the VeraGrid Python environment. This replaces the existing installed `pfd_reader_plugin` folder; restart VeraGrid to load the updated code.

Select a project PFD and optionally a library PFD, then click **Read PFD**. Browse its objects by class prefix and select a class to inspect its values. The object and log views are read-only. Review the diagnostics, then click **Accept** to convert the loaded circuit and confirm replacement of the current grid. The conversion log opens after the plugin closes. Save any existing work first. The PFD reader and the DGS-to-VeraGrid conversion are incomplete; unsupported objects, references, graphics, and other source information may be lost. The import uses the static DGS conversion.

On Windows, selecting a project also searches PowerFactory version folders under `Program Files/DIgSILENT` and `Program Files (x86)/DIgSILENT` for library-named PFD exports. One candidate is selected automatically; if several are found, choose the export matching the project version. A library is optional and can also be selected manually. PowerFactory libraries may need to be exported to PFD first.

Edit `src/pfd_reader_plugin/pfd_reader.ui` in Qt Designer and run `src/pfd_reader_plugin/update_gui.py` to regenerate `pfd_reader.py`.
