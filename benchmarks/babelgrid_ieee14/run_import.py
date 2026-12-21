# This Source Code Form is subject to the terms of the Mozilla Public
# License, v. 2.0. If a copy of the MPL was not distributed with this
# file, You can obtain one at https://mozilla.org/MPL/2.0/.
# SPDX-License-Identifier: MPL-2.0
"""Measure RAW and DYR import coverage for BabelGrid's IEEE 14-bus case."""

import argparse
import csv
import hashlib
from collections import Counter
from pathlib import Path
from typing import Any, TextIO

import networkx as nx
from matplotlib.backends.backend_agg import FigureCanvasAgg
from matplotlib.figure import Figure
from matplotlib.patches import Patch

from VeraGridEngine.basic_structures import Logger
from VeraGridEngine.Devices.multi_circuit import MultiCircuit
from VeraGridEngine.Devices.Injections.generator import Generator
from VeraGridEngine.IO.raw.psse_circuit import PsseCircuit
from VeraGridEngine.IO.raw.psse_conversion_report import PsseConversionEntry, PsseConversionStatus
from VeraGridEngine.IO.raw.psse_file_type import PsseFileType
from VeraGridEngine.IO.raw.raw_parser_writer import read_raw
from VeraGridEngine.IO.raw.raw_to_veragrid import psse_to_veragrid
from VeraGridEngine.IO.raw.versioned.base.dyr import DyrRecord, RawDyr


