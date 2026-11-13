"""Capture two-level modulation menu variants with complete native measurements."""
from export_vsc_toggle_measurements import run


if __name__ == '__main__':
    run(variants=[('baseline', None, None), ('variant_1', 'i_mod', 1), ('variant_2', 'i_mod', 2)],
        baseline_settings={'vsctype': 0}, prefix='vsc_two_level_mod')
