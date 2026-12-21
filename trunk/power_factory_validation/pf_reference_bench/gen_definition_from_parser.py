"""Generate the DGS export-definition variables from the parser's own declared properties.

For every table present in the given DGS files, the parser class registered for it
(``DgsCircuit.ELEMENT_CLASS_BY_KIND``) gives its ``properties_list``. Each monitor of that class in the base
definition keeps its variables and gains every declared property, as ``e:<name>`` (or the name itself when it already
carries a calculation prefix such as ``m:``, ``c:`` or ``s:``). Vector cells (``name:0``, ``name:SIZEROW``,
``name_SIZEROW``) become the vector attribute once, because PowerFactory exports a vector's size and cells by itself.
Parser fields measured as absent from a PowerFactory class (``excluded_attributes.json``) are not added.

Usage, from an environment where VeraGridEngine is importable:
    python gen_definition_from_parser.py BASE.json OUT.json A.dgs [B.dgs ...]
BASE may be OUT itself: the generation is idempotent.
"""

from VeraGridEngine.IO.dgs.devices.dgs_circuit import DgsCircuit
import argparse
import json
import re
from pathlib import Path
from typing import Dict, List, Optional, Set, Type


import VeraGridEngine.IO.dgs.devices as dgs_dev

PREFIXES = ('e', 'm', 'c', 's')
EXCLUSIONS = Path(__file__).with_name('excluded_attributes.json')


def dgs_tables(paths: List[Path]) -> Set[str]:
    """Table names declared by the ``$$`` headers of the given DGS files.

    :param paths: DGS ASCII files.
    :return: Table names.
    """
    tables: Set[str] = set()
    for path in paths:
        with path.open(encoding='latin-1') as handle:
            for line in handle:
                if line.startswith('$$'):
                    tables.add(line[2:].split(';')[0])
                else:
                    pass
    return tables


def monitor_variable(name: str) -> Optional[str]:
    """PowerFactory monitor variable for one declared DGS property name.

    :param name: DgsProperty name, e.g. ``isetp``, ``sSig:0``, ``mTaps_SIZEROW``, ``m:P:busac``.
    :return: Monitor variable, or None for identifiers PowerFactory writes by itself.
    """
    if name in ('FID', 'OP', 'ID'):
        return None
    else:
        parts: List[str] = re.sub(r'(_SIZEROW|_SIZECOL)$', '', name).split(':')
        while len(parts) > 1 and (parts[-1] in ('SIZEROW', 'SIZECOL', 'act') or parts[-1].isdigit()):
            parts = parts[:-1]
        if parts[0] in PREFIXES and len(parts) >= 2:
            return ':'.join(parts)
        else:
            return 'e:' + parts[0]


def generate(base: Dict[str, dict], tables: Set[str], exclusions: Dict[str, Dict[str, str]]) -> Dict[str, object]:
    """Add the parser-declared variables of every table to the base definition, minus the measured exclusions.

    :param base: Definition snapshot {monitor name: {"classnm": class, "vars": [...]}}.
    :param tables: Tables present in the DGS files.
    :param exclusions: {class: {variable: reason}} parser fields measured as absent from PowerFactory.
    :return: {"definition": new snapshot, "report": what changed per monitor and what could not be mapped}.
    """
    registry: Dict[str, Type[dgs_dev.DGSElement]] = DgsCircuit.ELEMENT_CLASS_BY_KIND
    definition: Dict[str, dict] = json.loads(json.dumps(base))
    report: Dict[str, object] = dict(added=dict(), excluded=dict(), no_monitor=list(), no_parser_class=list())
    monitors: Dict[str, List[str]] = dict()
    for key, monitor in definition.items():
        monitors.setdefault(monitor['classnm'], list()).append(key)
    for table in sorted(tables):
        cls: Optional[Type[dgs_dev.DGSElement]] = registry.get(table, None)
        if cls is None:
            report['no_parser_class'].append(table)
        elif table not in monitors:
            report['no_monitor'].append(table)
        else:
            declared: List[str] = [v for v in (monitor_variable(p.name) for p in cls.properties_list) if v]
            excluded: Dict[str, str] = exclusions.get(table, dict())
            for key in monitors[table]:
                before: List[str] = definition[key]['vars']
                # Exclusions only filter what the parser adds: the base definition stays as PowerFactory had it.
                after: List[str] = list(dict.fromkeys(before + [v for v in declared if v not in excluded]))
                definition[key]['vars'] = after
                report['added'][f'{table} [{key}]'] = [v for v in after if v not in before]
                dropped: List[str] = sorted({v for v in declared if v in excluded and v not in before})
                if dropped:
                    report['excluded'][f'{table} [{key}]'] = dropped
                else:
                    pass
    return dict(definition=definition, report=report)


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument('base', type=Path)
    parser.add_argument('out', type=Path)
    parser.add_argument('dgs', type=Path, nargs='+')
    args = parser.parse_args()
    base: Dict[str, dict] = json.loads(args.base.read_text(encoding='utf-8'))
    exclusions: Dict[str, Dict[str, str]] = json.loads(EXCLUSIONS.read_text(encoding='utf-8'))['classes']
    result: Dict[str, object] = generate(base, dgs_tables(args.dgs), exclusions)
    args.out.write_text(json.dumps(result['definition'], indent=1) + '\n', encoding='utf-8')
    args.out.with_name(args.out.stem + '_report.json').write_text(json.dumps(result['report'], indent=1) + '\n',
                                                                  encoding='utf-8')
    print(json.dumps({k: v for k, v in result['report'].items() if k != 'added'}, indent=1))


if __name__ == '__main__':
    main()