def main() -> int:
    """Import the supplied case and write its conversion results and figure.

    :return: Zero when all source records and generators have assignments.
    """
    parser: argparse.ArgumentParser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('raw', nargs='?', type=Path, default=Path(__file__).parent / 'data' / 'ieee14.raw')
    parser.add_argument('dyr', nargs='?', type=Path, default=Path(__file__).parent / 'data' / 'ieee14.dyr')
    parser.add_argument('--output', type=Path, default=Path(__file__).parent / 'results')
    args: argparse.Namespace = parser.parse_args()
    output: Path = args.output
    output.mkdir(parents=True, exist_ok=True)

    # Keep the source files untouched and retain the importer's own outcomes.
    logger: Logger = Logger()
    source: PsseCircuit = read_raw(args.raw, logger=logger)
    source.read_auxiliary_file(args.dyr)
    grid: MultiCircuit = psse_to_veragrid(source, logger=logger)
    records: dict[int, DyrRecord] = dict()
    document: RawDyr
    record: DyrRecord
    for document in source.dyr_files:
        for record in document.records:
            records[record.line_number] = record
    entries: tuple[PsseConversionEntry, ...] = source.conversion_report.entries
    model_counts: Counter[str] = Counter()
    converted_counts: Counter[str] = Counter()
    stream: TextIO
    writer: Any
    entry: PsseConversionEntry
    with (output / 'dyr_records.csv').open('w', newline='', encoding='utf-8') as stream:
        writer = csv.writer(stream)
        writer.writerow(('line', 'bus', 'equipment_id', 'model', 'status', 'message'))
        for entry in entries:
            if entry.file_type is PsseFileType.DYR:
                matching_record: DyrRecord | None = records.get(entry.line, None)
                if matching_record is not None:
                    model_counts[matching_record.model] += 1
                    if entry.status is PsseConversionStatus.CONVERTED:
                        converted_counts[matching_record.model] += 1
                    else:
                        pass
                    writer.writerow((entry.line, matching_record.identifier, matching_record.equipment_id,
                                     matching_record.model, entry.status.value, entry.message))
                else:
                    raise ValueError('Conversion report has no matching DYR record at line ' + str(entry.line))
            else:
                pass

    assigned: int = 0
    generator: Generator
    with (output / 'generators.csv').open('w', newline='', encoding='utf-8') as stream:
        writer = csv.writer(stream)
        writer.writerow(('bus', 'generator_id', 'dynamic_model_assigned'))
        for generator in grid.generators:
            has_model: bool = generator.rms_template is not None
            assigned += int(has_model)
            writer.writerow((generator.bus.code, generator.code, has_model))

    total_records: int = sum(model_counts.values())
    converted_records: int = sum(converted_counts.values())
    with (output / 'summary.csv').open('w', newline='', encoding='utf-8') as stream:
        writer = csv.writer(stream)
        writer.writerow(('metric', 'value'))
        writer.writerows((('generators', len(grid.generators)), ('generators_with_dynamic_models', assigned),
                          ('dyr_records', total_records), ('dyr_records_converted', converted_records),
                          ('raw_sha256', hashlib.sha256(args.raw.read_bytes()).hexdigest()),
                          ('dyr_sha256', hashlib.sha256(args.dyr.read_bytes()).hexdigest())))

    # The figure shows assignments and conversion status, not simulated trajectories.
    labels: list[str] = sorted(model_counts)
    converted: list[int] = [converted_counts[label] for label in labels]
    unconverted: list[int] = [model_counts[label] - converted_counts[label] for label in labels]
    figure: Figure = Figure(figsize=(9, 4.5), layout='constrained')
    FigureCanvasAgg(figure)
    axes: Any = figure.subplots(1, 2)
    axes[0].barh(labels, converted, height=0.55, color='#087f8c', label='Converted')
    axes[0].barh(labels, unconverted, left=converted, height=0.55, color='#e7a44b', label='Not converted')
    axes[0].set_xlabel('DYR records')
    axes[0].set_title('Conversion by model')
    axes[0].legend(frameon=False, loc='upper center', bbox_to_anchor=(0.5, -0.18), ncol=2)
    axes[1].barh(('Generators',), (assigned,), height=0.3, color='#087f8c', label='Assigned')
    axes[1].barh(('Generators',), (len(grid.generators) - assigned,), left=(assigned,),
                 height=0.3, color='#e7a44b', label='Not assigned')
    axes[1].set_xlabel('Generators')
    axes[1].set_title('Dynamic assignments')
    axes[1].set_ylim(-0.7, 0.7)
    axes[1].legend(frameon=False, loc='upper center', bbox_to_anchor=(0.5, -0.18), ncol=2)
    figure.suptitle('BabelGrid IEEE 14-bus: import coverage')
    figure.savefig(output / 'import_coverage.png', dpi=160)

    # Show imported connectivity with a deterministic layout, not geographical positions.
    topology: nx.Graph = nx.Graph()
    generator_buses: set[str] = set(generator.bus.code for generator in grid.generators
                                    if generator.rms_template is not None)
    for bus in grid.buses:
        topology.add_node(bus.code)
    with (output / 'branches.csv').open('w', newline='', encoding='utf-8') as stream:
        writer = csv.writer(stream)
        writer.writerow(('from_bus', 'to_bus', 'device_type', 'code'))
        for branch in grid.get_branches():
            topology.add_edge(branch.bus_from.code, branch.bus_to.code)
            writer.writerow((branch.bus_from.code, branch.bus_to.code, branch.device_type.value, branch.code))
    positions: dict = nx.spring_layout(topology, seed=14)
    network_figure: Figure = Figure(figsize=(8, 6), layout='constrained')
    FigureCanvasAgg(network_figure)
    network_axis: Any = network_figure.subplots()
    colors: list[str] = ['#087f8c' if node in generator_buses else '#dce6ed' for node in topology.nodes]
    nx.draw_networkx(topology, pos=positions, ax=network_axis, node_color=colors, node_size=800,
                     edgecolors='#315564', font_size=10, width=1.5)
    network_axis.legend(handles=(Patch(facecolor='#087f8c', label='Dynamic generator'),
                                 Patch(facecolor='#dce6ed', edgecolor='#315564', label='Other bus')),
                        frameon=False, loc='lower left')
    network_axis.set_title('Imported IEEE 14-bus topology (schematic layout)')
    network_axis.set_axis_off()
    network_figure.savefig(output / 'network_topology.png', dpi=160)

    print(f'DYR records: {converted_records}/{total_records} converted')
    print(f'Generators: {assigned}/{len(grid.generators)} with dynamic models')
    print(f'Results: {output}')
    if (total_records > 0 and len(grid.generators) > 0 and total_records == len(records)
            and converted_records == total_records and assigned == len(grid.generators)):
        return 0
    else:
        return 1


if __name__ == '__main__':
    raise SystemExit(main())
