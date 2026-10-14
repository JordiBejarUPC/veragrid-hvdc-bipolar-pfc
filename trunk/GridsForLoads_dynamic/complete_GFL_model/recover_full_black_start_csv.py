# This Source Code Form is subject to the terms of the Mozilla Public
# License, v. 2.0. If a copy of the MPL was not distributed with this
# file, You can obtain one at https://mozilla.org/MPL/2.0/.
# SPDX-License-Identifier: MPL-2.0

"""Recover the Case-4 comparison CSV without repeating its EMT simulation."""

from trunk.GridsForLoads_dynamic.complete_GFL_model.full_black_start import recover_saved_signal_csv


def main() -> int:
    """Rebuild the Case-4 CSV from the saved solver arrays.

    :return: Zero when recovery succeeds, otherwise one.
    """
    recovered: bool = recover_saved_signal_csv()
    if recovered:
        exit_code: int = 0
    else:
        exit_code = 1
    return exit_code


if __name__ == "__main__":
    raise SystemExit(main())
else:
    pass
