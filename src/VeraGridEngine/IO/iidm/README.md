# IIDM identities in VeraGrid

IIDM identifiers for imported substations, voltage levels, bus-breaker buses,
lines and other supported equipment are stored in the VeraGrid device's `code`.
Names remain display names and `idtag` is the VeraGrid device identity; neither
should be substituted for an IIDM identifier when resolving external events.

For a node-breaker voltage level, each IIDM `busbarSection` is retained as a
VeraGrid `BusBar`. Its `code` is the original IIDM section ID and its
`voltage_level` references the imported voltage level. The existing
`Bus.bus_bar` reference points from a calculation bus to a physical busbar
when exactly one section maps to that bus. Several calculation buses can point
to the same physical busbar. Connections that would merge distinct sections are
preserved as reducible VeraGrid switches, so numerical topology processing can
combine them without discarding section identity. If the IIDM itself puts
multiple sections on the exact same node, the importer leaves `bus_bar` unset
instead of choosing one section. The voltage level and substation retain their
original IIDM IDs in `code`.

The bus link describes the topology at import time. Non-retained closed
switches and internal connections that do not join distinct sections are still
collapsed, and those switches are not retained as independent devices. The
original node-breaker topology and links after subsequent switching cannot
therefore be reconstructed from these references alone. Preserved IIDM internal
connections are represented by reducible switches without an original IIDM ID.
The native `.veragrid` project format persists the section IDs and bus links;
this does not establish a lossless node-breaker IIDM export. Do not infer a
section's identity from the electrical bus's generated name or code.
