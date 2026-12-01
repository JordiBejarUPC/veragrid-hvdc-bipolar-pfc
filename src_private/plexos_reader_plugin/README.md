# PLEXOS Reader

This experimental plugin reads XML and ZIP model exports without a
simulation-results folder. Run `make_plugin.py` in the VeraGrid Python
environment to build an installable archive in `releases`. Select a PLEXOS
file and read it. The reader prepares the available base network and presents
a summary before import. Importing replaces the
current grid after confirmation; save existing work first.
Run `build_and_deploy.py` with the VeraGrid Python environment to build and
install the archive in the local plugin folder. This replaces any existing
`plexos_reader_plugin` installation; restart VeraGrid to load the update.
ZIP archives must contain exactly one XML model. Excel exports are not yet
supported by this plugin.
PLEXOS solution archives contain result indexes and `t_data_*.BIN` files;
they do not contain the input model tables. The window opens a searchable
catalog and displays an individual result series when selected. The solution
is not yet imported into VeraGrid results or associated with an input grid.
The experimental `PlexosSolution` reader catalogs solution series and reads
individual indexed binary arrays without extracting the full archive. One
annual generation value was checked against a PLEXOS-generated CSV and matched
to floating-point precision. The interval mapping retains the source period
identifier and interval count when multiple intervals share a stored result;
it does not treat the repeated value as independent interval data. The reader
is available in the import window but is not yet connected to VeraGrid results.
The solution catalog includes source classes and collections, and batches of
arrays can be read in binary order in one decompression pass. The reader does
not treat simulation results as input profiles.
`generator_generation()` maps uniquely named generator generation to an
MW time table for compatible one-to-one ST Schedule intervals. It reports
unmatched or ambiguous devices; other phases, samples and result types are
not mapped by this function. The window displays matching generation against
the active grid automatically. It is not yet registered as a VeraGrid study:
the existing results registry uses fixed study types, so using the OPF slot
would mislabel the PLEXOS results and could replace an existing OPF study.
PLEXOS Model objects are simulation configurations that can combine scenario
objects; they are not automatically equivalent to VeraGrid scenario
alternatives. Their configuration and overrides are not yet imported.

The converter maps nodes, their Region and Zone memberships, connected
generators, batteries, fixed loads, lines and transformers. Battery capacity,
power, state of charge and efficiencies are converted using the PLEXOS Battery
property conventions. Hydro Storage objects are not mapped to batteries.
Metric physical-volume storages with resolved bounds are imported as fluid
nodes, converting cumec-days to hm³. Static natural inflow and its multiplier
are mapped when unqualified. Immediate waterways with compatible endpoints
and simple flow constraints are imported as fluid paths. Generator links and
qualified inflows or waterways still require mapping. The parser reports
storages it cannot yet convert. BEST2025 uses energy-based hydro units (GWh and MW), while
VeraGrid fluid nodes use physical volume and flow; converting between them
requires hydraulic information that has not yet been mapped. The intermediate
unconverted source storage records are not saved in the resulting VeraGrid circuit.
Battery state-of-charge and efficiency defaults are read from source model
metadata when present; the fallback charge efficiency is the 70% value in the
bundled PLEXOS 9.1 property metadata.
It multiplies per-unit generator capacities by installed-unit
counts and uses Node Units for bus in-service status. Minimum stable generation is not imposed because the number of
committed units is unknown. Branches with no reactance or nominal voltage are disabled; branches
without endpoints and generators without nodes are skipped. The import log
reports omissions and assumptions. Generation dispatch, reactive powers,
MVA ratings and complete scenario behavior are not reconstructed. The output
requires engineering review and is not a validated power-flow case.

The import window reads untagged names-in-columns node demand files when the
Data File specifies its periods per day and the regional and participation
scaling is known. Missing, ambiguous, shifted, gapped or non-finite series
are skipped and logged. Individual scenario-tagged demand files are imported
as explicitly labelled demand-only multiverse alternatives when their time
resolution is consistent. Other overrides for those scenarios remain unapplied.

For XML and ZIP input, `PlxModel.source_tables` retains the source tables as
data frames, including `t_data` and `t_tag`. These records are preserved for
inspection. Scenario-tagged values are excluded from the initial base
convenience objects; selected-model variants use the static resolver.
The convenience objects do not resolve band, date, or profile precedence and
must not be treated as a complete model.
The PLEXOS 9.1 installation's `master.xml` identifies line and transformer
resistance and reactance as per-unit quantities, and electrical maximum flow
as MW. This metadata alone does not establish their reference base or justify
using MW directly as an MVA thermal limit.

Generator `units` and per-unit `p_max` are stored separately. Node `Load`
and `Fixed Load` are also retained separately, along with their profile
references. The bundled PLEXOS guide describes fixed load as additive, while
the other load can be affected by regional and participation factors; those
factors are not yet converted.
The PLEXOS guide notes that a missing Node Load Participation Factor may
default to zero in a multi-node region, rather than always defaulting to one;
the parser retains explicitly provided node and zone participation factors,
regional demand and related inputs. Static demand is allocated only when the
required factors are explicit or the one-node regional default applies, and no relevant input is profile-driven; other
cases are logged. Unconverted intermediate values are not saved to the circuit.
BEST2025 uses demand profiles and contains no node voltage or line impedance
values, so it cannot validate an AC power-flow conversion on its own.
An RTS PLEXOS export in the local ReePlexos research files was also checked:
its 73 node statuses and 121 line records were retained, including a direct
comparison of one line reactance. VeraGrid may classify lines connecting
different nominal voltages as transformers. This is not a power-flow parity test.

`get_profile_options()` lists source file paths with their scenario tags.
`select_profile_path()` selects a single unambiguous path for a chosen model
using its active scenario read orders. Dated, banded and tied paths remain
unresolved; the window imports untagged paths and unambiguous single-tag paths.
`parse_named_period_profile()` reads the names-in-columns CSV format with
explicit YEAR, MONTH, DAY and one-based PERIOD fields. Its caller must supply
periods per day from the PLEXOS settings; `get_periods_per_day()` checks the
Data File override and falls back to the selected model's Horizon setting.
It does not infer a resolution from potentially incomplete input. Date/time conventions, missing-value methods,
scaling and other PLEXOS CSV layouts still require implementation.
When optional profile loading cannot resolve one unambiguous base file, the
reader records the issue in `profile_issues` instead of picking an arbitrary
scenario. Mapping PLEXOS alternatives into VeraGrid stochastic profiles
remains to be implemented; PLEXOS scenario tags can be combined,
so a tag is not automatically an independent stochastic trajectory.
`get_model_scenarios()` lists the scenario combination for each source model;
BEST2025 contains 561 such models. Selecting a source model and resolving its
scenario and time-dependent overrides is required for complete model alternatives.
`get_scenario_read_orders()` exposes scenario-level orders and model-specific
values separately; repeated model-specific values are flagged as ambiguous.
It does not resolve dates, tags or ties.
`resolve_static_values()` applies a selected model's read orders to
static source records, optionally resolving Date From against a snapshot. It
excludes property groups that have ambiguous Date To, banded, external-file or otherwise ambiguous records. Equal-priority
conflicts are also excluded. The selected-model conversion uses these resolved
static records; multiverse roots remain incomplete for unresolved records.

The installed PLEXOS Guide's `Scenario.ReadOrder` and
`ModelScenarios.ReadOrder` pages describe scenario priority: later-read data
overwrites earlier data, with model-specific read order able to override the
scenario's order. The static resolver applies unambiguous read orders but
does not yet resolve all ties or time-dependent overrides.
