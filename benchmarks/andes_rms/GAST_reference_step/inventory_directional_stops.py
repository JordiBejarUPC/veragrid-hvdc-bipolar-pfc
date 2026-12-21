"""Inventory static call sites that construct directional state stops."""
import ast
from pathlib import Path

import pandas as pd


def main() -> None:
    """Find direct helper calls and bounded ControlRealization stages.

    :return: None.
    """
    root: Path = Path(__file__).resolve().parents[3]
    templates: Path = root / 'src/VeraGridEngine/Templates/Rms'
    records: list[tuple[str, int, str]] = list()
    for path in sorted(templates.rglob('*.py')):
        tree: ast.AST = ast.parse(path.read_text())
        builders: set[str] = set()
        for node in ast.walk(tree):
            if isinstance(node, ast.AnnAssign) and isinstance(node.target, ast.Name) and isinstance(node.value, ast.Call):
                if isinstance(node.value.func, ast.Name) and node.value.func.id == 'ControlRealization':
                    builders.add(node.target.id)
                else:
                    pass
            elif isinstance(node, ast.Assign) and isinstance(node.value, ast.Call):
                if isinstance(node.value.func, ast.Name) and node.value.func.id == 'ControlRealization':
                    for target in node.targets:
                        if isinstance(target, ast.Name):
                            builders.add(target.id)
                        else:
                            pass
                else:
                    pass
            else:
                pass
        for node in ast.walk(tree):
            if isinstance(node, ast.Call) and isinstance(node.func, ast.Name) and node.func.id == '_anti_windup_state_derivative':
                records.append((str(path.relative_to(templates)), node.lineno, 'direct helper'))
            elif isinstance(node, ast.Call) and isinstance(node.func, ast.Attribute) and isinstance(node.func.value, ast.Name):
                method: str = node.func.attr
                keywords: set[str | None] = set(keyword.arg for keyword in node.keywords)
                positional: int = len(node.args)
                bounded: bool = (method == 'lag' and (positional >= 7 or {'lower', 'upper'}.issubset(keywords))) or (
                    method == 'differential' and (positional >= 5 or {'lower', 'upper'}.issubset(keywords)))
                if node.func.value.id in builders and bounded:
                    records.append((str(path.relative_to(templates)), node.lineno, f'bounded {method}'))
                else:
                    pass
            else:
                pass
    frame: pd.DataFrame = pd.DataFrame(records, columns=['template_path', 'line', 'call_type'])
    assert not frame.empty and ((frame['template_path'] == 'governors/gast.py') & (frame['call_type'] == 'bounded lag')).any()
    frame.sort_values(['template_path', 'line']).to_csv(Path(__file__).resolve().parent / 'directional_stop_calls.csv', index=False)
    print('Call sites:', len(frame), 'files:', frame['template_path'].nunique())


if __name__ == '__main__':
    main()
else:
    pass
