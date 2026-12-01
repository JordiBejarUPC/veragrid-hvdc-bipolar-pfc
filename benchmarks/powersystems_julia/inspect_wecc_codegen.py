"""Isolate expression rebuilding from a physical WECC stabilizer model change."""

import argparse
import ast
import hashlib
import inspect
import json
from enum import Enum
from pathlib import Path
from types import FunctionType

from numba.core.typing.templates import Signature

from run_rms_time_series import DATA
from VeraGridEngine.Devices.Injections.generator import Generator
from VeraGridEngine.Devices.multi_circuit import MultiCircuit
from VeraGridEngine.IO.file_open import FileOpen
from VeraGridEngine.Utils.Symbolic.block import Block
from VeraGridEngine.Utils.Symbolic.jit_compiler_rms_numba_comp import RmsEagerEquationCompiler
from VeraGridEngine.Utils.Symbolic.symbolic import Expr, Var


class ProbeMode(Enum):
    """Select the original graph, a no-op rebuild, or the current corrected graph."""

    OLD = 'old'
    NOOP = 'noop'
    CORRECTED = 'corrected'


def main() -> None:
    """Generate AD source without compiling it or integrating the model.

    :returns: None; writes equation fingerprints and generated-source dimensions.
    """
    parser: argparse.ArgumentParser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('mode', choices=('old', 'noop', 'corrected'))
    parser.add_argument('--output', type=Path, required=True)
    args: argparse.Namespace = parser.parse_args()
    mode: ProbeMode = ProbeMode(args.mode)
    path: Path = DATA / ('wecc_240_time_domain.veragrid' if mode == ProbeMode.CORRECTED
                         else 'wecc_240.veragrid')
    grid: MultiCircuit = FileOpen(file_name=str(path)).open()
    generator: Generator | None = None
    candidate: Generator
    for candidate in grid.generators:
        if candidate.name == '1333_G':
            generator = candidate
        else:
            pass
    if generator is None:
        print('Representative WECC generator 1333_G was not found')
        return
    else:
        block: Block = generator.rms_model
    # An identity replacement is a control: mathematical equation strings must
    # stay identical, even if rebuilding the shared graph changes code generation.
    before: str = '\n'.join(str(equation) for collection in
                           (block.state_eqs, block.algebraic_eqs) for equation in collection)
    old_input: Var | None = None
    variable: Var
    for variable in block.state_vars:
        if variable.name == 'x_p2':
            old_input = variable
        else:
            pass
    if mode == ProbeMode.NOOP and old_input is not None:
        block.update_equations(old_input, old_input)
    else:
        pass
    after: str = '\n'.join(str(equation) for collection in
                          (block.state_eqs, block.algebraic_eqs) for equation in collection)
    variables: list[Var] = list(block.state_vars)
    variables.extend(block.algebraic_vars)
    variables.extend(block.in_vars)
    parameters: list[Var] = list(block.event_dict)
    parameters.extend(block.parameters)
    equations: list[Expr] = list(block.state_eqs)
    equations.extend(block.algebraic_eqs)
    compiler: RmsEagerEquationCompiler = RmsEagerEquationCompiler(variables, parameters, list())
    function: FunctionType
    signature: Signature
    function, signature = compiler.compile_ad_kernel(equations)
    source: str = inspect.getsource(function)
    output: Path = args.output
    output.parent.mkdir(parents=True, exist_ok=True)
    output.write_text(json.dumps(dict(mode=mode.value, generator=generator.name,
        unchanged_equation_strings=before == after,
        equations_before_sha256=hashlib.sha256(before.encode()).hexdigest(),
        equations_after_sha256=hashlib.sha256(after.encode()).hexdigest(),
        fixture_sha256=hashlib.sha256(path.read_bytes()).hexdigest(),
        source_bytes=len(source.encode()), ast_nodes=sum(1 for node in ast.walk(ast.parse(source))),
        source_lines=len(source.splitlines()), numba_compilation_performed=False), indent=2)+'\n')
    print(output.read_text())


if __name__ == '__main__':
    main()
else:
    pass
