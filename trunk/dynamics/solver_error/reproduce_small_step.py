"""Run the permanent RMS motion and initialization-noise regressions with pytest."""

from tests.RMS.test_rms_chord_reuse import (
    test_small_step_decay,
    test_initial_noise_does_not_hide_later_motion,
    test_unchanged_initial_noise_skips_newton_on_repeated_runs,
)
from tests.RMS.test_rms_equilibrium_noise import test_kundur_equilibrium_requires_no_newton_corrections
