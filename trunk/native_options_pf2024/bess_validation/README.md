# BESS validation against IP-restricted exports

These modules compare VeraGrid with PowerFactory exports that contain an
IP-restricted grid-forming converter model. The exports may stay in `trunk/`,
but they must never serve as test oracles or fixtures, so these modules are
not tests. Their file names do not match the `test_*.py` pattern, so pytest
never collects them. Run one by naming it explicitly:

```
python -m pytest -c pytest.ini --rootdir . trunk/native_options_pf2024/bess_validation/validate_dgs_native_battery.py
```

| Module | Moved from | Exports read |
| --- | --- | --- |
| `validate_dgs_native_battery.py` | `src/tests/FileFormats/PowerFactory/test_dgs_native_battery.py` | `trunk/dynamics/dgs/native_elmbattery_pf2024_20261120`, `trunk/power_factory_validation/bess_vsc_support_20261113/native_complete` |
| `validate_dgs_elmvscmono_modes.py` | `src/tests/FileFormats/PowerFactory/test_dgs_elmvscmono_modes.py` | `trunk/dynamics/dgs/native_elmvscmono_pf2024_20261120` |
| `validate_dgs_bess_concrete_ports.py` | `src/tests/FileFormats/PowerFactory/test_dgs_bess_concrete_ports.py` | `trunk/native_options_pf2024`, `trunk/power_factory_validation/bess_vsc_support_20261113/native` |
| `validate_dgs_vsc_current_controller.py` | `src/tests/RMS/test_dgs_vsc_current_controller.py` | `trunk/power_factory_validation/bess_vsc_support_20261113/native_complete`, `trunk/dynamics/dgs/native_elmbattery_pf2024_20261120` |
| `compare_native_battery_uset.py` | `src/tests/RMS/compare_native_battery_uset.py` | `trunk/dynamics/dgs/native_elmbattery_pf2024_20261120`, `trunk/dynamics/dgs/native_elmvscmono_pf2024_20261120` |

The module bodies are unchanged; only the depth of the repository-root path changed.

## Coverage gap

Every ElmBattery export in the repository contains the restricted model, and
the only ElmVscmono exports without it are HVDC links. Until a generic BESS
export exists, `src/tests` does not cover these with PowerFactory data:

- ElmBattery import (impedance variants, service state, round trip);
- ElmVscmono mode exports;
- the native VSC current controller.
