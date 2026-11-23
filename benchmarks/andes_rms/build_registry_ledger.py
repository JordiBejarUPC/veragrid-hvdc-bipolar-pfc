"""Index audit evidence for the international-standard RMS registry."""
import ast
import inspect
from pathlib import Path
import re

import pandas as pd

import VeraGridEngine.Templates.Rms as rms_registry
from VeraGridEngine.Templates.Rms.international_models import get_international_model_builders
from VeraGridEngine.enumerations import InternationalStandardModel


def main() -> None:
    """Save registry entries and automatic evidence locators for human review.

    :return: None.
    """
    benchmark: Path = Path(__file__).resolve().parent
    root: Path = benchmark.parents[1]
    rms: Path = root / 'src/VeraGridEngine/Templates/Rms'
    source: str = (rms / '__init__.py').read_text()
    report: str = '\n'.join(line for line in (rms / 'VERAGRID_RMS_ANDES_AUDIT.md').read_text().splitlines()
                            if not line.startswith('|'))
    tree: ast.Module = ast.parse(source)
    dispatch: dict[str, str] = dict()
    function: ast.FunctionDef = next(node for node in tree.body if isinstance(node, ast.FunctionDef)
                                     and node.name == 'build_international_standard_template')
    for node in ast.walk(function):
        if isinstance(node, ast.If) and isinstance(node.test, ast.Compare):
            for comparator in node.test.comparators:
                if isinstance(comparator, ast.Attribute) and isinstance(comparator.value, ast.Name):
                    if comparator.value.id == 'InternationalStandardModel':
                        for statement in node.body:
                            if isinstance(statement, ast.Assign) and isinstance(statement.value, ast.Call):
                                if isinstance(statement.value.func, ast.Name):
                                    dispatch[comparator.attr] = statement.value.func.id
                                else:
                                    pass
                            else:
                                pass
                    else:
                        pass
                else:
                    pass
        else:
            pass
    registry_members: dict[str, object] = dict(inspect.getmembers(rms_registry))
    fallback: dict[str, object] = get_international_model_builders()
    scripts: list[Path] = sorted(benchmark.rglob('*.py'))
    script_sources: list[tuple[Path, str]] = list((path, path.read_text()) for path in scripts)
    rows: list[dict[str, str | bool | int]] = list()
    for model in InternationalStandardModel:
        function_name: str | None = dispatch.get(model.name, None)
        if function_name is not None:
            builder: object | None = registry_members.get(function_name, None)
        else:
            builder = fallback.get(model.name, None)
        if builder is not None:
            builder_file: str | None = inspect.getsourcefile(builder)
        else:
            builder_file = None
        if builder_file is not None and Path(builder_file).is_relative_to(rms):
            relative: str = Path(builder_file).relative_to(rms).as_posix()
            module: str = 'VeraGridEngine.Templates.Rms.' + relative.removesuffix('.py').replace('/', '.')
            cited: bool = relative in report
            references: list[str] = list(path.relative_to(benchmark).as_posix() for path, content in script_sources
                                         if module in content)
        else:
            relative = ''
            cited = False
            references = list()
        pattern: str = r'(?<![A-Za-z0-9])' + re.escape(model.name) + r'(?![A-Za-z0-9])'
        rows.append(dict(registry_model=model.name, builder=function_name or '', source_file=relative,
                         source_path_in_report_prose=cited,
                         name_in_report_prose=bool(re.search(pattern, report, re.IGNORECASE)),
                         benchmark_scripts_count=len(references), benchmark_scripts='; '.join(references)))
    frame: pd.DataFrame = pd.DataFrame(rows)
    # Reviewed entries require an explicit, existing model-specific evidence record.
    reviewed: pd.DataFrame = pd.read_csv(benchmark / 'international_reviewed_evidence.csv').fillna('')
    assert reviewed['registry_model'].is_unique
    assert set(reviewed['registry_model']).issubset(set(frame['registry_model']))
    assert all((benchmark / path).is_file() for path in reviewed['evidence'])
    frame = frame.merge(reviewed, on='registry_model', how='left', validate='one_to_one').fillna('')
    frame.loc[frame['review_class'] == '', 'review_class'] = 'not yet manually classified'
    assert len(frame) == len(list(InternationalStandardModel))
    assert frame['registry_model'].is_unique
    assert frame.loc[frame['registry_model'] == 'EXAC1', 'source_file'].iloc[0] == 'common/brushless_exciter.py'
    assert frame.loc[frame['registry_model'] == 'IEEL', 'source_file'].iloc[0] == 'excitation_limiters/ieel.py'
    frame.to_csv(benchmark / 'international_registry_evidence.csv', index=False)
    print('Registry entries:', len(frame))
    print('Resolved builder files:', int((frame['source_file'] != '').sum()))
    print('Source paths cited in report prose:', int(frame['source_path_in_report_prose'].sum()))
    print('Builder modules mentioned by benchmark scripts:', int((frame['benchmark_scripts_count'] > 0).sum()))
    print('Manually classified entries:', len(reviewed))
    print('Unclassified entries may also have evidence; comparison is not full verification.')


if __name__ == '__main__':
    main()
else:
    pass
