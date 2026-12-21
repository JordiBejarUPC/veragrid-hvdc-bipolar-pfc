"""Export the WECC time-domain fixture with the IEEEST constraint eliminated."""

from pathlib import Path

from run_rms_time_series import DATA
from VeraGridEngine.Devices.multi_circuit import MultiCircuit
from VeraGridEngine.Devices.Injections.generator import Generator
from VeraGridEngine.IO.file_open import FileOpen
from VeraGridEngine.IO.file_save import FileSave
from VeraGridEngine.Utils.Symbolic.block import Block
from VeraGridEngine.Utils.Symbolic.symbolic import Expr, Var
from VeraGridEngine.basic_structures import Logger


def eliminate_pss_input(block: Block) -> int:
    """Replace the redundant stabilizer input state with rotor-speed deviation.

    :param block: Flattened generator model from the small-signal fixture.
    :returns: Number of eliminated input states.
    """
    omega: Var | None = None
    input_index: int | None = None
    index: int
    # The WECC IEEEST input filter has A3=A4=0, hence x_p2=omega-1.
    for index in range(len(block.state_vars)):
        if block.state_vars[index].name == 'omega':
            omega = block.state_vars[index]
        else:
            pass
        if block.state_vars[index].name == 'x_p2':
            input_index = index
        else:
            pass
    if omega is not None and input_index is not None:
        old_input: Var = block.state_vars.pop(input_index)
        block.state_eqs.pop(input_index)
        block.init_eqs.pop(old_input, None)
        # Remove the obsolete declaration while retaining the existing graph of
        # unrelated machine expressions. Rebuilding those roots changes CSE
        # sharing and more than doubles the generated AD source unnecessarily.
        mapping_name: str
        for mapping_name in tuple(block.var_mapping):
            if block.var_mapping[mapping_name].uid == old_input.uid:
                del block.var_mapping[mapping_name]
            else:
                pass
        substitutions: dict[Expr | str, Expr] = dict(((old_input, omega - 1),))
        equations: list[Expr]
        for equations in (block.state_eqs, block.algebraic_eqs):
            for index in range(len(equations)):
                if equations[index].contains_var(old_input):
                    equations[index] = equations[index].subs(substitutions)
                else:
                    pass
        return 1
    else:
        return 0


def save_time_domain_fixture(grid: MultiCircuit, destination: Path) -> None:
    """Export the explicit time-domain model without changing static data.

    :param grid: Freshly loaded or generated small-signal comparison grid.
    :param destination: Separate time-domain VeraGrid file to write.
    :returns: None.
    """
    changed: int = 0
    generator: Generator
    for generator in grid.generators:
        changed += eliminate_pss_input(generator.rms_model)
    # This is a dedicated WECC export; refusing an unexpected input avoids
    # silently publishing the old disabled-stabilizer fixture under a new name.
    if changed == 10:
        logger: Logger = FileSave(circuit=grid, file_name=str(destination)).save()
        if logger.has_errors():
            print(f'Failed to save {destination}: {logger}')
        else:
            print(f'Saved {destination}; eliminated {changed} IEEEST input states')
    else:
        print(f'Expected ten WECC IEEEST input states; found {changed}; export skipped')


def main() -> None:
    """Regenerate only the time-domain fixture from the committed SSA model.

    :returns: None.
    """
    data: Path = DATA
    grid: MultiCircuit = FileOpen(file_name=str(data / 'wecc_240.veragrid')).open()
    save_time_domain_fixture(grid, data / 'wecc_240_time_domain.veragrid')


if __name__ == '__main__':
    main()
else:
    pass
