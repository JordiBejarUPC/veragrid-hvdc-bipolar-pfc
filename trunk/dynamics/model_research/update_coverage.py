# SPDX-License-Identifier: MPL-2.0
"""Regenerate the complete documented source-model inventory against live import bindings."""
from __future__ import annotations

import argparse
import csv
import io
from enum import Enum
from pathlib import Path
import re
from typing import Any
from VeraGridEngine.IO.raw.dyr_to_veragrid import PsseDynamicBinding, dynamic_binding
from VeraGridEngine.IO.raw.versioned.base.dyr import (
    RawDyr, DynamicModelSchema, UserDynamicModelSchema, UserModelType,
)
from VeraGridEngine.IO.raw.versioned.v33.dyr import RawDyrV33
from VeraGridEngine.IO.raw.versioned.v34.dyr import RawDyrV34
from VeraGridEngine.IO.raw.versioned.v35.dyr import RawDyrV35
from VeraGridEngine.IO.raw.versioned.v36.dyr import RawDyrV36
from VeraGridEngine.enumerations import InternationalStandardModel


class ImportCoverage(Enum):
    """Source binding evidence, independent of existing native catalogue entries."""

    REVIEWED = 'reviewed_with_restrictions'
    DOCUMENTED_PROJECTION = 'documented_ieeest_projection'
    PENDING = 'pending'


class InventoryModel:
    """One exact source identifier, documented family and inventory snapshot."""

    __slots__ = ('name','family','snapshot')

    def __init__(self, name: str, family: str, snapshot: str) -> None:
        """Store documentary inventory identity without normalizing its spelling.

        :param name: Exact model name, including mixed-case utility identifiers.
        :param family: Family heading from the supplied inventory table.
        :param snapshot: Supplied source-library snapshot containing this identifier.
        """
        self.name: str = name
        self.family: str = family
        self.snapshot: str = snapshot


def read_inventory(document: Path) -> tuple[InventoryModel,...]:
    """Read both documented inventories and reject accidental loss/duplication of identifiers.

    :param document: Maintained IO format/coverage Markdown document.
    :return: Exactly 445 unique source identifiers in deterministic name order.
    :raises ValueError: Inventory count changed or source layout no longer matches.
    """
    content: str = document.read_text()
    main_start: int = content.index('#### Main library: PSS/E 35.2')
    legacy_start: int = content.index('#### Additional legacy names:',main_start)
    end: int = content.index('#### Supplied vendor libraries:',legacy_start)
    sections: tuple[tuple[str,str],...] = (('35.2',content[main_start:legacy_start]),('33.10',content[legacy_start:end]))
    # A keyed lookup detects repeated source identifiers while retaining source spelling.
    models: dict[str,InventoryModel] = dict()
    for snapshot, section in sections:
        for line in section.splitlines():
            family: str
            payload: str
            if line.startswith('|'):
                columns: list[str] = line.split('|')
                family = columns[1].strip()
                payload = '|'.join(columns[2:])
            elif line.startswith('Reviewed legacy names:'):
                family = 'Turbine-Governor'
                payload = line
            else:
                family = ''
                payload = ''
            for name in re.findall(r'`([^`]+)`',payload):
                previous: InventoryModel | None = models.get(name.upper(),None)
                if previous is None:
                    models[name.upper()] = InventoryModel(name,family,snapshot)
                elif previous.family != family or previous.snapshot != snapshot:
                    raise ValueError('Conflicting inventory identity: '+name)
                else:
                    pass
    if len(models) != 445 or sum(model.snapshot == '35.2' for model in models.values()) != 407:
        raise ValueError('Expected 407 main and 38 additional legacy identifiers; found '+str(len(models)))
    else:
        return tuple(models[name] for name in sorted(models))


def layout_description(document: RawDyr, name: str) -> str:
    """Describe actual release-owned grammar without inferring native conversion coverage.

    :param document: Concrete parser profile.
    :param name: Exact source identifier.
    :return: Built-in/user layout metadata, or retained/unreviewed status.
    """
    builtin: DynamicModelSchema | None = document.get_model_schema(name)
    auxiliary: DynamicModelSchema | None = document.get_auxiliary_signal_schema(name)
    user: UserDynamicModelSchema | None = document.get_user_model_schema(name)
    if builtin is not None:
        return (f'builtin;ICON={len(builtin.icon_names)};CON={len(builtin.parameters)};'
                'ICON_FIELDS='+','.join(builtin.icon_names)+';CON_FIELDS='+','.join(builtin.parameters))
    elif auxiliary is not None:
        return (f'auxiliary;ICON={len(auxiliary.icon_names)};CON={len(auxiliary.parameters)};'
                'ICON_FIELDS='+','.join(auxiliary.icon_names)+';CON_FIELDS='+','.join(auxiliary.parameters))
    elif user is not None:
        keyword: str = 'USRLOD' if user.model_type == UserModelType.LOAD else 'USRMDL'
        reserved: str = '' if user.reserved_icon_count is None else ';NR='+str(user.reserved_icon_count)
        return (f'{keyword};IC={int(user.model_type)};IT={user.call_type};ICON={len(user.layout.icon_names)};'
                f'CON={len(user.layout.parameters)};NS={user.state_count};NV={user.variable_count}'
                + reserved + ';ICON_FIELDS='+','.join(user.layout.icon_names)
                + ';CON_FIELDS='+','.join(user.layout.parameters))
    else:
        return 'retained_unreviewed'


def render_coverage(models: tuple[InventoryModel,...]) -> tuple[str,int,int]:
    """Combine the inventory with live explicit bindings and release schema selection.

    Native catalogue availability is a separate column and never promotes a
    pending binding to reviewed. PSS1A is recorded as a documented IEEEST
    parameter projection because PSS/E supplies no direct PSS1A DYR record.

    :param models: Validated complete documentary source inventory.
    :return: CSV, reviewed direct bindings, and documented projections.
    """
    stream: io.StringIO = io.StringIO(newline='')
    writer: Any = csv.writer(stream,lineterminator='\n')
    writer.writerow(('source_identifier','family','inventory_snapshot','import_status','native_catalogue_entry',
        'reviewed_binding_target','binding_role','v33_layout','v34_layout','v35_layout','v36_layout'))
    catalogue: dict[str,str] = dict((model.value.upper(),model.value) for model in InternationalStandardModel)
    profiles: tuple[RawDyr,...] = (RawDyrV33(),RawDyrV34(),RawDyrV35(),RawDyrV36())
    reviewed: int = 0
    projections: int = 0
    for model in models:
        binding: PsseDynamicBinding | None = dynamic_binding(model.name)
        if binding is None and model.name == 'PSS1A':
            state: ImportCoverage = ImportCoverage.DOCUMENTED_PROJECTION
            target: str = 'IEEEST_parameter_projection'
            role: str = 'stabilizer'
            projections += 1
        elif binding is None:
            state = ImportCoverage.PENDING
            target = ''
            role = ''
        else:
            state = ImportCoverage.REVIEWED
            target = 'dedicated_native_builder' if binding.standard is None else binding.standard.value
            role = binding.role.value

        reviewed += int(state == ImportCoverage.REVIEWED)
        writer.writerow((model.name,model.family,model.snapshot,state.value,catalogue.get(model.name.upper(),''),
            target,role,layout_description(profiles[0],model.name),layout_description(profiles[1],model.name),
            layout_description(profiles[2],model.name),layout_description(profiles[3],model.name)))
    return stream.getvalue(),reviewed,projections


def main() -> int:
    """Write or check the persistent complete source-model coverage ledger.

    :return: Zero for a current/written ledger, one for a stale checked artifact.
    """
    parser: argparse.ArgumentParser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--check',action='store_true',help='Fail if the committed ledger differs from live bindings/schemas.')
    arguments: argparse.Namespace = parser.parse_args()
    root: Path = Path(__file__).resolve().parents[3]
    models: tuple[InventoryModel,...] = read_inventory(root/'src/VeraGridEngine/IO/raw/PSSE_FILE_FORMATS.md')
    content: str
    reviewed: int
    projections: int
    content,reviewed,projections = render_coverage(models)
    destination: Path = Path(__file__).resolve().parent/'MODEL_COVERAGE.csv'
    if arguments.check:
        if not destination.exists() or destination.read_text() != content:
            print('Coverage ledger is stale; regenerate update_coverage.py.')
            return 1
        else:
            pass
    else:
        destination.write_text(content)
    pending: int = len(models) - reviewed - projections
    print(f'{reviewed}/{len(models)} reviewed source bindings; {projections} documented projections; '
          f'{pending} pending; {len(InternationalStandardModel)} native catalogue entries.')
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
else:
    pass
