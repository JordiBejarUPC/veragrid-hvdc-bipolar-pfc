# This Source Code Form is subject to the terms of the Mozilla Public
# License, v. 2.0. If a copy of the MPL was not distributed with this
# file, You can obtain one at https://mozilla.org/MPL/2.0/.
# SPDX-License-Identifier: MPL-2.0
"""Construct the DFIG RMS network directly in Python and export it.

No DGS, native archive, JSON model or external fixture is read at runtime.
The explicit device and symbolic constructors below reproduce the DGS
parser result for DFIG_RMS_v5_Export.dgs, source SHA256
9be5999436e9ff92377ca31c8982256f9cadfc7f85723e4618b326452745816f.
Reference parser revision: 361b5f5e08. This is a fixed Python construction;
future parser changes do not silently change its equations or connections.

Missing ElmGenstat uk and Pcu use 0 percent and 0 kW for GSC and Stator.
These defaults match the tracked re-export; they are not a calibration.
Negative-sequence r2/x2 use zero (omit the passive response). Loads whose
RMS settings are absent retain the parser static-impedance fallback.
API-supplied parameter placeholders remain API-owned: None in those
declarations is resolved from the constructed devices, not replaced
with an arbitrary constant. Explicit initialization is preserved.
Symbol names are made unique Python identifiers for the DAE code editor;
the symbolic identities, equations and physical connections are retained.

The known RMS initialization difficulty is preserved: successful export
does not establish a converged dynamic trajectory.
"""

from __future__ import annotations

import argparse
import keyword
import re
from pathlib import Path

import VeraGridEngine.Devices as dev
import VeraGridEngine.enumerations as enums
from VeraGridEngine.Devices.multi_circuit import MultiCircuit
from VeraGridEngine.Devices.Dynamic.var_factory import Connection, VarFactory
from VeraGridEngine.IO.file_save import FileSavingOptions, save_veragrid_circuit
from VeraGridEngine.Utils.Symbolic.block import Block
from VeraGridEngine.Utils.Symbolic.symbolic import BinOp, UnOp, Func, Func2, Comparison, CmpOp, Expr, Var, Const
from VeraGridEngine.Utils.Symbolic.symbolic_io import collect_block_vars_by_non_mutable_uid
from VeraGridEngine.Utils.procedural_logic import procedural_logic_from_dict
from VeraGridEngine.basic_structures import Logger


def _normalize_editor_symbols(factory: VarFactory, blocks: dict[int, Block]) -> None:
    """Give connected signals unique Python identifiers without changing identities.

    :param factory: Shared symbolic namespace, including saved connection records.
    :param blocks: Constructed block hierarchy before attaching it to devices.
    :return: None.
    """
    # One name per effective UID keeps every physical alias aligned. Different
    # signals must not become duplicate dictionary keys in the DAE code editor.
    variables: dict[int, Var] = dict(factory.get_vars_dict())
    variables.update(factory.get_diff_var_dict())
    old_names: dict[int, str] = dict()
    names_by_uid: dict[int, str] = dict()
    used_names: set[str] = set()
    variable: Var
    for variable in variables.values():
        old_names[variable.non_mutable_uid] = variable.name
        candidate: str | None = names_by_uid.get(variable.uid, None)
        if candidate is None:
            base_name: str = re.sub(r"\W", "_", variable.name)
            if not base_name or base_name[0].isdigit() or keyword.iskeyword(base_name):
                base_name = "v_" + base_name
            else:
                pass
            candidate = base_name
            suffix: int = 0
            while candidate in used_names:
                suffix += 1
                candidate = f"{base_name}_v{variable.uid}_{suffix}"
            names_by_uid[variable.uid] = candidate
            used_names.add(candidate)
        else:
            pass
        variable.set_name(candidate)

    # Connection records remember names for later disconnection. Keep those
    # names valid too, while preserving all saved UIDs and graph endpoints.
    connections: list[Connection]
    connection: Connection
    for connections in factory.get_connections_dict().values():
        for connection in connections:
            target: Var | None = variables.get(connection.non_mutable_uid, None)
            if target is not None:
                connection.name = target.name
            else:
                pass

    # Procedural expressions may hold detached Var leaves or legacy name-only
    # targets. Reuse the Engine remap operation in the owning block's namespace.
    block: Block
    for block in blocks.values():
        if block.procedural_logic:
            _remap_editor_logic(block, variables, old_names)
        else:
            pass
        block.var_mapping = dict((variable.name, variable) for variable in block.var_mapping.values())
        block.vars_glob_name2uid = dict(
            (names_by_uid.get(uid, name), uid) for name, uid in block.vars_glob_name2uid.items())


def _remap_editor_logic(block: Block, variables: dict[int, Var], old_names: dict[int, str]) -> None:
    """Keep procedural targets and expression leaves aligned with renamed symbols.

    :param block: Owner of the procedural entries being renamed.
    :param variables: Canonical variables indexed by stable identity.
    :param old_names: Names before normalization, indexed by stable identity.
    :return: None.
    """
    mapping: dict[Expr | str, Expr] = dict((variable, variable) for variable in variables.values())
    local_variables: dict[int, Var] = collect_block_vars_by_non_mutable_uid(block)
    unique_names: dict[str, Var] = dict()
    ambiguous_names: set[str] = set()
    variable: Var
    for variable in local_variables.values():
        old_name: str = old_names.get(variable.non_mutable_uid, variable.name)
        previous: Var | None = unique_names.get(old_name, None)
        if previous is None:
            unique_names[old_name] = variable
        elif previous.uid != variable.uid:
            ambiguous_names.add(old_name)
        else:
            pass
    old_name: str
    for old_name, variable in unique_names.items():
        if old_name in ambiguous_names:
            # An ambiguous legacy name supplies no evidence for selecting a
            # different signal; identity-backed references still remap normally.
            pass
        else:
            mapping[old_name] = variable
    block.procedural_logic = list(entry.remap(mapping) for entry in block.procedural_logic)


def _build_variables(factory: VarFactory) -> None:
    """Create symbolic identities before reconstructing connected equations.

    :param factory: Circuit-wide owner of symbolic variables and constants.
    :return: None.
    """
    # Stable identities retain cross-device meter and controller connections.
    factory.add_var(name='Vm', reference=enums.VarPowerFlowReferenceType.Vm, non_mutable_uid=2119, uid=2119)
    factory.add_var(name='Va', reference=enums.VarPowerFlowReferenceType.Va, non_mutable_uid=2118, uid=2118)
    factory.add_var(name='P', reference=enums.VarPowerFlowReferenceType.P, non_mutable_uid=2121, uid=2121)
    factory.add_var(name='Q', reference=enums.VarPowerFlowReferenceType.Q, non_mutable_uid=2120, uid=2120)
    factory.add_var(name='Vm', reference=enums.VarPowerFlowReferenceType.Vm, non_mutable_uid=2149, uid=2149)
    factory.add_var(name='Va', reference=enums.VarPowerFlowReferenceType.Va, non_mutable_uid=2148, uid=2148)
    factory.add_var(name='P', reference=enums.VarPowerFlowReferenceType.P, non_mutable_uid=2151, uid=2151)
    factory.add_var(name='Q', reference=enums.VarPowerFlowReferenceType.Q, non_mutable_uid=2150, uid=2150)
    factory.add_var(name='Vmf', reference=enums.VarPowerFlowReferenceType.Vmf, non_mutable_uid=6928, uid=6928)
    factory.add_var(name='Vaf', reference=enums.VarPowerFlowReferenceType.Vaf, non_mutable_uid=6927, uid=6927)
    factory.add_var(name='Vmt', reference=enums.VarPowerFlowReferenceType.Vmt, non_mutable_uid=6926, uid=6926)
    factory.add_var(name='Vat', reference=enums.VarPowerFlowReferenceType.Vat, non_mutable_uid=6925, uid=6925)
    factory.add_var(name='Qf', reference=enums.VarPowerFlowReferenceType.Qf, non_mutable_uid=6922, uid=6922)
    factory.add_var(name='Qt', reference=enums.VarPowerFlowReferenceType.Qt, non_mutable_uid=6921, uid=6921)
    factory.add_var(name='Pf', reference=enums.VarPowerFlowReferenceType.Pf, non_mutable_uid=6924, uid=6924)
    factory.add_var(name='Pt', reference=enums.VarPowerFlowReferenceType.Pt, non_mutable_uid=6923, uid=6923)
    factory.add_var(name='g', reference=None, non_mutable_uid=6938, uid=6938)
    factory.add_var(name='b', reference=None, non_mutable_uid=6937, uid=6937)
    factory.add_var(name='bsh', reference=None, non_mutable_uid=6936, uid=6936)
    factory.add_var(name='gsh', reference=None, non_mutable_uid=6935, uid=6935)
    factory.add_var(name='u', reference=None, non_mutable_uid=6932, uid=6932)
    factory.add_var(name='vtap_f', reference=None, non_mutable_uid=6934, uid=6934)
    factory.add_var(name='vtap_t', reference=None, non_mutable_uid=6933, uid=6933)
    factory.add_var(name='Vm', reference=enums.VarPowerFlowReferenceType.Vmf, non_mutable_uid=175, uid=2119)
    factory.add_var(name='Va', reference=enums.VarPowerFlowReferenceType.Vaf, non_mutable_uid=174, uid=2118)
    factory.add_var(name='Vm', reference=enums.VarPowerFlowReferenceType.Vmt, non_mutable_uid=173, uid=2149)
    factory.add_var(name='Va', reference=enums.VarPowerFlowReferenceType.Vat, non_mutable_uid=172, uid=2148)
    factory.add_var(name='Pf', reference=enums.VarPowerFlowReferenceType.Pf, non_mutable_uid=171, uid=171)
    factory.add_var(name='Pt', reference=enums.VarPowerFlowReferenceType.Pt, non_mutable_uid=170, uid=170)
    factory.add_var(name='Qf', reference=enums.VarPowerFlowReferenceType.Qf, non_mutable_uid=169, uid=169)
    factory.add_var(name='Qt', reference=enums.VarPowerFlowReferenceType.Qt, non_mutable_uid=168, uid=168)
    factory.add_var(name='g', reference=None, non_mutable_uid=185, uid=185)
    factory.add_var(name='b', reference=None, non_mutable_uid=184, uid=184)
    factory.add_var(name='bsh', reference=None, non_mutable_uid=183, uid=183)
    factory.add_var(name='gsh', reference=None, non_mutable_uid=182, uid=182)
    factory.add_var(name='vtap_f', reference=None, non_mutable_uid=181, uid=181)
    factory.add_var(name='vtap_t', reference=None, non_mutable_uid=180, uid=180)
    factory.add_var(name='u', reference=None, non_mutable_uid=179, uid=179)
    factory.add_var(name='Pf', reference=None, non_mutable_uid=7044, uid=171)
    factory.add_var(name='Qf', reference=None, non_mutable_uid=7043, uid=169)
    factory.add_var(name='Pt', reference=None, non_mutable_uid=7042, uid=170)
    factory.add_var(name='Qt', reference=None, non_mutable_uid=7041, uid=168)
    factory.add_var(name='Pf', reference=None, non_mutable_uid=7050, uid=171)
    factory.add_var(name='Va', reference=None, non_mutable_uid=7053, uid=2118)
    factory.add_var(name='Vm', reference=None, non_mutable_uid=7056, uid=2119)
    factory.add_var(name='Qf', reference=None, non_mutable_uid=7049, uid=169)
    factory.add_var(name='Pf', reference=None, non_mutable_uid=4366, uid=171)
    factory.add_var(name='Va', reference=None, non_mutable_uid=4361, uid=2118)
    factory.add_var(name='Vm', reference=None, non_mutable_uid=4356, uid=2119)
    factory.add_var(name='Qf', reference=None, non_mutable_uid=4362, uid=169)
    factory.add_var(name='Vm', reference=enums.VarPowerFlowReferenceType.Vm, non_mutable_uid=2143, uid=2143)
    factory.add_var(name='Va', reference=enums.VarPowerFlowReferenceType.Va, non_mutable_uid=2142, uid=2142)
    factory.add_var(name='P', reference=enums.VarPowerFlowReferenceType.P, non_mutable_uid=2145, uid=2145)
    factory.add_var(name='Q', reference=enums.VarPowerFlowReferenceType.Q, non_mutable_uid=2144, uid=2144)
    factory.add_var(name='Vmf', reference=enums.VarPowerFlowReferenceType.Vmf, non_mutable_uid=6812, uid=6812)
    factory.add_var(name='Vaf', reference=enums.VarPowerFlowReferenceType.Vaf, non_mutable_uid=6811, uid=6811)
    factory.add_var(name='Vmt', reference=enums.VarPowerFlowReferenceType.Vmt, non_mutable_uid=6810, uid=6810)
    factory.add_var(name='Vat', reference=enums.VarPowerFlowReferenceType.Vat, non_mutable_uid=6809, uid=6809)
    factory.add_var(name='Qf', reference=enums.VarPowerFlowReferenceType.Qf, non_mutable_uid=6806, uid=6806)
    factory.add_var(name='Qt', reference=enums.VarPowerFlowReferenceType.Qt, non_mutable_uid=6805, uid=6805)
    factory.add_var(name='Pf', reference=enums.VarPowerFlowReferenceType.Pf, non_mutable_uid=6808, uid=6808)
    factory.add_var(name='Pt', reference=enums.VarPowerFlowReferenceType.Pt, non_mutable_uid=6807, uid=6807)
    factory.add_var(name='g', reference=None, non_mutable_uid=6822, uid=6822)
    factory.add_var(name='b', reference=None, non_mutable_uid=6821, uid=6821)
    factory.add_var(name='bsh', reference=None, non_mutable_uid=6820, uid=6820)
    factory.add_var(name='gsh', reference=None, non_mutable_uid=6819, uid=6819)
    factory.add_var(name='u', reference=None, non_mutable_uid=6816, uid=6816)
    factory.add_var(name='vtap_f', reference=None, non_mutable_uid=6818, uid=6818)
    factory.add_var(name='vtap_t', reference=None, non_mutable_uid=6817, uid=6817)
    factory.add_var(name='Vm', reference=enums.VarPowerFlowReferenceType.Vmf, non_mutable_uid=52, uid=2119)
    factory.add_var(name='Va', reference=enums.VarPowerFlowReferenceType.Vaf, non_mutable_uid=51, uid=2118)
    factory.add_var(name='Vm', reference=enums.VarPowerFlowReferenceType.Vmt, non_mutable_uid=50, uid=2143)
    factory.add_var(name='Va', reference=enums.VarPowerFlowReferenceType.Vat, non_mutable_uid=49, uid=2142)
    factory.add_var(name='Pf', reference=enums.VarPowerFlowReferenceType.Pf, non_mutable_uid=48, uid=48)
    factory.add_var(name='Pt', reference=enums.VarPowerFlowReferenceType.Pt, non_mutable_uid=47, uid=47)
    factory.add_var(name='Qf', reference=enums.VarPowerFlowReferenceType.Qf, non_mutable_uid=46, uid=46)
    factory.add_var(name='Qt', reference=enums.VarPowerFlowReferenceType.Qt, non_mutable_uid=45, uid=45)
    factory.add_var(name='g', reference=None, non_mutable_uid=62, uid=62)
    factory.add_var(name='b', reference=None, non_mutable_uid=61, uid=61)
    factory.add_var(name='bsh', reference=None, non_mutable_uid=60, uid=60)
    factory.add_var(name='gsh', reference=None, non_mutable_uid=59, uid=59)
    factory.add_var(name='vtap_f', reference=None, non_mutable_uid=58, uid=58)
    factory.add_var(name='vtap_t', reference=None, non_mutable_uid=57, uid=57)
    factory.add_var(name='u', reference=None, non_mutable_uid=56, uid=56)
    factory.add_var(name='Pf', reference=None, non_mutable_uid=7040, uid=48)
    factory.add_var(name='Qf', reference=None, non_mutable_uid=7039, uid=46)
    factory.add_var(name='Pt', reference=None, non_mutable_uid=7038, uid=47)
    factory.add_var(name='Qt', reference=None, non_mutable_uid=7037, uid=45)
    factory.add_var(name='Va', reference=None, non_mutable_uid=7052, uid=2118)
    factory.add_var(name='Vm', reference=None, non_mutable_uid=7055, uid=2119)
    factory.add_var(name='Pf', reference=None, non_mutable_uid=7046, uid=48)
    factory.add_var(name='Qf', reference=None, non_mutable_uid=7045, uid=46)
    factory.add_var(name='Va', reference=None, non_mutable_uid=4279, uid=2118)
    factory.add_var(name='Vm', reference=None, non_mutable_uid=4274, uid=2119)
    factory.add_var(name='Pf', reference=None, non_mutable_uid=4284, uid=48)
    factory.add_var(name='Qf', reference=None, non_mutable_uid=4280, uid=46)
    factory.add_var(name='Va', reference=None, non_mutable_uid=7051, uid=2118)
    factory.add_var(name='Vm', reference=None, non_mutable_uid=7054, uid=2119)
    factory.add_var(name='Va', reference=None, non_mutable_uid=4249, uid=2118)
    factory.add_var(name='Vm', reference=None, non_mutable_uid=4250, uid=2119)
    factory.add_var(name='Vm', reference=None, non_mutable_uid=7048, uid=2143)
    factory.add_var(name='Va', reference=None, non_mutable_uid=7047, uid=2142)
    factory.add_var(name='Vm', reference=None, non_mutable_uid=4230, uid=2143)
    factory.add_var(name='Va', reference=None, non_mutable_uid=4229, uid=2142)
    factory.add_var(name='Vm', reference=enums.VarPowerFlowReferenceType.Vm, non_mutable_uid=4221, uid=2149)
    factory.add_var(name='Va', reference=enums.VarPowerFlowReferenceType.Va, non_mutable_uid=4220, uid=2148)
    factory.add_var(name='Pg', reference=enums.VarPowerFlowReferenceType.P, non_mutable_uid=4219, uid=4219)
    factory.add_var(name='Qg', reference=enums.VarPowerFlowReferenceType.Q, non_mutable_uid=4218, uid=4218)
    factory.add_var(name='Pe', reference=None, non_mutable_uid=4217, uid=4217)
    factory.add_var(name='Qgen', reference=None, non_mutable_uid=4216, uid=4216)
    factory.add_var(name='Vt_r', reference=None, non_mutable_uid=4215, uid=4215)
    factory.add_var(name='Vt_i', reference=None, non_mutable_uid=4214, uid=4214)
    factory.add_var(name='It_r', reference=None, non_mutable_uid=4213, uid=4213)
    factory.add_var(name='It_i', reference=None, non_mutable_uid=4212, uid=4212)
    factory.add_var(name='ur_Out', reference=None, non_mutable_uid=4428, uid=4428)
    factory.add_var(name='ui_Out', reference=None, non_mutable_uid=4427, uid=4427)
    factory.add_var(name='xr_pos', reference=None, non_mutable_uid=4244, uid=4244)
    factory.add_var(name='xi_pos', reference=None, non_mutable_uid=4243, uid=4243)
    factory.add_var(name='sinwt', reference=None, non_mutable_uid=4430, uid=4430)
    factory.add_var(name='coswt', reference=None, non_mutable_uid=4429, uid=4429)
    factory.add_var(name='fmeas', reference=None, non_mutable_uid=6511, uid=6511)
    factory.add_var(name='Fmeas', reference=None, non_mutable_uid=6510, uid=6510)
    factory.add_var(name='deta_Cita', reference=None, non_mutable_uid=5526, uid=5526)
    factory.add_var(name='Uq', reference=None, non_mutable_uid=6509, uid=6509)
    factory.add_var(name='yo', reference=None, non_mutable_uid=6563, uid=6563)
    factory.add_var(name='Kp+Ki/s__x', reference=None, non_mutable_uid=6561, uid=6561)
    factory.add_var(name='1/s__x', reference=None, non_mutable_uid=6541, uid=6541)
    factory.add_var(name='1/(1+sT)__x', reference=None, non_mutable_uid=6547, uid=6547)
    factory.add_var(name='PLL_Uq__w_pu', reference=None, non_mutable_uid=6544, uid=6544)
    factory.add_var(name='yo', reference=None, non_mutable_uid=6542, uid=6542)
    factory.add_var(name='PLL_Uq__Kp', reference=None, non_mutable_uid=6536, uid=6536)
    factory.add_var(name='PLL_Uq__Ki', reference=None, non_mutable_uid=6534, uid=6534)
    factory.add_var(name='PLL_Uq__Freq', reference=None, non_mutable_uid=6532, uid=6532)
    factory.add_var(name='PLL_Uq__direction', reference=None, non_mutable_uid=6530, uid=6530)
    factory.add_var(name='PLL_Uq__T', reference=None, non_mutable_uid=6528, uid=6528)
    factory.add_var(name='yo', reference=None, non_mutable_uid=6605, uid=6605)
    factory.add_var(name='1/(1+sT)__T', reference=None, non_mutable_uid=6629, uid=6629)
    factory.add_var(name='yo', reference=None, non_mutable_uid=6593, uid=6593)
    factory.add_var(name='yo', reference=None, non_mutable_uid=6594, uid=6594)
    factory.add_var(name='C__C', reference=None, non_mutable_uid=6623, uid=6623)
    factory.add_var(name='yo', reference=None, non_mutable_uid=6565, uid=6565)
    factory.add_var(name='o3', reference=None, non_mutable_uid=6579, uid=6579)
    factory.add_var(name='o2', reference=None, non_mutable_uid=6580, uid=6580)
    factory.add_var(name='Kp+Ki/s__Kp', reference=None, non_mutable_uid=6607, uid=6607)
    factory.add_var(name='Kp+Ki/s__Ki', reference=None, non_mutable_uid=6606, uid=6606)
    factory.add_var(name='MODULO__n', reference=None, non_mutable_uid=6599, uid=6599)
    factory.add_var(name='yo', reference=None, non_mutable_uid=6566, uid=6566)
    factory.add_var(name='d', reference=None, non_mutable_uid=6564, uid=6564)
    factory.add_var(name='ab2dq1__direction', reference=None, non_mutable_uid=6567, uid=6567)
    factory.add_var(name='xr_pos', reference=None, non_mutable_uid=4346, uid=4346)
    factory.add_var(name='xi_pos', reference=None, non_mutable_uid=4345, uid=4345)
    factory.add_var(name='dpos', reference=None, non_mutable_uid=5528, uid=5528)
    factory.add_var(name='qpos', reference=None, non_mutable_uid=5527, uid=5527)
    factory.add_var(name='dneg', reference=None, non_mutable_uid=6410, uid=6410)
    factory.add_var(name='qneg', reference=None, non_mutable_uid=6409, uid=6409)
    factory.add_var(name='LPF__x', reference=None, non_mutable_uid=6428, uid=6428)
    factory.add_var(name='LPF__x', reference=None, non_mutable_uid=6427, uid=6427)
    factory.add_var(name='LPF__x', reference=None, non_mutable_uid=6426, uid=6426)
    factory.add_var(name='LPF__x', reference=None, non_mutable_uid=6425, uid=6425)
    factory.add_var(name='alphabeta2dqpn__direction', reference=None, non_mutable_uid=6424, uid=6424)
    factory.add_var(name='alphabeta2dqpn__T1', reference=None, non_mutable_uid=6422, uid=6422)
    factory.add_var(name='sinphi2', reference=None, non_mutable_uid=6420, uid=6420)
    factory.add_var(name='cosphi2', reference=None, non_mutable_uid=6419, uid=6419)
    factory.add_var(name='xr_neg', reference=None, non_mutable_uid=6418, uid=6418)
    factory.add_var(name='xi_neg', reference=None, non_mutable_uid=6417, uid=6417)
    factory.add_var(name='q', reference=None, non_mutable_uid=6429, uid=6429)
    factory.add_var(name='LPF__T', reference=None, non_mutable_uid=6496, uid=6496)
    factory.add_var(name='d', reference=None, non_mutable_uid=6430, uid=6430)
    factory.add_var(name='LPF__T', reference=None, non_mutable_uid=6483, uid=6483)
    factory.add_var(name='q', reference=None, non_mutable_uid=6443, uid=6443)
    factory.add_var(name='LPF__T', reference=None, non_mutable_uid=6470, uid=6470)
    factory.add_var(name='d', reference=None, non_mutable_uid=6444, uid=6444)
    factory.add_var(name='LPF__T', reference=None, non_mutable_uid=6457, uid=6457)
    factory.add_var(name='ab2dq0__direction', reference=None, non_mutable_uid=6445, uid=6445)
    factory.add_var(name='ab2dq0__direction', reference=None, non_mutable_uid=6431, uid=6431)
    factory.add_var(name='xr_pos', reference=None, non_mutable_uid=4264, uid=4264)
    factory.add_var(name='xi_pos', reference=None, non_mutable_uid=4263, uid=4263)
    factory.add_var(name='dpos', reference=None, non_mutable_uid=5755, uid=5755)
    factory.add_var(name='qpos', reference=None, non_mutable_uid=5754, uid=5754)
    factory.add_var(name='dneg', reference=None, non_mutable_uid=6310, uid=6310)
    factory.add_var(name='qneg', reference=None, non_mutable_uid=6309, uid=6309)
    factory.add_var(name='LPF__x', reference=None, non_mutable_uid=6328, uid=6328)
    factory.add_var(name='LPF__x', reference=None, non_mutable_uid=6327, uid=6327)
    factory.add_var(name='LPF__x', reference=None, non_mutable_uid=6326, uid=6326)
    factory.add_var(name='LPF__x', reference=None, non_mutable_uid=6325, uid=6325)
    factory.add_var(name='alphabeta2dqpn__direction', reference=None, non_mutable_uid=6324, uid=6324)
    factory.add_var(name='alphabeta2dqpn__T1', reference=None, non_mutable_uid=6322, uid=6322)
    factory.add_var(name='sinphi2', reference=None, non_mutable_uid=6320, uid=6320)
    factory.add_var(name='cosphi2', reference=None, non_mutable_uid=6319, uid=6319)
    factory.add_var(name='xr_neg', reference=None, non_mutable_uid=6318, uid=6318)
    factory.add_var(name='xi_neg', reference=None, non_mutable_uid=6317, uid=6317)
    factory.add_var(name='q', reference=None, non_mutable_uid=6329, uid=6329)
    factory.add_var(name='LPF__T', reference=None, non_mutable_uid=6396, uid=6396)
    factory.add_var(name='d', reference=None, non_mutable_uid=6330, uid=6330)
    factory.add_var(name='LPF__T', reference=None, non_mutable_uid=6383, uid=6383)
    factory.add_var(name='q', reference=None, non_mutable_uid=6343, uid=6343)
    factory.add_var(name='LPF__T', reference=None, non_mutable_uid=6370, uid=6370)
    factory.add_var(name='d', reference=None, non_mutable_uid=6344, uid=6344)
    factory.add_var(name='LPF__T', reference=None, non_mutable_uid=6357, uid=6357)
    factory.add_var(name='ab2dq0__direction', reference=None, non_mutable_uid=6345, uid=6345)
    factory.add_var(name='ab2dq0__direction', reference=None, non_mutable_uid=6331, uid=6331)
    factory.add_var(name='dpos', reference=None, non_mutable_uid=4480, uid=4480)
    factory.add_var(name='qpos', reference=None, non_mutable_uid=4479, uid=4479)
    factory.add_var(name='dneg', reference=None, non_mutable_uid=6210, uid=6210)
    factory.add_var(name='qneg', reference=None, non_mutable_uid=6209, uid=6209)
    factory.add_var(name='LPF__x', reference=None, non_mutable_uid=6228, uid=6228)
    factory.add_var(name='LPF__x', reference=None, non_mutable_uid=6227, uid=6227)
    factory.add_var(name='LPF__x', reference=None, non_mutable_uid=6226, uid=6226)
    factory.add_var(name='LPF__x', reference=None, non_mutable_uid=6225, uid=6225)
    factory.add_var(name='alphabeta2dqpn__direction', reference=None, non_mutable_uid=6224, uid=6224)
    factory.add_var(name='alphabeta2dqpn__T1', reference=None, non_mutable_uid=6222, uid=6222)
    factory.add_var(name='sinphi2', reference=None, non_mutable_uid=6220, uid=6220)
    factory.add_var(name='cosphi2', reference=None, non_mutable_uid=6219, uid=6219)
    factory.add_var(name='xr_neg', reference=None, non_mutable_uid=6218, uid=6218)
    factory.add_var(name='xi_neg', reference=None, non_mutable_uid=6217, uid=6217)
    factory.add_var(name='q', reference=None, non_mutable_uid=6229, uid=6229)
    factory.add_var(name='LPF__T', reference=None, non_mutable_uid=6296, uid=6296)
    factory.add_var(name='d', reference=None, non_mutable_uid=6230, uid=6230)
    factory.add_var(name='LPF__T', reference=None, non_mutable_uid=6283, uid=6283)
    factory.add_var(name='q', reference=None, non_mutable_uid=6243, uid=6243)
    factory.add_var(name='LPF__T', reference=None, non_mutable_uid=6270, uid=6270)
    factory.add_var(name='d', reference=None, non_mutable_uid=6244, uid=6244)
    factory.add_var(name='LPF__T', reference=None, non_mutable_uid=6257, uid=6257)
    factory.add_var(name='ab2dq0__direction', reference=None, non_mutable_uid=6245, uid=6245)
    factory.add_var(name='ab2dq0__direction', reference=None, non_mutable_uid=6231, uid=6231)
    factory.add_var(name='xr_pos', reference=None, non_mutable_uid=4224, uid=4224)
    factory.add_var(name='xi_pos', reference=None, non_mutable_uid=4223, uid=4223)
    factory.add_var(name='dpos', reference=None, non_mutable_uid=6098, uid=6098)
    factory.add_var(name='qpos', reference=None, non_mutable_uid=6097, uid=6097)
    factory.add_var(name='dneg', reference=None, non_mutable_uid=6096, uid=6096)
    factory.add_var(name='qneg', reference=None, non_mutable_uid=6095, uid=6095)
    factory.add_var(name='LPF__x', reference=None, non_mutable_uid=6126, uid=6126)
    factory.add_var(name='LPF__x', reference=None, non_mutable_uid=6125, uid=6125)
    factory.add_var(name='LPF__x', reference=None, non_mutable_uid=6124, uid=6124)
    factory.add_var(name='LPF__x', reference=None, non_mutable_uid=6123, uid=6123)
    factory.add_var(name='alphabeta2dqpn__direction', reference=None, non_mutable_uid=6116, uid=6116)
    factory.add_var(name='alphabeta2dqpn__T1', reference=None, non_mutable_uid=6114, uid=6114)
    factory.add_var(name='sinphi2', reference=None, non_mutable_uid=6112, uid=6112)
    factory.add_var(name='cosphi2', reference=None, non_mutable_uid=6110, uid=6110)
    factory.add_var(name='xr_neg', reference=None, non_mutable_uid=6108, uid=6108)
    factory.add_var(name='xi_neg', reference=None, non_mutable_uid=6106, uid=6106)
    factory.add_var(name='q', reference=None, non_mutable_uid=6127, uid=6127)
    factory.add_var(name='LPF__T', reference=None, non_mutable_uid=6196, uid=6196)
    factory.add_var(name='d', reference=None, non_mutable_uid=6128, uid=6128)
    factory.add_var(name='LPF__T', reference=None, non_mutable_uid=6183, uid=6183)
    factory.add_var(name='q', reference=None, non_mutable_uid=6141, uid=6141)
    factory.add_var(name='LPF__T', reference=None, non_mutable_uid=6170, uid=6170)
    factory.add_var(name='d', reference=None, non_mutable_uid=6142, uid=6142)
    factory.add_var(name='LPF__T', reference=None, non_mutable_uid=6155, uid=6155)
    factory.add_var(name='ab2dq0__direction', reference=None, non_mutable_uid=6143, uid=6143)
    factory.add_var(name='ab2dq0__direction', reference=None, non_mutable_uid=6129, uid=6129)
    factory.add_var(name='Ird_ref_out', reference=None, non_mutable_uid=4958, uid=4958)
    factory.add_var(name='Irq_ref_out', reference=None, non_mutable_uid=4957, uid=4957)
    factory.add_var(name='Es_dg0', reference=None, non_mutable_uid=5753, uid=5753)
    factory.add_var(name='Es_qg0', reference=None, non_mutable_uid=5752, uid=5752)
    factory.add_var(name='Ir_dg0', reference=None, non_mutable_uid=5751, uid=5751)
    factory.add_var(name='Ir_qg0', reference=None, non_mutable_uid=5750, uid=5750)
    factory.add_var(name='Pr0', reference=None, non_mutable_uid=5396, uid=5396)
    factory.add_var(name='Kp+Ki/s__x', reference=None, non_mutable_uid=5833, uid=5833)
    factory.add_var(name='Kp+Ki/s__x', reference=None, non_mutable_uid=5831, uid=5831)
    factory.add_var(name='1/s__x', reference=None, non_mutable_uid=5829, uid=5829)
    factory.add_var(name='1/s__x', reference=None, non_mutable_uid=5827, uid=5827)
    factory.add_var(name='Rotor State and Internal Voltage__Kp_rotor_side_cur_reg', reference=None, non_mutable_uid=5822, uid=5822)
    factory.add_var(name='Rotor State and Internal Voltage__Ki_rotor_side_cur_reg', reference=None, non_mutable_uid=5820, uid=5820)
    factory.add_var(name='Rotor State and Internal Voltage__Xm_pu', reference=None, non_mutable_uid=5818, uid=5818)
    factory.add_var(name='Rotor State and Internal Voltage__Xr_pu', reference=None, non_mutable_uid=5816, uid=5816)
    factory.add_var(name='Rotor State and Internal Voltage__wb', reference=None, non_mutable_uid=5814, uid=5814)
    factory.add_var(name='Rotor State and Internal Voltage__Rr_pu', reference=None, non_mutable_uid=5812, uid=5812)
    factory.add_var(name='Rotor State and Internal Voltage__SB', reference=None, non_mutable_uid=5810, uid=5810)
    factory.add_var(name='Rotor State and Internal Voltage__slip_def', reference=None, non_mutable_uid=5808, uid=5808)
    factory.add_var(name='Rotor State and Internal Voltage__d', reference=None, non_mutable_uid=5806, uid=5806)
    factory.add_var(name='Rotor State and Internal Voltage__q', reference=None, non_mutable_uid=5804, uid=5804)
    factory.add_var(name='yo', reference=None, non_mutable_uid=5974, uid=5974)
    factory.add_var(name='Ir_qs', reference=None, non_mutable_uid=5853, uid=5853)
    factory.add_var(name='yo', reference=None, non_mutable_uid=5948, uid=5948)
    factory.add_var(name='yo', reference=None, non_mutable_uid=6002, uid=6002)
    factory.add_var(name='yo', reference=None, non_mutable_uid=5992, uid=5992)
    factory.add_var(name='yo', reference=None, non_mutable_uid=5983, uid=5983)
    factory.add_var(name='yo', reference=None, non_mutable_uid=5836, uid=5836)
    factory.add_var(name='yo', reference=None, non_mutable_uid=5869, uid=5869)
    factory.add_var(name='yo', reference=None, non_mutable_uid=5852, uid=5852)
    factory.add_var(name='yo', reference=None, non_mutable_uid=5961, uid=5961)
    factory.add_var(name='yo', reference=None, non_mutable_uid=5963, uid=5963)
    factory.add_var(name='yo', reference=None, non_mutable_uid=6020, uid=6020)
    factory.add_var(name='yo', reference=None, non_mutable_uid=5962, uid=5962)
    factory.add_var(name='yo', reference=None, non_mutable_uid=6012, uid=6012)
    factory.add_var(name='yo', reference=None, non_mutable_uid=6052, uid=6052)
    factory.add_var(name='C__C', reference=None, non_mutable_uid=6078, uid=6078)
    factory.add_var(name='yo', reference=None, non_mutable_uid=6051, uid=6051)
    factory.add_var(name='C__C', reference=None, non_mutable_uid=6076, uid=6076)
    factory.add_var(name='yo', reference=None, non_mutable_uid=6046, uid=6046)
    factory.add_var(name='C__C', reference=None, non_mutable_uid=6074, uid=6074)
    factory.add_var(name='yo', reference=None, non_mutable_uid=6047, uid=6047)
    factory.add_var(name='C__C', reference=None, non_mutable_uid=6072, uid=6072)
    factory.add_var(name='yo', reference=None, non_mutable_uid=6041, uid=6041)
    factory.add_var(name='C__C', reference=None, non_mutable_uid=6070, uid=6070)
    factory.add_var(name='yo', reference=None, non_mutable_uid=6042, uid=6042)
    factory.add_var(name='C__C', reference=None, non_mutable_uid=6068, uid=6068)
    factory.add_var(name='yo', reference=None, non_mutable_uid=5944, uid=5944)
    factory.add_var(name='C__C', reference=None, non_mutable_uid=6066, uid=6066)
    factory.add_var(name='yo', reference=None, non_mutable_uid=5943, uid=5943)
    factory.add_var(name='C__C', reference=None, non_mutable_uid=6064, uid=6064)
    factory.add_var(name='yo', reference=None, non_mutable_uid=6061, uid=6061)
    factory.add_var(name='C__C', reference=None, non_mutable_uid=6062, uid=6062)
    factory.add_var(name='yo', reference=None, non_mutable_uid=6058, uid=6058)
    factory.add_var(name='C__C', reference=None, non_mutable_uid=6059, uid=6059)
    factory.add_var(name='yo', reference=None, non_mutable_uid=5960, uid=5960)
    factory.add_var(name='C__C', reference=None, non_mutable_uid=6056, uid=6056)
    factory.add_var(name='re4', reference=None, non_mutable_uid=5949, uid=5949)
    factory.add_var(name='re6', reference=None, non_mutable_uid=6003, uid=6003)
    factory.add_var(name='re7', reference=None, non_mutable_uid=5993, uid=5993)
    factory.add_var(name='yo', reference=None, non_mutable_uid=5895, uid=5895)
    factory.add_var(name='Ir_ds', reference=None, non_mutable_uid=5854, uid=5854)
    factory.add_var(name='Multiply K__K', reference=None, non_mutable_uid=6038, uid=6038)
    factory.add_var(name='yo', reference=None, non_mutable_uid=5884, uid=5884)
    factory.add_var(name='Multiply K__K', reference=None, non_mutable_uid=6035, uid=6035)
    factory.add_var(name='re', reference=None, non_mutable_uid=5973, uid=5973)
    factory.add_var(name='Multiply K__K', reference=None, non_mutable_uid=6032, uid=6032)
    factory.add_var(name='yo', reference=None, non_mutable_uid=6028, uid=6028)
    factory.add_var(name='im', reference=None, non_mutable_uid=5972, uid=5972)
    factory.add_var(name='Multiply K__K', reference=None, non_mutable_uid=6029, uid=6029)
    factory.add_var(name='yi2', reference=None, non_mutable_uid=5933, uid=5933)
    factory.add_var(name='Kp+Ki/s__Kp', reference=None, non_mutable_uid=6022, uid=6022)
    factory.add_var(name='Kp+Ki/s__Ki', reference=None, non_mutable_uid=6021, uid=6021)
    factory.add_var(name='yi3', reference=None, non_mutable_uid=5924, uid=5924)
    factory.add_var(name='Kp+Ki/s__Kp', reference=None, non_mutable_uid=6014, uid=6014)
    factory.add_var(name='Kp+Ki/s__Ki', reference=None, non_mutable_uid=6013, uid=6013)
    factory.add_var(name='re', reference=None, non_mutable_uid=5915, uid=5915)
    factory.add_var(name='im', reference=None, non_mutable_uid=5905, uid=5905)
    factory.add_var(name='x_ds', reference=None, non_mutable_uid=5835, uid=5835)
    factory.add_var(name='x_qs', reference=None, non_mutable_uid=5834, uid=5834)
    factory.add_var(name='re', reference=None, non_mutable_uid=5914, uid=5914)
    factory.add_var(name='im', reference=None, non_mutable_uid=5904, uid=5904)
    factory.add_var(name='re', reference=None, non_mutable_uid=5894, uid=5894)
    factory.add_var(name='im', reference=None, non_mutable_uid=5883, uid=5883)
    factory.add_var(name='im10', reference=None, non_mutable_uid=5942, uid=5942)
    factory.add_var(name='Ur_ds', reference=None, non_mutable_uid=5893, uid=5893)
    factory.add_var(name='Ur_qs', reference=None, non_mutable_uid=5882, uid=5882)
    factory.add_var(name='re', reference=None, non_mutable_uid=5951, uid=5951)
    factory.add_var(name='im', reference=None, non_mutable_uid=5950, uid=5950)
    factory.add_var(name='x_ds', reference=None, non_mutable_uid=5868, uid=5868)
    factory.add_var(name='x_qs', reference=None, non_mutable_uid=5867, uid=5867)
    factory.add_var(name='Igcd_ref_out', reference=None, non_mutable_uid=4794, uid=4794)
    factory.add_var(name='Igcq_ref_out', reference=None, non_mutable_uid=4793, uid=4793)
    factory.add_var(name='El_dg0', reference=None, non_mutable_uid=4432, uid=4432)
    factory.add_var(name='El_qg0', reference=None, non_mutable_uid=4431, uid=4431)
    factory.add_var(name='Pl0', reference=None, non_mutable_uid=5395, uid=5395)
    factory.add_var(name='Kp+Ki/s__x', reference=None, non_mutable_uid=5581, uid=5581)
    factory.add_var(name='Kp+Ki/s__x', reference=None, non_mutable_uid=5579, uid=5579)
    factory.add_var(name='1/(1+sT)__x', reference=None, non_mutable_uid=5577, uid=5577)
    factory.add_var(name='1/(1+sT)__x', reference=None, non_mutable_uid=5575, uid=5575)
    factory.add_var(name='GSC Inner-loop and Internal Voltage__Kp_grid_side_cur_reg', reference=None, non_mutable_uid=5571, uid=5571)
    factory.add_var(name='GSC Inner-loop and Internal Voltage__Ki_grid_side_cur_reg', reference=None, non_mutable_uid=5569, uid=5569)
    factory.add_var(name='GSC Inner-loop and Internal Voltage__Xl_pu_div_wb_div_Rl_pu', reference=None, non_mutable_uid=5567, uid=5567)
    factory.add_var(name='GSC Inner-loop and Internal Voltage__Xl_pu', reference=None, non_mutable_uid=5565, uid=5565)
    factory.add_var(name='GSC Inner-loop and Internal Voltage__Rl_pu', reference=None, non_mutable_uid=5563, uid=5563)
    factory.add_var(name='GSC Inner-loop and Internal Voltage__SB', reference=None, non_mutable_uid=5561, uid=5561)
    factory.add_var(name='GSC Inner-loop and Internal Voltage__Ed_test', reference=None, non_mutable_uid=5559, uid=5559)
    factory.add_var(name='GSC Inner-loop and Internal Voltage__Eq_test', reference=None, non_mutable_uid=5557, uid=5557)
    factory.add_var(name='GSC Inner-loop and Internal Voltage__Il_ref_d_test', reference=None, non_mutable_uid=5555, uid=5555)
    factory.add_var(name='GSC Inner-loop and Internal Voltage__Il_ref_q_test', reference=None, non_mutable_uid=5553, uid=5553)
    factory.add_var(name='yo', reference=None, non_mutable_uid=5659, uid=5659)
    factory.add_var(name='x_qs', reference=None, non_mutable_uid=5591, uid=5591)
    factory.add_var(name='yo', reference=None, non_mutable_uid=5593, uid=5593)
    factory.add_var(name='yo', reference=None, non_mutable_uid=5646, uid=5646)
    factory.add_var(name='yo', reference=None, non_mutable_uid=5588, uid=5588)
    factory.add_var(name='re', reference=None, non_mutable_uid=5644, uid=5644)
    factory.add_var(name='1/(1+sT)__T', reference=None, non_mutable_uid=5731, uid=5731)
    factory.add_var(name='yo', reference=None, non_mutable_uid=5583, uid=5583)
    factory.add_var(name='im', reference=None, non_mutable_uid=5643, uid=5643)
    factory.add_var(name='1/(1+sT)__T', reference=None, non_mutable_uid=5715, uid=5715)
    factory.add_var(name='yo', reference=None, non_mutable_uid=5712, uid=5712)
    factory.add_var(name='C__C', reference=None, non_mutable_uid=5713, uid=5713)
    factory.add_var(name='yo', reference=None, non_mutable_uid=5709, uid=5709)
    factory.add_var(name='C__C', reference=None, non_mutable_uid=5710, uid=5710)
    factory.add_var(name='yo', reference=None, non_mutable_uid=5706, uid=5706)
    factory.add_var(name='C__C', reference=None, non_mutable_uid=5707, uid=5707)
    factory.add_var(name='yo', reference=None, non_mutable_uid=5703, uid=5703)
    factory.add_var(name='C__C', reference=None, non_mutable_uid=5704, uid=5704)
    factory.add_var(name='yo', reference=None, non_mutable_uid=5645, uid=5645)
    factory.add_var(name='C1/C2__C1', reference=None, non_mutable_uid=5690, uid=5690)
    factory.add_var(name='C1/C2__C2', reference=None, non_mutable_uid=5689, uid=5689)
    factory.add_var(name='re', reference=None, non_mutable_uid=5658, uid=5658)
    factory.add_var(name='Multiply K__K', reference=None, non_mutable_uid=5686, uid=5686)
    factory.add_var(name='yo', reference=None, non_mutable_uid=5682, uid=5682)
    factory.add_var(name='im', reference=None, non_mutable_uid=5657, uid=5657)
    factory.add_var(name='Multiply K__K', reference=None, non_mutable_uid=5683, uid=5683)
    factory.add_var(name='yo', reference=None, non_mutable_uid=5648, uid=5648)
    factory.add_var(name='yi', reference=None, non_mutable_uid=5634, uid=5634)
    factory.add_var(name='Kp+Ki/s__Kp', reference=None, non_mutable_uid=5676, uid=5676)
    factory.add_var(name='Kp+Ki/s__Ki', reference=None, non_mutable_uid=5675, uid=5675)
    factory.add_var(name='yo', reference=None, non_mutable_uid=5647, uid=5647)
    factory.add_var(name='yi1', reference=None, non_mutable_uid=5625, uid=5625)
    factory.add_var(name='Kp+Ki/s__Kp', reference=None, non_mutable_uid=5669, uid=5669)
    factory.add_var(name='Kp+Ki/s__Ki', reference=None, non_mutable_uid=5668, uid=5668)
    factory.add_var(name='x_ds', reference=None, non_mutable_uid=5592, uid=5592)
    factory.add_var(name='yo', reference=None, non_mutable_uid=5587, uid=5587)
    factory.add_var(name='yo', reference=None, non_mutable_uid=5582, uid=5582)
    factory.add_var(name='lastvalue__proc_lastvalue_0', reference=None, non_mutable_uid=5589, uid=5589)
    factory.add_var(name='lastvalue__proc_lastvalue_0', reference=None, non_mutable_uid=5584, uid=5584)
    factory.add_var(name='Vdc_Calc__Vdc_min_lim', reference=None, non_mutable_uid=5394, uid=5394)
    factory.add_var(name='Vdc0', reference=None, non_mutable_uid=4688, uid=4688)
    factory.add_var(name='1/s__x', reference=None, non_mutable_uid=5414, uid=5414)
    factory.add_var(name='Vdc_Calc__Cdc_F', reference=None, non_mutable_uid=5407, uid=5407)
    factory.add_var(name='Vdc_Calc__Number', reference=None, non_mutable_uid=5405, uid=5405)
    factory.add_var(name='yo', reference=None, non_mutable_uid=5440, uid=5440)
    factory.add_var(name='yo', reference=None, non_mutable_uid=5443, uid=5443)
    factory.add_var(name='Multiply 1/K__K', reference=None, non_mutable_uid=5491, uid=5491)
    factory.add_var(name='Multiply 1/K__proc_selfix_const_0', reference=None, non_mutable_uid=5507, uid=5507)
    factory.add_var(name='Multiply 1/K__proc_selfix_1', reference=None, non_mutable_uid=5499, uid=5499)
    factory.add_var(name='yi', reference=None, non_mutable_uid=5436, uid=5436)
    factory.add_var(name='Multiply 1/K__K', reference=None, non_mutable_uid=5444, uid=5444)
    factory.add_var(name='Multiply 1/K__proc_selfix_const_0', reference=None, non_mutable_uid=5464, uid=5464)
    factory.add_var(name='Multiply 1/K__proc_selfix_1', reference=None, non_mutable_uid=5454, uid=5454)
    factory.add_var(name='yo', reference=None, non_mutable_uid=5425, uid=5425)
    factory.add_var(name='o3', reference=None, non_mutable_uid=5415, uid=5415)
    factory.add_var(name='Limit lower [p;__y_min', reference=None, non_mutable_uid=5424, uid=5424)
    factory.add_var(name='Ird_ref', reference=None, non_mutable_uid=4963, uid=4963)
    factory.add_var(name='mag', reference=None, non_mutable_uid=5345, uid=5345)
    factory.add_var(name='P to Ird_ref__Pele_ref', reference=None, non_mutable_uid=5343, uid=5343)
    factory.add_var(name='P to Ird_ref__slip', reference=None, non_mutable_uid=5341, uid=5341)
    factory.add_var(name='P to Ird_ref__Xs_pu', reference=None, non_mutable_uid=5339, uid=5339)
    factory.add_var(name='P to Ird_ref__Xm_pu', reference=None, non_mutable_uid=5337, uid=5337)
    factory.add_var(name='yo', reference=None, non_mutable_uid=5350, uid=5350)
    factory.add_var(name='yo', reference=None, non_mutable_uid=5349, uid=5349)
    factory.add_var(name='C__C', reference=None, non_mutable_uid=5390, uid=5390)
    factory.add_var(name='yo', reference=None, non_mutable_uid=5384, uid=5384)
    factory.add_var(name='C__C', reference=None, non_mutable_uid=5388, uid=5388)
    factory.add_var(name='yi', reference=None, non_mutable_uid=5365, uid=5365)
    factory.add_var(name='yo', reference=None, non_mutable_uid=5364, uid=5364)
    factory.add_var(name='o6', reference=None, non_mutable_uid=5348, uid=5348)
    factory.add_var(name='Multiply K1/K2__K1', reference=None, non_mutable_uid=5367, uid=5367)
    factory.add_var(name='Multiply K1/K2__K2', reference=None, non_mutable_uid=5366, uid=5366)
    factory.add_var(name='Iqref', reference=None, non_mutable_uid=4962, uid=4962)
    factory.add_var(name='FRT', reference=None, non_mutable_uid=4961, uid=4961)
    factory.add_var(name='LV Volt Regulator__ULV_ref', reference=None, non_mutable_uid=5179, uid=5179)
    factory.add_var(name='LV Volt Regulator__KVpos', reference=None, non_mutable_uid=5177, uid=5177)
    factory.add_var(name='LV Volt Regulator__Xs_pu', reference=None, non_mutable_uid=5175, uid=5175)
    factory.add_var(name='LV Volt Regulator__Xm_pu', reference=None, non_mutable_uid=5173, uid=5173)
    factory.add_var(name='LV Volt Regulator__FRT_On', reference=None, non_mutable_uid=5171, uid=5171)
    factory.add_var(name='LV Volt Regulator__FRT_Off', reference=None, non_mutable_uid=5169, uid=5169)
    factory.add_var(name='LV Volt Regulator__FRT_Time', reference=None, non_mutable_uid=5167, uid=5167)
    factory.add_var(name='yo', reference=None, non_mutable_uid=5180, uid=5180)
    factory.add_var(name='mag', reference=None, non_mutable_uid=5191, uid=5191)
    factory.add_var(name='Multiply 1/K__K', reference=None, non_mutable_uid=5281, uid=5281)
    factory.add_var(name='Multiply 1/K__proc_selfix_const_0', reference=None, non_mutable_uid=5301, uid=5301)
    factory.add_var(name='Multiply 1/K__proc_selfix_1', reference=None, non_mutable_uid=5291, uid=5291)
    factory.add_var(name='yo', reference=None, non_mutable_uid=5192, uid=5192)
    factory.add_var(name='C__C', reference=None, non_mutable_uid=5279, uid=5279)
    factory.add_var(name='FRT__x', reference=None, non_mutable_uid=5233, uid=5233)
    factory.add_var(name='FRT__V3', reference=None, non_mutable_uid=5238, uid=5238)
    factory.add_var(name='FRT__reset_timer', reference=None, non_mutable_uid=5246, uid=5246)
    factory.add_var(name='FRT__FRT_On', reference=None, non_mutable_uid=5227, uid=5227)
    factory.add_var(name='FRT__FRT_Off', reference=None, non_mutable_uid=5226, uid=5226)
    factory.add_var(name='FRT__FRT_Time', reference=None, non_mutable_uid=5225, uid=5225)
    factory.add_var(name='FRT__proc_select_0', reference=None, non_mutable_uid=5258, uid=5258)
    factory.add_var(name='FRT__proc_flipflop_1', reference=None, non_mutable_uid=5243, uid=5243)
    factory.add_var(name='yo', reference=None, non_mutable_uid=5206, uid=5206)
    factory.add_var(name='yi', reference=None, non_mutable_uid=5190, uid=5190)
    factory.add_var(name='Multiply K__K', reference=None, non_mutable_uid=5222, uid=5222)
    factory.add_var(name='yo', reference=None, non_mutable_uid=5181, uid=5181)
    factory.add_var(name='Multiply K1/K2__K1', reference=None, non_mutable_uid=5208, uid=5208)
    factory.add_var(name='Multiply K1/K2__K2', reference=None, non_mutable_uid=5207, uid=5207)
    factory.add_var(name='Rotor current limiter__Imax_rotor_conv', reference=None, non_mutable_uid=4960, uid=4960)
    factory.add_var(name='Rotor current limiter__Ird_ramp', reference=None, non_mutable_uid=4959, uid=4959)
    factory.add_var(name='Rotor current limiter__Imax_rotor_conv1', reference=None, non_mutable_uid=4990, uid=4990)
    factory.add_var(name='Rotor current limiter__Op_state', reference=None, non_mutable_uid=4988, uid=4988)
    factory.add_var(name='yo', reference=None, non_mutable_uid=5124, uid=5124)
    factory.add_var(name='yo', reference=None, non_mutable_uid=5086, uid=5086)
    factory.add_var(name='yo', reference=None, non_mutable_uid=5136, uid=5136)
    factory.add_var(name='yo', reference=None, non_mutable_uid=5082, uid=5082)
    factory.add_var(name='yo', reference=None, non_mutable_uid=5003, uid=5003)
    factory.add_var(name='C__C', reference=None, non_mutable_uid=5152, uid=5152)
    factory.add_var(name='yo', reference=None, non_mutable_uid=5030, uid=5030)
    factory.add_var(name='C__C', reference=None, non_mutable_uid=5150, uid=5150)
    factory.add_var(name='yo', reference=None, non_mutable_uid=5011, uid=5011)
    factory.add_var(name='C__C', reference=None, non_mutable_uid=5148, uid=5148)
    factory.add_var(name='yo', reference=None, non_mutable_uid=5014, uid=5014)
    factory.add_var(name='yo', reference=None, non_mutable_uid=5048, uid=5048)
    factory.add_var(name='yo', reference=None, non_mutable_uid=5007, uid=5007)
    factory.add_var(name='Limit [p]__y_lim', reference=None, non_mutable_uid=5111, uid=5111)
    factory.add_var(name='yo', reference=None, non_mutable_uid=4999, uid=4999)
    factory.add_var(name='Limit [p]__y_lim', reference=None, non_mutable_uid=5097, uid=5097)
    factory.add_var(name='yo', reference=None, non_mutable_uid=5032, uid=5032)
    factory.add_var(name='yi8', reference=None, non_mutable_uid=5031, uid=5031)
    factory.add_var(name='Rate limiter ;p}__grd_up', reference=None, non_mutable_uid=5090, uid=5090)
    factory.add_var(name='Rate limiter ;p}__proc_gradlim_const_0', reference=None, non_mutable_uid=5094, uid=5094)
    factory.add_var(name='yi5', reference=None, non_mutable_uid=5064, uid=5064)
    factory.add_var(name='yi2', reference=None, non_mutable_uid=5073, uid=5073)
    factory.add_var(name='yo', reference=None, non_mutable_uid=4998, uid=4998)
    factory.add_var(name='yo', reference=None, non_mutable_uid=5002, uid=5002)
    factory.add_var(name='yo', reference=None, non_mutable_uid=5006, uid=5006)
    factory.add_var(name='yo', reference=None, non_mutable_uid=5010, uid=5010)
    factory.add_var(name='Igcd_ref', reference=None, non_mutable_uid=4687, uid=4687)
    factory.add_var(name='Igcq_ref', reference=None, non_mutable_uid=4478, uid=4478)
    factory.add_var(name='FRT', reference=None, non_mutable_uid=4477, uid=4477)
    factory.add_var(name='Current limiter pos__Imax_grid_conv', reference=None, non_mutable_uid=4796, uid=4796)
    factory.add_var(name='Current limiter pos__Imax_grid_conv_FRT', reference=None, non_mutable_uid=4795, uid=4795)
    factory.add_var(name='Current limiter pos__Imax_grid_conv1', reference=None, non_mutable_uid=4818, uid=4818)
    factory.add_var(name='yo', reference=None, non_mutable_uid=4925, uid=4925)
    factory.add_var(name='yo', reference=None, non_mutable_uid=4894, uid=4894)
    factory.add_var(name='yo', reference=None, non_mutable_uid=4937, uid=4937)
    factory.add_var(name='yo', reference=None, non_mutable_uid=4890, uid=4890)
    factory.add_var(name='yo', reference=None, non_mutable_uid=4829, uid=4829)
    factory.add_var(name='C__C', reference=None, non_mutable_uid=4951, uid=4951)
    factory.add_var(name='yo', reference=None, non_mutable_uid=4837, uid=4837)
    factory.add_var(name='C__C', reference=None, non_mutable_uid=4949, uid=4949)
    factory.add_var(name='yo', reference=None, non_mutable_uid=4840, uid=4840)
    factory.add_var(name='yo', reference=None, non_mutable_uid=4856, uid=4856)
    factory.add_var(name='yo', reference=None, non_mutable_uid=4833, uid=4833)
    factory.add_var(name='Limit [p]__y_lim', reference=None, non_mutable_uid=4912, uid=4912)
    factory.add_var(name='yo', reference=None, non_mutable_uid=4825, uid=4825)
    factory.add_var(name='Limit [p]__y_lim', reference=None, non_mutable_uid=4898, uid=4898)
    factory.add_var(name='yi5', reference=None, non_mutable_uid=4872, uid=4872)
    factory.add_var(name='yi2', reference=None, non_mutable_uid=4881, uid=4881)
    factory.add_var(name='yo', reference=None, non_mutable_uid=4824, uid=4824)
    factory.add_var(name='yo', reference=None, non_mutable_uid=4828, uid=4828)
    factory.add_var(name='yo', reference=None, non_mutable_uid=4832, uid=4832)
    factory.add_var(name='yo', reference=None, non_mutable_uid=4836, uid=4836)
    factory.add_var(name='Kp+Ki/s__x', reference=None, non_mutable_uid=4707, uid=4707)
    factory.add_var(name='Vdc Controller__Vdc_nom', reference=None, non_mutable_uid=4703, uid=4703)
    factory.add_var(name='Vdc Controller__Imax_grid_conv', reference=None, non_mutable_uid=4701, uid=4701)
    factory.add_var(name='Vdc Controller__Kp_dc', reference=None, non_mutable_uid=4699, uid=4699)
    factory.add_var(name='Vdc Controller__Ki_dc', reference=None, non_mutable_uid=4697, uid=4697)
    factory.add_var(name='yo', reference=None, non_mutable_uid=4718, uid=4718)
    factory.add_var(name='yo', reference=None, non_mutable_uid=4719, uid=4719)
    factory.add_var(name='yo', reference=None, non_mutable_uid=4732, uid=4732)
    factory.add_var(name='yi', reference=None, non_mutable_uid=4708, uid=4708)
    factory.add_var(name='Multiply 1/K__K', reference=None, non_mutable_uid=4744, uid=4744)
    factory.add_var(name='Multiply 1/K__proc_selfix_const_0', reference=None, non_mutable_uid=4764, uid=4764)
    factory.add_var(name='Multiply 1/K__proc_selfix_1', reference=None, non_mutable_uid=4754, uid=4754)
    factory.add_var(name='C__C', reference=None, non_mutable_uid=4742, uid=4742)
    factory.add_var(name='yo', reference=None, non_mutable_uid=4709, uid=4709)
    factory.add_var(name='C__C', reference=None, non_mutable_uid=4740, uid=4740)
    factory.add_var(name='yo', reference=None, non_mutable_uid=4720, uid=4720)
    factory.add_var(name='Kp+Ki/s__Kp', reference=None, non_mutable_uid=4734, uid=4734)
    factory.add_var(name='Kp+Ki/s__Ki', reference=None, non_mutable_uid=4733, uid=4733)
    factory.add_var(name='LV Volt Regulator Secondary__ULV_ref', reference=None, non_mutable_uid=4504, uid=4504)
    factory.add_var(name='LV Volt Regulator Secondary__KVpos', reference=None, non_mutable_uid=4502, uid=4502)
    factory.add_var(name='LV Volt Regulator Secondary__Xm_pu', reference=None, non_mutable_uid=4500, uid=4500)
    factory.add_var(name='LV Volt Regulator Secondary__Xs_pu', reference=None, non_mutable_uid=4498, uid=4498)
    factory.add_var(name='LV Volt Regulator Secondary__FRT_On', reference=None, non_mutable_uid=4496, uid=4496)
    factory.add_var(name='LV Volt Regulator Secondary__FRT_Off', reference=None, non_mutable_uid=4494, uid=4494)
    factory.add_var(name='LV Volt Regulator Secondary__FRT_Time', reference=None, non_mutable_uid=4492, uid=4492)
    factory.add_var(name='yo', reference=None, non_mutable_uid=4507, uid=4507)
    factory.add_var(name='mag', reference=None, non_mutable_uid=4521, uid=4521)
    factory.add_var(name='Multiply 1/K__K', reference=None, non_mutable_uid=4640, uid=4640)
    factory.add_var(name='Multiply 1/K__proc_selfix_const_0', reference=None, non_mutable_uid=4660, uid=4660)
    factory.add_var(name='Multiply 1/K__proc_selfix_1', reference=None, non_mutable_uid=4650, uid=4650)
    factory.add_var(name='yo', reference=None, non_mutable_uid=4562, uid=4562)
    factory.add_var(name='C__C', reference=None, non_mutable_uid=4638, uid=4638)
    factory.add_var(name='yo', reference=None, non_mutable_uid=4522, uid=4522)
    factory.add_var(name='C__C', reference=None, non_mutable_uid=4635, uid=4635)
    factory.add_var(name='FRT__x', reference=None, non_mutable_uid=4589, uid=4589)
    factory.add_var(name='FRT__V3', reference=None, non_mutable_uid=4594, uid=4594)
    factory.add_var(name='FRT__reset_timer', reference=None, non_mutable_uid=4602, uid=4602)
    factory.add_var(name='FRT__FRT_On', reference=None, non_mutable_uid=4583, uid=4583)
    factory.add_var(name='FRT__FRT_Off', reference=None, non_mutable_uid=4582, uid=4582)
    factory.add_var(name='FRT__FRT_Time', reference=None, non_mutable_uid=4581, uid=4581)
    factory.add_var(name='FRT__proc_select_0', reference=None, non_mutable_uid=4614, uid=4614)
    factory.add_var(name='FRT__proc_flipflop_1', reference=None, non_mutable_uid=4599, uid=4599)
    factory.add_var(name='yo', reference=None, non_mutable_uid=4508, uid=4508)
    factory.add_var(name='yi', reference=None, non_mutable_uid=4520, uid=4520)
    factory.add_var(name='Multiply K__K', reference=None, non_mutable_uid=4578, uid=4578)
    factory.add_var(name='yo', reference=None, non_mutable_uid=4506, uid=4506)
    factory.add_var(name='Multiply K1/K2__K1', reference=None, non_mutable_uid=4564, uid=4564)
    factory.add_var(name='Multiply K1/K2__K2', reference=None, non_mutable_uid=4563, uid=4563)
    factory.add_var(name='yi2', reference=None, non_mutable_uid=4505, uid=4505)
    factory.add_var(name='Limit [p;p]__y_max', reference=None, non_mutable_uid=4537, uid=4537)
    factory.add_var(name='Limit [p;p]__y_min', reference=None, non_mutable_uid=4536, uid=4536)
    factory.add_var(name='Limit [p;p]__proc_selfix_0', reference=None, non_mutable_uid=4544, uid=4544)
    factory.add_var(name='yo', reference=None, non_mutable_uid=4468, uid=4468)
    factory.add_var(name='o15', reference=None, non_mutable_uid=4453, uid=4453)
    factory.add_var(name='o16', reference=None, non_mutable_uid=4452, uid=4452)
    factory.add_var(name='o17', reference=None, non_mutable_uid=4442, uid=4442)
    factory.add_var(name='o18', reference=None, non_mutable_uid=4443, uid=4443)
    factory.add_var(name='Pf', reference=None, non_mutable_uid=4350, uid=171)
    factory.add_var(name='Va', reference=None, non_mutable_uid=4349, uid=2118)
    factory.add_var(name='Vm', reference=None, non_mutable_uid=4348, uid=2119)
    factory.add_var(name='Qf', reference=None, non_mutable_uid=4347, uid=169)
    factory.add_var(name='Va', reference=None, non_mutable_uid=4268, uid=2118)
    factory.add_var(name='Vm', reference=None, non_mutable_uid=4267, uid=2119)
    factory.add_var(name='Pf', reference=None, non_mutable_uid=4266, uid=48)
    factory.add_var(name='Qf', reference=None, non_mutable_uid=4265, uid=46)
    factory.add_var(name='Va', reference=None, non_mutable_uid=4246, uid=2118)
    factory.add_var(name='Vm', reference=None, non_mutable_uid=4245, uid=2119)
    factory.add_var(name='Vm', reference=None, non_mutable_uid=4226, uid=2143)
    factory.add_var(name='Va', reference=None, non_mutable_uid=4225, uid=2142)
    factory.add_var(name='Vm', reference=enums.VarPowerFlowReferenceType.Vm, non_mutable_uid=3976, uid=2143)
    factory.add_var(name='Va', reference=enums.VarPowerFlowReferenceType.Va, non_mutable_uid=3975, uid=2142)
    factory.add_var(name='Pg', reference=enums.VarPowerFlowReferenceType.P, non_mutable_uid=3974, uid=3974)
    factory.add_var(name='Qg', reference=enums.VarPowerFlowReferenceType.Q, non_mutable_uid=3973, uid=3973)
    factory.add_var(name='Pe', reference=None, non_mutable_uid=3972, uid=3972)
    factory.add_var(name='Qgen', reference=None, non_mutable_uid=3971, uid=3971)
    factory.add_var(name='Vt_r', reference=None, non_mutable_uid=3970, uid=3970)
    factory.add_var(name='Vt_i', reference=None, non_mutable_uid=3969, uid=3969)
    factory.add_var(name='It_r', reference=None, non_mutable_uid=3968, uid=3968)
    factory.add_var(name='It_i', reference=None, non_mutable_uid=3967, uid=3967)
    factory.add_var(name='ur_Out', reference=None, non_mutable_uid=3983, uid=3983)
    factory.add_var(name='ui_Out', reference=None, non_mutable_uid=3982, uid=3982)
    factory.add_var(name='Es_dg0', reference=None, non_mutable_uid=3987, uid=5753)
    factory.add_var(name='Es_qg0', reference=None, non_mutable_uid=3986, uid=5752)
    factory.add_var(name='sinwt', reference=None, non_mutable_uid=3985, uid=4430)
    factory.add_var(name='coswt', reference=None, non_mutable_uid=3984, uid=4429)
    factory.add_var(name='yo', reference=None, non_mutable_uid=4023, uid=4023)
    factory.add_var(name='o15', reference=None, non_mutable_uid=4008, uid=4008)
    factory.add_var(name='o16', reference=None, non_mutable_uid=4007, uid=4007)
    factory.add_var(name='o17', reference=None, non_mutable_uid=3997, uid=3997)
    factory.add_var(name='o18', reference=None, non_mutable_uid=3998, uid=3998)
    factory.add_var(name='Vm', reference=enums.VarPowerFlowReferenceType.Vm, non_mutable_uid=2191, uid=2191)
    factory.add_var(name='Va', reference=enums.VarPowerFlowReferenceType.Va, non_mutable_uid=2190, uid=2190)
    factory.add_var(name='P', reference=enums.VarPowerFlowReferenceType.P, non_mutable_uid=2193, uid=2193)
    factory.add_var(name='Q', reference=enums.VarPowerFlowReferenceType.Q, non_mutable_uid=2192, uid=2192)
    factory.add_var(name='Vm', reference=enums.VarPowerFlowReferenceType.Vm, non_mutable_uid=2185, uid=2185)
    factory.add_var(name='Va', reference=enums.VarPowerFlowReferenceType.Va, non_mutable_uid=2184, uid=2184)
    factory.add_var(name='P', reference=enums.VarPowerFlowReferenceType.P, non_mutable_uid=2187, uid=2187)
    factory.add_var(name='Q', reference=enums.VarPowerFlowReferenceType.Q, non_mutable_uid=2186, uid=2186)
    factory.add_var(name='Vm', reference=enums.VarPowerFlowReferenceType.Vm, non_mutable_uid=2179, uid=2179)
    factory.add_var(name='Va', reference=enums.VarPowerFlowReferenceType.Va, non_mutable_uid=2178, uid=2178)
    factory.add_var(name='P', reference=enums.VarPowerFlowReferenceType.P, non_mutable_uid=2181, uid=2181)
    factory.add_var(name='Q', reference=enums.VarPowerFlowReferenceType.Q, non_mutable_uid=2180, uid=2180)
    factory.add_var(name='Vm', reference=enums.VarPowerFlowReferenceType.Vm, non_mutable_uid=2173, uid=2173)
    factory.add_var(name='Va', reference=enums.VarPowerFlowReferenceType.Va, non_mutable_uid=2172, uid=2172)
    factory.add_var(name='P', reference=enums.VarPowerFlowReferenceType.P, non_mutable_uid=2175, uid=2175)
    factory.add_var(name='Q', reference=enums.VarPowerFlowReferenceType.Q, non_mutable_uid=2174, uid=2174)
    factory.add_var(name='Vm', reference=enums.VarPowerFlowReferenceType.Vm, non_mutable_uid=2167, uid=2167)
    factory.add_var(name='Va', reference=enums.VarPowerFlowReferenceType.Va, non_mutable_uid=2166, uid=2166)
    factory.add_var(name='P', reference=enums.VarPowerFlowReferenceType.P, non_mutable_uid=2169, uid=2169)
    factory.add_var(name='Q', reference=enums.VarPowerFlowReferenceType.Q, non_mutable_uid=2168, uid=2168)
    factory.add_var(name='Vm', reference=enums.VarPowerFlowReferenceType.Vm, non_mutable_uid=2161, uid=2161)
    factory.add_var(name='Va', reference=enums.VarPowerFlowReferenceType.Va, non_mutable_uid=2160, uid=2160)
    factory.add_var(name='P', reference=enums.VarPowerFlowReferenceType.P, non_mutable_uid=2163, uid=2163)
    factory.add_var(name='Q', reference=enums.VarPowerFlowReferenceType.Q, non_mutable_uid=2162, uid=2162)
    factory.add_var(name='Vm', reference=enums.VarPowerFlowReferenceType.Vm, non_mutable_uid=2155, uid=2155)
    factory.add_var(name='Va', reference=enums.VarPowerFlowReferenceType.Va, non_mutable_uid=2154, uid=2154)
    factory.add_var(name='P', reference=enums.VarPowerFlowReferenceType.P, non_mutable_uid=2157, uid=2157)
    factory.add_var(name='Q', reference=enums.VarPowerFlowReferenceType.Q, non_mutable_uid=2156, uid=2156)
    factory.add_var(name='Vm', reference=enums.VarPowerFlowReferenceType.Vm, non_mutable_uid=2137, uid=2137)
    factory.add_var(name='Va', reference=enums.VarPowerFlowReferenceType.Va, non_mutable_uid=2136, uid=2136)
    factory.add_var(name='P', reference=enums.VarPowerFlowReferenceType.P, non_mutable_uid=2139, uid=2139)
    factory.add_var(name='Q', reference=enums.VarPowerFlowReferenceType.Q, non_mutable_uid=2138, uid=2138)
    factory.add_var(name='Vm', reference=enums.VarPowerFlowReferenceType.Vm, non_mutable_uid=2131, uid=2131)
    factory.add_var(name='Va', reference=enums.VarPowerFlowReferenceType.Va, non_mutable_uid=2130, uid=2130)
    factory.add_var(name='P', reference=enums.VarPowerFlowReferenceType.P, non_mutable_uid=2133, uid=2133)
    factory.add_var(name='Q', reference=enums.VarPowerFlowReferenceType.Q, non_mutable_uid=2132, uid=2132)
    factory.add_var(name='Vm', reference=enums.VarPowerFlowReferenceType.Vm, non_mutable_uid=2125, uid=2125)
    factory.add_var(name='Va', reference=enums.VarPowerFlowReferenceType.Va, non_mutable_uid=2124, uid=2124)
    factory.add_var(name='P', reference=enums.VarPowerFlowReferenceType.P, non_mutable_uid=2127, uid=2127)
    factory.add_var(name='Q', reference=enums.VarPowerFlowReferenceType.Q, non_mutable_uid=2126, uid=2126)
    factory.add_var(name='Vm', reference=enums.VarPowerFlowReferenceType.Vm, non_mutable_uid=2113, uid=2113)
    factory.add_var(name='Va', reference=enums.VarPowerFlowReferenceType.Va, non_mutable_uid=2112, uid=2112)
    factory.add_var(name='P', reference=enums.VarPowerFlowReferenceType.P, non_mutable_uid=2115, uid=2115)
    factory.add_var(name='Q', reference=enums.VarPowerFlowReferenceType.Q, non_mutable_uid=2114, uid=2114)
    factory.add_var(name='Vmf', reference=enums.VarPowerFlowReferenceType.Vmf, non_mutable_uid=3855, uid=3855)
    factory.add_var(name='Vaf', reference=enums.VarPowerFlowReferenceType.Vaf, non_mutable_uid=3854, uid=3854)
    factory.add_var(name='Vmt', reference=enums.VarPowerFlowReferenceType.Vmt, non_mutable_uid=3853, uid=3853)
    factory.add_var(name='Vat', reference=enums.VarPowerFlowReferenceType.Vat, non_mutable_uid=3852, uid=3852)
    factory.add_var(name='Qf', reference=enums.VarPowerFlowReferenceType.Qf, non_mutable_uid=3849, uid=3849)
    factory.add_var(name='Qt', reference=enums.VarPowerFlowReferenceType.Qt, non_mutable_uid=3848, uid=3848)
    factory.add_var(name='Pf', reference=enums.VarPowerFlowReferenceType.Pf, non_mutable_uid=3851, uid=3851)
    factory.add_var(name='Pt', reference=enums.VarPowerFlowReferenceType.Pt, non_mutable_uid=3850, uid=3850)
    factory.add_var(name='g', reference=None, non_mutable_uid=3865, uid=3865)
    factory.add_var(name='b', reference=None, non_mutable_uid=3864, uid=3864)
    factory.add_var(name='bsh', reference=None, non_mutable_uid=3863, uid=3863)
    factory.add_var(name='gsh', reference=None, non_mutable_uid=3862, uid=3862)
    factory.add_var(name='u', reference=None, non_mutable_uid=3859, uid=3859)
    factory.add_var(name='vtap_f', reference=None, non_mutable_uid=3861, uid=3861)
    factory.add_var(name='vtap_t', reference=None, non_mutable_uid=3860, uid=3860)
    factory.add_var(name='Vm', reference=enums.VarPowerFlowReferenceType.Vmf, non_mutable_uid=1159, uid=2155)
    factory.add_var(name='Va', reference=enums.VarPowerFlowReferenceType.Vaf, non_mutable_uid=1158, uid=2154)
    factory.add_var(name='Vm', reference=enums.VarPowerFlowReferenceType.Vmt, non_mutable_uid=1157, uid=2131)
    factory.add_var(name='Va', reference=enums.VarPowerFlowReferenceType.Vat, non_mutable_uid=1156, uid=2130)
    factory.add_var(name='Pf', reference=enums.VarPowerFlowReferenceType.Pf, non_mutable_uid=1155, uid=1155)
    factory.add_var(name='Pt', reference=enums.VarPowerFlowReferenceType.Pt, non_mutable_uid=1154, uid=1154)
    factory.add_var(name='Qf', reference=enums.VarPowerFlowReferenceType.Qf, non_mutable_uid=1153, uid=1153)
    factory.add_var(name='Qt', reference=enums.VarPowerFlowReferenceType.Qt, non_mutable_uid=1152, uid=1152)
    factory.add_var(name='g', reference=None, non_mutable_uid=1169, uid=1169)
    factory.add_var(name='b', reference=None, non_mutable_uid=1168, uid=1168)
    factory.add_var(name='bsh', reference=None, non_mutable_uid=1167, uid=1167)
    factory.add_var(name='gsh', reference=None, non_mutable_uid=1166, uid=1166)
    factory.add_var(name='vtap_f', reference=None, non_mutable_uid=1165, uid=1165)
    factory.add_var(name='vtap_t', reference=None, non_mutable_uid=1164, uid=1164)
    factory.add_var(name='u', reference=None, non_mutable_uid=1163, uid=1163)
    factory.add_var(name='Vmf', reference=enums.VarPowerFlowReferenceType.Vmf, non_mutable_uid=3739, uid=3739)
    factory.add_var(name='Vaf', reference=enums.VarPowerFlowReferenceType.Vaf, non_mutable_uid=3738, uid=3738)
    factory.add_var(name='Vmt', reference=enums.VarPowerFlowReferenceType.Vmt, non_mutable_uid=3737, uid=3737)
    factory.add_var(name='Vat', reference=enums.VarPowerFlowReferenceType.Vat, non_mutable_uid=3736, uid=3736)
    factory.add_var(name='Qf', reference=enums.VarPowerFlowReferenceType.Qf, non_mutable_uid=3733, uid=3733)
    factory.add_var(name='Qt', reference=enums.VarPowerFlowReferenceType.Qt, non_mutable_uid=3732, uid=3732)
    factory.add_var(name='Pf', reference=enums.VarPowerFlowReferenceType.Pf, non_mutable_uid=3735, uid=3735)
    factory.add_var(name='Pt', reference=enums.VarPowerFlowReferenceType.Pt, non_mutable_uid=3734, uid=3734)
    factory.add_var(name='g', reference=None, non_mutable_uid=3749, uid=3749)
    factory.add_var(name='b', reference=None, non_mutable_uid=3748, uid=3748)
    factory.add_var(name='bsh', reference=None, non_mutable_uid=3747, uid=3747)
    factory.add_var(name='gsh', reference=None, non_mutable_uid=3746, uid=3746)
    factory.add_var(name='u', reference=None, non_mutable_uid=3743, uid=3743)
    factory.add_var(name='vtap_f', reference=None, non_mutable_uid=3745, uid=3745)
    factory.add_var(name='vtap_t', reference=None, non_mutable_uid=3744, uid=3744)
    factory.add_var(name='Vm', reference=enums.VarPowerFlowReferenceType.Vmf, non_mutable_uid=1036, uid=2173)
    factory.add_var(name='Va', reference=enums.VarPowerFlowReferenceType.Vaf, non_mutable_uid=1035, uid=2172)
    factory.add_var(name='Vm', reference=enums.VarPowerFlowReferenceType.Vmt, non_mutable_uid=1034, uid=2179)
    factory.add_var(name='Va', reference=enums.VarPowerFlowReferenceType.Vat, non_mutable_uid=1033, uid=2178)
    factory.add_var(name='Pf', reference=enums.VarPowerFlowReferenceType.Pf, non_mutable_uid=1032, uid=1032)
    factory.add_var(name='Pt', reference=enums.VarPowerFlowReferenceType.Pt, non_mutable_uid=1031, uid=1031)
    factory.add_var(name='Qf', reference=enums.VarPowerFlowReferenceType.Qf, non_mutable_uid=1030, uid=1030)
    factory.add_var(name='Qt', reference=enums.VarPowerFlowReferenceType.Qt, non_mutable_uid=1029, uid=1029)
    factory.add_var(name='g', reference=None, non_mutable_uid=1046, uid=1046)
    factory.add_var(name='b', reference=None, non_mutable_uid=1045, uid=1045)
    factory.add_var(name='bsh', reference=None, non_mutable_uid=1044, uid=1044)
    factory.add_var(name='gsh', reference=None, non_mutable_uid=1043, uid=1043)
    factory.add_var(name='vtap_f', reference=None, non_mutable_uid=1042, uid=1042)
    factory.add_var(name='vtap_t', reference=None, non_mutable_uid=1041, uid=1041)
    factory.add_var(name='u', reference=None, non_mutable_uid=1040, uid=1040)
    factory.add_var(name='Vmf', reference=enums.VarPowerFlowReferenceType.Vmf, non_mutable_uid=3623, uid=3623)
    factory.add_var(name='Vaf', reference=enums.VarPowerFlowReferenceType.Vaf, non_mutable_uid=3622, uid=3622)
    factory.add_var(name='Vmt', reference=enums.VarPowerFlowReferenceType.Vmt, non_mutable_uid=3621, uid=3621)
    factory.add_var(name='Vat', reference=enums.VarPowerFlowReferenceType.Vat, non_mutable_uid=3620, uid=3620)
    factory.add_var(name='Qf', reference=enums.VarPowerFlowReferenceType.Qf, non_mutable_uid=3617, uid=3617)
    factory.add_var(name='Qt', reference=enums.VarPowerFlowReferenceType.Qt, non_mutable_uid=3616, uid=3616)
    factory.add_var(name='Pf', reference=enums.VarPowerFlowReferenceType.Pf, non_mutable_uid=3619, uid=3619)
    factory.add_var(name='Pt', reference=enums.VarPowerFlowReferenceType.Pt, non_mutable_uid=3618, uid=3618)
    factory.add_var(name='g', reference=None, non_mutable_uid=3633, uid=3633)
    factory.add_var(name='b', reference=None, non_mutable_uid=3632, uid=3632)
    factory.add_var(name='bsh', reference=None, non_mutable_uid=3631, uid=3631)
    factory.add_var(name='gsh', reference=None, non_mutable_uid=3630, uid=3630)
    factory.add_var(name='u', reference=None, non_mutable_uid=3627, uid=3627)
    factory.add_var(name='vtap_f', reference=None, non_mutable_uid=3629, uid=3629)
    factory.add_var(name='vtap_t', reference=None, non_mutable_uid=3628, uid=3628)
    factory.add_var(name='Vm', reference=enums.VarPowerFlowReferenceType.Vmf, non_mutable_uid=913, uid=2185)
    factory.add_var(name='Va', reference=enums.VarPowerFlowReferenceType.Vaf, non_mutable_uid=912, uid=2184)
    factory.add_var(name='Vm', reference=enums.VarPowerFlowReferenceType.Vmt, non_mutable_uid=911, uid=2179)
    factory.add_var(name='Va', reference=enums.VarPowerFlowReferenceType.Vat, non_mutable_uid=910, uid=2178)
    factory.add_var(name='Pf', reference=enums.VarPowerFlowReferenceType.Pf, non_mutable_uid=909, uid=909)
    factory.add_var(name='Pt', reference=enums.VarPowerFlowReferenceType.Pt, non_mutable_uid=908, uid=908)
    factory.add_var(name='Qf', reference=enums.VarPowerFlowReferenceType.Qf, non_mutable_uid=907, uid=907)
    factory.add_var(name='Qt', reference=enums.VarPowerFlowReferenceType.Qt, non_mutable_uid=906, uid=906)
    factory.add_var(name='g', reference=None, non_mutable_uid=923, uid=923)
    factory.add_var(name='b', reference=None, non_mutable_uid=922, uid=922)
    factory.add_var(name='bsh', reference=None, non_mutable_uid=921, uid=921)
    factory.add_var(name='gsh', reference=None, non_mutable_uid=920, uid=920)
    factory.add_var(name='vtap_f', reference=None, non_mutable_uid=919, uid=919)
    factory.add_var(name='vtap_t', reference=None, non_mutable_uid=918, uid=918)
    factory.add_var(name='u', reference=None, non_mutable_uid=917, uid=917)
    factory.add_var(name='Vmf', reference=enums.VarPowerFlowReferenceType.Vmf, non_mutable_uid=3507, uid=3507)
    factory.add_var(name='Vaf', reference=enums.VarPowerFlowReferenceType.Vaf, non_mutable_uid=3506, uid=3506)
    factory.add_var(name='Vmt', reference=enums.VarPowerFlowReferenceType.Vmt, non_mutable_uid=3505, uid=3505)
    factory.add_var(name='Vat', reference=enums.VarPowerFlowReferenceType.Vat, non_mutable_uid=3504, uid=3504)
    factory.add_var(name='Qf', reference=enums.VarPowerFlowReferenceType.Qf, non_mutable_uid=3501, uid=3501)
    factory.add_var(name='Qt', reference=enums.VarPowerFlowReferenceType.Qt, non_mutable_uid=3500, uid=3500)
    factory.add_var(name='Pf', reference=enums.VarPowerFlowReferenceType.Pf, non_mutable_uid=3503, uid=3503)
    factory.add_var(name='Pt', reference=enums.VarPowerFlowReferenceType.Pt, non_mutable_uid=3502, uid=3502)
    factory.add_var(name='g', reference=None, non_mutable_uid=3517, uid=3517)
    factory.add_var(name='b', reference=None, non_mutable_uid=3516, uid=3516)
    factory.add_var(name='bsh', reference=None, non_mutable_uid=3515, uid=3515)
    factory.add_var(name='gsh', reference=None, non_mutable_uid=3514, uid=3514)
    factory.add_var(name='u', reference=None, non_mutable_uid=3511, uid=3511)
    factory.add_var(name='vtap_f', reference=None, non_mutable_uid=3513, uid=3513)
    factory.add_var(name='vtap_t', reference=None, non_mutable_uid=3512, uid=3512)
    factory.add_var(name='Vm', reference=enums.VarPowerFlowReferenceType.Vmf, non_mutable_uid=790, uid=2179)
    factory.add_var(name='Va', reference=enums.VarPowerFlowReferenceType.Vaf, non_mutable_uid=789, uid=2178)
    factory.add_var(name='Vm', reference=enums.VarPowerFlowReferenceType.Vmt, non_mutable_uid=788, uid=2191)
    factory.add_var(name='Va', reference=enums.VarPowerFlowReferenceType.Vat, non_mutable_uid=787, uid=2190)
    factory.add_var(name='Pf', reference=enums.VarPowerFlowReferenceType.Pf, non_mutable_uid=786, uid=786)
    factory.add_var(name='Pt', reference=enums.VarPowerFlowReferenceType.Pt, non_mutable_uid=785, uid=785)
    factory.add_var(name='Qf', reference=enums.VarPowerFlowReferenceType.Qf, non_mutable_uid=784, uid=784)
    factory.add_var(name='Qt', reference=enums.VarPowerFlowReferenceType.Qt, non_mutable_uid=783, uid=783)
    factory.add_var(name='g', reference=None, non_mutable_uid=800, uid=800)
    factory.add_var(name='b', reference=None, non_mutable_uid=799, uid=799)
    factory.add_var(name='bsh', reference=None, non_mutable_uid=798, uid=798)
    factory.add_var(name='gsh', reference=None, non_mutable_uid=797, uid=797)
    factory.add_var(name='vtap_f', reference=None, non_mutable_uid=796, uid=796)
    factory.add_var(name='vtap_t', reference=None, non_mutable_uid=795, uid=795)
    factory.add_var(name='u', reference=None, non_mutable_uid=794, uid=794)
    factory.add_var(name='Vmf', reference=enums.VarPowerFlowReferenceType.Vmf, non_mutable_uid=3391, uid=3391)
    factory.add_var(name='Vaf', reference=enums.VarPowerFlowReferenceType.Vaf, non_mutable_uid=3390, uid=3390)
    factory.add_var(name='Vmt', reference=enums.VarPowerFlowReferenceType.Vmt, non_mutable_uid=3389, uid=3389)
    factory.add_var(name='Vat', reference=enums.VarPowerFlowReferenceType.Vat, non_mutable_uid=3388, uid=3388)
    factory.add_var(name='Qf', reference=enums.VarPowerFlowReferenceType.Qf, non_mutable_uid=3385, uid=3385)
    factory.add_var(name='Qt', reference=enums.VarPowerFlowReferenceType.Qt, non_mutable_uid=3384, uid=3384)
    factory.add_var(name='Pf', reference=enums.VarPowerFlowReferenceType.Pf, non_mutable_uid=3387, uid=3387)
    factory.add_var(name='Pt', reference=enums.VarPowerFlowReferenceType.Pt, non_mutable_uid=3386, uid=3386)
    factory.add_var(name='g', reference=None, non_mutable_uid=3401, uid=3401)
    factory.add_var(name='b', reference=None, non_mutable_uid=3400, uid=3400)
    factory.add_var(name='bsh', reference=None, non_mutable_uid=3399, uid=3399)
    factory.add_var(name='gsh', reference=None, non_mutable_uid=3398, uid=3398)
    factory.add_var(name='u', reference=None, non_mutable_uid=3395, uid=3395)
    factory.add_var(name='vtap_f', reference=None, non_mutable_uid=3397, uid=3397)
    factory.add_var(name='vtap_t', reference=None, non_mutable_uid=3396, uid=3396)
    factory.add_var(name='Vm', reference=enums.VarPowerFlowReferenceType.Vmf, non_mutable_uid=667, uid=2185)
    factory.add_var(name='Va', reference=enums.VarPowerFlowReferenceType.Vaf, non_mutable_uid=666, uid=2184)
    factory.add_var(name='Vm', reference=enums.VarPowerFlowReferenceType.Vmt, non_mutable_uid=665, uid=2191)
    factory.add_var(name='Va', reference=enums.VarPowerFlowReferenceType.Vat, non_mutable_uid=664, uid=2190)
    factory.add_var(name='Pf', reference=enums.VarPowerFlowReferenceType.Pf, non_mutable_uid=663, uid=663)
    factory.add_var(name='Pt', reference=enums.VarPowerFlowReferenceType.Pt, non_mutable_uid=662, uid=662)
    factory.add_var(name='Qf', reference=enums.VarPowerFlowReferenceType.Qf, non_mutable_uid=661, uid=661)
    factory.add_var(name='Qt', reference=enums.VarPowerFlowReferenceType.Qt, non_mutable_uid=660, uid=660)
    factory.add_var(name='g', reference=None, non_mutable_uid=677, uid=677)
    factory.add_var(name='b', reference=None, non_mutable_uid=676, uid=676)
    factory.add_var(name='bsh', reference=None, non_mutable_uid=675, uid=675)
    factory.add_var(name='gsh', reference=None, non_mutable_uid=674, uid=674)
    factory.add_var(name='vtap_f', reference=None, non_mutable_uid=673, uid=673)
    factory.add_var(name='vtap_t', reference=None, non_mutable_uid=672, uid=672)
    factory.add_var(name='u', reference=None, non_mutable_uid=671, uid=671)
    factory.add_var(name='Vmf', reference=enums.VarPowerFlowReferenceType.Vmf, non_mutable_uid=3275, uid=3275)
    factory.add_var(name='Vaf', reference=enums.VarPowerFlowReferenceType.Vaf, non_mutable_uid=3274, uid=3274)
    factory.add_var(name='Vmt', reference=enums.VarPowerFlowReferenceType.Vmt, non_mutable_uid=3273, uid=3273)
    factory.add_var(name='Vat', reference=enums.VarPowerFlowReferenceType.Vat, non_mutable_uid=3272, uid=3272)
    factory.add_var(name='Qf', reference=enums.VarPowerFlowReferenceType.Qf, non_mutable_uid=3269, uid=3269)
    factory.add_var(name='Qt', reference=enums.VarPowerFlowReferenceType.Qt, non_mutable_uid=3268, uid=3268)
    factory.add_var(name='Pf', reference=enums.VarPowerFlowReferenceType.Pf, non_mutable_uid=3271, uid=3271)
    factory.add_var(name='Pt', reference=enums.VarPowerFlowReferenceType.Pt, non_mutable_uid=3270, uid=3270)
    factory.add_var(name='g', reference=None, non_mutable_uid=3285, uid=3285)
    factory.add_var(name='b', reference=None, non_mutable_uid=3284, uid=3284)
    factory.add_var(name='bsh', reference=None, non_mutable_uid=3283, uid=3283)
    factory.add_var(name='gsh', reference=None, non_mutable_uid=3282, uid=3282)
    factory.add_var(name='u', reference=None, non_mutable_uid=3279, uid=3279)
    factory.add_var(name='vtap_f', reference=None, non_mutable_uid=3281, uid=3281)
    factory.add_var(name='vtap_t', reference=None, non_mutable_uid=3280, uid=3280)
    factory.add_var(name='Vm', reference=enums.VarPowerFlowReferenceType.Vmf, non_mutable_uid=544, uid=2185)
    factory.add_var(name='Va', reference=enums.VarPowerFlowReferenceType.Vaf, non_mutable_uid=543, uid=2184)
    factory.add_var(name='Vm', reference=enums.VarPowerFlowReferenceType.Vmt, non_mutable_uid=542, uid=2173)
    factory.add_var(name='Va', reference=enums.VarPowerFlowReferenceType.Vat, non_mutable_uid=541, uid=2172)
    factory.add_var(name='Pf', reference=enums.VarPowerFlowReferenceType.Pf, non_mutable_uid=540, uid=540)
    factory.add_var(name='Pt', reference=enums.VarPowerFlowReferenceType.Pt, non_mutable_uid=539, uid=539)
    factory.add_var(name='Qf', reference=enums.VarPowerFlowReferenceType.Qf, non_mutable_uid=538, uid=538)
    factory.add_var(name='Qt', reference=enums.VarPowerFlowReferenceType.Qt, non_mutable_uid=537, uid=537)
    factory.add_var(name='g', reference=None, non_mutable_uid=554, uid=554)
    factory.add_var(name='b', reference=None, non_mutable_uid=553, uid=553)
    factory.add_var(name='bsh', reference=None, non_mutable_uid=552, uid=552)
    factory.add_var(name='gsh', reference=None, non_mutable_uid=551, uid=551)
    factory.add_var(name='vtap_f', reference=None, non_mutable_uid=550, uid=550)
    factory.add_var(name='vtap_t', reference=None, non_mutable_uid=549, uid=549)
    factory.add_var(name='u', reference=None, non_mutable_uid=548, uid=548)
    factory.add_var(name='Qf', reference=enums.VarPowerFlowReferenceType.Qf, non_mutable_uid=3113, uid=3113)
    factory.add_var(name='Qt', reference=enums.VarPowerFlowReferenceType.Qt, non_mutable_uid=3111, uid=3111)
    factory.add_var(name='Pf', reference=enums.VarPowerFlowReferenceType.Pf, non_mutable_uid=3114, uid=3114)
    factory.add_var(name='Pt', reference=enums.VarPowerFlowReferenceType.Pt, non_mutable_uid=3112, uid=3112)
    factory.add_var(name='m', reference=None, non_mutable_uid=3126, uid=3126)
    factory.add_var(name='phi', reference=None, non_mutable_uid=3125, uid=3125)
    factory.add_var(name='g', reference=None, non_mutable_uid=3130, uid=3130)
    factory.add_var(name='b', reference=None, non_mutable_uid=3129, uid=3129)
    factory.add_var(name='gFe', reference=None, non_mutable_uid=3128, uid=3128)
    factory.add_var(name='bmu', reference=None, non_mutable_uid=3127, uid=3127)
    factory.add_var(name='vtap_f', reference=None, non_mutable_uid=3124, uid=3124)
    factory.add_var(name='vtap_t', reference=None, non_mutable_uid=3123, uid=3123)
    factory.add_var(name='u', reference=None, non_mutable_uid=3122, uid=3122)
    factory.add_var(name='Vmf', reference=enums.VarPowerFlowReferenceType.Vmf, non_mutable_uid=3118, uid=3118)
    factory.add_var(name='Vaf', reference=enums.VarPowerFlowReferenceType.Vaf, non_mutable_uid=3117, uid=3117)
    factory.add_var(name='Vmt', reference=enums.VarPowerFlowReferenceType.Vmt, non_mutable_uid=3116, uid=3116)
    factory.add_var(name='Vat', reference=enums.VarPowerFlowReferenceType.Vat, non_mutable_uid=3115, uid=3115)
    factory.add_var(name='Vm', reference=enums.VarPowerFlowReferenceType.Vmf, non_mutable_uid=1765, uid=2179)
    factory.add_var(name='Va', reference=enums.VarPowerFlowReferenceType.Vaf, non_mutable_uid=1764, uid=2178)
    factory.add_var(name='Vm', reference=enums.VarPowerFlowReferenceType.Vmt, non_mutable_uid=1763, uid=2167)
    factory.add_var(name='Va', reference=enums.VarPowerFlowReferenceType.Vat, non_mutable_uid=1762, uid=2166)
    factory.add_var(name='Pf', reference=enums.VarPowerFlowReferenceType.Pf, non_mutable_uid=1761, uid=1761)
    factory.add_var(name='Qf', reference=enums.VarPowerFlowReferenceType.Qf, non_mutable_uid=1760, uid=1760)
    factory.add_var(name='Pt', reference=enums.VarPowerFlowReferenceType.Pt, non_mutable_uid=1759, uid=1759)
    factory.add_var(name='Qt', reference=enums.VarPowerFlowReferenceType.Qt, non_mutable_uid=1758, uid=1758)
    factory.add_var(name='g', reference=None, non_mutable_uid=1777, uid=1777)
    factory.add_var(name='b', reference=None, non_mutable_uid=1776, uid=1776)
    factory.add_var(name='gFe', reference=None, non_mutable_uid=1775, uid=1775)
    factory.add_var(name='bmu', reference=None, non_mutable_uid=1774, uid=1774)
    factory.add_var(name='m', reference=None, non_mutable_uid=1773, uid=1773)
    factory.add_var(name='phi', reference=None, non_mutable_uid=1772, uid=1772)
    factory.add_var(name='vtap_f', reference=None, non_mutable_uid=1771, uid=1771)
    factory.add_var(name='vtap_t', reference=None, non_mutable_uid=1770, uid=1770)
    factory.add_var(name='u', reference=None, non_mutable_uid=1769, uid=1769)
    factory.add_var(name='Qf', reference=enums.VarPowerFlowReferenceType.Qf, non_mutable_uid=2956, uid=2956)
    factory.add_var(name='Qt', reference=enums.VarPowerFlowReferenceType.Qt, non_mutable_uid=2954, uid=2954)
    factory.add_var(name='Pf', reference=enums.VarPowerFlowReferenceType.Pf, non_mutable_uid=2957, uid=2957)
    factory.add_var(name='Pt', reference=enums.VarPowerFlowReferenceType.Pt, non_mutable_uid=2955, uid=2955)
    factory.add_var(name='m', reference=None, non_mutable_uid=2969, uid=2969)
    factory.add_var(name='phi', reference=None, non_mutable_uid=2968, uid=2968)
    factory.add_var(name='g', reference=None, non_mutable_uid=2973, uid=2973)
    factory.add_var(name='b', reference=None, non_mutable_uid=2972, uid=2972)
    factory.add_var(name='gFe', reference=None, non_mutable_uid=2971, uid=2971)
    factory.add_var(name='bmu', reference=None, non_mutable_uid=2970, uid=2970)
    factory.add_var(name='vtap_f', reference=None, non_mutable_uid=2967, uid=2967)
    factory.add_var(name='vtap_t', reference=None, non_mutable_uid=2966, uid=2966)
    factory.add_var(name='u', reference=None, non_mutable_uid=2965, uid=2965)
    factory.add_var(name='Vmf', reference=enums.VarPowerFlowReferenceType.Vmf, non_mutable_uid=2961, uid=2961)
    factory.add_var(name='Vaf', reference=enums.VarPowerFlowReferenceType.Vaf, non_mutable_uid=2960, uid=2960)
    factory.add_var(name='Vmt', reference=enums.VarPowerFlowReferenceType.Vmt, non_mutable_uid=2959, uid=2959)
    factory.add_var(name='Vat', reference=enums.VarPowerFlowReferenceType.Vat, non_mutable_uid=2958, uid=2958)
    factory.add_var(name='Vm', reference=enums.VarPowerFlowReferenceType.Vmf, non_mutable_uid=1604, uid=2125)
    factory.add_var(name='Va', reference=enums.VarPowerFlowReferenceType.Vaf, non_mutable_uid=1603, uid=2124)
    factory.add_var(name='Vm', reference=enums.VarPowerFlowReferenceType.Vmt, non_mutable_uid=1602, uid=2155)
    factory.add_var(name='Va', reference=enums.VarPowerFlowReferenceType.Vat, non_mutable_uid=1601, uid=2154)
    factory.add_var(name='Pf', reference=enums.VarPowerFlowReferenceType.Pf, non_mutable_uid=1600, uid=1600)
    factory.add_var(name='Qf', reference=enums.VarPowerFlowReferenceType.Qf, non_mutable_uid=1599, uid=1599)
    factory.add_var(name='Pt', reference=enums.VarPowerFlowReferenceType.Pt, non_mutable_uid=1598, uid=1598)
    factory.add_var(name='Qt', reference=enums.VarPowerFlowReferenceType.Qt, non_mutable_uid=1597, uid=1597)
    factory.add_var(name='g', reference=None, non_mutable_uid=1616, uid=1616)
    factory.add_var(name='b', reference=None, non_mutable_uid=1615, uid=1615)
    factory.add_var(name='gFe', reference=None, non_mutable_uid=1614, uid=1614)
    factory.add_var(name='bmu', reference=None, non_mutable_uid=1613, uid=1613)
    factory.add_var(name='m', reference=None, non_mutable_uid=1612, uid=1612)
    factory.add_var(name='phi', reference=None, non_mutable_uid=1611, uid=1611)
    factory.add_var(name='vtap_f', reference=None, non_mutable_uid=1610, uid=1610)
    factory.add_var(name='vtap_t', reference=None, non_mutable_uid=1609, uid=1609)
    factory.add_var(name='u', reference=None, non_mutable_uid=1608, uid=1608)
    factory.add_var(name='Qf', reference=enums.VarPowerFlowReferenceType.Qf, non_mutable_uid=2799, uid=2799)
    factory.add_var(name='Qt', reference=enums.VarPowerFlowReferenceType.Qt, non_mutable_uid=2797, uid=2797)
    factory.add_var(name='Pf', reference=enums.VarPowerFlowReferenceType.Pf, non_mutable_uid=2800, uid=2800)
    factory.add_var(name='Pt', reference=enums.VarPowerFlowReferenceType.Pt, non_mutable_uid=2798, uid=2798)
    factory.add_var(name='m', reference=None, non_mutable_uid=2812, uid=2812)
    factory.add_var(name='phi', reference=None, non_mutable_uid=2811, uid=2811)
    factory.add_var(name='g', reference=None, non_mutable_uid=2816, uid=2816)
    factory.add_var(name='b', reference=None, non_mutable_uid=2815, uid=2815)
    factory.add_var(name='gFe', reference=None, non_mutable_uid=2814, uid=2814)
    factory.add_var(name='bmu', reference=None, non_mutable_uid=2813, uid=2813)
    factory.add_var(name='vtap_f', reference=None, non_mutable_uid=2810, uid=2810)
    factory.add_var(name='vtap_t', reference=None, non_mutable_uid=2809, uid=2809)
    factory.add_var(name='u', reference=None, non_mutable_uid=2808, uid=2808)
    factory.add_var(name='Vmf', reference=enums.VarPowerFlowReferenceType.Vmf, non_mutable_uid=2804, uid=2804)
    factory.add_var(name='Vaf', reference=enums.VarPowerFlowReferenceType.Vaf, non_mutable_uid=2803, uid=2803)
    factory.add_var(name='Vmt', reference=enums.VarPowerFlowReferenceType.Vmt, non_mutable_uid=2802, uid=2802)
    factory.add_var(name='Vat', reference=enums.VarPowerFlowReferenceType.Vat, non_mutable_uid=2801, uid=2801)
    factory.add_var(name='Vm', reference=enums.VarPowerFlowReferenceType.Vmf, non_mutable_uid=1443, uid=2131)
    factory.add_var(name='Va', reference=enums.VarPowerFlowReferenceType.Vaf, non_mutable_uid=1442, uid=2130)
    factory.add_var(name='Vm', reference=enums.VarPowerFlowReferenceType.Vmt, non_mutable_uid=1441, uid=2137)
    factory.add_var(name='Va', reference=enums.VarPowerFlowReferenceType.Vat, non_mutable_uid=1440, uid=2136)
    factory.add_var(name='Pf', reference=enums.VarPowerFlowReferenceType.Pf, non_mutable_uid=1439, uid=1439)
    factory.add_var(name='Qf', reference=enums.VarPowerFlowReferenceType.Qf, non_mutable_uid=1438, uid=1438)
    factory.add_var(name='Pt', reference=enums.VarPowerFlowReferenceType.Pt, non_mutable_uid=1437, uid=1437)
    factory.add_var(name='Qt', reference=enums.VarPowerFlowReferenceType.Qt, non_mutable_uid=1436, uid=1436)
    factory.add_var(name='g', reference=None, non_mutable_uid=1455, uid=1455)
    factory.add_var(name='b', reference=None, non_mutable_uid=1454, uid=1454)
    factory.add_var(name='gFe', reference=None, non_mutable_uid=1453, uid=1453)
    factory.add_var(name='bmu', reference=None, non_mutable_uid=1452, uid=1452)
    factory.add_var(name='m', reference=None, non_mutable_uid=1451, uid=1451)
    factory.add_var(name='phi', reference=None, non_mutable_uid=1450, uid=1450)
    factory.add_var(name='vtap_f', reference=None, non_mutable_uid=1449, uid=1449)
    factory.add_var(name='vtap_t', reference=None, non_mutable_uid=1448, uid=1448)
    factory.add_var(name='u', reference=None, non_mutable_uid=1447, uid=1447)
    factory.add_var(name='Qf', reference=enums.VarPowerFlowReferenceType.Qf, non_mutable_uid=2642, uid=2642)
    factory.add_var(name='Qt', reference=enums.VarPowerFlowReferenceType.Qt, non_mutable_uid=2640, uid=2640)
    factory.add_var(name='Pf', reference=enums.VarPowerFlowReferenceType.Pf, non_mutable_uid=2643, uid=2643)
    factory.add_var(name='Pt', reference=enums.VarPowerFlowReferenceType.Pt, non_mutable_uid=2641, uid=2641)
    factory.add_var(name='m', reference=None, non_mutable_uid=2655, uid=2655)
    factory.add_var(name='phi', reference=None, non_mutable_uid=2654, uid=2654)
    factory.add_var(name='g', reference=None, non_mutable_uid=2659, uid=2659)
    factory.add_var(name='b', reference=None, non_mutable_uid=2658, uid=2658)
    factory.add_var(name='gFe', reference=None, non_mutable_uid=2657, uid=2657)
    factory.add_var(name='bmu', reference=None, non_mutable_uid=2656, uid=2656)
    factory.add_var(name='vtap_f', reference=None, non_mutable_uid=2653, uid=2653)
    factory.add_var(name='vtap_t', reference=None, non_mutable_uid=2652, uid=2652)
    factory.add_var(name='u', reference=None, non_mutable_uid=2651, uid=2651)
    factory.add_var(name='Vmf', reference=enums.VarPowerFlowReferenceType.Vmf, non_mutable_uid=2647, uid=2647)
    factory.add_var(name='Vaf', reference=enums.VarPowerFlowReferenceType.Vaf, non_mutable_uid=2646, uid=2646)
    factory.add_var(name='Vmt', reference=enums.VarPowerFlowReferenceType.Vmt, non_mutable_uid=2645, uid=2645)
    factory.add_var(name='Vat', reference=enums.VarPowerFlowReferenceType.Vat, non_mutable_uid=2644, uid=2644)
    factory.add_var(name='Vm', reference=enums.VarPowerFlowReferenceType.Vmf, non_mutable_uid=1282, uid=2173)
    factory.add_var(name='Va', reference=enums.VarPowerFlowReferenceType.Vaf, non_mutable_uid=1281, uid=2172)
    factory.add_var(name='Vm', reference=enums.VarPowerFlowReferenceType.Vmt, non_mutable_uid=1280, uid=2161)
    factory.add_var(name='Va', reference=enums.VarPowerFlowReferenceType.Vat, non_mutable_uid=1279, uid=2160)
    factory.add_var(name='Pf', reference=enums.VarPowerFlowReferenceType.Pf, non_mutable_uid=1278, uid=1278)
    factory.add_var(name='Qf', reference=enums.VarPowerFlowReferenceType.Qf, non_mutable_uid=1277, uid=1277)
    factory.add_var(name='Pt', reference=enums.VarPowerFlowReferenceType.Pt, non_mutable_uid=1276, uid=1276)
    factory.add_var(name='Qt', reference=enums.VarPowerFlowReferenceType.Qt, non_mutable_uid=1275, uid=1275)
    factory.add_var(name='g', reference=None, non_mutable_uid=1294, uid=1294)
    factory.add_var(name='b', reference=None, non_mutable_uid=1293, uid=1293)
    factory.add_var(name='gFe', reference=None, non_mutable_uid=1292, uid=1292)
    factory.add_var(name='bmu', reference=None, non_mutable_uid=1291, uid=1291)
    factory.add_var(name='m', reference=None, non_mutable_uid=1290, uid=1290)
    factory.add_var(name='phi', reference=None, non_mutable_uid=1289, uid=1289)
    factory.add_var(name='vtap_f', reference=None, non_mutable_uid=1288, uid=1288)
    factory.add_var(name='vtap_t', reference=None, non_mutable_uid=1287, uid=1287)
    factory.add_var(name='u', reference=None, non_mutable_uid=1286, uid=1286)
    factory.add_var(name='Vmf', reference=enums.VarPowerFlowReferenceType.Vmf, non_mutable_uid=2531, uid=2531)
    factory.add_var(name='Vaf', reference=enums.VarPowerFlowReferenceType.Vaf, non_mutable_uid=2530, uid=2530)
    factory.add_var(name='Vmt', reference=enums.VarPowerFlowReferenceType.Vmt, non_mutable_uid=2529, uid=2529)
    factory.add_var(name='Vat', reference=enums.VarPowerFlowReferenceType.Vat, non_mutable_uid=2528, uid=2528)
    factory.add_var(name='Qf', reference=enums.VarPowerFlowReferenceType.Qf, non_mutable_uid=2525, uid=2525)
    factory.add_var(name='Qt', reference=enums.VarPowerFlowReferenceType.Qt, non_mutable_uid=2524, uid=2524)
    factory.add_var(name='Pf', reference=enums.VarPowerFlowReferenceType.Pf, non_mutable_uid=2527, uid=2527)
    factory.add_var(name='Pt', reference=enums.VarPowerFlowReferenceType.Pt, non_mutable_uid=2526, uid=2526)
    factory.add_var(name='g', reference=None, non_mutable_uid=2541, uid=2541)
    factory.add_var(name='b', reference=None, non_mutable_uid=2540, uid=2540)
    factory.add_var(name='bsh', reference=None, non_mutable_uid=2539, uid=2539)
    factory.add_var(name='gsh', reference=None, non_mutable_uid=2538, uid=2538)
    factory.add_var(name='u', reference=None, non_mutable_uid=2535, uid=2535)
    factory.add_var(name='vtap_f', reference=None, non_mutable_uid=2537, uid=2537)
    factory.add_var(name='vtap_t', reference=None, non_mutable_uid=2536, uid=2536)
    factory.add_var(name='Vm', reference=enums.VarPowerFlowReferenceType.Vmf, non_mutable_uid=421, uid=2113)
    factory.add_var(name='Va', reference=enums.VarPowerFlowReferenceType.Vaf, non_mutable_uid=420, uid=2112)
    factory.add_var(name='Vm', reference=enums.VarPowerFlowReferenceType.Vmt, non_mutable_uid=419, uid=2185)
    factory.add_var(name='Va', reference=enums.VarPowerFlowReferenceType.Vat, non_mutable_uid=418, uid=2184)
    factory.add_var(name='Pf', reference=enums.VarPowerFlowReferenceType.Pf, non_mutable_uid=417, uid=417)
    factory.add_var(name='Pt', reference=enums.VarPowerFlowReferenceType.Pt, non_mutable_uid=416, uid=416)
    factory.add_var(name='Qf', reference=enums.VarPowerFlowReferenceType.Qf, non_mutable_uid=415, uid=415)
    factory.add_var(name='Qt', reference=enums.VarPowerFlowReferenceType.Qt, non_mutable_uid=414, uid=414)
    factory.add_var(name='g', reference=None, non_mutable_uid=431, uid=431)
    factory.add_var(name='b', reference=None, non_mutable_uid=430, uid=430)
    factory.add_var(name='bsh', reference=None, non_mutable_uid=429, uid=429)
    factory.add_var(name='gsh', reference=None, non_mutable_uid=428, uid=428)
    factory.add_var(name='vtap_f', reference=None, non_mutable_uid=427, uid=427)
    factory.add_var(name='vtap_t', reference=None, non_mutable_uid=426, uid=426)
    factory.add_var(name='u', reference=None, non_mutable_uid=425, uid=425)
    factory.add_var(name='Vmf', reference=enums.VarPowerFlowReferenceType.Vmf, non_mutable_uid=2415, uid=2415)
    factory.add_var(name='Vaf', reference=enums.VarPowerFlowReferenceType.Vaf, non_mutable_uid=2414, uid=2414)
    factory.add_var(name='Vmt', reference=enums.VarPowerFlowReferenceType.Vmt, non_mutable_uid=2413, uid=2413)
    factory.add_var(name='Vat', reference=enums.VarPowerFlowReferenceType.Vat, non_mutable_uid=2412, uid=2412)
    factory.add_var(name='Qf', reference=enums.VarPowerFlowReferenceType.Qf, non_mutable_uid=2409, uid=2409)
    factory.add_var(name='Qt', reference=enums.VarPowerFlowReferenceType.Qt, non_mutable_uid=2408, uid=2408)
    factory.add_var(name='Pf', reference=enums.VarPowerFlowReferenceType.Pf, non_mutable_uid=2411, uid=2411)
    factory.add_var(name='Pt', reference=enums.VarPowerFlowReferenceType.Pt, non_mutable_uid=2410, uid=2410)
    factory.add_var(name='g', reference=None, non_mutable_uid=2425, uid=2425)
    factory.add_var(name='b', reference=None, non_mutable_uid=2424, uid=2424)
    factory.add_var(name='bsh', reference=None, non_mutable_uid=2423, uid=2423)
    factory.add_var(name='gsh', reference=None, non_mutable_uid=2422, uid=2422)
    factory.add_var(name='u', reference=None, non_mutable_uid=2419, uid=2419)
    factory.add_var(name='vtap_f', reference=None, non_mutable_uid=2421, uid=2421)
    factory.add_var(name='vtap_t', reference=None, non_mutable_uid=2420, uid=2420)
    factory.add_var(name='Vm', reference=enums.VarPowerFlowReferenceType.Vmf, non_mutable_uid=298, uid=2137)
    factory.add_var(name='Va', reference=enums.VarPowerFlowReferenceType.Vaf, non_mutable_uid=297, uid=2136)
    factory.add_var(name='Vm', reference=enums.VarPowerFlowReferenceType.Vmt, non_mutable_uid=296, uid=2119)
    factory.add_var(name='Va', reference=enums.VarPowerFlowReferenceType.Vat, non_mutable_uid=295, uid=2118)
    factory.add_var(name='Pf', reference=enums.VarPowerFlowReferenceType.Pf, non_mutable_uid=294, uid=294)
    factory.add_var(name='Pt', reference=enums.VarPowerFlowReferenceType.Pt, non_mutable_uid=293, uid=293)
    factory.add_var(name='Qf', reference=enums.VarPowerFlowReferenceType.Qf, non_mutable_uid=292, uid=292)
    factory.add_var(name='Qt', reference=enums.VarPowerFlowReferenceType.Qt, non_mutable_uid=291, uid=291)
    factory.add_var(name='g', reference=None, non_mutable_uid=308, uid=308)
    factory.add_var(name='b', reference=None, non_mutable_uid=307, uid=307)
    factory.add_var(name='bsh', reference=None, non_mutable_uid=306, uid=306)
    factory.add_var(name='gsh', reference=None, non_mutable_uid=305, uid=305)
    factory.add_var(name='vtap_f', reference=None, non_mutable_uid=304, uid=304)
    factory.add_var(name='vtap_t', reference=None, non_mutable_uid=303, uid=303)
    factory.add_var(name='u', reference=None, non_mutable_uid=302, uid=302)
    factory.add_var(name='Vmf', reference=enums.VarPowerFlowReferenceType.Vmf, non_mutable_uid=2376, uid=2376)
    factory.add_var(name='Vaf', reference=enums.VarPowerFlowReferenceType.Vaf, non_mutable_uid=2375, uid=2375)
    factory.add_var(name='Vmt', reference=enums.VarPowerFlowReferenceType.Vmt, non_mutable_uid=2374, uid=2374)
    factory.add_var(name='Vat', reference=enums.VarPowerFlowReferenceType.Vat, non_mutable_uid=2373, uid=2373)
    factory.add_var(name='Pf', reference=enums.VarPowerFlowReferenceType.Pf, non_mutable_uid=2372, uid=2372)
    factory.add_var(name='Pt', reference=enums.VarPowerFlowReferenceType.Pt, non_mutable_uid=2371, uid=2371)
    factory.add_var(name='Qf', reference=enums.VarPowerFlowReferenceType.Qf, non_mutable_uid=2370, uid=2370)
    factory.add_var(name='Qt', reference=enums.VarPowerFlowReferenceType.Qt, non_mutable_uid=2369, uid=2369)
    factory.add_var(name='u', reference=None, non_mutable_uid=2382, uid=2382)
    factory.add_var(name='c_topology', reference=enums.VarPowerFlowReferenceType.topology_constraint_status, non_mutable_uid=2378, uid=2378)
    factory.add_var(name='Vm', reference=enums.VarPowerFlowReferenceType.Vmf, non_mutable_uid=9, uid=2191)
    factory.add_var(name='Va', reference=enums.VarPowerFlowReferenceType.Vaf, non_mutable_uid=8, uid=2190)
    factory.add_var(name='Vm', reference=enums.VarPowerFlowReferenceType.Vmt, non_mutable_uid=7, uid=2125)
    factory.add_var(name='Va', reference=enums.VarPowerFlowReferenceType.Vat, non_mutable_uid=6, uid=2124)
    factory.add_var(name='Pf', reference=enums.VarPowerFlowReferenceType.Pf, non_mutable_uid=5, uid=5)
    factory.add_var(name='Pt', reference=enums.VarPowerFlowReferenceType.Pt, non_mutable_uid=4, uid=4)
    factory.add_var(name='Qf', reference=enums.VarPowerFlowReferenceType.Qf, non_mutable_uid=3, uid=3)
    factory.add_var(name='Qt', reference=enums.VarPowerFlowReferenceType.Qt, non_mutable_uid=2, uid=2)
    factory.add_var(name='c_topology', reference=enums.VarPowerFlowReferenceType.topology_constraint_status, non_mutable_uid=11, uid=11)
    factory.add_var(name='u', reference=None, non_mutable_uid=15, uid=15)
    factory.add_var(name='Vm', reference=enums.VarPowerFlowReferenceType.Vm, non_mutable_uid=2355, uid=2355)
    factory.add_var(name='Va', reference=enums.VarPowerFlowReferenceType.Va, non_mutable_uid=2354, uid=2354)
    factory.add_var(name='P', reference=enums.VarPowerFlowReferenceType.P, non_mutable_uid=2353, uid=2353)
    factory.add_var(name='Q', reference=enums.VarPowerFlowReferenceType.Q, non_mutable_uid=2352, uid=2352)
    factory.add_var(name='P0', reference=None, non_mutable_uid=2358, uid=2358)
    factory.add_var(name='Q0', reference=None, non_mutable_uid=2357, uid=2357)
    factory.add_var(name='V0', reference=None, non_mutable_uid=2356, uid=2356)
    factory.add_var(name='P', reference=enums.VarPowerFlowReferenceType.P, non_mutable_uid=2094, uid=2094)
    factory.add_var(name='Q', reference=enums.VarPowerFlowReferenceType.Q, non_mutable_uid=2093, uid=2093)
    factory.add_var(name='Vm', reference=enums.VarPowerFlowReferenceType.Vm, non_mutable_uid=2096, uid=2167)
    factory.add_var(name='Va', reference=enums.VarPowerFlowReferenceType.Va, non_mutable_uid=2095, uid=2166)
    factory.add_var(name='P0', reference=None, non_mutable_uid=2099, uid=2099)
    factory.add_var(name='Q0', reference=None, non_mutable_uid=2098, uid=2098)
    factory.add_var(name='V0', reference=None, non_mutable_uid=2097, uid=2097)
    factory.add_var(name='Vm', reference=enums.VarPowerFlowReferenceType.Vm, non_mutable_uid=2338, uid=2338)
    factory.add_var(name='Va', reference=enums.VarPowerFlowReferenceType.Va, non_mutable_uid=2337, uid=2337)
    factory.add_var(name='P', reference=enums.VarPowerFlowReferenceType.P, non_mutable_uid=2336, uid=2336)
    factory.add_var(name='Q', reference=enums.VarPowerFlowReferenceType.Q, non_mutable_uid=2335, uid=2335)
    factory.add_var(name='P0', reference=None, non_mutable_uid=2341, uid=2341)
    factory.add_var(name='Q0', reference=None, non_mutable_uid=2340, uid=2340)
    factory.add_var(name='V0', reference=None, non_mutable_uid=2339, uid=2339)
    factory.add_var(name='P', reference=enums.VarPowerFlowReferenceType.P, non_mutable_uid=2075, uid=2075)
    factory.add_var(name='Q', reference=enums.VarPowerFlowReferenceType.Q, non_mutable_uid=2074, uid=2074)
    factory.add_var(name='Vm', reference=enums.VarPowerFlowReferenceType.Vm, non_mutable_uid=2077, uid=2161)
    factory.add_var(name='Va', reference=enums.VarPowerFlowReferenceType.Va, non_mutable_uid=2076, uid=2160)
    factory.add_var(name='P0', reference=None, non_mutable_uid=2080, uid=2080)
    factory.add_var(name='Q0', reference=None, non_mutable_uid=2079, uid=2079)
    factory.add_var(name='V0', reference=None, non_mutable_uid=2078, uid=2078)
    factory.add_var(name='Vm', reference=enums.VarPowerFlowReferenceType.Vm, non_mutable_uid=2246, uid=2246)
    factory.add_var(name='Va', reference=enums.VarPowerFlowReferenceType.Va, non_mutable_uid=2245, uid=2245)
    factory.add_var(name='P', reference=enums.VarPowerFlowReferenceType.P, non_mutable_uid=2244, uid=2244)
    factory.add_var(name='Q', reference=enums.VarPowerFlowReferenceType.Q, non_mutable_uid=2243, uid=2243)
    factory.add_var(name='Vg0', reference=None, non_mutable_uid=2258, uid=2258)
    factory.add_var(name='Ag0', reference=None, non_mutable_uid=2257, uid=2257)
    factory.add_var(name='Pmax_G', reference=None, non_mutable_uid=2256, uid=2256)
    factory.add_var(name='Pmin_G', reference=None, non_mutable_uid=2254, uid=2254)
    factory.add_var(name='Qmax_G', reference=None, non_mutable_uid=2252, uid=2252)
    factory.add_var(name='Qmin_G', reference=None, non_mutable_uid=2250, uid=2250)
    factory.add_var(name='Vm', reference=enums.VarPowerFlowReferenceType.Vm, non_mutable_uid=1932, uid=2113)
    factory.add_var(name='Va', reference=enums.VarPowerFlowReferenceType.Va, non_mutable_uid=1931, uid=2112)
    factory.add_var(name='P', reference=enums.VarPowerFlowReferenceType.P, non_mutable_uid=1930, uid=1930)
    factory.add_var(name='Q', reference=enums.VarPowerFlowReferenceType.Q, non_mutable_uid=1929, uid=1929)
    factory.add_var(name='Vg0', reference=None, non_mutable_uid=1944, uid=1944)
    factory.add_var(name='Ag0', reference=None, non_mutable_uid=1943, uid=1943)
    factory.add_var(name='Pmax_G', reference=None, non_mutable_uid=1942, uid=1942)
    factory.add_var(name='Pmin_G', reference=None, non_mutable_uid=1940, uid=1940)
    factory.add_var(name='Qmax_G', reference=None, non_mutable_uid=1938, uid=1938)
    factory.add_var(name='Qmin_G', reference=None, non_mutable_uid=1936, uid=1936)
    factory.add_var(name='Vm', reference=enums.VarPowerFlowReferenceType.Vm, non_mutable_uid=2220, uid=2220)
    factory.add_var(name='Va', reference=enums.VarPowerFlowReferenceType.Va, non_mutable_uid=2219, uid=2219)
    factory.add_var(name='P', reference=None, non_mutable_uid=2226, uid=2226)
    factory.add_var(name='Q', reference=None, non_mutable_uid=2225, uid=2225)
    factory.add_var(name='g', reference=None, non_mutable_uid=2224, uid=2224)
    factory.add_var(name='b', reference=None, non_mutable_uid=2222, uid=2222)
    factory.add_var(name='P', reference=None, non_mutable_uid=2054, uid=2054)
    factory.add_var(name='Q', reference=None, non_mutable_uid=2053, uid=2053)
    factory.add_var(name='Vm', reference=enums.VarPowerFlowReferenceType.Vm, non_mutable_uid=2048, uid=2137)
    factory.add_var(name='Va', reference=enums.VarPowerFlowReferenceType.Va, non_mutable_uid=2047, uid=2136)
    factory.add_var(name='g', reference=None, non_mutable_uid=2052, uid=2052)
    factory.add_var(name='b', reference=None, non_mutable_uid=2050, uid=2050)
    factory.add_var(name='Vm', reference=enums.VarPowerFlowReferenceType.Vm, non_mutable_uid=2196, uid=2196)
    factory.add_var(name='Va', reference=enums.VarPowerFlowReferenceType.Va, non_mutable_uid=2195, uid=2195)
    factory.add_var(name='P', reference=None, non_mutable_uid=2202, uid=2202)
    factory.add_var(name='Q', reference=None, non_mutable_uid=2201, uid=2201)
    factory.add_var(name='g', reference=None, non_mutable_uid=2200, uid=2200)
    factory.add_var(name='b', reference=None, non_mutable_uid=2198, uid=2198)
    factory.add_var(name='P', reference=None, non_mutable_uid=2029, uid=2029)
    factory.add_var(name='Q', reference=None, non_mutable_uid=2028, uid=2028)
    factory.add_var(name='Vm', reference=enums.VarPowerFlowReferenceType.Vm, non_mutable_uid=2023, uid=2137)
    factory.add_var(name='Va', reference=enums.VarPowerFlowReferenceType.Va, non_mutable_uid=2022, uid=2136)
    factory.add_var(name='g', reference=None, non_mutable_uid=2027, uid=2027)
    factory.add_var(name='b', reference=None, non_mutable_uid=2025, uid=2025)
    factory.add_var(name='Es_dg0', reference=None, non_mutable_uid=3981, uid=5753)
    factory.add_var(name='Es_qg0', reference=None, non_mutable_uid=3980, uid=5752)
    factory.add_var(name='sinwt', reference=None, non_mutable_uid=3979, uid=4430)
    factory.add_var(name='coswt', reference=None, non_mutable_uid=3978, uid=4429)
    # Derivative identities point to the exact state objects above.
    factory.add_diff_var(name='d_Kp+Ki/s__x', reference=None, non_mutable_uid=6608, uid=6608, base_var=factory.get_vars_dict()[6561])
    factory.add_diff_var(name='d_1/s__x', reference=None, non_mutable_uid=6627, uid=6627, base_var=factory.get_vars_dict()[6541])
    factory.add_diff_var(name='d_1/(1+sT)__x', reference=None, non_mutable_uid=6630, uid=6630, base_var=factory.get_vars_dict()[6547])
    factory.add_diff_var(name='d_LPF__x', reference=None, non_mutable_uid=6484, uid=6484, base_var=factory.get_vars_dict()[6428])
    factory.add_diff_var(name='d_LPF__x', reference=None, non_mutable_uid=6497, uid=6497, base_var=factory.get_vars_dict()[6427])
    factory.add_diff_var(name='d_LPF__x', reference=None, non_mutable_uid=6458, uid=6458, base_var=factory.get_vars_dict()[6426])
    factory.add_diff_var(name='d_LPF__x', reference=None, non_mutable_uid=6471, uid=6471, base_var=factory.get_vars_dict()[6425])
    factory.add_diff_var(name='d_LPF__x', reference=None, non_mutable_uid=6384, uid=6384, base_var=factory.get_vars_dict()[6328])
    factory.add_diff_var(name='d_LPF__x', reference=None, non_mutable_uid=6397, uid=6397, base_var=factory.get_vars_dict()[6327])
    factory.add_diff_var(name='d_LPF__x', reference=None, non_mutable_uid=6358, uid=6358, base_var=factory.get_vars_dict()[6326])
    factory.add_diff_var(name='d_LPF__x', reference=None, non_mutable_uid=6371, uid=6371, base_var=factory.get_vars_dict()[6325])
    factory.add_diff_var(name='d_LPF__x', reference=None, non_mutable_uid=6284, uid=6284, base_var=factory.get_vars_dict()[6228])
    factory.add_diff_var(name='d_LPF__x', reference=None, non_mutable_uid=6297, uid=6297, base_var=factory.get_vars_dict()[6227])
    factory.add_diff_var(name='d_LPF__x', reference=None, non_mutable_uid=6258, uid=6258, base_var=factory.get_vars_dict()[6226])
    factory.add_diff_var(name='d_LPF__x', reference=None, non_mutable_uid=6271, uid=6271, base_var=factory.get_vars_dict()[6225])
    factory.add_diff_var(name='d_LPF__x', reference=None, non_mutable_uid=6184, uid=6184, base_var=factory.get_vars_dict()[6126])
    factory.add_diff_var(name='d_LPF__x', reference=None, non_mutable_uid=6197, uid=6197, base_var=factory.get_vars_dict()[6125])
    factory.add_diff_var(name='d_LPF__x', reference=None, non_mutable_uid=6156, uid=6156, base_var=factory.get_vars_dict()[6124])
    factory.add_diff_var(name='d_LPF__x', reference=None, non_mutable_uid=6171, uid=6171, base_var=factory.get_vars_dict()[6123])
    factory.add_diff_var(name='d_Kp+Ki/s__x', reference=None, non_mutable_uid=6023, uid=6023, base_var=factory.get_vars_dict()[5833])
    factory.add_diff_var(name='d_Kp+Ki/s__x', reference=None, non_mutable_uid=6015, uid=6015, base_var=factory.get_vars_dict()[5831])
    factory.add_diff_var(name='d_1/s__x', reference=None, non_mutable_uid=6082, uid=6082, base_var=factory.get_vars_dict()[5829])
    factory.add_diff_var(name='d_1/s__x', reference=None, non_mutable_uid=6080, uid=6080, base_var=factory.get_vars_dict()[5827])
    factory.add_diff_var(name='d_Kp+Ki/s__x', reference=None, non_mutable_uid=5677, uid=5677, base_var=factory.get_vars_dict()[5581])
    factory.add_diff_var(name='d_Kp+Ki/s__x', reference=None, non_mutable_uid=5670, uid=5670, base_var=factory.get_vars_dict()[5579])
    factory.add_diff_var(name='d_1/(1+sT)__x', reference=None, non_mutable_uid=5732, uid=5732, base_var=factory.get_vars_dict()[5577])
    factory.add_diff_var(name='d_1/(1+sT)__x', reference=None, non_mutable_uid=5716, uid=5716, base_var=factory.get_vars_dict()[5575])
    factory.add_diff_var(name='d_1/s__x', reference=None, non_mutable_uid=5441, uid=5441, base_var=factory.get_vars_dict()[5414])
    factory.add_diff_var(name='d_FRT__x', reference=None, non_mutable_uid=5263, uid=5263, base_var=factory.get_vars_dict()[5233])
    factory.add_diff_var(name='d_Kp+Ki/s__x', reference=None, non_mutable_uid=4735, uid=4735, base_var=factory.get_vars_dict()[4707])
    factory.add_diff_var(name='d_FRT__x', reference=None, non_mutable_uid=4619, uid=4619, base_var=factory.get_vars_dict()[4589])
    # None constants below intentionally await their device API mapping.
    factory.add_const(value=5, uid=6944)
    factory.add_const(value=-12, uid=6943)
    factory.add_const(value=0.03, uid=6942)
    factory.add_const(value=0.0, uid=6941)
    factory.add_const(value=1.0, uid=6940)
    factory.add_const(value=1.0, uid=6939)
    factory.add_const(value=1, uid=6931)
    factory.add_const(value=5, uid=191)
    factory.add_const(value=-12, uid=190)
    factory.add_const(value=0.03, uid=189)
    factory.add_const(value=0.0, uid=188)
    factory.add_const(value=1.0, uid=187)
    factory.add_const(value=1.0, uid=186)
    factory.add_const(value=2, uid=288)
    factory.add_const(value=2, uid=286)
    factory.add_const(value=1.5707963267948966, uid=272)
    factory.add_const(value=2, uid=264)
    factory.add_const(value=2, uid=262)
    factory.add_const(value=1.5707963267948966, uid=248)
    factory.add_const(value=2, uid=240)
    factory.add_const(value=2, uid=237)
    factory.add_const(value=1.5707963267948966, uid=223)
    factory.add_const(value=2, uid=215)
    factory.add_const(value=2, uid=212)
    factory.add_const(value=1.5707963267948966, uid=198)
    factory.add_const(value=1, uid=178)
    factory.add_const(value=5, uid=6828)
    factory.add_const(value=-12, uid=6827)
    factory.add_const(value=0.03, uid=6826)
    factory.add_const(value=0.0, uid=6825)
    factory.add_const(value=1.0, uid=6824)
    factory.add_const(value=1.0, uid=6823)
    factory.add_const(value=1, uid=6815)
    factory.add_const(value=5, uid=68)
    factory.add_const(value=-12, uid=67)
    factory.add_const(value=0.03, uid=66)
    factory.add_const(value=0.0, uid=65)
    factory.add_const(value=1.0, uid=64)
    factory.add_const(value=1.0, uid=63)
    factory.add_const(value=2, uid=165)
    factory.add_const(value=2, uid=163)
    factory.add_const(value=1.5707963267948966, uid=149)
    factory.add_const(value=2, uid=141)
    factory.add_const(value=2, uid=139)
    factory.add_const(value=1.5707963267948966, uid=125)
    factory.add_const(value=2, uid=117)
    factory.add_const(value=2, uid=114)
    factory.add_const(value=1.5707963267948966, uid=100)
    factory.add_const(value=2, uid=92)
    factory.add_const(value=2, uid=89)
    factory.add_const(value=1.5707963267948966, uid=75)
    factory.add_const(value=1, uid=55)
    factory.add_const(value=1.67, uid=6804)
    factory.add_const(value=1.67, uid=6795)
    factory.add_const(value=1.67, uid=6786)
    factory.add_const(value=1.67, uid=6783)
    factory.add_const(value=0.0, uid=6774)
    factory.add_const(value=0.0, uid=6771)
    factory.add_const(value=0.0, uid=6767)
    factory.add_const(value=0.0, uid=6764)
    factory.add_const(value=1.67, uid=6706)
    factory.add_const(value=1.67, uid=6704)
    factory.add_const(value=1.67, uid=6658)
    factory.add_const(value=1.67, uid=6649)
    factory.add_const(value=0.0, uid=6682)
    factory.add_const(value=0.0, uid=6673)
    factory.add_const(value=0.0, uid=6663)
    factory.add_const(value=0.0, uid=6653)
    factory.add_const(value=0.0, uid=6562)
    factory.add_const(value=0.0, uid=6560)
    factory.add_const(value=1.0, uid=6554)
    factory.add_const(value=1e-06, uid=6552)
    factory.add_const(value=0.0, uid=6546)
    factory.add_const(value=1.0, uid=6545)
    factory.add_const(value=1.0, uid=6543)
    factory.add_const(value=0.0, uid=6540)
    factory.add_const(value=0.0, uid=6539)
    factory.add_const(value=0.0, uid=6538)
    factory.add_const(value=1.0, uid=6537)
    factory.add_const(value=40.0, uid=6535)
    factory.add_const(value=800.0, uid=6533)
    factory.add_const(value=60.0, uid=6531)
    factory.add_const(value=1.0, uid=6529)
    factory.add_const(value=7.5e-05, uid=6527)
    factory.add_const(value=1.0, uid=6638)
    factory.add_const(value=1e-06, uid=6636)
    factory.add_const(value=0.0, uid=6632)
    factory.add_const(value=6.283185307179586, uid=6626)
    factory.add_const(value=6.283185307179586, uid=6598)
    factory.add_const(value=0.0, uid=6588)
    factory.add_const(value=1.0, uid=6587)
    factory.add_const(value=1.0, uid=6584)
    factory.add_const(value=1.0, uid=6122)
    factory.add_const(value=0.0, uid=6121)
    factory.add_const(value=0.0, uid=6120)
    factory.add_const(value=0.0, uid=6119)
    factory.add_const(value=0.0, uid=6118)
    factory.add_const(value=0.0, uid=6117)
    factory.add_const(value=1.0, uid=6423)
    factory.add_const(value=7.5e-05, uid=6421)
    factory.add_const(value=0.0, uid=6111)
    factory.add_const(value=0.0, uid=6109)
    factory.add_const(value=0.0, uid=6107)
    factory.add_const(value=0.0, uid=6105)
    factory.add_const(value=1.0, uid=6163)
    factory.add_const(value=1e-06, uid=6161)
    factory.add_const(value=1.0, uid=6323)
    factory.add_const(value=7.5e-05, uid=6321)
    factory.add_const(value=1.0, uid=6223)
    factory.add_const(value=7.5e-05, uid=6221)
    factory.add_const(value=1.0, uid=6115)
    factory.add_const(value=7.5e-05, uid=6113)
    factory.add_const(value=0.0, uid=5832)
    factory.add_const(value=0.0, uid=5830)
    factory.add_const(value=0.0, uid=5828)
    factory.add_const(value=0.0, uid=5826)
    factory.add_const(value=0.8, uid=5825)
    factory.add_const(value=0.35, uid=5824)
    factory.add_const(value=0.2, uid=5821)
    factory.add_const(value=0.888889, uid=5819)
    factory.add_const(value=2.9, uid=5817)
    factory.add_const(value=3.06, uid=5815)
    factory.add_const(value=376.9911, uid=5813)
    factory.add_const(value=0.016, uid=5811)
    factory.add_const(value=166666666.666667, uid=5809)
    factory.add_const(value=-0.2, uid=5807)
    factory.add_const(value=0.2, uid=5805)
    factory.add_const(value=-0.1, uid=5803)
    factory.add_const(value=0.0, uid=6085)
    factory.add_const(value=0.0, uid=5941)
    factory.add_const(value=1.0, uid=5940)
    factory.add_const(value=-1.0, uid=5937)
    factory.add_const(value=0.0, uid=5932)
    factory.add_const(value=1.0, uid=5931)
    factory.add_const(value=-1.0, uid=5928)
    factory.add_const(value=0.0, uid=5923)
    factory.add_const(value=-1.0, uid=5922)
    factory.add_const(value=1.0, uid=5919)
    factory.add_const(value=0.0, uid=5913)
    factory.add_const(value=-1.0, uid=5912)
    factory.add_const(value=1.0, uid=5909)
    factory.add_const(value=0.0, uid=5903)
    factory.add_const(value=1.0, uid=5902)
    factory.add_const(value=1.0, uid=5899)
    factory.add_const(value=0.0, uid=5892)
    factory.add_const(value=1.0, uid=5891)
    factory.add_const(value=1.0, uid=5888)
    factory.add_const(value=-1.0, uid=5844)
    factory.add_const(value=0.0, uid=5580)
    factory.add_const(value=0.0, uid=5578)
    factory.add_const(value=0.0, uid=5576)
    factory.add_const(value=0.0, uid=5574)
    factory.add_const(value=1.0, uid=5573)
    factory.add_const(value=0.0, uid=5572)
    factory.add_const(value=1.0, uid=5570)
    factory.add_const(value=10.0, uid=5568)
    factory.add_const(value=0.26525823848649, uid=5566)
    factory.add_const(value=0.3, uid=5564)
    factory.add_const(value=0.003, uid=5562)
    factory.add_const(value=166666666.666667, uid=5560)
    factory.add_const(value=0.8, uid=5558)
    factory.add_const(value=0.2, uid=5556)
    factory.add_const(value=-0.15, uid=5554)
    factory.add_const(value=0.0, uid=5552)
    factory.add_const(value=0.0, uid=5747)
    factory.add_const(value=1.0, uid=5745)
    factory.add_const(value=1.0, uid=5724)
    factory.add_const(value=1e-06, uid=5722)
    factory.add_const(value=0.0, uid=5718)
    factory.add_const(value=1.0, uid=5697)
    factory.add_const(value=1e-06, uid=5695)
    factory.add_const(value=0.0, uid=5642)
    factory.add_const(value=1.0, uid=5641)
    factory.add_const(value=-1.0, uid=5638)
    factory.add_const(value=0.0, uid=5633)
    factory.add_const(value=1.0, uid=5632)
    factory.add_const(value=-1.0, uid=5629)
    factory.add_const(value=0.0, uid=5624)
    factory.add_const(value=-1.0, uid=5623)
    factory.add_const(value=1.0, uid=5620)
    factory.add_const(value=0.0, uid=5616)
    factory.add_const(value=-1.0, uid=5615)
    factory.add_const(value=1.0, uid=5612)
    factory.add_const(value=-1.0, uid=5601)
    factory.add_const(value=0.0, uid=5585)
    factory.add_const(value=1150.0, uid=5413)
    factory.add_const(value=1150.0, uid=5412)
    factory.add_const(value=23420000.0, uid=5411)
    factory.add_const(value=23420000.0, uid=5409)
    factory.add_const(value=0.01260239445494, uid=5406)
    factory.add_const(value=100.0, uid=5404)
    factory.add_const(value=1e-06, uid=5403)
    factory.add_const(value=0.0, uid=5490)
    factory.add_const(value=1.0, uid=5488)
    factory.add_const(value=1.0, uid=5486)
    factory.add_const(value=1.0, uid=5484)
    factory.add_const(value=1.0, uid=5475)
    factory.add_const(value=1e-06, uid=5473)
    factory.add_const(value=0.0, uid=5466)
    factory.add_const(value=0.0, uid=5465)
    factory.add_const(value=1, uid=5432)
    factory.add_const(value=0.0, uid=5423)
    factory.add_const(value=-1.0, uid=5422)
    factory.add_const(value=1.0, uid=5419)
    factory.add_const(value=1.0, uid=5347)
    factory.add_const(value=0.0, uid=5346)
    factory.add_const(value=1.0, uid=5344)
    factory.add_const(value=0.9, uid=5342)
    factory.add_const(value=-0.2, uid=5340)
    factory.add_const(value=3.08, uid=5338)
    factory.add_const(value=2.9, uid=5336)
    factory.add_const(value=1.0, uid=5393)
    factory.add_const(value=1.0, uid=5375)
    factory.add_const(value=1e-06, uid=5373)
    factory.add_const(value=0.0, uid=5358)
    factory.add_const(value=1.0, uid=5357)
    factory.add_const(value=-1.0, uid=5354)
    factory.add_const(value=1.0, uid=5178)
    factory.add_const(value=2.0, uid=5176)
    factory.add_const(value=3.08, uid=5174)
    factory.add_const(value=2.9, uid=5172)
    factory.add_const(value=0.25, uid=5170)
    factory.add_const(value=0.125, uid=5168)
    factory.add_const(value=1.0, uid=5166)
    factory.add_const(value=0.0, uid=5327)
    factory.add_const(value=1.0, uid=5325)
    factory.add_const(value=1.0, uid=5323)
    factory.add_const(value=1.0, uid=5321)
    factory.add_const(value=1.0, uid=5312)
    factory.add_const(value=1e-06, uid=5310)
    factory.add_const(value=0.0, uid=5303)
    factory.add_const(value=0.0, uid=5302)
    factory.add_const(value=1.0, uid=5278)
    factory.add_const(value=1.0, uid=5277)
    factory.add_const(value=1.0, uid=5273)
    factory.add_const(value=0.0, uid=5271)
    factory.add_const(value=0.5, uid=5267)
    factory.add_const(value=0.0, uid=5262)
    factory.add_const(value=0.0, uid=5261)
    factory.add_const(value=0.0, uid=5260)
    factory.add_const(value=0.0, uid=5259)
    factory.add_const(value=1.0, uid=5216)
    factory.add_const(value=1e-06, uid=5214)
    factory.add_const(value=0.0, uid=5200)
    factory.add_const(value=1.0, uid=5199)
    factory.add_const(value=-1.0, uid=5196)
    factory.add_const(value=0.0, uid=5189)
    factory.add_const(value=-1.0, uid=5188)
    factory.add_const(value=-1.0, uid=5185)
    factory.add_const(value=0.0, uid=4997)
    factory.add_const(value=0.8, uid=4996)
    factory.add_const(value=0.8, uid=4995)
    factory.add_const(value=0.35, uid=4994)
    factory.add_const(value=0.35, uid=4992)
    factory.add_const(value=1.2, uid=4989)
    factory.add_const(value=0.0, uid=4987)
    factory.add_const(value=1.2, uid=4986)
    factory.add_const(value=2.0, uid=4985)
    factory.add_const(value=0.0, uid=5110)
    factory.add_const(value=0.0, uid=5095)
    factory.add_const(value=0.0, uid=5081)
    factory.add_const(value=-1.0, uid=5080)
    factory.add_const(value=1.0, uid=5077)
    factory.add_const(value=0.0, uid=5072)
    factory.add_const(value=-1.0, uid=5071)
    factory.add_const(value=1.0, uid=5068)
    factory.add_const(value=1.0, uid=5056)
    factory.add_const(value=0.5, uid=5055)
    factory.add_const(value=1.0, uid=5040)
    factory.add_const(value=0.5, uid=5039)
    factory.add_const(value=1.0, uid=5022)
    factory.add_const(value=0.5, uid=5021)
    factory.add_const(value=0.14, uid=4823)
    factory.add_const(value=0.0, uid=4821)
    factory.add_const(value=0.0, uid=4820)
    factory.add_const(value=0.0, uid=4819)
    factory.add_const(value=0.6, uid=4817)
    factory.add_const(value=0.6, uid=4816)
    factory.add_const(value=0.25, uid=4815)
    factory.add_const(value=0.0, uid=4911)
    factory.add_const(value=0.0, uid=4889)
    factory.add_const(value=-1.0, uid=4888)
    factory.add_const(value=1.0, uid=4885)
    factory.add_const(value=0.0, uid=4880)
    factory.add_const(value=-1.0, uid=4879)
    factory.add_const(value=1.0, uid=4876)
    factory.add_const(value=1.0, uid=4864)
    factory.add_const(value=0.5, uid=4863)
    factory.add_const(value=1.0, uid=4848)
    factory.add_const(value=0.5, uid=4847)
    factory.add_const(value=0.0, uid=4706)
    factory.add_const(value=1150.0, uid=4705)
    factory.add_const(value=0.9, uid=4704)
    factory.add_const(value=1150.0, uid=4702)
    factory.add_const(value=0.6, uid=4700)
    factory.add_const(value=2.0, uid=4698)
    factory.add_const(value=100.0, uid=4696)
    factory.add_const(value=0.0, uid=4790)
    factory.add_const(value=1.0, uid=4788)
    factory.add_const(value=1.0, uid=4786)
    factory.add_const(value=1.0, uid=4784)
    factory.add_const(value=1.0, uid=4775)
    factory.add_const(value=1e-06, uid=4773)
    factory.add_const(value=0.0, uid=4766)
    factory.add_const(value=0.0, uid=4765)
    factory.add_const(value=0.0, uid=4717)
    factory.add_const(value=1.0, uid=4716)
    factory.add_const(value=-1.0, uid=4713)
    factory.add_const(value=1.0, uid=4503)
    factory.add_const(value=2.0, uid=4501)
    factory.add_const(value=2.9, uid=4499)
    factory.add_const(value=3.08, uid=4497)
    factory.add_const(value=0.25, uid=4495)
    factory.add_const(value=0.125, uid=4493)
    factory.add_const(value=1.0, uid=4491)
    factory.add_const(value=0.0, uid=4686)
    factory.add_const(value=1.0, uid=4684)
    factory.add_const(value=1.0, uid=4682)
    factory.add_const(value=1.0, uid=4680)
    factory.add_const(value=1.0, uid=4671)
    factory.add_const(value=1e-06, uid=4669)
    factory.add_const(value=0.0, uid=4662)
    factory.add_const(value=0.0, uid=4661)
    factory.add_const(value=1.2, uid=4637)
    factory.add_const(value=1.0, uid=4634)
    factory.add_const(value=1.0, uid=4633)
    factory.add_const(value=1.0, uid=4629)
    factory.add_const(value=0.0, uid=4627)
    factory.add_const(value=0.5, uid=4623)
    factory.add_const(value=0.0, uid=4618)
    factory.add_const(value=0.0, uid=4617)
    factory.add_const(value=0.0, uid=4616)
    factory.add_const(value=0.0, uid=4615)
    factory.add_const(value=1.0, uid=4572)
    factory.add_const(value=1e-06, uid=4570)
    factory.add_const(value=1.0, uid=4560)
    factory.add_const(value=0.0, uid=4539)
    factory.add_const(value=0.3, uid=4538)
    factory.add_const(value=0.0, uid=4545)
    factory.add_const(value=0.0, uid=4530)
    factory.add_const(value=1.0, uid=4529)
    factory.add_const(value=-1.0, uid=4526)
    factory.add_const(value=0.0, uid=4519)
    factory.add_const(value=1.0, uid=4518)
    factory.add_const(value=1.0, uid=4515)
    factory.add_const(value=-1.0, uid=4512)
    factory.add_const(value=1.0, uid=4441)
    factory.add_const(value=1.0, uid=4440)
    factory.add_const(value=0.0, uid=4461)
    factory.add_const(value=1.0, uid=4460)
    factory.add_const(value=1.0, uid=4457)
    factory.add_const(value=0.0, uid=4451)
    factory.add_const(value=1.0, uid=4450)
    factory.add_const(value=1.0, uid=4447)
    factory.add_const(value=0.5999880002400572, uid=4380)
    factory.add_const(value=1e-09, uid=4371)
    factory.add_const(value=0.5999880002400572, uid=4367)
    factory.add_const(value=1e-09, uid=4354)
    factory.add_const(value=0.5999880002400572, uid=4298)
    factory.add_const(value=1e-09, uid=4289)
    factory.add_const(value=0.5999880002400572, uid=4285)
    factory.add_const(value=1e-09, uid=4272)
    factory.add_const(value=1.67, uid=4191)
    factory.add_const(value=1.67, uid=4182)
    factory.add_const(value=1.67, uid=4173)
    factory.add_const(value=1.67, uid=4170)
    factory.add_const(value=0.0, uid=4161)
    factory.add_const(value=0.0, uid=4158)
    factory.add_const(value=0.0, uid=4154)
    factory.add_const(value=0.0, uid=4151)
    factory.add_const(value=1.67, uid=4093)
    factory.add_const(value=1.67, uid=4091)
    factory.add_const(value=1.67, uid=4045)
    factory.add_const(value=1.67, uid=4036)
    factory.add_const(value=0.0, uid=4069)
    factory.add_const(value=0.0, uid=4060)
    factory.add_const(value=0.0, uid=4050)
    factory.add_const(value=0.0, uid=4040)
    factory.add_const(value=1.0, uid=3996)
    factory.add_const(value=1.0, uid=3995)
    factory.add_const(value=0.0, uid=4016)
    factory.add_const(value=1.0, uid=4015)
    factory.add_const(value=1.0, uid=4012)
    factory.add_const(value=0.0, uid=4006)
    factory.add_const(value=1.0, uid=4005)
    factory.add_const(value=1.0, uid=4002)
    factory.add_const(value=5, uid=3871)
    factory.add_const(value=-12, uid=3870)
    factory.add_const(value=0.03, uid=3869)
    factory.add_const(value=0.0, uid=3868)
    factory.add_const(value=1.0, uid=3867)
    factory.add_const(value=1.0, uid=3866)
    factory.add_const(value=1, uid=3858)
    factory.add_const(value=5, uid=1175)
    factory.add_const(value=-12, uid=1174)
    factory.add_const(value=0.03, uid=1173)
    factory.add_const(value=0.0, uid=1172)
    factory.add_const(value=1.0, uid=1171)
    factory.add_const(value=1.0, uid=1170)
    factory.add_const(value=2, uid=1272)
    factory.add_const(value=2, uid=1270)
    factory.add_const(value=1.5707963267948966, uid=1256)
    factory.add_const(value=2, uid=1248)
    factory.add_const(value=2, uid=1246)
    factory.add_const(value=1.5707963267948966, uid=1232)
    factory.add_const(value=2, uid=1224)
    factory.add_const(value=2, uid=1221)
    factory.add_const(value=1.5707963267948966, uid=1207)
    factory.add_const(value=2, uid=1199)
    factory.add_const(value=2, uid=1196)
    factory.add_const(value=1.5707963267948966, uid=1182)
    factory.add_const(value=1, uid=1162)
    factory.add_const(value=5, uid=3755)
    factory.add_const(value=-12, uid=3754)
    factory.add_const(value=0.03, uid=3753)
    factory.add_const(value=0.0, uid=3752)
    factory.add_const(value=1.0, uid=3751)
    factory.add_const(value=1.0, uid=3750)
    factory.add_const(value=1, uid=3742)
    factory.add_const(value=5, uid=1052)
    factory.add_const(value=-12, uid=1051)
    factory.add_const(value=0.03, uid=1050)
    factory.add_const(value=0.0, uid=1049)
    factory.add_const(value=1.0, uid=1048)
    factory.add_const(value=1.0, uid=1047)
    factory.add_const(value=2, uid=1149)
    factory.add_const(value=2, uid=1147)
    factory.add_const(value=1.5707963267948966, uid=1133)
    factory.add_const(value=2, uid=1125)
    factory.add_const(value=2, uid=1123)
    factory.add_const(value=1.5707963267948966, uid=1109)
    factory.add_const(value=2, uid=1101)
    factory.add_const(value=2, uid=1098)
    factory.add_const(value=1.5707963267948966, uid=1084)
    factory.add_const(value=2, uid=1076)
    factory.add_const(value=2, uid=1073)
    factory.add_const(value=1.5707963267948966, uid=1059)
    factory.add_const(value=1, uid=1039)
    factory.add_const(value=5, uid=3639)
    factory.add_const(value=-12, uid=3638)
    factory.add_const(value=0.03, uid=3637)
    factory.add_const(value=0.0, uid=3636)
    factory.add_const(value=1.0, uid=3635)
    factory.add_const(value=1.0, uid=3634)
    factory.add_const(value=1, uid=3626)
    factory.add_const(value=5, uid=929)
    factory.add_const(value=-12, uid=928)
    factory.add_const(value=0.03, uid=927)
    factory.add_const(value=0.0, uid=926)
    factory.add_const(value=1.0, uid=925)
    factory.add_const(value=1.0, uid=924)
    factory.add_const(value=2, uid=1026)
    factory.add_const(value=2, uid=1024)
    factory.add_const(value=1.5707963267948966, uid=1010)
    factory.add_const(value=2, uid=1002)
    factory.add_const(value=2, uid=1000)
    factory.add_const(value=1.5707963267948966, uid=986)
    factory.add_const(value=2, uid=978)
    factory.add_const(value=2, uid=975)
    factory.add_const(value=1.5707963267948966, uid=961)
    factory.add_const(value=2, uid=953)
    factory.add_const(value=2, uid=950)
    factory.add_const(value=1.5707963267948966, uid=936)
    factory.add_const(value=1, uid=916)
    factory.add_const(value=5, uid=3523)
    factory.add_const(value=-12, uid=3522)
    factory.add_const(value=0.03, uid=3521)
    factory.add_const(value=0.0, uid=3520)
    factory.add_const(value=1.0, uid=3519)
    factory.add_const(value=1.0, uid=3518)
    factory.add_const(value=1, uid=3510)
    factory.add_const(value=5, uid=806)
    factory.add_const(value=-12, uid=805)
    factory.add_const(value=0.03, uid=804)
    factory.add_const(value=0.0, uid=803)
    factory.add_const(value=1.0, uid=802)
    factory.add_const(value=1.0, uid=801)
    factory.add_const(value=2, uid=903)
    factory.add_const(value=2, uid=901)
    factory.add_const(value=1.5707963267948966, uid=887)
    factory.add_const(value=2, uid=879)
    factory.add_const(value=2, uid=877)
    factory.add_const(value=1.5707963267948966, uid=863)
    factory.add_const(value=2, uid=855)
    factory.add_const(value=2, uid=852)
    factory.add_const(value=1.5707963267948966, uid=838)
    factory.add_const(value=2, uid=830)
    factory.add_const(value=2, uid=827)
    factory.add_const(value=1.5707963267948966, uid=813)
    factory.add_const(value=1, uid=793)
    factory.add_const(value=5, uid=3407)
    factory.add_const(value=-12, uid=3406)
    factory.add_const(value=0.03, uid=3405)
    factory.add_const(value=0.0, uid=3404)
    factory.add_const(value=1.0, uid=3403)
    factory.add_const(value=1.0, uid=3402)
    factory.add_const(value=1, uid=3394)
    factory.add_const(value=5, uid=683)
    factory.add_const(value=-12, uid=682)
    factory.add_const(value=0.03, uid=681)
    factory.add_const(value=0.0, uid=680)
    factory.add_const(value=1.0, uid=679)
    factory.add_const(value=1.0, uid=678)
    factory.add_const(value=2, uid=780)
    factory.add_const(value=2, uid=778)
    factory.add_const(value=1.5707963267948966, uid=764)
    factory.add_const(value=2, uid=756)
    factory.add_const(value=2, uid=754)
    factory.add_const(value=1.5707963267948966, uid=740)
    factory.add_const(value=2, uid=732)
    factory.add_const(value=2, uid=729)
    factory.add_const(value=1.5707963267948966, uid=715)
    factory.add_const(value=2, uid=707)
    factory.add_const(value=2, uid=704)
    factory.add_const(value=1.5707963267948966, uid=690)
    factory.add_const(value=1, uid=670)
    factory.add_const(value=5, uid=3291)
    factory.add_const(value=-12, uid=3290)
    factory.add_const(value=0.03, uid=3289)
    factory.add_const(value=0.0, uid=3288)
    factory.add_const(value=1.0, uid=3287)
    factory.add_const(value=1.0, uid=3286)
    factory.add_const(value=1, uid=3278)
    factory.add_const(value=5, uid=560)
    factory.add_const(value=-12, uid=559)
    factory.add_const(value=0.03, uid=558)
    factory.add_const(value=0.0, uid=557)
    factory.add_const(value=1.0, uid=556)
    factory.add_const(value=1.0, uid=555)
    factory.add_const(value=2, uid=657)
    factory.add_const(value=2, uid=655)
    factory.add_const(value=1.5707963267948966, uid=641)
    factory.add_const(value=2, uid=633)
    factory.add_const(value=2, uid=631)
    factory.add_const(value=1.5707963267948966, uid=617)
    factory.add_const(value=2, uid=609)
    factory.add_const(value=2, uid=606)
    factory.add_const(value=1.5707963267948966, uid=592)
    factory.add_const(value=2, uid=584)
    factory.add_const(value=2, uid=581)
    factory.add_const(value=1.5707963267948966, uid=567)
    factory.add_const(value=1, uid=547)
    factory.add_const(value=0.0, uid=3138)
    factory.add_const(value=0.0, uid=3137)
    factory.add_const(value=0.0, uid=3136)
    factory.add_const(value=0.0, uid=3135)
    factory.add_const(value=1.0, uid=3134)
    factory.add_const(value=0.0, uid=3133)
    factory.add_const(value=1.0, uid=3132)
    factory.add_const(value=1.0, uid=3131)
    factory.add_const(value=1.0, uid=3121)
    factory.add_const(value=0.0, uid=1785)
    factory.add_const(value=0.0, uid=1784)
    factory.add_const(value=0.0, uid=1783)
    factory.add_const(value=0.0, uid=1782)
    factory.add_const(value=1.0, uid=1781)
    factory.add_const(value=0.0, uid=1780)
    factory.add_const(value=1.0, uid=1779)
    factory.add_const(value=1.0, uid=1778)
    factory.add_const(value=2, uid=1917)
    factory.add_const(value=2, uid=1915)
    factory.add_const(value=2, uid=1910)
    factory.add_const(value=0, uid=1891)
    factory.add_const(value=2, uid=1884)
    factory.add_const(value=2, uid=1881)
    factory.add_const(value=2, uid=1876)
    factory.add_const(value=0, uid=1857)
    factory.add_const(value=2, uid=1850)
    factory.add_const(value=2, uid=1848)
    factory.add_const(value=2, uid=1844)
    factory.add_const(value=0, uid=1825)
    factory.add_const(value=2, uid=1818)
    factory.add_const(value=2, uid=1815)
    factory.add_const(value=2, uid=1811)
    factory.add_const(value=0, uid=1792)
    factory.add_const(value=1.0, uid=1768)
    factory.add_const(value=0.0, uid=2981)
    factory.add_const(value=0.0, uid=2980)
    factory.add_const(value=0.0, uid=2979)
    factory.add_const(value=0.0, uid=2978)
    factory.add_const(value=1.0, uid=2977)
    factory.add_const(value=0.0, uid=2976)
    factory.add_const(value=1.0, uid=2975)
    factory.add_const(value=1.0, uid=2974)
    factory.add_const(value=1.0, uid=2964)
    factory.add_const(value=0.0, uid=1624)
    factory.add_const(value=0.0, uid=1623)
    factory.add_const(value=0.0, uid=1622)
    factory.add_const(value=0.0, uid=1621)
    factory.add_const(value=1.0, uid=1620)
    factory.add_const(value=0.0, uid=1619)
    factory.add_const(value=1.0, uid=1618)
    factory.add_const(value=1.0, uid=1617)
    factory.add_const(value=2, uid=1756)
    factory.add_const(value=2, uid=1754)
    factory.add_const(value=2, uid=1749)
    factory.add_const(value=0, uid=1730)
    factory.add_const(value=2, uid=1723)
    factory.add_const(value=2, uid=1720)
    factory.add_const(value=2, uid=1715)
    factory.add_const(value=0, uid=1696)
    factory.add_const(value=2, uid=1689)
    factory.add_const(value=2, uid=1687)
    factory.add_const(value=2, uid=1683)
    factory.add_const(value=0, uid=1664)
    factory.add_const(value=2, uid=1657)
    factory.add_const(value=2, uid=1654)
    factory.add_const(value=2, uid=1650)
    factory.add_const(value=0, uid=1631)
    factory.add_const(value=1.0, uid=1607)
    factory.add_const(value=0.0, uid=2824)
    factory.add_const(value=0.0, uid=2823)
    factory.add_const(value=0.0, uid=2822)
    factory.add_const(value=0.0, uid=2821)
    factory.add_const(value=1.0, uid=2820)
    factory.add_const(value=0.0, uid=2819)
    factory.add_const(value=1.0, uid=2818)
    factory.add_const(value=1.0, uid=2817)
    factory.add_const(value=1.0, uid=2807)
    factory.add_const(value=0.0, uid=1463)
    factory.add_const(value=0.0, uid=1462)
    factory.add_const(value=0.0, uid=1461)
    factory.add_const(value=0.0, uid=1460)
    factory.add_const(value=1.0, uid=1459)
    factory.add_const(value=0.0, uid=1458)
    factory.add_const(value=1.0, uid=1457)
    factory.add_const(value=1.0, uid=1456)
    factory.add_const(value=2, uid=1595)
    factory.add_const(value=2, uid=1593)
    factory.add_const(value=2, uid=1588)
    factory.add_const(value=0, uid=1569)
    factory.add_const(value=2, uid=1562)
    factory.add_const(value=2, uid=1559)
    factory.add_const(value=2, uid=1554)
    factory.add_const(value=0, uid=1535)
    factory.add_const(value=2, uid=1528)
    factory.add_const(value=2, uid=1526)
    factory.add_const(value=2, uid=1522)
    factory.add_const(value=0, uid=1503)
    factory.add_const(value=2, uid=1496)
    factory.add_const(value=2, uid=1493)
    factory.add_const(value=2, uid=1489)
    factory.add_const(value=0, uid=1470)
    factory.add_const(value=1.0, uid=1446)
    factory.add_const(value=0.0, uid=2667)
    factory.add_const(value=0.0, uid=2666)
    factory.add_const(value=0.0, uid=2665)
    factory.add_const(value=0.0, uid=2664)
    factory.add_const(value=1.0, uid=2663)
    factory.add_const(value=0.0, uid=2662)
    factory.add_const(value=1.0, uid=2661)
    factory.add_const(value=1.0, uid=2660)
    factory.add_const(value=1.0, uid=2650)
    factory.add_const(value=0.0, uid=1302)
    factory.add_const(value=0.0, uid=1301)
    factory.add_const(value=0.0, uid=1300)
    factory.add_const(value=0.0, uid=1299)
    factory.add_const(value=1.0, uid=1298)
    factory.add_const(value=0.0, uid=1297)
    factory.add_const(value=1.0, uid=1296)
    factory.add_const(value=1.0, uid=1295)
    factory.add_const(value=2, uid=1434)
    factory.add_const(value=2, uid=1432)
    factory.add_const(value=2, uid=1427)
    factory.add_const(value=0, uid=1408)
    factory.add_const(value=2, uid=1401)
    factory.add_const(value=2, uid=1398)
    factory.add_const(value=2, uid=1393)
    factory.add_const(value=0, uid=1374)
    factory.add_const(value=2, uid=1367)
    factory.add_const(value=2, uid=1365)
    factory.add_const(value=2, uid=1361)
    factory.add_const(value=0, uid=1342)
    factory.add_const(value=2, uid=1335)
    factory.add_const(value=2, uid=1332)
    factory.add_const(value=2, uid=1328)
    factory.add_const(value=0, uid=1309)
    factory.add_const(value=1.0, uid=1285)
    factory.add_const(value=5, uid=2547)
    factory.add_const(value=-12, uid=2546)
    factory.add_const(value=0.03, uid=2545)
    factory.add_const(value=0.0, uid=2544)
    factory.add_const(value=1.0, uid=2543)
    factory.add_const(value=1.0, uid=2542)
    factory.add_const(value=1, uid=2534)
    factory.add_const(value=5, uid=437)
    factory.add_const(value=-12, uid=436)
    factory.add_const(value=0.03, uid=435)
    factory.add_const(value=0.0, uid=434)
    factory.add_const(value=1.0, uid=433)
    factory.add_const(value=1.0, uid=432)
    factory.add_const(value=2, uid=534)
    factory.add_const(value=2, uid=532)
    factory.add_const(value=1.5707963267948966, uid=518)
    factory.add_const(value=2, uid=510)
    factory.add_const(value=2, uid=508)
    factory.add_const(value=1.5707963267948966, uid=494)
    factory.add_const(value=2, uid=486)
    factory.add_const(value=2, uid=483)
    factory.add_const(value=1.5707963267948966, uid=469)
    factory.add_const(value=2, uid=461)
    factory.add_const(value=2, uid=458)
    factory.add_const(value=1.5707963267948966, uid=444)
    factory.add_const(value=1, uid=424)
    factory.add_const(value=5, uid=2431)
    factory.add_const(value=-12, uid=2430)
    factory.add_const(value=0.03, uid=2429)
    factory.add_const(value=0.0, uid=2428)
    factory.add_const(value=1.0, uid=2427)
    factory.add_const(value=1.0, uid=2426)
    factory.add_const(value=1, uid=2418)
    factory.add_const(value=5, uid=314)
    factory.add_const(value=-12, uid=313)
    factory.add_const(value=0.03, uid=312)
    factory.add_const(value=0.0, uid=311)
    factory.add_const(value=1.0, uid=310)
    factory.add_const(value=1.0, uid=309)
    factory.add_const(value=2, uid=411)
    factory.add_const(value=2, uid=409)
    factory.add_const(value=1.5707963267948966, uid=395)
    factory.add_const(value=2, uid=387)
    factory.add_const(value=2, uid=385)
    factory.add_const(value=1.5707963267948966, uid=371)
    factory.add_const(value=2, uid=363)
    factory.add_const(value=2, uid=360)
    factory.add_const(value=1.5707963267948966, uid=346)
    factory.add_const(value=2, uid=338)
    factory.add_const(value=2, uid=335)
    factory.add_const(value=1.5707963267948966, uid=321)
    factory.add_const(value=1, uid=301)
    factory.add_const(value=1.0, uid=2381)
    factory.add_const(value=1.0, uid=2380)
    factory.add_const(value=1.0, uid=40)
    factory.add_const(value=1.0, uid=33)
    factory.add_const(value=1.0, uid=26)
    factory.add_const(value=1.0, uid=19)
    factory.add_const(value=1.0, uid=14)
    factory.add_const(value=1.0, uid=13)
    factory.add_const(value=2, uid=2108)
    factory.add_const(value=2, uid=2103)
    factory.add_const(value=2, uid=2089)
    factory.add_const(value=2, uid=2084)
    factory.add_const(value=9.999, uid=2255)
    factory.add_const(value=-9.999, uid=2253)
    factory.add_const(value=9.999, uid=2251)
    factory.add_const(value=-9.999, uid=2249)
    factory.add_const(value=0, uid=2018)
    factory.add_const(value=1e-06, uid=2016)
    factory.add_const(value=0, uid=2012)
    factory.add_const(value=1e-06, uid=2010)
    factory.add_const(value=1, uid=2002)
    factory.add_const(value=1, uid=1993)
    factory.add_const(value=1, uid=1986)
    factory.add_const(value=0, uid=1980)
    factory.add_const(value=1e-06, uid=1978)
    factory.add_const(value=0, uid=1974)
    factory.add_const(value=1e-06, uid=1972)
    factory.add_const(value=1, uid=1964)
    factory.add_const(value=1, uid=1955)
    factory.add_const(value=1, uid=1948)
    factory.add_const(value=9.999, uid=1941)
    factory.add_const(value=-9.999, uid=1939)
    factory.add_const(value=9.999, uid=1937)
    factory.add_const(value=-9.999, uid=1935)
    factory.add_const(value=0.0, uid=2223)
    factory.add_const(value=0.4, uid=2221)
    factory.add_const(value=2, uid=2069)
    factory.add_const(value=2, uid=2065)
    factory.add_const(value=2, uid=2060)
    factory.add_const(value=2, uid=2057)
    factory.add_const(value=0.0, uid=2051)
    factory.add_const(value=0.4, uid=2049)
    factory.add_const(value=0.0, uid=2199)
    factory.add_const(value=0.4, uid=2197)
    factory.add_const(value=2, uid=2044)
    factory.add_const(value=2, uid=2040)
    factory.add_const(value=2, uid=2035)
    factory.add_const(value=2, uid=2032)
    factory.add_const(value=0.0, uid=2026)
    factory.add_const(value=0.4, uid=2024)
    factory.add_const(value=2, uid=7035)
    factory.add_const(value=2, uid=7033)
    factory.add_const(value=1.5707963267948966, uid=7019)
    factory.add_const(value=2, uid=7012)
    factory.add_const(value=2, uid=7010)
    factory.add_const(value=1.5707963267948966, uid=6997)
    factory.add_const(value=2, uid=6990)
    factory.add_const(value=2, uid=6987)
    factory.add_const(value=1.5707963267948966, uid=6974)
    factory.add_const(value=2, uid=6967)
    factory.add_const(value=2, uid=6964)
    factory.add_const(value=1.5707963267948966, uid=6951)
    factory.add_const(value=2, uid=6919)
    factory.add_const(value=2, uid=6917)
    factory.add_const(value=1.5707963267948966, uid=6903)
    factory.add_const(value=2, uid=6896)
    factory.add_const(value=2, uid=6894)
    factory.add_const(value=1.5707963267948966, uid=6881)
    factory.add_const(value=2, uid=6874)
    factory.add_const(value=2, uid=6871)
    factory.add_const(value=1.5707963267948966, uid=6858)
    factory.add_const(value=2, uid=6851)
    factory.add_const(value=2, uid=6848)
    factory.add_const(value=1.5707963267948966, uid=6835)
    factory.add_const(value=2, uid=3962)
    factory.add_const(value=2, uid=3960)
    factory.add_const(value=1.5707963267948966, uid=3946)
    factory.add_const(value=2, uid=3939)
    factory.add_const(value=2, uid=3937)
    factory.add_const(value=1.5707963267948966, uid=3924)
    factory.add_const(value=2, uid=3917)
    factory.add_const(value=2, uid=3914)
    factory.add_const(value=1.5707963267948966, uid=3901)
    factory.add_const(value=2, uid=3894)
    factory.add_const(value=2, uid=3891)
    factory.add_const(value=1.5707963267948966, uid=3878)
    factory.add_const(value=2, uid=3846)
    factory.add_const(value=2, uid=3844)
    factory.add_const(value=1.5707963267948966, uid=3830)
    factory.add_const(value=2, uid=3823)
    factory.add_const(value=2, uid=3821)
    factory.add_const(value=1.5707963267948966, uid=3808)
    factory.add_const(value=2, uid=3801)
    factory.add_const(value=2, uid=3798)
    factory.add_const(value=1.5707963267948966, uid=3785)
    factory.add_const(value=2, uid=3778)
    factory.add_const(value=2, uid=3775)
    factory.add_const(value=1.5707963267948966, uid=3762)
    factory.add_const(value=2, uid=3730)
    factory.add_const(value=2, uid=3728)
    factory.add_const(value=1.5707963267948966, uid=3714)
    factory.add_const(value=2, uid=3707)
    factory.add_const(value=2, uid=3705)
    factory.add_const(value=1.5707963267948966, uid=3692)
    factory.add_const(value=2, uid=3685)
    factory.add_const(value=2, uid=3682)
    factory.add_const(value=1.5707963267948966, uid=3669)
    factory.add_const(value=2, uid=3662)
    factory.add_const(value=2, uid=3659)
    factory.add_const(value=1.5707963267948966, uid=3646)
    factory.add_const(value=2, uid=3614)
    factory.add_const(value=2, uid=3612)
    factory.add_const(value=1.5707963267948966, uid=3598)
    factory.add_const(value=2, uid=3591)
    factory.add_const(value=2, uid=3589)
    factory.add_const(value=1.5707963267948966, uid=3576)
    factory.add_const(value=2, uid=3569)
    factory.add_const(value=2, uid=3566)
    factory.add_const(value=1.5707963267948966, uid=3553)
    factory.add_const(value=2, uid=3546)
    factory.add_const(value=2, uid=3543)
    factory.add_const(value=1.5707963267948966, uid=3530)
    factory.add_const(value=2, uid=3498)
    factory.add_const(value=2, uid=3496)
    factory.add_const(value=1.5707963267948966, uid=3482)
    factory.add_const(value=2, uid=3475)
    factory.add_const(value=2, uid=3473)
    factory.add_const(value=1.5707963267948966, uid=3460)
    factory.add_const(value=2, uid=3453)
    factory.add_const(value=2, uid=3450)
    factory.add_const(value=1.5707963267948966, uid=3437)
    factory.add_const(value=2, uid=3430)
    factory.add_const(value=2, uid=3427)
    factory.add_const(value=1.5707963267948966, uid=3414)
    factory.add_const(value=2, uid=3382)
    factory.add_const(value=2, uid=3380)
    factory.add_const(value=1.5707963267948966, uid=3366)
    factory.add_const(value=2, uid=3359)
    factory.add_const(value=2, uid=3357)
    factory.add_const(value=1.5707963267948966, uid=3344)
    factory.add_const(value=2, uid=3337)
    factory.add_const(value=2, uid=3334)
    factory.add_const(value=1.5707963267948966, uid=3321)
    factory.add_const(value=2, uid=3314)
    factory.add_const(value=2, uid=3311)
    factory.add_const(value=1.5707963267948966, uid=3298)
    factory.add_const(value=2, uid=3267)
    factory.add_const(value=2, uid=3265)
    factory.add_const(value=2, uid=3260)
    factory.add_const(value=0, uid=3241)
    factory.add_const(value=2, uid=3234)
    factory.add_const(value=2, uid=3231)
    factory.add_const(value=2, uid=3226)
    factory.add_const(value=0, uid=3208)
    factory.add_const(value=2, uid=3201)
    factory.add_const(value=2, uid=3199)
    factory.add_const(value=2, uid=3195)
    factory.add_const(value=0, uid=3177)
    factory.add_const(value=2, uid=3170)
    factory.add_const(value=2, uid=3167)
    factory.add_const(value=2, uid=3163)
    factory.add_const(value=0, uid=3145)
    factory.add_const(value=2, uid=3110)
    factory.add_const(value=2, uid=3108)
    factory.add_const(value=2, uid=3103)
    factory.add_const(value=0, uid=3084)
    factory.add_const(value=2, uid=3077)
    factory.add_const(value=2, uid=3074)
    factory.add_const(value=2, uid=3069)
    factory.add_const(value=0, uid=3051)
    factory.add_const(value=2, uid=3044)
    factory.add_const(value=2, uid=3042)
    factory.add_const(value=2, uid=3038)
    factory.add_const(value=0, uid=3020)
    factory.add_const(value=2, uid=3013)
    factory.add_const(value=2, uid=3010)
    factory.add_const(value=2, uid=3006)
    factory.add_const(value=0, uid=2988)
    factory.add_const(value=2, uid=2953)
    factory.add_const(value=2, uid=2951)
    factory.add_const(value=2, uid=2946)
    factory.add_const(value=0, uid=2927)
    factory.add_const(value=2, uid=2920)
    factory.add_const(value=2, uid=2917)
    factory.add_const(value=2, uid=2912)
    factory.add_const(value=0, uid=2894)
    factory.add_const(value=2, uid=2887)
    factory.add_const(value=2, uid=2885)
    factory.add_const(value=2, uid=2881)
    factory.add_const(value=0, uid=2863)
    factory.add_const(value=2, uid=2856)
    factory.add_const(value=2, uid=2853)
    factory.add_const(value=2, uid=2849)
    factory.add_const(value=0, uid=2831)
    factory.add_const(value=2, uid=2796)
    factory.add_const(value=2, uid=2794)
    factory.add_const(value=2, uid=2789)
    factory.add_const(value=0, uid=2770)
    factory.add_const(value=2, uid=2763)
    factory.add_const(value=2, uid=2760)
    factory.add_const(value=2, uid=2755)
    factory.add_const(value=0, uid=2737)
    factory.add_const(value=2, uid=2730)
    factory.add_const(value=2, uid=2728)
    factory.add_const(value=2, uid=2724)
    factory.add_const(value=0, uid=2706)
    factory.add_const(value=2, uid=2699)
    factory.add_const(value=2, uid=2696)
    factory.add_const(value=2, uid=2692)
    factory.add_const(value=0, uid=2674)
    factory.add_const(value=2, uid=2638)
    factory.add_const(value=2, uid=2636)
    factory.add_const(value=1.5707963267948966, uid=2622)
    factory.add_const(value=2, uid=2615)
    factory.add_const(value=2, uid=2613)
    factory.add_const(value=1.5707963267948966, uid=2600)
    factory.add_const(value=2, uid=2593)
    factory.add_const(value=2, uid=2590)
    factory.add_const(value=1.5707963267948966, uid=2577)
    factory.add_const(value=2, uid=2570)
    factory.add_const(value=2, uid=2567)
    factory.add_const(value=1.5707963267948966, uid=2554)
    factory.add_const(value=2, uid=2522)
    factory.add_const(value=2, uid=2520)
    factory.add_const(value=1.5707963267948966, uid=2506)
    factory.add_const(value=2, uid=2499)
    factory.add_const(value=2, uid=2497)
    factory.add_const(value=1.5707963267948966, uid=2484)
    factory.add_const(value=2, uid=2477)
    factory.add_const(value=2, uid=2474)
    factory.add_const(value=1.5707963267948966, uid=2461)
    factory.add_const(value=2, uid=2454)
    factory.add_const(value=2, uid=2451)
    factory.add_const(value=1.5707963267948966, uid=2438)
    factory.add_const(value=1.0, uid=2404)
    factory.add_const(value=1.0, uid=2398)
    factory.add_const(value=1.0, uid=2392)
    factory.add_const(value=1.0, uid=2386)
    factory.add_const(value=2, uid=2366)
    factory.add_const(value=2, uid=2362)
    factory.add_const(value=2, uid=2349)
    factory.add_const(value=2, uid=2345)
    factory.add_const(value=0, uid=2332)
    factory.add_const(value=1e-06, uid=2330)
    factory.add_const(value=0, uid=2326)
    factory.add_const(value=1e-06, uid=2324)
    factory.add_const(value=1, uid=2316)
    factory.add_const(value=1, uid=2307)
    factory.add_const(value=1, uid=2300)
    factory.add_const(value=0, uid=2294)
    factory.add_const(value=1e-06, uid=2292)
    factory.add_const(value=0, uid=2288)
    factory.add_const(value=1e-06, uid=2286)
    factory.add_const(value=1, uid=2278)
    factory.add_const(value=1, uid=2269)
    factory.add_const(value=1, uid=2262)
    factory.add_const(value=2, uid=2241)
    factory.add_const(value=2, uid=2237)
    factory.add_const(value=2, uid=2232)
    factory.add_const(value=2, uid=2229)
    factory.add_const(value=2, uid=2217)
    factory.add_const(value=2, uid=2213)
    factory.add_const(value=2, uid=2208)
    factory.add_const(value=2, uid=2205)
    # Replay the ordinary factory graph, including physical meter aliases.
    factory.parse_connections_dict(datalist=dict((('2119', list((dict((('type', 'Connection'), ('non_mutable_uid', 175), ('name', 'Vmf'), ('uid', 175))), dict((('type', 'Connection'), ('non_mutable_uid', 7056), ('name', 'meter_1161_Vm'), ('uid', 7056))), dict((('type', 'Connection'), ('non_mutable_uid', 4356), ('name', 'meter_1161_Vm'), ('uid', 4356))), dict((('type', 'Connection'), ('non_mutable_uid', 52), ('name', 'Vmf'), ('uid', 52))), dict((('type', 'Connection'), ('non_mutable_uid', 7055), ('name', 'meter_1162_Vm'), ('uid', 7055))), dict((('type', 'Connection'), ('non_mutable_uid', 4274), ('name', 'meter_1162_Vm'), ('uid', 4274))), dict((('type', 'Connection'), ('non_mutable_uid', 7054), ('name', 'meter_1193_Vm'), ('uid', 7054))), dict((('type', 'Connection'), ('non_mutable_uid', 4250), ('name', 'meter_1193_Vm'), ('uid', 4250))), dict((('type', 'Connection'), ('non_mutable_uid', 4348), ('name', 'Vm'), ('uid', 4348))), dict((('type', 'Connection'), ('non_mutable_uid', 4267), ('name', 'Vm'), ('uid', 4267))), dict((('type', 'Connection'), ('non_mutable_uid', 4245), ('name', 'Vm'), ('uid', 4245))), dict((('type', 'Connection'), ('non_mutable_uid', 296), ('name', 'Vmt'), ('uid', 296)))))), ('2118', list((dict((('type', 'Connection'), ('non_mutable_uid', 174), ('name', 'Vaf'), ('uid', 174))), dict((('type', 'Connection'), ('non_mutable_uid', 7053), ('name', 'meter_1161_Va'), ('uid', 7053))), dict((('type', 'Connection'), ('non_mutable_uid', 4361), ('name', 'meter_1161_Va'), ('uid', 4361))), dict((('type', 'Connection'), ('non_mutable_uid', 51), ('name', 'Vaf'), ('uid', 51))), dict((('type', 'Connection'), ('non_mutable_uid', 7052), ('name', 'meter_1162_Va'), ('uid', 7052))), dict((('type', 'Connection'), ('non_mutable_uid', 4279), ('name', 'meter_1162_Va'), ('uid', 4279))), dict((('type', 'Connection'), ('non_mutable_uid', 7051), ('name', 'meter_1193_Va'), ('uid', 7051))), dict((('type', 'Connection'), ('non_mutable_uid', 4249), ('name', 'meter_1193_Va'), ('uid', 4249))), dict((('type', 'Connection'), ('non_mutable_uid', 4349), ('name', 'Va'), ('uid', 4349))), dict((('type', 'Connection'), ('non_mutable_uid', 4268), ('name', 'Va'), ('uid', 4268))), dict((('type', 'Connection'), ('non_mutable_uid', 4246), ('name', 'Va'), ('uid', 4246))), dict((('type', 'Connection'), ('non_mutable_uid', 295), ('name', 'Vat'), ('uid', 295)))))), ('2149', list((dict((('type', 'Connection'), ('non_mutable_uid', 173), ('name', 'Vmt'), ('uid', 173))), dict((('type', 'Connection'), ('non_mutable_uid', 4221), ('name', 'Vm'), ('uid', 4221)))))), ('2148', list((dict((('type', 'Connection'), ('non_mutable_uid', 172), ('name', 'Vat'), ('uid', 172))), dict((('type', 'Connection'), ('non_mutable_uid', 4220), ('name', 'Va'), ('uid', 4220)))))), ('7044', list((dict((('type', 'Connection'), ('non_mutable_uid', 7050), ('name', 'meter_1161_measurement_979_Pf'), ('uid', 7050))), dict((('type', 'Connection'), ('non_mutable_uid', 4366), ('name', 'meter_1161_measurement_979_Pf'), ('uid', 4366))), dict((('type', 'Connection'), ('non_mutable_uid', 4350), ('name', 'measurement_979_Pf'), ('uid', 4350)))))), ('7043', list((dict((('type', 'Connection'), ('non_mutable_uid', 7049), ('name', 'meter_1161_measurement_979_Qf'), ('uid', 7049))), dict((('type', 'Connection'), ('non_mutable_uid', 4362), ('name', 'meter_1161_measurement_979_Qf'), ('uid', 4362))), dict((('type', 'Connection'), ('non_mutable_uid', 4347), ('name', 'measurement_979_Qf'), ('uid', 4347)))))), ('2143', list((dict((('type', 'Connection'), ('non_mutable_uid', 50), ('name', 'Vmt'), ('uid', 50))), dict((('type', 'Connection'), ('non_mutable_uid', 7048), ('name', 'meter_1194_Vm'), ('uid', 7048))), dict((('type', 'Connection'), ('non_mutable_uid', 4230), ('name', 'meter_1194_Vm'), ('uid', 4230))), dict((('type', 'Connection'), ('non_mutable_uid', 4226), ('name', 'Vm'), ('uid', 4226))), dict((('type', 'Connection'), ('non_mutable_uid', 3976), ('name', 'Vm'), ('uid', 3976)))))), ('2142', list((dict((('type', 'Connection'), ('non_mutable_uid', 49), ('name', 'Vat'), ('uid', 49))), dict((('type', 'Connection'), ('non_mutable_uid', 7047), ('name', 'meter_1194_Va'), ('uid', 7047))), dict((('type', 'Connection'), ('non_mutable_uid', 4229), ('name', 'meter_1194_Va'), ('uid', 4229))), dict((('type', 'Connection'), ('non_mutable_uid', 4225), ('name', 'Va'), ('uid', 4225))), dict((('type', 'Connection'), ('non_mutable_uid', 3975), ('name', 'Va'), ('uid', 3975)))))), ('7040', list((dict((('type', 'Connection'), ('non_mutable_uid', 7046), ('name', 'meter_1162_measurement_980_Pf'), ('uid', 7046))), dict((('type', 'Connection'), ('non_mutable_uid', 4284), ('name', 'meter_1162_measurement_980_Pf'), ('uid', 4284))), dict((('type', 'Connection'), ('non_mutable_uid', 4266), ('name', 'measurement_980_Pf'), ('uid', 4266)))))), ('7039', list((dict((('type', 'Connection'), ('non_mutable_uid', 7045), ('name', 'meter_1162_measurement_980_Qf'), ('uid', 7045))), dict((('type', 'Connection'), ('non_mutable_uid', 4280), ('name', 'meter_1162_measurement_980_Qf'), ('uid', 4280))), dict((('type', 'Connection'), ('non_mutable_uid', 4265), ('name', 'measurement_980_Qf'), ('uid', 4265)))))), ('171', list((dict((('type', 'Connection'), ('non_mutable_uid', 7044), ('name', 'measurement_979_Pf'), ('uid', 7044))),))), ('169', list((dict((('type', 'Connection'), ('non_mutable_uid', 7043), ('name', 'measurement_979_Qf'), ('uid', 7043))),))), ('170', list((dict((('type', 'Connection'), ('non_mutable_uid', 7042), ('name', 'measurement_979_Pt'), ('uid', 7042))),))), ('168', list((dict((('type', 'Connection'), ('non_mutable_uid', 7041), ('name', 'measurement_979_Qt'), ('uid', 7041))),))), ('48', list((dict((('type', 'Connection'), ('non_mutable_uid', 7040), ('name', 'measurement_980_Pf'), ('uid', 7040))),))), ('46', list((dict((('type', 'Connection'), ('non_mutable_uid', 7039), ('name', 'measurement_980_Qf'), ('uid', 7039))),))), ('47', list((dict((('type', 'Connection'), ('non_mutable_uid', 7038), ('name', 'measurement_980_Pt'), ('uid', 7038))),))), ('45', list((dict((('type', 'Connection'), ('non_mutable_uid', 7037), ('name', 'measurement_980_Qt'), ('uid', 7037))),))), ('2155', list((dict((('type', 'Connection'), ('non_mutable_uid', 1159), ('name', 'Vmf'), ('uid', 1159))), dict((('type', 'Connection'), ('non_mutable_uid', 1602), ('name', 'Vmt'), ('uid', 1602)))))), ('2154', list((dict((('type', 'Connection'), ('non_mutable_uid', 1158), ('name', 'Vaf'), ('uid', 1158))), dict((('type', 'Connection'), ('non_mutable_uid', 1601), ('name', 'Vat'), ('uid', 1601)))))), ('2131', list((dict((('type', 'Connection'), ('non_mutable_uid', 1157), ('name', 'Vmt'), ('uid', 1157))), dict((('type', 'Connection'), ('non_mutable_uid', 1443), ('name', 'Vmf'), ('uid', 1443)))))), ('2130', list((dict((('type', 'Connection'), ('non_mutable_uid', 1156), ('name', 'Vat'), ('uid', 1156))), dict((('type', 'Connection'), ('non_mutable_uid', 1442), ('name', 'Vaf'), ('uid', 1442)))))), ('2173', list((dict((('type', 'Connection'), ('non_mutable_uid', 1036), ('name', 'Vmf'), ('uid', 1036))), dict((('type', 'Connection'), ('non_mutable_uid', 542), ('name', 'Vmt'), ('uid', 542))), dict((('type', 'Connection'), ('non_mutable_uid', 1282), ('name', 'Vmf'), ('uid', 1282)))))), ('2172', list((dict((('type', 'Connection'), ('non_mutable_uid', 1035), ('name', 'Vaf'), ('uid', 1035))), dict((('type', 'Connection'), ('non_mutable_uid', 541), ('name', 'Vat'), ('uid', 541))), dict((('type', 'Connection'), ('non_mutable_uid', 1281), ('name', 'Vaf'), ('uid', 1281)))))), ('2179', list((dict((('type', 'Connection'), ('non_mutable_uid', 1034), ('name', 'Vmt'), ('uid', 1034))), dict((('type', 'Connection'), ('non_mutable_uid', 911), ('name', 'Vmt'), ('uid', 911))), dict((('type', 'Connection'), ('non_mutable_uid', 790), ('name', 'Vmf'), ('uid', 790))), dict((('type', 'Connection'), ('non_mutable_uid', 1765), ('name', 'Vmf'), ('uid', 1765)))))), ('2178', list((dict((('type', 'Connection'), ('non_mutable_uid', 1033), ('name', 'Vat'), ('uid', 1033))), dict((('type', 'Connection'), ('non_mutable_uid', 910), ('name', 'Vat'), ('uid', 910))), dict((('type', 'Connection'), ('non_mutable_uid', 789), ('name', 'Vaf'), ('uid', 789))), dict((('type', 'Connection'), ('non_mutable_uid', 1764), ('name', 'Vaf'), ('uid', 1764)))))), ('2185', list((dict((('type', 'Connection'), ('non_mutable_uid', 913), ('name', 'Vmf'), ('uid', 913))), dict((('type', 'Connection'), ('non_mutable_uid', 667), ('name', 'Vmf'), ('uid', 667))), dict((('type', 'Connection'), ('non_mutable_uid', 544), ('name', 'Vmf'), ('uid', 544))), dict((('type', 'Connection'), ('non_mutable_uid', 419), ('name', 'Vmt'), ('uid', 419)))))), ('2184', list((dict((('type', 'Connection'), ('non_mutable_uid', 912), ('name', 'Vaf'), ('uid', 912))), dict((('type', 'Connection'), ('non_mutable_uid', 666), ('name', 'Vaf'), ('uid', 666))), dict((('type', 'Connection'), ('non_mutable_uid', 543), ('name', 'Vaf'), ('uid', 543))), dict((('type', 'Connection'), ('non_mutable_uid', 418), ('name', 'Vat'), ('uid', 418)))))), ('2191', list((dict((('type', 'Connection'), ('non_mutable_uid', 788), ('name', 'Vmt'), ('uid', 788))), dict((('type', 'Connection'), ('non_mutable_uid', 665), ('name', 'Vmt'), ('uid', 665))), dict((('type', 'Connection'), ('non_mutable_uid', 9), ('name', 'Vmf'), ('uid', 9)))))), ('2190', list((dict((('type', 'Connection'), ('non_mutable_uid', 787), ('name', 'Vat'), ('uid', 787))), dict((('type', 'Connection'), ('non_mutable_uid', 664), ('name', 'Vat'), ('uid', 664))), dict((('type', 'Connection'), ('non_mutable_uid', 8), ('name', 'Vaf'), ('uid', 8)))))), ('2167', list((dict((('type', 'Connection'), ('non_mutable_uid', 1763), ('name', 'Vmt'), ('uid', 1763))), dict((('type', 'Connection'), ('non_mutable_uid', 2096), ('name', 'Vm'), ('uid', 2096)))))), ('2166', list((dict((('type', 'Connection'), ('non_mutable_uid', 1762), ('name', 'Vat'), ('uid', 1762))), dict((('type', 'Connection'), ('non_mutable_uid', 2095), ('name', 'Va'), ('uid', 2095)))))), ('2125', list((dict((('type', 'Connection'), ('non_mutable_uid', 1604), ('name', 'Vmf'), ('uid', 1604))), dict((('type', 'Connection'), ('non_mutable_uid', 7), ('name', 'Vmt'), ('uid', 7)))))), ('2124', list((dict((('type', 'Connection'), ('non_mutable_uid', 1603), ('name', 'Vaf'), ('uid', 1603))), dict((('type', 'Connection'), ('non_mutable_uid', 6), ('name', 'Vat'), ('uid', 6)))))), ('2137', list((dict((('type', 'Connection'), ('non_mutable_uid', 1441), ('name', 'Vmt'), ('uid', 1441))), dict((('type', 'Connection'), ('non_mutable_uid', 298), ('name', 'Vmf'), ('uid', 298))), dict((('type', 'Connection'), ('non_mutable_uid', 2048), ('name', 'Vm'), ('uid', 2048))), dict((('type', 'Connection'), ('non_mutable_uid', 2023), ('name', 'Vm'), ('uid', 2023)))))), ('2136', list((dict((('type', 'Connection'), ('non_mutable_uid', 1440), ('name', 'Vat'), ('uid', 1440))), dict((('type', 'Connection'), ('non_mutable_uid', 297), ('name', 'Vaf'), ('uid', 297))), dict((('type', 'Connection'), ('non_mutable_uid', 2047), ('name', 'Va'), ('uid', 2047))), dict((('type', 'Connection'), ('non_mutable_uid', 2022), ('name', 'Va'), ('uid', 2022)))))), ('2161', list((dict((('type', 'Connection'), ('non_mutable_uid', 1280), ('name', 'Vmt'), ('uid', 1280))), dict((('type', 'Connection'), ('non_mutable_uid', 2077), ('name', 'Vm'), ('uid', 2077)))))), ('2160', list((dict((('type', 'Connection'), ('non_mutable_uid', 1279), ('name', 'Vat'), ('uid', 1279))), dict((('type', 'Connection'), ('non_mutable_uid', 2076), ('name', 'Va'), ('uid', 2076)))))), ('2113', list((dict((('type', 'Connection'), ('non_mutable_uid', 421), ('name', 'Vmf'), ('uid', 421))), dict((('type', 'Connection'), ('non_mutable_uid', 1932), ('name', 'Vm'), ('uid', 1932)))))), ('2112', list((dict((('type', 'Connection'), ('non_mutable_uid', 420), ('name', 'Vaf'), ('uid', 420))), dict((('type', 'Connection'), ('non_mutable_uid', 1931), ('name', 'Va'), ('uid', 1931)))))), ('5753', list((dict((('type', 'Connection'), ('non_mutable_uid', 3981), ('name', 'Es_dg0'), ('uid', 3981))),))), ('5752', list((dict((('type', 'Connection'), ('non_mutable_uid', 3980), ('name', 'Es_qg0'), ('uid', 3980))),))), ('4430', list((dict((('type', 'Connection'), ('non_mutable_uid', 3979), ('name', 'sinwt'), ('uid', 3979))),))), ('4429', list((dict((('type', 'Connection'), ('non_mutable_uid', 3978), ('name', 'coswt'), ('uid', 3978))),))), ('3981', list((dict((('type', 'Connection'), ('non_mutable_uid', 3987), ('name', 'Es_dg0'), ('uid', 3987))),))), ('3980', list((dict((('type', 'Connection'), ('non_mutable_uid', 3986), ('name', 'Es_qg0'), ('uid', 3986))),))), ('3979', list((dict((('type', 'Connection'), ('non_mutable_uid', 3985), ('name', 'sinwt'), ('uid', 3985))),))), ('3978', list((dict((('type', 'Connection'), ('non_mutable_uid', 3984), ('name', 'coswt'), ('uid', 3984))),))))))


def _build_block_dgs_passive_branch_rms_shell_000(factory: VarFactory, blocks: dict[int, Block]) -> Block:
    """Construct DGS passive branch RMS shell.

    :param factory: Circuit-wide symbolic namespace.
    :param blocks: Already constructed children indexed by stable identity.
    :return: Complete block with its original equations and initialization.
    """
    variables: dict[int, Var] = factory.get_vars_dict()
    constants: dict[int, Const] = factory.get_const_dict()
    derivatives: dict[int, Var] = factory.get_diff_var_dict()
    # Reuse expression objects so shared formulas retain their graph structure.
    expr_000: Expr = BinOp(variables[6928], '/', variables[6934])
    expr_001: Expr = BinOp(expr_000, '**', constants[7035])
    expr_002: Expr = BinOp(variables[6935], '/', constants[7033])
    expr_003: Expr = BinOp(variables[6938], '+', expr_002)
    expr_004: Expr = BinOp(expr_001, '*', expr_003)
    expr_005: Expr = BinOp(variables[6938], '*', expr_000)
    expr_006: Expr = BinOp(variables[6926], '/', variables[6933])
    expr_007: Expr = BinOp(expr_005, '*', expr_006)
    expr_008: Expr = BinOp(variables[6927], '-', variables[6925])
    expr_009: Expr = Func(expr_008, 'cos')
    expr_010: Expr = BinOp(expr_007, '*', expr_009)
    expr_011: Expr = BinOp(expr_004, '-', expr_010)
    expr_012: Expr = BinOp(variables[6937], '*', expr_000)
    expr_013: Expr = BinOp(expr_012, '*', expr_006)
    expr_014: Expr = BinOp(variables[6927], '-', variables[6925])
    expr_015: Expr = BinOp(expr_014, '+', constants[7019])
    expr_016: Expr = Func(expr_015, 'cos')
    expr_017: Expr = BinOp(expr_013, '*', expr_016)
    expr_018: Expr = BinOp(expr_011, '+', expr_017)
    expr_019: Expr = BinOp(variables[6932], '*', expr_018)
    expr_020: Expr = BinOp(variables[6924], '-', expr_019)
    expr_021: Expr = BinOp(expr_006, '**', constants[7012])
    expr_022: Expr = BinOp(variables[6935], '/', constants[7010])
    expr_023: Expr = BinOp(variables[6938], '+', expr_022)
    expr_024: Expr = BinOp(expr_021, '*', expr_023)
    expr_025: Expr = BinOp(variables[6938], '*', expr_006)
    expr_026: Expr = BinOp(expr_025, '*', expr_000)
    expr_027: Expr = BinOp(variables[6925], '-', variables[6927])
    expr_028: Expr = Func(expr_027, 'cos')
    expr_029: Expr = BinOp(expr_026, '*', expr_028)
    expr_030: Expr = BinOp(expr_024, '-', expr_029)
    expr_031: Expr = BinOp(variables[6937], '*', expr_006)
    expr_032: Expr = BinOp(expr_031, '*', expr_000)
    expr_033: Expr = BinOp(variables[6925], '-', variables[6927])
    expr_034: Expr = BinOp(expr_033, '+', constants[6997])
    expr_035: Expr = Func(expr_034, 'cos')
    expr_036: Expr = BinOp(expr_032, '*', expr_035)
    expr_037: Expr = BinOp(expr_030, '+', expr_036)
    expr_038: Expr = BinOp(variables[6932], '*', expr_037)
    expr_039: Expr = BinOp(variables[6923], '-', expr_038)
    expr_040: Expr = BinOp(expr_000, '**', constants[6990])
    expr_041: Expr = UnOp('-', variables[6936])
    expr_042: Expr = BinOp(expr_041, '/', constants[6987])
    expr_043: Expr = BinOp(expr_042, '-', variables[6937])
    expr_044: Expr = BinOp(expr_040, '*', expr_043)
    expr_045: Expr = BinOp(variables[6938], '*', expr_000)
    expr_046: Expr = BinOp(expr_045, '*', expr_006)
    expr_047: Expr = BinOp(variables[6927], '-', variables[6925])
    expr_048: Expr = Func(expr_047, 'sin')
    expr_049: Expr = BinOp(expr_046, '*', expr_048)
    expr_050: Expr = BinOp(expr_044, '-', expr_049)
    expr_051: Expr = BinOp(variables[6937], '*', expr_000)
    expr_052: Expr = BinOp(expr_051, '*', expr_006)
    expr_053: Expr = BinOp(variables[6927], '-', variables[6925])
    expr_054: Expr = BinOp(expr_053, '+', constants[6974])
    expr_055: Expr = Func(expr_054, 'sin')
    expr_056: Expr = BinOp(expr_052, '*', expr_055)
    expr_057: Expr = BinOp(expr_050, '+', expr_056)
    expr_058: Expr = BinOp(variables[6932], '*', expr_057)
    expr_059: Expr = BinOp(variables[6922], '-', expr_058)
    expr_060: Expr = BinOp(expr_006, '**', constants[6967])
    expr_061: Expr = UnOp('-', variables[6936])
    expr_062: Expr = BinOp(expr_061, '/', constants[6964])
    expr_063: Expr = BinOp(expr_062, '-', variables[6937])
    expr_064: Expr = BinOp(expr_060, '*', expr_063)
    expr_065: Expr = BinOp(variables[6938], '*', expr_006)
    expr_066: Expr = BinOp(expr_065, '*', expr_000)
    expr_067: Expr = BinOp(variables[6925], '-', variables[6927])
    expr_068: Expr = Func(expr_067, 'sin')
    expr_069: Expr = BinOp(expr_066, '*', expr_068)
    expr_070: Expr = BinOp(expr_064, '-', expr_069)
    expr_071: Expr = BinOp(variables[6937], '*', expr_006)
    expr_072: Expr = BinOp(expr_071, '*', expr_000)
    expr_073: Expr = BinOp(variables[6925], '-', variables[6927])
    expr_074: Expr = BinOp(expr_073, '+', constants[6951])
    expr_075: Expr = Func(expr_074, 'sin')
    expr_076: Expr = BinOp(expr_072, '*', expr_075)
    expr_077: Expr = BinOp(expr_070, '+', expr_076)
    expr_078: Expr = BinOp(variables[6932], '*', expr_077)
    expr_079: Expr = BinOp(variables[6921], '-', expr_078)
    block: Block = Block(name='DGS passive branch RMS shell', uid=6929,
        algebraic_vars=list((variables[6924], variables[6923], variables[6922], variables[6921])),
        in_vars=list((variables[6928], variables[6927], variables[6926], variables[6925])),
        out_vars=list((variables[6924], variables[6923], variables[6922], variables[6921])),
        algebraic_eqs=list((expr_020, expr_039, expr_059, expr_079)),
        parameters=dict(((variables[6938], constants[6944]), (variables[6937], constants[6943]), (variables[6936], constants[6942]), (variables[6935], constants[6941]), (variables[6934], constants[6940]), (variables[6933], constants[6939]))),
        event_dict=dict(((variables[6932], constants[6931]),)),
        api_obj_mapping=dict(((enums.ParamPowerFlowReferenceType.g, variables[6938]), (enums.ParamPowerFlowReferenceType.b, variables[6937]), (enums.ParamPowerFlowReferenceType.bsh, variables[6936]), (enums.ParamPowerFlowReferenceType.shunt_g_pu, variables[6935]), (enums.ParamPowerFlowReferenceType.vtap_f, variables[6934]), (enums.ParamPowerFlowReferenceType.vtap_t, variables[6933]))))
    return block


def _build_block__001(factory: VarFactory, blocks: dict[int, Block]) -> Block:
    """Construct .

    :param factory: Circuit-wide symbolic namespace.
    :param blocks: Already constructed children indexed by stable identity.
    :return: Complete block with its original equations and initialization.
    """
    variables: dict[int, Var] = factory.get_vars_dict()
    constants: dict[int, Const] = factory.get_const_dict()
    derivatives: dict[int, Var] = factory.get_diff_var_dict()
    # Reuse expression objects so shared formulas retain their graph structure.
    block: Block = Block(name='', uid=6930,
        in_vars=list((variables[6928], variables[6927], variables[6926], variables[6925])),
        out_vars=list((variables[6924], variables[6923], variables[6922], variables[6921])),
        external_mapping=dict(((enums.VarPowerFlowReferenceType.Vaf, variables[6927]), (enums.VarPowerFlowReferenceType.Vat, variables[6925]), (enums.VarPowerFlowReferenceType.Vmf, variables[6928]), (enums.VarPowerFlowReferenceType.Vmt, variables[6926]), (enums.VarPowerFlowReferenceType.Pf, variables[6924]), (enums.VarPowerFlowReferenceType.Pt, variables[6923]), (enums.VarPowerFlowReferenceType.Qf, variables[6922]), (enums.VarPowerFlowReferenceType.Qt, variables[6921]))),
        children=list((blocks[6929],)))
    return block


def _build_block_dgs_passive_branch_rms_shell_002(factory: VarFactory, blocks: dict[int, Block]) -> Block:
    """Construct DGS passive branch RMS shell.

    :param factory: Circuit-wide symbolic namespace.
    :param blocks: Already constructed children indexed by stable identity.
    :return: Complete block with its original equations and initialization.
    """
    variables: dict[int, Var] = factory.get_vars_dict()
    constants: dict[int, Const] = factory.get_const_dict()
    derivatives: dict[int, Var] = factory.get_diff_var_dict()
    # Reuse expression objects so shared formulas retain their graph structure.
    expr_000: Expr = BinOp(variables[6812], '/', variables[6818])
    expr_001: Expr = BinOp(expr_000, '**', constants[6919])
    expr_002: Expr = BinOp(variables[6819], '/', constants[6917])
    expr_003: Expr = BinOp(variables[6822], '+', expr_002)
    expr_004: Expr = BinOp(expr_001, '*', expr_003)
    expr_005: Expr = BinOp(variables[6822], '*', expr_000)
    expr_006: Expr = BinOp(variables[6810], '/', variables[6817])
    expr_007: Expr = BinOp(expr_005, '*', expr_006)
    expr_008: Expr = BinOp(variables[6811], '-', variables[6809])
    expr_009: Expr = Func(expr_008, 'cos')
    expr_010: Expr = BinOp(expr_007, '*', expr_009)
    expr_011: Expr = BinOp(expr_004, '-', expr_010)
    expr_012: Expr = BinOp(variables[6821], '*', expr_000)
    expr_013: Expr = BinOp(expr_012, '*', expr_006)
    expr_014: Expr = BinOp(variables[6811], '-', variables[6809])
    expr_015: Expr = BinOp(expr_014, '+', constants[6903])
    expr_016: Expr = Func(expr_015, 'cos')
    expr_017: Expr = BinOp(expr_013, '*', expr_016)
    expr_018: Expr = BinOp(expr_011, '+', expr_017)
    expr_019: Expr = BinOp(variables[6816], '*', expr_018)
    expr_020: Expr = BinOp(variables[6808], '-', expr_019)
    expr_021: Expr = BinOp(expr_006, '**', constants[6896])
    expr_022: Expr = BinOp(variables[6819], '/', constants[6894])
    expr_023: Expr = BinOp(variables[6822], '+', expr_022)
    expr_024: Expr = BinOp(expr_021, '*', expr_023)
    expr_025: Expr = BinOp(variables[6822], '*', expr_006)
    expr_026: Expr = BinOp(expr_025, '*', expr_000)
    expr_027: Expr = BinOp(variables[6809], '-', variables[6811])
    expr_028: Expr = Func(expr_027, 'cos')
    expr_029: Expr = BinOp(expr_026, '*', expr_028)
    expr_030: Expr = BinOp(expr_024, '-', expr_029)
    expr_031: Expr = BinOp(variables[6821], '*', expr_006)
    expr_032: Expr = BinOp(expr_031, '*', expr_000)
    expr_033: Expr = BinOp(variables[6809], '-', variables[6811])
    expr_034: Expr = BinOp(expr_033, '+', constants[6881])
    expr_035: Expr = Func(expr_034, 'cos')
    expr_036: Expr = BinOp(expr_032, '*', expr_035)
    expr_037: Expr = BinOp(expr_030, '+', expr_036)
    expr_038: Expr = BinOp(variables[6816], '*', expr_037)
    expr_039: Expr = BinOp(variables[6807], '-', expr_038)
    expr_040: Expr = BinOp(expr_000, '**', constants[6874])
    expr_041: Expr = UnOp('-', variables[6820])
    expr_042: Expr = BinOp(expr_041, '/', constants[6871])
    expr_043: Expr = BinOp(expr_042, '-', variables[6821])
    expr_044: Expr = BinOp(expr_040, '*', expr_043)
    expr_045: Expr = BinOp(variables[6822], '*', expr_000)
    expr_046: Expr = BinOp(expr_045, '*', expr_006)
    expr_047: Expr = BinOp(variables[6811], '-', variables[6809])
    expr_048: Expr = Func(expr_047, 'sin')
    expr_049: Expr = BinOp(expr_046, '*', expr_048)
    expr_050: Expr = BinOp(expr_044, '-', expr_049)
    expr_051: Expr = BinOp(variables[6821], '*', expr_000)
    expr_052: Expr = BinOp(expr_051, '*', expr_006)
    expr_053: Expr = BinOp(variables[6811], '-', variables[6809])
    expr_054: Expr = BinOp(expr_053, '+', constants[6858])
    expr_055: Expr = Func(expr_054, 'sin')
    expr_056: Expr = BinOp(expr_052, '*', expr_055)
    expr_057: Expr = BinOp(expr_050, '+', expr_056)
    expr_058: Expr = BinOp(variables[6816], '*', expr_057)
    expr_059: Expr = BinOp(variables[6806], '-', expr_058)
    expr_060: Expr = BinOp(expr_006, '**', constants[6851])
    expr_061: Expr = UnOp('-', variables[6820])
    expr_062: Expr = BinOp(expr_061, '/', constants[6848])
    expr_063: Expr = BinOp(expr_062, '-', variables[6821])
    expr_064: Expr = BinOp(expr_060, '*', expr_063)
    expr_065: Expr = BinOp(variables[6822], '*', expr_006)
    expr_066: Expr = BinOp(expr_065, '*', expr_000)
    expr_067: Expr = BinOp(variables[6809], '-', variables[6811])
    expr_068: Expr = Func(expr_067, 'sin')
    expr_069: Expr = BinOp(expr_066, '*', expr_068)
    expr_070: Expr = BinOp(expr_064, '-', expr_069)
    expr_071: Expr = BinOp(variables[6821], '*', expr_006)
    expr_072: Expr = BinOp(expr_071, '*', expr_000)
    expr_073: Expr = BinOp(variables[6809], '-', variables[6811])
    expr_074: Expr = BinOp(expr_073, '+', constants[6835])
    expr_075: Expr = Func(expr_074, 'sin')
    expr_076: Expr = BinOp(expr_072, '*', expr_075)
    expr_077: Expr = BinOp(expr_070, '+', expr_076)
    expr_078: Expr = BinOp(variables[6816], '*', expr_077)
    expr_079: Expr = BinOp(variables[6805], '-', expr_078)
    block: Block = Block(name='DGS passive branch RMS shell', uid=6813,
        algebraic_vars=list((variables[6808], variables[6807], variables[6806], variables[6805])),
        in_vars=list((variables[6812], variables[6811], variables[6810], variables[6809])),
        out_vars=list((variables[6808], variables[6807], variables[6806], variables[6805])),
        algebraic_eqs=list((expr_020, expr_039, expr_059, expr_079)),
        parameters=dict(((variables[6822], constants[6828]), (variables[6821], constants[6827]), (variables[6820], constants[6826]), (variables[6819], constants[6825]), (variables[6818], constants[6824]), (variables[6817], constants[6823]))),
        event_dict=dict(((variables[6816], constants[6815]),)),
        api_obj_mapping=dict(((enums.ParamPowerFlowReferenceType.g, variables[6822]), (enums.ParamPowerFlowReferenceType.b, variables[6821]), (enums.ParamPowerFlowReferenceType.bsh, variables[6820]), (enums.ParamPowerFlowReferenceType.shunt_g_pu, variables[6819]), (enums.ParamPowerFlowReferenceType.vtap_f, variables[6818]), (enums.ParamPowerFlowReferenceType.vtap_t, variables[6817]))))
    return block


def _build_block__003(factory: VarFactory, blocks: dict[int, Block]) -> Block:
    """Construct .

    :param factory: Circuit-wide symbolic namespace.
    :param blocks: Already constructed children indexed by stable identity.
    :return: Complete block with its original equations and initialization.
    """
    variables: dict[int, Var] = factory.get_vars_dict()
    constants: dict[int, Const] = factory.get_const_dict()
    derivatives: dict[int, Var] = factory.get_diff_var_dict()
    # Reuse expression objects so shared formulas retain their graph structure.
    block: Block = Block(name='', uid=6814,
        in_vars=list((variables[6812], variables[6811], variables[6810], variables[6809])),
        out_vars=list((variables[6808], variables[6807], variables[6806], variables[6805])),
        external_mapping=dict(((enums.VarPowerFlowReferenceType.Vaf, variables[6811]), (enums.VarPowerFlowReferenceType.Vat, variables[6809]), (enums.VarPowerFlowReferenceType.Vmf, variables[6812]), (enums.VarPowerFlowReferenceType.Vmt, variables[6810]), (enums.VarPowerFlowReferenceType.Pf, variables[6808]), (enums.VarPowerFlowReferenceType.Pt, variables[6807]), (enums.VarPowerFlowReferenceType.Qf, variables[6806]), (enums.VarPowerFlowReferenceType.Qt, variables[6805]))),
        children=list((blocks[6813],)))
    return block


def _build_block_rms_gsc_control_004(factory: VarFactory, blocks: dict[int, Block]) -> Block:
    """Construct RMS / GSC control.

    :param factory: Circuit-wide symbolic namespace.
    :param blocks: Already constructed children indexed by stable identity.
    :return: Complete block with its original equations and initialization.
    """
    variables: dict[int, Var] = factory.get_vars_dict()
    constants: dict[int, Const] = factory.get_const_dict()
    derivatives: dict[int, Var] = factory.get_diff_var_dict()
    # Reuse expression objects so shared formulas retain their graph structure.
    expr_000: Expr = BinOp(constants[6804], '*', variables[4221])
    expr_001: Expr = Func(variables[4220], 'cos')
    expr_002: Expr = BinOp(variables[4213], '*', expr_001)
    expr_003: Expr = Func(variables[4220], 'sin')
    expr_004: Expr = BinOp(variables[4212], '*', expr_003)
    expr_005: Expr = BinOp(expr_002, '+', expr_004)
    expr_006: Expr = BinOp(expr_000, '*', expr_005)
    expr_007: Expr = BinOp(variables[4219], '-', expr_006)
    expr_008: Expr = BinOp(constants[6795], '*', variables[4221])
    expr_009: Expr = Func(variables[4220], 'sin')
    expr_010: Expr = BinOp(variables[4213], '*', expr_009)
    expr_011: Expr = Func(variables[4220], 'cos')
    expr_012: Expr = BinOp(variables[4212], '*', expr_011)
    expr_013: Expr = BinOp(expr_010, '-', expr_012)
    expr_014: Expr = BinOp(expr_008, '*', expr_013)
    expr_015: Expr = BinOp(variables[4218], '-', expr_014)
    expr_016: Expr = BinOp(variables[4219], '/', constants[6786])
    expr_017: Expr = BinOp(variables[4217], '-', expr_016)
    expr_018: Expr = BinOp(variables[4218], '/', constants[6783])
    expr_019: Expr = BinOp(variables[4216], '-', expr_018)
    expr_020: Expr = Func(variables[4220], 'cos')
    expr_021: Expr = BinOp(variables[4221], '*', expr_020)
    expr_022: Expr = BinOp(variables[4215], '-', expr_021)
    expr_023: Expr = Func(variables[4220], 'sin')
    expr_024: Expr = BinOp(variables[4221], '*', expr_023)
    expr_025: Expr = BinOp(variables[4214], '-', expr_024)
    expr_026: Expr = BinOp(constants[6774], '*', variables[4213])
    expr_027: Expr = BinOp(variables[4215], '+', expr_026)
    expr_028: Expr = BinOp(constants[6771], '*', variables[4212])
    expr_029: Expr = BinOp(expr_027, '-', expr_028)
    expr_030: Expr = BinOp(expr_029, '-', variables[4428])
    expr_031: Expr = BinOp(constants[6767], '*', variables[4213])
    expr_032: Expr = BinOp(variables[4214], '+', expr_031)
    expr_033: Expr = BinOp(constants[6764], '*', variables[4212])
    expr_034: Expr = BinOp(expr_032, '+', expr_033)
    expr_035: Expr = BinOp(expr_034, '-', variables[4427])
    expr_036: Expr = BinOp(variables[4219], '/', constants[6706])
    expr_037: Expr = BinOp(variables[4218], '/', constants[6704])
    expr_038: Expr = Func(variables[4220], 'cos')
    expr_039: Expr = BinOp(variables[4221], '*', expr_038)
    expr_040: Expr = Func(variables[4220], 'sin')
    expr_041: Expr = BinOp(variables[4221], '*', expr_040)
    expr_042: Expr = Func(variables[4220], 'cos')
    expr_043: Expr = BinOp(variables[4219], '*', expr_042)
    expr_044: Expr = Func(variables[4220], 'sin')
    expr_045: Expr = BinOp(variables[4218], '*', expr_044)
    expr_046: Expr = BinOp(expr_043, '+', expr_045)
    expr_047: Expr = BinOp(constants[6658], '*', variables[4221])
    expr_048: Expr = BinOp(expr_046, '/', expr_047)
    expr_049: Expr = Func(variables[4220], 'sin')
    expr_050: Expr = BinOp(variables[4219], '*', expr_049)
    expr_051: Expr = Func(variables[4220], 'cos')
    expr_052: Expr = BinOp(variables[4218], '*', expr_051)
    expr_053: Expr = BinOp(expr_050, '-', expr_052)
    expr_054: Expr = BinOp(constants[6649], '*', variables[4221])
    expr_055: Expr = BinOp(expr_053, '/', expr_054)
    expr_056: Expr = Func(variables[4220], 'cos')
    expr_057: Expr = BinOp(variables[4221], '*', expr_056)
    expr_058: Expr = BinOp(variables[4219], '*', expr_056)
    expr_059: Expr = Func(variables[4220], 'sin')
    expr_060: Expr = BinOp(variables[4218], '*', expr_059)
    expr_061: Expr = BinOp(expr_058, '+', expr_060)
    expr_062: Expr = BinOp(constants[6658], '*', variables[4221])
    expr_063: Expr = BinOp(expr_061, '/', expr_062)
    expr_064: Expr = BinOp(constants[6682], '*', expr_063)
    expr_065: Expr = BinOp(expr_057, '+', expr_064)
    expr_066: Expr = BinOp(variables[4219], '*', expr_059)
    expr_067: Expr = BinOp(variables[4218], '*', expr_056)
    expr_068: Expr = BinOp(expr_066, '-', expr_067)
    expr_069: Expr = BinOp(constants[6649], '*', variables[4221])
    expr_070: Expr = BinOp(expr_068, '/', expr_069)
    expr_071: Expr = BinOp(constants[6673], '*', expr_070)
    expr_072: Expr = BinOp(expr_065, '-', expr_071)
    expr_073: Expr = Func(variables[4220], 'sin')
    expr_074: Expr = BinOp(variables[4221], '*', expr_073)
    expr_075: Expr = Func(variables[4220], 'cos')
    expr_076: Expr = BinOp(variables[4219], '*', expr_075)
    expr_077: Expr = BinOp(variables[4218], '*', expr_073)
    expr_078: Expr = BinOp(expr_076, '+', expr_077)
    expr_079: Expr = BinOp(constants[6658], '*', variables[4221])
    expr_080: Expr = BinOp(expr_078, '/', expr_079)
    expr_081: Expr = BinOp(constants[6663], '*', expr_080)
    expr_082: Expr = BinOp(expr_074, '+', expr_081)
    expr_083: Expr = BinOp(variables[4219], '*', expr_073)
    expr_084: Expr = BinOp(variables[4218], '*', expr_075)
    expr_085: Expr = BinOp(expr_083, '-', expr_084)
    expr_086: Expr = BinOp(constants[6649], '*', variables[4221])
    expr_087: Expr = BinOp(expr_085, '/', expr_086)
    expr_088: Expr = BinOp(constants[6653], '*', expr_087)
    expr_089: Expr = BinOp(expr_082, '+', expr_088)
    expr_090: Expr = BinOp(variables[4219], '/', constants[6706])
    expr_091: Expr = BinOp(variables[4218], '/', constants[6704])
    expr_092: Expr = Func(variables[4220], 'cos')
    expr_093: Expr = BinOp(variables[4221], '*', expr_092)
    expr_094: Expr = Func(variables[4220], 'sin')
    expr_095: Expr = BinOp(variables[4221], '*', expr_094)
    expr_096: Expr = Func(variables[4220], 'cos')
    expr_097: Expr = BinOp(variables[4219], '*', expr_096)
    expr_098: Expr = Func(variables[4220], 'sin')
    expr_099: Expr = BinOp(variables[4218], '*', expr_098)
    expr_100: Expr = BinOp(expr_097, '+', expr_099)
    expr_101: Expr = BinOp(constants[6658], '*', variables[4221])
    expr_102: Expr = BinOp(expr_100, '/', expr_101)
    expr_103: Expr = Func(variables[4220], 'sin')
    expr_104: Expr = BinOp(variables[4219], '*', expr_103)
    expr_105: Expr = Func(variables[4220], 'cos')
    expr_106: Expr = BinOp(variables[4218], '*', expr_105)
    expr_107: Expr = BinOp(expr_104, '-', expr_106)
    expr_108: Expr = BinOp(constants[6649], '*', variables[4221])
    expr_109: Expr = BinOp(expr_107, '/', expr_108)
    expr_110: Expr = Func(variables[4220], 'cos')
    expr_111: Expr = BinOp(variables[4221], '*', expr_110)
    expr_112: Expr = BinOp(variables[4219], '*', expr_110)
    expr_113: Expr = Func(variables[4220], 'sin')
    expr_114: Expr = BinOp(variables[4218], '*', expr_113)
    expr_115: Expr = BinOp(expr_112, '+', expr_114)
    expr_116: Expr = BinOp(constants[6658], '*', variables[4221])
    expr_117: Expr = BinOp(expr_115, '/', expr_116)
    expr_118: Expr = BinOp(constants[6682], '*', expr_117)
    expr_119: Expr = BinOp(expr_111, '+', expr_118)
    expr_120: Expr = BinOp(variables[4219], '*', expr_113)
    expr_121: Expr = BinOp(variables[4218], '*', expr_110)
    expr_122: Expr = BinOp(expr_120, '-', expr_121)
    expr_123: Expr = BinOp(constants[6649], '*', variables[4221])
    expr_124: Expr = BinOp(expr_122, '/', expr_123)
    expr_125: Expr = BinOp(constants[6673], '*', expr_124)
    expr_126: Expr = BinOp(expr_119, '-', expr_125)
    expr_127: Expr = Func(variables[4220], 'sin')
    expr_128: Expr = BinOp(variables[4221], '*', expr_127)
    expr_129: Expr = Func(variables[4220], 'cos')
    expr_130: Expr = BinOp(variables[4219], '*', expr_129)
    expr_131: Expr = BinOp(variables[4218], '*', expr_127)
    expr_132: Expr = BinOp(expr_130, '+', expr_131)
    expr_133: Expr = BinOp(constants[6658], '*', variables[4221])
    expr_134: Expr = BinOp(expr_132, '/', expr_133)
    expr_135: Expr = BinOp(constants[6663], '*', expr_134)
    expr_136: Expr = BinOp(expr_128, '+', expr_135)
    expr_137: Expr = BinOp(variables[4219], '*', expr_127)
    expr_138: Expr = BinOp(variables[4218], '*', expr_129)
    expr_139: Expr = BinOp(expr_137, '-', expr_138)
    expr_140: Expr = BinOp(constants[6649], '*', variables[4221])
    expr_141: Expr = BinOp(expr_139, '/', expr_140)
    expr_142: Expr = BinOp(constants[6653], '*', expr_141)
    expr_143: Expr = BinOp(expr_136, '+', expr_142)
    block: Block = Block(name='RMS / GSC control', uid=4211,
        algebraic_vars=list((variables[4219], variables[4218], variables[4217], variables[4216], variables[4215], variables[4214], variables[4213], variables[4212])),
        in_vars=list((variables[4221], variables[4220], variables[4428], variables[4427])),
        out_vars=list((variables[4219], variables[4218], variables[4217], variables[4216], variables[4215], variables[4214], variables[4213], variables[4212])),
        algebraic_eqs=list((expr_007, expr_015, expr_017, expr_019, expr_022, expr_025, expr_030, expr_035)),
        init_eqs=dict(((variables[4217], expr_036), (variables[4216], expr_037), (variables[4215], expr_039), (variables[4214], expr_041), (variables[4213], expr_048), (variables[4212], expr_055), (variables[4428], expr_072), (variables[4427], expr_089))),
        post_init_seed_eqs=dict(((variables[4217], expr_090), (variables[4216], expr_091), (variables[4215], expr_093), (variables[4214], expr_095), (variables[4213], expr_102), (variables[4212], expr_109), (variables[4428], expr_126), (variables[4427], expr_143))),
        external_mapping=dict(((enums.VarPowerFlowReferenceType.Vm, variables[4221]), (enums.VarPowerFlowReferenceType.Va, variables[4220]), (enums.VarPowerFlowReferenceType.P, variables[4219]), (enums.VarPowerFlowReferenceType.Q, variables[4218]))))
    return block


def _build_block_1_1_st_005(factory: VarFactory, blocks: dict[int, Block]) -> Block:
    """Construct 1/(1+sT).

    :param factory: Circuit-wide symbolic namespace.
    :param blocks: Already constructed children indexed by stable identity.
    :return: Complete block with its original equations and initialization.
    """
    variables: dict[int, Var] = factory.get_vars_dict()
    constants: dict[int, Const] = factory.get_const_dict()
    derivatives: dict[int, Var] = factory.get_diff_var_dict()
    # Reuse expression objects so shared formulas retain their graph structure.
    expr_000: Expr = BinOp(variables[6509], '-', variables[6547])
    expr_001: Expr = Func(variables[6629], 'heaviside')
    expr_002: Expr = UnOp('-', variables[6629])
    expr_003: Expr = Func(expr_002, 'heaviside')
    expr_004: Expr = BinOp(expr_001, '+', expr_003)
    expr_005: Expr = BinOp(expr_004, '*', variables[6629])
    expr_006: Expr = BinOp(constants[6638], '-', expr_004)
    expr_007: Expr = BinOp(expr_006, '*', constants[6636])
    expr_008: Expr = BinOp(expr_005, '+', expr_007)
    expr_009: Expr = BinOp(expr_000, '/', expr_008)
    expr_010: Expr = BinOp(variables[6605], '-', variables[6547])
    expr_011: Comparison = Comparison(variables[6629], CmpOp.GT, constants[6632])
    block: Block = Block(name='1/(1+sT)', uid=6526,
        state_vars=list((variables[6547],)),
        algebraic_vars=list((variables[6605],)),
        diff_vars=list((derivatives[6630],)),
        in_vars=list((variables[6509],)),
        out_vars=list((variables[6605],)),
        state_eqs=list((expr_009,)),
        algebraic_eqs=list((expr_010,)),
        inequalities=list((expr_011,)),
        event_dict=dict(((variables[6629], variables[6528]),)))
    return block


def _build_block_1_s_006(factory: VarFactory, blocks: dict[int, Block]) -> Block:
    """Construct 1/s.

    :param factory: Circuit-wide symbolic namespace.
    :param blocks: Already constructed children indexed by stable identity.
    :return: Complete block with its original equations and initialization.
    """
    variables: dict[int, Var] = factory.get_vars_dict()
    constants: dict[int, Const] = factory.get_const_dict()
    derivatives: dict[int, Var] = factory.get_diff_var_dict()
    # Reuse expression objects so shared formulas retain their graph structure.
    expr_000: Expr = BinOp(variables[5526], '-', variables[6541])
    block: Block = Block(name='1/s', uid=6525,
        state_vars=list((variables[6541],)),
        algebraic_vars=list((variables[5526],)),
        diff_vars=list((derivatives[6627],)),
        in_vars=list((variables[6563],)),
        out_vars=list((variables[5526],)),
        state_eqs=list((variables[6563],)),
        algebraic_eqs=list((expr_000,)))
    return block


def _build_block_2pi_007(factory: VarFactory, blocks: dict[int, Block]) -> Block:
    """Construct 2PI.

    :param factory: Circuit-wide symbolic namespace.
    :param blocks: Already constructed children indexed by stable identity.
    :return: Complete block with its original equations and initialization.
    """
    variables: dict[int, Var] = factory.get_vars_dict()
    constants: dict[int, Const] = factory.get_const_dict()
    derivatives: dict[int, Var] = factory.get_diff_var_dict()
    # Reuse expression objects so shared formulas retain their graph structure.
    expr_000: Expr = BinOp(variables[6593], '-', constants[6626])
    block: Block = Block(name='2PI', uid=6524,
        algebraic_vars=list((variables[6593],)),
        out_vars=list((variables[6593],)),
        algebraic_eqs=list((expr_000,)))
    return block


def _build_block_c_008(factory: VarFactory, blocks: dict[int, Block]) -> Block:
    """Construct C.

    :param factory: Circuit-wide symbolic namespace.
    :param blocks: Already constructed children indexed by stable identity.
    :return: Complete block with its original equations and initialization.
    """
    variables: dict[int, Var] = factory.get_vars_dict()
    constants: dict[int, Const] = factory.get_const_dict()
    derivatives: dict[int, Var] = factory.get_diff_var_dict()
    # Reuse expression objects so shared formulas retain their graph structure.
    expr_000: Expr = BinOp(variables[6594], '-', variables[6623])
    block: Block = Block(name='C', uid=6523,
        algebraic_vars=list((variables[6594],)),
        out_vars=list((variables[6594],)),
        algebraic_eqs=list((expr_000,)),
        event_dict=dict(((variables[6623], variables[6532]),)))
    return block


def _build_block_cos_009(factory: VarFactory, blocks: dict[int, Block]) -> Block:
    """Construct COS.

    :param factory: Circuit-wide symbolic namespace.
    :param blocks: Already constructed children indexed by stable identity.
    :return: Complete block with its original equations and initialization.
    """
    variables: dict[int, Var] = factory.get_vars_dict()
    constants: dict[int, Const] = factory.get_const_dict()
    derivatives: dict[int, Var] = factory.get_diff_var_dict()
    # Reuse expression objects so shared formulas retain their graph structure.
    expr_000: Expr = Func(variables[6542], 'cos')
    expr_001: Expr = BinOp(variables[6565], '-', expr_000)
    block: Block = Block(name='COS', uid=6522,
        algebraic_vars=list((variables[6565],)),
        in_vars=list((variables[6542],)),
        out_vars=list((variables[6565],)),
        algebraic_eqs=list((expr_001,)))
    return block


def _build_block_cos_010(factory: VarFactory, blocks: dict[int, Block]) -> Block:
    """Construct COS.

    :param factory: Circuit-wide symbolic namespace.
    :param blocks: Already constructed children indexed by stable identity.
    :return: Complete block with its original equations and initialization.
    """
    variables: dict[int, Var] = factory.get_vars_dict()
    constants: dict[int, Const] = factory.get_const_dict()
    derivatives: dict[int, Var] = factory.get_diff_var_dict()
    # Reuse expression objects so shared formulas retain their graph structure.
    expr_000: Expr = Func(variables[6542], 'cos')
    expr_001: Expr = BinOp(variables[4429], '-', expr_000)
    block: Block = Block(name='COS', uid=6521,
        algebraic_vars=list((variables[4429],)),
        in_vars=list((variables[6542],)),
        out_vars=list((variables[4429],)),
        algebraic_eqs=list((expr_001,)))
    return block


def _build_block_divisor_011(factory: VarFactory, blocks: dict[int, Block]) -> Block:
    """Construct Divisor.

    :param factory: Circuit-wide symbolic namespace.
    :param blocks: Already constructed children indexed by stable identity.
    :return: Complete block with its original equations and initialization.
    """
    variables: dict[int, Var] = factory.get_vars_dict()
    constants: dict[int, Const] = factory.get_const_dict()
    derivatives: dict[int, Var] = factory.get_diff_var_dict()
    # Reuse expression objects so shared formulas retain their graph structure.
    expr_000: Expr = BinOp(variables[6579], '/', variables[6580])
    expr_001: Expr = BinOp(variables[6511], '-', expr_000)
    expr_002: Expr = BinOp(variables[6579], '/', variables[6580])
    block: Block = Block(name='Divisor', uid=6520,
        algebraic_vars=list((variables[6511],)),
        in_vars=list((variables[6579], variables[6580])),
        out_vars=list((variables[6511],)),
        algebraic_eqs=list((expr_001,)),
        post_init_seed_eqs=dict(((variables[6511], expr_002),)))
    return block


def _build_block_divisor_1_012(factory: VarFactory, blocks: dict[int, Block]) -> Block:
    """Construct Divisor(1).

    :param factory: Circuit-wide symbolic namespace.
    :param blocks: Already constructed children indexed by stable identity.
    :return: Complete block with its original equations and initialization.
    """
    variables: dict[int, Var] = factory.get_vars_dict()
    constants: dict[int, Const] = factory.get_const_dict()
    derivatives: dict[int, Var] = factory.get_diff_var_dict()
    # Reuse expression objects so shared formulas retain their graph structure.
    expr_000: Expr = BinOp(variables[6579], '/', variables[6593])
    expr_001: Expr = BinOp(variables[6510], '-', expr_000)
    expr_002: Expr = BinOp(variables[6579], '/', variables[6593])
    block: Block = Block(name='Divisor(1)', uid=6519,
        algebraic_vars=list((variables[6510],)),
        in_vars=list((variables[6579], variables[6593])),
        out_vars=list((variables[6510],)),
        algebraic_eqs=list((expr_001,)),
        post_init_seed_eqs=dict(((variables[6510], expr_002),)))
    return block


def _build_block_kp_ki_s_013(factory: VarFactory, blocks: dict[int, Block]) -> Block:
    """Construct Kp+Ki/s.

    :param factory: Circuit-wide symbolic namespace.
    :param blocks: Already constructed children indexed by stable identity.
    :return: Complete block with its original equations and initialization.
    """
    variables: dict[int, Var] = factory.get_vars_dict()
    constants: dict[int, Const] = factory.get_const_dict()
    derivatives: dict[int, Var] = factory.get_diff_var_dict()
    # Reuse expression objects so shared formulas retain their graph structure.
    expr_000: Expr = BinOp(variables[6606], '*', variables[6605])
    expr_001: Expr = BinOp(variables[6607], '*', variables[6605])
    expr_002: Expr = BinOp(expr_001, '+', variables[6561])
    expr_003: Expr = BinOp(variables[6563], '-', expr_002)
    block: Block = Block(name='Kp+Ki/s', uid=6518,
        state_vars=list((variables[6561],)),
        algebraic_vars=list((variables[6563],)),
        diff_vars=list((derivatives[6608],)),
        in_vars=list((variables[6605],)),
        out_vars=list((variables[6563],)),
        state_eqs=list((expr_000,)),
        algebraic_eqs=list((expr_003,)),
        event_dict=dict(((variables[6607], variables[6536]), (variables[6606], variables[6534]))))
    return block


def _build_block_modulo_014(factory: VarFactory, blocks: dict[int, Block]) -> Block:
    """Construct MODULO.

    :param factory: Circuit-wide symbolic namespace.
    :param blocks: Already constructed children indexed by stable identity.
    :return: Complete block with its original equations and initialization.
    """
    variables: dict[int, Var] = factory.get_vars_dict()
    constants: dict[int, Const] = factory.get_const_dict()
    derivatives: dict[int, Var] = factory.get_diff_var_dict()
    # Reuse expression objects so shared formulas retain their graph structure.
    expr_000: Expr = BinOp(variables[5526], '/', variables[6599])
    expr_001: Expr = Func(expr_000, 'floor')
    expr_002: Expr = BinOp(expr_001, '*', variables[6599])
    expr_003: Expr = BinOp(variables[5526], '-', expr_002)
    expr_004: Expr = BinOp(variables[6542], '-', expr_003)
    block: Block = Block(name='MODULO', uid=6517,
        algebraic_vars=list((variables[6542],)),
        in_vars=list((variables[5526],)),
        out_vars=list((variables[6542],)),
        algebraic_eqs=list((expr_004,)),
        event_dict=dict(((variables[6599], constants[6598]),)))
    return block


def _build_block_multiplier_2_015(factory: VarFactory, blocks: dict[int, Block]) -> Block:
    """Construct Multiplier(2).

    :param factory: Circuit-wide symbolic namespace.
    :param blocks: Already constructed children indexed by stable identity.
    :return: Complete block with its original equations and initialization.
    """
    variables: dict[int, Var] = factory.get_vars_dict()
    constants: dict[int, Const] = factory.get_const_dict()
    derivatives: dict[int, Var] = factory.get_diff_var_dict()
    # Reuse expression objects so shared formulas retain their graph structure.
    expr_000: Expr = BinOp(variables[6594], '*', variables[6593])
    expr_001: Expr = BinOp(variables[6580], '-', expr_000)
    expr_002: Expr = BinOp(variables[6594], '*', variables[6593])
    block: Block = Block(name='Multiplier(2)', uid=6516,
        algebraic_vars=list((variables[6580],)),
        in_vars=list((variables[6594], variables[6593])),
        out_vars=list((variables[6580],)),
        algebraic_eqs=list((expr_001,)),
        post_init_seed_eqs=dict(((variables[6580], expr_002),)))
    return block


def _build_block_sin_016(factory: VarFactory, blocks: dict[int, Block]) -> Block:
    """Construct SIN.

    :param factory: Circuit-wide symbolic namespace.
    :param blocks: Already constructed children indexed by stable identity.
    :return: Complete block with its original equations and initialization.
    """
    variables: dict[int, Var] = factory.get_vars_dict()
    constants: dict[int, Const] = factory.get_const_dict()
    derivatives: dict[int, Var] = factory.get_diff_var_dict()
    # Reuse expression objects so shared formulas retain their graph structure.
    expr_000: Expr = Func(variables[6542], 'sin')
    expr_001: Expr = BinOp(variables[4430], '-', expr_000)
    block: Block = Block(name='SIN', uid=6515,
        algebraic_vars=list((variables[4430],)),
        in_vars=list((variables[6542],)),
        out_vars=list((variables[4430],)),
        algebraic_eqs=list((expr_001,)))
    return block


def _build_block_sin_017(factory: VarFactory, blocks: dict[int, Block]) -> Block:
    """Construct SIN.

    :param factory: Circuit-wide symbolic namespace.
    :param blocks: Already constructed children indexed by stable identity.
    :return: Complete block with its original equations and initialization.
    """
    variables: dict[int, Var] = factory.get_vars_dict()
    constants: dict[int, Const] = factory.get_const_dict()
    derivatives: dict[int, Var] = factory.get_diff_var_dict()
    # Reuse expression objects so shared formulas retain their graph structure.
    expr_000: Expr = Func(variables[6542], 'sin')
    expr_001: Expr = BinOp(variables[6566], '-', expr_000)
    block: Block = Block(name='SIN', uid=6514,
        algebraic_vars=list((variables[6566],)),
        in_vars=list((variables[6542],)),
        out_vars=list((variables[6566],)),
        algebraic_eqs=list((expr_001,)))
    return block


def _build_block_summation_point_018(factory: VarFactory, blocks: dict[int, Block]) -> Block:
    """Construct Summation Point.

    :param factory: Circuit-wide symbolic namespace.
    :param blocks: Already constructed children indexed by stable identity.
    :return: Complete block with its original equations and initialization.
    """
    variables: dict[int, Var] = factory.get_vars_dict()
    constants: dict[int, Const] = factory.get_const_dict()
    derivatives: dict[int, Var] = factory.get_diff_var_dict()
    # Reuse expression objects so shared formulas retain their graph structure.
    expr_000: Expr = BinOp(constants[6587], '*', variables[6580])
    expr_001: Expr = BinOp(constants[6588], '+', expr_000)
    expr_002: Expr = BinOp(constants[6584], '*', variables[6563])
    expr_003: Expr = BinOp(expr_001, '+', expr_002)
    expr_004: Expr = BinOp(variables[6579], '-', expr_003)
    block: Block = Block(name='Summation Point', uid=6513,
        algebraic_vars=list((variables[6579],)),
        in_vars=list((variables[6580], variables[6563])),
        out_vars=list((variables[6579],)),
        algebraic_eqs=list((expr_004,)))
    return block


def _build_block_ab2dq1_019(factory: VarFactory, blocks: dict[int, Block]) -> Block:
    """Construct ab2dq1.

    :param factory: Circuit-wide symbolic namespace.
    :param blocks: Already constructed children indexed by stable identity.
    :return: Complete block with its original equations and initialization.
    """
    variables: dict[int, Var] = factory.get_vars_dict()
    constants: dict[int, Const] = factory.get_const_dict()
    derivatives: dict[int, Var] = factory.get_diff_var_dict()
    # Reuse expression objects so shared formulas retain their graph structure.
    expr_000: Expr = BinOp(variables[6565], '*', variables[4244])
    expr_001: Expr = BinOp(variables[6566], '*', variables[4243])
    expr_002: Expr = BinOp(expr_000, '+', expr_001)
    expr_003: Expr = BinOp(expr_002, '*', variables[6567])
    expr_004: Expr = BinOp(variables[6564], '-', expr_003)
    expr_005: Expr = UnOp('-', variables[6566])
    expr_006: Expr = BinOp(expr_005, '*', variables[4244])
    expr_007: Expr = BinOp(variables[6565], '*', variables[4243])
    expr_008: Expr = BinOp(expr_006, '+', expr_007)
    expr_009: Expr = BinOp(expr_008, '*', variables[6567])
    expr_010: Expr = BinOp(variables[6509], '-', expr_009)
    block: Block = Block(name='ab2dq1', uid=6512,
        algebraic_vars=list((variables[6564], variables[6509])),
        in_vars=list((variables[4244], variables[4243], variables[6566], variables[6565])),
        out_vars=list((variables[6564], variables[6509])),
        algebraic_eqs=list((expr_004, expr_010)),
        event_dict=dict(((variables[6567], variables[6530]),)))
    return block


def _build_block_pll_uq_020(factory: VarFactory, blocks: dict[int, Block]) -> Block:
    """Construct PLL_Uq.

    :param factory: Circuit-wide symbolic namespace.
    :param blocks: Already constructed children indexed by stable identity.
    :return: Complete block with its original equations and initialization.
    """
    variables: dict[int, Var] = factory.get_vars_dict()
    constants: dict[int, Const] = factory.get_const_dict()
    derivatives: dict[int, Var] = factory.get_diff_var_dict()
    # Reuse expression objects so shared formulas retain their graph structure.
    expr_000: Expr = Func(variables[4244], 'heaviside')
    expr_001: Expr = UnOp('-', variables[4244])
    expr_002: Expr = Func(expr_001, 'heaviside')
    expr_003: Expr = BinOp(expr_000, '+', expr_002)
    expr_004: Expr = BinOp(expr_003, '*', variables[4244])
    expr_005: Expr = BinOp(constants[6554], '-', expr_003)
    expr_006: Expr = BinOp(expr_005, '*', constants[6552])
    expr_007: Expr = BinOp(expr_004, '+', expr_006)
    expr_008: Expr = BinOp(variables[4243], '/', expr_007)
    expr_009: Expr = Func(expr_008, 'atan')
    block: Block = Block(name='PLL_Uq', uid=4193,
        in_vars=list((variables[4244], variables[4243])),
        out_vars=list((variables[4430], variables[4429], variables[6511], variables[6510], variables[5526], variables[6509])),
        init_eqs=dict(((variables[6563], constants[6562]), (variables[6561], constants[6560]), (variables[6541], expr_009), (variables[6547], constants[6546]), (variables[6510], variables[6532]), (variables[6511], constants[6545]), (variables[6544], constants[6543]), (variables[6542], variables[6541]), (variables[6509], constants[6540]), (variables[5526], constants[6539]), (variables[4430], constants[6538]), (variables[4429], constants[6537]))),
        event_dict=dict(((variables[6536], constants[6535]), (variables[6534], constants[6533]), (variables[6532], constants[6531]), (variables[6530], constants[6529]), (variables[6528], constants[6527]))),
        children=list((blocks[6526], blocks[6525], blocks[6524], blocks[6523], blocks[6522], blocks[6521], blocks[6520], blocks[6519], blocks[6518], blocks[6517], blocks[6516], blocks[6515], blocks[6514], blocks[6513], blocks[6512])))
    return block


def _build_block_lpf_021(factory: VarFactory, blocks: dict[int, Block]) -> Block:
    """Construct LPF.

    :param factory: Circuit-wide symbolic namespace.
    :param blocks: Already constructed children indexed by stable identity.
    :return: Complete block with its original equations and initialization.
    """
    variables: dict[int, Var] = factory.get_vars_dict()
    constants: dict[int, Const] = factory.get_const_dict()
    derivatives: dict[int, Var] = factory.get_diff_var_dict()
    # Reuse expression objects so shared formulas retain their graph structure.
    expr_000: Expr = BinOp(variables[6429], '-', variables[6427])
    expr_001: Expr = Func(variables[6496], 'heaviside')
    expr_002: Expr = UnOp('-', variables[6496])
    expr_003: Expr = Func(expr_002, 'heaviside')
    expr_004: Expr = BinOp(expr_001, '+', expr_003)
    expr_005: Expr = BinOp(expr_004, '*', variables[6496])
    expr_006: Expr = BinOp(constants[6163], '-', expr_004)
    expr_007: Expr = BinOp(expr_006, '*', constants[6161])
    expr_008: Expr = BinOp(expr_005, '+', expr_007)
    expr_009: Expr = BinOp(expr_000, '/', expr_008)
    expr_010: Expr = BinOp(variables[5527], '-', variables[6427])
    block: Block = Block(name='LPF', uid=6416,
        state_vars=list((variables[6427],)),
        algebraic_vars=list((variables[5527],)),
        diff_vars=list((derivatives[6497],)),
        in_vars=list((variables[6429],)),
        out_vars=list((variables[5527],)),
        state_eqs=list((expr_009,)),
        algebraic_eqs=list((expr_010,)),
        event_dict=dict(((variables[6496], variables[6422]),)))
    return block


def _build_block_lpf_022(factory: VarFactory, blocks: dict[int, Block]) -> Block:
    """Construct LPF.

    :param factory: Circuit-wide symbolic namespace.
    :param blocks: Already constructed children indexed by stable identity.
    :return: Complete block with its original equations and initialization.
    """
    variables: dict[int, Var] = factory.get_vars_dict()
    constants: dict[int, Const] = factory.get_const_dict()
    derivatives: dict[int, Var] = factory.get_diff_var_dict()
    # Reuse expression objects so shared formulas retain their graph structure.
    expr_000: Expr = BinOp(variables[6430], '-', variables[6428])
    expr_001: Expr = Func(variables[6483], 'heaviside')
    expr_002: Expr = UnOp('-', variables[6483])
    expr_003: Expr = Func(expr_002, 'heaviside')
    expr_004: Expr = BinOp(expr_001, '+', expr_003)
    expr_005: Expr = BinOp(expr_004, '*', variables[6483])
    expr_006: Expr = BinOp(constants[6163], '-', expr_004)
    expr_007: Expr = BinOp(expr_006, '*', constants[6161])
    expr_008: Expr = BinOp(expr_005, '+', expr_007)
    expr_009: Expr = BinOp(expr_000, '/', expr_008)
    expr_010: Expr = BinOp(variables[5528], '-', variables[6428])
    block: Block = Block(name='LPF', uid=6415,
        state_vars=list((variables[6428],)),
        algebraic_vars=list((variables[5528],)),
        diff_vars=list((derivatives[6484],)),
        in_vars=list((variables[6430],)),
        out_vars=list((variables[5528],)),
        state_eqs=list((expr_009,)),
        algebraic_eqs=list((expr_010,)),
        event_dict=dict(((variables[6483], variables[6422]),)))
    return block


def _build_block_lpf_023(factory: VarFactory, blocks: dict[int, Block]) -> Block:
    """Construct LPF.

    :param factory: Circuit-wide symbolic namespace.
    :param blocks: Already constructed children indexed by stable identity.
    :return: Complete block with its original equations and initialization.
    """
    variables: dict[int, Var] = factory.get_vars_dict()
    constants: dict[int, Const] = factory.get_const_dict()
    derivatives: dict[int, Var] = factory.get_diff_var_dict()
    # Reuse expression objects so shared formulas retain their graph structure.
    expr_000: Expr = BinOp(variables[6443], '-', variables[6425])
    expr_001: Expr = Func(variables[6470], 'heaviside')
    expr_002: Expr = UnOp('-', variables[6470])
    expr_003: Expr = Func(expr_002, 'heaviside')
    expr_004: Expr = BinOp(expr_001, '+', expr_003)
    expr_005: Expr = BinOp(expr_004, '*', variables[6470])
    expr_006: Expr = BinOp(constants[6163], '-', expr_004)
    expr_007: Expr = BinOp(expr_006, '*', constants[6161])
    expr_008: Expr = BinOp(expr_005, '+', expr_007)
    expr_009: Expr = BinOp(expr_000, '/', expr_008)
    expr_010: Expr = BinOp(variables[6409], '-', variables[6425])
    block: Block = Block(name='LPF', uid=6414,
        state_vars=list((variables[6425],)),
        algebraic_vars=list((variables[6409],)),
        diff_vars=list((derivatives[6471],)),
        in_vars=list((variables[6443],)),
        out_vars=list((variables[6409],)),
        state_eqs=list((expr_009,)),
        algebraic_eqs=list((expr_010,)),
        event_dict=dict(((variables[6470], variables[6422]),)))
    return block


def _build_block_lpf_024(factory: VarFactory, blocks: dict[int, Block]) -> Block:
    """Construct LPF.

    :param factory: Circuit-wide symbolic namespace.
    :param blocks: Already constructed children indexed by stable identity.
    :return: Complete block with its original equations and initialization.
    """
    variables: dict[int, Var] = factory.get_vars_dict()
    constants: dict[int, Const] = factory.get_const_dict()
    derivatives: dict[int, Var] = factory.get_diff_var_dict()
    # Reuse expression objects so shared formulas retain their graph structure.
    expr_000: Expr = BinOp(variables[6444], '-', variables[6426])
    expr_001: Expr = Func(variables[6457], 'heaviside')
    expr_002: Expr = UnOp('-', variables[6457])
    expr_003: Expr = Func(expr_002, 'heaviside')
    expr_004: Expr = BinOp(expr_001, '+', expr_003)
    expr_005: Expr = BinOp(expr_004, '*', variables[6457])
    expr_006: Expr = BinOp(constants[6163], '-', expr_004)
    expr_007: Expr = BinOp(expr_006, '*', constants[6161])
    expr_008: Expr = BinOp(expr_005, '+', expr_007)
    expr_009: Expr = BinOp(expr_000, '/', expr_008)
    expr_010: Expr = BinOp(variables[6410], '-', variables[6426])
    block: Block = Block(name='LPF', uid=6413,
        state_vars=list((variables[6426],)),
        algebraic_vars=list((variables[6410],)),
        diff_vars=list((derivatives[6458],)),
        in_vars=list((variables[6444],)),
        out_vars=list((variables[6410],)),
        state_eqs=list((expr_009,)),
        algebraic_eqs=list((expr_010,)),
        event_dict=dict(((variables[6457], variables[6422]),)))
    return block


def _build_block_ab2dq0_025(factory: VarFactory, blocks: dict[int, Block]) -> Block:
    """Construct ab2dq0.

    :param factory: Circuit-wide symbolic namespace.
    :param blocks: Already constructed children indexed by stable identity.
    :return: Complete block with its original equations and initialization.
    """
    variables: dict[int, Var] = factory.get_vars_dict()
    constants: dict[int, Const] = factory.get_const_dict()
    derivatives: dict[int, Var] = factory.get_diff_var_dict()
    # Reuse expression objects so shared formulas retain their graph structure.
    expr_000: Expr = BinOp(variables[6419], '*', variables[6418])
    expr_001: Expr = BinOp(variables[6420], '*', variables[6417])
    expr_002: Expr = BinOp(expr_000, '+', expr_001)
    expr_003: Expr = BinOp(expr_002, '*', variables[6445])
    expr_004: Expr = BinOp(variables[6444], '-', expr_003)
    expr_005: Expr = UnOp('-', variables[6420])
    expr_006: Expr = BinOp(expr_005, '*', variables[6418])
    expr_007: Expr = BinOp(variables[6419], '*', variables[6417])
    expr_008: Expr = BinOp(expr_006, '+', expr_007)
    expr_009: Expr = BinOp(expr_008, '*', variables[6445])
    expr_010: Expr = BinOp(variables[6443], '-', expr_009)
    block: Block = Block(name='ab2dq0', uid=6412,
        algebraic_vars=list((variables[6444], variables[6443])),
        in_vars=list((variables[6418], variables[6417], variables[6420], variables[6419])),
        out_vars=list((variables[6444], variables[6443])),
        algebraic_eqs=list((expr_004, expr_010)),
        event_dict=dict(((variables[6445], variables[6424]),)))
    return block


def _build_block_ab2dq0_026(factory: VarFactory, blocks: dict[int, Block]) -> Block:
    """Construct ab2dq0.

    :param factory: Circuit-wide symbolic namespace.
    :param blocks: Already constructed children indexed by stable identity.
    :return: Complete block with its original equations and initialization.
    """
    variables: dict[int, Var] = factory.get_vars_dict()
    constants: dict[int, Const] = factory.get_const_dict()
    derivatives: dict[int, Var] = factory.get_diff_var_dict()
    # Reuse expression objects so shared formulas retain their graph structure.
    expr_000: Expr = BinOp(variables[4429], '*', variables[4346])
    expr_001: Expr = BinOp(variables[4430], '*', variables[4345])
    expr_002: Expr = BinOp(expr_000, '+', expr_001)
    expr_003: Expr = BinOp(expr_002, '*', variables[6431])
    expr_004: Expr = BinOp(variables[6430], '-', expr_003)
    expr_005: Expr = UnOp('-', variables[4430])
    expr_006: Expr = BinOp(expr_005, '*', variables[4346])
    expr_007: Expr = BinOp(variables[4429], '*', variables[4345])
    expr_008: Expr = BinOp(expr_006, '+', expr_007)
    expr_009: Expr = BinOp(expr_008, '*', variables[6431])
    expr_010: Expr = BinOp(variables[6429], '-', expr_009)
    block: Block = Block(name='ab2dq0', uid=6411,
        algebraic_vars=list((variables[6430], variables[6429])),
        in_vars=list((variables[4346], variables[4345], variables[4430], variables[4429])),
        out_vars=list((variables[6430], variables[6429])),
        algebraic_eqs=list((expr_004, expr_010)),
        event_dict=dict(((variables[6431], variables[6424]),)))
    return block


def _build_block_alphabeta2dqpn_027(factory: VarFactory, blocks: dict[int, Block]) -> Block:
    """Construct alphabeta2dqpn.

    :param factory: Circuit-wide symbolic namespace.
    :param blocks: Already constructed children indexed by stable identity.
    :return: Complete block with its original equations and initialization.
    """
    variables: dict[int, Var] = factory.get_vars_dict()
    constants: dict[int, Const] = factory.get_const_dict()
    derivatives: dict[int, Var] = factory.get_diff_var_dict()
    # Reuse expression objects so shared formulas retain their graph structure.
    block: Block = Block(name='alphabeta2dqpn', uid=4204,
        in_vars=list((variables[4346], variables[4345], variables[4430], variables[4429])),
        out_vars=list((variables[5528], variables[5527], variables[6410], variables[6409])),
        init_eqs=dict(((variables[6428], variables[5528]), (variables[6427], variables[5527]), (variables[6426], variables[6410]), (variables[6425], variables[6409]), (variables[5528], constants[6122]), (variables[5527], constants[6121]), (variables[6410], constants[6120]), (variables[6409], constants[6119]), (variables[4430], constants[6118]), (variables[4429], constants[6117]))),
        event_dict=dict(((variables[6424], constants[6423]), (variables[6422], constants[6421]), (variables[6420], constants[6111]), (variables[6419], constants[6109]), (variables[6418], constants[6107]), (variables[6417], constants[6105]))),
        children=list((blocks[6416], blocks[6415], blocks[6414], blocks[6413], blocks[6412], blocks[6411])))
    return block


def _build_block_lpf_028(factory: VarFactory, blocks: dict[int, Block]) -> Block:
    """Construct LPF.

    :param factory: Circuit-wide symbolic namespace.
    :param blocks: Already constructed children indexed by stable identity.
    :return: Complete block with its original equations and initialization.
    """
    variables: dict[int, Var] = factory.get_vars_dict()
    constants: dict[int, Const] = factory.get_const_dict()
    derivatives: dict[int, Var] = factory.get_diff_var_dict()
    # Reuse expression objects so shared formulas retain their graph structure.
    expr_000: Expr = BinOp(variables[6329], '-', variables[6327])
    expr_001: Expr = Func(variables[6396], 'heaviside')
    expr_002: Expr = UnOp('-', variables[6396])
    expr_003: Expr = Func(expr_002, 'heaviside')
    expr_004: Expr = BinOp(expr_001, '+', expr_003)
    expr_005: Expr = BinOp(expr_004, '*', variables[6396])
    expr_006: Expr = BinOp(constants[6163], '-', expr_004)
    expr_007: Expr = BinOp(expr_006, '*', constants[6161])
    expr_008: Expr = BinOp(expr_005, '+', expr_007)
    expr_009: Expr = BinOp(expr_000, '/', expr_008)
    expr_010: Expr = BinOp(variables[5754], '-', variables[6327])
    block: Block = Block(name='LPF', uid=6316,
        state_vars=list((variables[6327],)),
        algebraic_vars=list((variables[5754],)),
        diff_vars=list((derivatives[6397],)),
        in_vars=list((variables[6329],)),
        out_vars=list((variables[5754],)),
        state_eqs=list((expr_009,)),
        algebraic_eqs=list((expr_010,)),
        event_dict=dict(((variables[6396], variables[6322]),)))
    return block


def _build_block_lpf_029(factory: VarFactory, blocks: dict[int, Block]) -> Block:
    """Construct LPF.

    :param factory: Circuit-wide symbolic namespace.
    :param blocks: Already constructed children indexed by stable identity.
    :return: Complete block with its original equations and initialization.
    """
    variables: dict[int, Var] = factory.get_vars_dict()
    constants: dict[int, Const] = factory.get_const_dict()
    derivatives: dict[int, Var] = factory.get_diff_var_dict()
    # Reuse expression objects so shared formulas retain their graph structure.
    expr_000: Expr = BinOp(variables[6330], '-', variables[6328])
    expr_001: Expr = Func(variables[6383], 'heaviside')
    expr_002: Expr = UnOp('-', variables[6383])
    expr_003: Expr = Func(expr_002, 'heaviside')
    expr_004: Expr = BinOp(expr_001, '+', expr_003)
    expr_005: Expr = BinOp(expr_004, '*', variables[6383])
    expr_006: Expr = BinOp(constants[6163], '-', expr_004)
    expr_007: Expr = BinOp(expr_006, '*', constants[6161])
    expr_008: Expr = BinOp(expr_005, '+', expr_007)
    expr_009: Expr = BinOp(expr_000, '/', expr_008)
    expr_010: Expr = BinOp(variables[5755], '-', variables[6328])
    block: Block = Block(name='LPF', uid=6315,
        state_vars=list((variables[6328],)),
        algebraic_vars=list((variables[5755],)),
        diff_vars=list((derivatives[6384],)),
        in_vars=list((variables[6330],)),
        out_vars=list((variables[5755],)),
        state_eqs=list((expr_009,)),
        algebraic_eqs=list((expr_010,)),
        event_dict=dict(((variables[6383], variables[6322]),)))
    return block


def _build_block_lpf_030(factory: VarFactory, blocks: dict[int, Block]) -> Block:
    """Construct LPF.

    :param factory: Circuit-wide symbolic namespace.
    :param blocks: Already constructed children indexed by stable identity.
    :return: Complete block with its original equations and initialization.
    """
    variables: dict[int, Var] = factory.get_vars_dict()
    constants: dict[int, Const] = factory.get_const_dict()
    derivatives: dict[int, Var] = factory.get_diff_var_dict()
    # Reuse expression objects so shared formulas retain their graph structure.
    expr_000: Expr = BinOp(variables[6343], '-', variables[6325])
    expr_001: Expr = Func(variables[6370], 'heaviside')
    expr_002: Expr = UnOp('-', variables[6370])
    expr_003: Expr = Func(expr_002, 'heaviside')
    expr_004: Expr = BinOp(expr_001, '+', expr_003)
    expr_005: Expr = BinOp(expr_004, '*', variables[6370])
    expr_006: Expr = BinOp(constants[6163], '-', expr_004)
    expr_007: Expr = BinOp(expr_006, '*', constants[6161])
    expr_008: Expr = BinOp(expr_005, '+', expr_007)
    expr_009: Expr = BinOp(expr_000, '/', expr_008)
    expr_010: Expr = BinOp(variables[6309], '-', variables[6325])
    block: Block = Block(name='LPF', uid=6314,
        state_vars=list((variables[6325],)),
        algebraic_vars=list((variables[6309],)),
        diff_vars=list((derivatives[6371],)),
        in_vars=list((variables[6343],)),
        out_vars=list((variables[6309],)),
        state_eqs=list((expr_009,)),
        algebraic_eqs=list((expr_010,)),
        event_dict=dict(((variables[6370], variables[6322]),)))
    return block


def _build_block_lpf_031(factory: VarFactory, blocks: dict[int, Block]) -> Block:
    """Construct LPF.

    :param factory: Circuit-wide symbolic namespace.
    :param blocks: Already constructed children indexed by stable identity.
    :return: Complete block with its original equations and initialization.
    """
    variables: dict[int, Var] = factory.get_vars_dict()
    constants: dict[int, Const] = factory.get_const_dict()
    derivatives: dict[int, Var] = factory.get_diff_var_dict()
    # Reuse expression objects so shared formulas retain their graph structure.
    expr_000: Expr = BinOp(variables[6344], '-', variables[6326])
    expr_001: Expr = Func(variables[6357], 'heaviside')
    expr_002: Expr = UnOp('-', variables[6357])
    expr_003: Expr = Func(expr_002, 'heaviside')
    expr_004: Expr = BinOp(expr_001, '+', expr_003)
    expr_005: Expr = BinOp(expr_004, '*', variables[6357])
    expr_006: Expr = BinOp(constants[6163], '-', expr_004)
    expr_007: Expr = BinOp(expr_006, '*', constants[6161])
    expr_008: Expr = BinOp(expr_005, '+', expr_007)
    expr_009: Expr = BinOp(expr_000, '/', expr_008)
    expr_010: Expr = BinOp(variables[6310], '-', variables[6326])
    block: Block = Block(name='LPF', uid=6313,
        state_vars=list((variables[6326],)),
        algebraic_vars=list((variables[6310],)),
        diff_vars=list((derivatives[6358],)),
        in_vars=list((variables[6344],)),
        out_vars=list((variables[6310],)),
        state_eqs=list((expr_009,)),
        algebraic_eqs=list((expr_010,)),
        event_dict=dict(((variables[6357], variables[6322]),)))
    return block


def _build_block_ab2dq0_032(factory: VarFactory, blocks: dict[int, Block]) -> Block:
    """Construct ab2dq0.

    :param factory: Circuit-wide symbolic namespace.
    :param blocks: Already constructed children indexed by stable identity.
    :return: Complete block with its original equations and initialization.
    """
    variables: dict[int, Var] = factory.get_vars_dict()
    constants: dict[int, Const] = factory.get_const_dict()
    derivatives: dict[int, Var] = factory.get_diff_var_dict()
    # Reuse expression objects so shared formulas retain their graph structure.
    expr_000: Expr = BinOp(variables[6319], '*', variables[6318])
    expr_001: Expr = BinOp(variables[6320], '*', variables[6317])
    expr_002: Expr = BinOp(expr_000, '+', expr_001)
    expr_003: Expr = BinOp(expr_002, '*', variables[6345])
    expr_004: Expr = BinOp(variables[6344], '-', expr_003)
    expr_005: Expr = UnOp('-', variables[6320])
    expr_006: Expr = BinOp(expr_005, '*', variables[6318])
    expr_007: Expr = BinOp(variables[6319], '*', variables[6317])
    expr_008: Expr = BinOp(expr_006, '+', expr_007)
    expr_009: Expr = BinOp(expr_008, '*', variables[6345])
    expr_010: Expr = BinOp(variables[6343], '-', expr_009)
    block: Block = Block(name='ab2dq0', uid=6312,
        algebraic_vars=list((variables[6344], variables[6343])),
        in_vars=list((variables[6318], variables[6317], variables[6320], variables[6319])),
        out_vars=list((variables[6344], variables[6343])),
        algebraic_eqs=list((expr_004, expr_010)),
        event_dict=dict(((variables[6345], variables[6324]),)))
    return block


def _build_block_ab2dq0_033(factory: VarFactory, blocks: dict[int, Block]) -> Block:
    """Construct ab2dq0.

    :param factory: Circuit-wide symbolic namespace.
    :param blocks: Already constructed children indexed by stable identity.
    :return: Complete block with its original equations and initialization.
    """
    variables: dict[int, Var] = factory.get_vars_dict()
    constants: dict[int, Const] = factory.get_const_dict()
    derivatives: dict[int, Var] = factory.get_diff_var_dict()
    # Reuse expression objects so shared formulas retain their graph structure.
    expr_000: Expr = BinOp(variables[4429], '*', variables[4264])
    expr_001: Expr = BinOp(variables[4430], '*', variables[4263])
    expr_002: Expr = BinOp(expr_000, '+', expr_001)
    expr_003: Expr = BinOp(expr_002, '*', variables[6331])
    expr_004: Expr = BinOp(variables[6330], '-', expr_003)
    expr_005: Expr = UnOp('-', variables[4430])
    expr_006: Expr = BinOp(expr_005, '*', variables[4264])
    expr_007: Expr = BinOp(variables[4429], '*', variables[4263])
    expr_008: Expr = BinOp(expr_006, '+', expr_007)
    expr_009: Expr = BinOp(expr_008, '*', variables[6331])
    expr_010: Expr = BinOp(variables[6329], '-', expr_009)
    block: Block = Block(name='ab2dq0', uid=6311,
        algebraic_vars=list((variables[6330], variables[6329])),
        in_vars=list((variables[4264], variables[4263], variables[4430], variables[4429])),
        out_vars=list((variables[6330], variables[6329])),
        algebraic_eqs=list((expr_004, expr_010)),
        event_dict=dict(((variables[6331], variables[6324]),)))
    return block


def _build_block_alphabeta2dqpn_034(factory: VarFactory, blocks: dict[int, Block]) -> Block:
    """Construct alphabeta2dqpn.

    :param factory: Circuit-wide symbolic namespace.
    :param blocks: Already constructed children indexed by stable identity.
    :return: Complete block with its original equations and initialization.
    """
    variables: dict[int, Var] = factory.get_vars_dict()
    constants: dict[int, Const] = factory.get_const_dict()
    derivatives: dict[int, Var] = factory.get_diff_var_dict()
    # Reuse expression objects so shared formulas retain their graph structure.
    block: Block = Block(name='alphabeta2dqpn', uid=4205,
        in_vars=list((variables[4264], variables[4263], variables[4430], variables[4429])),
        out_vars=list((variables[5755], variables[5754], variables[6310], variables[6309])),
        init_eqs=dict(((variables[6328], variables[5755]), (variables[6327], variables[5754]), (variables[6326], variables[6310]), (variables[6325], variables[6309]), (variables[5755], constants[6122]), (variables[5754], constants[6121]), (variables[6310], constants[6120]), (variables[6309], constants[6119]), (variables[4430], constants[6118]), (variables[4429], constants[6117]))),
        event_dict=dict(((variables[6324], constants[6323]), (variables[6322], constants[6321]), (variables[6320], constants[6111]), (variables[6319], constants[6109]), (variables[6318], constants[6107]), (variables[6317], constants[6105]))),
        children=list((blocks[6316], blocks[6315], blocks[6314], blocks[6313], blocks[6312], blocks[6311])))
    return block


def _build_block_lpf_035(factory: VarFactory, blocks: dict[int, Block]) -> Block:
    """Construct LPF.

    :param factory: Circuit-wide symbolic namespace.
    :param blocks: Already constructed children indexed by stable identity.
    :return: Complete block with its original equations and initialization.
    """
    variables: dict[int, Var] = factory.get_vars_dict()
    constants: dict[int, Const] = factory.get_const_dict()
    derivatives: dict[int, Var] = factory.get_diff_var_dict()
    # Reuse expression objects so shared formulas retain their graph structure.
    expr_000: Expr = BinOp(variables[6229], '-', variables[6227])
    expr_001: Expr = Func(variables[6296], 'heaviside')
    expr_002: Expr = UnOp('-', variables[6296])
    expr_003: Expr = Func(expr_002, 'heaviside')
    expr_004: Expr = BinOp(expr_001, '+', expr_003)
    expr_005: Expr = BinOp(expr_004, '*', variables[6296])
    expr_006: Expr = BinOp(constants[6163], '-', expr_004)
    expr_007: Expr = BinOp(expr_006, '*', constants[6161])
    expr_008: Expr = BinOp(expr_005, '+', expr_007)
    expr_009: Expr = BinOp(expr_000, '/', expr_008)
    expr_010: Expr = BinOp(variables[4479], '-', variables[6227])
    block: Block = Block(name='LPF', uid=6216,
        state_vars=list((variables[6227],)),
        algebraic_vars=list((variables[4479],)),
        diff_vars=list((derivatives[6297],)),
        in_vars=list((variables[6229],)),
        out_vars=list((variables[4479],)),
        state_eqs=list((expr_009,)),
        algebraic_eqs=list((expr_010,)),
        event_dict=dict(((variables[6296], variables[6222]),)))
    return block


def _build_block_lpf_036(factory: VarFactory, blocks: dict[int, Block]) -> Block:
    """Construct LPF.

    :param factory: Circuit-wide symbolic namespace.
    :param blocks: Already constructed children indexed by stable identity.
    :return: Complete block with its original equations and initialization.
    """
    variables: dict[int, Var] = factory.get_vars_dict()
    constants: dict[int, Const] = factory.get_const_dict()
    derivatives: dict[int, Var] = factory.get_diff_var_dict()
    # Reuse expression objects so shared formulas retain their graph structure.
    expr_000: Expr = BinOp(variables[6230], '-', variables[6228])
    expr_001: Expr = Func(variables[6283], 'heaviside')
    expr_002: Expr = UnOp('-', variables[6283])
    expr_003: Expr = Func(expr_002, 'heaviside')
    expr_004: Expr = BinOp(expr_001, '+', expr_003)
    expr_005: Expr = BinOp(expr_004, '*', variables[6283])
    expr_006: Expr = BinOp(constants[6163], '-', expr_004)
    expr_007: Expr = BinOp(expr_006, '*', constants[6161])
    expr_008: Expr = BinOp(expr_005, '+', expr_007)
    expr_009: Expr = BinOp(expr_000, '/', expr_008)
    expr_010: Expr = BinOp(variables[4480], '-', variables[6228])
    block: Block = Block(name='LPF', uid=6215,
        state_vars=list((variables[6228],)),
        algebraic_vars=list((variables[4480],)),
        diff_vars=list((derivatives[6284],)),
        in_vars=list((variables[6230],)),
        out_vars=list((variables[4480],)),
        state_eqs=list((expr_009,)),
        algebraic_eqs=list((expr_010,)),
        event_dict=dict(((variables[6283], variables[6222]),)))
    return block


def _build_block_lpf_037(factory: VarFactory, blocks: dict[int, Block]) -> Block:
    """Construct LPF.

    :param factory: Circuit-wide symbolic namespace.
    :param blocks: Already constructed children indexed by stable identity.
    :return: Complete block with its original equations and initialization.
    """
    variables: dict[int, Var] = factory.get_vars_dict()
    constants: dict[int, Const] = factory.get_const_dict()
    derivatives: dict[int, Var] = factory.get_diff_var_dict()
    # Reuse expression objects so shared formulas retain their graph structure.
    expr_000: Expr = BinOp(variables[6243], '-', variables[6225])
    expr_001: Expr = Func(variables[6270], 'heaviside')
    expr_002: Expr = UnOp('-', variables[6270])
    expr_003: Expr = Func(expr_002, 'heaviside')
    expr_004: Expr = BinOp(expr_001, '+', expr_003)
    expr_005: Expr = BinOp(expr_004, '*', variables[6270])
    expr_006: Expr = BinOp(constants[6163], '-', expr_004)
    expr_007: Expr = BinOp(expr_006, '*', constants[6161])
    expr_008: Expr = BinOp(expr_005, '+', expr_007)
    expr_009: Expr = BinOp(expr_000, '/', expr_008)
    expr_010: Expr = BinOp(variables[6209], '-', variables[6225])
    block: Block = Block(name='LPF', uid=6214,
        state_vars=list((variables[6225],)),
        algebraic_vars=list((variables[6209],)),
        diff_vars=list((derivatives[6271],)),
        in_vars=list((variables[6243],)),
        out_vars=list((variables[6209],)),
        state_eqs=list((expr_009,)),
        algebraic_eqs=list((expr_010,)),
        event_dict=dict(((variables[6270], variables[6222]),)))
    return block


def _build_block_lpf_038(factory: VarFactory, blocks: dict[int, Block]) -> Block:
    """Construct LPF.

    :param factory: Circuit-wide symbolic namespace.
    :param blocks: Already constructed children indexed by stable identity.
    :return: Complete block with its original equations and initialization.
    """
    variables: dict[int, Var] = factory.get_vars_dict()
    constants: dict[int, Const] = factory.get_const_dict()
    derivatives: dict[int, Var] = factory.get_diff_var_dict()
    # Reuse expression objects so shared formulas retain their graph structure.
    expr_000: Expr = BinOp(variables[6244], '-', variables[6226])
    expr_001: Expr = Func(variables[6257], 'heaviside')
    expr_002: Expr = UnOp('-', variables[6257])
    expr_003: Expr = Func(expr_002, 'heaviside')
    expr_004: Expr = BinOp(expr_001, '+', expr_003)
    expr_005: Expr = BinOp(expr_004, '*', variables[6257])
    expr_006: Expr = BinOp(constants[6163], '-', expr_004)
    expr_007: Expr = BinOp(expr_006, '*', constants[6161])
    expr_008: Expr = BinOp(expr_005, '+', expr_007)
    expr_009: Expr = BinOp(expr_000, '/', expr_008)
    expr_010: Expr = BinOp(variables[6210], '-', variables[6226])
    block: Block = Block(name='LPF', uid=6213,
        state_vars=list((variables[6226],)),
        algebraic_vars=list((variables[6210],)),
        diff_vars=list((derivatives[6258],)),
        in_vars=list((variables[6244],)),
        out_vars=list((variables[6210],)),
        state_eqs=list((expr_009,)),
        algebraic_eqs=list((expr_010,)),
        event_dict=dict(((variables[6257], variables[6222]),)))
    return block


def _build_block_ab2dq0_039(factory: VarFactory, blocks: dict[int, Block]) -> Block:
    """Construct ab2dq0.

    :param factory: Circuit-wide symbolic namespace.
    :param blocks: Already constructed children indexed by stable identity.
    :return: Complete block with its original equations and initialization.
    """
    variables: dict[int, Var] = factory.get_vars_dict()
    constants: dict[int, Const] = factory.get_const_dict()
    derivatives: dict[int, Var] = factory.get_diff_var_dict()
    # Reuse expression objects so shared formulas retain their graph structure.
    expr_000: Expr = BinOp(variables[6219], '*', variables[6218])
    expr_001: Expr = BinOp(variables[6220], '*', variables[6217])
    expr_002: Expr = BinOp(expr_000, '+', expr_001)
    expr_003: Expr = BinOp(expr_002, '*', variables[6245])
    expr_004: Expr = BinOp(variables[6244], '-', expr_003)
    expr_005: Expr = UnOp('-', variables[6220])
    expr_006: Expr = BinOp(expr_005, '*', variables[6218])
    expr_007: Expr = BinOp(variables[6219], '*', variables[6217])
    expr_008: Expr = BinOp(expr_006, '+', expr_007)
    expr_009: Expr = BinOp(expr_008, '*', variables[6245])
    expr_010: Expr = BinOp(variables[6243], '-', expr_009)
    block: Block = Block(name='ab2dq0', uid=6212,
        algebraic_vars=list((variables[6244], variables[6243])),
        in_vars=list((variables[6218], variables[6217], variables[6220], variables[6219])),
        out_vars=list((variables[6244], variables[6243])),
        algebraic_eqs=list((expr_004, expr_010)),
        event_dict=dict(((variables[6245], variables[6224]),)))
    return block


def _build_block_ab2dq0_040(factory: VarFactory, blocks: dict[int, Block]) -> Block:
    """Construct ab2dq0.

    :param factory: Circuit-wide symbolic namespace.
    :param blocks: Already constructed children indexed by stable identity.
    :return: Complete block with its original equations and initialization.
    """
    variables: dict[int, Var] = factory.get_vars_dict()
    constants: dict[int, Const] = factory.get_const_dict()
    derivatives: dict[int, Var] = factory.get_diff_var_dict()
    # Reuse expression objects so shared formulas retain their graph structure.
    expr_000: Expr = BinOp(variables[4429], '*', variables[4244])
    expr_001: Expr = BinOp(variables[4430], '*', variables[4243])
    expr_002: Expr = BinOp(expr_000, '+', expr_001)
    expr_003: Expr = BinOp(expr_002, '*', variables[6231])
    expr_004: Expr = BinOp(variables[6230], '-', expr_003)
    expr_005: Expr = UnOp('-', variables[4430])
    expr_006: Expr = BinOp(expr_005, '*', variables[4244])
    expr_007: Expr = BinOp(variables[4429], '*', variables[4243])
    expr_008: Expr = BinOp(expr_006, '+', expr_007)
    expr_009: Expr = BinOp(expr_008, '*', variables[6231])
    expr_010: Expr = BinOp(variables[6229], '-', expr_009)
    block: Block = Block(name='ab2dq0', uid=6211,
        algebraic_vars=list((variables[6230], variables[6229])),
        in_vars=list((variables[4244], variables[4243], variables[4430], variables[4429])),
        out_vars=list((variables[6230], variables[6229])),
        algebraic_eqs=list((expr_004, expr_010)),
        event_dict=dict(((variables[6231], variables[6224]),)))
    return block


def _build_block_alphabeta2dqpn_041(factory: VarFactory, blocks: dict[int, Block]) -> Block:
    """Construct alphabeta2dqpn.

    :param factory: Circuit-wide symbolic namespace.
    :param blocks: Already constructed children indexed by stable identity.
    :return: Complete block with its original equations and initialization.
    """
    variables: dict[int, Var] = factory.get_vars_dict()
    constants: dict[int, Const] = factory.get_const_dict()
    derivatives: dict[int, Var] = factory.get_diff_var_dict()
    # Reuse expression objects so shared formulas retain their graph structure.
    block: Block = Block(name='alphabeta2dqpn', uid=4196,
        in_vars=list((variables[4244], variables[4243], variables[4430], variables[4429])),
        out_vars=list((variables[4480], variables[4479], variables[6210], variables[6209])),
        init_eqs=dict(((variables[6228], variables[4480]), (variables[6227], variables[4479]), (variables[6226], variables[6210]), (variables[6225], variables[6209]), (variables[4480], constants[6122]), (variables[4479], constants[6121]), (variables[6210], constants[6120]), (variables[6209], constants[6119]), (variables[4430], constants[6118]), (variables[4429], constants[6117]))),
        event_dict=dict(((variables[6224], constants[6223]), (variables[6222], constants[6221]), (variables[6220], constants[6111]), (variables[6219], constants[6109]), (variables[6218], constants[6107]), (variables[6217], constants[6105]))),
        children=list((blocks[6216], blocks[6215], blocks[6214], blocks[6213], blocks[6212], blocks[6211])))
    return block


def _build_block_lpf_042(factory: VarFactory, blocks: dict[int, Block]) -> Block:
    """Construct LPF.

    :param factory: Circuit-wide symbolic namespace.
    :param blocks: Already constructed children indexed by stable identity.
    :return: Complete block with its original equations and initialization.
    """
    variables: dict[int, Var] = factory.get_vars_dict()
    constants: dict[int, Const] = factory.get_const_dict()
    derivatives: dict[int, Var] = factory.get_diff_var_dict()
    # Reuse expression objects so shared formulas retain their graph structure.
    expr_000: Expr = BinOp(variables[6127], '-', variables[6125])
    expr_001: Expr = Func(variables[6196], 'heaviside')
    expr_002: Expr = UnOp('-', variables[6196])
    expr_003: Expr = Func(expr_002, 'heaviside')
    expr_004: Expr = BinOp(expr_001, '+', expr_003)
    expr_005: Expr = BinOp(expr_004, '*', variables[6196])
    expr_006: Expr = BinOp(constants[6163], '-', expr_004)
    expr_007: Expr = BinOp(expr_006, '*', constants[6161])
    expr_008: Expr = BinOp(expr_005, '+', expr_007)
    expr_009: Expr = BinOp(expr_000, '/', expr_008)
    expr_010: Expr = BinOp(variables[6097], '-', variables[6125])
    block: Block = Block(name='LPF', uid=6104,
        state_vars=list((variables[6125],)),
        algebraic_vars=list((variables[6097],)),
        diff_vars=list((derivatives[6197],)),
        in_vars=list((variables[6127],)),
        out_vars=list((variables[6097],)),
        state_eqs=list((expr_009,)),
        algebraic_eqs=list((expr_010,)),
        event_dict=dict(((variables[6196], variables[6114]),)))
    return block


def _build_block_lpf_043(factory: VarFactory, blocks: dict[int, Block]) -> Block:
    """Construct LPF.

    :param factory: Circuit-wide symbolic namespace.
    :param blocks: Already constructed children indexed by stable identity.
    :return: Complete block with its original equations and initialization.
    """
    variables: dict[int, Var] = factory.get_vars_dict()
    constants: dict[int, Const] = factory.get_const_dict()
    derivatives: dict[int, Var] = factory.get_diff_var_dict()
    # Reuse expression objects so shared formulas retain their graph structure.
    expr_000: Expr = BinOp(variables[6128], '-', variables[6126])
    expr_001: Expr = Func(variables[6183], 'heaviside')
    expr_002: Expr = UnOp('-', variables[6183])
    expr_003: Expr = Func(expr_002, 'heaviside')
    expr_004: Expr = BinOp(expr_001, '+', expr_003)
    expr_005: Expr = BinOp(expr_004, '*', variables[6183])
    expr_006: Expr = BinOp(constants[6163], '-', expr_004)
    expr_007: Expr = BinOp(expr_006, '*', constants[6161])
    expr_008: Expr = BinOp(expr_005, '+', expr_007)
    expr_009: Expr = BinOp(expr_000, '/', expr_008)
    expr_010: Expr = BinOp(variables[6098], '-', variables[6126])
    block: Block = Block(name='LPF', uid=6103,
        state_vars=list((variables[6126],)),
        algebraic_vars=list((variables[6098],)),
        diff_vars=list((derivatives[6184],)),
        in_vars=list((variables[6128],)),
        out_vars=list((variables[6098],)),
        state_eqs=list((expr_009,)),
        algebraic_eqs=list((expr_010,)),
        event_dict=dict(((variables[6183], variables[6114]),)))
    return block


def _build_block_lpf_044(factory: VarFactory, blocks: dict[int, Block]) -> Block:
    """Construct LPF.

    :param factory: Circuit-wide symbolic namespace.
    :param blocks: Already constructed children indexed by stable identity.
    :return: Complete block with its original equations and initialization.
    """
    variables: dict[int, Var] = factory.get_vars_dict()
    constants: dict[int, Const] = factory.get_const_dict()
    derivatives: dict[int, Var] = factory.get_diff_var_dict()
    # Reuse expression objects so shared formulas retain their graph structure.
    expr_000: Expr = BinOp(variables[6141], '-', variables[6123])
    expr_001: Expr = Func(variables[6170], 'heaviside')
    expr_002: Expr = UnOp('-', variables[6170])
    expr_003: Expr = Func(expr_002, 'heaviside')
    expr_004: Expr = BinOp(expr_001, '+', expr_003)
    expr_005: Expr = BinOp(expr_004, '*', variables[6170])
    expr_006: Expr = BinOp(constants[6163], '-', expr_004)
    expr_007: Expr = BinOp(expr_006, '*', constants[6161])
    expr_008: Expr = BinOp(expr_005, '+', expr_007)
    expr_009: Expr = BinOp(expr_000, '/', expr_008)
    expr_010: Expr = BinOp(variables[6095], '-', variables[6123])
    block: Block = Block(name='LPF', uid=6102,
        state_vars=list((variables[6123],)),
        algebraic_vars=list((variables[6095],)),
        diff_vars=list((derivatives[6171],)),
        in_vars=list((variables[6141],)),
        out_vars=list((variables[6095],)),
        state_eqs=list((expr_009,)),
        algebraic_eqs=list((expr_010,)),
        event_dict=dict(((variables[6170], variables[6114]),)))
    return block


def _build_block_lpf_045(factory: VarFactory, blocks: dict[int, Block]) -> Block:
    """Construct LPF.

    :param factory: Circuit-wide symbolic namespace.
    :param blocks: Already constructed children indexed by stable identity.
    :return: Complete block with its original equations and initialization.
    """
    variables: dict[int, Var] = factory.get_vars_dict()
    constants: dict[int, Const] = factory.get_const_dict()
    derivatives: dict[int, Var] = factory.get_diff_var_dict()
    # Reuse expression objects so shared formulas retain their graph structure.
    expr_000: Expr = BinOp(variables[6142], '-', variables[6124])
    expr_001: Expr = Func(variables[6155], 'heaviside')
    expr_002: Expr = UnOp('-', variables[6155])
    expr_003: Expr = Func(expr_002, 'heaviside')
    expr_004: Expr = BinOp(expr_001, '+', expr_003)
    expr_005: Expr = BinOp(expr_004, '*', variables[6155])
    expr_006: Expr = BinOp(constants[6163], '-', expr_004)
    expr_007: Expr = BinOp(expr_006, '*', constants[6161])
    expr_008: Expr = BinOp(expr_005, '+', expr_007)
    expr_009: Expr = BinOp(expr_000, '/', expr_008)
    expr_010: Expr = BinOp(variables[6096], '-', variables[6124])
    block: Block = Block(name='LPF', uid=6101,
        state_vars=list((variables[6124],)),
        algebraic_vars=list((variables[6096],)),
        diff_vars=list((derivatives[6156],)),
        in_vars=list((variables[6142],)),
        out_vars=list((variables[6096],)),
        state_eqs=list((expr_009,)),
        algebraic_eqs=list((expr_010,)),
        event_dict=dict(((variables[6155], variables[6114]),)))
    return block


def _build_block_ab2dq0_046(factory: VarFactory, blocks: dict[int, Block]) -> Block:
    """Construct ab2dq0.

    :param factory: Circuit-wide symbolic namespace.
    :param blocks: Already constructed children indexed by stable identity.
    :return: Complete block with its original equations and initialization.
    """
    variables: dict[int, Var] = factory.get_vars_dict()
    constants: dict[int, Const] = factory.get_const_dict()
    derivatives: dict[int, Var] = factory.get_diff_var_dict()
    # Reuse expression objects so shared formulas retain their graph structure.
    expr_000: Expr = BinOp(variables[6110], '*', variables[6108])
    expr_001: Expr = BinOp(variables[6112], '*', variables[6106])
    expr_002: Expr = BinOp(expr_000, '+', expr_001)
    expr_003: Expr = BinOp(expr_002, '*', variables[6143])
    expr_004: Expr = BinOp(variables[6142], '-', expr_003)
    expr_005: Expr = UnOp('-', variables[6112])
    expr_006: Expr = BinOp(expr_005, '*', variables[6108])
    expr_007: Expr = BinOp(variables[6110], '*', variables[6106])
    expr_008: Expr = BinOp(expr_006, '+', expr_007)
    expr_009: Expr = BinOp(expr_008, '*', variables[6143])
    expr_010: Expr = BinOp(variables[6141], '-', expr_009)
    block: Block = Block(name='ab2dq0', uid=6100,
        algebraic_vars=list((variables[6142], variables[6141])),
        in_vars=list((variables[6108], variables[6106], variables[6112], variables[6110])),
        out_vars=list((variables[6142], variables[6141])),
        algebraic_eqs=list((expr_004, expr_010)),
        event_dict=dict(((variables[6143], variables[6116]),)))
    return block


def _build_block_ab2dq0_047(factory: VarFactory, blocks: dict[int, Block]) -> Block:
    """Construct ab2dq0.

    :param factory: Circuit-wide symbolic namespace.
    :param blocks: Already constructed children indexed by stable identity.
    :return: Complete block with its original equations and initialization.
    """
    variables: dict[int, Var] = factory.get_vars_dict()
    constants: dict[int, Const] = factory.get_const_dict()
    derivatives: dict[int, Var] = factory.get_diff_var_dict()
    # Reuse expression objects so shared formulas retain their graph structure.
    expr_000: Expr = BinOp(variables[4429], '*', variables[4224])
    expr_001: Expr = BinOp(variables[4430], '*', variables[4223])
    expr_002: Expr = BinOp(expr_000, '+', expr_001)
    expr_003: Expr = BinOp(expr_002, '*', variables[6129])
    expr_004: Expr = BinOp(variables[6128], '-', expr_003)
    expr_005: Expr = UnOp('-', variables[4430])
    expr_006: Expr = BinOp(expr_005, '*', variables[4224])
    expr_007: Expr = BinOp(variables[4429], '*', variables[4223])
    expr_008: Expr = BinOp(expr_006, '+', expr_007)
    expr_009: Expr = BinOp(expr_008, '*', variables[6129])
    expr_010: Expr = BinOp(variables[6127], '-', expr_009)
    block: Block = Block(name='ab2dq0', uid=6099,
        algebraic_vars=list((variables[6128], variables[6127])),
        in_vars=list((variables[4224], variables[4223], variables[4430], variables[4429])),
        out_vars=list((variables[6128], variables[6127])),
        algebraic_eqs=list((expr_004, expr_010)),
        event_dict=dict(((variables[6129], variables[6116]),)))
    return block


def _build_block_alphabeta2dqpn_048(factory: VarFactory, blocks: dict[int, Block]) -> Block:
    """Construct alphabeta2dqpn.

    :param factory: Circuit-wide symbolic namespace.
    :param blocks: Already constructed children indexed by stable identity.
    :return: Complete block with its original equations and initialization.
    """
    variables: dict[int, Var] = factory.get_vars_dict()
    constants: dict[int, Const] = factory.get_const_dict()
    derivatives: dict[int, Var] = factory.get_diff_var_dict()
    # Reuse expression objects so shared formulas retain their graph structure.
    block: Block = Block(name='alphabeta2dqpn', uid=4206,
        in_vars=list((variables[4224], variables[4223], variables[4430], variables[4429])),
        out_vars=list((variables[6098], variables[6097], variables[6096], variables[6095])),
        init_eqs=dict(((variables[6126], variables[6098]), (variables[6125], variables[6097]), (variables[6124], variables[6096]), (variables[6123], variables[6095]), (variables[6098], constants[6122]), (variables[6097], constants[6121]), (variables[6096], constants[6120]), (variables[6095], constants[6119]), (variables[4430], constants[6118]), (variables[4429], constants[6117]))),
        event_dict=dict(((variables[6116], constants[6115]), (variables[6114], constants[6113]), (variables[6112], constants[6111]), (variables[6110], constants[6109]), (variables[6108], constants[6107]), (variables[6106], constants[6105]))),
        children=list((blocks[6104], blocks[6103], blocks[6102], blocks[6101], blocks[6100], blocks[6099])))
    return block


def _build_block_1_049(factory: VarFactory, blocks: dict[int, Block]) -> Block:
    """Construct -1.

    :param factory: Circuit-wide symbolic namespace.
    :param blocks: Already constructed children indexed by stable identity.
    :return: Complete block with its original equations and initialization.
    """
    variables: dict[int, Var] = factory.get_vars_dict()
    constants: dict[int, Const] = factory.get_const_dict()
    derivatives: dict[int, Var] = factory.get_diff_var_dict()
    # Reuse expression objects so shared formulas retain their graph structure.
    expr_000: Expr = UnOp('-', variables[5853])
    expr_001: Expr = BinOp(variables[5974], '-', expr_000)
    block: Block = Block(name='-1', uid=5802,
        algebraic_vars=list((variables[5974],)),
        in_vars=list((variables[5853],)),
        out_vars=list((variables[5974],)),
        algebraic_eqs=list((expr_001,)))
    return block


def _build_block_0_050(factory: VarFactory, blocks: dict[int, Block]) -> Block:
    """Construct 0.

    :param factory: Circuit-wide symbolic namespace.
    :param blocks: Already constructed children indexed by stable identity.
    :return: Complete block with its original equations and initialization.
    """
    variables: dict[int, Var] = factory.get_vars_dict()
    constants: dict[int, Const] = factory.get_const_dict()
    derivatives: dict[int, Var] = factory.get_diff_var_dict()
    # Reuse expression objects so shared formulas retain their graph structure.
    expr_000: Expr = BinOp(variables[5948], '-', constants[6085])
    block: Block = Block(name='0', uid=5801,
        algebraic_vars=list((variables[5948],)),
        out_vars=list((variables[5948],)),
        algebraic_eqs=list((expr_000,)))
    return block


def _build_block_0_051(factory: VarFactory, blocks: dict[int, Block]) -> Block:
    """Construct 0.

    :param factory: Circuit-wide symbolic namespace.
    :param blocks: Already constructed children indexed by stable identity.
    :return: Complete block with its original equations and initialization.
    """
    variables: dict[int, Var] = factory.get_vars_dict()
    constants: dict[int, Const] = factory.get_const_dict()
    derivatives: dict[int, Var] = factory.get_diff_var_dict()
    # Reuse expression objects so shared formulas retain their graph structure.
    expr_000: Expr = BinOp(variables[6002], '-', constants[6085])
    block: Block = Block(name='0', uid=5800,
        algebraic_vars=list((variables[6002],)),
        out_vars=list((variables[6002],)),
        algebraic_eqs=list((expr_000,)))
    return block


def _build_block_0_052(factory: VarFactory, blocks: dict[int, Block]) -> Block:
    """Construct 0.

    :param factory: Circuit-wide symbolic namespace.
    :param blocks: Already constructed children indexed by stable identity.
    :return: Complete block with its original equations and initialization.
    """
    variables: dict[int, Var] = factory.get_vars_dict()
    constants: dict[int, Const] = factory.get_const_dict()
    derivatives: dict[int, Var] = factory.get_diff_var_dict()
    # Reuse expression objects so shared formulas retain their graph structure.
    expr_000: Expr = BinOp(variables[5992], '-', constants[6085])
    block: Block = Block(name='0', uid=5799,
        algebraic_vars=list((variables[5992],)),
        out_vars=list((variables[5992],)),
        algebraic_eqs=list((expr_000,)))
    return block


def _build_block_0_053(factory: VarFactory, blocks: dict[int, Block]) -> Block:
    """Construct 0.

    :param factory: Circuit-wide symbolic namespace.
    :param blocks: Already constructed children indexed by stable identity.
    :return: Complete block with its original equations and initialization.
    """
    variables: dict[int, Var] = factory.get_vars_dict()
    constants: dict[int, Const] = factory.get_const_dict()
    derivatives: dict[int, Var] = factory.get_diff_var_dict()
    # Reuse expression objects so shared formulas retain their graph structure.
    expr_000: Expr = BinOp(variables[5983], '-', constants[6085])
    block: Block = Block(name='0', uid=5798,
        algebraic_vars=list((variables[5983],)),
        out_vars=list((variables[5983],)),
        algebraic_eqs=list((expr_000,)))
    return block


def _build_block_0_054(factory: VarFactory, blocks: dict[int, Block]) -> Block:
    """Construct 0.

    :param factory: Circuit-wide symbolic namespace.
    :param blocks: Already constructed children indexed by stable identity.
    :return: Complete block with its original equations and initialization.
    """
    variables: dict[int, Var] = factory.get_vars_dict()
    constants: dict[int, Const] = factory.get_const_dict()
    derivatives: dict[int, Var] = factory.get_diff_var_dict()
    # Reuse expression objects so shared formulas retain their graph structure.
    expr_000: Expr = BinOp(variables[5836], '-', constants[6085])
    block: Block = Block(name='0', uid=5797,
        algebraic_vars=list((variables[5836],)),
        out_vars=list((variables[5836],)),
        algebraic_eqs=list((expr_000,)))
    return block


def _build_block_0_055(factory: VarFactory, blocks: dict[int, Block]) -> Block:
    """Construct 0.

    :param factory: Circuit-wide symbolic namespace.
    :param blocks: Already constructed children indexed by stable identity.
    :return: Complete block with its original equations and initialization.
    """
    variables: dict[int, Var] = factory.get_vars_dict()
    constants: dict[int, Const] = factory.get_const_dict()
    derivatives: dict[int, Var] = factory.get_diff_var_dict()
    # Reuse expression objects so shared formulas retain their graph structure.
    expr_000: Expr = BinOp(variables[5869], '-', constants[6085])
    block: Block = Block(name='0', uid=5796,
        algebraic_vars=list((variables[5869],)),
        out_vars=list((variables[5869],)),
        algebraic_eqs=list((expr_000,)))
    return block


def _build_block_0_056(factory: VarFactory, blocks: dict[int, Block]) -> Block:
    """Construct 0.

    :param factory: Circuit-wide symbolic namespace.
    :param blocks: Already constructed children indexed by stable identity.
    :return: Complete block with its original equations and initialization.
    """
    variables: dict[int, Var] = factory.get_vars_dict()
    constants: dict[int, Const] = factory.get_const_dict()
    derivatives: dict[int, Var] = factory.get_diff_var_dict()
    # Reuse expression objects so shared formulas retain their graph structure.
    expr_000: Expr = BinOp(variables[5852], '-', constants[6085])
    block: Block = Block(name='0', uid=5795,
        algebraic_vars=list((variables[5852],)),
        out_vars=list((variables[5852],)),
        algebraic_eqs=list((expr_000,)))
    return block


def _build_block_0_057(factory: VarFactory, blocks: dict[int, Block]) -> Block:
    """Construct 0.

    :param factory: Circuit-wide symbolic namespace.
    :param blocks: Already constructed children indexed by stable identity.
    :return: Complete block with its original equations and initialization.
    """
    variables: dict[int, Var] = factory.get_vars_dict()
    constants: dict[int, Const] = factory.get_const_dict()
    derivatives: dict[int, Var] = factory.get_diff_var_dict()
    # Reuse expression objects so shared formulas retain their graph structure.
    expr_000: Expr = BinOp(variables[5961], '-', constants[6085])
    block: Block = Block(name='0', uid=5794,
        algebraic_vars=list((variables[5961],)),
        out_vars=list((variables[5961],)),
        algebraic_eqs=list((expr_000,)))
    return block


def _build_block_1_s_058(factory: VarFactory, blocks: dict[int, Block]) -> Block:
    """Construct 1/s.

    :param factory: Circuit-wide symbolic namespace.
    :param blocks: Already constructed children indexed by stable identity.
    :return: Complete block with its original equations and initialization.
    """
    variables: dict[int, Var] = factory.get_vars_dict()
    constants: dict[int, Const] = factory.get_const_dict()
    derivatives: dict[int, Var] = factory.get_diff_var_dict()
    # Reuse expression objects so shared formulas retain their graph structure.
    expr_000: Expr = BinOp(variables[5963], '-', variables[5829])
    block: Block = Block(name='1/s', uid=5793,
        state_vars=list((variables[5829],)),
        algebraic_vars=list((variables[5963],)),
        diff_vars=list((derivatives[6082],)),
        in_vars=list((variables[6020],)),
        out_vars=list((variables[5963],)),
        state_eqs=list((variables[6020],)),
        algebraic_eqs=list((expr_000,)))
    return block


def _build_block_1_s_059(factory: VarFactory, blocks: dict[int, Block]) -> Block:
    """Construct 1/s.

    :param factory: Circuit-wide symbolic namespace.
    :param blocks: Already constructed children indexed by stable identity.
    :return: Complete block with its original equations and initialization.
    """
    variables: dict[int, Var] = factory.get_vars_dict()
    constants: dict[int, Const] = factory.get_const_dict()
    derivatives: dict[int, Var] = factory.get_diff_var_dict()
    # Reuse expression objects so shared formulas retain their graph structure.
    expr_000: Expr = BinOp(variables[5962], '-', variables[5827])
    block: Block = Block(name='1/s', uid=5792,
        state_vars=list((variables[5827],)),
        algebraic_vars=list((variables[5962],)),
        diff_vars=list((derivatives[6080],)),
        in_vars=list((variables[6012],)),
        out_vars=list((variables[5962],)),
        state_eqs=list((variables[6012],)),
        algebraic_eqs=list((expr_000,)))
    return block


def _build_block_c_060(factory: VarFactory, blocks: dict[int, Block]) -> Block:
    """Construct C.

    :param factory: Circuit-wide symbolic namespace.
    :param blocks: Already constructed children indexed by stable identity.
    :return: Complete block with its original equations and initialization.
    """
    variables: dict[int, Var] = factory.get_vars_dict()
    constants: dict[int, Const] = factory.get_const_dict()
    derivatives: dict[int, Var] = factory.get_diff_var_dict()
    # Reuse expression objects so shared formulas retain their graph structure.
    expr_000: Expr = BinOp(variables[6052], '-', variables[6078])
    block: Block = Block(name='C', uid=5791,
        algebraic_vars=list((variables[6052],)),
        out_vars=list((variables[6052],)),
        algebraic_eqs=list((expr_000,)),
        event_dict=dict(((variables[6078], variables[5818]),)))
    return block


def _build_block_c_061(factory: VarFactory, blocks: dict[int, Block]) -> Block:
    """Construct C.

    :param factory: Circuit-wide symbolic namespace.
    :param blocks: Already constructed children indexed by stable identity.
    :return: Complete block with its original equations and initialization.
    """
    variables: dict[int, Var] = factory.get_vars_dict()
    constants: dict[int, Const] = factory.get_const_dict()
    derivatives: dict[int, Var] = factory.get_diff_var_dict()
    # Reuse expression objects so shared formulas retain their graph structure.
    expr_000: Expr = BinOp(variables[6051], '-', variables[6076])
    block: Block = Block(name='C', uid=5790,
        algebraic_vars=list((variables[6051],)),
        out_vars=list((variables[6051],)),
        algebraic_eqs=list((expr_000,)),
        event_dict=dict(((variables[6076], variables[5816]),)))
    return block


def _build_block_c_062(factory: VarFactory, blocks: dict[int, Block]) -> Block:
    """Construct C.

    :param factory: Circuit-wide symbolic namespace.
    :param blocks: Already constructed children indexed by stable identity.
    :return: Complete block with its original equations and initialization.
    """
    variables: dict[int, Var] = factory.get_vars_dict()
    constants: dict[int, Const] = factory.get_const_dict()
    derivatives: dict[int, Var] = factory.get_diff_var_dict()
    # Reuse expression objects so shared formulas retain their graph structure.
    expr_000: Expr = BinOp(variables[6046], '-', variables[6074])
    block: Block = Block(name='C', uid=5789,
        algebraic_vars=list((variables[6046],)),
        out_vars=list((variables[6046],)),
        algebraic_eqs=list((expr_000,)),
        event_dict=dict(((variables[6074], variables[5816]),)))
    return block


def _build_block_c_063(factory: VarFactory, blocks: dict[int, Block]) -> Block:
    """Construct C.

    :param factory: Circuit-wide symbolic namespace.
    :param blocks: Already constructed children indexed by stable identity.
    :return: Complete block with its original equations and initialization.
    """
    variables: dict[int, Var] = factory.get_vars_dict()
    constants: dict[int, Const] = factory.get_const_dict()
    derivatives: dict[int, Var] = factory.get_diff_var_dict()
    # Reuse expression objects so shared formulas retain their graph structure.
    expr_000: Expr = BinOp(variables[6047], '-', variables[6072])
    block: Block = Block(name='C', uid=5788,
        algebraic_vars=list((variables[6047],)),
        out_vars=list((variables[6047],)),
        algebraic_eqs=list((expr_000,)),
        event_dict=dict(((variables[6072], variables[5818]),)))
    return block


def _build_block_c_064(factory: VarFactory, blocks: dict[int, Block]) -> Block:
    """Construct C.

    :param factory: Circuit-wide symbolic namespace.
    :param blocks: Already constructed children indexed by stable identity.
    :return: Complete block with its original equations and initialization.
    """
    variables: dict[int, Var] = factory.get_vars_dict()
    constants: dict[int, Const] = factory.get_const_dict()
    derivatives: dict[int, Var] = factory.get_diff_var_dict()
    # Reuse expression objects so shared formulas retain their graph structure.
    expr_000: Expr = BinOp(variables[6041], '-', variables[6070])
    block: Block = Block(name='C', uid=5787,
        algebraic_vars=list((variables[6041],)),
        out_vars=list((variables[6041],)),
        algebraic_eqs=list((expr_000,)),
        event_dict=dict(((variables[6070], variables[5816]),)))
    return block


def _build_block_c_065(factory: VarFactory, blocks: dict[int, Block]) -> Block:
    """Construct C.

    :param factory: Circuit-wide symbolic namespace.
    :param blocks: Already constructed children indexed by stable identity.
    :return: Complete block with its original equations and initialization.
    """
    variables: dict[int, Var] = factory.get_vars_dict()
    constants: dict[int, Const] = factory.get_const_dict()
    derivatives: dict[int, Var] = factory.get_diff_var_dict()
    # Reuse expression objects so shared formulas retain their graph structure.
    expr_000: Expr = BinOp(variables[6042], '-', variables[6068])
    block: Block = Block(name='C', uid=5786,
        algebraic_vars=list((variables[6042],)),
        out_vars=list((variables[6042],)),
        algebraic_eqs=list((expr_000,)),
        event_dict=dict(((variables[6068], variables[5814]),)))
    return block


def _build_block_c_066(factory: VarFactory, blocks: dict[int, Block]) -> Block:
    """Construct C.

    :param factory: Circuit-wide symbolic namespace.
    :param blocks: Already constructed children indexed by stable identity.
    :return: Complete block with its original equations and initialization.
    """
    variables: dict[int, Var] = factory.get_vars_dict()
    constants: dict[int, Const] = factory.get_const_dict()
    derivatives: dict[int, Var] = factory.get_diff_var_dict()
    # Reuse expression objects so shared formulas retain their graph structure.
    expr_000: Expr = BinOp(variables[5944], '-', variables[6066])
    block: Block = Block(name='C', uid=5785,
        algebraic_vars=list((variables[5944],)),
        out_vars=list((variables[5944],)),
        algebraic_eqs=list((expr_000,)),
        event_dict=dict(((variables[6066], variables[5814]),)))
    return block


def _build_block_c_067(factory: VarFactory, blocks: dict[int, Block]) -> Block:
    """Construct C.

    :param factory: Circuit-wide symbolic namespace.
    :param blocks: Already constructed children indexed by stable identity.
    :return: Complete block with its original equations and initialization.
    """
    variables: dict[int, Var] = factory.get_vars_dict()
    constants: dict[int, Const] = factory.get_const_dict()
    derivatives: dict[int, Var] = factory.get_diff_var_dict()
    # Reuse expression objects so shared formulas retain their graph structure.
    expr_000: Expr = BinOp(variables[5943], '-', variables[6064])
    block: Block = Block(name='C', uid=5784,
        algebraic_vars=list((variables[5943],)),
        out_vars=list((variables[5943],)),
        algebraic_eqs=list((expr_000,)),
        event_dict=dict(((variables[6064], variables[5808]),)))
    return block


def _build_block_c_068(factory: VarFactory, blocks: dict[int, Block]) -> Block:
    """Construct C.

    :param factory: Circuit-wide symbolic namespace.
    :param blocks: Already constructed children indexed by stable identity.
    :return: Complete block with its original equations and initialization.
    """
    variables: dict[int, Var] = factory.get_vars_dict()
    constants: dict[int, Const] = factory.get_const_dict()
    derivatives: dict[int, Var] = factory.get_diff_var_dict()
    # Reuse expression objects so shared formulas retain their graph structure.
    expr_000: Expr = BinOp(variables[6061], '-', variables[6062])
    block: Block = Block(name='C', uid=5783,
        algebraic_vars=list((variables[6061],)),
        out_vars=list((variables[6061],)),
        algebraic_eqs=list((expr_000,)),
        event_dict=dict(((variables[6062], variables[5806]),)))
    return block


def _build_block_c_069(factory: VarFactory, blocks: dict[int, Block]) -> Block:
    """Construct C.

    :param factory: Circuit-wide symbolic namespace.
    :param blocks: Already constructed children indexed by stable identity.
    :return: Complete block with its original equations and initialization.
    """
    variables: dict[int, Var] = factory.get_vars_dict()
    constants: dict[int, Const] = factory.get_const_dict()
    derivatives: dict[int, Var] = factory.get_diff_var_dict()
    # Reuse expression objects so shared formulas retain their graph structure.
    expr_000: Expr = BinOp(variables[6058], '-', variables[6059])
    block: Block = Block(name='C', uid=5782,
        algebraic_vars=list((variables[6058],)),
        out_vars=list((variables[6058],)),
        algebraic_eqs=list((expr_000,)),
        event_dict=dict(((variables[6059], variables[5804]),)))
    return block


def _build_block_c_070(factory: VarFactory, blocks: dict[int, Block]) -> Block:
    """Construct C.

    :param factory: Circuit-wide symbolic namespace.
    :param blocks: Already constructed children indexed by stable identity.
    :return: Complete block with its original equations and initialization.
    """
    variables: dict[int, Var] = factory.get_vars_dict()
    constants: dict[int, Const] = factory.get_const_dict()
    derivatives: dict[int, Var] = factory.get_diff_var_dict()
    # Reuse expression objects so shared formulas retain their graph structure.
    expr_000: Expr = BinOp(variables[5960], '-', variables[6056])
    block: Block = Block(name='C', uid=5781,
        algebraic_vars=list((variables[5960],)),
        out_vars=list((variables[5960],)),
        algebraic_eqs=list((expr_000,)),
        event_dict=dict(((variables[6056], variables[5814]),)))
    return block


def _build_block_divisor_071(factory: VarFactory, blocks: dict[int, Block]) -> Block:
    """Construct Divisor.

    :param factory: Circuit-wide symbolic namespace.
    :param blocks: Already constructed children indexed by stable identity.
    :return: Complete block with its original equations and initialization.
    """
    variables: dict[int, Var] = factory.get_vars_dict()
    constants: dict[int, Const] = factory.get_const_dict()
    derivatives: dict[int, Var] = factory.get_diff_var_dict()
    # Reuse expression objects so shared formulas retain their graph structure.
    expr_000: Expr = BinOp(variables[6052], '/', variables[6051])
    expr_001: Expr = BinOp(variables[5949], '-', expr_000)
    expr_002: Expr = BinOp(variables[6052], '/', variables[6051])
    block: Block = Block(name='Divisor', uid=5780,
        algebraic_vars=list((variables[5949],)),
        in_vars=list((variables[6052], variables[6051])),
        out_vars=list((variables[5949],)),
        algebraic_eqs=list((expr_001,)),
        post_init_seed_eqs=dict(((variables[5949], expr_002),)))
    return block


def _build_block_divisor_1_072(factory: VarFactory, blocks: dict[int, Block]) -> Block:
    """Construct Divisor(1).

    :param factory: Circuit-wide symbolic namespace.
    :param blocks: Already constructed children indexed by stable identity.
    :return: Complete block with its original equations and initialization.
    """
    variables: dict[int, Var] = factory.get_vars_dict()
    constants: dict[int, Const] = factory.get_const_dict()
    derivatives: dict[int, Var] = factory.get_diff_var_dict()
    # Reuse expression objects so shared formulas retain their graph structure.
    expr_000: Expr = BinOp(variables[6047], '/', variables[6046])
    expr_001: Expr = BinOp(variables[6003], '-', expr_000)
    expr_002: Expr = BinOp(variables[6047], '/', variables[6046])
    block: Block = Block(name='Divisor(1)', uid=5779,
        algebraic_vars=list((variables[6003],)),
        in_vars=list((variables[6047], variables[6046])),
        out_vars=list((variables[6003],)),
        algebraic_eqs=list((expr_001,)),
        post_init_seed_eqs=dict(((variables[6003], expr_002),)))
    return block


def _build_block_divisor_2_073(factory: VarFactory, blocks: dict[int, Block]) -> Block:
    """Construct Divisor(2).

    :param factory: Circuit-wide symbolic namespace.
    :param blocks: Already constructed children indexed by stable identity.
    :return: Complete block with its original equations and initialization.
    """
    variables: dict[int, Var] = factory.get_vars_dict()
    constants: dict[int, Const] = factory.get_const_dict()
    derivatives: dict[int, Var] = factory.get_diff_var_dict()
    # Reuse expression objects so shared formulas retain their graph structure.
    expr_000: Expr = BinOp(variables[6042], '/', variables[6041])
    expr_001: Expr = BinOp(variables[5993], '-', expr_000)
    expr_002: Expr = BinOp(variables[6042], '/', variables[6041])
    block: Block = Block(name='Divisor(2)', uid=5778,
        algebraic_vars=list((variables[5993],)),
        in_vars=list((variables[6042], variables[6041])),
        out_vars=list((variables[5993],)),
        algebraic_eqs=list((expr_001,)),
        post_init_seed_eqs=dict(((variables[5993], expr_002),)))
    return block


def _build_block_k_074(factory: VarFactory, blocks: dict[int, Block]) -> Block:
    """Construct K.

    :param factory: Circuit-wide symbolic namespace.
    :param blocks: Already constructed children indexed by stable identity.
    :return: Complete block with its original equations and initialization.
    """
    variables: dict[int, Var] = factory.get_vars_dict()
    constants: dict[int, Const] = factory.get_const_dict()
    derivatives: dict[int, Var] = factory.get_diff_var_dict()
    # Reuse expression objects so shared formulas retain their graph structure.
    expr_000: Expr = BinOp(variables[6038], '*', variables[5854])
    expr_001: Expr = BinOp(variables[5895], '-', expr_000)
    block: Block = Block(name='K', uid=5777,
        algebraic_vars=list((variables[5895],)),
        in_vars=list((variables[5854],)),
        out_vars=list((variables[5895],)),
        algebraic_eqs=list((expr_001,)),
        event_dict=dict(((variables[6038], variables[5812]),)))
    return block


def _build_block_k_075(factory: VarFactory, blocks: dict[int, Block]) -> Block:
    """Construct K.

    :param factory: Circuit-wide symbolic namespace.
    :param blocks: Already constructed children indexed by stable identity.
    :return: Complete block with its original equations and initialization.
    """
    variables: dict[int, Var] = factory.get_vars_dict()
    constants: dict[int, Const] = factory.get_const_dict()
    derivatives: dict[int, Var] = factory.get_diff_var_dict()
    # Reuse expression objects so shared formulas retain their graph structure.
    expr_000: Expr = BinOp(variables[6035], '*', variables[5853])
    expr_001: Expr = BinOp(variables[5884], '-', expr_000)
    block: Block = Block(name='K', uid=5776,
        algebraic_vars=list((variables[5884],)),
        in_vars=list((variables[5853],)),
        out_vars=list((variables[5884],)),
        algebraic_eqs=list((expr_001,)),
        event_dict=dict(((variables[6035], variables[5812]),)))
    return block


def _build_block_k_076(factory: VarFactory, blocks: dict[int, Block]) -> Block:
    """Construct K.

    :param factory: Circuit-wide symbolic namespace.
    :param blocks: Already constructed children indexed by stable identity.
    :return: Complete block with its original equations and initialization.
    """
    variables: dict[int, Var] = factory.get_vars_dict()
    constants: dict[int, Const] = factory.get_const_dict()
    derivatives: dict[int, Var] = factory.get_diff_var_dict()
    # Reuse expression objects so shared formulas retain their graph structure.
    expr_000: Expr = BinOp(variables[6032], '*', variables[5973])
    expr_001: Expr = BinOp(variables[5396], '-', expr_000)
    block: Block = Block(name='K', uid=5775,
        algebraic_vars=list((variables[5396],)),
        in_vars=list((variables[5973],)),
        out_vars=list((variables[5396],)),
        algebraic_eqs=list((expr_001,)),
        event_dict=dict(((variables[6032], variables[5810]),)))
    return block


def _build_block_k_077(factory: VarFactory, blocks: dict[int, Block]) -> Block:
    """Construct K.

    :param factory: Circuit-wide symbolic namespace.
    :param blocks: Already constructed children indexed by stable identity.
    :return: Complete block with its original equations and initialization.
    """
    variables: dict[int, Var] = factory.get_vars_dict()
    constants: dict[int, Const] = factory.get_const_dict()
    derivatives: dict[int, Var] = factory.get_diff_var_dict()
    # Reuse expression objects so shared formulas retain their graph structure.
    expr_000: Expr = BinOp(variables[6029], '*', variables[5972])
    expr_001: Expr = BinOp(variables[6028], '-', expr_000)
    block: Block = Block(name='K', uid=5774,
        algebraic_vars=list((variables[6028],)),
        in_vars=list((variables[5972],)),
        out_vars=list((variables[6028],)),
        algebraic_eqs=list((expr_001,)),
        event_dict=dict(((variables[6029], variables[5810]),)))
    return block


def _build_block_kp_ki_s_078(factory: VarFactory, blocks: dict[int, Block]) -> Block:
    """Construct Kp+Ki/s.

    :param factory: Circuit-wide symbolic namespace.
    :param blocks: Already constructed children indexed by stable identity.
    :return: Complete block with its original equations and initialization.
    """
    variables: dict[int, Var] = factory.get_vars_dict()
    constants: dict[int, Const] = factory.get_const_dict()
    derivatives: dict[int, Var] = factory.get_diff_var_dict()
    # Reuse expression objects so shared formulas retain their graph structure.
    expr_000: Expr = BinOp(variables[6021], '*', variables[5933])
    expr_001: Expr = BinOp(variables[6022], '*', variables[5933])
    expr_002: Expr = BinOp(expr_001, '+', variables[5833])
    expr_003: Expr = BinOp(variables[6020], '-', expr_002)
    block: Block = Block(name='Kp+Ki/s', uid=5773,
        state_vars=list((variables[5833],)),
        algebraic_vars=list((variables[6020],)),
        diff_vars=list((derivatives[6023],)),
        in_vars=list((variables[5933],)),
        out_vars=list((variables[6020],)),
        state_eqs=list((expr_000,)),
        algebraic_eqs=list((expr_003,)),
        event_dict=dict(((variables[6022], variables[5822]), (variables[6021], variables[5820]))))
    return block


def _build_block_kp_ki_s_079(factory: VarFactory, blocks: dict[int, Block]) -> Block:
    """Construct Kp+Ki/s.

    :param factory: Circuit-wide symbolic namespace.
    :param blocks: Already constructed children indexed by stable identity.
    :return: Complete block with its original equations and initialization.
    """
    variables: dict[int, Var] = factory.get_vars_dict()
    constants: dict[int, Const] = factory.get_const_dict()
    derivatives: dict[int, Var] = factory.get_diff_var_dict()
    # Reuse expression objects so shared formulas retain their graph structure.
    expr_000: Expr = BinOp(variables[6013], '*', variables[5924])
    expr_001: Expr = BinOp(variables[6014], '*', variables[5924])
    expr_002: Expr = BinOp(expr_001, '+', variables[5831])
    expr_003: Expr = BinOp(variables[6012], '-', expr_002)
    block: Block = Block(name='Kp+Ki/s', uid=5772,
        state_vars=list((variables[5831],)),
        algebraic_vars=list((variables[6012],)),
        diff_vars=list((derivatives[6015],)),
        in_vars=list((variables[5924],)),
        out_vars=list((variables[6012],)),
        state_eqs=list((expr_000,)),
        algebraic_eqs=list((expr_003,)),
        event_dict=dict(((variables[6014], variables[5822]), (variables[6013], variables[5820]))))
    return block


def _build_block_mul_080(factory: VarFactory, blocks: dict[int, Block]) -> Block:
    """Construct MUL.

    :param factory: Circuit-wide symbolic namespace.
    :param blocks: Already constructed children indexed by stable identity.
    :return: Complete block with its original equations and initialization.
    """
    variables: dict[int, Var] = factory.get_vars_dict()
    constants: dict[int, Const] = factory.get_const_dict()
    derivatives: dict[int, Var] = factory.get_diff_var_dict()
    # Reuse expression objects so shared formulas retain their graph structure.
    expr_000: Expr = BinOp(variables[5835], '*', variables[6003])
    expr_001: Expr = BinOp(variables[5834], '*', variables[6002])
    expr_002: Expr = BinOp(expr_000, '-', expr_001)
    expr_003: Expr = BinOp(variables[5915], '-', expr_002)
    expr_004: Expr = BinOp(variables[5835], '*', variables[6002])
    expr_005: Expr = BinOp(variables[6003], '*', variables[5834])
    expr_006: Expr = BinOp(expr_004, '+', expr_005)
    expr_007: Expr = BinOp(variables[5905], '-', expr_006)
    block: Block = Block(name='MUL', uid=5771,
        algebraic_vars=list((variables[5915], variables[5905])),
        in_vars=list((variables[5835], variables[5834], variables[6003], variables[6002])),
        out_vars=list((variables[5915], variables[5905])),
        algebraic_eqs=list((expr_003, expr_007)))
    return block


def _build_block_mul_081(factory: VarFactory, blocks: dict[int, Block]) -> Block:
    """Construct MUL.

    :param factory: Circuit-wide symbolic namespace.
    :param blocks: Already constructed children indexed by stable identity.
    :return: Complete block with its original equations and initialization.
    """
    variables: dict[int, Var] = factory.get_vars_dict()
    constants: dict[int, Const] = factory.get_const_dict()
    derivatives: dict[int, Var] = factory.get_diff_var_dict()
    # Reuse expression objects so shared formulas retain their graph structure.
    expr_000: Expr = BinOp(variables[5963], '*', variables[5993])
    expr_001: Expr = BinOp(variables[5962], '*', variables[5992])
    expr_002: Expr = BinOp(expr_000, '-', expr_001)
    expr_003: Expr = BinOp(variables[5914], '-', expr_002)
    expr_004: Expr = BinOp(variables[5963], '*', variables[5992])
    expr_005: Expr = BinOp(variables[5993], '*', variables[5962])
    expr_006: Expr = BinOp(expr_004, '+', expr_005)
    expr_007: Expr = BinOp(variables[5904], '-', expr_006)
    block: Block = Block(name='MUL', uid=5770,
        algebraic_vars=list((variables[5914], variables[5904])),
        in_vars=list((variables[5963], variables[5962], variables[5993], variables[5992])),
        out_vars=list((variables[5914], variables[5904])),
        algebraic_eqs=list((expr_003, expr_007)))
    return block


def _build_block_mul_082(factory: VarFactory, blocks: dict[int, Block]) -> Block:
    """Construct MUL.

    :param factory: Circuit-wide symbolic namespace.
    :param blocks: Already constructed children indexed by stable identity.
    :return: Complete block with its original equations and initialization.
    """
    variables: dict[int, Var] = factory.get_vars_dict()
    constants: dict[int, Const] = factory.get_const_dict()
    derivatives: dict[int, Var] = factory.get_diff_var_dict()
    # Reuse expression objects so shared formulas retain their graph structure.
    expr_000: Expr = BinOp(variables[5963], '*', variables[5983])
    expr_001: Expr = BinOp(variables[5962], '*', variables[5942])
    expr_002: Expr = BinOp(expr_000, '-', expr_001)
    expr_003: Expr = BinOp(variables[5894], '-', expr_002)
    expr_004: Expr = BinOp(variables[5963], '*', variables[5942])
    expr_005: Expr = BinOp(variables[5983], '*', variables[5962])
    expr_006: Expr = BinOp(expr_004, '+', expr_005)
    expr_007: Expr = BinOp(variables[5883], '-', expr_006)
    block: Block = Block(name='MUL', uid=5769,
        algebraic_vars=list((variables[5894], variables[5883])),
        in_vars=list((variables[5963], variables[5962], variables[5983], variables[5942])),
        out_vars=list((variables[5894], variables[5883])),
        algebraic_eqs=list((expr_003, expr_007)))
    return block


def _build_block_mul_083(factory: VarFactory, blocks: dict[int, Block]) -> Block:
    """Construct MUL.

    :param factory: Circuit-wide symbolic namespace.
    :param blocks: Already constructed children indexed by stable identity.
    :return: Complete block with its original equations and initialization.
    """
    variables: dict[int, Var] = factory.get_vars_dict()
    constants: dict[int, Const] = factory.get_const_dict()
    derivatives: dict[int, Var] = factory.get_diff_var_dict()
    # Reuse expression objects so shared formulas retain their graph structure.
    expr_000: Expr = BinOp(variables[5893], '*', variables[5854])
    expr_001: Expr = BinOp(variables[5882], '*', variables[5974])
    expr_002: Expr = BinOp(expr_000, '-', expr_001)
    expr_003: Expr = BinOp(variables[5973], '-', expr_002)
    expr_004: Expr = BinOp(variables[5893], '*', variables[5974])
    expr_005: Expr = BinOp(variables[5854], '*', variables[5882])
    expr_006: Expr = BinOp(expr_004, '+', expr_005)
    expr_007: Expr = BinOp(variables[5972], '-', expr_006)
    block: Block = Block(name='MUL', uid=5768,
        algebraic_vars=list((variables[5973], variables[5972])),
        in_vars=list((variables[5893], variables[5882], variables[5854], variables[5974])),
        out_vars=list((variables[5973], variables[5972])),
        algebraic_eqs=list((expr_003, expr_007)))
    return block


def _build_block_mul_084(factory: VarFactory, blocks: dict[int, Block]) -> Block:
    """Construct MUL.

    :param factory: Circuit-wide symbolic namespace.
    :param blocks: Already constructed children indexed by stable identity.
    :return: Complete block with its original equations and initialization.
    """
    variables: dict[int, Var] = factory.get_vars_dict()
    constants: dict[int, Const] = factory.get_const_dict()
    derivatives: dict[int, Var] = factory.get_diff_var_dict()
    # Reuse expression objects so shared formulas retain their graph structure.
    expr_000: Expr = BinOp(variables[5963], '*', variables[5961])
    expr_001: Expr = BinOp(variables[5962], '*', variables[5960])
    expr_002: Expr = BinOp(expr_000, '-', expr_001)
    expr_003: Expr = BinOp(variables[5951], '-', expr_002)
    expr_004: Expr = BinOp(variables[5963], '*', variables[5960])
    expr_005: Expr = BinOp(variables[5961], '*', variables[5962])
    expr_006: Expr = BinOp(expr_004, '+', expr_005)
    expr_007: Expr = BinOp(variables[5950], '-', expr_006)
    block: Block = Block(name='MUL', uid=5767,
        algebraic_vars=list((variables[5951], variables[5950])),
        in_vars=list((variables[5963], variables[5962], variables[5961], variables[5960])),
        out_vars=list((variables[5951], variables[5950])),
        algebraic_eqs=list((expr_003, expr_007)))
    return block


def _build_block_mul_085(factory: VarFactory, blocks: dict[int, Block]) -> Block:
    """Construct MUL.

    :param factory: Circuit-wide symbolic namespace.
    :param blocks: Already constructed children indexed by stable identity.
    :return: Complete block with its original equations and initialization.
    """
    variables: dict[int, Var] = factory.get_vars_dict()
    constants: dict[int, Const] = factory.get_const_dict()
    derivatives: dict[int, Var] = factory.get_diff_var_dict()
    # Reuse expression objects so shared formulas retain their graph structure.
    expr_000: Expr = BinOp(variables[5951], '*', variables[5949])
    expr_001: Expr = BinOp(variables[5950], '*', variables[5948])
    expr_002: Expr = BinOp(expr_000, '-', expr_001)
    expr_003: Expr = BinOp(variables[5753], '-', expr_002)
    expr_004: Expr = BinOp(variables[5951], '*', variables[5948])
    expr_005: Expr = BinOp(variables[5949], '*', variables[5950])
    expr_006: Expr = BinOp(expr_004, '+', expr_005)
    expr_007: Expr = BinOp(variables[5752], '-', expr_006)
    block: Block = Block(name='MUL', uid=5766,
        algebraic_vars=list((variables[5753], variables[5752])),
        in_vars=list((variables[5951], variables[5950], variables[5949], variables[5948])),
        out_vars=list((variables[5753], variables[5752])),
        algebraic_eqs=list((expr_003, expr_007)))
    return block


def _build_block_multiplier_086(factory: VarFactory, blocks: dict[int, Block]) -> Block:
    """Construct Multiplier.

    :param factory: Circuit-wide symbolic namespace.
    :param blocks: Already constructed children indexed by stable identity.
    :return: Complete block with its original equations and initialization.
    """
    variables: dict[int, Var] = factory.get_vars_dict()
    constants: dict[int, Const] = factory.get_const_dict()
    derivatives: dict[int, Var] = factory.get_diff_var_dict()
    # Reuse expression objects so shared formulas retain their graph structure.
    expr_000: Expr = BinOp(variables[5944], '*', variables[5943])
    expr_001: Expr = BinOp(variables[5942], '-', expr_000)
    expr_002: Expr = BinOp(variables[5944], '*', variables[5943])
    block: Block = Block(name='Multiplier', uid=5765,
        algebraic_vars=list((variables[5942],)),
        in_vars=list((variables[5944], variables[5943])),
        out_vars=list((variables[5942],)),
        algebraic_eqs=list((expr_001,)),
        post_init_seed_eqs=dict(((variables[5942], expr_002),)))
    return block


def _build_block_summation_point_087(factory: VarFactory, blocks: dict[int, Block]) -> Block:
    """Construct Summation Point.

    :param factory: Circuit-wide symbolic namespace.
    :param blocks: Already constructed children indexed by stable identity.
    :return: Complete block with its original equations and initialization.
    """
    variables: dict[int, Var] = factory.get_vars_dict()
    constants: dict[int, Const] = factory.get_const_dict()
    derivatives: dict[int, Var] = factory.get_diff_var_dict()
    # Reuse expression objects so shared formulas retain their graph structure.
    expr_000: Expr = BinOp(constants[5940], '*', variables[4958])
    expr_001: Expr = BinOp(constants[5941], '+', expr_000)
    expr_002: Expr = BinOp(constants[5937], '*', variables[5854])
    expr_003: Expr = BinOp(expr_001, '+', expr_002)
    expr_004: Expr = BinOp(variables[5933], '-', expr_003)
    block: Block = Block(name='Summation Point', uid=5764,
        algebraic_vars=list((variables[5933],)),
        in_vars=list((variables[4958], variables[5854])),
        out_vars=list((variables[5933],)),
        algebraic_eqs=list((expr_004,)))
    return block


def _build_block_summation_point_1_088(factory: VarFactory, blocks: dict[int, Block]) -> Block:
    """Construct Summation Point(1).

    :param factory: Circuit-wide symbolic namespace.
    :param blocks: Already constructed children indexed by stable identity.
    :return: Complete block with its original equations and initialization.
    """
    variables: dict[int, Var] = factory.get_vars_dict()
    constants: dict[int, Const] = factory.get_const_dict()
    derivatives: dict[int, Var] = factory.get_diff_var_dict()
    # Reuse expression objects so shared formulas retain their graph structure.
    expr_000: Expr = BinOp(constants[5931], '*', variables[4957])
    expr_001: Expr = BinOp(constants[5932], '+', expr_000)
    expr_002: Expr = BinOp(constants[5928], '*', variables[5853])
    expr_003: Expr = BinOp(expr_001, '+', expr_002)
    expr_004: Expr = BinOp(variables[5924], '-', expr_003)
    block: Block = Block(name='Summation Point(1)', uid=5763,
        algebraic_vars=list((variables[5924],)),
        in_vars=list((variables[4957], variables[5853])),
        out_vars=list((variables[5924],)),
        algebraic_eqs=list((expr_004,)))
    return block


def _build_block_summation_point_2_089(factory: VarFactory, blocks: dict[int, Block]) -> Block:
    """Construct Summation Point(2).

    :param factory: Circuit-wide symbolic namespace.
    :param blocks: Already constructed children indexed by stable identity.
    :return: Complete block with its original equations and initialization.
    """
    variables: dict[int, Var] = factory.get_vars_dict()
    constants: dict[int, Const] = factory.get_const_dict()
    derivatives: dict[int, Var] = factory.get_diff_var_dict()
    # Reuse expression objects so shared formulas retain their graph structure.
    expr_000: Expr = BinOp(constants[5922], '*', variables[5915])
    expr_001: Expr = BinOp(constants[5923], '+', expr_000)
    expr_002: Expr = BinOp(constants[5919], '*', variables[5914])
    expr_003: Expr = BinOp(expr_001, '+', expr_002)
    expr_004: Expr = BinOp(variables[5854], '-', expr_003)
    block: Block = Block(name='Summation Point(2)', uid=5762,
        algebraic_vars=list((variables[5854],)),
        in_vars=list((variables[5915], variables[5914])),
        out_vars=list((variables[5854],)),
        algebraic_eqs=list((expr_004,)))
    return block


def _build_block_summation_point_3_090(factory: VarFactory, blocks: dict[int, Block]) -> Block:
    """Construct Summation Point(3).

    :param factory: Circuit-wide symbolic namespace.
    :param blocks: Already constructed children indexed by stable identity.
    :return: Complete block with its original equations and initialization.
    """
    variables: dict[int, Var] = factory.get_vars_dict()
    constants: dict[int, Const] = factory.get_const_dict()
    derivatives: dict[int, Var] = factory.get_diff_var_dict()
    # Reuse expression objects so shared formulas retain their graph structure.
    expr_000: Expr = BinOp(constants[5912], '*', variables[5905])
    expr_001: Expr = BinOp(constants[5913], '+', expr_000)
    expr_002: Expr = BinOp(constants[5909], '*', variables[5904])
    expr_003: Expr = BinOp(expr_001, '+', expr_002)
    expr_004: Expr = BinOp(variables[5853], '-', expr_003)
    block: Block = Block(name='Summation Point(3)', uid=5761,
        algebraic_vars=list((variables[5853],)),
        in_vars=list((variables[5905], variables[5904])),
        out_vars=list((variables[5853],)),
        algebraic_eqs=list((expr_004,)))
    return block


def _build_block_summation_point_4_091(factory: VarFactory, blocks: dict[int, Block]) -> Block:
    """Construct Summation Point(4).

    :param factory: Circuit-wide symbolic namespace.
    :param blocks: Already constructed children indexed by stable identity.
    :return: Complete block with its original equations and initialization.
    """
    variables: dict[int, Var] = factory.get_vars_dict()
    constants: dict[int, Const] = factory.get_const_dict()
    derivatives: dict[int, Var] = factory.get_diff_var_dict()
    # Reuse expression objects so shared formulas retain their graph structure.
    expr_000: Expr = BinOp(constants[5902], '*', variables[5895])
    expr_001: Expr = BinOp(constants[5903], '+', expr_000)
    expr_002: Expr = BinOp(constants[5899], '*', variables[5894])
    expr_003: Expr = BinOp(expr_001, '+', expr_002)
    expr_004: Expr = BinOp(variables[5893], '-', expr_003)
    block: Block = Block(name='Summation Point(4)', uid=5760,
        algebraic_vars=list((variables[5893],)),
        in_vars=list((variables[5895], variables[5894])),
        out_vars=list((variables[5893],)),
        algebraic_eqs=list((expr_004,)))
    return block


def _build_block_summation_point_5_092(factory: VarFactory, blocks: dict[int, Block]) -> Block:
    """Construct Summation Point(5).

    :param factory: Circuit-wide symbolic namespace.
    :param blocks: Already constructed children indexed by stable identity.
    :return: Complete block with its original equations and initialization.
    """
    variables: dict[int, Var] = factory.get_vars_dict()
    constants: dict[int, Const] = factory.get_const_dict()
    derivatives: dict[int, Var] = factory.get_diff_var_dict()
    # Reuse expression objects so shared formulas retain their graph structure.
    expr_000: Expr = BinOp(constants[5891], '*', variables[5884])
    expr_001: Expr = BinOp(constants[5892], '+', expr_000)
    expr_002: Expr = BinOp(constants[5888], '*', variables[5883])
    expr_003: Expr = BinOp(expr_001, '+', expr_002)
    expr_004: Expr = BinOp(variables[5882], '-', expr_003)
    block: Block = Block(name='Summation Point(5)', uid=5759,
        algebraic_vars=list((variables[5882],)),
        in_vars=list((variables[5884], variables[5883])),
        out_vars=list((variables[5882],)),
        algebraic_eqs=list((expr_004,)))
    return block


def _build_block_dqg_dqs_add_093(factory: VarFactory, blocks: dict[int, Block]) -> Block:
    """Construct dqg-dqs_add.

    :param factory: Circuit-wide symbolic namespace.
    :param blocks: Already constructed children indexed by stable identity.
    :return: Complete block with its original equations and initialization.
    """
    variables: dict[int, Var] = factory.get_vars_dict()
    constants: dict[int, Const] = factory.get_const_dict()
    derivatives: dict[int, Var] = factory.get_diff_var_dict()
    # Reuse expression objects so shared formulas retain their graph structure.
    expr_000: Expr = Func(variables[5869], 'cos')
    expr_001: Expr = BinOp(variables[5753], '*', expr_000)
    expr_002: Expr = Func(variables[5869], 'sin')
    expr_003: Expr = BinOp(variables[5752], '*', expr_002)
    expr_004: Expr = BinOp(expr_001, '-', expr_003)
    expr_005: Expr = BinOp(variables[5868], '-', expr_004)
    expr_006: Expr = Func(variables[5869], 'sin')
    expr_007: Expr = BinOp(variables[5753], '*', expr_006)
    expr_008: Expr = Func(variables[5869], 'cos')
    expr_009: Expr = BinOp(variables[5752], '*', expr_008)
    expr_010: Expr = BinOp(expr_007, '+', expr_009)
    expr_011: Expr = BinOp(variables[5867], '-', expr_010)
    block: Block = Block(name='dqg-dqs_add', uid=5758,
        algebraic_vars=list((variables[5868], variables[5867])),
        in_vars=list((variables[5753], variables[5752], variables[5869])),
        out_vars=list((variables[5868], variables[5867])),
        algebraic_eqs=list((expr_005, expr_011)))
    return block


def _build_block_dqg_dqs_add_094(factory: VarFactory, blocks: dict[int, Block]) -> Block:
    """Construct dqg-dqs_add.

    :param factory: Circuit-wide symbolic namespace.
    :param blocks: Already constructed children indexed by stable identity.
    :return: Complete block with its original equations and initialization.
    """
    variables: dict[int, Var] = factory.get_vars_dict()
    constants: dict[int, Const] = factory.get_const_dict()
    derivatives: dict[int, Var] = factory.get_diff_var_dict()
    # Reuse expression objects so shared formulas retain their graph structure.
    expr_000: Expr = Func(variables[5852], 'cos')
    expr_001: Expr = BinOp(variables[5854], '*', expr_000)
    expr_002: Expr = Func(variables[5852], 'sin')
    expr_003: Expr = BinOp(variables[5853], '*', expr_002)
    expr_004: Expr = BinOp(expr_001, '-', expr_003)
    expr_005: Expr = BinOp(variables[5751], '-', expr_004)
    expr_006: Expr = Func(variables[5852], 'sin')
    expr_007: Expr = BinOp(variables[5854], '*', expr_006)
    expr_008: Expr = Func(variables[5852], 'cos')
    expr_009: Expr = BinOp(variables[5853], '*', expr_008)
    expr_010: Expr = BinOp(expr_007, '+', expr_009)
    expr_011: Expr = BinOp(variables[5750], '-', expr_010)
    block: Block = Block(name='dqg-dqs_add', uid=5757,
        algebraic_vars=list((variables[5751], variables[5750])),
        in_vars=list((variables[5854], variables[5853], variables[5852])),
        out_vars=list((variables[5751], variables[5750])),
        algebraic_eqs=list((expr_005, expr_011)))
    return block


def _build_block_dqg_dqs_sub_095(factory: VarFactory, blocks: dict[int, Block]) -> Block:
    """Construct dqg-dqs_sub.

    :param factory: Circuit-wide symbolic namespace.
    :param blocks: Already constructed children indexed by stable identity.
    :return: Complete block with its original equations and initialization.
    """
    variables: dict[int, Var] = factory.get_vars_dict()
    constants: dict[int, Const] = factory.get_const_dict()
    derivatives: dict[int, Var] = factory.get_diff_var_dict()
    # Reuse expression objects so shared formulas retain their graph structure.
    expr_000: Expr = BinOp(constants[5844], '*', variables[5836])
    expr_001: Expr = Func(expr_000, 'cos')
    expr_002: Expr = BinOp(variables[5755], '*', expr_001)
    expr_003: Expr = Func(expr_000, 'sin')
    expr_004: Expr = BinOp(variables[5754], '*', expr_003)
    expr_005: Expr = BinOp(expr_002, '-', expr_004)
    expr_006: Expr = BinOp(variables[5835], '-', expr_005)
    expr_007: Expr = BinOp(constants[5844], '*', variables[5836])
    expr_008: Expr = Func(expr_007, 'sin')
    expr_009: Expr = BinOp(variables[5755], '*', expr_008)
    expr_010: Expr = Func(expr_007, 'cos')
    expr_011: Expr = BinOp(variables[5754], '*', expr_010)
    expr_012: Expr = BinOp(expr_009, '+', expr_011)
    expr_013: Expr = BinOp(variables[5834], '-', expr_012)
    block: Block = Block(name='dqg-dqs_sub', uid=5756,
        algebraic_vars=list((variables[5835], variables[5834])),
        in_vars=list((variables[5755], variables[5754], variables[5836])),
        out_vars=list((variables[5835], variables[5834])),
        algebraic_eqs=list((expr_006, expr_013)))
    return block


def _build_block_rotor_state_and_internal_voltage_096(factory: VarFactory, blocks: dict[int, Block]) -> Block:
    """Construct Rotor State and Internal Voltage.

    :param factory: Circuit-wide symbolic namespace.
    :param blocks: Already constructed children indexed by stable identity.
    :return: Complete block with its original equations and initialization.
    """
    variables: dict[int, Var] = factory.get_vars_dict()
    constants: dict[int, Const] = factory.get_const_dict()
    derivatives: dict[int, Var] = factory.get_diff_var_dict()
    # Reuse expression objects so shared formulas retain their graph structure.
    expr_000: Expr = UnOp('-', constants[5824])
    block: Block = Block(name='Rotor State and Internal Voltage', uid=4203,
        in_vars=list((variables[4480], variables[4479], variables[5755], variables[5754], variables[4958], variables[4957], variables[5526])),
        out_vars=list((variables[5753], variables[5752], variables[5751], variables[5750], variables[5396])),
        init_eqs=dict(((variables[5833], constants[5832]), (variables[5831], constants[5830]), (variables[5829], constants[5828]), (variables[5827], constants[5826]), (variables[5751], constants[5825]), (variables[5750], expr_000))),
        event_dict=dict(((variables[5822], constants[5821]), (variables[5820], constants[5819]), (variables[5818], constants[5817]), (variables[5816], constants[5815]), (variables[5814], constants[5813]), (variables[5812], constants[5811]), (variables[5810], constants[5809]), (variables[5808], constants[5807]), (variables[5806], constants[5805]), (variables[5804], constants[5803]))),
        children=list((blocks[5802], blocks[5801], blocks[5800], blocks[5799], blocks[5798], blocks[5797], blocks[5796], blocks[5795], blocks[5794], blocks[5793], blocks[5792], blocks[5791], blocks[5790], blocks[5789], blocks[5788], blocks[5787], blocks[5786], blocks[5785], blocks[5784], blocks[5783], blocks[5782], blocks[5781], blocks[5780], blocks[5779], blocks[5778], blocks[5777], blocks[5776], blocks[5775], blocks[5774], blocks[5773], blocks[5772], blocks[5771], blocks[5770], blocks[5769], blocks[5768], blocks[5767], blocks[5766], blocks[5765], blocks[5764], blocks[5763], blocks[5762], blocks[5761], blocks[5760], blocks[5759], blocks[5758], blocks[5757], blocks[5756])))
    return block


def _build_block_1_097(factory: VarFactory, blocks: dict[int, Block]) -> Block:
    """Construct -1.

    :param factory: Circuit-wide symbolic namespace.
    :param blocks: Already constructed children indexed by stable identity.
    :return: Complete block with its original equations and initialization.
    """
    variables: dict[int, Var] = factory.get_vars_dict()
    constants: dict[int, Const] = factory.get_const_dict()
    derivatives: dict[int, Var] = factory.get_diff_var_dict()
    # Reuse expression objects so shared formulas retain their graph structure.
    expr_000: Expr = UnOp('-', variables[5591])
    expr_001: Expr = BinOp(variables[5659], '-', expr_000)
    block: Block = Block(name='-1', uid=5551,
        algebraic_vars=list((variables[5659],)),
        in_vars=list((variables[5591],)),
        out_vars=list((variables[5659],)),
        algebraic_eqs=list((expr_001,)))
    return block


def _build_block_0_098(factory: VarFactory, blocks: dict[int, Block]) -> Block:
    """Construct 0.

    :param factory: Circuit-wide symbolic namespace.
    :param blocks: Already constructed children indexed by stable identity.
    :return: Complete block with its original equations and initialization.
    """
    variables: dict[int, Var] = factory.get_vars_dict()
    constants: dict[int, Const] = factory.get_const_dict()
    derivatives: dict[int, Var] = factory.get_diff_var_dict()
    # Reuse expression objects so shared formulas retain their graph structure.
    expr_000: Expr = BinOp(variables[5593], '-', constants[5747])
    block: Block = Block(name='0', uid=5550,
        algebraic_vars=list((variables[5593],)),
        out_vars=list((variables[5593],)),
        algebraic_eqs=list((expr_000,)))
    return block


def _build_block_1_099(factory: VarFactory, blocks: dict[int, Block]) -> Block:
    """Construct 1.

    :param factory: Circuit-wide symbolic namespace.
    :param blocks: Already constructed children indexed by stable identity.
    :return: Complete block with its original equations and initialization.
    """
    variables: dict[int, Var] = factory.get_vars_dict()
    constants: dict[int, Const] = factory.get_const_dict()
    derivatives: dict[int, Var] = factory.get_diff_var_dict()
    # Reuse expression objects so shared formulas retain their graph structure.
    expr_000: Expr = BinOp(variables[5646], '-', constants[5745])
    block: Block = Block(name='1', uid=5549,
        algebraic_vars=list((variables[5646],)),
        out_vars=list((variables[5646],)),
        algebraic_eqs=list((expr_000,)))
    return block


def _build_block_1_1_st_100(factory: VarFactory, blocks: dict[int, Block]) -> Block:
    """Construct 1/(1+sT).

    :param factory: Circuit-wide symbolic namespace.
    :param blocks: Already constructed children indexed by stable identity.
    :return: Complete block with its original equations and initialization.
    """
    variables: dict[int, Var] = factory.get_vars_dict()
    constants: dict[int, Const] = factory.get_const_dict()
    derivatives: dict[int, Var] = factory.get_diff_var_dict()
    # Reuse expression objects so shared formulas retain their graph structure.
    expr_000: Expr = BinOp(variables[5644], '-', variables[5577])
    expr_001: Expr = Func(variables[5731], 'heaviside')
    expr_002: Expr = UnOp('-', variables[5731])
    expr_003: Expr = Func(expr_002, 'heaviside')
    expr_004: Expr = BinOp(expr_001, '+', expr_003)
    expr_005: Expr = BinOp(expr_004, '*', variables[5731])
    expr_006: Expr = BinOp(constants[5724], '-', expr_004)
    expr_007: Expr = BinOp(expr_006, '*', constants[5722])
    expr_008: Expr = BinOp(expr_005, '+', expr_007)
    expr_009: Expr = BinOp(expr_000, '/', expr_008)
    expr_010: Expr = BinOp(variables[5588], '-', variables[5577])
    expr_011: Comparison = Comparison(variables[5731], CmpOp.GT, constants[5718])
    block: Block = Block(name='1/(1+sT)', uid=5548,
        state_vars=list((variables[5577],)),
        algebraic_vars=list((variables[5588],)),
        diff_vars=list((derivatives[5732],)),
        in_vars=list((variables[5644],)),
        out_vars=list((variables[5588],)),
        state_eqs=list((expr_009,)),
        algebraic_eqs=list((expr_010,)),
        inequalities=list((expr_011,)),
        event_dict=dict(((variables[5731], variables[5567]),)))
    return block


def _build_block_1_1_st_101(factory: VarFactory, blocks: dict[int, Block]) -> Block:
    """Construct 1/(1+sT).

    :param factory: Circuit-wide symbolic namespace.
    :param blocks: Already constructed children indexed by stable identity.
    :return: Complete block with its original equations and initialization.
    """
    variables: dict[int, Var] = factory.get_vars_dict()
    constants: dict[int, Const] = factory.get_const_dict()
    derivatives: dict[int, Var] = factory.get_diff_var_dict()
    # Reuse expression objects so shared formulas retain their graph structure.
    expr_000: Expr = BinOp(variables[5643], '-', variables[5575])
    expr_001: Expr = Func(variables[5715], 'heaviside')
    expr_002: Expr = UnOp('-', variables[5715])
    expr_003: Expr = Func(expr_002, 'heaviside')
    expr_004: Expr = BinOp(expr_001, '+', expr_003)
    expr_005: Expr = BinOp(expr_004, '*', variables[5715])
    expr_006: Expr = BinOp(constants[5724], '-', expr_004)
    expr_007: Expr = BinOp(expr_006, '*', constants[5722])
    expr_008: Expr = BinOp(expr_005, '+', expr_007)
    expr_009: Expr = BinOp(expr_000, '/', expr_008)
    expr_010: Expr = BinOp(variables[5583], '-', variables[5575])
    expr_011: Comparison = Comparison(variables[5715], CmpOp.GT, constants[5718])
    block: Block = Block(name='1/(1+sT)', uid=5547,
        state_vars=list((variables[5575],)),
        algebraic_vars=list((variables[5583],)),
        diff_vars=list((derivatives[5716],)),
        in_vars=list((variables[5643],)),
        out_vars=list((variables[5583],)),
        state_eqs=list((expr_009,)),
        algebraic_eqs=list((expr_010,)),
        inequalities=list((expr_011,)),
        event_dict=dict(((variables[5715], variables[5567]),)))
    return block


def _build_block_c_102(factory: VarFactory, blocks: dict[int, Block]) -> Block:
    """Construct C.

    :param factory: Circuit-wide symbolic namespace.
    :param blocks: Already constructed children indexed by stable identity.
    :return: Complete block with its original equations and initialization.
    """
    variables: dict[int, Var] = factory.get_vars_dict()
    constants: dict[int, Const] = factory.get_const_dict()
    derivatives: dict[int, Var] = factory.get_diff_var_dict()
    # Reuse expression objects so shared formulas retain their graph structure.
    expr_000: Expr = BinOp(variables[5712], '-', variables[5713])
    block: Block = Block(name='C', uid=5546,
        algebraic_vars=list((variables[5712],)),
        out_vars=list((variables[5712],)),
        algebraic_eqs=list((expr_000,)),
        event_dict=dict(((variables[5713], variables[5559]),)))
    return block


def _build_block_c_103(factory: VarFactory, blocks: dict[int, Block]) -> Block:
    """Construct C.

    :param factory: Circuit-wide symbolic namespace.
    :param blocks: Already constructed children indexed by stable identity.
    :return: Complete block with its original equations and initialization.
    """
    variables: dict[int, Var] = factory.get_vars_dict()
    constants: dict[int, Const] = factory.get_const_dict()
    derivatives: dict[int, Var] = factory.get_diff_var_dict()
    # Reuse expression objects so shared formulas retain their graph structure.
    expr_000: Expr = BinOp(variables[5709], '-', variables[5710])
    block: Block = Block(name='C', uid=5545,
        algebraic_vars=list((variables[5709],)),
        out_vars=list((variables[5709],)),
        algebraic_eqs=list((expr_000,)),
        event_dict=dict(((variables[5710], variables[5557]),)))
    return block


def _build_block_c_104(factory: VarFactory, blocks: dict[int, Block]) -> Block:
    """Construct C.

    :param factory: Circuit-wide symbolic namespace.
    :param blocks: Already constructed children indexed by stable identity.
    :return: Complete block with its original equations and initialization.
    """
    variables: dict[int, Var] = factory.get_vars_dict()
    constants: dict[int, Const] = factory.get_const_dict()
    derivatives: dict[int, Var] = factory.get_diff_var_dict()
    # Reuse expression objects so shared formulas retain their graph structure.
    expr_000: Expr = BinOp(variables[5706], '-', variables[5707])
    block: Block = Block(name='C', uid=5544,
        algebraic_vars=list((variables[5706],)),
        out_vars=list((variables[5706],)),
        algebraic_eqs=list((expr_000,)),
        event_dict=dict(((variables[5707], variables[5555]),)))
    return block


def _build_block_c_105(factory: VarFactory, blocks: dict[int, Block]) -> Block:
    """Construct C.

    :param factory: Circuit-wide symbolic namespace.
    :param blocks: Already constructed children indexed by stable identity.
    :return: Complete block with its original equations and initialization.
    """
    variables: dict[int, Var] = factory.get_vars_dict()
    constants: dict[int, Const] = factory.get_const_dict()
    derivatives: dict[int, Var] = factory.get_diff_var_dict()
    # Reuse expression objects so shared formulas retain their graph structure.
    expr_000: Expr = BinOp(variables[5703], '-', variables[5704])
    block: Block = Block(name='C', uid=5543,
        algebraic_vars=list((variables[5703],)),
        out_vars=list((variables[5703],)),
        algebraic_eqs=list((expr_000,)),
        event_dict=dict(((variables[5704], variables[5553]),)))
    return block


def _build_block_c1_c2_106(factory: VarFactory, blocks: dict[int, Block]) -> Block:
    """Construct C1/C2.

    :param factory: Circuit-wide symbolic namespace.
    :param blocks: Already constructed children indexed by stable identity.
    :return: Complete block with its original equations and initialization.
    """
    variables: dict[int, Var] = factory.get_vars_dict()
    constants: dict[int, Const] = factory.get_const_dict()
    derivatives: dict[int, Var] = factory.get_diff_var_dict()
    # Reuse expression objects so shared formulas retain their graph structure.
    expr_000: Expr = Func(variables[5689], 'heaviside')
    expr_001: Expr = UnOp('-', variables[5689])
    expr_002: Expr = Func(expr_001, 'heaviside')
    expr_003: Expr = BinOp(expr_000, '+', expr_002)
    expr_004: Expr = BinOp(expr_003, '*', variables[5689])
    expr_005: Expr = BinOp(constants[5697], '-', expr_003)
    expr_006: Expr = BinOp(expr_005, '*', constants[5695])
    expr_007: Expr = BinOp(expr_004, '+', expr_006)
    expr_008: Expr = BinOp(variables[5690], '/', expr_007)
    expr_009: Expr = BinOp(variables[5645], '-', expr_008)
    block: Block = Block(name='C1/C2', uid=5542,
        algebraic_vars=list((variables[5645],)),
        out_vars=list((variables[5645],)),
        algebraic_eqs=list((expr_009,)),
        event_dict=dict(((variables[5690], variables[5565]), (variables[5689], variables[5563]))))
    return block


def _build_block_k_107(factory: VarFactory, blocks: dict[int, Block]) -> Block:
    """Construct K.

    :param factory: Circuit-wide symbolic namespace.
    :param blocks: Already constructed children indexed by stable identity.
    :return: Complete block with its original equations and initialization.
    """
    variables: dict[int, Var] = factory.get_vars_dict()
    constants: dict[int, Const] = factory.get_const_dict()
    derivatives: dict[int, Var] = factory.get_diff_var_dict()
    # Reuse expression objects so shared formulas retain their graph structure.
    expr_000: Expr = BinOp(variables[5686], '*', variables[5658])
    expr_001: Expr = BinOp(variables[5395], '-', expr_000)
    block: Block = Block(name='K', uid=5541,
        algebraic_vars=list((variables[5395],)),
        in_vars=list((variables[5658],)),
        out_vars=list((variables[5395],)),
        algebraic_eqs=list((expr_001,)),
        event_dict=dict(((variables[5686], variables[5561]),)))
    return block


def _build_block_k_108(factory: VarFactory, blocks: dict[int, Block]) -> Block:
    """Construct K.

    :param factory: Circuit-wide symbolic namespace.
    :param blocks: Already constructed children indexed by stable identity.
    :return: Complete block with its original equations and initialization.
    """
    variables: dict[int, Var] = factory.get_vars_dict()
    constants: dict[int, Const] = factory.get_const_dict()
    derivatives: dict[int, Var] = factory.get_diff_var_dict()
    # Reuse expression objects so shared formulas retain their graph structure.
    expr_000: Expr = BinOp(variables[5683], '*', variables[5657])
    expr_001: Expr = BinOp(variables[5682], '-', expr_000)
    block: Block = Block(name='K', uid=5540,
        algebraic_vars=list((variables[5682],)),
        in_vars=list((variables[5657],)),
        out_vars=list((variables[5682],)),
        algebraic_eqs=list((expr_001,)),
        event_dict=dict(((variables[5683], variables[5561]),)))
    return block


def _build_block_kp_ki_s_109(factory: VarFactory, blocks: dict[int, Block]) -> Block:
    """Construct Kp+Ki/s.

    :param factory: Circuit-wide symbolic namespace.
    :param blocks: Already constructed children indexed by stable identity.
    :return: Complete block with its original equations and initialization.
    """
    variables: dict[int, Var] = factory.get_vars_dict()
    constants: dict[int, Const] = factory.get_const_dict()
    derivatives: dict[int, Var] = factory.get_diff_var_dict()
    # Reuse expression objects so shared formulas retain their graph structure.
    expr_000: Expr = BinOp(variables[5675], '*', variables[5634])
    expr_001: Expr = BinOp(variables[5676], '*', variables[5634])
    expr_002: Expr = BinOp(expr_001, '+', variables[5581])
    expr_003: Expr = BinOp(variables[5648], '-', expr_002)
    block: Block = Block(name='Kp+Ki/s', uid=5539,
        state_vars=list((variables[5581],)),
        algebraic_vars=list((variables[5648],)),
        diff_vars=list((derivatives[5677],)),
        in_vars=list((variables[5634],)),
        out_vars=list((variables[5648],)),
        state_eqs=list((expr_000,)),
        algebraic_eqs=list((expr_003,)),
        event_dict=dict(((variables[5676], variables[5571]), (variables[5675], variables[5569]))))
    return block


def _build_block_kp_ki_s_110(factory: VarFactory, blocks: dict[int, Block]) -> Block:
    """Construct Kp+Ki/s.

    :param factory: Circuit-wide symbolic namespace.
    :param blocks: Already constructed children indexed by stable identity.
    :return: Complete block with its original equations and initialization.
    """
    variables: dict[int, Var] = factory.get_vars_dict()
    constants: dict[int, Const] = factory.get_const_dict()
    derivatives: dict[int, Var] = factory.get_diff_var_dict()
    # Reuse expression objects so shared formulas retain their graph structure.
    expr_000: Expr = BinOp(variables[5668], '*', variables[5625])
    expr_001: Expr = BinOp(variables[5669], '*', variables[5625])
    expr_002: Expr = BinOp(expr_001, '+', variables[5579])
    expr_003: Expr = BinOp(variables[5647], '-', expr_002)
    block: Block = Block(name='Kp+Ki/s', uid=5538,
        state_vars=list((variables[5579],)),
        algebraic_vars=list((variables[5647],)),
        diff_vars=list((derivatives[5670],)),
        in_vars=list((variables[5625],)),
        out_vars=list((variables[5647],)),
        state_eqs=list((expr_000,)),
        algebraic_eqs=list((expr_003,)),
        event_dict=dict(((variables[5669], variables[5571]), (variables[5668], variables[5569]))))
    return block


def _build_block_mul_111(factory: VarFactory, blocks: dict[int, Block]) -> Block:
    """Construct MUL.

    :param factory: Circuit-wide symbolic namespace.
    :param blocks: Already constructed children indexed by stable identity.
    :return: Complete block with its original equations and initialization.
    """
    variables: dict[int, Var] = factory.get_vars_dict()
    constants: dict[int, Const] = factory.get_const_dict()
    derivatives: dict[int, Var] = factory.get_diff_var_dict()
    # Reuse expression objects so shared formulas retain their graph structure.
    expr_000: Expr = BinOp(variables[4432], '*', variables[5592])
    expr_001: Expr = BinOp(variables[4431], '*', variables[5659])
    expr_002: Expr = BinOp(expr_000, '-', expr_001)
    expr_003: Expr = BinOp(variables[5658], '-', expr_002)
    expr_004: Expr = BinOp(variables[4432], '*', variables[5659])
    expr_005: Expr = BinOp(variables[5592], '*', variables[4431])
    expr_006: Expr = BinOp(expr_004, '+', expr_005)
    expr_007: Expr = BinOp(variables[5657], '-', expr_006)
    block: Block = Block(name='MUL', uid=5537,
        algebraic_vars=list((variables[5658], variables[5657])),
        in_vars=list((variables[4432], variables[4431], variables[5592], variables[5659])),
        out_vars=list((variables[5658], variables[5657])),
        algebraic_eqs=list((expr_003, expr_007)))
    return block


def _build_block_mul_112(factory: VarFactory, blocks: dict[int, Block]) -> Block:
    """Construct MUL.

    :param factory: Circuit-wide symbolic namespace.
    :param blocks: Already constructed children indexed by stable identity.
    :return: Complete block with its original equations and initialization.
    """
    variables: dict[int, Var] = factory.get_vars_dict()
    constants: dict[int, Const] = factory.get_const_dict()
    derivatives: dict[int, Var] = factory.get_diff_var_dict()
    # Reuse expression objects so shared formulas retain their graph structure.
    expr_000: Expr = BinOp(variables[5648], '*', variables[5646])
    expr_001: Expr = BinOp(variables[5647], '*', variables[5645])
    expr_002: Expr = BinOp(expr_000, '-', expr_001)
    expr_003: Expr = BinOp(variables[5644], '-', expr_002)
    expr_004: Expr = BinOp(variables[5648], '*', variables[5645])
    expr_005: Expr = BinOp(variables[5646], '*', variables[5647])
    expr_006: Expr = BinOp(expr_004, '+', expr_005)
    expr_007: Expr = BinOp(variables[5643], '-', expr_006)
    block: Block = Block(name='MUL', uid=5536,
        algebraic_vars=list((variables[5644], variables[5643])),
        in_vars=list((variables[5648], variables[5647], variables[5646], variables[5645])),
        out_vars=list((variables[5644], variables[5643])),
        algebraic_eqs=list((expr_003, expr_007)))
    return block


def _build_block_summation_point_113(factory: VarFactory, blocks: dict[int, Block]) -> Block:
    """Construct Summation Point.

    :param factory: Circuit-wide symbolic namespace.
    :param blocks: Already constructed children indexed by stable identity.
    :return: Complete block with its original equations and initialization.
    """
    variables: dict[int, Var] = factory.get_vars_dict()
    constants: dict[int, Const] = factory.get_const_dict()
    derivatives: dict[int, Var] = factory.get_diff_var_dict()
    # Reuse expression objects so shared formulas retain their graph structure.
    expr_000: Expr = BinOp(constants[5641], '*', variables[4794])
    expr_001: Expr = BinOp(constants[5642], '+', expr_000)
    expr_002: Expr = BinOp(constants[5638], '*', variables[5592])
    expr_003: Expr = BinOp(expr_001, '+', expr_002)
    expr_004: Expr = BinOp(variables[5634], '-', expr_003)
    block: Block = Block(name='Summation Point', uid=5535,
        algebraic_vars=list((variables[5634],)),
        in_vars=list((variables[4794], variables[5592])),
        out_vars=list((variables[5634],)),
        algebraic_eqs=list((expr_004,)))
    return block


def _build_block_summation_point_1_114(factory: VarFactory, blocks: dict[int, Block]) -> Block:
    """Construct Summation Point(1).

    :param factory: Circuit-wide symbolic namespace.
    :param blocks: Already constructed children indexed by stable identity.
    :return: Complete block with its original equations and initialization.
    """
    variables: dict[int, Var] = factory.get_vars_dict()
    constants: dict[int, Const] = factory.get_const_dict()
    derivatives: dict[int, Var] = factory.get_diff_var_dict()
    # Reuse expression objects so shared formulas retain their graph structure.
    expr_000: Expr = BinOp(constants[5632], '*', variables[4793])
    expr_001: Expr = BinOp(constants[5633], '+', expr_000)
    expr_002: Expr = BinOp(constants[5629], '*', variables[5591])
    expr_003: Expr = BinOp(expr_001, '+', expr_002)
    expr_004: Expr = BinOp(variables[5625], '-', expr_003)
    block: Block = Block(name='Summation Point(1)', uid=5534,
        algebraic_vars=list((variables[5625],)),
        in_vars=list((variables[4793], variables[5591])),
        out_vars=list((variables[5625],)),
        algebraic_eqs=list((expr_004,)))
    return block


def _build_block_summation_point_2_115(factory: VarFactory, blocks: dict[int, Block]) -> Block:
    """Construct Summation Point(2).

    :param factory: Circuit-wide symbolic namespace.
    :param blocks: Already constructed children indexed by stable identity.
    :return: Complete block with its original equations and initialization.
    """
    variables: dict[int, Var] = factory.get_vars_dict()
    constants: dict[int, Const] = factory.get_const_dict()
    derivatives: dict[int, Var] = factory.get_diff_var_dict()
    # Reuse expression objects so shared formulas retain their graph structure.
    expr_000: Expr = BinOp(constants[5623], '*', variables[5587])
    expr_001: Expr = BinOp(constants[5624], '+', expr_000)
    expr_002: Expr = BinOp(constants[5620], '*', variables[4480])
    expr_003: Expr = BinOp(expr_001, '+', expr_002)
    expr_004: Expr = BinOp(variables[4432], '-', expr_003)
    block: Block = Block(name='Summation Point(2)', uid=5533,
        algebraic_vars=list((variables[4432],)),
        in_vars=list((variables[5587], variables[4480])),
        out_vars=list((variables[4432],)),
        algebraic_eqs=list((expr_004,)))
    return block


def _build_block_summation_point_3_116(factory: VarFactory, blocks: dict[int, Block]) -> Block:
    """Construct Summation Point(3).

    :param factory: Circuit-wide symbolic namespace.
    :param blocks: Already constructed children indexed by stable identity.
    :return: Complete block with its original equations and initialization.
    """
    variables: dict[int, Var] = factory.get_vars_dict()
    constants: dict[int, Const] = factory.get_const_dict()
    derivatives: dict[int, Var] = factory.get_diff_var_dict()
    # Reuse expression objects so shared formulas retain their graph structure.
    expr_000: Expr = BinOp(constants[5615], '*', variables[5582])
    expr_001: Expr = BinOp(constants[5616], '+', expr_000)
    expr_002: Expr = BinOp(constants[5612], '*', variables[4479])
    expr_003: Expr = BinOp(expr_001, '+', expr_002)
    expr_004: Expr = BinOp(variables[4431], '-', expr_003)
    block: Block = Block(name='Summation Point(3)', uid=5532,
        algebraic_vars=list((variables[4431],)),
        in_vars=list((variables[5582], variables[4479])),
        out_vars=list((variables[4431],)),
        algebraic_eqs=list((expr_004,)))
    return block


def _build_block_dqg_dqs_sub_117(factory: VarFactory, blocks: dict[int, Block]) -> Block:
    """Construct dqg-dqs_sub.

    :param factory: Circuit-wide symbolic namespace.
    :param blocks: Already constructed children indexed by stable identity.
    :return: Complete block with its original equations and initialization.
    """
    variables: dict[int, Var] = factory.get_vars_dict()
    constants: dict[int, Const] = factory.get_const_dict()
    derivatives: dict[int, Var] = factory.get_diff_var_dict()
    # Reuse expression objects so shared formulas retain their graph structure.
    expr_000: Expr = BinOp(constants[5601], '*', variables[5593])
    expr_001: Expr = Func(expr_000, 'cos')
    expr_002: Expr = BinOp(variables[5528], '*', expr_001)
    expr_003: Expr = Func(expr_000, 'sin')
    expr_004: Expr = BinOp(variables[5527], '*', expr_003)
    expr_005: Expr = BinOp(expr_002, '-', expr_004)
    expr_006: Expr = BinOp(variables[5592], '-', expr_005)
    expr_007: Expr = BinOp(constants[5601], '*', variables[5593])
    expr_008: Expr = Func(expr_007, 'sin')
    expr_009: Expr = BinOp(variables[5528], '*', expr_008)
    expr_010: Expr = Func(expr_007, 'cos')
    expr_011: Expr = BinOp(variables[5527], '*', expr_010)
    expr_012: Expr = BinOp(expr_009, '+', expr_011)
    expr_013: Expr = BinOp(variables[5591], '-', expr_012)
    block: Block = Block(name='dqg-dqs_sub', uid=5531,
        algebraic_vars=list((variables[5592], variables[5591])),
        in_vars=list((variables[5528], variables[5527], variables[5593])),
        out_vars=list((variables[5592], variables[5591])),
        algebraic_eqs=list((expr_006, expr_013)))
    return block


def _build_block_lastvalue_118(factory: VarFactory, blocks: dict[int, Block]) -> Block:
    """Construct lastvalue.

    :param factory: Circuit-wide symbolic namespace.
    :param blocks: Already constructed children indexed by stable identity.
    :return: Complete block with its original equations and initialization.
    """
    variables: dict[int, Var] = factory.get_vars_dict()
    constants: dict[int, Const] = factory.get_const_dict()
    derivatives: dict[int, Var] = factory.get_diff_var_dict()
    # Reuse expression objects so shared formulas retain their graph structure.
    expr_000: Expr = BinOp(variables[5587], '-', variables[5589])
    block: Block = Block(name='lastvalue', uid=5530,
        algebraic_vars=list((variables[5587],)),
        in_vars=list((variables[5588],)),
        out_vars=list((variables[5587],)),
        algebraic_eqs=list((expr_000,)),
        mode_dict=dict(((variables[5589], constants[5585]),)),
        procedural_logic=procedural_logic_from_dict(list((dict((('logic_type', 'sampled_value'), ('name', 'lastvalue__proc_lastvalue_0'), ('output_var_name', 'lastvalue__proc_lastvalue_0'), ('output_var_uid', 5589), ('source_expr', dict((('kind', 'Expr'), ('expr', dict((('type', 'Var'), ('name', 'yo'), ('uid', 5588), ('non_mutable_uid', 5588), ('reference', None), ('network_conn', False), ('shared_reference', None), ('base_var', 'None'))))))))),)), var_factory=factory))
    return block


def _build_block_lastvalue_119(factory: VarFactory, blocks: dict[int, Block]) -> Block:
    """Construct lastvalue.

    :param factory: Circuit-wide symbolic namespace.
    :param blocks: Already constructed children indexed by stable identity.
    :return: Complete block with its original equations and initialization.
    """
    variables: dict[int, Var] = factory.get_vars_dict()
    constants: dict[int, Const] = factory.get_const_dict()
    derivatives: dict[int, Var] = factory.get_diff_var_dict()
    # Reuse expression objects so shared formulas retain their graph structure.
    expr_000: Expr = BinOp(variables[5582], '-', variables[5584])
    block: Block = Block(name='lastvalue', uid=5529,
        algebraic_vars=list((variables[5582],)),
        in_vars=list((variables[5583],)),
        out_vars=list((variables[5582],)),
        algebraic_eqs=list((expr_000,)),
        mode_dict=dict(((variables[5584], constants[5585]),)),
        procedural_logic=procedural_logic_from_dict(list((dict((('logic_type', 'sampled_value'), ('name', 'lastvalue__proc_lastvalue_0'), ('output_var_name', 'lastvalue__proc_lastvalue_0'), ('output_var_uid', 5584), ('source_expr', dict((('kind', 'Expr'), ('expr', dict((('type', 'Var'), ('name', 'yo'), ('uid', 5583), ('non_mutable_uid', 5583), ('reference', None), ('network_conn', False), ('shared_reference', None), ('base_var', 'None'))))))))),)), var_factory=factory))
    return block


def _build_block_gsc_inner_loop_and_internal_voltage_120(factory: VarFactory, blocks: dict[int, Block]) -> Block:
    """Construct GSC Inner-loop and Internal Voltage.

    :param factory: Circuit-wide symbolic namespace.
    :param blocks: Already constructed children indexed by stable identity.
    :return: Complete block with its original equations and initialization.
    """
    variables: dict[int, Var] = factory.get_vars_dict()
    constants: dict[int, Const] = factory.get_const_dict()
    derivatives: dict[int, Var] = factory.get_diff_var_dict()
    # Reuse expression objects so shared formulas retain their graph structure.
    block: Block = Block(name='GSC Inner-loop and Internal Voltage', uid=4194,
        in_vars=list((variables[4480], variables[4479], variables[5528], variables[5527], variables[4794], variables[4793], variables[5526])),
        out_vars=list((variables[4432], variables[4431], variables[5395])),
        init_eqs=dict(((variables[5581], constants[5580]), (variables[5579], constants[5578]), (variables[5577], constants[5576]), (variables[5575], constants[5574]), (variables[4432], constants[5573]), (variables[4431], constants[5572]))),
        event_dict=dict(((variables[5571], constants[5570]), (variables[5569], constants[5568]), (variables[5567], constants[5566]), (variables[5565], constants[5564]), (variables[5563], constants[5562]), (variables[5561], constants[5560]), (variables[5559], constants[5558]), (variables[5557], constants[5556]), (variables[5555], constants[5554]), (variables[5553], constants[5552]))),
        children=list((blocks[5551], blocks[5550], blocks[5549], blocks[5548], blocks[5547], blocks[5546], blocks[5545], blocks[5544], blocks[5543], blocks[5542], blocks[5541], blocks[5540], blocks[5539], blocks[5538], blocks[5537], blocks[5536], blocks[5535], blocks[5534], blocks[5533], blocks[5532], blocks[5531], blocks[5530], blocks[5529])))
    return block


def _build_block_1_k_121(factory: VarFactory, blocks: dict[int, Block]) -> Block:
    """Construct 1/K.

    :param factory: Circuit-wide symbolic namespace.
    :param blocks: Already constructed children indexed by stable identity.
    :return: Complete block with its original equations and initialization.
    """
    variables: dict[int, Var] = factory.get_vars_dict()
    constants: dict[int, Const] = factory.get_const_dict()
    derivatives: dict[int, Var] = factory.get_diff_var_dict()
    # Reuse expression objects so shared formulas retain their graph structure.
    expr_000: Expr = BinOp(variables[5499], '*', constants[5490])
    expr_001: Expr = BinOp(constants[5488], '-', variables[5499])
    expr_002: Expr = BinOp(variables[5507], '*', constants[5486])
    expr_003: Expr = BinOp(constants[5484], '-', variables[5507])
    expr_004: Expr = BinOp(expr_003, '*', variables[5491])
    expr_005: Expr = BinOp(expr_002, '+', expr_004)
    expr_006: Expr = Func(expr_005, 'heaviside')
    expr_007: Expr = UnOp('-', expr_005)
    expr_008: Expr = Func(expr_007, 'heaviside')
    expr_009: Expr = BinOp(expr_006, '+', expr_008)
    expr_010: Expr = BinOp(expr_009, '*', expr_005)
    expr_011: Expr = BinOp(constants[5475], '-', expr_009)
    expr_012: Expr = BinOp(expr_011, '*', constants[5473])
    expr_013: Expr = BinOp(expr_010, '+', expr_012)
    expr_014: Expr = BinOp(variables[5443], '/', expr_013)
    expr_015: Expr = BinOp(expr_001, '*', expr_014)
    expr_016: Expr = BinOp(expr_000, '+', expr_015)
    expr_017: Expr = BinOp(variables[5440], '-', expr_016)
    block: Block = Block(name='1/K', uid=5402,
        algebraic_vars=list((variables[5440],)),
        in_vars=list((variables[5443],)),
        out_vars=list((variables[5440],)),
        algebraic_eqs=list((expr_017,)),
        event_dict=dict(((variables[5491], variables[5405]),)),
        mode_dict=dict(((variables[5507], constants[5466]), (variables[5499], constants[5465]))),
        procedural_logic=procedural_logic_from_dict(list((dict((('logic_type', 'fixed_sample'), ('name', 'Multiply 1/K__proc_selfix_const_0'), ('output_var_name', 'Multiply 1/K__proc_selfix_const_0'), ('output_var_uid', 5507), ('condition_expr', dict((('kind', 'Expr'), ('expr', dict((('type', 'BinOp'), ('op', '*'), ('left', dict((('type', 'Func'), ('op', 'heaviside'), ('arg', dict((('type', 'BinOp'), ('op', '+'), ('left', dict((('type', 'BinOp'), ('op', '-'), ('left', dict((('type', 'Var'), ('name', 'Multiply 1/K__K'), ('uid', 5491), ('non_mutable_uid', 5491), ('reference', None), ('network_conn', False), ('shared_reference', None), ('base_var', 'None')))), ('right', dict((('type', 'Const'), ('value', 0.0), ('uid', 5460)))), ('uid', 5506)))), ('right', dict((('type', 'Const'), ('value', 1e-06), ('uid', 5458)))), ('uid', 5505)))), ('uid', 5504)))), ('right', dict((('type', 'Func'), ('op', 'heaviside'), ('arg', dict((('type', 'BinOp'), ('op', '+'), ('left', dict((('type', 'BinOp'), ('op', '-'), ('left', dict((('type', 'Const'), ('value', 0.0), ('uid', 5460)))), ('right', dict((('type', 'Var'), ('name', 'Multiply 1/K__K'), ('uid', 5491), ('non_mutable_uid', 5491), ('reference', None), ('network_conn', False), ('shared_reference', None), ('base_var', 'None')))), ('uid', 5503)))), ('right', dict((('type', 'Const'), ('value', 1e-06), ('uid', 5458)))), ('uid', 5502)))), ('uid', 5501)))), ('uid', 5500))))))))), dict((('logic_type', 'fixed_sample'), ('name', 'Multiply 1/K__proc_selfix_1'), ('output_var_name', 'Multiply 1/K__proc_selfix_1'), ('output_var_uid', 5499), ('condition_expr', dict((('kind', 'Expr'), ('expr', dict((('type', 'BinOp'), ('op', '*'), ('left', dict((('type', 'Func'), ('op', 'heaviside'), ('arg', dict((('type', 'BinOp'), ('op', '+'), ('left', dict((('type', 'BinOp'), ('op', '-'), ('left', dict((('type', 'Var'), ('name', 'Multiply 1/K__K'), ('uid', 5491), ('non_mutable_uid', 5491), ('reference', None), ('network_conn', False), ('shared_reference', None), ('base_var', 'None')))), ('right', dict((('type', 'Const'), ('value', 0.0), ('uid', 5450)))), ('uid', 5498)))), ('right', dict((('type', 'Const'), ('value', 1e-06), ('uid', 5448)))), ('uid', 5497)))), ('uid', 5496)))), ('right', dict((('type', 'Func'), ('op', 'heaviside'), ('arg', dict((('type', 'BinOp'), ('op', '+'), ('left', dict((('type', 'BinOp'), ('op', '-'), ('left', dict((('type', 'Const'), ('value', 0.0), ('uid', 5450)))), ('right', dict((('type', 'Var'), ('name', 'Multiply 1/K__K'), ('uid', 5491), ('non_mutable_uid', 5491), ('reference', None), ('network_conn', False), ('shared_reference', None), ('base_var', 'None')))), ('uid', 5495)))), ('right', dict((('type', 'Const'), ('value', 1e-06), ('uid', 5448)))), ('uid', 5494)))), ('uid', 5493)))), ('uid', 5492))))))))))), var_factory=factory))
    return block


def _build_block_1_k_122(factory: VarFactory, blocks: dict[int, Block]) -> Block:
    """Construct 1/K.

    :param factory: Circuit-wide symbolic namespace.
    :param blocks: Already constructed children indexed by stable identity.
    :return: Complete block with its original equations and initialization.
    """
    variables: dict[int, Var] = factory.get_vars_dict()
    constants: dict[int, Const] = factory.get_const_dict()
    derivatives: dict[int, Var] = factory.get_diff_var_dict()
    # Reuse expression objects so shared formulas retain their graph structure.
    expr_000: Expr = BinOp(variables[5454], '*', constants[5490])
    expr_001: Expr = BinOp(constants[5488], '-', variables[5454])
    expr_002: Expr = BinOp(variables[5464], '*', constants[5486])
    expr_003: Expr = BinOp(constants[5484], '-', variables[5464])
    expr_004: Expr = BinOp(expr_003, '*', variables[5444])
    expr_005: Expr = BinOp(expr_002, '+', expr_004)
    expr_006: Expr = Func(expr_005, 'heaviside')
    expr_007: Expr = UnOp('-', expr_005)
    expr_008: Expr = Func(expr_007, 'heaviside')
    expr_009: Expr = BinOp(expr_006, '+', expr_008)
    expr_010: Expr = BinOp(expr_009, '*', expr_005)
    expr_011: Expr = BinOp(constants[5475], '-', expr_009)
    expr_012: Expr = BinOp(expr_011, '*', constants[5473])
    expr_013: Expr = BinOp(expr_010, '+', expr_012)
    expr_014: Expr = BinOp(variables[5436], '/', expr_013)
    expr_015: Expr = BinOp(expr_001, '*', expr_014)
    expr_016: Expr = BinOp(expr_000, '+', expr_015)
    expr_017: Expr = BinOp(variables[5443], '-', expr_016)
    block: Block = Block(name='1/K', uid=5401,
        algebraic_vars=list((variables[5443],)),
        in_vars=list((variables[5436],)),
        out_vars=list((variables[5443],)),
        algebraic_eqs=list((expr_017,)),
        event_dict=dict(((variables[5444], variables[5407]),)),
        mode_dict=dict(((variables[5464], constants[5466]), (variables[5454], constants[5465]))),
        procedural_logic=procedural_logic_from_dict(list((dict((('logic_type', 'fixed_sample'), ('name', 'Multiply 1/K__proc_selfix_const_0'), ('output_var_name', 'Multiply 1/K__proc_selfix_const_0'), ('output_var_uid', 5464), ('condition_expr', dict((('kind', 'Expr'), ('expr', dict((('type', 'BinOp'), ('op', '*'), ('left', dict((('type', 'Func'), ('op', 'heaviside'), ('arg', dict((('type', 'BinOp'), ('op', '+'), ('left', dict((('type', 'BinOp'), ('op', '-'), ('left', dict((('type', 'Var'), ('name', 'Multiply 1/K__K'), ('uid', 5444), ('non_mutable_uid', 5444), ('reference', None), ('network_conn', False), ('shared_reference', None), ('base_var', 'None')))), ('right', dict((('type', 'Const'), ('value', 0.0), ('uid', 5460)))), ('uid', 5463)))), ('right', dict((('type', 'Const'), ('value', 1e-06), ('uid', 5458)))), ('uid', 5462)))), ('uid', 5461)))), ('right', dict((('type', 'Func'), ('op', 'heaviside'), ('arg', dict((('type', 'BinOp'), ('op', '+'), ('left', dict((('type', 'BinOp'), ('op', '-'), ('left', dict((('type', 'Const'), ('value', 0.0), ('uid', 5460)))), ('right', dict((('type', 'Var'), ('name', 'Multiply 1/K__K'), ('uid', 5444), ('non_mutable_uid', 5444), ('reference', None), ('network_conn', False), ('shared_reference', None), ('base_var', 'None')))), ('uid', 5459)))), ('right', dict((('type', 'Const'), ('value', 1e-06), ('uid', 5458)))), ('uid', 5457)))), ('uid', 5456)))), ('uid', 5455))))))))), dict((('logic_type', 'fixed_sample'), ('name', 'Multiply 1/K__proc_selfix_1'), ('output_var_name', 'Multiply 1/K__proc_selfix_1'), ('output_var_uid', 5454), ('condition_expr', dict((('kind', 'Expr'), ('expr', dict((('type', 'BinOp'), ('op', '*'), ('left', dict((('type', 'Func'), ('op', 'heaviside'), ('arg', dict((('type', 'BinOp'), ('op', '+'), ('left', dict((('type', 'BinOp'), ('op', '-'), ('left', dict((('type', 'Var'), ('name', 'Multiply 1/K__K'), ('uid', 5444), ('non_mutable_uid', 5444), ('reference', None), ('network_conn', False), ('shared_reference', None), ('base_var', 'None')))), ('right', dict((('type', 'Const'), ('value', 0.0), ('uid', 5450)))), ('uid', 5453)))), ('right', dict((('type', 'Const'), ('value', 1e-06), ('uid', 5448)))), ('uid', 5452)))), ('uid', 5451)))), ('right', dict((('type', 'Func'), ('op', 'heaviside'), ('arg', dict((('type', 'BinOp'), ('op', '+'), ('left', dict((('type', 'BinOp'), ('op', '-'), ('left', dict((('type', 'Const'), ('value', 0.0), ('uid', 5450)))), ('right', dict((('type', 'Var'), ('name', 'Multiply 1/K__K'), ('uid', 5444), ('non_mutable_uid', 5444), ('reference', None), ('network_conn', False), ('shared_reference', None), ('base_var', 'None')))), ('uid', 5449)))), ('right', dict((('type', 'Const'), ('value', 1e-06), ('uid', 5448)))), ('uid', 5447)))), ('uid', 5446)))), ('uid', 5445))))))))))), var_factory=factory))
    return block


def _build_block_1_s_123(factory: VarFactory, blocks: dict[int, Block]) -> Block:
    """Construct 1/s.

    :param factory: Circuit-wide symbolic namespace.
    :param blocks: Already constructed children indexed by stable identity.
    :return: Complete block with its original equations and initialization.
    """
    variables: dict[int, Var] = factory.get_vars_dict()
    constants: dict[int, Const] = factory.get_const_dict()
    derivatives: dict[int, Var] = factory.get_diff_var_dict()
    # Reuse expression objects so shared formulas retain their graph structure.
    expr_000: Expr = BinOp(variables[5425], '-', variables[5414])
    block: Block = Block(name='1/s', uid=5400,
        state_vars=list((variables[5414],)),
        algebraic_vars=list((variables[5425],)),
        diff_vars=list((derivatives[5441],)),
        in_vars=list((variables[5440],)),
        out_vars=list((variables[5425],)),
        state_eqs=list((variables[5440],)),
        algebraic_eqs=list((expr_000,)))
    return block


def _build_block_divisor_124(factory: VarFactory, blocks: dict[int, Block]) -> Block:
    """Construct Divisor.

    :param factory: Circuit-wide symbolic namespace.
    :param blocks: Already constructed children indexed by stable identity.
    :return: Complete block with its original equations and initialization.
    """
    variables: dict[int, Var] = factory.get_vars_dict()
    constants: dict[int, Const] = factory.get_const_dict()
    derivatives: dict[int, Var] = factory.get_diff_var_dict()
    # Reuse expression objects so shared formulas retain their graph structure.
    expr_000: Expr = BinOp(variables[5415], '/', variables[4688])
    expr_001: Expr = BinOp(variables[5436], '-', expr_000)
    expr_002: Expr = BinOp(variables[5415], '/', variables[4688])
    block: Block = Block(name='Divisor', uid=5399,
        algebraic_vars=list((variables[5436],)),
        in_vars=list((variables[5415], variables[4688])),
        out_vars=list((variables[5436],)),
        algebraic_eqs=list((expr_001,)),
        post_init_seed_eqs=dict(((variables[5436], expr_002),)))
    return block


def _build_block_limit_125(factory: VarFactory, blocks: dict[int, Block]) -> Block:
    """Construct Limit.

    :param factory: Circuit-wide symbolic namespace.
    :param blocks: Already constructed children indexed by stable identity.
    :return: Complete block with its original equations and initialization.
    """
    variables: dict[int, Var] = factory.get_vars_dict()
    constants: dict[int, Const] = factory.get_const_dict()
    derivatives: dict[int, Var] = factory.get_diff_var_dict()
    # Reuse expression objects so shared formulas retain their graph structure.
    expr_000: Expr = BinOp(variables[5425], '-', variables[5424])
    expr_001: Expr = Func(expr_000, 'heaviside')
    expr_002: Expr = BinOp(variables[5425], '*', expr_001)
    expr_003: Expr = BinOp(variables[5425], '-', variables[5424])
    expr_004: Expr = Func(expr_003, 'heaviside')
    expr_005: Expr = BinOp(constants[5432], '-', expr_004)
    expr_006: Expr = BinOp(variables[5424], '*', expr_005)
    expr_007: Expr = BinOp(expr_002, '+', expr_006)
    expr_008: Expr = BinOp(variables[4688], '-', expr_007)
    block: Block = Block(name='Limit', uid=5398,
        algebraic_vars=list((variables[4688],)),
        in_vars=list((variables[5425], variables[5424])),
        out_vars=list((variables[4688],)),
        algebraic_eqs=list((expr_008,)),
        event_dict=dict(((variables[5424], variables[5394]),)))
    return block


def _build_block_summation_point_126(factory: VarFactory, blocks: dict[int, Block]) -> Block:
    """Construct Summation Point.

    :param factory: Circuit-wide symbolic namespace.
    :param blocks: Already constructed children indexed by stable identity.
    :return: Complete block with its original equations and initialization.
    """
    variables: dict[int, Var] = factory.get_vars_dict()
    constants: dict[int, Const] = factory.get_const_dict()
    derivatives: dict[int, Var] = factory.get_diff_var_dict()
    # Reuse expression objects so shared formulas retain their graph structure.
    expr_000: Expr = BinOp(constants[5422], '*', variables[5396])
    expr_001: Expr = BinOp(constants[5423], '+', expr_000)
    expr_002: Expr = BinOp(constants[5419], '*', variables[5395])
    expr_003: Expr = BinOp(expr_001, '+', expr_002)
    expr_004: Expr = BinOp(variables[5415], '-', expr_003)
    block: Block = Block(name='Summation Point', uid=5397,
        algebraic_vars=list((variables[5415],)),
        in_vars=list((variables[5396], variables[5395])),
        out_vars=list((variables[5415],)),
        algebraic_eqs=list((expr_004,)))
    return block


def _build_block_vdc_calc_127(factory: VarFactory, blocks: dict[int, Block]) -> Block:
    """Construct Vdc_Calc.

    :param factory: Circuit-wide symbolic namespace.
    :param blocks: Already constructed children indexed by stable identity.
    :return: Complete block with its original equations and initialization.
    """
    variables: dict[int, Var] = factory.get_vars_dict()
    constants: dict[int, Const] = factory.get_const_dict()
    derivatives: dict[int, Var] = factory.get_diff_var_dict()
    # Reuse expression objects so shared formulas retain their graph structure.
    expr_000: Expr = UnOp('-', constants[5411])
    expr_001: Expr = UnOp('-', constants[5409])
    block: Block = Block(name='Vdc_Calc', uid=4198,
        in_vars=list((variables[5396], variables[5395], variables[5394])),
        out_vars=list((variables[4688],)),
        init_eqs=dict(((variables[5414], constants[5413]), (variables[4688], constants[5412]), (variables[5396], expr_000), (variables[5395], expr_001))),
        event_dict=dict(((variables[5407], constants[5406]), (variables[5405], constants[5404]), (variables[5394], constants[5403]))),
        children=list((blocks[5402], blocks[5401], blocks[5400], blocks[5399], blocks[5398], blocks[5397])))
    return block


def _build_block_1_128(factory: VarFactory, blocks: dict[int, Block]) -> Block:
    """Construct 1.

    :param factory: Circuit-wide symbolic namespace.
    :param blocks: Already constructed children indexed by stable identity.
    :return: Complete block with its original equations and initialization.
    """
    variables: dict[int, Var] = factory.get_vars_dict()
    constants: dict[int, Const] = factory.get_const_dict()
    derivatives: dict[int, Var] = factory.get_diff_var_dict()
    # Reuse expression objects so shared formulas retain their graph structure.
    expr_000: Expr = BinOp(variables[5350], '-', constants[5393])
    block: Block = Block(name='1', uid=5335,
        algebraic_vars=list((variables[5350],)),
        out_vars=list((variables[5350],)),
        algebraic_eqs=list((expr_000,)))
    return block


def _build_block_c_129(factory: VarFactory, blocks: dict[int, Block]) -> Block:
    """Construct C.

    :param factory: Circuit-wide symbolic namespace.
    :param blocks: Already constructed children indexed by stable identity.
    :return: Complete block with its original equations and initialization.
    """
    variables: dict[int, Var] = factory.get_vars_dict()
    constants: dict[int, Const] = factory.get_const_dict()
    derivatives: dict[int, Var] = factory.get_diff_var_dict()
    # Reuse expression objects so shared formulas retain their graph structure.
    expr_000: Expr = BinOp(variables[5349], '-', variables[5390])
    block: Block = Block(name='C', uid=5334,
        algebraic_vars=list((variables[5349],)),
        out_vars=list((variables[5349],)),
        algebraic_eqs=list((expr_000,)),
        event_dict=dict(((variables[5390], variables[5341]),)))
    return block


def _build_block_c_130(factory: VarFactory, blocks: dict[int, Block]) -> Block:
    """Construct C.

    :param factory: Circuit-wide symbolic namespace.
    :param blocks: Already constructed children indexed by stable identity.
    :return: Complete block with its original equations and initialization.
    """
    variables: dict[int, Var] = factory.get_vars_dict()
    constants: dict[int, Const] = factory.get_const_dict()
    derivatives: dict[int, Var] = factory.get_diff_var_dict()
    # Reuse expression objects so shared formulas retain their graph structure.
    expr_000: Expr = BinOp(variables[5384], '-', variables[5388])
    block: Block = Block(name='C', uid=5333,
        algebraic_vars=list((variables[5384],)),
        out_vars=list((variables[5384],)),
        algebraic_eqs=list((expr_000,)),
        event_dict=dict(((variables[5388], variables[5343]),)))
    return block


def _build_block_divisor_131(factory: VarFactory, blocks: dict[int, Block]) -> Block:
    """Construct Divisor.

    :param factory: Circuit-wide symbolic namespace.
    :param blocks: Already constructed children indexed by stable identity.
    :return: Complete block with its original equations and initialization.
    """
    variables: dict[int, Var] = factory.get_vars_dict()
    constants: dict[int, Const] = factory.get_const_dict()
    derivatives: dict[int, Var] = factory.get_diff_var_dict()
    # Reuse expression objects so shared formulas retain their graph structure.
    expr_000: Expr = BinOp(variables[5384], '/', variables[5345])
    expr_001: Expr = BinOp(variables[5365], '-', expr_000)
    expr_002: Expr = BinOp(variables[5384], '/', variables[5345])
    block: Block = Block(name='Divisor', uid=5332,
        algebraic_vars=list((variables[5365],)),
        in_vars=list((variables[5384], variables[5345])),
        out_vars=list((variables[5365],)),
        algebraic_eqs=list((expr_001,)),
        post_init_seed_eqs=dict(((variables[5365], expr_002),)))
    return block


def _build_block_divisor_1_132(factory: VarFactory, blocks: dict[int, Block]) -> Block:
    """Construct Divisor(1).

    :param factory: Circuit-wide symbolic namespace.
    :param blocks: Already constructed children indexed by stable identity.
    :return: Complete block with its original equations and initialization.
    """
    variables: dict[int, Var] = factory.get_vars_dict()
    constants: dict[int, Const] = factory.get_const_dict()
    derivatives: dict[int, Var] = factory.get_diff_var_dict()
    # Reuse expression objects so shared formulas retain their graph structure.
    expr_000: Expr = BinOp(variables[5364], '/', variables[5348])
    expr_001: Expr = BinOp(variables[4963], '-', expr_000)
    expr_002: Expr = BinOp(variables[5364], '/', variables[5348])
    block: Block = Block(name='Divisor(1)', uid=5331,
        algebraic_vars=list((variables[4963],)),
        in_vars=list((variables[5364], variables[5348])),
        out_vars=list((variables[4963],)),
        algebraic_eqs=list((expr_001,)),
        post_init_seed_eqs=dict(((variables[4963], expr_002),)))
    return block


def _build_block_k1_k2_133(factory: VarFactory, blocks: dict[int, Block]) -> Block:
    """Construct K1/K2.

    :param factory: Circuit-wide symbolic namespace.
    :param blocks: Already constructed children indexed by stable identity.
    :return: Complete block with its original equations and initialization.
    """
    variables: dict[int, Var] = factory.get_vars_dict()
    constants: dict[int, Const] = factory.get_const_dict()
    derivatives: dict[int, Var] = factory.get_diff_var_dict()
    # Reuse expression objects so shared formulas retain their graph structure.
    expr_000: Expr = Func(variables[5366], 'heaviside')
    expr_001: Expr = UnOp('-', variables[5366])
    expr_002: Expr = Func(expr_001, 'heaviside')
    expr_003: Expr = BinOp(expr_000, '+', expr_002)
    expr_004: Expr = BinOp(expr_003, '*', variables[5366])
    expr_005: Expr = BinOp(constants[5375], '-', expr_003)
    expr_006: Expr = BinOp(expr_005, '*', constants[5373])
    expr_007: Expr = BinOp(expr_004, '+', expr_006)
    expr_008: Expr = BinOp(variables[5367], '/', expr_007)
    expr_009: Expr = BinOp(expr_008, '*', variables[5365])
    expr_010: Expr = BinOp(variables[5364], '-', expr_009)
    block: Block = Block(name='K1/K2', uid=5330,
        algebraic_vars=list((variables[5364],)),
        in_vars=list((variables[5365],)),
        out_vars=list((variables[5364],)),
        algebraic_eqs=list((expr_010,)),
        event_dict=dict(((variables[5367], variables[5339]), (variables[5366], variables[5337]))))
    return block


def _build_block_mag_134(factory: VarFactory, blocks: dict[int, Block]) -> Block:
    """Construct MAG.

    :param factory: Circuit-wide symbolic namespace.
    :param blocks: Already constructed children indexed by stable identity.
    :return: Complete block with its original equations and initialization.
    """
    variables: dict[int, Var] = factory.get_vars_dict()
    constants: dict[int, Const] = factory.get_const_dict()
    derivatives: dict[int, Var] = factory.get_diff_var_dict()
    # Reuse expression objects so shared formulas retain their graph structure.
    expr_000: Expr = BinOp(variables[4480], '*', variables[4480])
    expr_001: Expr = BinOp(variables[4479], '*', variables[4479])
    expr_002: Expr = BinOp(expr_000, '+', expr_001)
    expr_003: Expr = Func(expr_002, 'sqrt')
    expr_004: Expr = BinOp(variables[5345], '-', expr_003)
    block: Block = Block(name='MAG', uid=5329,
        algebraic_vars=list((variables[5345],)),
        in_vars=list((variables[4480], variables[4479])),
        out_vars=list((variables[5345],)),
        algebraic_eqs=list((expr_004,)))
    return block


def _build_block_summation_point_135(factory: VarFactory, blocks: dict[int, Block]) -> Block:
    """Construct Summation Point.

    :param factory: Circuit-wide symbolic namespace.
    :param blocks: Already constructed children indexed by stable identity.
    :return: Complete block with its original equations and initialization.
    """
    variables: dict[int, Var] = factory.get_vars_dict()
    constants: dict[int, Const] = factory.get_const_dict()
    derivatives: dict[int, Var] = factory.get_diff_var_dict()
    # Reuse expression objects so shared formulas retain their graph structure.
    expr_000: Expr = BinOp(constants[5357], '*', variables[5350])
    expr_001: Expr = BinOp(constants[5358], '+', expr_000)
    expr_002: Expr = BinOp(constants[5354], '*', variables[5349])
    expr_003: Expr = BinOp(expr_001, '+', expr_002)
    expr_004: Expr = BinOp(variables[5348], '-', expr_003)
    block: Block = Block(name='Summation Point', uid=5328,
        algebraic_vars=list((variables[5348],)),
        in_vars=list((variables[5350], variables[5349])),
        out_vars=list((variables[5348],)),
        algebraic_eqs=list((expr_004,)))
    return block


def _build_block_p_to_ird_ref_136(factory: VarFactory, blocks: dict[int, Block]) -> Block:
    """Construct P to Ird_ref.

    :param factory: Circuit-wide symbolic namespace.
    :param blocks: Already constructed children indexed by stable identity.
    :return: Complete block with its original equations and initialization.
    """
    variables: dict[int, Var] = factory.get_vars_dict()
    constants: dict[int, Const] = factory.get_const_dict()
    derivatives: dict[int, Var] = factory.get_diff_var_dict()
    # Reuse expression objects so shared formulas retain their graph structure.
    block: Block = Block(name='P to Ird_ref', uid=4202,
        in_vars=list((variables[4480], variables[4479])),
        out_vars=list((variables[4963],)),
        init_eqs=dict(((variables[4480], constants[5347]), (variables[4479], constants[5346]), (variables[5345], constants[5344]))),
        event_dict=dict(((variables[5343], constants[5342]), (variables[5341], constants[5340]), (variables[5339], constants[5338]), (variables[5337], constants[5336]))),
        children=list((blocks[5335], blocks[5334], blocks[5333], blocks[5332], blocks[5331], blocks[5330], blocks[5329], blocks[5328])))
    return block


def _build_block_1_k_137(factory: VarFactory, blocks: dict[int, Block]) -> Block:
    """Construct 1/K.

    :param factory: Circuit-wide symbolic namespace.
    :param blocks: Already constructed children indexed by stable identity.
    :return: Complete block with its original equations and initialization.
    """
    variables: dict[int, Var] = factory.get_vars_dict()
    constants: dict[int, Const] = factory.get_const_dict()
    derivatives: dict[int, Var] = factory.get_diff_var_dict()
    # Reuse expression objects so shared formulas retain their graph structure.
    expr_000: Expr = BinOp(variables[5291], '*', constants[5327])
    expr_001: Expr = BinOp(constants[5325], '-', variables[5291])
    expr_002: Expr = BinOp(variables[5301], '*', constants[5323])
    expr_003: Expr = BinOp(constants[5321], '-', variables[5301])
    expr_004: Expr = BinOp(expr_003, '*', variables[5281])
    expr_005: Expr = BinOp(expr_002, '+', expr_004)
    expr_006: Expr = Func(expr_005, 'heaviside')
    expr_007: Expr = UnOp('-', expr_005)
    expr_008: Expr = Func(expr_007, 'heaviside')
    expr_009: Expr = BinOp(expr_006, '+', expr_008)
    expr_010: Expr = BinOp(expr_009, '*', expr_005)
    expr_011: Expr = BinOp(constants[5312], '-', expr_009)
    expr_012: Expr = BinOp(expr_011, '*', constants[5310])
    expr_013: Expr = BinOp(expr_010, '+', expr_012)
    expr_014: Expr = BinOp(variables[5191], '/', expr_013)
    expr_015: Expr = BinOp(expr_001, '*', expr_014)
    expr_016: Expr = BinOp(expr_000, '+', expr_015)
    expr_017: Expr = BinOp(variables[5180], '-', expr_016)
    block: Block = Block(name='1/K', uid=5165,
        algebraic_vars=list((variables[5180],)),
        in_vars=list((variables[5191],)),
        out_vars=list((variables[5180],)),
        algebraic_eqs=list((expr_017,)),
        event_dict=dict(((variables[5281], variables[5173]),)),
        mode_dict=dict(((variables[5301], constants[5303]), (variables[5291], constants[5302]))),
        procedural_logic=procedural_logic_from_dict(list((dict((('logic_type', 'fixed_sample'), ('name', 'Multiply 1/K__proc_selfix_const_0'), ('output_var_name', 'Multiply 1/K__proc_selfix_const_0'), ('output_var_uid', 5301), ('condition_expr', dict((('kind', 'Expr'), ('expr', dict((('type', 'BinOp'), ('op', '*'), ('left', dict((('type', 'Func'), ('op', 'heaviside'), ('arg', dict((('type', 'BinOp'), ('op', '+'), ('left', dict((('type', 'BinOp'), ('op', '-'), ('left', dict((('type', 'Var'), ('name', 'Multiply 1/K__K'), ('uid', 5281), ('non_mutable_uid', 5281), ('reference', None), ('network_conn', False), ('shared_reference', None), ('base_var', 'None')))), ('right', dict((('type', 'Const'), ('value', 0.0), ('uid', 5297)))), ('uid', 5300)))), ('right', dict((('type', 'Const'), ('value', 1e-06), ('uid', 5295)))), ('uid', 5299)))), ('uid', 5298)))), ('right', dict((('type', 'Func'), ('op', 'heaviside'), ('arg', dict((('type', 'BinOp'), ('op', '+'), ('left', dict((('type', 'BinOp'), ('op', '-'), ('left', dict((('type', 'Const'), ('value', 0.0), ('uid', 5297)))), ('right', dict((('type', 'Var'), ('name', 'Multiply 1/K__K'), ('uid', 5281), ('non_mutable_uid', 5281), ('reference', None), ('network_conn', False), ('shared_reference', None), ('base_var', 'None')))), ('uid', 5296)))), ('right', dict((('type', 'Const'), ('value', 1e-06), ('uid', 5295)))), ('uid', 5294)))), ('uid', 5293)))), ('uid', 5292))))))))), dict((('logic_type', 'fixed_sample'), ('name', 'Multiply 1/K__proc_selfix_1'), ('output_var_name', 'Multiply 1/K__proc_selfix_1'), ('output_var_uid', 5291), ('condition_expr', dict((('kind', 'Expr'), ('expr', dict((('type', 'BinOp'), ('op', '*'), ('left', dict((('type', 'Func'), ('op', 'heaviside'), ('arg', dict((('type', 'BinOp'), ('op', '+'), ('left', dict((('type', 'BinOp'), ('op', '-'), ('left', dict((('type', 'Var'), ('name', 'Multiply 1/K__K'), ('uid', 5281), ('non_mutable_uid', 5281), ('reference', None), ('network_conn', False), ('shared_reference', None), ('base_var', 'None')))), ('right', dict((('type', 'Const'), ('value', 0.0), ('uid', 5287)))), ('uid', 5290)))), ('right', dict((('type', 'Const'), ('value', 1e-06), ('uid', 5285)))), ('uid', 5289)))), ('uid', 5288)))), ('right', dict((('type', 'Func'), ('op', 'heaviside'), ('arg', dict((('type', 'BinOp'), ('op', '+'), ('left', dict((('type', 'BinOp'), ('op', '-'), ('left', dict((('type', 'Const'), ('value', 0.0), ('uid', 5287)))), ('right', dict((('type', 'Var'), ('name', 'Multiply 1/K__K'), ('uid', 5281), ('non_mutable_uid', 5281), ('reference', None), ('network_conn', False), ('shared_reference', None), ('base_var', 'None')))), ('uid', 5286)))), ('right', dict((('type', 'Const'), ('value', 1e-06), ('uid', 5285)))), ('uid', 5284)))), ('uid', 5283)))), ('uid', 5282))))))))))), var_factory=factory))
    return block


def _build_block_c_138(factory: VarFactory, blocks: dict[int, Block]) -> Block:
    """Construct C.

    :param factory: Circuit-wide symbolic namespace.
    :param blocks: Already constructed children indexed by stable identity.
    :return: Complete block with its original equations and initialization.
    """
    variables: dict[int, Var] = factory.get_vars_dict()
    constants: dict[int, Const] = factory.get_const_dict()
    derivatives: dict[int, Var] = factory.get_diff_var_dict()
    # Reuse expression objects so shared formulas retain their graph structure.
    expr_000: Expr = BinOp(variables[5192], '-', variables[5279])
    block: Block = Block(name='C', uid=5164,
        algebraic_vars=list((variables[5192],)),
        out_vars=list((variables[5192],)),
        algebraic_eqs=list((expr_000,)),
        event_dict=dict(((variables[5279], variables[5179]),)))
    return block


def _build_block_frt_139(factory: VarFactory, blocks: dict[int, Block]) -> Block:
    """Construct FRT.

    :param factory: Circuit-wide symbolic namespace.
    :param blocks: Already constructed children indexed by stable identity.
    :return: Complete block with its original equations and initialization.
    """
    variables: dict[int, Var] = factory.get_vars_dict()
    constants: dict[int, Const] = factory.get_const_dict()
    derivatives: dict[int, Var] = factory.get_diff_var_dict()
    # Reuse expression objects so shared formulas retain their graph structure.
    expr_000: Expr = BinOp(variables[5191], '-', constants[5277])
    expr_001: Expr = Func(expr_000, 'abs')
    expr_002: Expr = BinOp(variables[5258], '*', expr_001)
    expr_003: Expr = BinOp(constants[5273], '-', variables[5258])
    expr_004: Expr = BinOp(expr_003, '*', constants[5271])
    expr_005: Expr = BinOp(expr_002, '+', expr_004)
    expr_006: Expr = BinOp(variables[5238], '-', expr_005)
    expr_007: Expr = BinOp(variables[4961], '-', constants[5267])
    expr_008: Expr = BinOp(variables[5246], '-', expr_007)
    expr_009: Expr = BinOp(variables[4961], '-', variables[5243])
    block: Block = Block(name='FRT', uid=5163,
        state_vars=list((variables[5233],)),
        algebraic_vars=list((variables[5238], variables[5246], variables[4961])),
        diff_vars=list((derivatives[5263],)),
        in_vars=list((variables[5191],)),
        out_vars=list((variables[4961],)),
        state_eqs=list((constants[5278],)),
        algebraic_eqs=list((expr_006, expr_008, expr_009)),
        init_eqs=dict(((variables[4961], constants[5262]), (variables[5233], constants[5261]))),
        event_dict=dict(((variables[5227], variables[5171]), (variables[5226], variables[5169]), (variables[5225], variables[5167]))),
        mode_dict=dict(((variables[5258], constants[5260]), (variables[5243], constants[5259]))),
        procedural_logic=procedural_logic_from_dict(list((dict((('logic_type', 'sampled_value'), ('name', 'FRT__proc_select_0'), ('output_var_name', 'FRT__proc_select_0'), ('output_var_uid', 5258), ('source_expr', dict((('kind', 'Expr'), ('expr', dict((('type', 'Func'), ('op', 'heaviside'), ('arg', dict((('type', 'BinOp'), ('op', '-'), ('left', dict((('type', 'BinOp'), ('op', '-'), ('left', dict((('type', 'Func'), ('op', 'heaviside'), ('arg', dict((('type', 'BinOp'), ('op', '-'), ('left', dict((('type', 'BinOp'), ('op', '-'), ('left', dict((('type', 'Var'), ('name', 'glob_time'), ('uid', 5257), ('non_mutable_uid', 5257), ('reference', None), ('network_conn', False), ('shared_reference', None), ('base_var', 'None')))), ('right', dict((('type', 'Const'), ('value', 0.5), ('uid', 5256)))), ('uid', 5255)))), ('right', dict((('type', 'Const'), ('value', 1e-06), ('uid', 5254)))), ('uid', 5253)))), ('uid', 5252)))), ('right', dict((('type', 'Const'), ('value', 0.5), ('uid', 5251)))), ('uid', 5250)))), ('right', dict((('type', 'Const'), ('value', 1e-06), ('uid', 5249)))), ('uid', 5248)))), ('uid', 5247))))))))), dict((('logic_type', 'reset_on_rising_edge'), ('name', 'FRT__x_event'), ('target_var_name', 'FRT__x'), ('target_var_uid', 5233), ('accepted_boundary_only', True), ('forced_event_time', None), ('reset_expr', dict((('kind', 'Comparison'), ('lhs', dict((('type', 'Var'), ('name', 'FRT__reset_timer'), ('uid', 5246), ('non_mutable_uid', 5246), ('reference', None), ('network_conn', False), ('shared_reference', None), ('base_var', 'None')))), ('op', '>'), ('rhs', dict((('type', 'Const'), ('value', 0.0), ('uid', 5245), ('kind', 'float')))), ('rhs_is_expr', True)))), ('value_expr', dict((('kind', 'Expr'), ('expr', dict((('type', 'Const'), ('value', 0.0), ('uid', 5244), ('kind', 'float'))))))), ('guard_expr', None), ('delay_expr', None), ('ramp_expr', None))), dict((('logic_type', 'flipflop'), ('name', 'FRT__proc_flipflop_1'), ('output_var_name', 'FRT__proc_flipflop_1'), ('output_var_uid', 5243), ('set_expr', dict((('kind', 'Expr'), ('expr', dict((('type', 'Func'), ('op', 'heaviside'), ('arg', dict((('type', 'BinOp'), ('op', '-'), ('left', dict((('type', 'BinOp'), ('op', '-'), ('left', dict((('type', 'Var'), ('name', 'FRT__V3'), ('uid', 5238), ('non_mutable_uid', 5238), ('reference', None), ('network_conn', False), ('shared_reference', None), ('base_var', 'None')))), ('right', dict((('type', 'Var'), ('name', 'FRT__FRT_On'), ('uid', 5227), ('non_mutable_uid', 5227), ('reference', None), ('network_conn', False), ('shared_reference', None), ('base_var', 'None')))), ('uid', 5242)))), ('right', dict((('type', 'Const'), ('value', 1e-06), ('uid', 5241)))), ('uid', 5240)))), ('uid', 5239))))))), ('reset_expr', dict((('kind', 'Expr'), ('expr', dict((('type', 'BinOp'), ('op', '*'), ('left', dict((('type', 'Func'), ('op', 'heaviside'), ('arg', dict((('type', 'BinOp'), ('op', '-'), ('left', dict((('type', 'BinOp'), ('op', '-'), ('left', dict((('type', 'Var'), ('name', 'FRT__FRT_Off'), ('uid', 5226), ('non_mutable_uid', 5226), ('reference', None), ('network_conn', False), ('shared_reference', None), ('base_var', 'None')))), ('right', dict((('type', 'Var'), ('name', 'FRT__V3'), ('uid', 5238), ('non_mutable_uid', 5238), ('reference', None), ('network_conn', False), ('shared_reference', None), ('base_var', 'None')))), ('uid', 5237)))), ('right', dict((('type', 'Const'), ('value', 1e-06), ('uid', 5236)))), ('uid', 5235)))), ('uid', 5234)))), ('right', dict((('type', 'Func'), ('op', 'heaviside'), ('arg', dict((('type', 'BinOp'), ('op', '-'), ('left', dict((('type', 'BinOp'), ('op', '-'), ('left', dict((('type', 'Var'), ('name', 'FRT__x'), ('uid', 5233), ('non_mutable_uid', 5233), ('reference', None), ('network_conn', False), ('shared_reference', None), ('base_var', 'None')))), ('right', dict((('type', 'Var'), ('name', 'FRT__FRT_Time'), ('uid', 5225), ('non_mutable_uid', 5225), ('reference', None), ('network_conn', False), ('shared_reference', None), ('base_var', 'None')))), ('uid', 5232)))), ('right', dict((('type', 'Const'), ('value', 1e-06), ('uid', 5231)))), ('uid', 5230)))), ('uid', 5229)))), ('uid', 5228))))))))))), var_factory=factory))
    return block


def _build_block_k_140(factory: VarFactory, blocks: dict[int, Block]) -> Block:
    """Construct K.

    :param factory: Circuit-wide symbolic namespace.
    :param blocks: Already constructed children indexed by stable identity.
    :return: Complete block with its original equations and initialization.
    """
    variables: dict[int, Var] = factory.get_vars_dict()
    constants: dict[int, Const] = factory.get_const_dict()
    derivatives: dict[int, Var] = factory.get_diff_var_dict()
    # Reuse expression objects so shared formulas retain their graph structure.
    expr_000: Expr = BinOp(variables[5222], '*', variables[5190])
    expr_001: Expr = BinOp(variables[5206], '-', expr_000)
    block: Block = Block(name='K', uid=5162,
        algebraic_vars=list((variables[5206],)),
        in_vars=list((variables[5190],)),
        out_vars=list((variables[5206],)),
        algebraic_eqs=list((expr_001,)),
        event_dict=dict(((variables[5222], variables[5177]),)))
    return block


def _build_block_k1_k2_141(factory: VarFactory, blocks: dict[int, Block]) -> Block:
    """Construct K1/K2.

    :param factory: Circuit-wide symbolic namespace.
    :param blocks: Already constructed children indexed by stable identity.
    :return: Complete block with its original equations and initialization.
    """
    variables: dict[int, Var] = factory.get_vars_dict()
    constants: dict[int, Const] = factory.get_const_dict()
    derivatives: dict[int, Var] = factory.get_diff_var_dict()
    # Reuse expression objects so shared formulas retain their graph structure.
    expr_000: Expr = Func(variables[5207], 'heaviside')
    expr_001: Expr = UnOp('-', variables[5207])
    expr_002: Expr = Func(expr_001, 'heaviside')
    expr_003: Expr = BinOp(expr_000, '+', expr_002)
    expr_004: Expr = BinOp(expr_003, '*', variables[5207])
    expr_005: Expr = BinOp(constants[5216], '-', expr_003)
    expr_006: Expr = BinOp(expr_005, '*', constants[5214])
    expr_007: Expr = BinOp(expr_004, '+', expr_006)
    expr_008: Expr = BinOp(variables[5208], '/', expr_007)
    expr_009: Expr = BinOp(expr_008, '*', variables[5206])
    expr_010: Expr = BinOp(variables[5181], '-', expr_009)
    block: Block = Block(name='K1/K2', uid=5161,
        algebraic_vars=list((variables[5181],)),
        in_vars=list((variables[5206],)),
        out_vars=list((variables[5181],)),
        algebraic_eqs=list((expr_010,)),
        event_dict=dict(((variables[5208], variables[5175]), (variables[5207], variables[5173]))))
    return block


def _build_block_mag_142(factory: VarFactory, blocks: dict[int, Block]) -> Block:
    """Construct MAG.

    :param factory: Circuit-wide symbolic namespace.
    :param blocks: Already constructed children indexed by stable identity.
    :return: Complete block with its original equations and initialization.
    """
    variables: dict[int, Var] = factory.get_vars_dict()
    constants: dict[int, Const] = factory.get_const_dict()
    derivatives: dict[int, Var] = factory.get_diff_var_dict()
    # Reuse expression objects so shared formulas retain their graph structure.
    expr_000: Expr = BinOp(variables[4480], '*', variables[4480])
    expr_001: Expr = BinOp(variables[4479], '*', variables[4479])
    expr_002: Expr = BinOp(expr_000, '+', expr_001)
    expr_003: Expr = Func(expr_002, 'sqrt')
    expr_004: Expr = BinOp(variables[5191], '-', expr_003)
    block: Block = Block(name='MAG', uid=5160,
        algebraic_vars=list((variables[5191],)),
        in_vars=list((variables[4480], variables[4479])),
        out_vars=list((variables[5191],)),
        algebraic_eqs=list((expr_004,)))
    return block


def _build_block_summation_point_143(factory: VarFactory, blocks: dict[int, Block]) -> Block:
    """Construct Summation Point.

    :param factory: Circuit-wide symbolic namespace.
    :param blocks: Already constructed children indexed by stable identity.
    :return: Complete block with its original equations and initialization.
    """
    variables: dict[int, Var] = factory.get_vars_dict()
    constants: dict[int, Const] = factory.get_const_dict()
    derivatives: dict[int, Var] = factory.get_diff_var_dict()
    # Reuse expression objects so shared formulas retain their graph structure.
    expr_000: Expr = BinOp(constants[5199], '*', variables[5192])
    expr_001: Expr = BinOp(constants[5200], '+', expr_000)
    expr_002: Expr = BinOp(constants[5196], '*', variables[5191])
    expr_003: Expr = BinOp(expr_001, '+', expr_002)
    expr_004: Expr = BinOp(variables[5190], '-', expr_003)
    block: Block = Block(name='Summation Point', uid=5159,
        algebraic_vars=list((variables[5190],)),
        in_vars=list((variables[5192], variables[5191])),
        out_vars=list((variables[5190],)),
        algebraic_eqs=list((expr_004,)))
    return block


def _build_block_summation_point_1_144(factory: VarFactory, blocks: dict[int, Block]) -> Block:
    """Construct Summation Point(1).

    :param factory: Circuit-wide symbolic namespace.
    :param blocks: Already constructed children indexed by stable identity.
    :return: Complete block with its original equations and initialization.
    """
    variables: dict[int, Var] = factory.get_vars_dict()
    constants: dict[int, Const] = factory.get_const_dict()
    derivatives: dict[int, Var] = factory.get_diff_var_dict()
    # Reuse expression objects so shared formulas retain their graph structure.
    expr_000: Expr = BinOp(constants[5188], '*', variables[5181])
    expr_001: Expr = BinOp(constants[5189], '+', expr_000)
    expr_002: Expr = BinOp(constants[5185], '*', variables[5180])
    expr_003: Expr = BinOp(expr_001, '+', expr_002)
    expr_004: Expr = BinOp(variables[4962], '-', expr_003)
    block: Block = Block(name='Summation Point(1)', uid=5158,
        algebraic_vars=list((variables[4962],)),
        in_vars=list((variables[5181], variables[5180])),
        out_vars=list((variables[4962],)),
        algebraic_eqs=list((expr_004,)))
    return block


def _build_block_lv_volt_regulator_145(factory: VarFactory, blocks: dict[int, Block]) -> Block:
    """Construct LV Volt Regulator.

    :param factory: Circuit-wide symbolic namespace.
    :param blocks: Already constructed children indexed by stable identity.
    :return: Complete block with its original equations and initialization.
    """
    variables: dict[int, Var] = factory.get_vars_dict()
    constants: dict[int, Const] = factory.get_const_dict()
    derivatives: dict[int, Var] = factory.get_diff_var_dict()
    # Reuse expression objects so shared formulas retain their graph structure.
    block: Block = Block(name='LV Volt Regulator', uid=4201,
        in_vars=list((variables[4480], variables[4479])),
        out_vars=list((variables[4962], variables[4961])),
        event_dict=dict(((variables[5179], constants[5178]), (variables[5177], constants[5176]), (variables[5175], constants[5174]), (variables[5173], constants[5172]), (variables[5171], constants[5170]), (variables[5169], constants[5168]), (variables[5167], constants[5166]))),
        children=list((blocks[5165], blocks[5164], blocks[5163], blocks[5162], blocks[5161], blocks[5160], blocks[5159], blocks[5158])))
    return block


def _build_block_1_146(factory: VarFactory, blocks: dict[int, Block]) -> Block:
    """Construct -1.

    :param factory: Circuit-wide symbolic namespace.
    :param blocks: Already constructed children indexed by stable identity.
    :return: Complete block with its original equations and initialization.
    """
    variables: dict[int, Var] = factory.get_vars_dict()
    constants: dict[int, Const] = factory.get_const_dict()
    derivatives: dict[int, Var] = factory.get_diff_var_dict()
    # Reuse expression objects so shared formulas retain their graph structure.
    expr_000: Expr = UnOp('-', variables[5086])
    expr_001: Expr = BinOp(variables[5124], '-', expr_000)
    block: Block = Block(name='-1', uid=4984,
        algebraic_vars=list((variables[5124],)),
        in_vars=list((variables[5086],)),
        out_vars=list((variables[5124],)),
        algebraic_eqs=list((expr_001,)))
    return block


def _build_block_1_147(factory: VarFactory, blocks: dict[int, Block]) -> Block:
    """Construct -1.

    :param factory: Circuit-wide symbolic namespace.
    :param blocks: Already constructed children indexed by stable identity.
    :return: Complete block with its original equations and initialization.
    """
    variables: dict[int, Var] = factory.get_vars_dict()
    constants: dict[int, Const] = factory.get_const_dict()
    derivatives: dict[int, Var] = factory.get_diff_var_dict()
    # Reuse expression objects so shared formulas retain their graph structure.
    expr_000: Expr = UnOp('-', variables[5082])
    expr_001: Expr = BinOp(variables[5136], '-', expr_000)
    block: Block = Block(name='-1', uid=4983,
        algebraic_vars=list((variables[5136],)),
        in_vars=list((variables[5082],)),
        out_vars=list((variables[5136],)),
        algebraic_eqs=list((expr_001,)))
    return block


def _build_block_c_148(factory: VarFactory, blocks: dict[int, Block]) -> Block:
    """Construct C.

    :param factory: Circuit-wide symbolic namespace.
    :param blocks: Already constructed children indexed by stable identity.
    :return: Complete block with its original equations and initialization.
    """
    variables: dict[int, Var] = factory.get_vars_dict()
    constants: dict[int, Const] = factory.get_const_dict()
    derivatives: dict[int, Var] = factory.get_diff_var_dict()
    # Reuse expression objects so shared formulas retain their graph structure.
    expr_000: Expr = BinOp(variables[5003], '-', variables[5152])
    block: Block = Block(name='C', uid=4982,
        algebraic_vars=list((variables[5003],)),
        out_vars=list((variables[5003],)),
        algebraic_eqs=list((expr_000,)),
        event_dict=dict(((variables[5152], variables[4990]),)))
    return block


def _build_block_c_149(factory: VarFactory, blocks: dict[int, Block]) -> Block:
    """Construct C.

    :param factory: Circuit-wide symbolic namespace.
    :param blocks: Already constructed children indexed by stable identity.
    :return: Complete block with its original equations and initialization.
    """
    variables: dict[int, Var] = factory.get_vars_dict()
    constants: dict[int, Const] = factory.get_const_dict()
    derivatives: dict[int, Var] = factory.get_diff_var_dict()
    # Reuse expression objects so shared formulas retain their graph structure.
    expr_000: Expr = BinOp(variables[5030], '-', variables[5150])
    block: Block = Block(name='C', uid=4981,
        algebraic_vars=list((variables[5030],)),
        out_vars=list((variables[5030],)),
        algebraic_eqs=list((expr_000,)),
        event_dict=dict(((variables[5150], variables[4988]),)))
    return block


def _build_block_c_150(factory: VarFactory, blocks: dict[int, Block]) -> Block:
    """Construct C.

    :param factory: Circuit-wide symbolic namespace.
    :param blocks: Already constructed children indexed by stable identity.
    :return: Complete block with its original equations and initialization.
    """
    variables: dict[int, Var] = factory.get_vars_dict()
    constants: dict[int, Const] = factory.get_const_dict()
    derivatives: dict[int, Var] = factory.get_diff_var_dict()
    # Reuse expression objects so shared formulas retain their graph structure.
    expr_000: Expr = BinOp(variables[5011], '-', variables[5148])
    block: Block = Block(name='C', uid=4980,
        algebraic_vars=list((variables[5011],)),
        out_vars=list((variables[5011],)),
        algebraic_eqs=list((expr_000,)),
        event_dict=dict(((variables[5148], variables[4990]),)))
    return block


def _build_block_limit_151(factory: VarFactory, blocks: dict[int, Block]) -> Block:
    """Construct Limit.

    :param factory: Circuit-wide symbolic namespace.
    :param blocks: Already constructed children indexed by stable identity.
    :return: Complete block with its original equations and initialization.
    """
    variables: dict[int, Var] = factory.get_vars_dict()
    constants: dict[int, Const] = factory.get_const_dict()
    derivatives: dict[int, Var] = factory.get_diff_var_dict()
    # Reuse expression objects so shared formulas retain their graph structure.
    expr_000: Expr = BinOp(variables[4962], '-', variables[5136])
    expr_001: Expr = BinOp(variables[4962], '-', variables[5136])
    expr_002: Expr = Func(expr_001, 'heaviside')
    expr_003: Expr = BinOp(expr_000, '*', expr_002)
    expr_004: Expr = BinOp(variables[5136], '+', expr_003)
    expr_005: Expr = BinOp(variables[4962], '-', variables[5082])
    expr_006: Expr = BinOp(variables[4962], '-', variables[5082])
    expr_007: Expr = Func(expr_006, 'heaviside')
    expr_008: Expr = BinOp(expr_005, '*', expr_007)
    expr_009: Expr = BinOp(expr_004, '-', expr_008)
    expr_010: Expr = BinOp(variables[5014], '-', expr_009)
    block: Block = Block(name='Limit', uid=4979,
        algebraic_vars=list((variables[5014],)),
        in_vars=list((variables[4962], variables[5082], variables[5136])),
        out_vars=list((variables[5014],)),
        algebraic_eqs=list((expr_010,)))
    return block


def _build_block_limit_152(factory: VarFactory, blocks: dict[int, Block]) -> Block:
    """Construct Limit.

    :param factory: Circuit-wide symbolic namespace.
    :param blocks: Already constructed children indexed by stable identity.
    :return: Complete block with its original equations and initialization.
    """
    variables: dict[int, Var] = factory.get_vars_dict()
    constants: dict[int, Const] = factory.get_const_dict()
    derivatives: dict[int, Var] = factory.get_diff_var_dict()
    # Reuse expression objects so shared formulas retain their graph structure.
    expr_000: Expr = BinOp(variables[4963], '-', variables[5124])
    expr_001: Expr = BinOp(variables[4963], '-', variables[5124])
    expr_002: Expr = Func(expr_001, 'heaviside')
    expr_003: Expr = BinOp(expr_000, '*', expr_002)
    expr_004: Expr = BinOp(variables[5124], '+', expr_003)
    expr_005: Expr = BinOp(variables[4963], '-', variables[5086])
    expr_006: Expr = BinOp(variables[4963], '-', variables[5086])
    expr_007: Expr = Func(expr_006, 'heaviside')
    expr_008: Expr = BinOp(expr_005, '*', expr_007)
    expr_009: Expr = BinOp(expr_004, '-', expr_008)
    expr_010: Expr = BinOp(variables[5048], '-', expr_009)
    block: Block = Block(name='Limit', uid=4978,
        algebraic_vars=list((variables[5048],)),
        in_vars=list((variables[4963], variables[5086], variables[5124])),
        out_vars=list((variables[5048],)),
        algebraic_eqs=list((expr_010,)))
    return block


def _build_block_limit_hi_lo_153(factory: VarFactory, blocks: dict[int, Block]) -> Block:
    """Construct Limit hi/lo.

    :param factory: Circuit-wide symbolic namespace.
    :param blocks: Already constructed children indexed by stable identity.
    :return: Complete block with its original equations and initialization.
    """
    variables: dict[int, Var] = factory.get_vars_dict()
    constants: dict[int, Const] = factory.get_const_dict()
    derivatives: dict[int, Var] = factory.get_diff_var_dict()
    # Reuse expression objects so shared formulas retain their graph structure.
    expr_000: Expr = UnOp('-', variables[5111])
    expr_001: Expr = BinOp(variables[4962], '-', expr_000)
    expr_002: Expr = BinOp(variables[4962], '-', expr_000)
    expr_003: Expr = Func(expr_002, 'heaviside')
    expr_004: Expr = BinOp(expr_001, '*', expr_003)
    expr_005: Expr = BinOp(expr_000, '+', expr_004)
    expr_006: Expr = BinOp(variables[4962], '-', variables[5111])
    expr_007: Expr = BinOp(variables[4962], '-', variables[5111])
    expr_008: Expr = Func(expr_007, 'heaviside')
    expr_009: Expr = BinOp(expr_006, '*', expr_008)
    expr_010: Expr = BinOp(expr_005, '-', expr_009)
    expr_011: Expr = BinOp(variables[5007], '-', expr_010)
    expr_012: Comparison = Comparison(variables[5111], CmpOp.GT, constants[5110])
    block: Block = Block(name='Limit hi/lo', uid=4977,
        algebraic_vars=list((variables[5007],)),
        in_vars=list((variables[4962], variables[5111])),
        out_vars=list((variables[5007],)),
        algebraic_eqs=list((expr_011,)),
        inequalities=list((expr_012,)),
        event_dict=dict(((variables[5111], variables[4960]),)))
    return block


def _build_block_limit_hi_lo_154(factory: VarFactory, blocks: dict[int, Block]) -> Block:
    """Construct Limit hi/lo.

    :param factory: Circuit-wide symbolic namespace.
    :param blocks: Already constructed children indexed by stable identity.
    :return: Complete block with its original equations and initialization.
    """
    variables: dict[int, Var] = factory.get_vars_dict()
    constants: dict[int, Const] = factory.get_const_dict()
    derivatives: dict[int, Var] = factory.get_diff_var_dict()
    # Reuse expression objects so shared formulas retain their graph structure.
    expr_000: Expr = UnOp('-', variables[5097])
    expr_001: Expr = BinOp(variables[4963], '-', expr_000)
    expr_002: Expr = BinOp(variables[4963], '-', expr_000)
    expr_003: Expr = Func(expr_002, 'heaviside')
    expr_004: Expr = BinOp(expr_001, '*', expr_003)
    expr_005: Expr = BinOp(expr_000, '+', expr_004)
    expr_006: Expr = BinOp(variables[4963], '-', variables[5097])
    expr_007: Expr = BinOp(variables[4963], '-', variables[5097])
    expr_008: Expr = Func(expr_007, 'heaviside')
    expr_009: Expr = BinOp(expr_006, '*', expr_008)
    expr_010: Expr = BinOp(expr_005, '-', expr_009)
    expr_011: Expr = BinOp(variables[4999], '-', expr_010)
    expr_012: Comparison = Comparison(variables[5097], CmpOp.GT, constants[5110])
    block: Block = Block(name='Limit hi/lo', uid=4976,
        algebraic_vars=list((variables[4999],)),
        in_vars=list((variables[4963], variables[5097])),
        out_vars=list((variables[4999],)),
        algebraic_eqs=list((expr_011,)),
        inequalities=list((expr_012,)),
        event_dict=dict(((variables[5097], variables[4960]),)))
    return block


def _build_block_rate_limit_155(factory: VarFactory, blocks: dict[int, Block]) -> Block:
    """Construct Rate limit.

    :param factory: Circuit-wide symbolic namespace.
    :param blocks: Already constructed children indexed by stable identity.
    :return: Complete block with its original equations and initialization.
    """
    variables: dict[int, Var] = factory.get_vars_dict()
    constants: dict[int, Const] = factory.get_const_dict()
    derivatives: dict[int, Var] = factory.get_diff_var_dict()
    # Reuse expression objects so shared formulas retain their graph structure.
    expr_000: Expr = BinOp(variables[5032], '-', variables[5094])
    block: Block = Block(name='Rate limit', uid=4975,
        algebraic_vars=list((variables[5032],)),
        in_vars=list((variables[5031], variables[5090])),
        out_vars=list((variables[5032],)),
        algebraic_eqs=list((expr_000,)),
        event_dict=dict(((variables[5090], variables[4959]),)),
        mode_dict=dict(((variables[5094], constants[5095]),)),
        procedural_logic=procedural_logic_from_dict(list((dict((('logic_type', 'gradient_limiter'), ('name', 'Rate limiter ;p}__proc_gradlim_const_0'), ('output_var_name', 'Rate limiter ;p}__proc_gradlim_const_0'), ('output_var_uid', 5094), ('source_expr', dict((('kind', 'Expr'), ('expr', dict((('type', 'Var'), ('name', 'yi8'), ('uid', 5031), ('non_mutable_uid', 5031), ('reference', None), ('network_conn', False), ('shared_reference', None), ('base_var', 'None'))))))), ('lower_rate_expr', dict((('kind', 'Expr'), ('expr', dict((('type', 'UnOp'), ('op', '-'), ('operand', dict((('type', 'Const'), ('value', 999999999.0), ('uid', 5093), ('kind', 'float')))), ('uid', 5092))))))), ('upper_rate_expr', dict((('kind', 'Expr'), ('expr', dict((('type', 'Func'), ('op', 'abs'), ('arg', dict((('type', 'Var'), ('name', 'Rate limiter ;p}__grd_up'), ('uid', 5090), ('non_mutable_uid', 5090), ('reference', None), ('network_conn', False), ('shared_reference', None), ('base_var', 'None')))), ('uid', 5091))))))))),)), var_factory=factory))
    return block


def _build_block_sqrt_156(factory: VarFactory, blocks: dict[int, Block]) -> Block:
    """Construct SQRT.

    :param factory: Circuit-wide symbolic namespace.
    :param blocks: Already constructed children indexed by stable identity.
    :return: Complete block with its original equations and initialization.
    """
    variables: dict[int, Var] = factory.get_vars_dict()
    constants: dict[int, Const] = factory.get_const_dict()
    derivatives: dict[int, Var] = factory.get_diff_var_dict()
    # Reuse expression objects so shared formulas retain their graph structure.
    expr_000: Expr = Func(variables[5064], 'abs')
    expr_001: Expr = Func(expr_000, 'sqrt')
    expr_002: Expr = BinOp(variables[5086], '-', expr_001)
    block: Block = Block(name='SQRT', uid=4974,
        algebraic_vars=list((variables[5086],)),
        in_vars=list((variables[5064],)),
        out_vars=list((variables[5086],)),
        algebraic_eqs=list((expr_002,)))
    return block


def _build_block_sqrt_157(factory: VarFactory, blocks: dict[int, Block]) -> Block:
    """Construct SQRT.

    :param factory: Circuit-wide symbolic namespace.
    :param blocks: Already constructed children indexed by stable identity.
    :return: Complete block with its original equations and initialization.
    """
    variables: dict[int, Var] = factory.get_vars_dict()
    constants: dict[int, Const] = factory.get_const_dict()
    derivatives: dict[int, Var] = factory.get_diff_var_dict()
    # Reuse expression objects so shared formulas retain their graph structure.
    expr_000: Expr = Func(variables[5073], 'abs')
    expr_001: Expr = Func(expr_000, 'sqrt')
    expr_002: Expr = BinOp(variables[5082], '-', expr_001)
    block: Block = Block(name='SQRT', uid=4973,
        algebraic_vars=list((variables[5082],)),
        in_vars=list((variables[5073],)),
        out_vars=list((variables[5082],)),
        algebraic_eqs=list((expr_002,)))
    return block


def _build_block_summation_point_158(factory: VarFactory, blocks: dict[int, Block]) -> Block:
    """Construct Summation Point.

    :param factory: Circuit-wide symbolic namespace.
    :param blocks: Already constructed children indexed by stable identity.
    :return: Complete block with its original equations and initialization.
    """
    variables: dict[int, Var] = factory.get_vars_dict()
    constants: dict[int, Const] = factory.get_const_dict()
    derivatives: dict[int, Var] = factory.get_diff_var_dict()
    # Reuse expression objects so shared formulas retain their graph structure.
    expr_000: Expr = BinOp(constants[5080], '*', variables[4998])
    expr_001: Expr = BinOp(constants[5081], '+', expr_000)
    expr_002: Expr = BinOp(constants[5077], '*', variables[5002])
    expr_003: Expr = BinOp(expr_001, '+', expr_002)
    expr_004: Expr = BinOp(variables[5073], '-', expr_003)
    block: Block = Block(name='Summation Point', uid=4972,
        algebraic_vars=list((variables[5073],)),
        in_vars=list((variables[4998], variables[5002])),
        out_vars=list((variables[5073],)),
        algebraic_eqs=list((expr_004,)))
    return block


def _build_block_summation_point_1_159(factory: VarFactory, blocks: dict[int, Block]) -> Block:
    """Construct Summation Point(1).

    :param factory: Circuit-wide symbolic namespace.
    :param blocks: Already constructed children indexed by stable identity.
    :return: Complete block with its original equations and initialization.
    """
    variables: dict[int, Var] = factory.get_vars_dict()
    constants: dict[int, Const] = factory.get_const_dict()
    derivatives: dict[int, Var] = factory.get_diff_var_dict()
    # Reuse expression objects so shared formulas retain their graph structure.
    expr_000: Expr = BinOp(constants[5071], '*', variables[5006])
    expr_001: Expr = BinOp(constants[5072], '+', expr_000)
    expr_002: Expr = BinOp(constants[5068], '*', variables[5010])
    expr_003: Expr = BinOp(expr_001, '+', expr_002)
    expr_004: Expr = BinOp(variables[5064], '-', expr_003)
    block: Block = Block(name='Summation Point(1)', uid=4971,
        algebraic_vars=list((variables[5064],)),
        in_vars=list((variables[5006], variables[5010])),
        out_vars=list((variables[5064],)),
        algebraic_eqs=list((expr_004,)))
    return block


def _build_block_switch_for_block_diagrams_160(factory: VarFactory, blocks: dict[int, Block]) -> Block:
    """Construct Switch for Block Diagrams.

    :param factory: Circuit-wide symbolic namespace.
    :param blocks: Already constructed children indexed by stable identity.
    :return: Complete block with its original equations and initialization.
    """
    variables: dict[int, Var] = factory.get_vars_dict()
    constants: dict[int, Const] = factory.get_const_dict()
    derivatives: dict[int, Var] = factory.get_diff_var_dict()
    # Reuse expression objects so shared formulas retain their graph structure.
    expr_000: Expr = BinOp(variables[4961], '-', constants[5055])
    expr_001: Expr = Func(expr_000, 'heaviside')
    expr_002: Expr = BinOp(constants[5056], '-', expr_001)
    expr_003: Expr = BinOp(expr_002, '*', variables[4999])
    expr_004: Expr = BinOp(expr_001, '*', variables[5048])
    expr_005: Expr = BinOp(expr_003, '+', expr_004)
    expr_006: Expr = BinOp(variables[5031], '-', expr_005)
    expr_007: Expr = BinOp(variables[4961], '-', constants[5055])
    expr_008: Expr = Func(expr_007, 'heaviside')
    expr_009: Expr = BinOp(constants[5056], '-', expr_008)
    expr_010: Expr = BinOp(expr_009, '*', variables[4999])
    expr_011: Expr = BinOp(expr_008, '*', variables[5048])
    expr_012: Expr = BinOp(expr_010, '+', expr_011)
    block: Block = Block(name='Switch for Block Diagrams', uid=4970,
        algebraic_vars=list((variables[5031],)),
        in_vars=list((variables[4999], variables[5048], variables[4961])),
        out_vars=list((variables[5031],)),
        algebraic_eqs=list((expr_006,)),
        post_init_seed_eqs=dict(((variables[5031], expr_012),)))
    return block


def _build_block_switch_for_block_diagrams_1_161(factory: VarFactory, blocks: dict[int, Block]) -> Block:
    """Construct Switch for Block Diagrams(1).

    :param factory: Circuit-wide symbolic namespace.
    :param blocks: Already constructed children indexed by stable identity.
    :return: Complete block with its original equations and initialization.
    """
    variables: dict[int, Var] = factory.get_vars_dict()
    constants: dict[int, Const] = factory.get_const_dict()
    derivatives: dict[int, Var] = factory.get_diff_var_dict()
    # Reuse expression objects so shared formulas retain their graph structure.
    expr_000: Expr = BinOp(variables[5030], '-', constants[5039])
    expr_001: Expr = Func(expr_000, 'heaviside')
    expr_002: Expr = BinOp(constants[5040], '-', expr_001)
    expr_003: Expr = BinOp(expr_002, '*', variables[5032])
    expr_004: Expr = BinOp(expr_001, '*', variables[5031])
    expr_005: Expr = BinOp(expr_003, '+', expr_004)
    expr_006: Expr = BinOp(variables[4958], '-', expr_005)
    expr_007: Expr = BinOp(variables[5030], '-', constants[5039])
    expr_008: Expr = Func(expr_007, 'heaviside')
    expr_009: Expr = BinOp(constants[5040], '-', expr_008)
    expr_010: Expr = BinOp(expr_009, '*', variables[5032])
    expr_011: Expr = BinOp(expr_008, '*', variables[5031])
    expr_012: Expr = BinOp(expr_010, '+', expr_011)
    block: Block = Block(name='Switch for Block Diagrams(1)', uid=4969,
        algebraic_vars=list((variables[4958],)),
        in_vars=list((variables[5032], variables[5031], variables[5030])),
        out_vars=list((variables[4958],)),
        algebraic_eqs=list((expr_006,)),
        post_init_seed_eqs=dict(((variables[4958], expr_012),)))
    return block


def _build_block_switch_for_block_diagrams_2_162(factory: VarFactory, blocks: dict[int, Block]) -> Block:
    """Construct Switch for Block Diagrams(2).

    :param factory: Circuit-wide symbolic namespace.
    :param blocks: Already constructed children indexed by stable identity.
    :return: Complete block with its original equations and initialization.
    """
    variables: dict[int, Var] = factory.get_vars_dict()
    constants: dict[int, Const] = factory.get_const_dict()
    derivatives: dict[int, Var] = factory.get_diff_var_dict()
    # Reuse expression objects so shared formulas retain their graph structure.
    expr_000: Expr = BinOp(variables[4961], '-', constants[5021])
    expr_001: Expr = Func(expr_000, 'heaviside')
    expr_002: Expr = BinOp(constants[5022], '-', expr_001)
    expr_003: Expr = BinOp(expr_002, '*', variables[5014])
    expr_004: Expr = BinOp(expr_001, '*', variables[5007])
    expr_005: Expr = BinOp(expr_003, '+', expr_004)
    expr_006: Expr = BinOp(variables[4957], '-', expr_005)
    expr_007: Expr = BinOp(variables[4961], '-', constants[5021])
    expr_008: Expr = Func(expr_007, 'heaviside')
    expr_009: Expr = BinOp(constants[5022], '-', expr_008)
    expr_010: Expr = BinOp(expr_009, '*', variables[5014])
    expr_011: Expr = BinOp(expr_008, '*', variables[5007])
    expr_012: Expr = BinOp(expr_010, '+', expr_011)
    block: Block = Block(name='Switch for Block Diagrams(2)', uid=4968,
        algebraic_vars=list((variables[4957],)),
        in_vars=list((variables[5014], variables[5007], variables[4961])),
        out_vars=list((variables[4957],)),
        algebraic_eqs=list((expr_006,)),
        post_init_seed_eqs=dict(((variables[4957], expr_012),)))
    return block


def _build_block_x_2_163(factory: VarFactory, blocks: dict[int, Block]) -> Block:
    """Construct x^2.

    :param factory: Circuit-wide symbolic namespace.
    :param blocks: Already constructed children indexed by stable identity.
    :return: Complete block with its original equations and initialization.
    """
    variables: dict[int, Var] = factory.get_vars_dict()
    constants: dict[int, Const] = factory.get_const_dict()
    derivatives: dict[int, Var] = factory.get_diff_var_dict()
    # Reuse expression objects so shared formulas retain their graph structure.
    expr_000: Expr = BinOp(variables[5011], '*', variables[5011])
    expr_001: Expr = BinOp(variables[5010], '-', expr_000)
    block: Block = Block(name='x^2', uid=4967,
        algebraic_vars=list((variables[5010],)),
        in_vars=list((variables[5011],)),
        out_vars=list((variables[5010],)),
        algebraic_eqs=list((expr_001,)))
    return block


def _build_block_x_2_164(factory: VarFactory, blocks: dict[int, Block]) -> Block:
    """Construct x^2.

    :param factory: Circuit-wide symbolic namespace.
    :param blocks: Already constructed children indexed by stable identity.
    :return: Complete block with its original equations and initialization.
    """
    variables: dict[int, Var] = factory.get_vars_dict()
    constants: dict[int, Const] = factory.get_const_dict()
    derivatives: dict[int, Var] = factory.get_diff_var_dict()
    # Reuse expression objects so shared formulas retain their graph structure.
    expr_000: Expr = BinOp(variables[5007], '*', variables[5007])
    expr_001: Expr = BinOp(variables[5006], '-', expr_000)
    block: Block = Block(name='x^2', uid=4966,
        algebraic_vars=list((variables[5006],)),
        in_vars=list((variables[5007],)),
        out_vars=list((variables[5006],)),
        algebraic_eqs=list((expr_001,)))
    return block


def _build_block_x_2_165(factory: VarFactory, blocks: dict[int, Block]) -> Block:
    """Construct x^2.

    :param factory: Circuit-wide symbolic namespace.
    :param blocks: Already constructed children indexed by stable identity.
    :return: Complete block with its original equations and initialization.
    """
    variables: dict[int, Var] = factory.get_vars_dict()
    constants: dict[int, Const] = factory.get_const_dict()
    derivatives: dict[int, Var] = factory.get_diff_var_dict()
    # Reuse expression objects so shared formulas retain their graph structure.
    expr_000: Expr = BinOp(variables[5003], '*', variables[5003])
    expr_001: Expr = BinOp(variables[5002], '-', expr_000)
    block: Block = Block(name='x^2', uid=4965,
        algebraic_vars=list((variables[5002],)),
        in_vars=list((variables[5003],)),
        out_vars=list((variables[5002],)),
        algebraic_eqs=list((expr_001,)))
    return block


def _build_block_x_2_166(factory: VarFactory, blocks: dict[int, Block]) -> Block:
    """Construct x^2.

    :param factory: Circuit-wide symbolic namespace.
    :param blocks: Already constructed children indexed by stable identity.
    :return: Complete block with its original equations and initialization.
    """
    variables: dict[int, Var] = factory.get_vars_dict()
    constants: dict[int, Const] = factory.get_const_dict()
    derivatives: dict[int, Var] = factory.get_diff_var_dict()
    # Reuse expression objects so shared formulas retain their graph structure.
    expr_000: Expr = BinOp(variables[4999], '*', variables[4999])
    expr_001: Expr = BinOp(variables[4998], '-', expr_000)
    block: Block = Block(name='x^2', uid=4964,
        algebraic_vars=list((variables[4998],)),
        in_vars=list((variables[4999],)),
        out_vars=list((variables[4998],)),
        algebraic_eqs=list((expr_001,)))
    return block


def _build_block_rotor_current_limiter_167(factory: VarFactory, blocks: dict[int, Block]) -> Block:
    """Construct Rotor current limiter.

    :param factory: Circuit-wide symbolic namespace.
    :param blocks: Already constructed children indexed by stable identity.
    :return: Complete block with its original equations and initialization.
    """
    variables: dict[int, Var] = factory.get_vars_dict()
    constants: dict[int, Const] = factory.get_const_dict()
    derivatives: dict[int, Var] = factory.get_diff_var_dict()
    # Reuse expression objects so shared formulas retain their graph structure.
    expr_000: Expr = UnOp('-', constants[4994])
    expr_001: Expr = UnOp('-', constants[4992])
    block: Block = Block(name='Rotor current limiter', uid=4200,
        in_vars=list((variables[4963], variables[4962], variables[4961], variables[4960], variables[4959])),
        out_vars=list((variables[4958], variables[4957])),
        init_eqs=dict(((variables[4961], constants[4997]), (variables[4958], constants[4996]), (variables[4963], constants[4995]), (variables[4957], expr_000), (variables[4962], expr_001))),
        event_dict=dict(((variables[4990], constants[4989]), (variables[4988], constants[4987]), (variables[4960], constants[4986]), (variables[4959], constants[4985]))),
        children=list((blocks[4984], blocks[4983], blocks[4982], blocks[4981], blocks[4980], blocks[4979], blocks[4978], blocks[4977], blocks[4976], blocks[4975], blocks[4974], blocks[4973], blocks[4972], blocks[4971], blocks[4970], blocks[4969], blocks[4968], blocks[4967], blocks[4966], blocks[4965], blocks[4964])))
    return block


def _build_block_1_168(factory: VarFactory, blocks: dict[int, Block]) -> Block:
    """Construct -1.

    :param factory: Circuit-wide symbolic namespace.
    :param blocks: Already constructed children indexed by stable identity.
    :return: Complete block with its original equations and initialization.
    """
    variables: dict[int, Var] = factory.get_vars_dict()
    constants: dict[int, Const] = factory.get_const_dict()
    derivatives: dict[int, Var] = factory.get_diff_var_dict()
    # Reuse expression objects so shared formulas retain their graph structure.
    expr_000: Expr = UnOp('-', variables[4894])
    expr_001: Expr = BinOp(variables[4925], '-', expr_000)
    block: Block = Block(name='-1', uid=4814,
        algebraic_vars=list((variables[4925],)),
        in_vars=list((variables[4894],)),
        out_vars=list((variables[4925],)),
        algebraic_eqs=list((expr_001,)))
    return block


def _build_block_1_169(factory: VarFactory, blocks: dict[int, Block]) -> Block:
    """Construct -1.

    :param factory: Circuit-wide symbolic namespace.
    :param blocks: Already constructed children indexed by stable identity.
    :return: Complete block with its original equations and initialization.
    """
    variables: dict[int, Var] = factory.get_vars_dict()
    constants: dict[int, Const] = factory.get_const_dict()
    derivatives: dict[int, Var] = factory.get_diff_var_dict()
    # Reuse expression objects so shared formulas retain their graph structure.
    expr_000: Expr = UnOp('-', variables[4890])
    expr_001: Expr = BinOp(variables[4937], '-', expr_000)
    block: Block = Block(name='-1', uid=4813,
        algebraic_vars=list((variables[4937],)),
        in_vars=list((variables[4890],)),
        out_vars=list((variables[4937],)),
        algebraic_eqs=list((expr_001,)))
    return block


def _build_block_c_170(factory: VarFactory, blocks: dict[int, Block]) -> Block:
    """Construct C.

    :param factory: Circuit-wide symbolic namespace.
    :param blocks: Already constructed children indexed by stable identity.
    :return: Complete block with its original equations and initialization.
    """
    variables: dict[int, Var] = factory.get_vars_dict()
    constants: dict[int, Const] = factory.get_const_dict()
    derivatives: dict[int, Var] = factory.get_diff_var_dict()
    # Reuse expression objects so shared formulas retain their graph structure.
    expr_000: Expr = BinOp(variables[4829], '-', variables[4951])
    block: Block = Block(name='C', uid=4812,
        algebraic_vars=list((variables[4829],)),
        out_vars=list((variables[4829],)),
        algebraic_eqs=list((expr_000,)),
        event_dict=dict(((variables[4951], variables[4818]),)))
    return block


def _build_block_c_171(factory: VarFactory, blocks: dict[int, Block]) -> Block:
    """Construct C.

    :param factory: Circuit-wide symbolic namespace.
    :param blocks: Already constructed children indexed by stable identity.
    :return: Complete block with its original equations and initialization.
    """
    variables: dict[int, Var] = factory.get_vars_dict()
    constants: dict[int, Const] = factory.get_const_dict()
    derivatives: dict[int, Var] = factory.get_diff_var_dict()
    # Reuse expression objects so shared formulas retain their graph structure.
    expr_000: Expr = BinOp(variables[4837], '-', variables[4949])
    block: Block = Block(name='C', uid=4811,
        algebraic_vars=list((variables[4837],)),
        out_vars=list((variables[4837],)),
        algebraic_eqs=list((expr_000,)),
        event_dict=dict(((variables[4949], variables[4818]),)))
    return block


def _build_block_limit_172(factory: VarFactory, blocks: dict[int, Block]) -> Block:
    """Construct Limit.

    :param factory: Circuit-wide symbolic namespace.
    :param blocks: Already constructed children indexed by stable identity.
    :return: Complete block with its original equations and initialization.
    """
    variables: dict[int, Var] = factory.get_vars_dict()
    constants: dict[int, Const] = factory.get_const_dict()
    derivatives: dict[int, Var] = factory.get_diff_var_dict()
    # Reuse expression objects so shared formulas retain their graph structure.
    expr_000: Expr = BinOp(variables[4478], '-', variables[4937])
    expr_001: Expr = BinOp(variables[4478], '-', variables[4937])
    expr_002: Expr = Func(expr_001, 'heaviside')
    expr_003: Expr = BinOp(expr_000, '*', expr_002)
    expr_004: Expr = BinOp(variables[4937], '+', expr_003)
    expr_005: Expr = BinOp(variables[4478], '-', variables[4890])
    expr_006: Expr = BinOp(variables[4478], '-', variables[4890])
    expr_007: Expr = Func(expr_006, 'heaviside')
    expr_008: Expr = BinOp(expr_005, '*', expr_007)
    expr_009: Expr = BinOp(expr_004, '-', expr_008)
    expr_010: Expr = BinOp(variables[4840], '-', expr_009)
    block: Block = Block(name='Limit', uid=4810,
        algebraic_vars=list((variables[4840],)),
        in_vars=list((variables[4478], variables[4890], variables[4937])),
        out_vars=list((variables[4840],)),
        algebraic_eqs=list((expr_010,)))
    return block


def _build_block_limit_173(factory: VarFactory, blocks: dict[int, Block]) -> Block:
    """Construct Limit.

    :param factory: Circuit-wide symbolic namespace.
    :param blocks: Already constructed children indexed by stable identity.
    :return: Complete block with its original equations and initialization.
    """
    variables: dict[int, Var] = factory.get_vars_dict()
    constants: dict[int, Const] = factory.get_const_dict()
    derivatives: dict[int, Var] = factory.get_diff_var_dict()
    # Reuse expression objects so shared formulas retain their graph structure.
    expr_000: Expr = BinOp(variables[4687], '-', variables[4925])
    expr_001: Expr = BinOp(variables[4687], '-', variables[4925])
    expr_002: Expr = Func(expr_001, 'heaviside')
    expr_003: Expr = BinOp(expr_000, '*', expr_002)
    expr_004: Expr = BinOp(variables[4925], '+', expr_003)
    expr_005: Expr = BinOp(variables[4687], '-', variables[4894])
    expr_006: Expr = BinOp(variables[4687], '-', variables[4894])
    expr_007: Expr = Func(expr_006, 'heaviside')
    expr_008: Expr = BinOp(expr_005, '*', expr_007)
    expr_009: Expr = BinOp(expr_004, '-', expr_008)
    expr_010: Expr = BinOp(variables[4856], '-', expr_009)
    block: Block = Block(name='Limit', uid=4809,
        algebraic_vars=list((variables[4856],)),
        in_vars=list((variables[4687], variables[4894], variables[4925])),
        out_vars=list((variables[4856],)),
        algebraic_eqs=list((expr_010,)))
    return block


def _build_block_limit_hi_lo_174(factory: VarFactory, blocks: dict[int, Block]) -> Block:
    """Construct Limit hi/lo.

    :param factory: Circuit-wide symbolic namespace.
    :param blocks: Already constructed children indexed by stable identity.
    :return: Complete block with its original equations and initialization.
    """
    variables: dict[int, Var] = factory.get_vars_dict()
    constants: dict[int, Const] = factory.get_const_dict()
    derivatives: dict[int, Var] = factory.get_diff_var_dict()
    # Reuse expression objects so shared formulas retain their graph structure.
    expr_000: Expr = UnOp('-', variables[4912])
    expr_001: Expr = BinOp(variables[4478], '-', expr_000)
    expr_002: Expr = BinOp(variables[4478], '-', expr_000)
    expr_003: Expr = Func(expr_002, 'heaviside')
    expr_004: Expr = BinOp(expr_001, '*', expr_003)
    expr_005: Expr = BinOp(expr_000, '+', expr_004)
    expr_006: Expr = BinOp(variables[4478], '-', variables[4912])
    expr_007: Expr = BinOp(variables[4478], '-', variables[4912])
    expr_008: Expr = Func(expr_007, 'heaviside')
    expr_009: Expr = BinOp(expr_006, '*', expr_008)
    expr_010: Expr = BinOp(expr_005, '-', expr_009)
    expr_011: Expr = BinOp(variables[4833], '-', expr_010)
    expr_012: Comparison = Comparison(variables[4912], CmpOp.GT, constants[4911])
    block: Block = Block(name='Limit hi/lo', uid=4808,
        algebraic_vars=list((variables[4833],)),
        in_vars=list((variables[4478], variables[4912])),
        out_vars=list((variables[4833],)),
        algebraic_eqs=list((expr_011,)),
        inequalities=list((expr_012,)),
        event_dict=dict(((variables[4912], variables[4795]),)))
    return block


def _build_block_limit_hi_lo_175(factory: VarFactory, blocks: dict[int, Block]) -> Block:
    """Construct Limit hi/lo.

    :param factory: Circuit-wide symbolic namespace.
    :param blocks: Already constructed children indexed by stable identity.
    :return: Complete block with its original equations and initialization.
    """
    variables: dict[int, Var] = factory.get_vars_dict()
    constants: dict[int, Const] = factory.get_const_dict()
    derivatives: dict[int, Var] = factory.get_diff_var_dict()
    # Reuse expression objects so shared formulas retain their graph structure.
    expr_000: Expr = UnOp('-', variables[4898])
    expr_001: Expr = BinOp(variables[4687], '-', expr_000)
    expr_002: Expr = BinOp(variables[4687], '-', expr_000)
    expr_003: Expr = Func(expr_002, 'heaviside')
    expr_004: Expr = BinOp(expr_001, '*', expr_003)
    expr_005: Expr = BinOp(expr_000, '+', expr_004)
    expr_006: Expr = BinOp(variables[4687], '-', variables[4898])
    expr_007: Expr = BinOp(variables[4687], '-', variables[4898])
    expr_008: Expr = Func(expr_007, 'heaviside')
    expr_009: Expr = BinOp(expr_006, '*', expr_008)
    expr_010: Expr = BinOp(expr_005, '-', expr_009)
    expr_011: Expr = BinOp(variables[4825], '-', expr_010)
    expr_012: Comparison = Comparison(variables[4898], CmpOp.GT, constants[4911])
    block: Block = Block(name='Limit hi/lo', uid=4807,
        algebraic_vars=list((variables[4825],)),
        in_vars=list((variables[4687], variables[4898])),
        out_vars=list((variables[4825],)),
        algebraic_eqs=list((expr_011,)),
        inequalities=list((expr_012,)),
        event_dict=dict(((variables[4898], variables[4796]),)))
    return block


def _build_block_sqrt_176(factory: VarFactory, blocks: dict[int, Block]) -> Block:
    """Construct SQRT.

    :param factory: Circuit-wide symbolic namespace.
    :param blocks: Already constructed children indexed by stable identity.
    :return: Complete block with its original equations and initialization.
    """
    variables: dict[int, Var] = factory.get_vars_dict()
    constants: dict[int, Const] = factory.get_const_dict()
    derivatives: dict[int, Var] = factory.get_diff_var_dict()
    # Reuse expression objects so shared formulas retain their graph structure.
    expr_000: Expr = Func(variables[4872], 'abs')
    expr_001: Expr = Func(expr_000, 'sqrt')
    expr_002: Expr = BinOp(variables[4894], '-', expr_001)
    block: Block = Block(name='SQRT', uid=4806,
        algebraic_vars=list((variables[4894],)),
        in_vars=list((variables[4872],)),
        out_vars=list((variables[4894],)),
        algebraic_eqs=list((expr_002,)))
    return block


def _build_block_sqrt_177(factory: VarFactory, blocks: dict[int, Block]) -> Block:
    """Construct SQRT.

    :param factory: Circuit-wide symbolic namespace.
    :param blocks: Already constructed children indexed by stable identity.
    :return: Complete block with its original equations and initialization.
    """
    variables: dict[int, Var] = factory.get_vars_dict()
    constants: dict[int, Const] = factory.get_const_dict()
    derivatives: dict[int, Var] = factory.get_diff_var_dict()
    # Reuse expression objects so shared formulas retain their graph structure.
    expr_000: Expr = Func(variables[4881], 'abs')
    expr_001: Expr = Func(expr_000, 'sqrt')
    expr_002: Expr = BinOp(variables[4890], '-', expr_001)
    block: Block = Block(name='SQRT', uid=4805,
        algebraic_vars=list((variables[4890],)),
        in_vars=list((variables[4881],)),
        out_vars=list((variables[4890],)),
        algebraic_eqs=list((expr_002,)))
    return block


def _build_block_summation_point_178(factory: VarFactory, blocks: dict[int, Block]) -> Block:
    """Construct Summation Point.

    :param factory: Circuit-wide symbolic namespace.
    :param blocks: Already constructed children indexed by stable identity.
    :return: Complete block with its original equations and initialization.
    """
    variables: dict[int, Var] = factory.get_vars_dict()
    constants: dict[int, Const] = factory.get_const_dict()
    derivatives: dict[int, Var] = factory.get_diff_var_dict()
    # Reuse expression objects so shared formulas retain their graph structure.
    expr_000: Expr = BinOp(constants[4888], '*', variables[4824])
    expr_001: Expr = BinOp(constants[4889], '+', expr_000)
    expr_002: Expr = BinOp(constants[4885], '*', variables[4828])
    expr_003: Expr = BinOp(expr_001, '+', expr_002)
    expr_004: Expr = BinOp(variables[4881], '-', expr_003)
    block: Block = Block(name='Summation Point', uid=4804,
        algebraic_vars=list((variables[4881],)),
        in_vars=list((variables[4824], variables[4828])),
        out_vars=list((variables[4881],)),
        algebraic_eqs=list((expr_004,)))
    return block


def _build_block_summation_point_1_179(factory: VarFactory, blocks: dict[int, Block]) -> Block:
    """Construct Summation Point(1).

    :param factory: Circuit-wide symbolic namespace.
    :param blocks: Already constructed children indexed by stable identity.
    :return: Complete block with its original equations and initialization.
    """
    variables: dict[int, Var] = factory.get_vars_dict()
    constants: dict[int, Const] = factory.get_const_dict()
    derivatives: dict[int, Var] = factory.get_diff_var_dict()
    # Reuse expression objects so shared formulas retain their graph structure.
    expr_000: Expr = BinOp(constants[4879], '*', variables[4832])
    expr_001: Expr = BinOp(constants[4880], '+', expr_000)
    expr_002: Expr = BinOp(constants[4876], '*', variables[4836])
    expr_003: Expr = BinOp(expr_001, '+', expr_002)
    expr_004: Expr = BinOp(variables[4872], '-', expr_003)
    block: Block = Block(name='Summation Point(1)', uid=4803,
        algebraic_vars=list((variables[4872],)),
        in_vars=list((variables[4832], variables[4836])),
        out_vars=list((variables[4872],)),
        algebraic_eqs=list((expr_004,)))
    return block


def _build_block_switch_for_block_diagrams_180(factory: VarFactory, blocks: dict[int, Block]) -> Block:
    """Construct Switch for Block Diagrams.

    :param factory: Circuit-wide symbolic namespace.
    :param blocks: Already constructed children indexed by stable identity.
    :return: Complete block with its original equations and initialization.
    """
    variables: dict[int, Var] = factory.get_vars_dict()
    constants: dict[int, Const] = factory.get_const_dict()
    derivatives: dict[int, Var] = factory.get_diff_var_dict()
    # Reuse expression objects so shared formulas retain their graph structure.
    expr_000: Expr = BinOp(variables[4477], '-', constants[4863])
    expr_001: Expr = Func(expr_000, 'heaviside')
    expr_002: Expr = BinOp(constants[4864], '-', expr_001)
    expr_003: Expr = BinOp(expr_002, '*', variables[4825])
    expr_004: Expr = BinOp(expr_001, '*', variables[4856])
    expr_005: Expr = BinOp(expr_003, '+', expr_004)
    expr_006: Expr = BinOp(variables[4794], '-', expr_005)
    expr_007: Expr = BinOp(variables[4477], '-', constants[4863])
    expr_008: Expr = Func(expr_007, 'heaviside')
    expr_009: Expr = BinOp(constants[4864], '-', expr_008)
    expr_010: Expr = BinOp(expr_009, '*', variables[4825])
    expr_011: Expr = BinOp(expr_008, '*', variables[4856])
    expr_012: Expr = BinOp(expr_010, '+', expr_011)
    block: Block = Block(name='Switch for Block Diagrams', uid=4802,
        algebraic_vars=list((variables[4794],)),
        in_vars=list((variables[4825], variables[4856], variables[4477])),
        out_vars=list((variables[4794],)),
        algebraic_eqs=list((expr_006,)),
        post_init_seed_eqs=dict(((variables[4794], expr_012),)))
    return block


def _build_block_switch_for_block_diagrams_2_181(factory: VarFactory, blocks: dict[int, Block]) -> Block:
    """Construct Switch for Block Diagrams(2).

    :param factory: Circuit-wide symbolic namespace.
    :param blocks: Already constructed children indexed by stable identity.
    :return: Complete block with its original equations and initialization.
    """
    variables: dict[int, Var] = factory.get_vars_dict()
    constants: dict[int, Const] = factory.get_const_dict()
    derivatives: dict[int, Var] = factory.get_diff_var_dict()
    # Reuse expression objects so shared formulas retain their graph structure.
    expr_000: Expr = BinOp(variables[4477], '-', constants[4847])
    expr_001: Expr = Func(expr_000, 'heaviside')
    expr_002: Expr = BinOp(constants[4848], '-', expr_001)
    expr_003: Expr = BinOp(expr_002, '*', variables[4840])
    expr_004: Expr = BinOp(expr_001, '*', variables[4833])
    expr_005: Expr = BinOp(expr_003, '+', expr_004)
    expr_006: Expr = BinOp(variables[4793], '-', expr_005)
    expr_007: Expr = BinOp(variables[4477], '-', constants[4847])
    expr_008: Expr = Func(expr_007, 'heaviside')
    expr_009: Expr = BinOp(constants[4848], '-', expr_008)
    expr_010: Expr = BinOp(expr_009, '*', variables[4840])
    expr_011: Expr = BinOp(expr_008, '*', variables[4833])
    expr_012: Expr = BinOp(expr_010, '+', expr_011)
    block: Block = Block(name='Switch for Block Diagrams(2)', uid=4801,
        algebraic_vars=list((variables[4793],)),
        in_vars=list((variables[4840], variables[4833], variables[4477])),
        out_vars=list((variables[4793],)),
        algebraic_eqs=list((expr_006,)),
        post_init_seed_eqs=dict(((variables[4793], expr_012),)))
    return block


def _build_block_x_2_182(factory: VarFactory, blocks: dict[int, Block]) -> Block:
    """Construct x^2.

    :param factory: Circuit-wide symbolic namespace.
    :param blocks: Already constructed children indexed by stable identity.
    :return: Complete block with its original equations and initialization.
    """
    variables: dict[int, Var] = factory.get_vars_dict()
    constants: dict[int, Const] = factory.get_const_dict()
    derivatives: dict[int, Var] = factory.get_diff_var_dict()
    # Reuse expression objects so shared formulas retain their graph structure.
    expr_000: Expr = BinOp(variables[4837], '*', variables[4837])
    expr_001: Expr = BinOp(variables[4836], '-', expr_000)
    block: Block = Block(name='x^2', uid=4800,
        algebraic_vars=list((variables[4836],)),
        in_vars=list((variables[4837],)),
        out_vars=list((variables[4836],)),
        algebraic_eqs=list((expr_001,)))
    return block


def _build_block_x_2_183(factory: VarFactory, blocks: dict[int, Block]) -> Block:
    """Construct x^2.

    :param factory: Circuit-wide symbolic namespace.
    :param blocks: Already constructed children indexed by stable identity.
    :return: Complete block with its original equations and initialization.
    """
    variables: dict[int, Var] = factory.get_vars_dict()
    constants: dict[int, Const] = factory.get_const_dict()
    derivatives: dict[int, Var] = factory.get_diff_var_dict()
    # Reuse expression objects so shared formulas retain their graph structure.
    expr_000: Expr = BinOp(variables[4833], '*', variables[4833])
    expr_001: Expr = BinOp(variables[4832], '-', expr_000)
    block: Block = Block(name='x^2', uid=4799,
        algebraic_vars=list((variables[4832],)),
        in_vars=list((variables[4833],)),
        out_vars=list((variables[4832],)),
        algebraic_eqs=list((expr_001,)))
    return block


def _build_block_x_2_184(factory: VarFactory, blocks: dict[int, Block]) -> Block:
    """Construct x^2.

    :param factory: Circuit-wide symbolic namespace.
    :param blocks: Already constructed children indexed by stable identity.
    :return: Complete block with its original equations and initialization.
    """
    variables: dict[int, Var] = factory.get_vars_dict()
    constants: dict[int, Const] = factory.get_const_dict()
    derivatives: dict[int, Var] = factory.get_diff_var_dict()
    # Reuse expression objects so shared formulas retain their graph structure.
    expr_000: Expr = BinOp(variables[4829], '*', variables[4829])
    expr_001: Expr = BinOp(variables[4828], '-', expr_000)
    block: Block = Block(name='x^2', uid=4798,
        algebraic_vars=list((variables[4828],)),
        in_vars=list((variables[4829],)),
        out_vars=list((variables[4828],)),
        algebraic_eqs=list((expr_001,)))
    return block


def _build_block_x_2_185(factory: VarFactory, blocks: dict[int, Block]) -> Block:
    """Construct x^2.

    :param factory: Circuit-wide symbolic namespace.
    :param blocks: Already constructed children indexed by stable identity.
    :return: Complete block with its original equations and initialization.
    """
    variables: dict[int, Var] = factory.get_vars_dict()
    constants: dict[int, Const] = factory.get_const_dict()
    derivatives: dict[int, Var] = factory.get_diff_var_dict()
    # Reuse expression objects so shared formulas retain their graph structure.
    expr_000: Expr = BinOp(variables[4825], '*', variables[4825])
    expr_001: Expr = BinOp(variables[4824], '-', expr_000)
    block: Block = Block(name='x^2', uid=4797,
        algebraic_vars=list((variables[4824],)),
        in_vars=list((variables[4825],)),
        out_vars=list((variables[4824],)),
        algebraic_eqs=list((expr_001,)))
    return block


def _build_block_current_limiter_pos_186(factory: VarFactory, blocks: dict[int, Block]) -> Block:
    """Construct Current limiter pos.

    :param factory: Circuit-wide symbolic namespace.
    :param blocks: Already constructed children indexed by stable identity.
    :return: Complete block with its original equations and initialization.
    """
    variables: dict[int, Var] = factory.get_vars_dict()
    constants: dict[int, Const] = factory.get_const_dict()
    derivatives: dict[int, Var] = factory.get_diff_var_dict()
    # Reuse expression objects so shared formulas retain their graph structure.
    expr_000: Expr = UnOp('-', constants[4823])
    block: Block = Block(name='Current limiter pos', uid=4199,
        in_vars=list((variables[4687], variables[4478], variables[4477], variables[4796], variables[4795])),
        out_vars=list((variables[4794], variables[4793])),
        init_eqs=dict(((variables[4794], expr_000), (variables[4793], constants[4821]), (variables[4477], constants[4820]), (variables[4478], constants[4819]))),
        event_dict=dict(((variables[4818], constants[4817]), (variables[4796], constants[4816]), (variables[4795], constants[4815]))),
        children=list((blocks[4814], blocks[4813], blocks[4812], blocks[4811], blocks[4810], blocks[4809], blocks[4808], blocks[4807], blocks[4806], blocks[4805], blocks[4804], blocks[4803], blocks[4802], blocks[4801], blocks[4800], blocks[4799], blocks[4798], blocks[4797])))
    return block


def _build_block_1_187(factory: VarFactory, blocks: dict[int, Block]) -> Block:
    """Construct -1.

    :param factory: Circuit-wide symbolic namespace.
    :param blocks: Already constructed children indexed by stable identity.
    :return: Complete block with its original equations and initialization.
    """
    variables: dict[int, Var] = factory.get_vars_dict()
    constants: dict[int, Const] = factory.get_const_dict()
    derivatives: dict[int, Var] = factory.get_diff_var_dict()
    # Reuse expression objects so shared formulas retain their graph structure.
    expr_000: Expr = UnOp('-', variables[4719])
    expr_001: Expr = BinOp(variables[4718], '-', expr_000)
    block: Block = Block(name='-1', uid=4695,
        algebraic_vars=list((variables[4718],)),
        in_vars=list((variables[4719],)),
        out_vars=list((variables[4718],)),
        algebraic_eqs=list((expr_001,)))
    return block


def _build_block_1_k_188(factory: VarFactory, blocks: dict[int, Block]) -> Block:
    """Construct 1/K.

    :param factory: Circuit-wide symbolic namespace.
    :param blocks: Already constructed children indexed by stable identity.
    :return: Complete block with its original equations and initialization.
    """
    variables: dict[int, Var] = factory.get_vars_dict()
    constants: dict[int, Const] = factory.get_const_dict()
    derivatives: dict[int, Var] = factory.get_diff_var_dict()
    # Reuse expression objects so shared formulas retain their graph structure.
    expr_000: Expr = BinOp(variables[4754], '*', constants[4790])
    expr_001: Expr = BinOp(constants[4788], '-', variables[4754])
    expr_002: Expr = BinOp(variables[4764], '*', constants[4786])
    expr_003: Expr = BinOp(constants[4784], '-', variables[4764])
    expr_004: Expr = BinOp(expr_003, '*', variables[4744])
    expr_005: Expr = BinOp(expr_002, '+', expr_004)
    expr_006: Expr = Func(expr_005, 'heaviside')
    expr_007: Expr = UnOp('-', expr_005)
    expr_008: Expr = Func(expr_007, 'heaviside')
    expr_009: Expr = BinOp(expr_006, '+', expr_008)
    expr_010: Expr = BinOp(expr_009, '*', expr_005)
    expr_011: Expr = BinOp(constants[4775], '-', expr_009)
    expr_012: Expr = BinOp(expr_011, '*', constants[4773])
    expr_013: Expr = BinOp(expr_010, '+', expr_012)
    expr_014: Expr = BinOp(variables[4708], '/', expr_013)
    expr_015: Expr = BinOp(expr_001, '*', expr_014)
    expr_016: Expr = BinOp(expr_000, '+', expr_015)
    expr_017: Expr = BinOp(variables[4732], '-', expr_016)
    block: Block = Block(name='1/K', uid=4694,
        algebraic_vars=list((variables[4732],)),
        in_vars=list((variables[4708],)),
        out_vars=list((variables[4732],)),
        algebraic_eqs=list((expr_017,)),
        event_dict=dict(((variables[4744], variables[4703]),)),
        mode_dict=dict(((variables[4764], constants[4766]), (variables[4754], constants[4765]))),
        procedural_logic=procedural_logic_from_dict(list((dict((('logic_type', 'fixed_sample'), ('name', 'Multiply 1/K__proc_selfix_const_0'), ('output_var_name', 'Multiply 1/K__proc_selfix_const_0'), ('output_var_uid', 4764), ('condition_expr', dict((('kind', 'Expr'), ('expr', dict((('type', 'BinOp'), ('op', '*'), ('left', dict((('type', 'Func'), ('op', 'heaviside'), ('arg', dict((('type', 'BinOp'), ('op', '+'), ('left', dict((('type', 'BinOp'), ('op', '-'), ('left', dict((('type', 'Var'), ('name', 'Multiply 1/K__K'), ('uid', 4744), ('non_mutable_uid', 4744), ('reference', None), ('network_conn', False), ('shared_reference', None), ('base_var', 'None')))), ('right', dict((('type', 'Const'), ('value', 0.0), ('uid', 4760)))), ('uid', 4763)))), ('right', dict((('type', 'Const'), ('value', 1e-06), ('uid', 4758)))), ('uid', 4762)))), ('uid', 4761)))), ('right', dict((('type', 'Func'), ('op', 'heaviside'), ('arg', dict((('type', 'BinOp'), ('op', '+'), ('left', dict((('type', 'BinOp'), ('op', '-'), ('left', dict((('type', 'Const'), ('value', 0.0), ('uid', 4760)))), ('right', dict((('type', 'Var'), ('name', 'Multiply 1/K__K'), ('uid', 4744), ('non_mutable_uid', 4744), ('reference', None), ('network_conn', False), ('shared_reference', None), ('base_var', 'None')))), ('uid', 4759)))), ('right', dict((('type', 'Const'), ('value', 1e-06), ('uid', 4758)))), ('uid', 4757)))), ('uid', 4756)))), ('uid', 4755))))))))), dict((('logic_type', 'fixed_sample'), ('name', 'Multiply 1/K__proc_selfix_1'), ('output_var_name', 'Multiply 1/K__proc_selfix_1'), ('output_var_uid', 4754), ('condition_expr', dict((('kind', 'Expr'), ('expr', dict((('type', 'BinOp'), ('op', '*'), ('left', dict((('type', 'Func'), ('op', 'heaviside'), ('arg', dict((('type', 'BinOp'), ('op', '+'), ('left', dict((('type', 'BinOp'), ('op', '-'), ('left', dict((('type', 'Var'), ('name', 'Multiply 1/K__K'), ('uid', 4744), ('non_mutable_uid', 4744), ('reference', None), ('network_conn', False), ('shared_reference', None), ('base_var', 'None')))), ('right', dict((('type', 'Const'), ('value', 0.0), ('uid', 4750)))), ('uid', 4753)))), ('right', dict((('type', 'Const'), ('value', 1e-06), ('uid', 4748)))), ('uid', 4752)))), ('uid', 4751)))), ('right', dict((('type', 'Func'), ('op', 'heaviside'), ('arg', dict((('type', 'BinOp'), ('op', '+'), ('left', dict((('type', 'BinOp'), ('op', '-'), ('left', dict((('type', 'Const'), ('value', 0.0), ('uid', 4750)))), ('right', dict((('type', 'Var'), ('name', 'Multiply 1/K__K'), ('uid', 4744), ('non_mutable_uid', 4744), ('reference', None), ('network_conn', False), ('shared_reference', None), ('base_var', 'None')))), ('uid', 4749)))), ('right', dict((('type', 'Const'), ('value', 1e-06), ('uid', 4748)))), ('uid', 4747)))), ('uid', 4746)))), ('uid', 4745))))))))))), var_factory=factory))
    return block


def _build_block_c_189(factory: VarFactory, blocks: dict[int, Block]) -> Block:
    """Construct C.

    :param factory: Circuit-wide symbolic namespace.
    :param blocks: Already constructed children indexed by stable identity.
    :return: Complete block with its original equations and initialization.
    """
    variables: dict[int, Var] = factory.get_vars_dict()
    constants: dict[int, Const] = factory.get_const_dict()
    derivatives: dict[int, Var] = factory.get_diff_var_dict()
    # Reuse expression objects so shared formulas retain their graph structure.
    expr_000: Expr = BinOp(variables[4719], '-', variables[4742])
    block: Block = Block(name='C', uid=4693,
        algebraic_vars=list((variables[4719],)),
        out_vars=list((variables[4719],)),
        algebraic_eqs=list((expr_000,)),
        event_dict=dict(((variables[4742], variables[4701]),)))
    return block


def _build_block_c_190(factory: VarFactory, blocks: dict[int, Block]) -> Block:
    """Construct C.

    :param factory: Circuit-wide symbolic namespace.
    :param blocks: Already constructed children indexed by stable identity.
    :return: Complete block with its original equations and initialization.
    """
    variables: dict[int, Var] = factory.get_vars_dict()
    constants: dict[int, Const] = factory.get_const_dict()
    derivatives: dict[int, Var] = factory.get_diff_var_dict()
    # Reuse expression objects so shared formulas retain their graph structure.
    expr_000: Expr = BinOp(variables[4709], '-', variables[4740])
    block: Block = Block(name='C', uid=4692,
        algebraic_vars=list((variables[4709],)),
        out_vars=list((variables[4709],)),
        algebraic_eqs=list((expr_000,)),
        event_dict=dict(((variables[4740], variables[4703]),)))
    return block


def _build_block_kp_ki_s_191(factory: VarFactory, blocks: dict[int, Block]) -> Block:
    """Construct Kp+Ki/s.

    :param factory: Circuit-wide symbolic namespace.
    :param blocks: Already constructed children indexed by stable identity.
    :return: Complete block with its original equations and initialization.
    """
    variables: dict[int, Var] = factory.get_vars_dict()
    constants: dict[int, Const] = factory.get_const_dict()
    derivatives: dict[int, Var] = factory.get_diff_var_dict()
    # Reuse expression objects so shared formulas retain their graph structure.
    expr_000: Expr = BinOp(variables[4733], '*', variables[4732])
    expr_001: Expr = BinOp(variables[4734], '*', variables[4732])
    expr_002: Expr = BinOp(expr_001, '+', variables[4707])
    expr_003: Expr = BinOp(variables[4720], '-', expr_002)
    block: Block = Block(name='Kp+Ki/s', uid=4691,
        state_vars=list((variables[4707],)),
        algebraic_vars=list((variables[4720],)),
        diff_vars=list((derivatives[4735],)),
        in_vars=list((variables[4732],)),
        out_vars=list((variables[4720],)),
        state_eqs=list((expr_000,)),
        algebraic_eqs=list((expr_003,)),
        event_dict=dict(((variables[4734], variables[4699]), (variables[4733], variables[4697]))))
    return block


def _build_block_limit_192(factory: VarFactory, blocks: dict[int, Block]) -> Block:
    """Construct Limit.

    :param factory: Circuit-wide symbolic namespace.
    :param blocks: Already constructed children indexed by stable identity.
    :return: Complete block with its original equations and initialization.
    """
    variables: dict[int, Var] = factory.get_vars_dict()
    constants: dict[int, Const] = factory.get_const_dict()
    derivatives: dict[int, Var] = factory.get_diff_var_dict()
    # Reuse expression objects so shared formulas retain their graph structure.
    expr_000: Expr = BinOp(variables[4720], '-', variables[4718])
    expr_001: Expr = BinOp(variables[4720], '-', variables[4718])
    expr_002: Expr = Func(expr_001, 'heaviside')
    expr_003: Expr = BinOp(expr_000, '*', expr_002)
    expr_004: Expr = BinOp(variables[4718], '+', expr_003)
    expr_005: Expr = BinOp(variables[4720], '-', variables[4719])
    expr_006: Expr = BinOp(variables[4720], '-', variables[4719])
    expr_007: Expr = Func(expr_006, 'heaviside')
    expr_008: Expr = BinOp(expr_005, '*', expr_007)
    expr_009: Expr = BinOp(expr_004, '-', expr_008)
    expr_010: Expr = BinOp(variables[4687], '-', expr_009)
    block: Block = Block(name='Limit', uid=4690,
        algebraic_vars=list((variables[4687],)),
        in_vars=list((variables[4720], variables[4719], variables[4718])),
        out_vars=list((variables[4687],)),
        algebraic_eqs=list((expr_010,)))
    return block


def _build_block_summation_point_193(factory: VarFactory, blocks: dict[int, Block]) -> Block:
    """Construct Summation Point.

    :param factory: Circuit-wide symbolic namespace.
    :param blocks: Already constructed children indexed by stable identity.
    :return: Complete block with its original equations and initialization.
    """
    variables: dict[int, Var] = factory.get_vars_dict()
    constants: dict[int, Const] = factory.get_const_dict()
    derivatives: dict[int, Var] = factory.get_diff_var_dict()
    # Reuse expression objects so shared formulas retain their graph structure.
    expr_000: Expr = BinOp(constants[4716], '*', variables[4709])
    expr_001: Expr = BinOp(constants[4717], '+', expr_000)
    expr_002: Expr = BinOp(constants[4713], '*', variables[4688])
    expr_003: Expr = BinOp(expr_001, '+', expr_002)
    expr_004: Expr = BinOp(variables[4708], '-', expr_003)
    block: Block = Block(name='Summation Point', uid=4689,
        algebraic_vars=list((variables[4708],)),
        in_vars=list((variables[4709], variables[4688])),
        out_vars=list((variables[4708],)),
        algebraic_eqs=list((expr_004,)))
    return block


def _build_block_vdc_controller_194(factory: VarFactory, blocks: dict[int, Block]) -> Block:
    """Construct Vdc Controller.

    :param factory: Circuit-wide symbolic namespace.
    :param blocks: Already constructed children indexed by stable identity.
    :return: Complete block with its original equations and initialization.
    """
    variables: dict[int, Var] = factory.get_vars_dict()
    constants: dict[int, Const] = factory.get_const_dict()
    derivatives: dict[int, Var] = factory.get_diff_var_dict()
    # Reuse expression objects so shared formulas retain their graph structure.
    block: Block = Block(name='Vdc Controller', uid=4197,
        in_vars=list((variables[4688],)),
        out_vars=list((variables[4687],)),
        init_eqs=dict(((variables[4707], constants[4706]), (variables[4688], constants[4705]), (variables[4687], constants[4704]))),
        event_dict=dict(((variables[4703], constants[4702]), (variables[4701], constants[4700]), (variables[4699], constants[4698]), (variables[4697], constants[4696]))),
        children=list((blocks[4695], blocks[4694], blocks[4693], blocks[4692], blocks[4691], blocks[4690], blocks[4689])))
    return block


def _build_block_1_k_195(factory: VarFactory, blocks: dict[int, Block]) -> Block:
    """Construct 1/K.

    :param factory: Circuit-wide symbolic namespace.
    :param blocks: Already constructed children indexed by stable identity.
    :return: Complete block with its original equations and initialization.
    """
    variables: dict[int, Var] = factory.get_vars_dict()
    constants: dict[int, Const] = factory.get_const_dict()
    derivatives: dict[int, Var] = factory.get_diff_var_dict()
    # Reuse expression objects so shared formulas retain their graph structure.
    expr_000: Expr = BinOp(variables[4650], '*', constants[4686])
    expr_001: Expr = BinOp(constants[4684], '-', variables[4650])
    expr_002: Expr = BinOp(variables[4660], '*', constants[4682])
    expr_003: Expr = BinOp(constants[4680], '-', variables[4660])
    expr_004: Expr = BinOp(expr_003, '*', variables[4640])
    expr_005: Expr = BinOp(expr_002, '+', expr_004)
    expr_006: Expr = Func(expr_005, 'heaviside')
    expr_007: Expr = UnOp('-', expr_005)
    expr_008: Expr = Func(expr_007, 'heaviside')
    expr_009: Expr = BinOp(expr_006, '+', expr_008)
    expr_010: Expr = BinOp(expr_009, '*', expr_005)
    expr_011: Expr = BinOp(constants[4671], '-', expr_009)
    expr_012: Expr = BinOp(expr_011, '*', constants[4669])
    expr_013: Expr = BinOp(expr_010, '+', expr_012)
    expr_014: Expr = BinOp(variables[4521], '/', expr_013)
    expr_015: Expr = BinOp(expr_001, '*', expr_014)
    expr_016: Expr = BinOp(expr_000, '+', expr_015)
    expr_017: Expr = BinOp(variables[4507], '-', expr_016)
    block: Block = Block(name='1/K', uid=4490,
        algebraic_vars=list((variables[4507],)),
        in_vars=list((variables[4521],)),
        out_vars=list((variables[4507],)),
        algebraic_eqs=list((expr_017,)),
        event_dict=dict(((variables[4640], variables[4500]),)),
        mode_dict=dict(((variables[4660], constants[4662]), (variables[4650], constants[4661]))),
        procedural_logic=procedural_logic_from_dict(list((dict((('logic_type', 'fixed_sample'), ('name', 'Multiply 1/K__proc_selfix_const_0'), ('output_var_name', 'Multiply 1/K__proc_selfix_const_0'), ('output_var_uid', 4660), ('condition_expr', dict((('kind', 'Expr'), ('expr', dict((('type', 'BinOp'), ('op', '*'), ('left', dict((('type', 'Func'), ('op', 'heaviside'), ('arg', dict((('type', 'BinOp'), ('op', '+'), ('left', dict((('type', 'BinOp'), ('op', '-'), ('left', dict((('type', 'Var'), ('name', 'Multiply 1/K__K'), ('uid', 4640), ('non_mutable_uid', 4640), ('reference', None), ('network_conn', False), ('shared_reference', None), ('base_var', 'None')))), ('right', dict((('type', 'Const'), ('value', 0.0), ('uid', 4656)))), ('uid', 4659)))), ('right', dict((('type', 'Const'), ('value', 1e-06), ('uid', 4654)))), ('uid', 4658)))), ('uid', 4657)))), ('right', dict((('type', 'Func'), ('op', 'heaviside'), ('arg', dict((('type', 'BinOp'), ('op', '+'), ('left', dict((('type', 'BinOp'), ('op', '-'), ('left', dict((('type', 'Const'), ('value', 0.0), ('uid', 4656)))), ('right', dict((('type', 'Var'), ('name', 'Multiply 1/K__K'), ('uid', 4640), ('non_mutable_uid', 4640), ('reference', None), ('network_conn', False), ('shared_reference', None), ('base_var', 'None')))), ('uid', 4655)))), ('right', dict((('type', 'Const'), ('value', 1e-06), ('uid', 4654)))), ('uid', 4653)))), ('uid', 4652)))), ('uid', 4651))))))))), dict((('logic_type', 'fixed_sample'), ('name', 'Multiply 1/K__proc_selfix_1'), ('output_var_name', 'Multiply 1/K__proc_selfix_1'), ('output_var_uid', 4650), ('condition_expr', dict((('kind', 'Expr'), ('expr', dict((('type', 'BinOp'), ('op', '*'), ('left', dict((('type', 'Func'), ('op', 'heaviside'), ('arg', dict((('type', 'BinOp'), ('op', '+'), ('left', dict((('type', 'BinOp'), ('op', '-'), ('left', dict((('type', 'Var'), ('name', 'Multiply 1/K__K'), ('uid', 4640), ('non_mutable_uid', 4640), ('reference', None), ('network_conn', False), ('shared_reference', None), ('base_var', 'None')))), ('right', dict((('type', 'Const'), ('value', 0.0), ('uid', 4646)))), ('uid', 4649)))), ('right', dict((('type', 'Const'), ('value', 1e-06), ('uid', 4644)))), ('uid', 4648)))), ('uid', 4647)))), ('right', dict((('type', 'Func'), ('op', 'heaviside'), ('arg', dict((('type', 'BinOp'), ('op', '+'), ('left', dict((('type', 'BinOp'), ('op', '-'), ('left', dict((('type', 'Const'), ('value', 0.0), ('uid', 4646)))), ('right', dict((('type', 'Var'), ('name', 'Multiply 1/K__K'), ('uid', 4640), ('non_mutable_uid', 4640), ('reference', None), ('network_conn', False), ('shared_reference', None), ('base_var', 'None')))), ('uid', 4645)))), ('right', dict((('type', 'Const'), ('value', 1e-06), ('uid', 4644)))), ('uid', 4643)))), ('uid', 4642)))), ('uid', 4641))))))))))), var_factory=factory))
    return block


def _build_block_c_196(factory: VarFactory, blocks: dict[int, Block]) -> Block:
    """Construct C.

    :param factory: Circuit-wide symbolic namespace.
    :param blocks: Already constructed children indexed by stable identity.
    :return: Complete block with its original equations and initialization.
    """
    variables: dict[int, Var] = factory.get_vars_dict()
    constants: dict[int, Const] = factory.get_const_dict()
    derivatives: dict[int, Var] = factory.get_diff_var_dict()
    # Reuse expression objects so shared formulas retain their graph structure.
    expr_000: Expr = BinOp(variables[4562], '-', variables[4638])
    block: Block = Block(name='C', uid=4489,
        algebraic_vars=list((variables[4562],)),
        out_vars=list((variables[4562],)),
        algebraic_eqs=list((expr_000,)),
        event_dict=dict(((variables[4638], constants[4637]),)))
    return block


def _build_block_c_197(factory: VarFactory, blocks: dict[int, Block]) -> Block:
    """Construct C.

    :param factory: Circuit-wide symbolic namespace.
    :param blocks: Already constructed children indexed by stable identity.
    :return: Complete block with its original equations and initialization.
    """
    variables: dict[int, Var] = factory.get_vars_dict()
    constants: dict[int, Const] = factory.get_const_dict()
    derivatives: dict[int, Var] = factory.get_diff_var_dict()
    # Reuse expression objects so shared formulas retain their graph structure.
    expr_000: Expr = BinOp(variables[4522], '-', variables[4635])
    block: Block = Block(name='C', uid=4488,
        algebraic_vars=list((variables[4522],)),
        out_vars=list((variables[4522],)),
        algebraic_eqs=list((expr_000,)),
        event_dict=dict(((variables[4635], variables[4504]),)))
    return block


def _build_block_frt_198(factory: VarFactory, blocks: dict[int, Block]) -> Block:
    """Construct FRT.

    :param factory: Circuit-wide symbolic namespace.
    :param blocks: Already constructed children indexed by stable identity.
    :return: Complete block with its original equations and initialization.
    """
    variables: dict[int, Var] = factory.get_vars_dict()
    constants: dict[int, Const] = factory.get_const_dict()
    derivatives: dict[int, Var] = factory.get_diff_var_dict()
    # Reuse expression objects so shared formulas retain their graph structure.
    expr_000: Expr = BinOp(variables[4521], '-', constants[4633])
    expr_001: Expr = Func(expr_000, 'abs')
    expr_002: Expr = BinOp(variables[4614], '*', expr_001)
    expr_003: Expr = BinOp(constants[4629], '-', variables[4614])
    expr_004: Expr = BinOp(expr_003, '*', constants[4627])
    expr_005: Expr = BinOp(expr_002, '+', expr_004)
    expr_006: Expr = BinOp(variables[4594], '-', expr_005)
    expr_007: Expr = BinOp(variables[4477], '-', constants[4623])
    expr_008: Expr = BinOp(variables[4602], '-', expr_007)
    expr_009: Expr = BinOp(variables[4477], '-', variables[4599])
    block: Block = Block(name='FRT', uid=4487,
        state_vars=list((variables[4589],)),
        algebraic_vars=list((variables[4594], variables[4602], variables[4477])),
        diff_vars=list((derivatives[4619],)),
        in_vars=list((variables[4521],)),
        out_vars=list((variables[4477],)),
        state_eqs=list((constants[4634],)),
        algebraic_eqs=list((expr_006, expr_008, expr_009)),
        init_eqs=dict(((variables[4477], constants[4618]), (variables[4589], constants[4617]))),
        event_dict=dict(((variables[4583], variables[4496]), (variables[4582], variables[4494]), (variables[4581], variables[4492]))),
        mode_dict=dict(((variables[4614], constants[4616]), (variables[4599], constants[4615]))),
        procedural_logic=procedural_logic_from_dict(list((dict((('logic_type', 'sampled_value'), ('name', 'FRT__proc_select_0'), ('output_var_name', 'FRT__proc_select_0'), ('output_var_uid', 4614), ('source_expr', dict((('kind', 'Expr'), ('expr', dict((('type', 'Func'), ('op', 'heaviside'), ('arg', dict((('type', 'BinOp'), ('op', '-'), ('left', dict((('type', 'BinOp'), ('op', '-'), ('left', dict((('type', 'Func'), ('op', 'heaviside'), ('arg', dict((('type', 'BinOp'), ('op', '-'), ('left', dict((('type', 'BinOp'), ('op', '-'), ('left', dict((('type', 'Var'), ('name', 'glob_time'), ('uid', 4613), ('non_mutable_uid', 4613), ('reference', None), ('network_conn', False), ('shared_reference', None), ('base_var', 'None')))), ('right', dict((('type', 'Const'), ('value', 0.5), ('uid', 4612)))), ('uid', 4611)))), ('right', dict((('type', 'Const'), ('value', 1e-06), ('uid', 4610)))), ('uid', 4609)))), ('uid', 4608)))), ('right', dict((('type', 'Const'), ('value', 0.5), ('uid', 4607)))), ('uid', 4606)))), ('right', dict((('type', 'Const'), ('value', 1e-06), ('uid', 4605)))), ('uid', 4604)))), ('uid', 4603))))))))), dict((('logic_type', 'reset_on_rising_edge'), ('name', 'FRT__x_event'), ('target_var_name', 'FRT__x'), ('target_var_uid', 4589), ('accepted_boundary_only', True), ('forced_event_time', None), ('reset_expr', dict((('kind', 'Comparison'), ('lhs', dict((('type', 'Var'), ('name', 'FRT__reset_timer'), ('uid', 4602), ('non_mutable_uid', 4602), ('reference', None), ('network_conn', False), ('shared_reference', None), ('base_var', 'None')))), ('op', '>'), ('rhs', dict((('type', 'Const'), ('value', 0.0), ('uid', 4601), ('kind', 'float')))), ('rhs_is_expr', True)))), ('value_expr', dict((('kind', 'Expr'), ('expr', dict((('type', 'Const'), ('value', 0.0), ('uid', 4600), ('kind', 'float'))))))), ('guard_expr', None), ('delay_expr', None), ('ramp_expr', None))), dict((('logic_type', 'flipflop'), ('name', 'FRT__proc_flipflop_1'), ('output_var_name', 'FRT__proc_flipflop_1'), ('output_var_uid', 4599), ('set_expr', dict((('kind', 'Expr'), ('expr', dict((('type', 'Func'), ('op', 'heaviside'), ('arg', dict((('type', 'BinOp'), ('op', '-'), ('left', dict((('type', 'BinOp'), ('op', '-'), ('left', dict((('type', 'Var'), ('name', 'FRT__V3'), ('uid', 4594), ('non_mutable_uid', 4594), ('reference', None), ('network_conn', False), ('shared_reference', None), ('base_var', 'None')))), ('right', dict((('type', 'Var'), ('name', 'FRT__FRT_On'), ('uid', 4583), ('non_mutable_uid', 4583), ('reference', None), ('network_conn', False), ('shared_reference', None), ('base_var', 'None')))), ('uid', 4598)))), ('right', dict((('type', 'Const'), ('value', 1e-06), ('uid', 4597)))), ('uid', 4596)))), ('uid', 4595))))))), ('reset_expr', dict((('kind', 'Expr'), ('expr', dict((('type', 'BinOp'), ('op', '*'), ('left', dict((('type', 'Func'), ('op', 'heaviside'), ('arg', dict((('type', 'BinOp'), ('op', '-'), ('left', dict((('type', 'BinOp'), ('op', '-'), ('left', dict((('type', 'Var'), ('name', 'FRT__FRT_Off'), ('uid', 4582), ('non_mutable_uid', 4582), ('reference', None), ('network_conn', False), ('shared_reference', None), ('base_var', 'None')))), ('right', dict((('type', 'Var'), ('name', 'FRT__V3'), ('uid', 4594), ('non_mutable_uid', 4594), ('reference', None), ('network_conn', False), ('shared_reference', None), ('base_var', 'None')))), ('uid', 4593)))), ('right', dict((('type', 'Const'), ('value', 1e-06), ('uid', 4592)))), ('uid', 4591)))), ('uid', 4590)))), ('right', dict((('type', 'Func'), ('op', 'heaviside'), ('arg', dict((('type', 'BinOp'), ('op', '-'), ('left', dict((('type', 'BinOp'), ('op', '-'), ('left', dict((('type', 'Var'), ('name', 'FRT__x'), ('uid', 4589), ('non_mutable_uid', 4589), ('reference', None), ('network_conn', False), ('shared_reference', None), ('base_var', 'None')))), ('right', dict((('type', 'Var'), ('name', 'FRT__FRT_Time'), ('uid', 4581), ('non_mutable_uid', 4581), ('reference', None), ('network_conn', False), ('shared_reference', None), ('base_var', 'None')))), ('uid', 4588)))), ('right', dict((('type', 'Const'), ('value', 1e-06), ('uid', 4587)))), ('uid', 4586)))), ('uid', 4585)))), ('uid', 4584))))))))))), var_factory=factory))
    return block


def _build_block_k_199(factory: VarFactory, blocks: dict[int, Block]) -> Block:
    """Construct K.

    :param factory: Circuit-wide symbolic namespace.
    :param blocks: Already constructed children indexed by stable identity.
    :return: Complete block with its original equations and initialization.
    """
    variables: dict[int, Var] = factory.get_vars_dict()
    constants: dict[int, Const] = factory.get_const_dict()
    derivatives: dict[int, Var] = factory.get_diff_var_dict()
    # Reuse expression objects so shared formulas retain their graph structure.
    expr_000: Expr = BinOp(variables[4578], '*', variables[4520])
    expr_001: Expr = BinOp(variables[4508], '-', expr_000)
    block: Block = Block(name='K', uid=4486,
        algebraic_vars=list((variables[4508],)),
        in_vars=list((variables[4520],)),
        out_vars=list((variables[4508],)),
        algebraic_eqs=list((expr_001,)),
        event_dict=dict(((variables[4578], variables[4502]),)))
    return block


def _build_block_k1_k2_200(factory: VarFactory, blocks: dict[int, Block]) -> Block:
    """Construct K1/K2.

    :param factory: Circuit-wide symbolic namespace.
    :param blocks: Already constructed children indexed by stable identity.
    :return: Complete block with its original equations and initialization.
    """
    variables: dict[int, Var] = factory.get_vars_dict()
    constants: dict[int, Const] = factory.get_const_dict()
    derivatives: dict[int, Var] = factory.get_diff_var_dict()
    # Reuse expression objects so shared formulas retain their graph structure.
    expr_000: Expr = Func(variables[4563], 'heaviside')
    expr_001: Expr = UnOp('-', variables[4563])
    expr_002: Expr = Func(expr_001, 'heaviside')
    expr_003: Expr = BinOp(expr_000, '+', expr_002)
    expr_004: Expr = BinOp(expr_003, '*', variables[4563])
    expr_005: Expr = BinOp(constants[4572], '-', expr_003)
    expr_006: Expr = BinOp(expr_005, '*', constants[4570])
    expr_007: Expr = BinOp(expr_004, '+', expr_006)
    expr_008: Expr = BinOp(variables[4564], '/', expr_007)
    expr_009: Expr = BinOp(expr_008, '*', variables[4562])
    expr_010: Expr = BinOp(variables[4506], '-', expr_009)
    block: Block = Block(name='K1/K2', uid=4485,
        algebraic_vars=list((variables[4506],)),
        in_vars=list((variables[4562],)),
        out_vars=list((variables[4506],)),
        algebraic_eqs=list((expr_010,)),
        event_dict=dict(((variables[4564], variables[4500]), (variables[4563], variables[4498]))))
    return block


def _build_block_limit_201(factory: VarFactory, blocks: dict[int, Block]) -> Block:
    """Construct Limit.

    :param factory: Circuit-wide symbolic namespace.
    :param blocks: Already constructed children indexed by stable identity.
    :return: Complete block with its original equations and initialization.
    """
    variables: dict[int, Var] = factory.get_vars_dict()
    constants: dict[int, Const] = factory.get_const_dict()
    derivatives: dict[int, Var] = factory.get_diff_var_dict()
    # Reuse expression objects so shared formulas retain their graph structure.
    expr_000: Expr = BinOp(variables[4544], '*', variables[4537])
    expr_001: Expr = BinOp(constants[4560], '-', variables[4544])
    expr_002: Expr = BinOp(variables[4505], '-', variables[4536])
    expr_003: Expr = BinOp(variables[4505], '-', variables[4536])
    expr_004: Expr = Func(expr_003, 'heaviside')
    expr_005: Expr = BinOp(expr_002, '*', expr_004)
    expr_006: Expr = BinOp(variables[4536], '+', expr_005)
    expr_007: Expr = BinOp(variables[4505], '-', variables[4537])
    expr_008: Expr = BinOp(variables[4505], '-', variables[4537])
    expr_009: Expr = Func(expr_008, 'heaviside')
    expr_010: Expr = BinOp(expr_007, '*', expr_009)
    expr_011: Expr = BinOp(expr_006, '-', expr_010)
    expr_012: Expr = BinOp(expr_001, '*', expr_011)
    expr_013: Expr = BinOp(expr_000, '+', expr_012)
    expr_014: Expr = BinOp(variables[4478], '-', expr_013)
    block: Block = Block(name='Limit', uid=4484,
        algebraic_vars=list((variables[4478],)),
        in_vars=list((variables[4505], variables[4537], variables[4536])),
        out_vars=list((variables[4478],)),
        algebraic_eqs=list((expr_014,)),
        event_dict=dict(((variables[4536], constants[4539]), (variables[4537], constants[4538]))),
        mode_dict=dict(((variables[4544], constants[4545]),)),
        procedural_logic=procedural_logic_from_dict(list((dict((('logic_type', 'fixed_sample'), ('name', 'Limit [p;p]__proc_selfix_0'), ('output_var_name', 'Limit [p;p]__proc_selfix_0'), ('output_var_uid', 4544), ('condition_expr', dict((('kind', 'Expr'), ('expr', dict((('type', 'Func'), ('op', 'heaviside'), ('arg', dict((('type', 'BinOp'), ('op', '+'), ('left', dict((('type', 'BinOp'), ('op', '-'), ('left', dict((('type', 'Var'), ('name', 'Limit [p;p]__y_min'), ('uid', 4536), ('non_mutable_uid', 4536), ('reference', None), ('network_conn', False), ('shared_reference', None), ('base_var', 'None')))), ('right', dict((('type', 'Var'), ('name', 'Limit [p;p]__y_max'), ('uid', 4537), ('non_mutable_uid', 4537), ('reference', None), ('network_conn', False), ('shared_reference', None), ('base_var', 'None')))), ('uid', 4543)))), ('right', dict((('type', 'Const'), ('value', 1e-06), ('uid', 4542)))), ('uid', 4541)))), ('uid', 4540))))))))),)), var_factory=factory))
    return block


def _build_block_mag_202(factory: VarFactory, blocks: dict[int, Block]) -> Block:
    """Construct MAG.

    :param factory: Circuit-wide symbolic namespace.
    :param blocks: Already constructed children indexed by stable identity.
    :return: Complete block with its original equations and initialization.
    """
    variables: dict[int, Var] = factory.get_vars_dict()
    constants: dict[int, Const] = factory.get_const_dict()
    derivatives: dict[int, Var] = factory.get_diff_var_dict()
    # Reuse expression objects so shared formulas retain their graph structure.
    expr_000: Expr = BinOp(variables[4480], '*', variables[4480])
    expr_001: Expr = BinOp(variables[4479], '*', variables[4479])
    expr_002: Expr = BinOp(expr_000, '+', expr_001)
    expr_003: Expr = Func(expr_002, 'sqrt')
    expr_004: Expr = BinOp(variables[4521], '-', expr_003)
    block: Block = Block(name='MAG', uid=4483,
        algebraic_vars=list((variables[4521],)),
        in_vars=list((variables[4480], variables[4479])),
        out_vars=list((variables[4521],)),
        algebraic_eqs=list((expr_004,)))
    return block


def _build_block_summation_point_203(factory: VarFactory, blocks: dict[int, Block]) -> Block:
    """Construct Summation Point.

    :param factory: Circuit-wide symbolic namespace.
    :param blocks: Already constructed children indexed by stable identity.
    :return: Complete block with its original equations and initialization.
    """
    variables: dict[int, Var] = factory.get_vars_dict()
    constants: dict[int, Const] = factory.get_const_dict()
    derivatives: dict[int, Var] = factory.get_diff_var_dict()
    # Reuse expression objects so shared formulas retain their graph structure.
    expr_000: Expr = BinOp(constants[4529], '*', variables[4522])
    expr_001: Expr = BinOp(constants[4530], '+', expr_000)
    expr_002: Expr = BinOp(constants[4526], '*', variables[4521])
    expr_003: Expr = BinOp(expr_001, '+', expr_002)
    expr_004: Expr = BinOp(variables[4520], '-', expr_003)
    block: Block = Block(name='Summation Point', uid=4482,
        algebraic_vars=list((variables[4520],)),
        in_vars=list((variables[4522], variables[4521])),
        out_vars=list((variables[4520],)),
        algebraic_eqs=list((expr_004,)))
    return block


def _build_block_summation_point_1_204(factory: VarFactory, blocks: dict[int, Block]) -> Block:
    """Construct Summation Point(1).

    :param factory: Circuit-wide symbolic namespace.
    :param blocks: Already constructed children indexed by stable identity.
    :return: Complete block with its original equations and initialization.
    """
    variables: dict[int, Var] = factory.get_vars_dict()
    constants: dict[int, Const] = factory.get_const_dict()
    derivatives: dict[int, Var] = factory.get_diff_var_dict()
    # Reuse expression objects so shared formulas retain their graph structure.
    expr_000: Expr = BinOp(constants[4518], '*', variables[4508])
    expr_001: Expr = BinOp(constants[4519], '+', expr_000)
    expr_002: Expr = BinOp(constants[4515], '*', variables[4507])
    expr_003: Expr = BinOp(expr_001, '+', expr_002)
    expr_004: Expr = BinOp(constants[4512], '*', variables[4506])
    expr_005: Expr = BinOp(expr_003, '+', expr_004)
    expr_006: Expr = BinOp(variables[4505], '-', expr_005)
    block: Block = Block(name='Summation Point(1)', uid=4481,
        algebraic_vars=list((variables[4505],)),
        in_vars=list((variables[4508], variables[4507], variables[4506])),
        out_vars=list((variables[4505],)),
        algebraic_eqs=list((expr_006,)))
    return block


def _build_block_lv_volt_regulator_secondary_205(factory: VarFactory, blocks: dict[int, Block]) -> Block:
    """Construct LV Volt Regulator Secondary.

    :param factory: Circuit-wide symbolic namespace.
    :param blocks: Already constructed children indexed by stable identity.
    :return: Complete block with its original equations and initialization.
    """
    variables: dict[int, Var] = factory.get_vars_dict()
    constants: dict[int, Const] = factory.get_const_dict()
    derivatives: dict[int, Var] = factory.get_diff_var_dict()
    # Reuse expression objects so shared formulas retain their graph structure.
    block: Block = Block(name='LV Volt Regulator Secondary', uid=4195,
        in_vars=list((variables[4480], variables[4479])),
        out_vars=list((variables[4478], variables[4477])),
        event_dict=dict(((variables[4504], constants[4503]), (variables[4502], constants[4501]), (variables[4500], constants[4499]), (variables[4498], constants[4497]), (variables[4496], constants[4495]), (variables[4494], constants[4493]), (variables[4492], constants[4491]))),
        children=list((blocks[4490], blocks[4489], blocks[4488], blocks[4487], blocks[4486], blocks[4485], blocks[4484], blocks[4483], blocks[4482], blocks[4481])))
    return block


def _build_block_1_206(factory: VarFactory, blocks: dict[int, Block]) -> Block:
    """Construct -1.

    :param factory: Circuit-wide symbolic namespace.
    :param blocks: Already constructed children indexed by stable identity.
    :return: Complete block with its original equations and initialization.
    """
    variables: dict[int, Var] = factory.get_vars_dict()
    constants: dict[int, Const] = factory.get_const_dict()
    derivatives: dict[int, Var] = factory.get_diff_var_dict()
    # Reuse expression objects so shared formulas retain their graph structure.
    expr_000: Expr = UnOp('-', variables[4431])
    expr_001: Expr = BinOp(variables[4468], '-', expr_000)
    block: Block = Block(name='-1', uid=4439,
        algebraic_vars=list((variables[4468],)),
        in_vars=list((variables[4431],)),
        out_vars=list((variables[4468],)),
        algebraic_eqs=list((expr_001,)))
    return block


def _build_block_multiplier_2_207(factory: VarFactory, blocks: dict[int, Block]) -> Block:
    """Construct Multiplier(2).

    :param factory: Circuit-wide symbolic namespace.
    :param blocks: Already constructed children indexed by stable identity.
    :return: Complete block with its original equations and initialization.
    """
    variables: dict[int, Var] = factory.get_vars_dict()
    constants: dict[int, Const] = factory.get_const_dict()
    derivatives: dict[int, Var] = factory.get_diff_var_dict()
    # Reuse expression objects so shared formulas retain their graph structure.
    expr_000: Expr = BinOp(variables[4429], '*', variables[4432])
    expr_001: Expr = BinOp(variables[4453], '-', expr_000)
    expr_002: Expr = BinOp(variables[4429], '*', variables[4432])
    block: Block = Block(name='Multiplier(2)', uid=4438,
        algebraic_vars=list((variables[4453],)),
        in_vars=list((variables[4429], variables[4432])),
        out_vars=list((variables[4453],)),
        algebraic_eqs=list((expr_001,)),
        post_init_seed_eqs=dict(((variables[4453], expr_002),)))
    return block


def _build_block_multiplier_3_208(factory: VarFactory, blocks: dict[int, Block]) -> Block:
    """Construct Multiplier(3).

    :param factory: Circuit-wide symbolic namespace.
    :param blocks: Already constructed children indexed by stable identity.
    :return: Complete block with its original equations and initialization.
    """
    variables: dict[int, Var] = factory.get_vars_dict()
    constants: dict[int, Const] = factory.get_const_dict()
    derivatives: dict[int, Var] = factory.get_diff_var_dict()
    # Reuse expression objects so shared formulas retain their graph structure.
    expr_000: Expr = BinOp(variables[4430], '*', variables[4468])
    expr_001: Expr = BinOp(variables[4452], '-', expr_000)
    expr_002: Expr = BinOp(variables[4430], '*', variables[4468])
    block: Block = Block(name='Multiplier(3)', uid=4437,
        algebraic_vars=list((variables[4452],)),
        in_vars=list((variables[4430], variables[4468])),
        out_vars=list((variables[4452],)),
        algebraic_eqs=list((expr_001,)),
        post_init_seed_eqs=dict(((variables[4452], expr_002),)))
    return block


def _build_block_multiplier_4_209(factory: VarFactory, blocks: dict[int, Block]) -> Block:
    """Construct Multiplier(4).

    :param factory: Circuit-wide symbolic namespace.
    :param blocks: Already constructed children indexed by stable identity.
    :return: Complete block with its original equations and initialization.
    """
    variables: dict[int, Var] = factory.get_vars_dict()
    constants: dict[int, Const] = factory.get_const_dict()
    derivatives: dict[int, Var] = factory.get_diff_var_dict()
    # Reuse expression objects so shared formulas retain their graph structure.
    expr_000: Expr = BinOp(variables[4430], '*', variables[4432])
    expr_001: Expr = BinOp(variables[4442], '-', expr_000)
    expr_002: Expr = BinOp(variables[4430], '*', variables[4432])
    block: Block = Block(name='Multiplier(4)', uid=4436,
        algebraic_vars=list((variables[4442],)),
        in_vars=list((variables[4430], variables[4432])),
        out_vars=list((variables[4442],)),
        algebraic_eqs=list((expr_001,)),
        post_init_seed_eqs=dict(((variables[4442], expr_002),)))
    return block


def _build_block_multiplier_5_210(factory: VarFactory, blocks: dict[int, Block]) -> Block:
    """Construct Multiplier(5).

    :param factory: Circuit-wide symbolic namespace.
    :param blocks: Already constructed children indexed by stable identity.
    :return: Complete block with its original equations and initialization.
    """
    variables: dict[int, Var] = factory.get_vars_dict()
    constants: dict[int, Const] = factory.get_const_dict()
    derivatives: dict[int, Var] = factory.get_diff_var_dict()
    # Reuse expression objects so shared formulas retain their graph structure.
    expr_000: Expr = BinOp(variables[4429], '*', variables[4431])
    expr_001: Expr = BinOp(variables[4443], '-', expr_000)
    expr_002: Expr = BinOp(variables[4429], '*', variables[4431])
    block: Block = Block(name='Multiplier(5)', uid=4435,
        algebraic_vars=list((variables[4443],)),
        in_vars=list((variables[4429], variables[4431])),
        out_vars=list((variables[4443],)),
        algebraic_eqs=list((expr_001,)),
        post_init_seed_eqs=dict(((variables[4443], expr_002),)))
    return block


def _build_block_summation_point_2_211(factory: VarFactory, blocks: dict[int, Block]) -> Block:
    """Construct Summation Point(2).

    :param factory: Circuit-wide symbolic namespace.
    :param blocks: Already constructed children indexed by stable identity.
    :return: Complete block with its original equations and initialization.
    """
    variables: dict[int, Var] = factory.get_vars_dict()
    constants: dict[int, Const] = factory.get_const_dict()
    derivatives: dict[int, Var] = factory.get_diff_var_dict()
    # Reuse expression objects so shared formulas retain their graph structure.
    expr_000: Expr = BinOp(constants[4460], '*', variables[4453])
    expr_001: Expr = BinOp(constants[4461], '+', expr_000)
    expr_002: Expr = BinOp(constants[4457], '*', variables[4452])
    expr_003: Expr = BinOp(expr_001, '+', expr_002)
    expr_004: Expr = BinOp(variables[4428], '-', expr_003)
    block: Block = Block(name='Summation Point(2)', uid=4434,
        algebraic_vars=list((variables[4428],)),
        in_vars=list((variables[4453], variables[4452])),
        out_vars=list((variables[4428],)),
        algebraic_eqs=list((expr_004,)))
    return block


def _build_block_summation_point_3_212(factory: VarFactory, blocks: dict[int, Block]) -> Block:
    """Construct Summation Point(3).

    :param factory: Circuit-wide symbolic namespace.
    :param blocks: Already constructed children indexed by stable identity.
    :return: Complete block with its original equations and initialization.
    """
    variables: dict[int, Var] = factory.get_vars_dict()
    constants: dict[int, Const] = factory.get_const_dict()
    derivatives: dict[int, Var] = factory.get_diff_var_dict()
    # Reuse expression objects so shared formulas retain their graph structure.
    expr_000: Expr = BinOp(constants[4450], '*', variables[4443])
    expr_001: Expr = BinOp(constants[4451], '+', expr_000)
    expr_002: Expr = BinOp(constants[4447], '*', variables[4442])
    expr_003: Expr = BinOp(expr_001, '+', expr_002)
    expr_004: Expr = BinOp(variables[4427], '-', expr_003)
    block: Block = Block(name='Summation Point(3)', uid=4433,
        algebraic_vars=list((variables[4427],)),
        in_vars=list((variables[4443], variables[4442])),
        out_vars=list((variables[4427],)),
        algebraic_eqs=list((expr_004,)))
    return block


def _build_block_dq_ab_pll_213(factory: VarFactory, blocks: dict[int, Block]) -> Block:
    """Construct dq->ab_PLL.

    :param factory: Circuit-wide symbolic namespace.
    :param blocks: Already constructed children indexed by stable identity.
    :return: Complete block with its original equations and initialization.
    """
    variables: dict[int, Var] = factory.get_vars_dict()
    constants: dict[int, Const] = factory.get_const_dict()
    derivatives: dict[int, Var] = factory.get_diff_var_dict()
    # Reuse expression objects so shared formulas retain their graph structure.
    block: Block = Block(name='dq->ab_PLL', uid=4192,
        in_vars=list((variables[4432], variables[4431], variables[4430], variables[4429])),
        out_vars=list((variables[4428], variables[4427])),
        init_eqs=dict(((variables[4432], constants[4441]), (variables[4431], constants[4440]))),
        children=list((blocks[4439], blocks[4438], blocks[4437], blocks[4436], blocks[4435], blocks[4434], blocks[4433])))
    return block


def _build_block_current_meter_1161_214(factory: VarFactory, blocks: dict[int, Block]) -> Block:
    """Construct Current meter 1161.

    :param factory: Circuit-wide symbolic namespace.
    :param blocks: Already constructed children indexed by stable identity.
    :return: Complete block with its original equations and initialization.
    """
    variables: dict[int, Var] = factory.get_vars_dict()
    constants: dict[int, Const] = factory.get_const_dict()
    derivatives: dict[int, Var] = factory.get_diff_var_dict()
    # Reuse expression objects so shared formulas retain their graph structure.
    expr_000: Expr = Func(variables[4349], 'cos')
    expr_001: Expr = BinOp(variables[4348], '*', expr_000)
    expr_002: Expr = BinOp(variables[4350], '*', expr_001)
    expr_003: Expr = Func(variables[4349], 'sin')
    expr_004: Expr = BinOp(variables[4348], '*', expr_003)
    expr_005: Expr = BinOp(variables[4347], '*', expr_004)
    expr_006: Expr = BinOp(expr_002, '+', expr_005)
    expr_007: Expr = BinOp(variables[4348], '*', variables[4348])
    expr_008: Expr = BinOp(expr_007, '+', constants[4371])
    expr_009: Expr = BinOp(expr_006, '/', expr_008)
    expr_010: Expr = BinOp(constants[4380], '*', expr_009)
    expr_011: Expr = BinOp(variables[4346], '-', expr_010)
    expr_012: Expr = Func(variables[4361], 'sin')
    expr_013: Expr = BinOp(variables[4356], '*', expr_012)
    expr_014: Expr = BinOp(variables[4366], '*', expr_013)
    expr_015: Expr = Func(variables[4361], 'cos')
    expr_016: Expr = BinOp(variables[4356], '*', expr_015)
    expr_017: Expr = BinOp(variables[4362], '*', expr_016)
    expr_018: Expr = BinOp(expr_014, '-', expr_017)
    expr_019: Expr = BinOp(variables[4356], '*', variables[4356])
    expr_020: Expr = BinOp(expr_019, '+', constants[4354])
    expr_021: Expr = BinOp(expr_018, '/', expr_020)
    expr_022: Expr = BinOp(constants[4367], '*', expr_021)
    expr_023: Expr = BinOp(variables[4345], '-', expr_022)
    expr_024: Expr = Func(variables[4349], 'cos')
    expr_025: Expr = BinOp(variables[4348], '*', expr_024)
    expr_026: Expr = BinOp(variables[4350], '*', expr_025)
    expr_027: Expr = Func(variables[4349], 'sin')
    expr_028: Expr = BinOp(variables[4348], '*', expr_027)
    expr_029: Expr = BinOp(variables[4347], '*', expr_028)
    expr_030: Expr = BinOp(expr_026, '+', expr_029)
    expr_031: Expr = BinOp(variables[4348], '*', variables[4348])
    expr_032: Expr = BinOp(expr_031, '+', constants[4371])
    expr_033: Expr = BinOp(expr_030, '/', expr_032)
    expr_034: Expr = BinOp(constants[4380], '*', expr_033)
    expr_035: Expr = Func(variables[4361], 'sin')
    expr_036: Expr = BinOp(variables[4356], '*', expr_035)
    expr_037: Expr = BinOp(variables[4366], '*', expr_036)
    expr_038: Expr = Func(variables[4361], 'cos')
    expr_039: Expr = BinOp(variables[4356], '*', expr_038)
    expr_040: Expr = BinOp(variables[4362], '*', expr_039)
    expr_041: Expr = BinOp(expr_037, '-', expr_040)
    expr_042: Expr = BinOp(variables[4356], '*', variables[4356])
    expr_043: Expr = BinOp(expr_042, '+', constants[4354])
    expr_044: Expr = BinOp(expr_041, '/', expr_043)
    expr_045: Expr = BinOp(constants[4367], '*', expr_044)
    expr_046: Expr = Func(variables[4349], 'cos')
    expr_047: Expr = BinOp(variables[4348], '*', expr_046)
    expr_048: Expr = BinOp(variables[4350], '*', expr_047)
    expr_049: Expr = Func(variables[4349], 'sin')
    expr_050: Expr = BinOp(variables[4348], '*', expr_049)
    expr_051: Expr = BinOp(variables[4347], '*', expr_050)
    expr_052: Expr = BinOp(expr_048, '+', expr_051)
    expr_053: Expr = BinOp(variables[4348], '*', variables[4348])
    expr_054: Expr = BinOp(expr_053, '+', constants[4371])
    expr_055: Expr = BinOp(expr_052, '/', expr_054)
    expr_056: Expr = BinOp(constants[4380], '*', expr_055)
    expr_057: Expr = Func(variables[4361], 'sin')
    expr_058: Expr = BinOp(variables[4356], '*', expr_057)
    expr_059: Expr = BinOp(variables[4366], '*', expr_058)
    expr_060: Expr = Func(variables[4361], 'cos')
    expr_061: Expr = BinOp(variables[4356], '*', expr_060)
    expr_062: Expr = BinOp(variables[4362], '*', expr_061)
    expr_063: Expr = BinOp(expr_059, '-', expr_062)
    expr_064: Expr = BinOp(variables[4356], '*', variables[4356])
    expr_065: Expr = BinOp(expr_064, '+', constants[4354])
    expr_066: Expr = BinOp(expr_063, '/', expr_065)
    expr_067: Expr = BinOp(constants[4367], '*', expr_066)
    block: Block = Block(name='Current meter 1161', uid=4210,
        algebraic_vars=list((variables[4346], variables[4345])),
        in_vars=list((variables[4350], variables[4349], variables[4348], variables[4347])),
        out_vars=list((variables[4346], variables[4345])),
        algebraic_eqs=list((expr_011, expr_023)),
        init_eqs=dict(((variables[4346], expr_034), (variables[4345], expr_045))),
        post_init_seed_eqs=dict(((variables[4346], expr_056), (variables[4345], expr_067))))
    return block


def _build_block_current_meter_1162_215(factory: VarFactory, blocks: dict[int, Block]) -> Block:
    """Construct Current meter 1162.

    :param factory: Circuit-wide symbolic namespace.
    :param blocks: Already constructed children indexed by stable identity.
    :return: Complete block with its original equations and initialization.
    """
    variables: dict[int, Var] = factory.get_vars_dict()
    constants: dict[int, Const] = factory.get_const_dict()
    derivatives: dict[int, Var] = factory.get_diff_var_dict()
    # Reuse expression objects so shared formulas retain their graph structure.
    expr_000: Expr = Func(variables[4268], 'cos')
    expr_001: Expr = BinOp(variables[4267], '*', expr_000)
    expr_002: Expr = BinOp(variables[4266], '*', expr_001)
    expr_003: Expr = Func(variables[4268], 'sin')
    expr_004: Expr = BinOp(variables[4267], '*', expr_003)
    expr_005: Expr = BinOp(variables[4265], '*', expr_004)
    expr_006: Expr = BinOp(expr_002, '+', expr_005)
    expr_007: Expr = BinOp(variables[4267], '*', variables[4267])
    expr_008: Expr = BinOp(expr_007, '+', constants[4289])
    expr_009: Expr = BinOp(expr_006, '/', expr_008)
    expr_010: Expr = BinOp(constants[4298], '*', expr_009)
    expr_011: Expr = BinOp(variables[4264], '-', expr_010)
    expr_012: Expr = Func(variables[4279], 'sin')
    expr_013: Expr = BinOp(variables[4274], '*', expr_012)
    expr_014: Expr = BinOp(variables[4284], '*', expr_013)
    expr_015: Expr = Func(variables[4279], 'cos')
    expr_016: Expr = BinOp(variables[4274], '*', expr_015)
    expr_017: Expr = BinOp(variables[4280], '*', expr_016)
    expr_018: Expr = BinOp(expr_014, '-', expr_017)
    expr_019: Expr = BinOp(variables[4274], '*', variables[4274])
    expr_020: Expr = BinOp(expr_019, '+', constants[4272])
    expr_021: Expr = BinOp(expr_018, '/', expr_020)
    expr_022: Expr = BinOp(constants[4285], '*', expr_021)
    expr_023: Expr = BinOp(variables[4263], '-', expr_022)
    expr_024: Expr = Func(variables[4268], 'cos')
    expr_025: Expr = BinOp(variables[4267], '*', expr_024)
    expr_026: Expr = BinOp(variables[4266], '*', expr_025)
    expr_027: Expr = Func(variables[4268], 'sin')
    expr_028: Expr = BinOp(variables[4267], '*', expr_027)
    expr_029: Expr = BinOp(variables[4265], '*', expr_028)
    expr_030: Expr = BinOp(expr_026, '+', expr_029)
    expr_031: Expr = BinOp(variables[4267], '*', variables[4267])
    expr_032: Expr = BinOp(expr_031, '+', constants[4289])
    expr_033: Expr = BinOp(expr_030, '/', expr_032)
    expr_034: Expr = BinOp(constants[4298], '*', expr_033)
    expr_035: Expr = Func(variables[4279], 'sin')
    expr_036: Expr = BinOp(variables[4274], '*', expr_035)
    expr_037: Expr = BinOp(variables[4284], '*', expr_036)
    expr_038: Expr = Func(variables[4279], 'cos')
    expr_039: Expr = BinOp(variables[4274], '*', expr_038)
    expr_040: Expr = BinOp(variables[4280], '*', expr_039)
    expr_041: Expr = BinOp(expr_037, '-', expr_040)
    expr_042: Expr = BinOp(variables[4274], '*', variables[4274])
    expr_043: Expr = BinOp(expr_042, '+', constants[4272])
    expr_044: Expr = BinOp(expr_041, '/', expr_043)
    expr_045: Expr = BinOp(constants[4285], '*', expr_044)
    expr_046: Expr = Func(variables[4268], 'cos')
    expr_047: Expr = BinOp(variables[4267], '*', expr_046)
    expr_048: Expr = BinOp(variables[4266], '*', expr_047)
    expr_049: Expr = Func(variables[4268], 'sin')
    expr_050: Expr = BinOp(variables[4267], '*', expr_049)
    expr_051: Expr = BinOp(variables[4265], '*', expr_050)
    expr_052: Expr = BinOp(expr_048, '+', expr_051)
    expr_053: Expr = BinOp(variables[4267], '*', variables[4267])
    expr_054: Expr = BinOp(expr_053, '+', constants[4289])
    expr_055: Expr = BinOp(expr_052, '/', expr_054)
    expr_056: Expr = BinOp(constants[4298], '*', expr_055)
    expr_057: Expr = Func(variables[4279], 'sin')
    expr_058: Expr = BinOp(variables[4274], '*', expr_057)
    expr_059: Expr = BinOp(variables[4284], '*', expr_058)
    expr_060: Expr = Func(variables[4279], 'cos')
    expr_061: Expr = BinOp(variables[4274], '*', expr_060)
    expr_062: Expr = BinOp(variables[4280], '*', expr_061)
    expr_063: Expr = BinOp(expr_059, '-', expr_062)
    expr_064: Expr = BinOp(variables[4274], '*', variables[4274])
    expr_065: Expr = BinOp(expr_064, '+', constants[4272])
    expr_066: Expr = BinOp(expr_063, '/', expr_065)
    expr_067: Expr = BinOp(constants[4285], '*', expr_066)
    block: Block = Block(name='Current meter 1162', uid=4209,
        algebraic_vars=list((variables[4264], variables[4263])),
        in_vars=list((variables[4268], variables[4267], variables[4266], variables[4265])),
        out_vars=list((variables[4264], variables[4263])),
        algebraic_eqs=list((expr_011, expr_023)),
        init_eqs=dict(((variables[4264], expr_034), (variables[4263], expr_045))),
        post_init_seed_eqs=dict(((variables[4264], expr_056), (variables[4263], expr_067))))
    return block


def _build_block_voltage_meter_1193_216(factory: VarFactory, blocks: dict[int, Block]) -> Block:
    """Construct Voltage meter 1193.

    :param factory: Circuit-wide symbolic namespace.
    :param blocks: Already constructed children indexed by stable identity.
    :return: Complete block with its original equations and initialization.
    """
    variables: dict[int, Var] = factory.get_vars_dict()
    constants: dict[int, Const] = factory.get_const_dict()
    derivatives: dict[int, Var] = factory.get_diff_var_dict()
    # Reuse expression objects so shared formulas retain their graph structure.
    expr_000: Expr = Func(variables[4246], 'cos')
    expr_001: Expr = BinOp(variables[4245], '*', expr_000)
    expr_002: Expr = BinOp(variables[4244], '-', expr_001)
    expr_003: Expr = Func(variables[4249], 'sin')
    expr_004: Expr = BinOp(variables[4250], '*', expr_003)
    expr_005: Expr = BinOp(variables[4243], '-', expr_004)
    expr_006: Expr = Func(variables[4246], 'cos')
    expr_007: Expr = BinOp(variables[4245], '*', expr_006)
    expr_008: Expr = Func(variables[4249], 'sin')
    expr_009: Expr = BinOp(variables[4250], '*', expr_008)
    expr_010: Expr = Func(variables[4246], 'cos')
    expr_011: Expr = BinOp(variables[4245], '*', expr_010)
    expr_012: Expr = Func(variables[4249], 'sin')
    expr_013: Expr = BinOp(variables[4250], '*', expr_012)
    block: Block = Block(name='Voltage meter 1193', uid=4208,
        algebraic_vars=list((variables[4244], variables[4243])),
        in_vars=list((variables[4246], variables[4245])),
        out_vars=list((variables[4244], variables[4243])),
        algebraic_eqs=list((expr_002, expr_005)),
        init_eqs=dict(((variables[4244], expr_007), (variables[4243], expr_009))),
        post_init_seed_eqs=dict(((variables[4244], expr_011), (variables[4243], expr_013))))
    return block


def _build_block_voltage_meter_1194_217(factory: VarFactory, blocks: dict[int, Block]) -> Block:
    """Construct Voltage meter 1194.

    :param factory: Circuit-wide symbolic namespace.
    :param blocks: Already constructed children indexed by stable identity.
    :return: Complete block with its original equations and initialization.
    """
    variables: dict[int, Var] = factory.get_vars_dict()
    constants: dict[int, Const] = factory.get_const_dict()
    derivatives: dict[int, Var] = factory.get_diff_var_dict()
    # Reuse expression objects so shared formulas retain their graph structure.
    expr_000: Expr = Func(variables[4225], 'cos')
    expr_001: Expr = BinOp(variables[4226], '*', expr_000)
    expr_002: Expr = BinOp(variables[4224], '-', expr_001)
    expr_003: Expr = Func(variables[4229], 'sin')
    expr_004: Expr = BinOp(variables[4230], '*', expr_003)
    expr_005: Expr = BinOp(variables[4223], '-', expr_004)
    expr_006: Expr = Func(variables[4225], 'cos')
    expr_007: Expr = BinOp(variables[4226], '*', expr_006)
    expr_008: Expr = Func(variables[4229], 'sin')
    expr_009: Expr = BinOp(variables[4230], '*', expr_008)
    expr_010: Expr = Func(variables[4225], 'cos')
    expr_011: Expr = BinOp(variables[4226], '*', expr_010)
    expr_012: Expr = Func(variables[4229], 'sin')
    expr_013: Expr = BinOp(variables[4230], '*', expr_012)
    block: Block = Block(name='Voltage meter 1194', uid=4207,
        algebraic_vars=list((variables[4224], variables[4223])),
        in_vars=list((variables[4226], variables[4225])),
        out_vars=list((variables[4224], variables[4223])),
        algebraic_eqs=list((expr_002, expr_005)),
        init_eqs=dict(((variables[4224], expr_007), (variables[4223], expr_009))),
        post_init_seed_eqs=dict(((variables[4224], expr_011), (variables[4223], expr_013))))
    return block


def _build_block_rms_gsc_218(factory: VarFactory, blocks: dict[int, Block]) -> Block:
    """Construct RMS / GSC.

    :param factory: Circuit-wide symbolic namespace.
    :param blocks: Already constructed children indexed by stable identity.
    :return: Complete block with its original equations and initialization.
    """
    variables: dict[int, Var] = factory.get_vars_dict()
    constants: dict[int, Const] = factory.get_const_dict()
    derivatives: dict[int, Var] = factory.get_diff_var_dict()
    # Reuse expression objects so shared formulas retain their graph structure.
    block: Block = Block(name='RMS / GSC', uid=4222,
        in_vars=list((variables[4221], variables[4220])),
        out_vars=list((variables[4219], variables[4218], variables[4217], variables[4216], variables[4215], variables[4214], variables[4213], variables[4212])),
        external_mapping=dict(((enums.VarPowerFlowReferenceType.Vm, variables[4221]), (enums.VarPowerFlowReferenceType.Va, variables[4220]), (enums.VarPowerFlowReferenceType.P, variables[4219]), (enums.VarPowerFlowReferenceType.Q, variables[4218]))),
        children=list((blocks[4211], blocks[4193], blocks[4204], blocks[4205], blocks[4196], blocks[4206], blocks[4203], blocks[4194], blocks[4198], blocks[4202], blocks[4201], blocks[4200], blocks[4199], blocks[4197], blocks[4195], blocks[4192], blocks[4210], blocks[4209], blocks[4208], blocks[4207])))
    block.diagram.parse(dict((('status', None), ('nodes_data', dict((('4211', dict((('name', 'RMS / GSC control'), ('x', 0.0), ('y', 0.0), ('tpe', 'TEMPLATE'), ('device_uid', 4211), ('api_object_name', ''), ('state_ins', 0), ('state_outs', list(())), ('algeb_ins', 0), ('algeb_outs', list(())), ('color', '#f5fdff')))), ('4193', dict((('name', 'PLL_Uq'), ('x', 260.0), ('y', 0.0), ('tpe', 'TEMPLATE'), ('device_uid', 4193), ('api_object_name', ''), ('state_ins', 0), ('state_outs', list(())), ('algeb_ins', 0), ('algeb_outs', list(())), ('color', '#f5fdff')))), ('4204', dict((('name', 'alphabeta2dqpn'), ('x', 520.0), ('y', 0.0), ('tpe', 'TEMPLATE'), ('device_uid', 4204), ('api_object_name', ''), ('state_ins', 0), ('state_outs', list(())), ('algeb_ins', 0), ('algeb_outs', list(())), ('color', '#f5fdff')))), ('4205', dict((('name', 'alphabeta2dqpn'), ('x', 780.0), ('y', 0.0), ('tpe', 'TEMPLATE'), ('device_uid', 4205), ('api_object_name', ''), ('state_ins', 0), ('state_outs', list(())), ('algeb_ins', 0), ('algeb_outs', list(())), ('color', '#f5fdff')))), ('4196', dict((('name', 'alphabeta2dqpn'), ('x', 0.0), ('y', 180.0), ('tpe', 'TEMPLATE'), ('device_uid', 4196), ('api_object_name', ''), ('state_ins', 0), ('state_outs', list(())), ('algeb_ins', 0), ('algeb_outs', list(())), ('color', '#f5fdff')))), ('4206', dict((('name', 'alphabeta2dqpn'), ('x', 260.0), ('y', 180.0), ('tpe', 'TEMPLATE'), ('device_uid', 4206), ('api_object_name', ''), ('state_ins', 0), ('state_outs', list(())), ('algeb_ins', 0), ('algeb_outs', list(())), ('color', '#f5fdff')))), ('4203', dict((('name', 'Rotor State and Internal Voltage'), ('x', 520.0), ('y', 180.0), ('tpe', 'TEMPLATE'), ('device_uid', 4203), ('api_object_name', ''), ('state_ins', 0), ('state_outs', list(())), ('algeb_ins', 0), ('algeb_outs', list(())), ('color', '#f5fdff')))), ('4194', dict((('name', 'GSC Inner-loop and Internal Voltage'), ('x', 780.0), ('y', 180.0), ('tpe', 'TEMPLATE'), ('device_uid', 4194), ('api_object_name', ''), ('state_ins', 0), ('state_outs', list(())), ('algeb_ins', 0), ('algeb_outs', list(())), ('color', '#f5fdff')))), ('4198', dict((('name', 'Vdc_Calc'), ('x', 0.0), ('y', 360.0), ('tpe', 'TEMPLATE'), ('device_uid', 4198), ('api_object_name', ''), ('state_ins', 0), ('state_outs', list(())), ('algeb_ins', 0), ('algeb_outs', list(())), ('color', '#f5fdff')))), ('4202', dict((('name', 'P to Ird_ref'), ('x', 260.0), ('y', 360.0), ('tpe', 'TEMPLATE'), ('device_uid', 4202), ('api_object_name', ''), ('state_ins', 0), ('state_outs', list(())), ('algeb_ins', 0), ('algeb_outs', list(())), ('color', '#f5fdff')))), ('4201', dict((('name', 'LV Volt Regulator'), ('x', 520.0), ('y', 360.0), ('tpe', 'TEMPLATE'), ('device_uid', 4201), ('api_object_name', ''), ('state_ins', 0), ('state_outs', list(())), ('algeb_ins', 0), ('algeb_outs', list(())), ('color', '#f5fdff')))), ('4200', dict((('name', 'Rotor current limiter'), ('x', 780.0), ('y', 360.0), ('tpe', 'TEMPLATE'), ('device_uid', 4200), ('api_object_name', ''), ('state_ins', 0), ('state_outs', list(())), ('algeb_ins', 0), ('algeb_outs', list(())), ('color', '#f5fdff')))), ('4199', dict((('name', 'Current limiter pos'), ('x', 0.0), ('y', 540.0), ('tpe', 'TEMPLATE'), ('device_uid', 4199), ('api_object_name', ''), ('state_ins', 0), ('state_outs', list(())), ('algeb_ins', 0), ('algeb_outs', list(())), ('color', '#f5fdff')))), ('4197', dict((('name', 'Vdc Controller'), ('x', 260.0), ('y', 540.0), ('tpe', 'TEMPLATE'), ('device_uid', 4197), ('api_object_name', ''), ('state_ins', 0), ('state_outs', list(())), ('algeb_ins', 0), ('algeb_outs', list(())), ('color', '#f5fdff')))), ('4195', dict((('name', 'LV Volt Regulator Secondary'), ('x', 520.0), ('y', 540.0), ('tpe', 'TEMPLATE'), ('device_uid', 4195), ('api_object_name', ''), ('state_ins', 0), ('state_outs', list(())), ('algeb_ins', 0), ('algeb_outs', list(())), ('color', '#f5fdff')))), ('4192', dict((('name', 'dq->ab_PLL'), ('x', 780.0), ('y', 540.0), ('tpe', 'TEMPLATE'), ('device_uid', 4192), ('api_object_name', ''), ('state_ins', 0), ('state_outs', list(())), ('algeb_ins', 0), ('algeb_outs', list(())), ('color', '#f5fdff')))), ('4210', dict((('name', 'Current meter 1161'), ('x', 0.0), ('y', 720.0), ('tpe', 'TEMPLATE'), ('device_uid', 4210), ('api_object_name', ''), ('state_ins', 0), ('state_outs', list(())), ('algeb_ins', 0), ('algeb_outs', list(())), ('color', '#f5fdff')))), ('4209', dict((('name', 'Current meter 1162'), ('x', 260.0), ('y', 720.0), ('tpe', 'TEMPLATE'), ('device_uid', 4209), ('api_object_name', ''), ('state_ins', 0), ('state_outs', list(())), ('algeb_ins', 0), ('algeb_outs', list(())), ('color', '#f5fdff')))), ('4208', dict((('name', 'Voltage meter 1193'), ('x', 520.0), ('y', 720.0), ('tpe', 'TEMPLATE'), ('device_uid', 4208), ('api_object_name', ''), ('state_ins', 0), ('state_outs', list(())), ('algeb_ins', 0), ('algeb_outs', list(())), ('color', '#f5fdff')))), ('4207', dict((('name', 'Voltage meter 1194'), ('x', 780.0), ('y', 720.0), ('tpe', 'TEMPLATE'), ('device_uid', 4207), ('api_object_name', ''), ('state_ins', 0), ('state_outs', list(())), ('algeb_ins', 0), ('algeb_outs', list(())), ('color', '#f5fdff'))))))), ('cons_data', dict((('1', dict((('from_uid', 4192), ('to_uid', 4211), ('port_number_from', 0), ('port_number_to', 2), ('color', None)))), ('2', dict((('from_uid', 4192), ('to_uid', 4211), ('port_number_from', 1), ('port_number_to', 3), ('color', None)))), ('3', dict((('from_uid', 4208), ('to_uid', 4193), ('port_number_from', 0), ('port_number_to', 0), ('color', None)))), ('4', dict((('from_uid', 4208), ('to_uid', 4193), ('port_number_from', 1), ('port_number_to', 1), ('color', None)))), ('5', dict((('from_uid', 4210), ('to_uid', 4204), ('port_number_from', 0), ('port_number_to', 0), ('color', None)))), ('6', dict((('from_uid', 4210), ('to_uid', 4204), ('port_number_from', 1), ('port_number_to', 1), ('color', None)))), ('7', dict((('from_uid', 4193), ('to_uid', 4204), ('port_number_from', 0), ('port_number_to', 2), ('color', None)))), ('8', dict((('from_uid', 4193), ('to_uid', 4204), ('port_number_from', 1), ('port_number_to', 3), ('color', None)))), ('9', dict((('from_uid', 4209), ('to_uid', 4205), ('port_number_from', 0), ('port_number_to', 0), ('color', None)))), ('10', dict((('from_uid', 4209), ('to_uid', 4205), ('port_number_from', 1), ('port_number_to', 1), ('color', None)))), ('11', dict((('from_uid', 4193), ('to_uid', 4205), ('port_number_from', 0), ('port_number_to', 2), ('color', None)))), ('12', dict((('from_uid', 4193), ('to_uid', 4205), ('port_number_from', 1), ('port_number_to', 3), ('color', None)))), ('13', dict((('from_uid', 4208), ('to_uid', 4196), ('port_number_from', 0), ('port_number_to', 0), ('color', None)))), ('14', dict((('from_uid', 4208), ('to_uid', 4196), ('port_number_from', 1), ('port_number_to', 1), ('color', None)))), ('15', dict((('from_uid', 4193), ('to_uid', 4196), ('port_number_from', 0), ('port_number_to', 2), ('color', None)))), ('16', dict((('from_uid', 4193), ('to_uid', 4196), ('port_number_from', 1), ('port_number_to', 3), ('color', None)))), ('17', dict((('from_uid', 4207), ('to_uid', 4206), ('port_number_from', 0), ('port_number_to', 0), ('color', None)))), ('18', dict((('from_uid', 4207), ('to_uid', 4206), ('port_number_from', 1), ('port_number_to', 1), ('color', None)))), ('19', dict((('from_uid', 4193), ('to_uid', 4206), ('port_number_from', 0), ('port_number_to', 2), ('color', None)))), ('20', dict((('from_uid', 4193), ('to_uid', 4206), ('port_number_from', 1), ('port_number_to', 3), ('color', None)))), ('21', dict((('from_uid', 4196), ('to_uid', 4203), ('port_number_from', 0), ('port_number_to', 0), ('color', None)))), ('22', dict((('from_uid', 4196), ('to_uid', 4203), ('port_number_from', 1), ('port_number_to', 1), ('color', None)))), ('23', dict((('from_uid', 4205), ('to_uid', 4203), ('port_number_from', 0), ('port_number_to', 2), ('color', None)))), ('24', dict((('from_uid', 4205), ('to_uid', 4203), ('port_number_from', 1), ('port_number_to', 3), ('color', None)))), ('25', dict((('from_uid', 4200), ('to_uid', 4203), ('port_number_from', 0), ('port_number_to', 4), ('color', None)))), ('26', dict((('from_uid', 4200), ('to_uid', 4203), ('port_number_from', 1), ('port_number_to', 5), ('color', None)))), ('27', dict((('from_uid', 4193), ('to_uid', 4203), ('port_number_from', 4), ('port_number_to', 6), ('color', None)))), ('28', dict((('from_uid', 4196), ('to_uid', 4194), ('port_number_from', 0), ('port_number_to', 0), ('color', None)))), ('29', dict((('from_uid', 4196), ('to_uid', 4194), ('port_number_from', 1), ('port_number_to', 1), ('color', None)))), ('30', dict((('from_uid', 4204), ('to_uid', 4194), ('port_number_from', 0), ('port_number_to', 2), ('color', None)))), ('31', dict((('from_uid', 4204), ('to_uid', 4194), ('port_number_from', 1), ('port_number_to', 3), ('color', None)))), ('32', dict((('from_uid', 4199), ('to_uid', 4194), ('port_number_from', 0), ('port_number_to', 4), ('color', None)))), ('33', dict((('from_uid', 4199), ('to_uid', 4194), ('port_number_from', 1), ('port_number_to', 5), ('color', None)))), ('34', dict((('from_uid', 4193), ('to_uid', 4194), ('port_number_from', 4), ('port_number_to', 6), ('color', None)))), ('35', dict((('from_uid', 4203), ('to_uid', 4198), ('port_number_from', 4), ('port_number_to', 0), ('color', None)))), ('36', dict((('from_uid', 4194), ('to_uid', 4198), ('port_number_from', 2), ('port_number_to', 1), ('color', None)))), ('37', dict((('from_uid', 4196), ('to_uid', 4202), ('port_number_from', 0), ('port_number_to', 0), ('color', None)))), ('38', dict((('from_uid', 4196), ('to_uid', 4202), ('port_number_from', 1), ('port_number_to', 1), ('color', None)))), ('39', dict((('from_uid', 4196), ('to_uid', 4201), ('port_number_from', 0), ('port_number_to', 0), ('color', None)))), ('40', dict((('from_uid', 4196), ('to_uid', 4201), ('port_number_from', 1), ('port_number_to', 1), ('color', None)))), ('41', dict((('from_uid', 4202), ('to_uid', 4200), ('port_number_from', 0), ('port_number_to', 0), ('color', None)))), ('42', dict((('from_uid', 4201), ('to_uid', 4200), ('port_number_from', 0), ('port_number_to', 1), ('color', None)))), ('43', dict((('from_uid', 4201), ('to_uid', 4200), ('port_number_from', 1), ('port_number_to', 2), ('color', None)))), ('44', dict((('from_uid', 4197), ('to_uid', 4199), ('port_number_from', 0), ('port_number_to', 0), ('color', None)))), ('45', dict((('from_uid', 4195), ('to_uid', 4199), ('port_number_from', 0), ('port_number_to', 1), ('color', None)))), ('46', dict((('from_uid', 4195), ('to_uid', 4199), ('port_number_from', 1), ('port_number_to', 2), ('color', None)))), ('47', dict((('from_uid', 4198), ('to_uid', 4197), ('port_number_from', 0), ('port_number_to', 0), ('color', None)))), ('48', dict((('from_uid', 4196), ('to_uid', 4195), ('port_number_from', 0), ('port_number_to', 0), ('color', None)))), ('49', dict((('from_uid', 4196), ('to_uid', 4195), ('port_number_from', 1), ('port_number_to', 1), ('color', None)))), ('50', dict((('from_uid', 4194), ('to_uid', 4192), ('port_number_from', 0), ('port_number_to', 0), ('color', None)))), ('51', dict((('from_uid', 4194), ('to_uid', 4192), ('port_number_from', 1), ('port_number_to', 1), ('color', None)))), ('52', dict((('from_uid', 4193), ('to_uid', 4192), ('port_number_from', 0), ('port_number_to', 2), ('color', None)))), ('53', dict((('from_uid', 4193), ('to_uid', 4192), ('port_number_from', 1), ('port_number_to', 3), ('color', None))))))), ('projection_nodes_data', dict(())))))
    return block


def _build_block_rms_stator_control_219(factory: VarFactory, blocks: dict[int, Block]) -> Block:
    """Construct RMS / Stator control.

    :param factory: Circuit-wide symbolic namespace.
    :param blocks: Already constructed children indexed by stable identity.
    :return: Complete block with its original equations and initialization.
    """
    variables: dict[int, Var] = factory.get_vars_dict()
    constants: dict[int, Const] = factory.get_const_dict()
    derivatives: dict[int, Var] = factory.get_diff_var_dict()
    # Reuse expression objects so shared formulas retain their graph structure.
    expr_000: Expr = BinOp(constants[4191], '*', variables[3976])
    expr_001: Expr = Func(variables[3975], 'cos')
    expr_002: Expr = BinOp(variables[3968], '*', expr_001)
    expr_003: Expr = Func(variables[3975], 'sin')
    expr_004: Expr = BinOp(variables[3967], '*', expr_003)
    expr_005: Expr = BinOp(expr_002, '+', expr_004)
    expr_006: Expr = BinOp(expr_000, '*', expr_005)
    expr_007: Expr = BinOp(variables[3974], '-', expr_006)
    expr_008: Expr = BinOp(constants[4182], '*', variables[3976])
    expr_009: Expr = Func(variables[3975], 'sin')
    expr_010: Expr = BinOp(variables[3968], '*', expr_009)
    expr_011: Expr = Func(variables[3975], 'cos')
    expr_012: Expr = BinOp(variables[3967], '*', expr_011)
    expr_013: Expr = BinOp(expr_010, '-', expr_012)
    expr_014: Expr = BinOp(expr_008, '*', expr_013)
    expr_015: Expr = BinOp(variables[3973], '-', expr_014)
    expr_016: Expr = BinOp(variables[3974], '/', constants[4173])
    expr_017: Expr = BinOp(variables[3972], '-', expr_016)
    expr_018: Expr = BinOp(variables[3973], '/', constants[4170])
    expr_019: Expr = BinOp(variables[3971], '-', expr_018)
    expr_020: Expr = Func(variables[3975], 'cos')
    expr_021: Expr = BinOp(variables[3976], '*', expr_020)
    expr_022: Expr = BinOp(variables[3970], '-', expr_021)
    expr_023: Expr = Func(variables[3975], 'sin')
    expr_024: Expr = BinOp(variables[3976], '*', expr_023)
    expr_025: Expr = BinOp(variables[3969], '-', expr_024)
    expr_026: Expr = BinOp(constants[4161], '*', variables[3968])
    expr_027: Expr = BinOp(variables[3970], '+', expr_026)
    expr_028: Expr = BinOp(constants[4158], '*', variables[3967])
    expr_029: Expr = BinOp(expr_027, '-', expr_028)
    expr_030: Expr = BinOp(expr_029, '-', variables[3983])
    expr_031: Expr = BinOp(constants[4154], '*', variables[3968])
    expr_032: Expr = BinOp(variables[3969], '+', expr_031)
    expr_033: Expr = BinOp(constants[4151], '*', variables[3967])
    expr_034: Expr = BinOp(expr_032, '+', expr_033)
    expr_035: Expr = BinOp(expr_034, '-', variables[3982])
    expr_036: Expr = BinOp(variables[3974], '/', constants[4093])
    expr_037: Expr = BinOp(variables[3973], '/', constants[4091])
    expr_038: Expr = Func(variables[3975], 'cos')
    expr_039: Expr = BinOp(variables[3976], '*', expr_038)
    expr_040: Expr = Func(variables[3975], 'sin')
    expr_041: Expr = BinOp(variables[3976], '*', expr_040)
    expr_042: Expr = Func(variables[3975], 'cos')
    expr_043: Expr = BinOp(variables[3974], '*', expr_042)
    expr_044: Expr = Func(variables[3975], 'sin')
    expr_045: Expr = BinOp(variables[3973], '*', expr_044)
    expr_046: Expr = BinOp(expr_043, '+', expr_045)
    expr_047: Expr = BinOp(constants[4045], '*', variables[3976])
    expr_048: Expr = BinOp(expr_046, '/', expr_047)
    expr_049: Expr = Func(variables[3975], 'sin')
    expr_050: Expr = BinOp(variables[3974], '*', expr_049)
    expr_051: Expr = Func(variables[3975], 'cos')
    expr_052: Expr = BinOp(variables[3973], '*', expr_051)
    expr_053: Expr = BinOp(expr_050, '-', expr_052)
    expr_054: Expr = BinOp(constants[4036], '*', variables[3976])
    expr_055: Expr = BinOp(expr_053, '/', expr_054)
    expr_056: Expr = Func(variables[3975], 'cos')
    expr_057: Expr = BinOp(variables[3976], '*', expr_056)
    expr_058: Expr = BinOp(variables[3974], '*', expr_056)
    expr_059: Expr = Func(variables[3975], 'sin')
    expr_060: Expr = BinOp(variables[3973], '*', expr_059)
    expr_061: Expr = BinOp(expr_058, '+', expr_060)
    expr_062: Expr = BinOp(constants[4045], '*', variables[3976])
    expr_063: Expr = BinOp(expr_061, '/', expr_062)
    expr_064: Expr = BinOp(constants[4069], '*', expr_063)
    expr_065: Expr = BinOp(expr_057, '+', expr_064)
    expr_066: Expr = BinOp(variables[3974], '*', expr_059)
    expr_067: Expr = BinOp(variables[3973], '*', expr_056)
    expr_068: Expr = BinOp(expr_066, '-', expr_067)
    expr_069: Expr = BinOp(constants[4036], '*', variables[3976])
    expr_070: Expr = BinOp(expr_068, '/', expr_069)
    expr_071: Expr = BinOp(constants[4060], '*', expr_070)
    expr_072: Expr = BinOp(expr_065, '-', expr_071)
    expr_073: Expr = Func(variables[3975], 'sin')
    expr_074: Expr = BinOp(variables[3976], '*', expr_073)
    expr_075: Expr = Func(variables[3975], 'cos')
    expr_076: Expr = BinOp(variables[3974], '*', expr_075)
    expr_077: Expr = BinOp(variables[3973], '*', expr_073)
    expr_078: Expr = BinOp(expr_076, '+', expr_077)
    expr_079: Expr = BinOp(constants[4045], '*', variables[3976])
    expr_080: Expr = BinOp(expr_078, '/', expr_079)
    expr_081: Expr = BinOp(constants[4050], '*', expr_080)
    expr_082: Expr = BinOp(expr_074, '+', expr_081)
    expr_083: Expr = BinOp(variables[3974], '*', expr_073)
    expr_084: Expr = BinOp(variables[3973], '*', expr_075)
    expr_085: Expr = BinOp(expr_083, '-', expr_084)
    expr_086: Expr = BinOp(constants[4036], '*', variables[3976])
    expr_087: Expr = BinOp(expr_085, '/', expr_086)
    expr_088: Expr = BinOp(constants[4040], '*', expr_087)
    expr_089: Expr = BinOp(expr_082, '+', expr_088)
    expr_090: Expr = BinOp(variables[3974], '/', constants[4093])
    expr_091: Expr = BinOp(variables[3973], '/', constants[4091])
    expr_092: Expr = Func(variables[3975], 'cos')
    expr_093: Expr = BinOp(variables[3976], '*', expr_092)
    expr_094: Expr = Func(variables[3975], 'sin')
    expr_095: Expr = BinOp(variables[3976], '*', expr_094)
    expr_096: Expr = Func(variables[3975], 'cos')
    expr_097: Expr = BinOp(variables[3974], '*', expr_096)
    expr_098: Expr = Func(variables[3975], 'sin')
    expr_099: Expr = BinOp(variables[3973], '*', expr_098)
    expr_100: Expr = BinOp(expr_097, '+', expr_099)
    expr_101: Expr = BinOp(constants[4045], '*', variables[3976])
    expr_102: Expr = BinOp(expr_100, '/', expr_101)
    expr_103: Expr = Func(variables[3975], 'sin')
    expr_104: Expr = BinOp(variables[3974], '*', expr_103)
    expr_105: Expr = Func(variables[3975], 'cos')
    expr_106: Expr = BinOp(variables[3973], '*', expr_105)
    expr_107: Expr = BinOp(expr_104, '-', expr_106)
    expr_108: Expr = BinOp(constants[4036], '*', variables[3976])
    expr_109: Expr = BinOp(expr_107, '/', expr_108)
    expr_110: Expr = Func(variables[3975], 'cos')
    expr_111: Expr = BinOp(variables[3976], '*', expr_110)
    expr_112: Expr = BinOp(variables[3974], '*', expr_110)
    expr_113: Expr = Func(variables[3975], 'sin')
    expr_114: Expr = BinOp(variables[3973], '*', expr_113)
    expr_115: Expr = BinOp(expr_112, '+', expr_114)
    expr_116: Expr = BinOp(constants[4045], '*', variables[3976])
    expr_117: Expr = BinOp(expr_115, '/', expr_116)
    expr_118: Expr = BinOp(constants[4069], '*', expr_117)
    expr_119: Expr = BinOp(expr_111, '+', expr_118)
    expr_120: Expr = BinOp(variables[3974], '*', expr_113)
    expr_121: Expr = BinOp(variables[3973], '*', expr_110)
    expr_122: Expr = BinOp(expr_120, '-', expr_121)
    expr_123: Expr = BinOp(constants[4036], '*', variables[3976])
    expr_124: Expr = BinOp(expr_122, '/', expr_123)
    expr_125: Expr = BinOp(constants[4060], '*', expr_124)
    expr_126: Expr = BinOp(expr_119, '-', expr_125)
    expr_127: Expr = Func(variables[3975], 'sin')
    expr_128: Expr = BinOp(variables[3976], '*', expr_127)
    expr_129: Expr = Func(variables[3975], 'cos')
    expr_130: Expr = BinOp(variables[3974], '*', expr_129)
    expr_131: Expr = BinOp(variables[3973], '*', expr_127)
    expr_132: Expr = BinOp(expr_130, '+', expr_131)
    expr_133: Expr = BinOp(constants[4045], '*', variables[3976])
    expr_134: Expr = BinOp(expr_132, '/', expr_133)
    expr_135: Expr = BinOp(constants[4050], '*', expr_134)
    expr_136: Expr = BinOp(expr_128, '+', expr_135)
    expr_137: Expr = BinOp(variables[3974], '*', expr_127)
    expr_138: Expr = BinOp(variables[3973], '*', expr_129)
    expr_139: Expr = BinOp(expr_137, '-', expr_138)
    expr_140: Expr = BinOp(constants[4036], '*', variables[3976])
    expr_141: Expr = BinOp(expr_139, '/', expr_140)
    expr_142: Expr = BinOp(constants[4040], '*', expr_141)
    expr_143: Expr = BinOp(expr_136, '+', expr_142)
    block: Block = Block(name='RMS / Stator control', uid=3966,
        algebraic_vars=list((variables[3974], variables[3973], variables[3972], variables[3971], variables[3970], variables[3969], variables[3968], variables[3967])),
        in_vars=list((variables[3976], variables[3975], variables[3983], variables[3982])),
        out_vars=list((variables[3974], variables[3973], variables[3972], variables[3971], variables[3970], variables[3969], variables[3968], variables[3967])),
        algebraic_eqs=list((expr_007, expr_015, expr_017, expr_019, expr_022, expr_025, expr_030, expr_035)),
        init_eqs=dict(((variables[3972], expr_036), (variables[3971], expr_037), (variables[3970], expr_039), (variables[3969], expr_041), (variables[3968], expr_048), (variables[3967], expr_055), (variables[3983], expr_072), (variables[3982], expr_089))),
        post_init_seed_eqs=dict(((variables[3972], expr_090), (variables[3971], expr_091), (variables[3970], expr_093), (variables[3969], expr_095), (variables[3968], expr_102), (variables[3967], expr_109), (variables[3983], expr_126), (variables[3982], expr_143))),
        external_mapping=dict(((enums.VarPowerFlowReferenceType.Vm, variables[3976]), (enums.VarPowerFlowReferenceType.Va, variables[3975]), (enums.VarPowerFlowReferenceType.P, variables[3974]), (enums.VarPowerFlowReferenceType.Q, variables[3973]))))
    return block


def _build_block_1_220(factory: VarFactory, blocks: dict[int, Block]) -> Block:
    """Construct -1.

    :param factory: Circuit-wide symbolic namespace.
    :param blocks: Already constructed children indexed by stable identity.
    :return: Complete block with its original equations and initialization.
    """
    variables: dict[int, Var] = factory.get_vars_dict()
    constants: dict[int, Const] = factory.get_const_dict()
    derivatives: dict[int, Var] = factory.get_diff_var_dict()
    # Reuse expression objects so shared formulas retain their graph structure.
    expr_000: Expr = UnOp('-', variables[3986])
    expr_001: Expr = BinOp(variables[4023], '-', expr_000)
    block: Block = Block(name='-1', uid=3994,
        algebraic_vars=list((variables[4023],)),
        in_vars=list((variables[3986],)),
        out_vars=list((variables[4023],)),
        algebraic_eqs=list((expr_001,)))
    return block


def _build_block_multiplier_2_221(factory: VarFactory, blocks: dict[int, Block]) -> Block:
    """Construct Multiplier(2).

    :param factory: Circuit-wide symbolic namespace.
    :param blocks: Already constructed children indexed by stable identity.
    :return: Complete block with its original equations and initialization.
    """
    variables: dict[int, Var] = factory.get_vars_dict()
    constants: dict[int, Const] = factory.get_const_dict()
    derivatives: dict[int, Var] = factory.get_diff_var_dict()
    # Reuse expression objects so shared formulas retain their graph structure.
    expr_000: Expr = BinOp(variables[3984], '*', variables[3987])
    expr_001: Expr = BinOp(variables[4008], '-', expr_000)
    expr_002: Expr = BinOp(variables[3984], '*', variables[3987])
    block: Block = Block(name='Multiplier(2)', uid=3993,
        algebraic_vars=list((variables[4008],)),
        in_vars=list((variables[3984], variables[3987])),
        out_vars=list((variables[4008],)),
        algebraic_eqs=list((expr_001,)),
        post_init_seed_eqs=dict(((variables[4008], expr_002),)))
    return block


def _build_block_multiplier_3_222(factory: VarFactory, blocks: dict[int, Block]) -> Block:
    """Construct Multiplier(3).

    :param factory: Circuit-wide symbolic namespace.
    :param blocks: Already constructed children indexed by stable identity.
    :return: Complete block with its original equations and initialization.
    """
    variables: dict[int, Var] = factory.get_vars_dict()
    constants: dict[int, Const] = factory.get_const_dict()
    derivatives: dict[int, Var] = factory.get_diff_var_dict()
    # Reuse expression objects so shared formulas retain their graph structure.
    expr_000: Expr = BinOp(variables[3985], '*', variables[4023])
    expr_001: Expr = BinOp(variables[4007], '-', expr_000)
    expr_002: Expr = BinOp(variables[3985], '*', variables[4023])
    block: Block = Block(name='Multiplier(3)', uid=3992,
        algebraic_vars=list((variables[4007],)),
        in_vars=list((variables[3985], variables[4023])),
        out_vars=list((variables[4007],)),
        algebraic_eqs=list((expr_001,)),
        post_init_seed_eqs=dict(((variables[4007], expr_002),)))
    return block


def _build_block_multiplier_4_223(factory: VarFactory, blocks: dict[int, Block]) -> Block:
    """Construct Multiplier(4).

    :param factory: Circuit-wide symbolic namespace.
    :param blocks: Already constructed children indexed by stable identity.
    :return: Complete block with its original equations and initialization.
    """
    variables: dict[int, Var] = factory.get_vars_dict()
    constants: dict[int, Const] = factory.get_const_dict()
    derivatives: dict[int, Var] = factory.get_diff_var_dict()
    # Reuse expression objects so shared formulas retain their graph structure.
    expr_000: Expr = BinOp(variables[3985], '*', variables[3987])
    expr_001: Expr = BinOp(variables[3997], '-', expr_000)
    expr_002: Expr = BinOp(variables[3985], '*', variables[3987])
    block: Block = Block(name='Multiplier(4)', uid=3991,
        algebraic_vars=list((variables[3997],)),
        in_vars=list((variables[3985], variables[3987])),
        out_vars=list((variables[3997],)),
        algebraic_eqs=list((expr_001,)),
        post_init_seed_eqs=dict(((variables[3997], expr_002),)))
    return block


def _build_block_multiplier_5_224(factory: VarFactory, blocks: dict[int, Block]) -> Block:
    """Construct Multiplier(5).

    :param factory: Circuit-wide symbolic namespace.
    :param blocks: Already constructed children indexed by stable identity.
    :return: Complete block with its original equations and initialization.
    """
    variables: dict[int, Var] = factory.get_vars_dict()
    constants: dict[int, Const] = factory.get_const_dict()
    derivatives: dict[int, Var] = factory.get_diff_var_dict()
    # Reuse expression objects so shared formulas retain their graph structure.
    expr_000: Expr = BinOp(variables[3984], '*', variables[3986])
    expr_001: Expr = BinOp(variables[3998], '-', expr_000)
    expr_002: Expr = BinOp(variables[3984], '*', variables[3986])
    block: Block = Block(name='Multiplier(5)', uid=3990,
        algebraic_vars=list((variables[3998],)),
        in_vars=list((variables[3984], variables[3986])),
        out_vars=list((variables[3998],)),
        algebraic_eqs=list((expr_001,)),
        post_init_seed_eqs=dict(((variables[3998], expr_002),)))
    return block


def _build_block_summation_point_2_225(factory: VarFactory, blocks: dict[int, Block]) -> Block:
    """Construct Summation Point(2).

    :param factory: Circuit-wide symbolic namespace.
    :param blocks: Already constructed children indexed by stable identity.
    :return: Complete block with its original equations and initialization.
    """
    variables: dict[int, Var] = factory.get_vars_dict()
    constants: dict[int, Const] = factory.get_const_dict()
    derivatives: dict[int, Var] = factory.get_diff_var_dict()
    # Reuse expression objects so shared formulas retain their graph structure.
    expr_000: Expr = BinOp(constants[4015], '*', variables[4008])
    expr_001: Expr = BinOp(constants[4016], '+', expr_000)
    expr_002: Expr = BinOp(constants[4012], '*', variables[4007])
    expr_003: Expr = BinOp(expr_001, '+', expr_002)
    expr_004: Expr = BinOp(variables[3983], '-', expr_003)
    block: Block = Block(name='Summation Point(2)', uid=3989,
        algebraic_vars=list((variables[3983],)),
        in_vars=list((variables[4008], variables[4007])),
        out_vars=list((variables[3983],)),
        algebraic_eqs=list((expr_004,)))
    return block


def _build_block_summation_point_3_226(factory: VarFactory, blocks: dict[int, Block]) -> Block:
    """Construct Summation Point(3).

    :param factory: Circuit-wide symbolic namespace.
    :param blocks: Already constructed children indexed by stable identity.
    :return: Complete block with its original equations and initialization.
    """
    variables: dict[int, Var] = factory.get_vars_dict()
    constants: dict[int, Const] = factory.get_const_dict()
    derivatives: dict[int, Var] = factory.get_diff_var_dict()
    # Reuse expression objects so shared formulas retain their graph structure.
    expr_000: Expr = BinOp(constants[4005], '*', variables[3998])
    expr_001: Expr = BinOp(constants[4006], '+', expr_000)
    expr_002: Expr = BinOp(constants[4002], '*', variables[3997])
    expr_003: Expr = BinOp(expr_001, '+', expr_002)
    expr_004: Expr = BinOp(variables[3982], '-', expr_003)
    block: Block = Block(name='Summation Point(3)', uid=3988,
        algebraic_vars=list((variables[3982],)),
        in_vars=list((variables[3998], variables[3997])),
        out_vars=list((variables[3982],)),
        algebraic_eqs=list((expr_004,)))
    return block


def _build_block_dq_ab_pll_227(factory: VarFactory, blocks: dict[int, Block]) -> Block:
    """Construct dq->ab_PLL.

    :param factory: Circuit-wide symbolic namespace.
    :param blocks: Already constructed children indexed by stable identity.
    :return: Complete block with its original equations and initialization.
    """
    variables: dict[int, Var] = factory.get_vars_dict()
    constants: dict[int, Const] = factory.get_const_dict()
    derivatives: dict[int, Var] = factory.get_diff_var_dict()
    # Reuse expression objects so shared formulas retain their graph structure.
    block: Block = Block(name='dq->ab_PLL', uid=3964,
        in_vars=list((variables[3987], variables[3986], variables[3985], variables[3984])),
        out_vars=list((variables[3983], variables[3982])),
        init_eqs=dict(((variables[3987], constants[3996]), (variables[3986], constants[3995]))),
        children=list((blocks[3994], blocks[3993], blocks[3992], blocks[3991], blocks[3990], blocks[3989], blocks[3988])))
    return block


def _build_block_interconnection_gsc_228(factory: VarFactory, blocks: dict[int, Block]) -> Block:
    """Construct Interconnection: GSC.

    :param factory: Circuit-wide symbolic namespace.
    :param blocks: Already constructed children indexed by stable identity.
    :return: Complete block with its original equations and initialization.
    """
    variables: dict[int, Var] = factory.get_vars_dict()
    constants: dict[int, Const] = factory.get_const_dict()
    derivatives: dict[int, Var] = factory.get_diff_var_dict()
    # Reuse expression objects so shared formulas retain their graph structure.
    block: Block = Block(name='Interconnection: GSC', uid=3965,
        out_vars=list((variables[3981], variables[3980], variables[3979], variables[3978])))
    return block


def _build_block_rms_stator_229(factory: VarFactory, blocks: dict[int, Block]) -> Block:
    """Construct RMS / Stator.

    :param factory: Circuit-wide symbolic namespace.
    :param blocks: Already constructed children indexed by stable identity.
    :return: Complete block with its original equations and initialization.
    """
    variables: dict[int, Var] = factory.get_vars_dict()
    constants: dict[int, Const] = factory.get_const_dict()
    derivatives: dict[int, Var] = factory.get_diff_var_dict()
    # Reuse expression objects so shared formulas retain their graph structure.
    block: Block = Block(name='RMS / Stator', uid=3977,
        in_vars=list((variables[3976], variables[3975])),
        out_vars=list((variables[3974], variables[3973], variables[3972], variables[3971], variables[3970], variables[3969], variables[3968], variables[3967])),
        external_mapping=dict(((enums.VarPowerFlowReferenceType.Vm, variables[3976]), (enums.VarPowerFlowReferenceType.Va, variables[3975]), (enums.VarPowerFlowReferenceType.P, variables[3974]), (enums.VarPowerFlowReferenceType.Q, variables[3973]))),
        children=list((blocks[3966], blocks[3964], blocks[3965])))
    block.diagram.parse(dict((('status', None), ('nodes_data', dict((('3966', dict((('name', 'RMS / Stator control'), ('x', 0.0), ('y', 0.0), ('tpe', 'TEMPLATE'), ('device_uid', 3966), ('api_object_name', ''), ('state_ins', 0), ('state_outs', list(())), ('algeb_ins', 0), ('algeb_outs', list(())), ('color', '#f5fdff')))), ('3964', dict((('name', 'dq->ab_PLL'), ('x', 260.0), ('y', 0.0), ('tpe', 'TEMPLATE'), ('device_uid', 3964), ('api_object_name', ''), ('state_ins', 0), ('state_outs', list(())), ('algeb_ins', 0), ('algeb_outs', list(())), ('color', '#f5fdff')))), ('3965', dict((('name', 'Interconnection: GSC'), ('x', -250.0), ('y', 160.0), ('tpe', 'INTERCONNECTION'), ('device_uid', 3965), ('api_object_name', '965'), ('state_ins', 0), ('state_outs', list(())), ('algeb_ins', 0), ('algeb_outs', list(())), ('color', '#f5fdff'))))))), ('cons_data', dict((('1', dict((('from_uid', 3964), ('to_uid', 3966), ('port_number_from', 0), ('port_number_to', 2), ('color', None)))), ('2', dict((('from_uid', 3964), ('to_uid', 3966), ('port_number_from', 1), ('port_number_to', 3), ('color', None)))), ('3', dict((('from_uid', 3965), ('to_uid', 3964), ('port_number_from', 0), ('port_number_to', 0), ('color', None)))), ('4', dict((('from_uid', 3965), ('to_uid', 3964), ('port_number_from', 1), ('port_number_to', 1), ('color', None)))), ('5', dict((('from_uid', 3965), ('to_uid', 3964), ('port_number_from', 2), ('port_number_to', 2), ('color', None)))), ('6', dict((('from_uid', 3965), ('to_uid', 3964), ('port_number_from', 3), ('port_number_to', 3), ('color', None))))))), ('projection_nodes_data', dict(())))))
    return block


def _build_block_dgs_passive_branch_rms_shell_230(factory: VarFactory, blocks: dict[int, Block]) -> Block:
    """Construct DGS passive branch RMS shell.

    :param factory: Circuit-wide symbolic namespace.
    :param blocks: Already constructed children indexed by stable identity.
    :return: Complete block with its original equations and initialization.
    """
    variables: dict[int, Var] = factory.get_vars_dict()
    constants: dict[int, Const] = factory.get_const_dict()
    derivatives: dict[int, Var] = factory.get_diff_var_dict()
    # Reuse expression objects so shared formulas retain their graph structure.
    expr_000: Expr = BinOp(variables[3855], '/', variables[3861])
    expr_001: Expr = BinOp(expr_000, '**', constants[3962])
    expr_002: Expr = BinOp(variables[3862], '/', constants[3960])
    expr_003: Expr = BinOp(variables[3865], '+', expr_002)
    expr_004: Expr = BinOp(expr_001, '*', expr_003)
    expr_005: Expr = BinOp(variables[3865], '*', expr_000)
    expr_006: Expr = BinOp(variables[3853], '/', variables[3860])
    expr_007: Expr = BinOp(expr_005, '*', expr_006)
    expr_008: Expr = BinOp(variables[3854], '-', variables[3852])
    expr_009: Expr = Func(expr_008, 'cos')
    expr_010: Expr = BinOp(expr_007, '*', expr_009)
    expr_011: Expr = BinOp(expr_004, '-', expr_010)
    expr_012: Expr = BinOp(variables[3864], '*', expr_000)
    expr_013: Expr = BinOp(expr_012, '*', expr_006)
    expr_014: Expr = BinOp(variables[3854], '-', variables[3852])
    expr_015: Expr = BinOp(expr_014, '+', constants[3946])
    expr_016: Expr = Func(expr_015, 'cos')
    expr_017: Expr = BinOp(expr_013, '*', expr_016)
    expr_018: Expr = BinOp(expr_011, '+', expr_017)
    expr_019: Expr = BinOp(variables[3859], '*', expr_018)
    expr_020: Expr = BinOp(variables[3851], '-', expr_019)
    expr_021: Expr = BinOp(expr_006, '**', constants[3939])
    expr_022: Expr = BinOp(variables[3862], '/', constants[3937])
    expr_023: Expr = BinOp(variables[3865], '+', expr_022)
    expr_024: Expr = BinOp(expr_021, '*', expr_023)
    expr_025: Expr = BinOp(variables[3865], '*', expr_006)
    expr_026: Expr = BinOp(expr_025, '*', expr_000)
    expr_027: Expr = BinOp(variables[3852], '-', variables[3854])
    expr_028: Expr = Func(expr_027, 'cos')
    expr_029: Expr = BinOp(expr_026, '*', expr_028)
    expr_030: Expr = BinOp(expr_024, '-', expr_029)
    expr_031: Expr = BinOp(variables[3864], '*', expr_006)
    expr_032: Expr = BinOp(expr_031, '*', expr_000)
    expr_033: Expr = BinOp(variables[3852], '-', variables[3854])
    expr_034: Expr = BinOp(expr_033, '+', constants[3924])
    expr_035: Expr = Func(expr_034, 'cos')
    expr_036: Expr = BinOp(expr_032, '*', expr_035)
    expr_037: Expr = BinOp(expr_030, '+', expr_036)
    expr_038: Expr = BinOp(variables[3859], '*', expr_037)
    expr_039: Expr = BinOp(variables[3850], '-', expr_038)
    expr_040: Expr = BinOp(expr_000, '**', constants[3917])
    expr_041: Expr = UnOp('-', variables[3863])
    expr_042: Expr = BinOp(expr_041, '/', constants[3914])
    expr_043: Expr = BinOp(expr_042, '-', variables[3864])
    expr_044: Expr = BinOp(expr_040, '*', expr_043)
    expr_045: Expr = BinOp(variables[3865], '*', expr_000)
    expr_046: Expr = BinOp(expr_045, '*', expr_006)
    expr_047: Expr = BinOp(variables[3854], '-', variables[3852])
    expr_048: Expr = Func(expr_047, 'sin')
    expr_049: Expr = BinOp(expr_046, '*', expr_048)
    expr_050: Expr = BinOp(expr_044, '-', expr_049)
    expr_051: Expr = BinOp(variables[3864], '*', expr_000)
    expr_052: Expr = BinOp(expr_051, '*', expr_006)
    expr_053: Expr = BinOp(variables[3854], '-', variables[3852])
    expr_054: Expr = BinOp(expr_053, '+', constants[3901])
    expr_055: Expr = Func(expr_054, 'sin')
    expr_056: Expr = BinOp(expr_052, '*', expr_055)
    expr_057: Expr = BinOp(expr_050, '+', expr_056)
    expr_058: Expr = BinOp(variables[3859], '*', expr_057)
    expr_059: Expr = BinOp(variables[3849], '-', expr_058)
    expr_060: Expr = BinOp(expr_006, '**', constants[3894])
    expr_061: Expr = UnOp('-', variables[3863])
    expr_062: Expr = BinOp(expr_061, '/', constants[3891])
    expr_063: Expr = BinOp(expr_062, '-', variables[3864])
    expr_064: Expr = BinOp(expr_060, '*', expr_063)
    expr_065: Expr = BinOp(variables[3865], '*', expr_006)
    expr_066: Expr = BinOp(expr_065, '*', expr_000)
    expr_067: Expr = BinOp(variables[3852], '-', variables[3854])
    expr_068: Expr = Func(expr_067, 'sin')
    expr_069: Expr = BinOp(expr_066, '*', expr_068)
    expr_070: Expr = BinOp(expr_064, '-', expr_069)
    expr_071: Expr = BinOp(variables[3864], '*', expr_006)
    expr_072: Expr = BinOp(expr_071, '*', expr_000)
    expr_073: Expr = BinOp(variables[3852], '-', variables[3854])
    expr_074: Expr = BinOp(expr_073, '+', constants[3878])
    expr_075: Expr = Func(expr_074, 'sin')
    expr_076: Expr = BinOp(expr_072, '*', expr_075)
    expr_077: Expr = BinOp(expr_070, '+', expr_076)
    expr_078: Expr = BinOp(variables[3859], '*', expr_077)
    expr_079: Expr = BinOp(variables[3848], '-', expr_078)
    block: Block = Block(name='DGS passive branch RMS shell', uid=3856,
        algebraic_vars=list((variables[3851], variables[3850], variables[3849], variables[3848])),
        in_vars=list((variables[3855], variables[3854], variables[3853], variables[3852])),
        out_vars=list((variables[3851], variables[3850], variables[3849], variables[3848])),
        algebraic_eqs=list((expr_020, expr_039, expr_059, expr_079)),
        parameters=dict(((variables[3865], constants[3871]), (variables[3864], constants[3870]), (variables[3863], constants[3869]), (variables[3862], constants[3868]), (variables[3861], constants[3867]), (variables[3860], constants[3866]))),
        event_dict=dict(((variables[3859], constants[3858]),)),
        api_obj_mapping=dict(((enums.ParamPowerFlowReferenceType.g, variables[3865]), (enums.ParamPowerFlowReferenceType.b, variables[3864]), (enums.ParamPowerFlowReferenceType.bsh, variables[3863]), (enums.ParamPowerFlowReferenceType.shunt_g_pu, variables[3862]), (enums.ParamPowerFlowReferenceType.vtap_f, variables[3861]), (enums.ParamPowerFlowReferenceType.vtap_t, variables[3860]))))
    return block


def _build_block__231(factory: VarFactory, blocks: dict[int, Block]) -> Block:
    """Construct .

    :param factory: Circuit-wide symbolic namespace.
    :param blocks: Already constructed children indexed by stable identity.
    :return: Complete block with its original equations and initialization.
    """
    variables: dict[int, Var] = factory.get_vars_dict()
    constants: dict[int, Const] = factory.get_const_dict()
    derivatives: dict[int, Var] = factory.get_diff_var_dict()
    # Reuse expression objects so shared formulas retain their graph structure.
    block: Block = Block(name='', uid=3857,
        in_vars=list((variables[3855], variables[3854], variables[3853], variables[3852])),
        out_vars=list((variables[3851], variables[3850], variables[3849], variables[3848])),
        external_mapping=dict(((enums.VarPowerFlowReferenceType.Vaf, variables[3854]), (enums.VarPowerFlowReferenceType.Vat, variables[3852]), (enums.VarPowerFlowReferenceType.Vmf, variables[3855]), (enums.VarPowerFlowReferenceType.Vmt, variables[3853]), (enums.VarPowerFlowReferenceType.Pf, variables[3851]), (enums.VarPowerFlowReferenceType.Pt, variables[3850]), (enums.VarPowerFlowReferenceType.Qf, variables[3849]), (enums.VarPowerFlowReferenceType.Qt, variables[3848]))),
        children=list((blocks[3856],)))
    return block


def _build_block_dgs_passive_branch_rms_shell_232(factory: VarFactory, blocks: dict[int, Block]) -> Block:
    """Construct DGS passive branch RMS shell.

    :param factory: Circuit-wide symbolic namespace.
    :param blocks: Already constructed children indexed by stable identity.
    :return: Complete block with its original equations and initialization.
    """
    variables: dict[int, Var] = factory.get_vars_dict()
    constants: dict[int, Const] = factory.get_const_dict()
    derivatives: dict[int, Var] = factory.get_diff_var_dict()
    # Reuse expression objects so shared formulas retain their graph structure.
    expr_000: Expr = BinOp(variables[3739], '/', variables[3745])
    expr_001: Expr = BinOp(expr_000, '**', constants[3846])
    expr_002: Expr = BinOp(variables[3746], '/', constants[3844])
    expr_003: Expr = BinOp(variables[3749], '+', expr_002)
    expr_004: Expr = BinOp(expr_001, '*', expr_003)
    expr_005: Expr = BinOp(variables[3749], '*', expr_000)
    expr_006: Expr = BinOp(variables[3737], '/', variables[3744])
    expr_007: Expr = BinOp(expr_005, '*', expr_006)
    expr_008: Expr = BinOp(variables[3738], '-', variables[3736])
    expr_009: Expr = Func(expr_008, 'cos')
    expr_010: Expr = BinOp(expr_007, '*', expr_009)
    expr_011: Expr = BinOp(expr_004, '-', expr_010)
    expr_012: Expr = BinOp(variables[3748], '*', expr_000)
    expr_013: Expr = BinOp(expr_012, '*', expr_006)
    expr_014: Expr = BinOp(variables[3738], '-', variables[3736])
    expr_015: Expr = BinOp(expr_014, '+', constants[3830])
    expr_016: Expr = Func(expr_015, 'cos')
    expr_017: Expr = BinOp(expr_013, '*', expr_016)
    expr_018: Expr = BinOp(expr_011, '+', expr_017)
    expr_019: Expr = BinOp(variables[3743], '*', expr_018)
    expr_020: Expr = BinOp(variables[3735], '-', expr_019)
    expr_021: Expr = BinOp(expr_006, '**', constants[3823])
    expr_022: Expr = BinOp(variables[3746], '/', constants[3821])
    expr_023: Expr = BinOp(variables[3749], '+', expr_022)
    expr_024: Expr = BinOp(expr_021, '*', expr_023)
    expr_025: Expr = BinOp(variables[3749], '*', expr_006)
    expr_026: Expr = BinOp(expr_025, '*', expr_000)
    expr_027: Expr = BinOp(variables[3736], '-', variables[3738])
    expr_028: Expr = Func(expr_027, 'cos')
    expr_029: Expr = BinOp(expr_026, '*', expr_028)
    expr_030: Expr = BinOp(expr_024, '-', expr_029)
    expr_031: Expr = BinOp(variables[3748], '*', expr_006)
    expr_032: Expr = BinOp(expr_031, '*', expr_000)
    expr_033: Expr = BinOp(variables[3736], '-', variables[3738])
    expr_034: Expr = BinOp(expr_033, '+', constants[3808])
    expr_035: Expr = Func(expr_034, 'cos')
    expr_036: Expr = BinOp(expr_032, '*', expr_035)
    expr_037: Expr = BinOp(expr_030, '+', expr_036)
    expr_038: Expr = BinOp(variables[3743], '*', expr_037)
    expr_039: Expr = BinOp(variables[3734], '-', expr_038)
    expr_040: Expr = BinOp(expr_000, '**', constants[3801])
    expr_041: Expr = UnOp('-', variables[3747])
    expr_042: Expr = BinOp(expr_041, '/', constants[3798])
    expr_043: Expr = BinOp(expr_042, '-', variables[3748])
    expr_044: Expr = BinOp(expr_040, '*', expr_043)
    expr_045: Expr = BinOp(variables[3749], '*', expr_000)
    expr_046: Expr = BinOp(expr_045, '*', expr_006)
    expr_047: Expr = BinOp(variables[3738], '-', variables[3736])
    expr_048: Expr = Func(expr_047, 'sin')
    expr_049: Expr = BinOp(expr_046, '*', expr_048)
    expr_050: Expr = BinOp(expr_044, '-', expr_049)
    expr_051: Expr = BinOp(variables[3748], '*', expr_000)
    expr_052: Expr = BinOp(expr_051, '*', expr_006)
    expr_053: Expr = BinOp(variables[3738], '-', variables[3736])
    expr_054: Expr = BinOp(expr_053, '+', constants[3785])
    expr_055: Expr = Func(expr_054, 'sin')
    expr_056: Expr = BinOp(expr_052, '*', expr_055)
    expr_057: Expr = BinOp(expr_050, '+', expr_056)
    expr_058: Expr = BinOp(variables[3743], '*', expr_057)
    expr_059: Expr = BinOp(variables[3733], '-', expr_058)
    expr_060: Expr = BinOp(expr_006, '**', constants[3778])
    expr_061: Expr = UnOp('-', variables[3747])
    expr_062: Expr = BinOp(expr_061, '/', constants[3775])
    expr_063: Expr = BinOp(expr_062, '-', variables[3748])
    expr_064: Expr = BinOp(expr_060, '*', expr_063)
    expr_065: Expr = BinOp(variables[3749], '*', expr_006)
    expr_066: Expr = BinOp(expr_065, '*', expr_000)
    expr_067: Expr = BinOp(variables[3736], '-', variables[3738])
    expr_068: Expr = Func(expr_067, 'sin')
    expr_069: Expr = BinOp(expr_066, '*', expr_068)
    expr_070: Expr = BinOp(expr_064, '-', expr_069)
    expr_071: Expr = BinOp(variables[3748], '*', expr_006)
    expr_072: Expr = BinOp(expr_071, '*', expr_000)
    expr_073: Expr = BinOp(variables[3736], '-', variables[3738])
    expr_074: Expr = BinOp(expr_073, '+', constants[3762])
    expr_075: Expr = Func(expr_074, 'sin')
    expr_076: Expr = BinOp(expr_072, '*', expr_075)
    expr_077: Expr = BinOp(expr_070, '+', expr_076)
    expr_078: Expr = BinOp(variables[3743], '*', expr_077)
    expr_079: Expr = BinOp(variables[3732], '-', expr_078)
    block: Block = Block(name='DGS passive branch RMS shell', uid=3740,
        algebraic_vars=list((variables[3735], variables[3734], variables[3733], variables[3732])),
        in_vars=list((variables[3739], variables[3738], variables[3737], variables[3736])),
        out_vars=list((variables[3735], variables[3734], variables[3733], variables[3732])),
        algebraic_eqs=list((expr_020, expr_039, expr_059, expr_079)),
        parameters=dict(((variables[3749], constants[3755]), (variables[3748], constants[3754]), (variables[3747], constants[3753]), (variables[3746], constants[3752]), (variables[3745], constants[3751]), (variables[3744], constants[3750]))),
        event_dict=dict(((variables[3743], constants[3742]),)),
        api_obj_mapping=dict(((enums.ParamPowerFlowReferenceType.g, variables[3749]), (enums.ParamPowerFlowReferenceType.b, variables[3748]), (enums.ParamPowerFlowReferenceType.bsh, variables[3747]), (enums.ParamPowerFlowReferenceType.shunt_g_pu, variables[3746]), (enums.ParamPowerFlowReferenceType.vtap_f, variables[3745]), (enums.ParamPowerFlowReferenceType.vtap_t, variables[3744]))))
    return block


def _build_block__233(factory: VarFactory, blocks: dict[int, Block]) -> Block:
    """Construct .

    :param factory: Circuit-wide symbolic namespace.
    :param blocks: Already constructed children indexed by stable identity.
    :return: Complete block with its original equations and initialization.
    """
    variables: dict[int, Var] = factory.get_vars_dict()
    constants: dict[int, Const] = factory.get_const_dict()
    derivatives: dict[int, Var] = factory.get_diff_var_dict()
    # Reuse expression objects so shared formulas retain their graph structure.
    block: Block = Block(name='', uid=3741,
        in_vars=list((variables[3739], variables[3738], variables[3737], variables[3736])),
        out_vars=list((variables[3735], variables[3734], variables[3733], variables[3732])),
        external_mapping=dict(((enums.VarPowerFlowReferenceType.Vaf, variables[3738]), (enums.VarPowerFlowReferenceType.Vat, variables[3736]), (enums.VarPowerFlowReferenceType.Vmf, variables[3739]), (enums.VarPowerFlowReferenceType.Vmt, variables[3737]), (enums.VarPowerFlowReferenceType.Pf, variables[3735]), (enums.VarPowerFlowReferenceType.Pt, variables[3734]), (enums.VarPowerFlowReferenceType.Qf, variables[3733]), (enums.VarPowerFlowReferenceType.Qt, variables[3732]))),
        children=list((blocks[3740],)))
    return block


def _build_block_dgs_passive_branch_rms_shell_234(factory: VarFactory, blocks: dict[int, Block]) -> Block:
    """Construct DGS passive branch RMS shell.

    :param factory: Circuit-wide symbolic namespace.
    :param blocks: Already constructed children indexed by stable identity.
    :return: Complete block with its original equations and initialization.
    """
    variables: dict[int, Var] = factory.get_vars_dict()
    constants: dict[int, Const] = factory.get_const_dict()
    derivatives: dict[int, Var] = factory.get_diff_var_dict()
    # Reuse expression objects so shared formulas retain their graph structure.
    expr_000: Expr = BinOp(variables[3623], '/', variables[3629])
    expr_001: Expr = BinOp(expr_000, '**', constants[3730])
    expr_002: Expr = BinOp(variables[3630], '/', constants[3728])
    expr_003: Expr = BinOp(variables[3633], '+', expr_002)
    expr_004: Expr = BinOp(expr_001, '*', expr_003)
    expr_005: Expr = BinOp(variables[3633], '*', expr_000)
    expr_006: Expr = BinOp(variables[3621], '/', variables[3628])
    expr_007: Expr = BinOp(expr_005, '*', expr_006)
    expr_008: Expr = BinOp(variables[3622], '-', variables[3620])
    expr_009: Expr = Func(expr_008, 'cos')
    expr_010: Expr = BinOp(expr_007, '*', expr_009)
    expr_011: Expr = BinOp(expr_004, '-', expr_010)
    expr_012: Expr = BinOp(variables[3632], '*', expr_000)
    expr_013: Expr = BinOp(expr_012, '*', expr_006)
    expr_014: Expr = BinOp(variables[3622], '-', variables[3620])
    expr_015: Expr = BinOp(expr_014, '+', constants[3714])
    expr_016: Expr = Func(expr_015, 'cos')
    expr_017: Expr = BinOp(expr_013, '*', expr_016)
    expr_018: Expr = BinOp(expr_011, '+', expr_017)
    expr_019: Expr = BinOp(variables[3627], '*', expr_018)
    expr_020: Expr = BinOp(variables[3619], '-', expr_019)
    expr_021: Expr = BinOp(expr_006, '**', constants[3707])
    expr_022: Expr = BinOp(variables[3630], '/', constants[3705])
    expr_023: Expr = BinOp(variables[3633], '+', expr_022)
    expr_024: Expr = BinOp(expr_021, '*', expr_023)
    expr_025: Expr = BinOp(variables[3633], '*', expr_006)
    expr_026: Expr = BinOp(expr_025, '*', expr_000)
    expr_027: Expr = BinOp(variables[3620], '-', variables[3622])
    expr_028: Expr = Func(expr_027, 'cos')
    expr_029: Expr = BinOp(expr_026, '*', expr_028)
    expr_030: Expr = BinOp(expr_024, '-', expr_029)
    expr_031: Expr = BinOp(variables[3632], '*', expr_006)
    expr_032: Expr = BinOp(expr_031, '*', expr_000)
    expr_033: Expr = BinOp(variables[3620], '-', variables[3622])
    expr_034: Expr = BinOp(expr_033, '+', constants[3692])
    expr_035: Expr = Func(expr_034, 'cos')
    expr_036: Expr = BinOp(expr_032, '*', expr_035)
    expr_037: Expr = BinOp(expr_030, '+', expr_036)
    expr_038: Expr = BinOp(variables[3627], '*', expr_037)
    expr_039: Expr = BinOp(variables[3618], '-', expr_038)
    expr_040: Expr = BinOp(expr_000, '**', constants[3685])
    expr_041: Expr = UnOp('-', variables[3631])
    expr_042: Expr = BinOp(expr_041, '/', constants[3682])
    expr_043: Expr = BinOp(expr_042, '-', variables[3632])
    expr_044: Expr = BinOp(expr_040, '*', expr_043)
    expr_045: Expr = BinOp(variables[3633], '*', expr_000)
    expr_046: Expr = BinOp(expr_045, '*', expr_006)
    expr_047: Expr = BinOp(variables[3622], '-', variables[3620])
    expr_048: Expr = Func(expr_047, 'sin')
    expr_049: Expr = BinOp(expr_046, '*', expr_048)
    expr_050: Expr = BinOp(expr_044, '-', expr_049)
    expr_051: Expr = BinOp(variables[3632], '*', expr_000)
    expr_052: Expr = BinOp(expr_051, '*', expr_006)
    expr_053: Expr = BinOp(variables[3622], '-', variables[3620])
    expr_054: Expr = BinOp(expr_053, '+', constants[3669])
    expr_055: Expr = Func(expr_054, 'sin')
    expr_056: Expr = BinOp(expr_052, '*', expr_055)
    expr_057: Expr = BinOp(expr_050, '+', expr_056)
    expr_058: Expr = BinOp(variables[3627], '*', expr_057)
    expr_059: Expr = BinOp(variables[3617], '-', expr_058)
    expr_060: Expr = BinOp(expr_006, '**', constants[3662])
    expr_061: Expr = UnOp('-', variables[3631])
    expr_062: Expr = BinOp(expr_061, '/', constants[3659])
    expr_063: Expr = BinOp(expr_062, '-', variables[3632])
    expr_064: Expr = BinOp(expr_060, '*', expr_063)
    expr_065: Expr = BinOp(variables[3633], '*', expr_006)
    expr_066: Expr = BinOp(expr_065, '*', expr_000)
    expr_067: Expr = BinOp(variables[3620], '-', variables[3622])
    expr_068: Expr = Func(expr_067, 'sin')
    expr_069: Expr = BinOp(expr_066, '*', expr_068)
    expr_070: Expr = BinOp(expr_064, '-', expr_069)
    expr_071: Expr = BinOp(variables[3632], '*', expr_006)
    expr_072: Expr = BinOp(expr_071, '*', expr_000)
    expr_073: Expr = BinOp(variables[3620], '-', variables[3622])
    expr_074: Expr = BinOp(expr_073, '+', constants[3646])
    expr_075: Expr = Func(expr_074, 'sin')
    expr_076: Expr = BinOp(expr_072, '*', expr_075)
    expr_077: Expr = BinOp(expr_070, '+', expr_076)
    expr_078: Expr = BinOp(variables[3627], '*', expr_077)
    expr_079: Expr = BinOp(variables[3616], '-', expr_078)
    block: Block = Block(name='DGS passive branch RMS shell', uid=3624,
        algebraic_vars=list((variables[3619], variables[3618], variables[3617], variables[3616])),
        in_vars=list((variables[3623], variables[3622], variables[3621], variables[3620])),
        out_vars=list((variables[3619], variables[3618], variables[3617], variables[3616])),
        algebraic_eqs=list((expr_020, expr_039, expr_059, expr_079)),
        parameters=dict(((variables[3633], constants[3639]), (variables[3632], constants[3638]), (variables[3631], constants[3637]), (variables[3630], constants[3636]), (variables[3629], constants[3635]), (variables[3628], constants[3634]))),
        event_dict=dict(((variables[3627], constants[3626]),)),
        api_obj_mapping=dict(((enums.ParamPowerFlowReferenceType.g, variables[3633]), (enums.ParamPowerFlowReferenceType.b, variables[3632]), (enums.ParamPowerFlowReferenceType.bsh, variables[3631]), (enums.ParamPowerFlowReferenceType.shunt_g_pu, variables[3630]), (enums.ParamPowerFlowReferenceType.vtap_f, variables[3629]), (enums.ParamPowerFlowReferenceType.vtap_t, variables[3628]))))
    return block


def _build_block__235(factory: VarFactory, blocks: dict[int, Block]) -> Block:
    """Construct .

    :param factory: Circuit-wide symbolic namespace.
    :param blocks: Already constructed children indexed by stable identity.
    :return: Complete block with its original equations and initialization.
    """
    variables: dict[int, Var] = factory.get_vars_dict()
    constants: dict[int, Const] = factory.get_const_dict()
    derivatives: dict[int, Var] = factory.get_diff_var_dict()
    # Reuse expression objects so shared formulas retain their graph structure.
    block: Block = Block(name='', uid=3625,
        in_vars=list((variables[3623], variables[3622], variables[3621], variables[3620])),
        out_vars=list((variables[3619], variables[3618], variables[3617], variables[3616])),
        external_mapping=dict(((enums.VarPowerFlowReferenceType.Vaf, variables[3622]), (enums.VarPowerFlowReferenceType.Vat, variables[3620]), (enums.VarPowerFlowReferenceType.Vmf, variables[3623]), (enums.VarPowerFlowReferenceType.Vmt, variables[3621]), (enums.VarPowerFlowReferenceType.Pf, variables[3619]), (enums.VarPowerFlowReferenceType.Pt, variables[3618]), (enums.VarPowerFlowReferenceType.Qf, variables[3617]), (enums.VarPowerFlowReferenceType.Qt, variables[3616]))),
        children=list((blocks[3624],)))
    return block


def _build_block_dgs_passive_branch_rms_shell_236(factory: VarFactory, blocks: dict[int, Block]) -> Block:
    """Construct DGS passive branch RMS shell.

    :param factory: Circuit-wide symbolic namespace.
    :param blocks: Already constructed children indexed by stable identity.
    :return: Complete block with its original equations and initialization.
    """
    variables: dict[int, Var] = factory.get_vars_dict()
    constants: dict[int, Const] = factory.get_const_dict()
    derivatives: dict[int, Var] = factory.get_diff_var_dict()
    # Reuse expression objects so shared formulas retain their graph structure.
    expr_000: Expr = BinOp(variables[3507], '/', variables[3513])
    expr_001: Expr = BinOp(expr_000, '**', constants[3614])
    expr_002: Expr = BinOp(variables[3514], '/', constants[3612])
    expr_003: Expr = BinOp(variables[3517], '+', expr_002)
    expr_004: Expr = BinOp(expr_001, '*', expr_003)
    expr_005: Expr = BinOp(variables[3517], '*', expr_000)
    expr_006: Expr = BinOp(variables[3505], '/', variables[3512])
    expr_007: Expr = BinOp(expr_005, '*', expr_006)
    expr_008: Expr = BinOp(variables[3506], '-', variables[3504])
    expr_009: Expr = Func(expr_008, 'cos')
    expr_010: Expr = BinOp(expr_007, '*', expr_009)
    expr_011: Expr = BinOp(expr_004, '-', expr_010)
    expr_012: Expr = BinOp(variables[3516], '*', expr_000)
    expr_013: Expr = BinOp(expr_012, '*', expr_006)
    expr_014: Expr = BinOp(variables[3506], '-', variables[3504])
    expr_015: Expr = BinOp(expr_014, '+', constants[3598])
    expr_016: Expr = Func(expr_015, 'cos')
    expr_017: Expr = BinOp(expr_013, '*', expr_016)
    expr_018: Expr = BinOp(expr_011, '+', expr_017)
    expr_019: Expr = BinOp(variables[3511], '*', expr_018)
    expr_020: Expr = BinOp(variables[3503], '-', expr_019)
    expr_021: Expr = BinOp(expr_006, '**', constants[3591])
    expr_022: Expr = BinOp(variables[3514], '/', constants[3589])
    expr_023: Expr = BinOp(variables[3517], '+', expr_022)
    expr_024: Expr = BinOp(expr_021, '*', expr_023)
    expr_025: Expr = BinOp(variables[3517], '*', expr_006)
    expr_026: Expr = BinOp(expr_025, '*', expr_000)
    expr_027: Expr = BinOp(variables[3504], '-', variables[3506])
    expr_028: Expr = Func(expr_027, 'cos')
    expr_029: Expr = BinOp(expr_026, '*', expr_028)
    expr_030: Expr = BinOp(expr_024, '-', expr_029)
    expr_031: Expr = BinOp(variables[3516], '*', expr_006)
    expr_032: Expr = BinOp(expr_031, '*', expr_000)
    expr_033: Expr = BinOp(variables[3504], '-', variables[3506])
    expr_034: Expr = BinOp(expr_033, '+', constants[3576])
    expr_035: Expr = Func(expr_034, 'cos')
    expr_036: Expr = BinOp(expr_032, '*', expr_035)
    expr_037: Expr = BinOp(expr_030, '+', expr_036)
    expr_038: Expr = BinOp(variables[3511], '*', expr_037)
    expr_039: Expr = BinOp(variables[3502], '-', expr_038)
    expr_040: Expr = BinOp(expr_000, '**', constants[3569])
    expr_041: Expr = UnOp('-', variables[3515])
    expr_042: Expr = BinOp(expr_041, '/', constants[3566])
    expr_043: Expr = BinOp(expr_042, '-', variables[3516])
    expr_044: Expr = BinOp(expr_040, '*', expr_043)
    expr_045: Expr = BinOp(variables[3517], '*', expr_000)
    expr_046: Expr = BinOp(expr_045, '*', expr_006)
    expr_047: Expr = BinOp(variables[3506], '-', variables[3504])
    expr_048: Expr = Func(expr_047, 'sin')
    expr_049: Expr = BinOp(expr_046, '*', expr_048)
    expr_050: Expr = BinOp(expr_044, '-', expr_049)
    expr_051: Expr = BinOp(variables[3516], '*', expr_000)
    expr_052: Expr = BinOp(expr_051, '*', expr_006)
    expr_053: Expr = BinOp(variables[3506], '-', variables[3504])
    expr_054: Expr = BinOp(expr_053, '+', constants[3553])
    expr_055: Expr = Func(expr_054, 'sin')
    expr_056: Expr = BinOp(expr_052, '*', expr_055)
    expr_057: Expr = BinOp(expr_050, '+', expr_056)
    expr_058: Expr = BinOp(variables[3511], '*', expr_057)
    expr_059: Expr = BinOp(variables[3501], '-', expr_058)
    expr_060: Expr = BinOp(expr_006, '**', constants[3546])
    expr_061: Expr = UnOp('-', variables[3515])
    expr_062: Expr = BinOp(expr_061, '/', constants[3543])
    expr_063: Expr = BinOp(expr_062, '-', variables[3516])
    expr_064: Expr = BinOp(expr_060, '*', expr_063)
    expr_065: Expr = BinOp(variables[3517], '*', expr_006)
    expr_066: Expr = BinOp(expr_065, '*', expr_000)
    expr_067: Expr = BinOp(variables[3504], '-', variables[3506])
    expr_068: Expr = Func(expr_067, 'sin')
    expr_069: Expr = BinOp(expr_066, '*', expr_068)
    expr_070: Expr = BinOp(expr_064, '-', expr_069)
    expr_071: Expr = BinOp(variables[3516], '*', expr_006)
    expr_072: Expr = BinOp(expr_071, '*', expr_000)
    expr_073: Expr = BinOp(variables[3504], '-', variables[3506])
    expr_074: Expr = BinOp(expr_073, '+', constants[3530])
    expr_075: Expr = Func(expr_074, 'sin')
    expr_076: Expr = BinOp(expr_072, '*', expr_075)
    expr_077: Expr = BinOp(expr_070, '+', expr_076)
    expr_078: Expr = BinOp(variables[3511], '*', expr_077)
    expr_079: Expr = BinOp(variables[3500], '-', expr_078)
    block: Block = Block(name='DGS passive branch RMS shell', uid=3508,
        algebraic_vars=list((variables[3503], variables[3502], variables[3501], variables[3500])),
        in_vars=list((variables[3507], variables[3506], variables[3505], variables[3504])),
        out_vars=list((variables[3503], variables[3502], variables[3501], variables[3500])),
        algebraic_eqs=list((expr_020, expr_039, expr_059, expr_079)),
        parameters=dict(((variables[3517], constants[3523]), (variables[3516], constants[3522]), (variables[3515], constants[3521]), (variables[3514], constants[3520]), (variables[3513], constants[3519]), (variables[3512], constants[3518]))),
        event_dict=dict(((variables[3511], constants[3510]),)),
        api_obj_mapping=dict(((enums.ParamPowerFlowReferenceType.g, variables[3517]), (enums.ParamPowerFlowReferenceType.b, variables[3516]), (enums.ParamPowerFlowReferenceType.bsh, variables[3515]), (enums.ParamPowerFlowReferenceType.shunt_g_pu, variables[3514]), (enums.ParamPowerFlowReferenceType.vtap_f, variables[3513]), (enums.ParamPowerFlowReferenceType.vtap_t, variables[3512]))))
    return block


def _build_block__237(factory: VarFactory, blocks: dict[int, Block]) -> Block:
    """Construct .

    :param factory: Circuit-wide symbolic namespace.
    :param blocks: Already constructed children indexed by stable identity.
    :return: Complete block with its original equations and initialization.
    """
    variables: dict[int, Var] = factory.get_vars_dict()
    constants: dict[int, Const] = factory.get_const_dict()
    derivatives: dict[int, Var] = factory.get_diff_var_dict()
    # Reuse expression objects so shared formulas retain their graph structure.
    block: Block = Block(name='', uid=3509,
        in_vars=list((variables[3507], variables[3506], variables[3505], variables[3504])),
        out_vars=list((variables[3503], variables[3502], variables[3501], variables[3500])),
        external_mapping=dict(((enums.VarPowerFlowReferenceType.Vaf, variables[3506]), (enums.VarPowerFlowReferenceType.Vat, variables[3504]), (enums.VarPowerFlowReferenceType.Vmf, variables[3507]), (enums.VarPowerFlowReferenceType.Vmt, variables[3505]), (enums.VarPowerFlowReferenceType.Pf, variables[3503]), (enums.VarPowerFlowReferenceType.Pt, variables[3502]), (enums.VarPowerFlowReferenceType.Qf, variables[3501]), (enums.VarPowerFlowReferenceType.Qt, variables[3500]))),
        children=list((blocks[3508],)))
    return block


def _build_block_dgs_passive_branch_rms_shell_238(factory: VarFactory, blocks: dict[int, Block]) -> Block:
    """Construct DGS passive branch RMS shell.

    :param factory: Circuit-wide symbolic namespace.
    :param blocks: Already constructed children indexed by stable identity.
    :return: Complete block with its original equations and initialization.
    """
    variables: dict[int, Var] = factory.get_vars_dict()
    constants: dict[int, Const] = factory.get_const_dict()
    derivatives: dict[int, Var] = factory.get_diff_var_dict()
    # Reuse expression objects so shared formulas retain their graph structure.
    expr_000: Expr = BinOp(variables[3391], '/', variables[3397])
    expr_001: Expr = BinOp(expr_000, '**', constants[3498])
    expr_002: Expr = BinOp(variables[3398], '/', constants[3496])
    expr_003: Expr = BinOp(variables[3401], '+', expr_002)
    expr_004: Expr = BinOp(expr_001, '*', expr_003)
    expr_005: Expr = BinOp(variables[3401], '*', expr_000)
    expr_006: Expr = BinOp(variables[3389], '/', variables[3396])
    expr_007: Expr = BinOp(expr_005, '*', expr_006)
    expr_008: Expr = BinOp(variables[3390], '-', variables[3388])
    expr_009: Expr = Func(expr_008, 'cos')
    expr_010: Expr = BinOp(expr_007, '*', expr_009)
    expr_011: Expr = BinOp(expr_004, '-', expr_010)
    expr_012: Expr = BinOp(variables[3400], '*', expr_000)
    expr_013: Expr = BinOp(expr_012, '*', expr_006)
    expr_014: Expr = BinOp(variables[3390], '-', variables[3388])
    expr_015: Expr = BinOp(expr_014, '+', constants[3482])
    expr_016: Expr = Func(expr_015, 'cos')
    expr_017: Expr = BinOp(expr_013, '*', expr_016)
    expr_018: Expr = BinOp(expr_011, '+', expr_017)
    expr_019: Expr = BinOp(variables[3395], '*', expr_018)
    expr_020: Expr = BinOp(variables[3387], '-', expr_019)
    expr_021: Expr = BinOp(expr_006, '**', constants[3475])
    expr_022: Expr = BinOp(variables[3398], '/', constants[3473])
    expr_023: Expr = BinOp(variables[3401], '+', expr_022)
    expr_024: Expr = BinOp(expr_021, '*', expr_023)
    expr_025: Expr = BinOp(variables[3401], '*', expr_006)
    expr_026: Expr = BinOp(expr_025, '*', expr_000)
    expr_027: Expr = BinOp(variables[3388], '-', variables[3390])
    expr_028: Expr = Func(expr_027, 'cos')
    expr_029: Expr = BinOp(expr_026, '*', expr_028)
    expr_030: Expr = BinOp(expr_024, '-', expr_029)
    expr_031: Expr = BinOp(variables[3400], '*', expr_006)
    expr_032: Expr = BinOp(expr_031, '*', expr_000)
    expr_033: Expr = BinOp(variables[3388], '-', variables[3390])
    expr_034: Expr = BinOp(expr_033, '+', constants[3460])
    expr_035: Expr = Func(expr_034, 'cos')
    expr_036: Expr = BinOp(expr_032, '*', expr_035)
    expr_037: Expr = BinOp(expr_030, '+', expr_036)
    expr_038: Expr = BinOp(variables[3395], '*', expr_037)
    expr_039: Expr = BinOp(variables[3386], '-', expr_038)
    expr_040: Expr = BinOp(expr_000, '**', constants[3453])
    expr_041: Expr = UnOp('-', variables[3399])
    expr_042: Expr = BinOp(expr_041, '/', constants[3450])
    expr_043: Expr = BinOp(expr_042, '-', variables[3400])
    expr_044: Expr = BinOp(expr_040, '*', expr_043)
    expr_045: Expr = BinOp(variables[3401], '*', expr_000)
    expr_046: Expr = BinOp(expr_045, '*', expr_006)
    expr_047: Expr = BinOp(variables[3390], '-', variables[3388])
    expr_048: Expr = Func(expr_047, 'sin')
    expr_049: Expr = BinOp(expr_046, '*', expr_048)
    expr_050: Expr = BinOp(expr_044, '-', expr_049)
    expr_051: Expr = BinOp(variables[3400], '*', expr_000)
    expr_052: Expr = BinOp(expr_051, '*', expr_006)
    expr_053: Expr = BinOp(variables[3390], '-', variables[3388])
    expr_054: Expr = BinOp(expr_053, '+', constants[3437])
    expr_055: Expr = Func(expr_054, 'sin')
    expr_056: Expr = BinOp(expr_052, '*', expr_055)
    expr_057: Expr = BinOp(expr_050, '+', expr_056)
    expr_058: Expr = BinOp(variables[3395], '*', expr_057)
    expr_059: Expr = BinOp(variables[3385], '-', expr_058)
    expr_060: Expr = BinOp(expr_006, '**', constants[3430])
    expr_061: Expr = UnOp('-', variables[3399])
    expr_062: Expr = BinOp(expr_061, '/', constants[3427])
    expr_063: Expr = BinOp(expr_062, '-', variables[3400])
    expr_064: Expr = BinOp(expr_060, '*', expr_063)
    expr_065: Expr = BinOp(variables[3401], '*', expr_006)
    expr_066: Expr = BinOp(expr_065, '*', expr_000)
    expr_067: Expr = BinOp(variables[3388], '-', variables[3390])
    expr_068: Expr = Func(expr_067, 'sin')
    expr_069: Expr = BinOp(expr_066, '*', expr_068)
    expr_070: Expr = BinOp(expr_064, '-', expr_069)
    expr_071: Expr = BinOp(variables[3400], '*', expr_006)
    expr_072: Expr = BinOp(expr_071, '*', expr_000)
    expr_073: Expr = BinOp(variables[3388], '-', variables[3390])
    expr_074: Expr = BinOp(expr_073, '+', constants[3414])
    expr_075: Expr = Func(expr_074, 'sin')
    expr_076: Expr = BinOp(expr_072, '*', expr_075)
    expr_077: Expr = BinOp(expr_070, '+', expr_076)
    expr_078: Expr = BinOp(variables[3395], '*', expr_077)
    expr_079: Expr = BinOp(variables[3384], '-', expr_078)
    block: Block = Block(name='DGS passive branch RMS shell', uid=3392,
        algebraic_vars=list((variables[3387], variables[3386], variables[3385], variables[3384])),
        in_vars=list((variables[3391], variables[3390], variables[3389], variables[3388])),
        out_vars=list((variables[3387], variables[3386], variables[3385], variables[3384])),
        algebraic_eqs=list((expr_020, expr_039, expr_059, expr_079)),
        parameters=dict(((variables[3401], constants[3407]), (variables[3400], constants[3406]), (variables[3399], constants[3405]), (variables[3398], constants[3404]), (variables[3397], constants[3403]), (variables[3396], constants[3402]))),
        event_dict=dict(((variables[3395], constants[3394]),)),
        api_obj_mapping=dict(((enums.ParamPowerFlowReferenceType.g, variables[3401]), (enums.ParamPowerFlowReferenceType.b, variables[3400]), (enums.ParamPowerFlowReferenceType.bsh, variables[3399]), (enums.ParamPowerFlowReferenceType.shunt_g_pu, variables[3398]), (enums.ParamPowerFlowReferenceType.vtap_f, variables[3397]), (enums.ParamPowerFlowReferenceType.vtap_t, variables[3396]))))
    return block


def _build_block__239(factory: VarFactory, blocks: dict[int, Block]) -> Block:
    """Construct .

    :param factory: Circuit-wide symbolic namespace.
    :param blocks: Already constructed children indexed by stable identity.
    :return: Complete block with its original equations and initialization.
    """
    variables: dict[int, Var] = factory.get_vars_dict()
    constants: dict[int, Const] = factory.get_const_dict()
    derivatives: dict[int, Var] = factory.get_diff_var_dict()
    # Reuse expression objects so shared formulas retain their graph structure.
    block: Block = Block(name='', uid=3393,
        in_vars=list((variables[3391], variables[3390], variables[3389], variables[3388])),
        out_vars=list((variables[3387], variables[3386], variables[3385], variables[3384])),
        external_mapping=dict(((enums.VarPowerFlowReferenceType.Vaf, variables[3390]), (enums.VarPowerFlowReferenceType.Vat, variables[3388]), (enums.VarPowerFlowReferenceType.Vmf, variables[3391]), (enums.VarPowerFlowReferenceType.Vmt, variables[3389]), (enums.VarPowerFlowReferenceType.Pf, variables[3387]), (enums.VarPowerFlowReferenceType.Pt, variables[3386]), (enums.VarPowerFlowReferenceType.Qf, variables[3385]), (enums.VarPowerFlowReferenceType.Qt, variables[3384]))),
        children=list((blocks[3392],)))
    return block


def _build_block_dgs_passive_branch_rms_shell_240(factory: VarFactory, blocks: dict[int, Block]) -> Block:
    """Construct DGS passive branch RMS shell.

    :param factory: Circuit-wide symbolic namespace.
    :param blocks: Already constructed children indexed by stable identity.
    :return: Complete block with its original equations and initialization.
    """
    variables: dict[int, Var] = factory.get_vars_dict()
    constants: dict[int, Const] = factory.get_const_dict()
    derivatives: dict[int, Var] = factory.get_diff_var_dict()
    # Reuse expression objects so shared formulas retain their graph structure.
    expr_000: Expr = BinOp(variables[3275], '/', variables[3281])
    expr_001: Expr = BinOp(expr_000, '**', constants[3382])
    expr_002: Expr = BinOp(variables[3282], '/', constants[3380])
    expr_003: Expr = BinOp(variables[3285], '+', expr_002)
    expr_004: Expr = BinOp(expr_001, '*', expr_003)
    expr_005: Expr = BinOp(variables[3285], '*', expr_000)
    expr_006: Expr = BinOp(variables[3273], '/', variables[3280])
    expr_007: Expr = BinOp(expr_005, '*', expr_006)
    expr_008: Expr = BinOp(variables[3274], '-', variables[3272])
    expr_009: Expr = Func(expr_008, 'cos')
    expr_010: Expr = BinOp(expr_007, '*', expr_009)
    expr_011: Expr = BinOp(expr_004, '-', expr_010)
    expr_012: Expr = BinOp(variables[3284], '*', expr_000)
    expr_013: Expr = BinOp(expr_012, '*', expr_006)
    expr_014: Expr = BinOp(variables[3274], '-', variables[3272])
    expr_015: Expr = BinOp(expr_014, '+', constants[3366])
    expr_016: Expr = Func(expr_015, 'cos')
    expr_017: Expr = BinOp(expr_013, '*', expr_016)
    expr_018: Expr = BinOp(expr_011, '+', expr_017)
    expr_019: Expr = BinOp(variables[3279], '*', expr_018)
    expr_020: Expr = BinOp(variables[3271], '-', expr_019)
    expr_021: Expr = BinOp(expr_006, '**', constants[3359])
    expr_022: Expr = BinOp(variables[3282], '/', constants[3357])
    expr_023: Expr = BinOp(variables[3285], '+', expr_022)
    expr_024: Expr = BinOp(expr_021, '*', expr_023)
    expr_025: Expr = BinOp(variables[3285], '*', expr_006)
    expr_026: Expr = BinOp(expr_025, '*', expr_000)
    expr_027: Expr = BinOp(variables[3272], '-', variables[3274])
    expr_028: Expr = Func(expr_027, 'cos')
    expr_029: Expr = BinOp(expr_026, '*', expr_028)
    expr_030: Expr = BinOp(expr_024, '-', expr_029)
    expr_031: Expr = BinOp(variables[3284], '*', expr_006)
    expr_032: Expr = BinOp(expr_031, '*', expr_000)
    expr_033: Expr = BinOp(variables[3272], '-', variables[3274])
    expr_034: Expr = BinOp(expr_033, '+', constants[3344])
    expr_035: Expr = Func(expr_034, 'cos')
    expr_036: Expr = BinOp(expr_032, '*', expr_035)
    expr_037: Expr = BinOp(expr_030, '+', expr_036)
    expr_038: Expr = BinOp(variables[3279], '*', expr_037)
    expr_039: Expr = BinOp(variables[3270], '-', expr_038)
    expr_040: Expr = BinOp(expr_000, '**', constants[3337])
    expr_041: Expr = UnOp('-', variables[3283])
    expr_042: Expr = BinOp(expr_041, '/', constants[3334])
    expr_043: Expr = BinOp(expr_042, '-', variables[3284])
    expr_044: Expr = BinOp(expr_040, '*', expr_043)
    expr_045: Expr = BinOp(variables[3285], '*', expr_000)
    expr_046: Expr = BinOp(expr_045, '*', expr_006)
    expr_047: Expr = BinOp(variables[3274], '-', variables[3272])
    expr_048: Expr = Func(expr_047, 'sin')
    expr_049: Expr = BinOp(expr_046, '*', expr_048)
    expr_050: Expr = BinOp(expr_044, '-', expr_049)
    expr_051: Expr = BinOp(variables[3284], '*', expr_000)
    expr_052: Expr = BinOp(expr_051, '*', expr_006)
    expr_053: Expr = BinOp(variables[3274], '-', variables[3272])
    expr_054: Expr = BinOp(expr_053, '+', constants[3321])
    expr_055: Expr = Func(expr_054, 'sin')
    expr_056: Expr = BinOp(expr_052, '*', expr_055)
    expr_057: Expr = BinOp(expr_050, '+', expr_056)
    expr_058: Expr = BinOp(variables[3279], '*', expr_057)
    expr_059: Expr = BinOp(variables[3269], '-', expr_058)
    expr_060: Expr = BinOp(expr_006, '**', constants[3314])
    expr_061: Expr = UnOp('-', variables[3283])
    expr_062: Expr = BinOp(expr_061, '/', constants[3311])
    expr_063: Expr = BinOp(expr_062, '-', variables[3284])
    expr_064: Expr = BinOp(expr_060, '*', expr_063)
    expr_065: Expr = BinOp(variables[3285], '*', expr_006)
    expr_066: Expr = BinOp(expr_065, '*', expr_000)
    expr_067: Expr = BinOp(variables[3272], '-', variables[3274])
    expr_068: Expr = Func(expr_067, 'sin')
    expr_069: Expr = BinOp(expr_066, '*', expr_068)
    expr_070: Expr = BinOp(expr_064, '-', expr_069)
    expr_071: Expr = BinOp(variables[3284], '*', expr_006)
    expr_072: Expr = BinOp(expr_071, '*', expr_000)
    expr_073: Expr = BinOp(variables[3272], '-', variables[3274])
    expr_074: Expr = BinOp(expr_073, '+', constants[3298])
    expr_075: Expr = Func(expr_074, 'sin')
    expr_076: Expr = BinOp(expr_072, '*', expr_075)
    expr_077: Expr = BinOp(expr_070, '+', expr_076)
    expr_078: Expr = BinOp(variables[3279], '*', expr_077)
    expr_079: Expr = BinOp(variables[3268], '-', expr_078)
    block: Block = Block(name='DGS passive branch RMS shell', uid=3276,
        algebraic_vars=list((variables[3271], variables[3270], variables[3269], variables[3268])),
        in_vars=list((variables[3275], variables[3274], variables[3273], variables[3272])),
        out_vars=list((variables[3271], variables[3270], variables[3269], variables[3268])),
        algebraic_eqs=list((expr_020, expr_039, expr_059, expr_079)),
        parameters=dict(((variables[3285], constants[3291]), (variables[3284], constants[3290]), (variables[3283], constants[3289]), (variables[3282], constants[3288]), (variables[3281], constants[3287]), (variables[3280], constants[3286]))),
        event_dict=dict(((variables[3279], constants[3278]),)),
        api_obj_mapping=dict(((enums.ParamPowerFlowReferenceType.g, variables[3285]), (enums.ParamPowerFlowReferenceType.b, variables[3284]), (enums.ParamPowerFlowReferenceType.bsh, variables[3283]), (enums.ParamPowerFlowReferenceType.shunt_g_pu, variables[3282]), (enums.ParamPowerFlowReferenceType.vtap_f, variables[3281]), (enums.ParamPowerFlowReferenceType.vtap_t, variables[3280]))))
    return block


def _build_block__241(factory: VarFactory, blocks: dict[int, Block]) -> Block:
    """Construct .

    :param factory: Circuit-wide symbolic namespace.
    :param blocks: Already constructed children indexed by stable identity.
    :return: Complete block with its original equations and initialization.
    """
    variables: dict[int, Var] = factory.get_vars_dict()
    constants: dict[int, Const] = factory.get_const_dict()
    derivatives: dict[int, Var] = factory.get_diff_var_dict()
    # Reuse expression objects so shared formulas retain their graph structure.
    block: Block = Block(name='', uid=3277,
        in_vars=list((variables[3275], variables[3274], variables[3273], variables[3272])),
        out_vars=list((variables[3271], variables[3270], variables[3269], variables[3268])),
        external_mapping=dict(((enums.VarPowerFlowReferenceType.Vaf, variables[3274]), (enums.VarPowerFlowReferenceType.Vat, variables[3272]), (enums.VarPowerFlowReferenceType.Vmf, variables[3275]), (enums.VarPowerFlowReferenceType.Vmt, variables[3273]), (enums.VarPowerFlowReferenceType.Pf, variables[3271]), (enums.VarPowerFlowReferenceType.Pt, variables[3270]), (enums.VarPowerFlowReferenceType.Qf, variables[3269]), (enums.VarPowerFlowReferenceType.Qt, variables[3268]))),
        children=list((blocks[3276],)))
    return block


def _build_block__242(factory: VarFactory, blocks: dict[int, Block]) -> Block:
    """Construct .

    :param factory: Circuit-wide symbolic namespace.
    :param blocks: Already constructed children indexed by stable identity.
    :return: Complete block with its original equations and initialization.
    """
    variables: dict[int, Var] = factory.get_vars_dict()
    constants: dict[int, Const] = factory.get_const_dict()
    derivatives: dict[int, Var] = factory.get_diff_var_dict()
    # Reuse expression objects so shared formulas retain their graph structure.
    expr_000: Expr = BinOp(variables[3118], '**', constants[3267])
    expr_001: Expr = BinOp(variables[3128], '/', constants[3265])
    expr_002: Expr = BinOp(expr_001, '+', variables[3130])
    expr_003: Expr = BinOp(expr_000, '*', expr_002)
    expr_004: Expr = BinOp(variables[3126], '*', variables[3124])
    expr_005: Expr = BinOp(expr_004, '**', constants[3260])
    expr_006: Expr = BinOp(expr_003, '/', expr_005)
    expr_007: Expr = BinOp(variables[3126], '*', variables[3124])
    expr_008: Expr = BinOp(expr_007, '*', variables[3123])
    expr_009: Expr = BinOp(variables[3130], '/', expr_008)
    expr_010: Expr = BinOp(expr_009, '*', variables[3118])
    expr_011: Expr = BinOp(expr_010, '*', variables[3116])
    expr_012: Expr = BinOp(variables[3117], '-', variables[3115])
    expr_013: Expr = BinOp(expr_012, '-', variables[3125])
    expr_014: Expr = Func(expr_013, 'cos')
    expr_015: Expr = BinOp(expr_011, '*', expr_014)
    expr_016: Expr = BinOp(expr_006, '-', expr_015)
    expr_017: Expr = BinOp(variables[3126], '*', variables[3124])
    expr_018: Expr = BinOp(expr_017, '*', variables[3123])
    expr_019: Expr = BinOp(variables[3129], '/', expr_018)
    expr_020: Expr = BinOp(expr_019, '*', variables[3118])
    expr_021: Expr = BinOp(expr_020, '*', variables[3116])
    expr_022: Expr = BinOp(expr_012, '-', variables[3125])
    expr_023: Expr = BinOp(expr_022, '-', constants[3241])
    expr_024: Expr = Func(expr_023, 'sin')
    expr_025: Expr = BinOp(expr_021, '*', expr_024)
    expr_026: Expr = BinOp(expr_016, '-', expr_025)
    expr_027: Expr = BinOp(variables[3122], '*', expr_026)
    expr_028: Expr = BinOp(variables[3114], '-', expr_027)
    expr_029: Expr = BinOp(variables[3118], '**', constants[3234])
    expr_030: Expr = UnOp('-', expr_029)
    expr_031: Expr = BinOp(variables[3127], '/', constants[3231])
    expr_032: Expr = BinOp(expr_031, '+', variables[3129])
    expr_033: Expr = BinOp(expr_030, '*', expr_032)
    expr_034: Expr = BinOp(variables[3126], '*', variables[3124])
    expr_035: Expr = BinOp(expr_034, '**', constants[3226])
    expr_036: Expr = BinOp(expr_033, '/', expr_035)
    expr_037: Expr = BinOp(variables[3126], '*', variables[3124])
    expr_038: Expr = BinOp(expr_037, '*', variables[3123])
    expr_039: Expr = BinOp(variables[3130], '/', expr_038)
    expr_040: Expr = BinOp(expr_039, '*', variables[3118])
    expr_041: Expr = BinOp(expr_040, '*', variables[3116])
    expr_042: Expr = BinOp(expr_012, '-', variables[3125])
    expr_043: Expr = Func(expr_042, 'sin')
    expr_044: Expr = BinOp(expr_041, '*', expr_043)
    expr_045: Expr = BinOp(expr_036, '-', expr_044)
    expr_046: Expr = BinOp(variables[3126], '*', variables[3124])
    expr_047: Expr = BinOp(expr_046, '*', variables[3123])
    expr_048: Expr = BinOp(variables[3129], '/', expr_047)
    expr_049: Expr = BinOp(expr_048, '*', variables[3118])
    expr_050: Expr = BinOp(expr_049, '*', variables[3116])
    expr_051: Expr = BinOp(expr_012, '-', variables[3125])
    expr_052: Expr = BinOp(expr_051, '-', constants[3208])
    expr_053: Expr = Func(expr_052, 'cos')
    expr_054: Expr = BinOp(expr_050, '*', expr_053)
    expr_055: Expr = BinOp(expr_045, '+', expr_054)
    expr_056: Expr = BinOp(variables[3122], '*', expr_055)
    expr_057: Expr = BinOp(variables[3113], '-', expr_056)
    expr_058: Expr = BinOp(variables[3116], '**', constants[3201])
    expr_059: Expr = BinOp(variables[3128], '/', constants[3199])
    expr_060: Expr = BinOp(expr_059, '+', variables[3130])
    expr_061: Expr = BinOp(expr_058, '*', expr_060)
    expr_062: Expr = BinOp(variables[3123], '**', constants[3195])
    expr_063: Expr = BinOp(expr_061, '/', expr_062)
    expr_064: Expr = BinOp(variables[3126], '*', variables[3124])
    expr_065: Expr = BinOp(expr_064, '*', variables[3123])
    expr_066: Expr = BinOp(variables[3130], '/', expr_065)
    expr_067: Expr = BinOp(expr_066, '*', variables[3116])
    expr_068: Expr = BinOp(expr_067, '*', variables[3118])
    expr_069: Expr = BinOp(expr_012, '-', variables[3125])
    expr_070: Expr = Func(expr_069, 'cos')
    expr_071: Expr = BinOp(expr_068, '*', expr_070)
    expr_072: Expr = BinOp(expr_063, '-', expr_071)
    expr_073: Expr = BinOp(variables[3126], '*', variables[3124])
    expr_074: Expr = BinOp(expr_073, '*', variables[3123])
    expr_075: Expr = BinOp(variables[3129], '/', expr_074)
    expr_076: Expr = BinOp(expr_075, '*', variables[3116])
    expr_077: Expr = BinOp(expr_076, '*', variables[3118])
    expr_078: Expr = BinOp(expr_012, '-', variables[3125])
    expr_079: Expr = BinOp(expr_078, '-', constants[3177])
    expr_080: Expr = Func(expr_079, 'sin')
    expr_081: Expr = BinOp(expr_077, '*', expr_080)
    expr_082: Expr = BinOp(expr_072, '+', expr_081)
    expr_083: Expr = BinOp(variables[3122], '*', expr_082)
    expr_084: Expr = BinOp(variables[3112], '-', expr_083)
    expr_085: Expr = BinOp(variables[3116], '**', constants[3170])
    expr_086: Expr = UnOp('-', expr_085)
    expr_087: Expr = BinOp(variables[3127], '/', constants[3167])
    expr_088: Expr = BinOp(expr_087, '+', variables[3129])
    expr_089: Expr = BinOp(expr_086, '*', expr_088)
    expr_090: Expr = BinOp(variables[3123], '**', constants[3163])
    expr_091: Expr = BinOp(expr_089, '/', expr_090)
    expr_092: Expr = BinOp(variables[3126], '*', variables[3124])
    expr_093: Expr = BinOp(expr_092, '*', variables[3123])
    expr_094: Expr = BinOp(variables[3130], '/', expr_093)
    expr_095: Expr = BinOp(expr_094, '*', variables[3116])
    expr_096: Expr = BinOp(expr_095, '*', variables[3118])
    expr_097: Expr = BinOp(expr_012, '-', variables[3125])
    expr_098: Expr = Func(expr_097, 'sin')
    expr_099: Expr = BinOp(expr_096, '*', expr_098)
    expr_100: Expr = BinOp(expr_091, '+', expr_099)
    expr_101: Expr = BinOp(variables[3126], '*', variables[3124])
    expr_102: Expr = BinOp(expr_101, '*', variables[3123])
    expr_103: Expr = BinOp(variables[3129], '/', expr_102)
    expr_104: Expr = BinOp(expr_103, '*', variables[3116])
    expr_105: Expr = BinOp(expr_104, '*', variables[3118])
    expr_106: Expr = BinOp(expr_012, '-', variables[3125])
    expr_107: Expr = BinOp(expr_106, '-', constants[3145])
    expr_108: Expr = Func(expr_107, 'cos')
    expr_109: Expr = BinOp(expr_105, '*', expr_108)
    expr_110: Expr = BinOp(expr_100, '+', expr_109)
    expr_111: Expr = BinOp(variables[3122], '*', expr_110)
    expr_112: Expr = BinOp(variables[3111], '-', expr_111)
    block: Block = Block(name='', uid=3119,
        algebraic_vars=list((variables[3114], variables[3113], variables[3112], variables[3111])),
        in_vars=list((variables[3118], variables[3117], variables[3116], variables[3115])),
        out_vars=list((variables[3114], variables[3113], variables[3112], variables[3111])),
        algebraic_eqs=list((expr_028, expr_057, expr_084, expr_112)),
        parameters=dict(((variables[3130], constants[3138]), (variables[3129], constants[3137]), (variables[3128], constants[3136]), (variables[3127], constants[3135]), (variables[3126], constants[3134]), (variables[3125], constants[3133]), (variables[3124], constants[3132]), (variables[3123], constants[3131]))),
        event_dict=dict(((variables[3122], constants[3121]),)),
        external_mapping=dict(((enums.VarPowerFlowReferenceType.Pf, variables[3114]), (enums.VarPowerFlowReferenceType.Pt, variables[3112]), (enums.VarPowerFlowReferenceType.Qf, variables[3113]), (enums.VarPowerFlowReferenceType.Qt, variables[3111]), (enums.VarPowerFlowReferenceType.Vaf, variables[3117]), (enums.VarPowerFlowReferenceType.Vmf, variables[3118]), (enums.VarPowerFlowReferenceType.Vmt, variables[3116]), (enums.VarPowerFlowReferenceType.Vat, variables[3115]))),
        api_obj_mapping=dict(((enums.ParamPowerFlowReferenceType.g, variables[3130]), (enums.ParamPowerFlowReferenceType.b, variables[3129]), (enums.ParamPowerFlowReferenceType.gFe, variables[3128]), (enums.ParamPowerFlowReferenceType.bsh, variables[3127]), (enums.ParamPowerFlowReferenceType.tap_module, variables[3126]), (enums.ParamPowerFlowReferenceType.tap_phase, variables[3125]), (enums.ParamPowerFlowReferenceType.vtap_f, variables[3124]), (enums.ParamPowerFlowReferenceType.vtap_t, variables[3123]))))
    return block


def _build_block__243(factory: VarFactory, blocks: dict[int, Block]) -> Block:
    """Construct .

    :param factory: Circuit-wide symbolic namespace.
    :param blocks: Already constructed children indexed by stable identity.
    :return: Complete block with its original equations and initialization.
    """
    variables: dict[int, Var] = factory.get_vars_dict()
    constants: dict[int, Const] = factory.get_const_dict()
    derivatives: dict[int, Var] = factory.get_diff_var_dict()
    # Reuse expression objects so shared formulas retain their graph structure.
    block: Block = Block(name='', uid=3120,
        in_vars=list((variables[3118], variables[3117], variables[3116], variables[3115])),
        out_vars=list((variables[3114], variables[3113], variables[3112], variables[3111])),
        external_mapping=dict(((enums.VarPowerFlowReferenceType.Pf, variables[3114]), (enums.VarPowerFlowReferenceType.Pt, variables[3112]), (enums.VarPowerFlowReferenceType.Qf, variables[3113]), (enums.VarPowerFlowReferenceType.Qt, variables[3111]), (enums.VarPowerFlowReferenceType.Vaf, variables[3117]), (enums.VarPowerFlowReferenceType.Vmf, variables[3118]), (enums.VarPowerFlowReferenceType.Vmt, variables[3116]), (enums.VarPowerFlowReferenceType.Vat, variables[3115]))),
        children=list((blocks[3119],)))
    return block


def _build_block__244(factory: VarFactory, blocks: dict[int, Block]) -> Block:
    """Construct .

    :param factory: Circuit-wide symbolic namespace.
    :param blocks: Already constructed children indexed by stable identity.
    :return: Complete block with its original equations and initialization.
    """
    variables: dict[int, Var] = factory.get_vars_dict()
    constants: dict[int, Const] = factory.get_const_dict()
    derivatives: dict[int, Var] = factory.get_diff_var_dict()
    # Reuse expression objects so shared formulas retain their graph structure.
    expr_000: Expr = BinOp(variables[2961], '**', constants[3110])
    expr_001: Expr = BinOp(variables[2971], '/', constants[3108])
    expr_002: Expr = BinOp(expr_001, '+', variables[2973])
    expr_003: Expr = BinOp(expr_000, '*', expr_002)
    expr_004: Expr = BinOp(variables[2969], '*', variables[2967])
    expr_005: Expr = BinOp(expr_004, '**', constants[3103])
    expr_006: Expr = BinOp(expr_003, '/', expr_005)
    expr_007: Expr = BinOp(variables[2969], '*', variables[2967])
    expr_008: Expr = BinOp(expr_007, '*', variables[2966])
    expr_009: Expr = BinOp(variables[2973], '/', expr_008)
    expr_010: Expr = BinOp(expr_009, '*', variables[2961])
    expr_011: Expr = BinOp(expr_010, '*', variables[2959])
    expr_012: Expr = BinOp(variables[2960], '-', variables[2958])
    expr_013: Expr = BinOp(expr_012, '-', variables[2968])
    expr_014: Expr = Func(expr_013, 'cos')
    expr_015: Expr = BinOp(expr_011, '*', expr_014)
    expr_016: Expr = BinOp(expr_006, '-', expr_015)
    expr_017: Expr = BinOp(variables[2969], '*', variables[2967])
    expr_018: Expr = BinOp(expr_017, '*', variables[2966])
    expr_019: Expr = BinOp(variables[2972], '/', expr_018)
    expr_020: Expr = BinOp(expr_019, '*', variables[2961])
    expr_021: Expr = BinOp(expr_020, '*', variables[2959])
    expr_022: Expr = BinOp(expr_012, '-', variables[2968])
    expr_023: Expr = BinOp(expr_022, '-', constants[3084])
    expr_024: Expr = Func(expr_023, 'sin')
    expr_025: Expr = BinOp(expr_021, '*', expr_024)
    expr_026: Expr = BinOp(expr_016, '-', expr_025)
    expr_027: Expr = BinOp(variables[2965], '*', expr_026)
    expr_028: Expr = BinOp(variables[2957], '-', expr_027)
    expr_029: Expr = BinOp(variables[2961], '**', constants[3077])
    expr_030: Expr = UnOp('-', expr_029)
    expr_031: Expr = BinOp(variables[2970], '/', constants[3074])
    expr_032: Expr = BinOp(expr_031, '+', variables[2972])
    expr_033: Expr = BinOp(expr_030, '*', expr_032)
    expr_034: Expr = BinOp(variables[2969], '*', variables[2967])
    expr_035: Expr = BinOp(expr_034, '**', constants[3069])
    expr_036: Expr = BinOp(expr_033, '/', expr_035)
    expr_037: Expr = BinOp(variables[2969], '*', variables[2967])
    expr_038: Expr = BinOp(expr_037, '*', variables[2966])
    expr_039: Expr = BinOp(variables[2973], '/', expr_038)
    expr_040: Expr = BinOp(expr_039, '*', variables[2961])
    expr_041: Expr = BinOp(expr_040, '*', variables[2959])
    expr_042: Expr = BinOp(expr_012, '-', variables[2968])
    expr_043: Expr = Func(expr_042, 'sin')
    expr_044: Expr = BinOp(expr_041, '*', expr_043)
    expr_045: Expr = BinOp(expr_036, '-', expr_044)
    expr_046: Expr = BinOp(variables[2969], '*', variables[2967])
    expr_047: Expr = BinOp(expr_046, '*', variables[2966])
    expr_048: Expr = BinOp(variables[2972], '/', expr_047)
    expr_049: Expr = BinOp(expr_048, '*', variables[2961])
    expr_050: Expr = BinOp(expr_049, '*', variables[2959])
    expr_051: Expr = BinOp(expr_012, '-', variables[2968])
    expr_052: Expr = BinOp(expr_051, '-', constants[3051])
    expr_053: Expr = Func(expr_052, 'cos')
    expr_054: Expr = BinOp(expr_050, '*', expr_053)
    expr_055: Expr = BinOp(expr_045, '+', expr_054)
    expr_056: Expr = BinOp(variables[2965], '*', expr_055)
    expr_057: Expr = BinOp(variables[2956], '-', expr_056)
    expr_058: Expr = BinOp(variables[2959], '**', constants[3044])
    expr_059: Expr = BinOp(variables[2971], '/', constants[3042])
    expr_060: Expr = BinOp(expr_059, '+', variables[2973])
    expr_061: Expr = BinOp(expr_058, '*', expr_060)
    expr_062: Expr = BinOp(variables[2966], '**', constants[3038])
    expr_063: Expr = BinOp(expr_061, '/', expr_062)
    expr_064: Expr = BinOp(variables[2969], '*', variables[2967])
    expr_065: Expr = BinOp(expr_064, '*', variables[2966])
    expr_066: Expr = BinOp(variables[2973], '/', expr_065)
    expr_067: Expr = BinOp(expr_066, '*', variables[2959])
    expr_068: Expr = BinOp(expr_067, '*', variables[2961])
    expr_069: Expr = BinOp(expr_012, '-', variables[2968])
    expr_070: Expr = Func(expr_069, 'cos')
    expr_071: Expr = BinOp(expr_068, '*', expr_070)
    expr_072: Expr = BinOp(expr_063, '-', expr_071)
    expr_073: Expr = BinOp(variables[2969], '*', variables[2967])
    expr_074: Expr = BinOp(expr_073, '*', variables[2966])
    expr_075: Expr = BinOp(variables[2972], '/', expr_074)
    expr_076: Expr = BinOp(expr_075, '*', variables[2959])
    expr_077: Expr = BinOp(expr_076, '*', variables[2961])
    expr_078: Expr = BinOp(expr_012, '-', variables[2968])
    expr_079: Expr = BinOp(expr_078, '-', constants[3020])
    expr_080: Expr = Func(expr_079, 'sin')
    expr_081: Expr = BinOp(expr_077, '*', expr_080)
    expr_082: Expr = BinOp(expr_072, '+', expr_081)
    expr_083: Expr = BinOp(variables[2965], '*', expr_082)
    expr_084: Expr = BinOp(variables[2955], '-', expr_083)
    expr_085: Expr = BinOp(variables[2959], '**', constants[3013])
    expr_086: Expr = UnOp('-', expr_085)
    expr_087: Expr = BinOp(variables[2970], '/', constants[3010])
    expr_088: Expr = BinOp(expr_087, '+', variables[2972])
    expr_089: Expr = BinOp(expr_086, '*', expr_088)
    expr_090: Expr = BinOp(variables[2966], '**', constants[3006])
    expr_091: Expr = BinOp(expr_089, '/', expr_090)
    expr_092: Expr = BinOp(variables[2969], '*', variables[2967])
    expr_093: Expr = BinOp(expr_092, '*', variables[2966])
    expr_094: Expr = BinOp(variables[2973], '/', expr_093)
    expr_095: Expr = BinOp(expr_094, '*', variables[2959])
    expr_096: Expr = BinOp(expr_095, '*', variables[2961])
    expr_097: Expr = BinOp(expr_012, '-', variables[2968])
    expr_098: Expr = Func(expr_097, 'sin')
    expr_099: Expr = BinOp(expr_096, '*', expr_098)
    expr_100: Expr = BinOp(expr_091, '+', expr_099)
    expr_101: Expr = BinOp(variables[2969], '*', variables[2967])
    expr_102: Expr = BinOp(expr_101, '*', variables[2966])
    expr_103: Expr = BinOp(variables[2972], '/', expr_102)
    expr_104: Expr = BinOp(expr_103, '*', variables[2959])
    expr_105: Expr = BinOp(expr_104, '*', variables[2961])
    expr_106: Expr = BinOp(expr_012, '-', variables[2968])
    expr_107: Expr = BinOp(expr_106, '-', constants[2988])
    expr_108: Expr = Func(expr_107, 'cos')
    expr_109: Expr = BinOp(expr_105, '*', expr_108)
    expr_110: Expr = BinOp(expr_100, '+', expr_109)
    expr_111: Expr = BinOp(variables[2965], '*', expr_110)
    expr_112: Expr = BinOp(variables[2954], '-', expr_111)
    block: Block = Block(name='', uid=2962,
        algebraic_vars=list((variables[2957], variables[2956], variables[2955], variables[2954])),
        in_vars=list((variables[2961], variables[2960], variables[2959], variables[2958])),
        out_vars=list((variables[2957], variables[2956], variables[2955], variables[2954])),
        algebraic_eqs=list((expr_028, expr_057, expr_084, expr_112)),
        parameters=dict(((variables[2973], constants[2981]), (variables[2972], constants[2980]), (variables[2971], constants[2979]), (variables[2970], constants[2978]), (variables[2969], constants[2977]), (variables[2968], constants[2976]), (variables[2967], constants[2975]), (variables[2966], constants[2974]))),
        event_dict=dict(((variables[2965], constants[2964]),)),
        external_mapping=dict(((enums.VarPowerFlowReferenceType.Pf, variables[2957]), (enums.VarPowerFlowReferenceType.Pt, variables[2955]), (enums.VarPowerFlowReferenceType.Qf, variables[2956]), (enums.VarPowerFlowReferenceType.Qt, variables[2954]), (enums.VarPowerFlowReferenceType.Vaf, variables[2960]), (enums.VarPowerFlowReferenceType.Vmf, variables[2961]), (enums.VarPowerFlowReferenceType.Vmt, variables[2959]), (enums.VarPowerFlowReferenceType.Vat, variables[2958]))),
        api_obj_mapping=dict(((enums.ParamPowerFlowReferenceType.g, variables[2973]), (enums.ParamPowerFlowReferenceType.b, variables[2972]), (enums.ParamPowerFlowReferenceType.gFe, variables[2971]), (enums.ParamPowerFlowReferenceType.bsh, variables[2970]), (enums.ParamPowerFlowReferenceType.tap_module, variables[2969]), (enums.ParamPowerFlowReferenceType.tap_phase, variables[2968]), (enums.ParamPowerFlowReferenceType.vtap_f, variables[2967]), (enums.ParamPowerFlowReferenceType.vtap_t, variables[2966]))))
    return block


def _build_block__245(factory: VarFactory, blocks: dict[int, Block]) -> Block:
    """Construct .

    :param factory: Circuit-wide symbolic namespace.
    :param blocks: Already constructed children indexed by stable identity.
    :return: Complete block with its original equations and initialization.
    """
    variables: dict[int, Var] = factory.get_vars_dict()
    constants: dict[int, Const] = factory.get_const_dict()
    derivatives: dict[int, Var] = factory.get_diff_var_dict()
    # Reuse expression objects so shared formulas retain their graph structure.
    block: Block = Block(name='', uid=2963,
        in_vars=list((variables[2961], variables[2960], variables[2959], variables[2958])),
        out_vars=list((variables[2957], variables[2956], variables[2955], variables[2954])),
        external_mapping=dict(((enums.VarPowerFlowReferenceType.Pf, variables[2957]), (enums.VarPowerFlowReferenceType.Pt, variables[2955]), (enums.VarPowerFlowReferenceType.Qf, variables[2956]), (enums.VarPowerFlowReferenceType.Qt, variables[2954]), (enums.VarPowerFlowReferenceType.Vaf, variables[2960]), (enums.VarPowerFlowReferenceType.Vmf, variables[2961]), (enums.VarPowerFlowReferenceType.Vmt, variables[2959]), (enums.VarPowerFlowReferenceType.Vat, variables[2958]))),
        children=list((blocks[2962],)))
    return block


def _build_block__246(factory: VarFactory, blocks: dict[int, Block]) -> Block:
    """Construct .

    :param factory: Circuit-wide symbolic namespace.
    :param blocks: Already constructed children indexed by stable identity.
    :return: Complete block with its original equations and initialization.
    """
    variables: dict[int, Var] = factory.get_vars_dict()
    constants: dict[int, Const] = factory.get_const_dict()
    derivatives: dict[int, Var] = factory.get_diff_var_dict()
    # Reuse expression objects so shared formulas retain their graph structure.
    expr_000: Expr = BinOp(variables[2804], '**', constants[2953])
    expr_001: Expr = BinOp(variables[2814], '/', constants[2951])
    expr_002: Expr = BinOp(expr_001, '+', variables[2816])
    expr_003: Expr = BinOp(expr_000, '*', expr_002)
    expr_004: Expr = BinOp(variables[2812], '*', variables[2810])
    expr_005: Expr = BinOp(expr_004, '**', constants[2946])
    expr_006: Expr = BinOp(expr_003, '/', expr_005)
    expr_007: Expr = BinOp(variables[2812], '*', variables[2810])
    expr_008: Expr = BinOp(expr_007, '*', variables[2809])
    expr_009: Expr = BinOp(variables[2816], '/', expr_008)
    expr_010: Expr = BinOp(expr_009, '*', variables[2804])
    expr_011: Expr = BinOp(expr_010, '*', variables[2802])
    expr_012: Expr = BinOp(variables[2803], '-', variables[2801])
    expr_013: Expr = BinOp(expr_012, '-', variables[2811])
    expr_014: Expr = Func(expr_013, 'cos')
    expr_015: Expr = BinOp(expr_011, '*', expr_014)
    expr_016: Expr = BinOp(expr_006, '-', expr_015)
    expr_017: Expr = BinOp(variables[2812], '*', variables[2810])
    expr_018: Expr = BinOp(expr_017, '*', variables[2809])
    expr_019: Expr = BinOp(variables[2815], '/', expr_018)
    expr_020: Expr = BinOp(expr_019, '*', variables[2804])
    expr_021: Expr = BinOp(expr_020, '*', variables[2802])
    expr_022: Expr = BinOp(expr_012, '-', variables[2811])
    expr_023: Expr = BinOp(expr_022, '-', constants[2927])
    expr_024: Expr = Func(expr_023, 'sin')
    expr_025: Expr = BinOp(expr_021, '*', expr_024)
    expr_026: Expr = BinOp(expr_016, '-', expr_025)
    expr_027: Expr = BinOp(variables[2808], '*', expr_026)
    expr_028: Expr = BinOp(variables[2800], '-', expr_027)
    expr_029: Expr = BinOp(variables[2804], '**', constants[2920])
    expr_030: Expr = UnOp('-', expr_029)
    expr_031: Expr = BinOp(variables[2813], '/', constants[2917])
    expr_032: Expr = BinOp(expr_031, '+', variables[2815])
    expr_033: Expr = BinOp(expr_030, '*', expr_032)
    expr_034: Expr = BinOp(variables[2812], '*', variables[2810])
    expr_035: Expr = BinOp(expr_034, '**', constants[2912])
    expr_036: Expr = BinOp(expr_033, '/', expr_035)
    expr_037: Expr = BinOp(variables[2812], '*', variables[2810])
    expr_038: Expr = BinOp(expr_037, '*', variables[2809])
    expr_039: Expr = BinOp(variables[2816], '/', expr_038)
    expr_040: Expr = BinOp(expr_039, '*', variables[2804])
    expr_041: Expr = BinOp(expr_040, '*', variables[2802])
    expr_042: Expr = BinOp(expr_012, '-', variables[2811])
    expr_043: Expr = Func(expr_042, 'sin')
    expr_044: Expr = BinOp(expr_041, '*', expr_043)
    expr_045: Expr = BinOp(expr_036, '-', expr_044)
    expr_046: Expr = BinOp(variables[2812], '*', variables[2810])
    expr_047: Expr = BinOp(expr_046, '*', variables[2809])
    expr_048: Expr = BinOp(variables[2815], '/', expr_047)
    expr_049: Expr = BinOp(expr_048, '*', variables[2804])
    expr_050: Expr = BinOp(expr_049, '*', variables[2802])
    expr_051: Expr = BinOp(expr_012, '-', variables[2811])
    expr_052: Expr = BinOp(expr_051, '-', constants[2894])
    expr_053: Expr = Func(expr_052, 'cos')
    expr_054: Expr = BinOp(expr_050, '*', expr_053)
    expr_055: Expr = BinOp(expr_045, '+', expr_054)
    expr_056: Expr = BinOp(variables[2808], '*', expr_055)
    expr_057: Expr = BinOp(variables[2799], '-', expr_056)
    expr_058: Expr = BinOp(variables[2802], '**', constants[2887])
    expr_059: Expr = BinOp(variables[2814], '/', constants[2885])
    expr_060: Expr = BinOp(expr_059, '+', variables[2816])
    expr_061: Expr = BinOp(expr_058, '*', expr_060)
    expr_062: Expr = BinOp(variables[2809], '**', constants[2881])
    expr_063: Expr = BinOp(expr_061, '/', expr_062)
    expr_064: Expr = BinOp(variables[2812], '*', variables[2810])
    expr_065: Expr = BinOp(expr_064, '*', variables[2809])
    expr_066: Expr = BinOp(variables[2816], '/', expr_065)
    expr_067: Expr = BinOp(expr_066, '*', variables[2802])
    expr_068: Expr = BinOp(expr_067, '*', variables[2804])
    expr_069: Expr = BinOp(expr_012, '-', variables[2811])
    expr_070: Expr = Func(expr_069, 'cos')
    expr_071: Expr = BinOp(expr_068, '*', expr_070)
    expr_072: Expr = BinOp(expr_063, '-', expr_071)
    expr_073: Expr = BinOp(variables[2812], '*', variables[2810])
    expr_074: Expr = BinOp(expr_073, '*', variables[2809])
    expr_075: Expr = BinOp(variables[2815], '/', expr_074)
    expr_076: Expr = BinOp(expr_075, '*', variables[2802])
    expr_077: Expr = BinOp(expr_076, '*', variables[2804])
    expr_078: Expr = BinOp(expr_012, '-', variables[2811])
    expr_079: Expr = BinOp(expr_078, '-', constants[2863])
    expr_080: Expr = Func(expr_079, 'sin')
    expr_081: Expr = BinOp(expr_077, '*', expr_080)
    expr_082: Expr = BinOp(expr_072, '+', expr_081)
    expr_083: Expr = BinOp(variables[2808], '*', expr_082)
    expr_084: Expr = BinOp(variables[2798], '-', expr_083)
    expr_085: Expr = BinOp(variables[2802], '**', constants[2856])
    expr_086: Expr = UnOp('-', expr_085)
    expr_087: Expr = BinOp(variables[2813], '/', constants[2853])
    expr_088: Expr = BinOp(expr_087, '+', variables[2815])
    expr_089: Expr = BinOp(expr_086, '*', expr_088)
    expr_090: Expr = BinOp(variables[2809], '**', constants[2849])
    expr_091: Expr = BinOp(expr_089, '/', expr_090)
    expr_092: Expr = BinOp(variables[2812], '*', variables[2810])
    expr_093: Expr = BinOp(expr_092, '*', variables[2809])
    expr_094: Expr = BinOp(variables[2816], '/', expr_093)
    expr_095: Expr = BinOp(expr_094, '*', variables[2802])
    expr_096: Expr = BinOp(expr_095, '*', variables[2804])
    expr_097: Expr = BinOp(expr_012, '-', variables[2811])
    expr_098: Expr = Func(expr_097, 'sin')
    expr_099: Expr = BinOp(expr_096, '*', expr_098)
    expr_100: Expr = BinOp(expr_091, '+', expr_099)
    expr_101: Expr = BinOp(variables[2812], '*', variables[2810])
    expr_102: Expr = BinOp(expr_101, '*', variables[2809])
    expr_103: Expr = BinOp(variables[2815], '/', expr_102)
    expr_104: Expr = BinOp(expr_103, '*', variables[2802])
    expr_105: Expr = BinOp(expr_104, '*', variables[2804])
    expr_106: Expr = BinOp(expr_012, '-', variables[2811])
    expr_107: Expr = BinOp(expr_106, '-', constants[2831])
    expr_108: Expr = Func(expr_107, 'cos')
    expr_109: Expr = BinOp(expr_105, '*', expr_108)
    expr_110: Expr = BinOp(expr_100, '+', expr_109)
    expr_111: Expr = BinOp(variables[2808], '*', expr_110)
    expr_112: Expr = BinOp(variables[2797], '-', expr_111)
    block: Block = Block(name='', uid=2805,
        algebraic_vars=list((variables[2800], variables[2799], variables[2798], variables[2797])),
        in_vars=list((variables[2804], variables[2803], variables[2802], variables[2801])),
        out_vars=list((variables[2800], variables[2799], variables[2798], variables[2797])),
        algebraic_eqs=list((expr_028, expr_057, expr_084, expr_112)),
        parameters=dict(((variables[2816], constants[2824]), (variables[2815], constants[2823]), (variables[2814], constants[2822]), (variables[2813], constants[2821]), (variables[2812], constants[2820]), (variables[2811], constants[2819]), (variables[2810], constants[2818]), (variables[2809], constants[2817]))),
        event_dict=dict(((variables[2808], constants[2807]),)),
        external_mapping=dict(((enums.VarPowerFlowReferenceType.Pf, variables[2800]), (enums.VarPowerFlowReferenceType.Pt, variables[2798]), (enums.VarPowerFlowReferenceType.Qf, variables[2799]), (enums.VarPowerFlowReferenceType.Qt, variables[2797]), (enums.VarPowerFlowReferenceType.Vaf, variables[2803]), (enums.VarPowerFlowReferenceType.Vmf, variables[2804]), (enums.VarPowerFlowReferenceType.Vmt, variables[2802]), (enums.VarPowerFlowReferenceType.Vat, variables[2801]))),
        api_obj_mapping=dict(((enums.ParamPowerFlowReferenceType.g, variables[2816]), (enums.ParamPowerFlowReferenceType.b, variables[2815]), (enums.ParamPowerFlowReferenceType.gFe, variables[2814]), (enums.ParamPowerFlowReferenceType.bsh, variables[2813]), (enums.ParamPowerFlowReferenceType.tap_module, variables[2812]), (enums.ParamPowerFlowReferenceType.tap_phase, variables[2811]), (enums.ParamPowerFlowReferenceType.vtap_f, variables[2810]), (enums.ParamPowerFlowReferenceType.vtap_t, variables[2809]))))
    return block


def _build_block__247(factory: VarFactory, blocks: dict[int, Block]) -> Block:
    """Construct .

    :param factory: Circuit-wide symbolic namespace.
    :param blocks: Already constructed children indexed by stable identity.
    :return: Complete block with its original equations and initialization.
    """
    variables: dict[int, Var] = factory.get_vars_dict()
    constants: dict[int, Const] = factory.get_const_dict()
    derivatives: dict[int, Var] = factory.get_diff_var_dict()
    # Reuse expression objects so shared formulas retain their graph structure.
    block: Block = Block(name='', uid=2806,
        in_vars=list((variables[2804], variables[2803], variables[2802], variables[2801])),
        out_vars=list((variables[2800], variables[2799], variables[2798], variables[2797])),
        external_mapping=dict(((enums.VarPowerFlowReferenceType.Pf, variables[2800]), (enums.VarPowerFlowReferenceType.Pt, variables[2798]), (enums.VarPowerFlowReferenceType.Qf, variables[2799]), (enums.VarPowerFlowReferenceType.Qt, variables[2797]), (enums.VarPowerFlowReferenceType.Vaf, variables[2803]), (enums.VarPowerFlowReferenceType.Vmf, variables[2804]), (enums.VarPowerFlowReferenceType.Vmt, variables[2802]), (enums.VarPowerFlowReferenceType.Vat, variables[2801]))),
        children=list((blocks[2805],)))
    return block


def _build_block__248(factory: VarFactory, blocks: dict[int, Block]) -> Block:
    """Construct .

    :param factory: Circuit-wide symbolic namespace.
    :param blocks: Already constructed children indexed by stable identity.
    :return: Complete block with its original equations and initialization.
    """
    variables: dict[int, Var] = factory.get_vars_dict()
    constants: dict[int, Const] = factory.get_const_dict()
    derivatives: dict[int, Var] = factory.get_diff_var_dict()
    # Reuse expression objects so shared formulas retain their graph structure.
    expr_000: Expr = BinOp(variables[2647], '**', constants[2796])
    expr_001: Expr = BinOp(variables[2657], '/', constants[2794])
    expr_002: Expr = BinOp(expr_001, '+', variables[2659])
    expr_003: Expr = BinOp(expr_000, '*', expr_002)
    expr_004: Expr = BinOp(variables[2655], '*', variables[2653])
    expr_005: Expr = BinOp(expr_004, '**', constants[2789])
    expr_006: Expr = BinOp(expr_003, '/', expr_005)
    expr_007: Expr = BinOp(variables[2655], '*', variables[2653])
    expr_008: Expr = BinOp(expr_007, '*', variables[2652])
    expr_009: Expr = BinOp(variables[2659], '/', expr_008)
    expr_010: Expr = BinOp(expr_009, '*', variables[2647])
    expr_011: Expr = BinOp(expr_010, '*', variables[2645])
    expr_012: Expr = BinOp(variables[2646], '-', variables[2644])
    expr_013: Expr = BinOp(expr_012, '-', variables[2654])
    expr_014: Expr = Func(expr_013, 'cos')
    expr_015: Expr = BinOp(expr_011, '*', expr_014)
    expr_016: Expr = BinOp(expr_006, '-', expr_015)
    expr_017: Expr = BinOp(variables[2655], '*', variables[2653])
    expr_018: Expr = BinOp(expr_017, '*', variables[2652])
    expr_019: Expr = BinOp(variables[2658], '/', expr_018)
    expr_020: Expr = BinOp(expr_019, '*', variables[2647])
    expr_021: Expr = BinOp(expr_020, '*', variables[2645])
    expr_022: Expr = BinOp(expr_012, '-', variables[2654])
    expr_023: Expr = BinOp(expr_022, '-', constants[2770])
    expr_024: Expr = Func(expr_023, 'sin')
    expr_025: Expr = BinOp(expr_021, '*', expr_024)
    expr_026: Expr = BinOp(expr_016, '-', expr_025)
    expr_027: Expr = BinOp(variables[2651], '*', expr_026)
    expr_028: Expr = BinOp(variables[2643], '-', expr_027)
    expr_029: Expr = BinOp(variables[2647], '**', constants[2763])
    expr_030: Expr = UnOp('-', expr_029)
    expr_031: Expr = BinOp(variables[2656], '/', constants[2760])
    expr_032: Expr = BinOp(expr_031, '+', variables[2658])
    expr_033: Expr = BinOp(expr_030, '*', expr_032)
    expr_034: Expr = BinOp(variables[2655], '*', variables[2653])
    expr_035: Expr = BinOp(expr_034, '**', constants[2755])
    expr_036: Expr = BinOp(expr_033, '/', expr_035)
    expr_037: Expr = BinOp(variables[2655], '*', variables[2653])
    expr_038: Expr = BinOp(expr_037, '*', variables[2652])
    expr_039: Expr = BinOp(variables[2659], '/', expr_038)
    expr_040: Expr = BinOp(expr_039, '*', variables[2647])
    expr_041: Expr = BinOp(expr_040, '*', variables[2645])
    expr_042: Expr = BinOp(expr_012, '-', variables[2654])
    expr_043: Expr = Func(expr_042, 'sin')
    expr_044: Expr = BinOp(expr_041, '*', expr_043)
    expr_045: Expr = BinOp(expr_036, '-', expr_044)
    expr_046: Expr = BinOp(variables[2655], '*', variables[2653])
    expr_047: Expr = BinOp(expr_046, '*', variables[2652])
    expr_048: Expr = BinOp(variables[2658], '/', expr_047)
    expr_049: Expr = BinOp(expr_048, '*', variables[2647])
    expr_050: Expr = BinOp(expr_049, '*', variables[2645])
    expr_051: Expr = BinOp(expr_012, '-', variables[2654])
    expr_052: Expr = BinOp(expr_051, '-', constants[2737])
    expr_053: Expr = Func(expr_052, 'cos')
    expr_054: Expr = BinOp(expr_050, '*', expr_053)
    expr_055: Expr = BinOp(expr_045, '+', expr_054)
    expr_056: Expr = BinOp(variables[2651], '*', expr_055)
    expr_057: Expr = BinOp(variables[2642], '-', expr_056)
    expr_058: Expr = BinOp(variables[2645], '**', constants[2730])
    expr_059: Expr = BinOp(variables[2657], '/', constants[2728])
    expr_060: Expr = BinOp(expr_059, '+', variables[2659])
    expr_061: Expr = BinOp(expr_058, '*', expr_060)
    expr_062: Expr = BinOp(variables[2652], '**', constants[2724])
    expr_063: Expr = BinOp(expr_061, '/', expr_062)
    expr_064: Expr = BinOp(variables[2655], '*', variables[2653])
    expr_065: Expr = BinOp(expr_064, '*', variables[2652])
    expr_066: Expr = BinOp(variables[2659], '/', expr_065)
    expr_067: Expr = BinOp(expr_066, '*', variables[2645])
    expr_068: Expr = BinOp(expr_067, '*', variables[2647])
    expr_069: Expr = BinOp(expr_012, '-', variables[2654])
    expr_070: Expr = Func(expr_069, 'cos')
    expr_071: Expr = BinOp(expr_068, '*', expr_070)
    expr_072: Expr = BinOp(expr_063, '-', expr_071)
    expr_073: Expr = BinOp(variables[2655], '*', variables[2653])
    expr_074: Expr = BinOp(expr_073, '*', variables[2652])
    expr_075: Expr = BinOp(variables[2658], '/', expr_074)
    expr_076: Expr = BinOp(expr_075, '*', variables[2645])
    expr_077: Expr = BinOp(expr_076, '*', variables[2647])
    expr_078: Expr = BinOp(expr_012, '-', variables[2654])
    expr_079: Expr = BinOp(expr_078, '-', constants[2706])
    expr_080: Expr = Func(expr_079, 'sin')
    expr_081: Expr = BinOp(expr_077, '*', expr_080)
    expr_082: Expr = BinOp(expr_072, '+', expr_081)
    expr_083: Expr = BinOp(variables[2651], '*', expr_082)
    expr_084: Expr = BinOp(variables[2641], '-', expr_083)
    expr_085: Expr = BinOp(variables[2645], '**', constants[2699])
    expr_086: Expr = UnOp('-', expr_085)
    expr_087: Expr = BinOp(variables[2656], '/', constants[2696])
    expr_088: Expr = BinOp(expr_087, '+', variables[2658])
    expr_089: Expr = BinOp(expr_086, '*', expr_088)
    expr_090: Expr = BinOp(variables[2652], '**', constants[2692])
    expr_091: Expr = BinOp(expr_089, '/', expr_090)
    expr_092: Expr = BinOp(variables[2655], '*', variables[2653])
    expr_093: Expr = BinOp(expr_092, '*', variables[2652])
    expr_094: Expr = BinOp(variables[2659], '/', expr_093)
    expr_095: Expr = BinOp(expr_094, '*', variables[2645])
    expr_096: Expr = BinOp(expr_095, '*', variables[2647])
    expr_097: Expr = BinOp(expr_012, '-', variables[2654])
    expr_098: Expr = Func(expr_097, 'sin')
    expr_099: Expr = BinOp(expr_096, '*', expr_098)
    expr_100: Expr = BinOp(expr_091, '+', expr_099)
    expr_101: Expr = BinOp(variables[2655], '*', variables[2653])
    expr_102: Expr = BinOp(expr_101, '*', variables[2652])
    expr_103: Expr = BinOp(variables[2658], '/', expr_102)
    expr_104: Expr = BinOp(expr_103, '*', variables[2645])
    expr_105: Expr = BinOp(expr_104, '*', variables[2647])
    expr_106: Expr = BinOp(expr_012, '-', variables[2654])
    expr_107: Expr = BinOp(expr_106, '-', constants[2674])
    expr_108: Expr = Func(expr_107, 'cos')
    expr_109: Expr = BinOp(expr_105, '*', expr_108)
    expr_110: Expr = BinOp(expr_100, '+', expr_109)
    expr_111: Expr = BinOp(variables[2651], '*', expr_110)
    expr_112: Expr = BinOp(variables[2640], '-', expr_111)
    block: Block = Block(name='', uid=2648,
        algebraic_vars=list((variables[2643], variables[2642], variables[2641], variables[2640])),
        in_vars=list((variables[2647], variables[2646], variables[2645], variables[2644])),
        out_vars=list((variables[2643], variables[2642], variables[2641], variables[2640])),
        algebraic_eqs=list((expr_028, expr_057, expr_084, expr_112)),
        parameters=dict(((variables[2659], constants[2667]), (variables[2658], constants[2666]), (variables[2657], constants[2665]), (variables[2656], constants[2664]), (variables[2655], constants[2663]), (variables[2654], constants[2662]), (variables[2653], constants[2661]), (variables[2652], constants[2660]))),
        event_dict=dict(((variables[2651], constants[2650]),)),
        external_mapping=dict(((enums.VarPowerFlowReferenceType.Pf, variables[2643]), (enums.VarPowerFlowReferenceType.Pt, variables[2641]), (enums.VarPowerFlowReferenceType.Qf, variables[2642]), (enums.VarPowerFlowReferenceType.Qt, variables[2640]), (enums.VarPowerFlowReferenceType.Vaf, variables[2646]), (enums.VarPowerFlowReferenceType.Vmf, variables[2647]), (enums.VarPowerFlowReferenceType.Vmt, variables[2645]), (enums.VarPowerFlowReferenceType.Vat, variables[2644]))),
        api_obj_mapping=dict(((enums.ParamPowerFlowReferenceType.g, variables[2659]), (enums.ParamPowerFlowReferenceType.b, variables[2658]), (enums.ParamPowerFlowReferenceType.gFe, variables[2657]), (enums.ParamPowerFlowReferenceType.bsh, variables[2656]), (enums.ParamPowerFlowReferenceType.tap_module, variables[2655]), (enums.ParamPowerFlowReferenceType.tap_phase, variables[2654]), (enums.ParamPowerFlowReferenceType.vtap_f, variables[2653]), (enums.ParamPowerFlowReferenceType.vtap_t, variables[2652]))))
    return block


def _build_block__249(factory: VarFactory, blocks: dict[int, Block]) -> Block:
    """Construct .

    :param factory: Circuit-wide symbolic namespace.
    :param blocks: Already constructed children indexed by stable identity.
    :return: Complete block with its original equations and initialization.
    """
    variables: dict[int, Var] = factory.get_vars_dict()
    constants: dict[int, Const] = factory.get_const_dict()
    derivatives: dict[int, Var] = factory.get_diff_var_dict()
    # Reuse expression objects so shared formulas retain their graph structure.
    block: Block = Block(name='', uid=2649,
        in_vars=list((variables[2647], variables[2646], variables[2645], variables[2644])),
        out_vars=list((variables[2643], variables[2642], variables[2641], variables[2640])),
        external_mapping=dict(((enums.VarPowerFlowReferenceType.Pf, variables[2643]), (enums.VarPowerFlowReferenceType.Pt, variables[2641]), (enums.VarPowerFlowReferenceType.Qf, variables[2642]), (enums.VarPowerFlowReferenceType.Qt, variables[2640]), (enums.VarPowerFlowReferenceType.Vaf, variables[2646]), (enums.VarPowerFlowReferenceType.Vmf, variables[2647]), (enums.VarPowerFlowReferenceType.Vmt, variables[2645]), (enums.VarPowerFlowReferenceType.Vat, variables[2644]))),
        children=list((blocks[2648],)))
    return block


def _build_block_dgs_passive_branch_rms_shell_250(factory: VarFactory, blocks: dict[int, Block]) -> Block:
    """Construct DGS passive branch RMS shell.

    :param factory: Circuit-wide symbolic namespace.
    :param blocks: Already constructed children indexed by stable identity.
    :return: Complete block with its original equations and initialization.
    """
    variables: dict[int, Var] = factory.get_vars_dict()
    constants: dict[int, Const] = factory.get_const_dict()
    derivatives: dict[int, Var] = factory.get_diff_var_dict()
    # Reuse expression objects so shared formulas retain their graph structure.
    expr_000: Expr = BinOp(variables[2531], '/', variables[2537])
    expr_001: Expr = BinOp(expr_000, '**', constants[2638])
    expr_002: Expr = BinOp(variables[2538], '/', constants[2636])
    expr_003: Expr = BinOp(variables[2541], '+', expr_002)
    expr_004: Expr = BinOp(expr_001, '*', expr_003)
    expr_005: Expr = BinOp(variables[2541], '*', expr_000)
    expr_006: Expr = BinOp(variables[2529], '/', variables[2536])
    expr_007: Expr = BinOp(expr_005, '*', expr_006)
    expr_008: Expr = BinOp(variables[2530], '-', variables[2528])
    expr_009: Expr = Func(expr_008, 'cos')
    expr_010: Expr = BinOp(expr_007, '*', expr_009)
    expr_011: Expr = BinOp(expr_004, '-', expr_010)
    expr_012: Expr = BinOp(variables[2540], '*', expr_000)
    expr_013: Expr = BinOp(expr_012, '*', expr_006)
    expr_014: Expr = BinOp(variables[2530], '-', variables[2528])
    expr_015: Expr = BinOp(expr_014, '+', constants[2622])
    expr_016: Expr = Func(expr_015, 'cos')
    expr_017: Expr = BinOp(expr_013, '*', expr_016)
    expr_018: Expr = BinOp(expr_011, '+', expr_017)
    expr_019: Expr = BinOp(variables[2535], '*', expr_018)
    expr_020: Expr = BinOp(variables[2527], '-', expr_019)
    expr_021: Expr = BinOp(expr_006, '**', constants[2615])
    expr_022: Expr = BinOp(variables[2538], '/', constants[2613])
    expr_023: Expr = BinOp(variables[2541], '+', expr_022)
    expr_024: Expr = BinOp(expr_021, '*', expr_023)
    expr_025: Expr = BinOp(variables[2541], '*', expr_006)
    expr_026: Expr = BinOp(expr_025, '*', expr_000)
    expr_027: Expr = BinOp(variables[2528], '-', variables[2530])
    expr_028: Expr = Func(expr_027, 'cos')
    expr_029: Expr = BinOp(expr_026, '*', expr_028)
    expr_030: Expr = BinOp(expr_024, '-', expr_029)
    expr_031: Expr = BinOp(variables[2540], '*', expr_006)
    expr_032: Expr = BinOp(expr_031, '*', expr_000)
    expr_033: Expr = BinOp(variables[2528], '-', variables[2530])
    expr_034: Expr = BinOp(expr_033, '+', constants[2600])
    expr_035: Expr = Func(expr_034, 'cos')
    expr_036: Expr = BinOp(expr_032, '*', expr_035)
    expr_037: Expr = BinOp(expr_030, '+', expr_036)
    expr_038: Expr = BinOp(variables[2535], '*', expr_037)
    expr_039: Expr = BinOp(variables[2526], '-', expr_038)
    expr_040: Expr = BinOp(expr_000, '**', constants[2593])
    expr_041: Expr = UnOp('-', variables[2539])
    expr_042: Expr = BinOp(expr_041, '/', constants[2590])
    expr_043: Expr = BinOp(expr_042, '-', variables[2540])
    expr_044: Expr = BinOp(expr_040, '*', expr_043)
    expr_045: Expr = BinOp(variables[2541], '*', expr_000)
    expr_046: Expr = BinOp(expr_045, '*', expr_006)
    expr_047: Expr = BinOp(variables[2530], '-', variables[2528])
    expr_048: Expr = Func(expr_047, 'sin')
    expr_049: Expr = BinOp(expr_046, '*', expr_048)
    expr_050: Expr = BinOp(expr_044, '-', expr_049)
    expr_051: Expr = BinOp(variables[2540], '*', expr_000)
    expr_052: Expr = BinOp(expr_051, '*', expr_006)
    expr_053: Expr = BinOp(variables[2530], '-', variables[2528])
    expr_054: Expr = BinOp(expr_053, '+', constants[2577])
    expr_055: Expr = Func(expr_054, 'sin')
    expr_056: Expr = BinOp(expr_052, '*', expr_055)
    expr_057: Expr = BinOp(expr_050, '+', expr_056)
    expr_058: Expr = BinOp(variables[2535], '*', expr_057)
    expr_059: Expr = BinOp(variables[2525], '-', expr_058)
    expr_060: Expr = BinOp(expr_006, '**', constants[2570])
    expr_061: Expr = UnOp('-', variables[2539])
    expr_062: Expr = BinOp(expr_061, '/', constants[2567])
    expr_063: Expr = BinOp(expr_062, '-', variables[2540])
    expr_064: Expr = BinOp(expr_060, '*', expr_063)
    expr_065: Expr = BinOp(variables[2541], '*', expr_006)
    expr_066: Expr = BinOp(expr_065, '*', expr_000)
    expr_067: Expr = BinOp(variables[2528], '-', variables[2530])
    expr_068: Expr = Func(expr_067, 'sin')
    expr_069: Expr = BinOp(expr_066, '*', expr_068)
    expr_070: Expr = BinOp(expr_064, '-', expr_069)
    expr_071: Expr = BinOp(variables[2540], '*', expr_006)
    expr_072: Expr = BinOp(expr_071, '*', expr_000)
    expr_073: Expr = BinOp(variables[2528], '-', variables[2530])
    expr_074: Expr = BinOp(expr_073, '+', constants[2554])
    expr_075: Expr = Func(expr_074, 'sin')
    expr_076: Expr = BinOp(expr_072, '*', expr_075)
    expr_077: Expr = BinOp(expr_070, '+', expr_076)
    expr_078: Expr = BinOp(variables[2535], '*', expr_077)
    expr_079: Expr = BinOp(variables[2524], '-', expr_078)
    block: Block = Block(name='DGS passive branch RMS shell', uid=2532,
        algebraic_vars=list((variables[2527], variables[2526], variables[2525], variables[2524])),
        in_vars=list((variables[2531], variables[2530], variables[2529], variables[2528])),
        out_vars=list((variables[2527], variables[2526], variables[2525], variables[2524])),
        algebraic_eqs=list((expr_020, expr_039, expr_059, expr_079)),
        parameters=dict(((variables[2541], constants[2547]), (variables[2540], constants[2546]), (variables[2539], constants[2545]), (variables[2538], constants[2544]), (variables[2537], constants[2543]), (variables[2536], constants[2542]))),
        event_dict=dict(((variables[2535], constants[2534]),)),
        api_obj_mapping=dict(((enums.ParamPowerFlowReferenceType.g, variables[2541]), (enums.ParamPowerFlowReferenceType.b, variables[2540]), (enums.ParamPowerFlowReferenceType.bsh, variables[2539]), (enums.ParamPowerFlowReferenceType.shunt_g_pu, variables[2538]), (enums.ParamPowerFlowReferenceType.vtap_f, variables[2537]), (enums.ParamPowerFlowReferenceType.vtap_t, variables[2536]))))
    return block


def _build_block__251(factory: VarFactory, blocks: dict[int, Block]) -> Block:
    """Construct .

    :param factory: Circuit-wide symbolic namespace.
    :param blocks: Already constructed children indexed by stable identity.
    :return: Complete block with its original equations and initialization.
    """
    variables: dict[int, Var] = factory.get_vars_dict()
    constants: dict[int, Const] = factory.get_const_dict()
    derivatives: dict[int, Var] = factory.get_diff_var_dict()
    # Reuse expression objects so shared formulas retain their graph structure.
    block: Block = Block(name='', uid=2533,
        in_vars=list((variables[2531], variables[2530], variables[2529], variables[2528])),
        out_vars=list((variables[2527], variables[2526], variables[2525], variables[2524])),
        external_mapping=dict(((enums.VarPowerFlowReferenceType.Vaf, variables[2530]), (enums.VarPowerFlowReferenceType.Vat, variables[2528]), (enums.VarPowerFlowReferenceType.Vmf, variables[2531]), (enums.VarPowerFlowReferenceType.Vmt, variables[2529]), (enums.VarPowerFlowReferenceType.Pf, variables[2527]), (enums.VarPowerFlowReferenceType.Pt, variables[2526]), (enums.VarPowerFlowReferenceType.Qf, variables[2525]), (enums.VarPowerFlowReferenceType.Qt, variables[2524]))),
        children=list((blocks[2532],)))
    return block


def _build_block_dgs_passive_branch_rms_shell_252(factory: VarFactory, blocks: dict[int, Block]) -> Block:
    """Construct DGS passive branch RMS shell.

    :param factory: Circuit-wide symbolic namespace.
    :param blocks: Already constructed children indexed by stable identity.
    :return: Complete block with its original equations and initialization.
    """
    variables: dict[int, Var] = factory.get_vars_dict()
    constants: dict[int, Const] = factory.get_const_dict()
    derivatives: dict[int, Var] = factory.get_diff_var_dict()
    # Reuse expression objects so shared formulas retain their graph structure.
    expr_000: Expr = BinOp(variables[2415], '/', variables[2421])
    expr_001: Expr = BinOp(expr_000, '**', constants[2522])
    expr_002: Expr = BinOp(variables[2422], '/', constants[2520])
    expr_003: Expr = BinOp(variables[2425], '+', expr_002)
    expr_004: Expr = BinOp(expr_001, '*', expr_003)
    expr_005: Expr = BinOp(variables[2425], '*', expr_000)
    expr_006: Expr = BinOp(variables[2413], '/', variables[2420])
    expr_007: Expr = BinOp(expr_005, '*', expr_006)
    expr_008: Expr = BinOp(variables[2414], '-', variables[2412])
    expr_009: Expr = Func(expr_008, 'cos')
    expr_010: Expr = BinOp(expr_007, '*', expr_009)
    expr_011: Expr = BinOp(expr_004, '-', expr_010)
    expr_012: Expr = BinOp(variables[2424], '*', expr_000)
    expr_013: Expr = BinOp(expr_012, '*', expr_006)
    expr_014: Expr = BinOp(variables[2414], '-', variables[2412])
    expr_015: Expr = BinOp(expr_014, '+', constants[2506])
    expr_016: Expr = Func(expr_015, 'cos')
    expr_017: Expr = BinOp(expr_013, '*', expr_016)
    expr_018: Expr = BinOp(expr_011, '+', expr_017)
    expr_019: Expr = BinOp(variables[2419], '*', expr_018)
    expr_020: Expr = BinOp(variables[2411], '-', expr_019)
    expr_021: Expr = BinOp(expr_006, '**', constants[2499])
    expr_022: Expr = BinOp(variables[2422], '/', constants[2497])
    expr_023: Expr = BinOp(variables[2425], '+', expr_022)
    expr_024: Expr = BinOp(expr_021, '*', expr_023)
    expr_025: Expr = BinOp(variables[2425], '*', expr_006)
    expr_026: Expr = BinOp(expr_025, '*', expr_000)
    expr_027: Expr = BinOp(variables[2412], '-', variables[2414])
    expr_028: Expr = Func(expr_027, 'cos')
    expr_029: Expr = BinOp(expr_026, '*', expr_028)
    expr_030: Expr = BinOp(expr_024, '-', expr_029)
    expr_031: Expr = BinOp(variables[2424], '*', expr_006)
    expr_032: Expr = BinOp(expr_031, '*', expr_000)
    expr_033: Expr = BinOp(variables[2412], '-', variables[2414])
    expr_034: Expr = BinOp(expr_033, '+', constants[2484])
    expr_035: Expr = Func(expr_034, 'cos')
    expr_036: Expr = BinOp(expr_032, '*', expr_035)
    expr_037: Expr = BinOp(expr_030, '+', expr_036)
    expr_038: Expr = BinOp(variables[2419], '*', expr_037)
    expr_039: Expr = BinOp(variables[2410], '-', expr_038)
    expr_040: Expr = BinOp(expr_000, '**', constants[2477])
    expr_041: Expr = UnOp('-', variables[2423])
    expr_042: Expr = BinOp(expr_041, '/', constants[2474])
    expr_043: Expr = BinOp(expr_042, '-', variables[2424])
    expr_044: Expr = BinOp(expr_040, '*', expr_043)
    expr_045: Expr = BinOp(variables[2425], '*', expr_000)
    expr_046: Expr = BinOp(expr_045, '*', expr_006)
    expr_047: Expr = BinOp(variables[2414], '-', variables[2412])
    expr_048: Expr = Func(expr_047, 'sin')
    expr_049: Expr = BinOp(expr_046, '*', expr_048)
    expr_050: Expr = BinOp(expr_044, '-', expr_049)
    expr_051: Expr = BinOp(variables[2424], '*', expr_000)
    expr_052: Expr = BinOp(expr_051, '*', expr_006)
    expr_053: Expr = BinOp(variables[2414], '-', variables[2412])
    expr_054: Expr = BinOp(expr_053, '+', constants[2461])
    expr_055: Expr = Func(expr_054, 'sin')
    expr_056: Expr = BinOp(expr_052, '*', expr_055)
    expr_057: Expr = BinOp(expr_050, '+', expr_056)
    expr_058: Expr = BinOp(variables[2419], '*', expr_057)
    expr_059: Expr = BinOp(variables[2409], '-', expr_058)
    expr_060: Expr = BinOp(expr_006, '**', constants[2454])
    expr_061: Expr = UnOp('-', variables[2423])
    expr_062: Expr = BinOp(expr_061, '/', constants[2451])
    expr_063: Expr = BinOp(expr_062, '-', variables[2424])
    expr_064: Expr = BinOp(expr_060, '*', expr_063)
    expr_065: Expr = BinOp(variables[2425], '*', expr_006)
    expr_066: Expr = BinOp(expr_065, '*', expr_000)
    expr_067: Expr = BinOp(variables[2412], '-', variables[2414])
    expr_068: Expr = Func(expr_067, 'sin')
    expr_069: Expr = BinOp(expr_066, '*', expr_068)
    expr_070: Expr = BinOp(expr_064, '-', expr_069)
    expr_071: Expr = BinOp(variables[2424], '*', expr_006)
    expr_072: Expr = BinOp(expr_071, '*', expr_000)
    expr_073: Expr = BinOp(variables[2412], '-', variables[2414])
    expr_074: Expr = BinOp(expr_073, '+', constants[2438])
    expr_075: Expr = Func(expr_074, 'sin')
    expr_076: Expr = BinOp(expr_072, '*', expr_075)
    expr_077: Expr = BinOp(expr_070, '+', expr_076)
    expr_078: Expr = BinOp(variables[2419], '*', expr_077)
    expr_079: Expr = BinOp(variables[2408], '-', expr_078)
    block: Block = Block(name='DGS passive branch RMS shell', uid=2416,
        algebraic_vars=list((variables[2411], variables[2410], variables[2409], variables[2408])),
        in_vars=list((variables[2415], variables[2414], variables[2413], variables[2412])),
        out_vars=list((variables[2411], variables[2410], variables[2409], variables[2408])),
        algebraic_eqs=list((expr_020, expr_039, expr_059, expr_079)),
        parameters=dict(((variables[2425], constants[2431]), (variables[2424], constants[2430]), (variables[2423], constants[2429]), (variables[2422], constants[2428]), (variables[2421], constants[2427]), (variables[2420], constants[2426]))),
        event_dict=dict(((variables[2419], constants[2418]),)),
        api_obj_mapping=dict(((enums.ParamPowerFlowReferenceType.g, variables[2425]), (enums.ParamPowerFlowReferenceType.b, variables[2424]), (enums.ParamPowerFlowReferenceType.bsh, variables[2423]), (enums.ParamPowerFlowReferenceType.shunt_g_pu, variables[2422]), (enums.ParamPowerFlowReferenceType.vtap_f, variables[2421]), (enums.ParamPowerFlowReferenceType.vtap_t, variables[2420]))))
    return block


def _build_block__253(factory: VarFactory, blocks: dict[int, Block]) -> Block:
    """Construct .

    :param factory: Circuit-wide symbolic namespace.
    :param blocks: Already constructed children indexed by stable identity.
    :return: Complete block with its original equations and initialization.
    """
    variables: dict[int, Var] = factory.get_vars_dict()
    constants: dict[int, Const] = factory.get_const_dict()
    derivatives: dict[int, Var] = factory.get_diff_var_dict()
    # Reuse expression objects so shared formulas retain their graph structure.
    block: Block = Block(name='', uid=2417,
        in_vars=list((variables[2415], variables[2414], variables[2413], variables[2412])),
        out_vars=list((variables[2411], variables[2410], variables[2409], variables[2408])),
        external_mapping=dict(((enums.VarPowerFlowReferenceType.Vaf, variables[2414]), (enums.VarPowerFlowReferenceType.Vat, variables[2412]), (enums.VarPowerFlowReferenceType.Vmf, variables[2415]), (enums.VarPowerFlowReferenceType.Vmt, variables[2413]), (enums.VarPowerFlowReferenceType.Pf, variables[2411]), (enums.VarPowerFlowReferenceType.Pt, variables[2410]), (enums.VarPowerFlowReferenceType.Qf, variables[2409]), (enums.VarPowerFlowReferenceType.Qt, variables[2408]))),
        children=list((blocks[2416],)))
    return block


def _build_block_dgs_ideal_ac_connector_rms_shell_254(factory: VarFactory, blocks: dict[int, Block]) -> Block:
    """Construct DGS ideal AC connector RMS shell.

    :param factory: Circuit-wide symbolic namespace.
    :param blocks: Already constructed children indexed by stable identity.
    :return: Complete block with its original equations and initialization.
    """
    variables: dict[int, Var] = factory.get_vars_dict()
    constants: dict[int, Const] = factory.get_const_dict()
    derivatives: dict[int, Var] = factory.get_diff_var_dict()
    # Reuse expression objects so shared formulas retain their graph structure.
    expr_000: Expr = BinOp(variables[2382], '*', variables[2378])
    expr_001: Expr = BinOp(variables[2372], '+', variables[2371])
    expr_002: Expr = BinOp(expr_000, '*', expr_001)
    expr_003: Expr = BinOp(constants[2404], '-', expr_000)
    expr_004: Expr = BinOp(expr_003, '*', variables[2372])
    expr_005: Expr = BinOp(expr_002, '+', expr_004)
    expr_006: Expr = BinOp(variables[2370], '+', variables[2369])
    expr_007: Expr = BinOp(expr_000, '*', expr_006)
    expr_008: Expr = BinOp(constants[2398], '-', expr_000)
    expr_009: Expr = BinOp(expr_008, '*', variables[2370])
    expr_010: Expr = BinOp(expr_007, '+', expr_009)
    expr_011: Expr = BinOp(variables[2376], '-', variables[2374])
    expr_012: Expr = BinOp(expr_000, '*', expr_011)
    expr_013: Expr = BinOp(constants[2392], '-', expr_000)
    expr_014: Expr = BinOp(expr_013, '*', variables[2371])
    expr_015: Expr = BinOp(expr_012, '+', expr_014)
    expr_016: Expr = BinOp(variables[2375], '-', variables[2373])
    expr_017: Expr = BinOp(expr_000, '*', expr_016)
    expr_018: Expr = BinOp(constants[2386], '-', expr_000)
    expr_019: Expr = BinOp(expr_018, '*', variables[2369])
    expr_020: Expr = BinOp(expr_017, '+', expr_019)
    block: Block = Block(name='DGS ideal AC connector RMS shell', uid=2377,
        algebraic_vars=list((variables[2372], variables[2371], variables[2370], variables[2369])),
        in_vars=list((variables[2376], variables[2375], variables[2374], variables[2373])),
        out_vars=list((variables[2372], variables[2371], variables[2370], variables[2369])),
        algebraic_eqs=list((expr_005, expr_010, expr_015, expr_020)),
        event_dict=dict(((variables[2382], constants[2381]), (variables[2378], constants[2380]))))
    return block


def _build_block__255(factory: VarFactory, blocks: dict[int, Block]) -> Block:
    """Construct .

    :param factory: Circuit-wide symbolic namespace.
    :param blocks: Already constructed children indexed by stable identity.
    :return: Complete block with its original equations and initialization.
    """
    variables: dict[int, Var] = factory.get_vars_dict()
    constants: dict[int, Const] = factory.get_const_dict()
    derivatives: dict[int, Var] = factory.get_diff_var_dict()
    # Reuse expression objects so shared formulas retain their graph structure.
    block: Block = Block(name='', uid=2379,
        in_vars=list((variables[2376], variables[2375], variables[2374], variables[2373])),
        out_vars=list((variables[2372], variables[2371], variables[2370], variables[2369])),
        external_mapping=dict(((enums.VarPowerFlowReferenceType.Vaf, variables[2375]), (enums.VarPowerFlowReferenceType.Vat, variables[2373]), (enums.VarPowerFlowReferenceType.Vmf, variables[2376]), (enums.VarPowerFlowReferenceType.Vmt, variables[2374]), (enums.VarPowerFlowReferenceType.Pf, variables[2372]), (enums.VarPowerFlowReferenceType.Pt, variables[2371]), (enums.VarPowerFlowReferenceType.Qf, variables[2370]), (enums.VarPowerFlowReferenceType.Qt, variables[2369]), (enums.VarPowerFlowReferenceType.topology_constraint_status, variables[2378]))),
        children=list((blocks[2377],)))
    return block


def _build_block_dgs_elmlod_general_load_256(factory: VarFactory, blocks: dict[int, Block]) -> Block:
    """Construct DGS ElmLod General Load.

    :param factory: Circuit-wide symbolic namespace.
    :param blocks: Already constructed children indexed by stable identity.
    :return: Complete block with its original equations and initialization.
    """
    variables: dict[int, Var] = factory.get_vars_dict()
    constants: dict[int, Const] = factory.get_const_dict()
    derivatives: dict[int, Var] = factory.get_diff_var_dict()
    # Reuse expression objects so shared formulas retain their graph structure.
    expr_000: Expr = BinOp(variables[2355], '/', variables[2356])
    expr_001: Expr = BinOp(expr_000, '**', constants[2366])
    expr_002: Expr = BinOp(variables[2358], '*', expr_001)
    expr_003: Expr = BinOp(variables[2353], '-', expr_002)
    expr_004: Expr = BinOp(expr_000, '**', constants[2362])
    expr_005: Expr = BinOp(variables[2357], '*', expr_004)
    expr_006: Expr = BinOp(variables[2352], '-', expr_005)
    block: Block = Block(name='DGS ElmLod General Load', uid=2368,
        algebraic_vars=list((variables[2353], variables[2352])),
        in_vars=list((variables[2355], variables[2354])),
        out_vars=list((variables[2353], variables[2352])),
        algebraic_eqs=list((expr_003, expr_006)),
        event_dict=dict(((variables[2358], variables[2353]), (variables[2357], variables[2352]), (variables[2356], variables[2355]))),
        external_mapping=dict(((enums.VarPowerFlowReferenceType.P, variables[2353]), (enums.VarPowerFlowReferenceType.Q, variables[2352]), (enums.VarPowerFlowReferenceType.Vm, variables[2355]), (enums.VarPowerFlowReferenceType.Va, variables[2354]))),
        api_obj_mapping=dict(((enums.ParamPowerFlowReferenceType.Pl0, variables[2358]), (enums.ParamPowerFlowReferenceType.Ql0, variables[2357]))))
    return block


def _build_block_dgs_elmlod_load1_257(factory: VarFactory, blocks: dict[int, Block]) -> Block:
    """Construct DGS ElmLod Load1.

    :param factory: Circuit-wide symbolic namespace.
    :param blocks: Already constructed children indexed by stable identity.
    :return: Complete block with its original equations and initialization.
    """
    variables: dict[int, Var] = factory.get_vars_dict()
    constants: dict[int, Const] = factory.get_const_dict()
    derivatives: dict[int, Var] = factory.get_diff_var_dict()
    # Reuse expression objects so shared formulas retain their graph structure.
    expr_000: Expr = BinOp(variables[2338], '/', variables[2339])
    expr_001: Expr = BinOp(expr_000, '**', constants[2349])
    expr_002: Expr = BinOp(variables[2341], '*', expr_001)
    expr_003: Expr = BinOp(variables[2336], '-', expr_002)
    expr_004: Expr = BinOp(expr_000, '**', constants[2345])
    expr_005: Expr = BinOp(variables[2340], '*', expr_004)
    expr_006: Expr = BinOp(variables[2335], '-', expr_005)
    block: Block = Block(name='DGS ElmLod Load1', uid=2351,
        algebraic_vars=list((variables[2336], variables[2335])),
        in_vars=list((variables[2338], variables[2337])),
        out_vars=list((variables[2336], variables[2335])),
        algebraic_eqs=list((expr_003, expr_006)),
        event_dict=dict(((variables[2341], variables[2336]), (variables[2340], variables[2335]), (variables[2339], variables[2338]))),
        external_mapping=dict(((enums.VarPowerFlowReferenceType.P, variables[2336]), (enums.VarPowerFlowReferenceType.Q, variables[2335]), (enums.VarPowerFlowReferenceType.Vm, variables[2338]), (enums.VarPowerFlowReferenceType.Va, variables[2337]))),
        api_obj_mapping=dict(((enums.ParamPowerFlowReferenceType.Pl0, variables[2341]), (enums.ParamPowerFlowReferenceType.Ql0, variables[2340]))))
    return block


def _build_block_voltage_source_equations_258(factory: VarFactory, blocks: dict[int, Block]) -> Block:
    """Construct Voltage Source equations.

    :param factory: Circuit-wide symbolic namespace.
    :param blocks: Already constructed children indexed by stable identity.
    :return: Complete block with its original equations and initialization.
    """
    variables: dict[int, Var] = factory.get_vars_dict()
    constants: dict[int, Const] = factory.get_const_dict()
    derivatives: dict[int, Var] = factory.get_diff_var_dict()
    # Reuse expression objects so shared formulas retain their graph structure.
    expr_000: Expr = BinOp(variables[2245], '-', variables[2257])
    expr_001: Expr = BinOp(variables[2256], '-', variables[2244])
    expr_002: Expr = BinOp(expr_001, '-', constants[2332])
    expr_003: Expr = BinOp(expr_002, '+', constants[2330])
    expr_004: Expr = Func(expr_003, 'heaviside')
    expr_005: Expr = BinOp(variables[2244], '-', variables[2254])
    expr_006: Expr = BinOp(expr_005, '-', constants[2326])
    expr_007: Expr = BinOp(expr_006, '+', constants[2324])
    expr_008: Expr = Func(expr_007, 'heaviside')
    expr_009: Expr = BinOp(expr_004, '*', expr_008)
    expr_010: Expr = BinOp(expr_000, '*', expr_009)
    expr_011: Expr = BinOp(variables[2256], '-', variables[2244])
    expr_012: Expr = Func(expr_011, 'heaviside')
    expr_013: Expr = BinOp(variables[2244], '*', expr_012)
    expr_014: Expr = BinOp(variables[2256], '-', variables[2244])
    expr_015: Expr = Func(expr_014, 'heaviside')
    expr_016: Expr = BinOp(constants[2316], '-', expr_015)
    expr_017: Expr = BinOp(variables[2256], '*', expr_016)
    expr_018: Expr = BinOp(expr_013, '+', expr_017)
    expr_019: Expr = BinOp(variables[2254], '-', expr_018)
    expr_020: Expr = Func(expr_019, 'heaviside')
    expr_021: Expr = BinOp(variables[2254], '*', expr_020)
    expr_022: Expr = BinOp(variables[2254], '-', expr_018)
    expr_023: Expr = Func(expr_022, 'heaviside')
    expr_024: Expr = BinOp(constants[2307], '-', expr_023)
    expr_025: Expr = BinOp(expr_018, '*', expr_024)
    expr_026: Expr = BinOp(expr_021, '+', expr_025)
    expr_027: Expr = BinOp(variables[2244], '-', expr_026)
    expr_028: Expr = BinOp(constants[2300], '-', expr_009)
    expr_029: Expr = BinOp(expr_027, '*', expr_028)
    expr_030: Expr = BinOp(expr_010, '+', expr_029)
    expr_031: Expr = BinOp(variables[2246], '-', variables[2258])
    expr_032: Expr = BinOp(variables[2252], '-', variables[2243])
    expr_033: Expr = BinOp(expr_032, '-', constants[2294])
    expr_034: Expr = BinOp(expr_033, '+', constants[2292])
    expr_035: Expr = Func(expr_034, 'heaviside')
    expr_036: Expr = BinOp(variables[2243], '-', variables[2250])
    expr_037: Expr = BinOp(expr_036, '-', constants[2288])
    expr_038: Expr = BinOp(expr_037, '+', constants[2286])
    expr_039: Expr = Func(expr_038, 'heaviside')
    expr_040: Expr = BinOp(expr_035, '*', expr_039)
    expr_041: Expr = BinOp(expr_031, '*', expr_040)
    expr_042: Expr = BinOp(variables[2252], '-', variables[2243])
    expr_043: Expr = Func(expr_042, 'heaviside')
    expr_044: Expr = BinOp(variables[2243], '*', expr_043)
    expr_045: Expr = BinOp(variables[2252], '-', variables[2243])
    expr_046: Expr = Func(expr_045, 'heaviside')
    expr_047: Expr = BinOp(constants[2278], '-', expr_046)
    expr_048: Expr = BinOp(variables[2252], '*', expr_047)
    expr_049: Expr = BinOp(expr_044, '+', expr_048)
    expr_050: Expr = BinOp(variables[2250], '-', expr_049)
    expr_051: Expr = Func(expr_050, 'heaviside')
    expr_052: Expr = BinOp(variables[2250], '*', expr_051)
    expr_053: Expr = BinOp(variables[2250], '-', expr_049)
    expr_054: Expr = Func(expr_053, 'heaviside')
    expr_055: Expr = BinOp(constants[2269], '-', expr_054)
    expr_056: Expr = BinOp(expr_049, '*', expr_055)
    expr_057: Expr = BinOp(expr_052, '+', expr_056)
    expr_058: Expr = BinOp(variables[2243], '-', expr_057)
    expr_059: Expr = BinOp(constants[2262], '-', expr_040)
    expr_060: Expr = BinOp(expr_058, '*', expr_059)
    expr_061: Expr = BinOp(expr_041, '+', expr_060)
    block: Block = Block(name='Voltage Source equations', uid=2247,
        algebraic_vars=list((variables[2244], variables[2243])),
        in_vars=list((variables[2246], variables[2245])),
        out_vars=list((variables[2244], variables[2243])),
        algebraic_eqs=list((expr_030, expr_061)),
        event_dict=dict(((variables[2258], variables[2246]), (variables[2257], variables[2245]), (variables[2256], constants[2255]), (variables[2254], constants[2253]), (variables[2252], constants[2251]), (variables[2250], constants[2249]))))
    return block


def _build_block_voltage_source_259(factory: VarFactory, blocks: dict[int, Block]) -> Block:
    """Construct Voltage Source.

    :param factory: Circuit-wide symbolic namespace.
    :param blocks: Already constructed children indexed by stable identity.
    :return: Complete block with its original equations and initialization.
    """
    variables: dict[int, Var] = factory.get_vars_dict()
    constants: dict[int, Const] = factory.get_const_dict()
    derivatives: dict[int, Var] = factory.get_diff_var_dict()
    # Reuse expression objects so shared formulas retain their graph structure.
    block: Block = Block(name='Voltage Source', uid=2248,
        in_vars=list((variables[2246], variables[2245])),
        out_vars=list((variables[2244], variables[2243])),
        external_mapping=dict(((enums.VarPowerFlowReferenceType.P, variables[2244]), (enums.VarPowerFlowReferenceType.Q, variables[2243]), (enums.VarPowerFlowReferenceType.Vm, variables[2246]), (enums.VarPowerFlowReferenceType.Va, variables[2245]))),
        children=list((blocks[2247],)))
    return block


def _build_block__260(factory: VarFactory, blocks: dict[int, Block]) -> Block:
    """Construct .

    :param factory: Circuit-wide symbolic namespace.
    :param blocks: Already constructed children indexed by stable identity.
    :return: Complete block with its original equations and initialization.
    """
    variables: dict[int, Var] = factory.get_vars_dict()
    constants: dict[int, Const] = factory.get_const_dict()
    derivatives: dict[int, Var] = factory.get_diff_var_dict()
    # Reuse expression objects so shared formulas retain their graph structure.
    expr_000: Expr = BinOp(variables[2220], '**', constants[2241])
    expr_001: Expr = BinOp(variables[2224], '*', expr_000)
    expr_002: Expr = BinOp(variables[2226], '+', expr_001)
    expr_003: Expr = BinOp(variables[2220], '**', constants[2237])
    expr_004: Expr = BinOp(variables[2222], '*', expr_003)
    expr_005: Expr = BinOp(variables[2225], '-', expr_004)
    expr_006: Expr = UnOp('-', variables[2224])
    expr_007: Expr = BinOp(variables[2220], '**', constants[2232])
    expr_008: Expr = BinOp(expr_006, '*', expr_007)
    expr_009: Expr = BinOp(variables[2220], '**', constants[2229])
    expr_010: Expr = BinOp(variables[2222], '*', expr_009)
    block: Block = Block(name='', uid=2242,
        algebraic_vars=list((variables[2226], variables[2225])),
        in_vars=list((variables[2220], variables[2219])),
        algebraic_eqs=list((expr_002, expr_005)),
        init_eqs=dict(((variables[2226], expr_008), (variables[2225], expr_010))),
        event_dict=dict(((variables[2224], constants[2223]), (variables[2222], constants[2221]))),
        external_mapping=dict(((enums.VarPowerFlowReferenceType.Vm, variables[2220]), (enums.VarPowerFlowReferenceType.Va, variables[2219]), (enums.VarPowerFlowReferenceType.P, variables[2226]), (enums.VarPowerFlowReferenceType.Q, variables[2225]))),
        api_obj_mapping=dict(((enums.ParamPowerFlowReferenceType.g, variables[2224]), (enums.ParamPowerFlowReferenceType.b, variables[2222]))))
    return block


def _build_block__261(factory: VarFactory, blocks: dict[int, Block]) -> Block:
    """Construct .

    :param factory: Circuit-wide symbolic namespace.
    :param blocks: Already constructed children indexed by stable identity.
    :return: Complete block with its original equations and initialization.
    """
    variables: dict[int, Var] = factory.get_vars_dict()
    constants: dict[int, Const] = factory.get_const_dict()
    derivatives: dict[int, Var] = factory.get_diff_var_dict()
    # Reuse expression objects so shared formulas retain their graph structure.
    expr_000: Expr = BinOp(variables[2196], '**', constants[2217])
    expr_001: Expr = BinOp(variables[2200], '*', expr_000)
    expr_002: Expr = BinOp(variables[2202], '+', expr_001)
    expr_003: Expr = BinOp(variables[2196], '**', constants[2213])
    expr_004: Expr = BinOp(variables[2198], '*', expr_003)
    expr_005: Expr = BinOp(variables[2201], '-', expr_004)
    expr_006: Expr = UnOp('-', variables[2200])
    expr_007: Expr = BinOp(variables[2196], '**', constants[2208])
    expr_008: Expr = BinOp(expr_006, '*', expr_007)
    expr_009: Expr = BinOp(variables[2196], '**', constants[2205])
    expr_010: Expr = BinOp(variables[2198], '*', expr_009)
    block: Block = Block(name='', uid=2218,
        algebraic_vars=list((variables[2202], variables[2201])),
        in_vars=list((variables[2196], variables[2195])),
        algebraic_eqs=list((expr_002, expr_005)),
        init_eqs=dict(((variables[2202], expr_008), (variables[2201], expr_010))),
        event_dict=dict(((variables[2200], constants[2199]), (variables[2198], constants[2197]))),
        external_mapping=dict(((enums.VarPowerFlowReferenceType.Vm, variables[2196]), (enums.VarPowerFlowReferenceType.Va, variables[2195]), (enums.VarPowerFlowReferenceType.P, variables[2202]), (enums.VarPowerFlowReferenceType.Q, variables[2201]))),
        api_obj_mapping=dict(((enums.ParamPowerFlowReferenceType.g, variables[2200]), (enums.ParamPowerFlowReferenceType.b, variables[2198]))))
    return block


def _build_block__262(factory: VarFactory, blocks: dict[int, Block]) -> Block:
    """Construct .

    :param factory: Circuit-wide symbolic namespace.
    :param blocks: Already constructed children indexed by stable identity.
    :return: Complete block with its original equations and initialization.
    """
    variables: dict[int, Var] = factory.get_vars_dict()
    constants: dict[int, Const] = factory.get_const_dict()
    derivatives: dict[int, Var] = factory.get_diff_var_dict()
    # Reuse expression objects so shared formulas retain their graph structure.
    block: Block = Block(name='', uid=2194,
        algebraic_vars=list((variables[2191], variables[2190])),
        out_vars=list((variables[2191], variables[2190])),
        external_mapping=dict(((enums.VarPowerFlowReferenceType.Vdc, None), (enums.VarPowerFlowReferenceType.d_Vdc, None), (enums.VarPowerFlowReferenceType.Vm, variables[2191]), (enums.VarPowerFlowReferenceType.Va, variables[2190]), (enums.VarPowerFlowReferenceType.P, variables[2193]), (enums.VarPowerFlowReferenceType.Q, variables[2192]))))
    return block


def _build_block__263(factory: VarFactory, blocks: dict[int, Block]) -> Block:
    """Construct .

    :param factory: Circuit-wide symbolic namespace.
    :param blocks: Already constructed children indexed by stable identity.
    :return: Complete block with its original equations and initialization.
    """
    variables: dict[int, Var] = factory.get_vars_dict()
    constants: dict[int, Const] = factory.get_const_dict()
    derivatives: dict[int, Var] = factory.get_diff_var_dict()
    # Reuse expression objects so shared formulas retain their graph structure.
    block: Block = Block(name='', uid=2189)
    return block


def _build_block__264(factory: VarFactory, blocks: dict[int, Block]) -> Block:
    """Construct .

    :param factory: Circuit-wide symbolic namespace.
    :param blocks: Already constructed children indexed by stable identity.
    :return: Complete block with its original equations and initialization.
    """
    variables: dict[int, Var] = factory.get_vars_dict()
    constants: dict[int, Const] = factory.get_const_dict()
    derivatives: dict[int, Var] = factory.get_diff_var_dict()
    # Reuse expression objects so shared formulas retain their graph structure.
    block: Block = Block(name='', uid=2188,
        algebraic_vars=list((variables[2185], variables[2184])),
        out_vars=list((variables[2185], variables[2184])),
        external_mapping=dict(((enums.VarPowerFlowReferenceType.Vdc, None), (enums.VarPowerFlowReferenceType.d_Vdc, None), (enums.VarPowerFlowReferenceType.Vm, variables[2185]), (enums.VarPowerFlowReferenceType.Va, variables[2184]), (enums.VarPowerFlowReferenceType.P, variables[2187]), (enums.VarPowerFlowReferenceType.Q, variables[2186]))))
    return block


def _build_block__265(factory: VarFactory, blocks: dict[int, Block]) -> Block:
    """Construct .

    :param factory: Circuit-wide symbolic namespace.
    :param blocks: Already constructed children indexed by stable identity.
    :return: Complete block with its original equations and initialization.
    """
    variables: dict[int, Var] = factory.get_vars_dict()
    constants: dict[int, Const] = factory.get_const_dict()
    derivatives: dict[int, Var] = factory.get_diff_var_dict()
    # Reuse expression objects so shared formulas retain their graph structure.
    block: Block = Block(name='', uid=2183)
    return block


def _build_block__266(factory: VarFactory, blocks: dict[int, Block]) -> Block:
    """Construct .

    :param factory: Circuit-wide symbolic namespace.
    :param blocks: Already constructed children indexed by stable identity.
    :return: Complete block with its original equations and initialization.
    """
    variables: dict[int, Var] = factory.get_vars_dict()
    constants: dict[int, Const] = factory.get_const_dict()
    derivatives: dict[int, Var] = factory.get_diff_var_dict()
    # Reuse expression objects so shared formulas retain their graph structure.
    block: Block = Block(name='', uid=2182,
        algebraic_vars=list((variables[2179], variables[2178])),
        out_vars=list((variables[2179], variables[2178])),
        external_mapping=dict(((enums.VarPowerFlowReferenceType.Vdc, None), (enums.VarPowerFlowReferenceType.d_Vdc, None), (enums.VarPowerFlowReferenceType.Vm, variables[2179]), (enums.VarPowerFlowReferenceType.Va, variables[2178]), (enums.VarPowerFlowReferenceType.P, variables[2181]), (enums.VarPowerFlowReferenceType.Q, variables[2180]))))
    return block


def _build_block__267(factory: VarFactory, blocks: dict[int, Block]) -> Block:
    """Construct .

    :param factory: Circuit-wide symbolic namespace.
    :param blocks: Already constructed children indexed by stable identity.
    :return: Complete block with its original equations and initialization.
    """
    variables: dict[int, Var] = factory.get_vars_dict()
    constants: dict[int, Const] = factory.get_const_dict()
    derivatives: dict[int, Var] = factory.get_diff_var_dict()
    # Reuse expression objects so shared formulas retain their graph structure.
    block: Block = Block(name='', uid=2177)
    return block


def _build_block__268(factory: VarFactory, blocks: dict[int, Block]) -> Block:
    """Construct .

    :param factory: Circuit-wide symbolic namespace.
    :param blocks: Already constructed children indexed by stable identity.
    :return: Complete block with its original equations and initialization.
    """
    variables: dict[int, Var] = factory.get_vars_dict()
    constants: dict[int, Const] = factory.get_const_dict()
    derivatives: dict[int, Var] = factory.get_diff_var_dict()
    # Reuse expression objects so shared formulas retain their graph structure.
    block: Block = Block(name='', uid=2176,
        algebraic_vars=list((variables[2173], variables[2172])),
        out_vars=list((variables[2173], variables[2172])),
        external_mapping=dict(((enums.VarPowerFlowReferenceType.Vdc, None), (enums.VarPowerFlowReferenceType.d_Vdc, None), (enums.VarPowerFlowReferenceType.Vm, variables[2173]), (enums.VarPowerFlowReferenceType.Va, variables[2172]), (enums.VarPowerFlowReferenceType.P, variables[2175]), (enums.VarPowerFlowReferenceType.Q, variables[2174]))))
    return block


def _build_block__269(factory: VarFactory, blocks: dict[int, Block]) -> Block:
    """Construct .

    :param factory: Circuit-wide symbolic namespace.
    :param blocks: Already constructed children indexed by stable identity.
    :return: Complete block with its original equations and initialization.
    """
    variables: dict[int, Var] = factory.get_vars_dict()
    constants: dict[int, Const] = factory.get_const_dict()
    derivatives: dict[int, Var] = factory.get_diff_var_dict()
    # Reuse expression objects so shared formulas retain their graph structure.
    block: Block = Block(name='', uid=2171)
    return block


def _build_block__270(factory: VarFactory, blocks: dict[int, Block]) -> Block:
    """Construct .

    :param factory: Circuit-wide symbolic namespace.
    :param blocks: Already constructed children indexed by stable identity.
    :return: Complete block with its original equations and initialization.
    """
    variables: dict[int, Var] = factory.get_vars_dict()
    constants: dict[int, Const] = factory.get_const_dict()
    derivatives: dict[int, Var] = factory.get_diff_var_dict()
    # Reuse expression objects so shared formulas retain their graph structure.
    block: Block = Block(name='', uid=2170,
        algebraic_vars=list((variables[2167], variables[2166])),
        out_vars=list((variables[2167], variables[2166])),
        external_mapping=dict(((enums.VarPowerFlowReferenceType.Vdc, None), (enums.VarPowerFlowReferenceType.d_Vdc, None), (enums.VarPowerFlowReferenceType.Vm, variables[2167]), (enums.VarPowerFlowReferenceType.Va, variables[2166]), (enums.VarPowerFlowReferenceType.P, variables[2169]), (enums.VarPowerFlowReferenceType.Q, variables[2168]))))
    return block


def _build_block__271(factory: VarFactory, blocks: dict[int, Block]) -> Block:
    """Construct .

    :param factory: Circuit-wide symbolic namespace.
    :param blocks: Already constructed children indexed by stable identity.
    :return: Complete block with its original equations and initialization.
    """
    variables: dict[int, Var] = factory.get_vars_dict()
    constants: dict[int, Const] = factory.get_const_dict()
    derivatives: dict[int, Var] = factory.get_diff_var_dict()
    # Reuse expression objects so shared formulas retain their graph structure.
    block: Block = Block(name='', uid=2165)
    return block


def _build_block__272(factory: VarFactory, blocks: dict[int, Block]) -> Block:
    """Construct .

    :param factory: Circuit-wide symbolic namespace.
    :param blocks: Already constructed children indexed by stable identity.
    :return: Complete block with its original equations and initialization.
    """
    variables: dict[int, Var] = factory.get_vars_dict()
    constants: dict[int, Const] = factory.get_const_dict()
    derivatives: dict[int, Var] = factory.get_diff_var_dict()
    # Reuse expression objects so shared formulas retain their graph structure.
    block: Block = Block(name='', uid=2164,
        algebraic_vars=list((variables[2161], variables[2160])),
        out_vars=list((variables[2161], variables[2160])),
        external_mapping=dict(((enums.VarPowerFlowReferenceType.Vdc, None), (enums.VarPowerFlowReferenceType.d_Vdc, None), (enums.VarPowerFlowReferenceType.Vm, variables[2161]), (enums.VarPowerFlowReferenceType.Va, variables[2160]), (enums.VarPowerFlowReferenceType.P, variables[2163]), (enums.VarPowerFlowReferenceType.Q, variables[2162]))))
    return block


def _build_block__273(factory: VarFactory, blocks: dict[int, Block]) -> Block:
    """Construct .

    :param factory: Circuit-wide symbolic namespace.
    :param blocks: Already constructed children indexed by stable identity.
    :return: Complete block with its original equations and initialization.
    """
    variables: dict[int, Var] = factory.get_vars_dict()
    constants: dict[int, Const] = factory.get_const_dict()
    derivatives: dict[int, Var] = factory.get_diff_var_dict()
    # Reuse expression objects so shared formulas retain their graph structure.
    block: Block = Block(name='', uid=2159)
    return block


def _build_block__274(factory: VarFactory, blocks: dict[int, Block]) -> Block:
    """Construct .

    :param factory: Circuit-wide symbolic namespace.
    :param blocks: Already constructed children indexed by stable identity.
    :return: Complete block with its original equations and initialization.
    """
    variables: dict[int, Var] = factory.get_vars_dict()
    constants: dict[int, Const] = factory.get_const_dict()
    derivatives: dict[int, Var] = factory.get_diff_var_dict()
    # Reuse expression objects so shared formulas retain their graph structure.
    block: Block = Block(name='', uid=2158,
        algebraic_vars=list((variables[2155], variables[2154])),
        out_vars=list((variables[2155], variables[2154])),
        external_mapping=dict(((enums.VarPowerFlowReferenceType.Vdc, None), (enums.VarPowerFlowReferenceType.d_Vdc, None), (enums.VarPowerFlowReferenceType.Vm, variables[2155]), (enums.VarPowerFlowReferenceType.Va, variables[2154]), (enums.VarPowerFlowReferenceType.P, variables[2157]), (enums.VarPowerFlowReferenceType.Q, variables[2156]))))
    return block


def _build_block__275(factory: VarFactory, blocks: dict[int, Block]) -> Block:
    """Construct .

    :param factory: Circuit-wide symbolic namespace.
    :param blocks: Already constructed children indexed by stable identity.
    :return: Complete block with its original equations and initialization.
    """
    variables: dict[int, Var] = factory.get_vars_dict()
    constants: dict[int, Const] = factory.get_const_dict()
    derivatives: dict[int, Var] = factory.get_diff_var_dict()
    # Reuse expression objects so shared formulas retain their graph structure.
    block: Block = Block(name='', uid=2153)
    return block


def _build_block__276(factory: VarFactory, blocks: dict[int, Block]) -> Block:
    """Construct .

    :param factory: Circuit-wide symbolic namespace.
    :param blocks: Already constructed children indexed by stable identity.
    :return: Complete block with its original equations and initialization.
    """
    variables: dict[int, Var] = factory.get_vars_dict()
    constants: dict[int, Const] = factory.get_const_dict()
    derivatives: dict[int, Var] = factory.get_diff_var_dict()
    # Reuse expression objects so shared formulas retain their graph structure.
    block: Block = Block(name='', uid=2152,
        algebraic_vars=list((variables[2149], variables[2148])),
        out_vars=list((variables[2149], variables[2148])),
        external_mapping=dict(((enums.VarPowerFlowReferenceType.Vdc, None), (enums.VarPowerFlowReferenceType.d_Vdc, None), (enums.VarPowerFlowReferenceType.Vm, variables[2149]), (enums.VarPowerFlowReferenceType.Va, variables[2148]), (enums.VarPowerFlowReferenceType.P, variables[2151]), (enums.VarPowerFlowReferenceType.Q, variables[2150]))))
    return block


def _build_block__277(factory: VarFactory, blocks: dict[int, Block]) -> Block:
    """Construct .

    :param factory: Circuit-wide symbolic namespace.
    :param blocks: Already constructed children indexed by stable identity.
    :return: Complete block with its original equations and initialization.
    """
    variables: dict[int, Var] = factory.get_vars_dict()
    constants: dict[int, Const] = factory.get_const_dict()
    derivatives: dict[int, Var] = factory.get_diff_var_dict()
    # Reuse expression objects so shared formulas retain their graph structure.
    block: Block = Block(name='', uid=2147)
    return block


def _build_block__278(factory: VarFactory, blocks: dict[int, Block]) -> Block:
    """Construct .

    :param factory: Circuit-wide symbolic namespace.
    :param blocks: Already constructed children indexed by stable identity.
    :return: Complete block with its original equations and initialization.
    """
    variables: dict[int, Var] = factory.get_vars_dict()
    constants: dict[int, Const] = factory.get_const_dict()
    derivatives: dict[int, Var] = factory.get_diff_var_dict()
    # Reuse expression objects so shared formulas retain their graph structure.
    block: Block = Block(name='', uid=2146,
        algebraic_vars=list((variables[2143], variables[2142])),
        out_vars=list((variables[2143], variables[2142])),
        external_mapping=dict(((enums.VarPowerFlowReferenceType.Vdc, None), (enums.VarPowerFlowReferenceType.d_Vdc, None), (enums.VarPowerFlowReferenceType.Vm, variables[2143]), (enums.VarPowerFlowReferenceType.Va, variables[2142]), (enums.VarPowerFlowReferenceType.P, variables[2145]), (enums.VarPowerFlowReferenceType.Q, variables[2144]))))
    return block


def _build_block__279(factory: VarFactory, blocks: dict[int, Block]) -> Block:
    """Construct .

    :param factory: Circuit-wide symbolic namespace.
    :param blocks: Already constructed children indexed by stable identity.
    :return: Complete block with its original equations and initialization.
    """
    variables: dict[int, Var] = factory.get_vars_dict()
    constants: dict[int, Const] = factory.get_const_dict()
    derivatives: dict[int, Var] = factory.get_diff_var_dict()
    # Reuse expression objects so shared formulas retain their graph structure.
    block: Block = Block(name='', uid=2141)
    return block


def _build_block__280(factory: VarFactory, blocks: dict[int, Block]) -> Block:
    """Construct .

    :param factory: Circuit-wide symbolic namespace.
    :param blocks: Already constructed children indexed by stable identity.
    :return: Complete block with its original equations and initialization.
    """
    variables: dict[int, Var] = factory.get_vars_dict()
    constants: dict[int, Const] = factory.get_const_dict()
    derivatives: dict[int, Var] = factory.get_diff_var_dict()
    # Reuse expression objects so shared formulas retain their graph structure.
    block: Block = Block(name='', uid=2140,
        algebraic_vars=list((variables[2137], variables[2136])),
        out_vars=list((variables[2137], variables[2136])),
        external_mapping=dict(((enums.VarPowerFlowReferenceType.Vdc, None), (enums.VarPowerFlowReferenceType.d_Vdc, None), (enums.VarPowerFlowReferenceType.Vm, variables[2137]), (enums.VarPowerFlowReferenceType.Va, variables[2136]), (enums.VarPowerFlowReferenceType.P, variables[2139]), (enums.VarPowerFlowReferenceType.Q, variables[2138]))))
    return block


def _build_block__281(factory: VarFactory, blocks: dict[int, Block]) -> Block:
    """Construct .

    :param factory: Circuit-wide symbolic namespace.
    :param blocks: Already constructed children indexed by stable identity.
    :return: Complete block with its original equations and initialization.
    """
    variables: dict[int, Var] = factory.get_vars_dict()
    constants: dict[int, Const] = factory.get_const_dict()
    derivatives: dict[int, Var] = factory.get_diff_var_dict()
    # Reuse expression objects so shared formulas retain their graph structure.
    block: Block = Block(name='', uid=2135)
    return block


def _build_block__282(factory: VarFactory, blocks: dict[int, Block]) -> Block:
    """Construct .

    :param factory: Circuit-wide symbolic namespace.
    :param blocks: Already constructed children indexed by stable identity.
    :return: Complete block with its original equations and initialization.
    """
    variables: dict[int, Var] = factory.get_vars_dict()
    constants: dict[int, Const] = factory.get_const_dict()
    derivatives: dict[int, Var] = factory.get_diff_var_dict()
    # Reuse expression objects so shared formulas retain their graph structure.
    block: Block = Block(name='', uid=2134,
        algebraic_vars=list((variables[2131], variables[2130])),
        out_vars=list((variables[2131], variables[2130])),
        external_mapping=dict(((enums.VarPowerFlowReferenceType.Vdc, None), (enums.VarPowerFlowReferenceType.d_Vdc, None), (enums.VarPowerFlowReferenceType.Vm, variables[2131]), (enums.VarPowerFlowReferenceType.Va, variables[2130]), (enums.VarPowerFlowReferenceType.P, variables[2133]), (enums.VarPowerFlowReferenceType.Q, variables[2132]))))
    return block


def _build_block__283(factory: VarFactory, blocks: dict[int, Block]) -> Block:
    """Construct .

    :param factory: Circuit-wide symbolic namespace.
    :param blocks: Already constructed children indexed by stable identity.
    :return: Complete block with its original equations and initialization.
    """
    variables: dict[int, Var] = factory.get_vars_dict()
    constants: dict[int, Const] = factory.get_const_dict()
    derivatives: dict[int, Var] = factory.get_diff_var_dict()
    # Reuse expression objects so shared formulas retain their graph structure.
    block: Block = Block(name='', uid=2129)
    return block


def _build_block__284(factory: VarFactory, blocks: dict[int, Block]) -> Block:
    """Construct .

    :param factory: Circuit-wide symbolic namespace.
    :param blocks: Already constructed children indexed by stable identity.
    :return: Complete block with its original equations and initialization.
    """
    variables: dict[int, Var] = factory.get_vars_dict()
    constants: dict[int, Const] = factory.get_const_dict()
    derivatives: dict[int, Var] = factory.get_diff_var_dict()
    # Reuse expression objects so shared formulas retain their graph structure.
    block: Block = Block(name='', uid=2128,
        algebraic_vars=list((variables[2125], variables[2124])),
        out_vars=list((variables[2125], variables[2124])),
        external_mapping=dict(((enums.VarPowerFlowReferenceType.Vdc, None), (enums.VarPowerFlowReferenceType.d_Vdc, None), (enums.VarPowerFlowReferenceType.Vm, variables[2125]), (enums.VarPowerFlowReferenceType.Va, variables[2124]), (enums.VarPowerFlowReferenceType.P, variables[2127]), (enums.VarPowerFlowReferenceType.Q, variables[2126]))))
    return block


def _build_block__285(factory: VarFactory, blocks: dict[int, Block]) -> Block:
    """Construct .

    :param factory: Circuit-wide symbolic namespace.
    :param blocks: Already constructed children indexed by stable identity.
    :return: Complete block with its original equations and initialization.
    """
    variables: dict[int, Var] = factory.get_vars_dict()
    constants: dict[int, Const] = factory.get_const_dict()
    derivatives: dict[int, Var] = factory.get_diff_var_dict()
    # Reuse expression objects so shared formulas retain their graph structure.
    block: Block = Block(name='', uid=2123)
    return block


def _build_block__286(factory: VarFactory, blocks: dict[int, Block]) -> Block:
    """Construct .

    :param factory: Circuit-wide symbolic namespace.
    :param blocks: Already constructed children indexed by stable identity.
    :return: Complete block with its original equations and initialization.
    """
    variables: dict[int, Var] = factory.get_vars_dict()
    constants: dict[int, Const] = factory.get_const_dict()
    derivatives: dict[int, Var] = factory.get_diff_var_dict()
    # Reuse expression objects so shared formulas retain their graph structure.
    block: Block = Block(name='', uid=2122,
        algebraic_vars=list((variables[2119], variables[2118])),
        out_vars=list((variables[2119], variables[2118])),
        external_mapping=dict(((enums.VarPowerFlowReferenceType.Vdc, None), (enums.VarPowerFlowReferenceType.d_Vdc, None), (enums.VarPowerFlowReferenceType.Vm, variables[2119]), (enums.VarPowerFlowReferenceType.Va, variables[2118]), (enums.VarPowerFlowReferenceType.P, variables[2121]), (enums.VarPowerFlowReferenceType.Q, variables[2120]))))
    return block


def _build_block__287(factory: VarFactory, blocks: dict[int, Block]) -> Block:
    """Construct .

    :param factory: Circuit-wide symbolic namespace.
    :param blocks: Already constructed children indexed by stable identity.
    :return: Complete block with its original equations and initialization.
    """
    variables: dict[int, Var] = factory.get_vars_dict()
    constants: dict[int, Const] = factory.get_const_dict()
    derivatives: dict[int, Var] = factory.get_diff_var_dict()
    # Reuse expression objects so shared formulas retain their graph structure.
    block: Block = Block(name='', uid=2117)
    return block


def _build_block__288(factory: VarFactory, blocks: dict[int, Block]) -> Block:
    """Construct .

    :param factory: Circuit-wide symbolic namespace.
    :param blocks: Already constructed children indexed by stable identity.
    :return: Complete block with its original equations and initialization.
    """
    variables: dict[int, Var] = factory.get_vars_dict()
    constants: dict[int, Const] = factory.get_const_dict()
    derivatives: dict[int, Var] = factory.get_diff_var_dict()
    # Reuse expression objects so shared formulas retain their graph structure.
    block: Block = Block(name='', uid=2116,
        algebraic_vars=list((variables[2113], variables[2112])),
        out_vars=list((variables[2113], variables[2112])),
        external_mapping=dict(((enums.VarPowerFlowReferenceType.Vdc, None), (enums.VarPowerFlowReferenceType.d_Vdc, None), (enums.VarPowerFlowReferenceType.Vm, variables[2113]), (enums.VarPowerFlowReferenceType.Va, variables[2112]), (enums.VarPowerFlowReferenceType.P, variables[2115]), (enums.VarPowerFlowReferenceType.Q, variables[2114]))))
    return block


def _build_block__289(factory: VarFactory, blocks: dict[int, Block]) -> Block:
    """Construct .

    :param factory: Circuit-wide symbolic namespace.
    :param blocks: Already constructed children indexed by stable identity.
    :return: Complete block with its original equations and initialization.
    """
    variables: dict[int, Var] = factory.get_vars_dict()
    constants: dict[int, Const] = factory.get_const_dict()
    derivatives: dict[int, Var] = factory.get_diff_var_dict()
    # Reuse expression objects so shared formulas retain their graph structure.
    block: Block = Block(name='', uid=2111)
    return block


def _build_block_dgs_elmlod_general_load_290(factory: VarFactory, blocks: dict[int, Block]) -> Block:
    """Construct DGS ElmLod General Load.

    :param factory: Circuit-wide symbolic namespace.
    :param blocks: Already constructed children indexed by stable identity.
    :return: Complete block with its original equations and initialization.
    """
    variables: dict[int, Var] = factory.get_vars_dict()
    constants: dict[int, Const] = factory.get_const_dict()
    derivatives: dict[int, Var] = factory.get_diff_var_dict()
    # Reuse expression objects so shared formulas retain their graph structure.
    expr_000: Expr = BinOp(variables[2096], '/', variables[2097])
    expr_001: Expr = BinOp(expr_000, '**', constants[2108])
    expr_002: Expr = BinOp(variables[2099], '*', expr_001)
    expr_003: Expr = BinOp(variables[2094], '-', expr_002)
    expr_004: Expr = BinOp(variables[2096], '/', variables[2097])
    expr_005: Expr = BinOp(expr_004, '**', constants[2103])
    expr_006: Expr = BinOp(variables[2098], '*', expr_005)
    expr_007: Expr = BinOp(variables[2093], '-', expr_006)
    block: Block = Block(name='DGS ElmLod General Load', uid=2110,
        algebraic_vars=list((variables[2094], variables[2093])),
        in_vars=list((variables[2096], variables[2095])),
        out_vars=list((variables[2094], variables[2093])),
        algebraic_eqs=list((expr_003, expr_007)),
        event_dict=dict(((variables[2099], variables[2094]), (variables[2098], variables[2093]), (variables[2097], variables[2096]))),
        external_mapping=dict(((enums.VarPowerFlowReferenceType.P, variables[2094]), (enums.VarPowerFlowReferenceType.Q, variables[2093]), (enums.VarPowerFlowReferenceType.Vm, variables[2096]), (enums.VarPowerFlowReferenceType.Va, variables[2095]))),
        api_obj_mapping=dict(((enums.ParamPowerFlowReferenceType.Pl0, variables[2099]), (enums.ParamPowerFlowReferenceType.Ql0, variables[2098]))))
    return block


def _build_block__291(factory: VarFactory, blocks: dict[int, Block]) -> Block:
    """Construct .

    :param factory: Circuit-wide symbolic namespace.
    :param blocks: Already constructed children indexed by stable identity.
    :return: Complete block with its original equations and initialization.
    """
    variables: dict[int, Var] = factory.get_vars_dict()
    constants: dict[int, Const] = factory.get_const_dict()
    derivatives: dict[int, Var] = factory.get_diff_var_dict()
    # Reuse expression objects so shared formulas retain their graph structure.
    block: Block = Block(name='', uid=2092)
    return block


def _build_block_dgs_elmlod_load1_292(factory: VarFactory, blocks: dict[int, Block]) -> Block:
    """Construct DGS ElmLod Load1.

    :param factory: Circuit-wide symbolic namespace.
    :param blocks: Already constructed children indexed by stable identity.
    :return: Complete block with its original equations and initialization.
    """
    variables: dict[int, Var] = factory.get_vars_dict()
    constants: dict[int, Const] = factory.get_const_dict()
    derivatives: dict[int, Var] = factory.get_diff_var_dict()
    # Reuse expression objects so shared formulas retain their graph structure.
    expr_000: Expr = BinOp(variables[2077], '/', variables[2078])
    expr_001: Expr = BinOp(expr_000, '**', constants[2089])
    expr_002: Expr = BinOp(variables[2080], '*', expr_001)
    expr_003: Expr = BinOp(variables[2075], '-', expr_002)
    expr_004: Expr = BinOp(variables[2077], '/', variables[2078])
    expr_005: Expr = BinOp(expr_004, '**', constants[2084])
    expr_006: Expr = BinOp(variables[2079], '*', expr_005)
    expr_007: Expr = BinOp(variables[2074], '-', expr_006)
    block: Block = Block(name='DGS ElmLod Load1', uid=2091,
        algebraic_vars=list((variables[2075], variables[2074])),
        in_vars=list((variables[2077], variables[2076])),
        out_vars=list((variables[2075], variables[2074])),
        algebraic_eqs=list((expr_003, expr_007)),
        event_dict=dict(((variables[2080], variables[2075]), (variables[2079], variables[2074]), (variables[2078], variables[2077]))),
        external_mapping=dict(((enums.VarPowerFlowReferenceType.P, variables[2075]), (enums.VarPowerFlowReferenceType.Q, variables[2074]), (enums.VarPowerFlowReferenceType.Vm, variables[2077]), (enums.VarPowerFlowReferenceType.Va, variables[2076]))),
        api_obj_mapping=dict(((enums.ParamPowerFlowReferenceType.Pl0, variables[2080]), (enums.ParamPowerFlowReferenceType.Ql0, variables[2079]))))
    return block


def _build_block__293(factory: VarFactory, blocks: dict[int, Block]) -> Block:
    """Construct .

    :param factory: Circuit-wide symbolic namespace.
    :param blocks: Already constructed children indexed by stable identity.
    :return: Complete block with its original equations and initialization.
    """
    variables: dict[int, Var] = factory.get_vars_dict()
    constants: dict[int, Const] = factory.get_const_dict()
    derivatives: dict[int, Var] = factory.get_diff_var_dict()
    # Reuse expression objects so shared formulas retain their graph structure.
    block: Block = Block(name='', uid=2073)
    return block


def _build_block__294(factory: VarFactory, blocks: dict[int, Block]) -> Block:
    """Construct .

    :param factory: Circuit-wide symbolic namespace.
    :param blocks: Already constructed children indexed by stable identity.
    :return: Complete block with its original equations and initialization.
    """
    variables: dict[int, Var] = factory.get_vars_dict()
    constants: dict[int, Const] = factory.get_const_dict()
    derivatives: dict[int, Var] = factory.get_diff_var_dict()
    # Reuse expression objects so shared formulas retain their graph structure.
    block: Block = Block(name='', uid=2072)
    return block


def _build_block__295(factory: VarFactory, blocks: dict[int, Block]) -> Block:
    """Construct .

    :param factory: Circuit-wide symbolic namespace.
    :param blocks: Already constructed children indexed by stable identity.
    :return: Complete block with its original equations and initialization.
    """
    variables: dict[int, Var] = factory.get_vars_dict()
    constants: dict[int, Const] = factory.get_const_dict()
    derivatives: dict[int, Var] = factory.get_diff_var_dict()
    # Reuse expression objects so shared formulas retain their graph structure.
    block: Block = Block(name='', uid=2071)
    return block


def _build_block_dgs_shunt_rms_shell_296(factory: VarFactory, blocks: dict[int, Block]) -> Block:
    """Construct DGS shunt RMS shell.

    :param factory: Circuit-wide symbolic namespace.
    :param blocks: Already constructed children indexed by stable identity.
    :return: Complete block with its original equations and initialization.
    """
    variables: dict[int, Var] = factory.get_vars_dict()
    constants: dict[int, Const] = factory.get_const_dict()
    derivatives: dict[int, Var] = factory.get_diff_var_dict()
    # Reuse expression objects so shared formulas retain their graph structure.
    expr_000: Expr = BinOp(variables[2048], '**', constants[2069])
    expr_001: Expr = BinOp(variables[2052], '*', expr_000)
    expr_002: Expr = BinOp(variables[2054], '+', expr_001)
    expr_003: Expr = BinOp(variables[2048], '**', constants[2065])
    expr_004: Expr = BinOp(variables[2050], '*', expr_003)
    expr_005: Expr = BinOp(variables[2053], '-', expr_004)
    expr_006: Expr = UnOp('-', variables[2052])
    expr_007: Expr = BinOp(variables[2048], '**', constants[2060])
    expr_008: Expr = BinOp(expr_006, '*', expr_007)
    expr_009: Expr = BinOp(variables[2048], '**', constants[2057])
    expr_010: Expr = BinOp(variables[2050], '*', expr_009)
    block: Block = Block(name='DGS shunt RMS shell', uid=2070,
        algebraic_vars=list((variables[2054], variables[2053])),
        in_vars=list((variables[2048], variables[2047])),
        algebraic_eqs=list((expr_002, expr_005)),
        init_eqs=dict(((variables[2054], expr_008), (variables[2053], expr_010))),
        event_dict=dict(((variables[2052], constants[2051]), (variables[2050], constants[2049]))),
        external_mapping=dict(((enums.VarPowerFlowReferenceType.Vm, variables[2048]), (enums.VarPowerFlowReferenceType.Va, variables[2047]), (enums.VarPowerFlowReferenceType.P, variables[2054]), (enums.VarPowerFlowReferenceType.Q, variables[2053]))),
        api_obj_mapping=dict(((enums.ParamPowerFlowReferenceType.g, variables[2052]), (enums.ParamPowerFlowReferenceType.b, variables[2050]))))
    return block


def _build_block__297(factory: VarFactory, blocks: dict[int, Block]) -> Block:
    """Construct .

    :param factory: Circuit-wide symbolic namespace.
    :param blocks: Already constructed children indexed by stable identity.
    :return: Complete block with its original equations and initialization.
    """
    variables: dict[int, Var] = factory.get_vars_dict()
    constants: dict[int, Const] = factory.get_const_dict()
    derivatives: dict[int, Var] = factory.get_diff_var_dict()
    # Reuse expression objects so shared formulas retain their graph structure.
    block: Block = Block(name='', uid=2046)
    return block


def _build_block_dgs_shunt_rms_shell_298(factory: VarFactory, blocks: dict[int, Block]) -> Block:
    """Construct DGS shunt RMS shell.

    :param factory: Circuit-wide symbolic namespace.
    :param blocks: Already constructed children indexed by stable identity.
    :return: Complete block with its original equations and initialization.
    """
    variables: dict[int, Var] = factory.get_vars_dict()
    constants: dict[int, Const] = factory.get_const_dict()
    derivatives: dict[int, Var] = factory.get_diff_var_dict()
    # Reuse expression objects so shared formulas retain their graph structure.
    expr_000: Expr = BinOp(variables[2023], '**', constants[2044])
    expr_001: Expr = BinOp(variables[2027], '*', expr_000)
    expr_002: Expr = BinOp(variables[2029], '+', expr_001)
    expr_003: Expr = BinOp(variables[2023], '**', constants[2040])
    expr_004: Expr = BinOp(variables[2025], '*', expr_003)
    expr_005: Expr = BinOp(variables[2028], '-', expr_004)
    expr_006: Expr = UnOp('-', variables[2027])
    expr_007: Expr = BinOp(variables[2023], '**', constants[2035])
    expr_008: Expr = BinOp(expr_006, '*', expr_007)
    expr_009: Expr = BinOp(variables[2023], '**', constants[2032])
    expr_010: Expr = BinOp(variables[2025], '*', expr_009)
    block: Block = Block(name='DGS shunt RMS shell', uid=2045,
        algebraic_vars=list((variables[2029], variables[2028])),
        in_vars=list((variables[2023], variables[2022])),
        algebraic_eqs=list((expr_002, expr_005)),
        init_eqs=dict(((variables[2029], expr_008), (variables[2028], expr_010))),
        event_dict=dict(((variables[2027], constants[2026]), (variables[2025], constants[2024]))),
        external_mapping=dict(((enums.VarPowerFlowReferenceType.Vm, variables[2023]), (enums.VarPowerFlowReferenceType.Va, variables[2022]), (enums.VarPowerFlowReferenceType.P, variables[2029]), (enums.VarPowerFlowReferenceType.Q, variables[2028]))),
        api_obj_mapping=dict(((enums.ParamPowerFlowReferenceType.g, variables[2027]), (enums.ParamPowerFlowReferenceType.b, variables[2025]))))
    return block


def _build_block__299(factory: VarFactory, blocks: dict[int, Block]) -> Block:
    """Construct .

    :param factory: Circuit-wide symbolic namespace.
    :param blocks: Already constructed children indexed by stable identity.
    :return: Complete block with its original equations and initialization.
    """
    variables: dict[int, Var] = factory.get_vars_dict()
    constants: dict[int, Const] = factory.get_const_dict()
    derivatives: dict[int, Var] = factory.get_diff_var_dict()
    # Reuse expression objects so shared formulas retain their graph structure.
    block: Block = Block(name='', uid=2021)
    return block


def _build_block_voltage_source_equations_300(factory: VarFactory, blocks: dict[int, Block]) -> Block:
    """Construct Voltage Source equations.

    :param factory: Circuit-wide symbolic namespace.
    :param blocks: Already constructed children indexed by stable identity.
    :return: Complete block with its original equations and initialization.
    """
    variables: dict[int, Var] = factory.get_vars_dict()
    constants: dict[int, Const] = factory.get_const_dict()
    derivatives: dict[int, Var] = factory.get_diff_var_dict()
    # Reuse expression objects so shared formulas retain their graph structure.
    expr_000: Expr = BinOp(variables[1931], '-', variables[1943])
    expr_001: Expr = BinOp(variables[1942], '-', variables[1930])
    expr_002: Expr = BinOp(expr_001, '-', constants[2018])
    expr_003: Expr = BinOp(expr_002, '+', constants[2016])
    expr_004: Expr = Func(expr_003, 'heaviside')
    expr_005: Expr = BinOp(variables[1930], '-', variables[1940])
    expr_006: Expr = BinOp(expr_005, '-', constants[2012])
    expr_007: Expr = BinOp(expr_006, '+', constants[2010])
    expr_008: Expr = Func(expr_007, 'heaviside')
    expr_009: Expr = BinOp(expr_004, '*', expr_008)
    expr_010: Expr = BinOp(expr_000, '*', expr_009)
    expr_011: Expr = BinOp(variables[1942], '-', variables[1930])
    expr_012: Expr = Func(expr_011, 'heaviside')
    expr_013: Expr = BinOp(variables[1930], '*', expr_012)
    expr_014: Expr = BinOp(variables[1942], '-', variables[1930])
    expr_015: Expr = Func(expr_014, 'heaviside')
    expr_016: Expr = BinOp(constants[2002], '-', expr_015)
    expr_017: Expr = BinOp(variables[1942], '*', expr_016)
    expr_018: Expr = BinOp(expr_013, '+', expr_017)
    expr_019: Expr = BinOp(variables[1940], '-', expr_018)
    expr_020: Expr = Func(expr_019, 'heaviside')
    expr_021: Expr = BinOp(variables[1940], '*', expr_020)
    expr_022: Expr = BinOp(variables[1940], '-', expr_018)
    expr_023: Expr = Func(expr_022, 'heaviside')
    expr_024: Expr = BinOp(constants[1993], '-', expr_023)
    expr_025: Expr = BinOp(expr_018, '*', expr_024)
    expr_026: Expr = BinOp(expr_021, '+', expr_025)
    expr_027: Expr = BinOp(variables[1930], '-', expr_026)
    expr_028: Expr = BinOp(constants[1986], '-', expr_009)
    expr_029: Expr = BinOp(expr_027, '*', expr_028)
    expr_030: Expr = BinOp(expr_010, '+', expr_029)
    expr_031: Expr = BinOp(variables[1932], '-', variables[1944])
    expr_032: Expr = BinOp(variables[1938], '-', variables[1929])
    expr_033: Expr = BinOp(expr_032, '-', constants[1980])
    expr_034: Expr = BinOp(expr_033, '+', constants[1978])
    expr_035: Expr = Func(expr_034, 'heaviside')
    expr_036: Expr = BinOp(variables[1929], '-', variables[1936])
    expr_037: Expr = BinOp(expr_036, '-', constants[1974])
    expr_038: Expr = BinOp(expr_037, '+', constants[1972])
    expr_039: Expr = Func(expr_038, 'heaviside')
    expr_040: Expr = BinOp(expr_035, '*', expr_039)
    expr_041: Expr = BinOp(expr_031, '*', expr_040)
    expr_042: Expr = BinOp(variables[1938], '-', variables[1929])
    expr_043: Expr = Func(expr_042, 'heaviside')
    expr_044: Expr = BinOp(variables[1929], '*', expr_043)
    expr_045: Expr = BinOp(variables[1938], '-', variables[1929])
    expr_046: Expr = Func(expr_045, 'heaviside')
    expr_047: Expr = BinOp(constants[1964], '-', expr_046)
    expr_048: Expr = BinOp(variables[1938], '*', expr_047)
    expr_049: Expr = BinOp(expr_044, '+', expr_048)
    expr_050: Expr = BinOp(variables[1936], '-', expr_049)
    expr_051: Expr = Func(expr_050, 'heaviside')
    expr_052: Expr = BinOp(variables[1936], '*', expr_051)
    expr_053: Expr = BinOp(variables[1936], '-', expr_049)
    expr_054: Expr = Func(expr_053, 'heaviside')
    expr_055: Expr = BinOp(constants[1955], '-', expr_054)
    expr_056: Expr = BinOp(expr_049, '*', expr_055)
    expr_057: Expr = BinOp(expr_052, '+', expr_056)
    expr_058: Expr = BinOp(variables[1929], '-', expr_057)
    expr_059: Expr = BinOp(constants[1948], '-', expr_040)
    expr_060: Expr = BinOp(expr_058, '*', expr_059)
    expr_061: Expr = BinOp(expr_041, '+', expr_060)
    block: Block = Block(name='Voltage Source equations', uid=1933,
        algebraic_vars=list((variables[1930], variables[1929])),
        in_vars=list((variables[1932], variables[1931])),
        out_vars=list((variables[1930], variables[1929])),
        algebraic_eqs=list((expr_030, expr_061)),
        event_dict=dict(((variables[1944], variables[1932]), (variables[1943], variables[1931]), (variables[1942], constants[1941]), (variables[1940], constants[1939]), (variables[1938], constants[1937]), (variables[1936], constants[1935]))))
    return block


def _build_block_dgs_external_grid_rms_shell_301(factory: VarFactory, blocks: dict[int, Block]) -> Block:
    """Construct DGS external grid RMS shell.

    :param factory: Circuit-wide symbolic namespace.
    :param blocks: Already constructed children indexed by stable identity.
    :return: Complete block with its original equations and initialization.
    """
    variables: dict[int, Var] = factory.get_vars_dict()
    constants: dict[int, Const] = factory.get_const_dict()
    derivatives: dict[int, Var] = factory.get_diff_var_dict()
    # Reuse expression objects so shared formulas retain their graph structure.
    block: Block = Block(name='DGS external grid RMS shell', uid=1934,
        in_vars=list((variables[1932], variables[1931])),
        out_vars=list((variables[1930], variables[1929])),
        external_mapping=dict(((enums.VarPowerFlowReferenceType.P, variables[1930]), (enums.VarPowerFlowReferenceType.Q, variables[1929]), (enums.VarPowerFlowReferenceType.Vm, variables[1932]), (enums.VarPowerFlowReferenceType.Va, variables[1931]))),
        children=list((blocks[1933],)))
    return block


def _build_block__302(factory: VarFactory, blocks: dict[int, Block]) -> Block:
    """Construct .

    :param factory: Circuit-wide symbolic namespace.
    :param blocks: Already constructed children indexed by stable identity.
    :return: Complete block with its original equations and initialization.
    """
    variables: dict[int, Var] = factory.get_vars_dict()
    constants: dict[int, Const] = factory.get_const_dict()
    derivatives: dict[int, Var] = factory.get_diff_var_dict()
    # Reuse expression objects so shared formulas retain their graph structure.
    block: Block = Block(name='', uid=1928)
    return block


def _build_block__303(factory: VarFactory, blocks: dict[int, Block]) -> Block:
    """Construct .

    :param factory: Circuit-wide symbolic namespace.
    :param blocks: Already constructed children indexed by stable identity.
    :return: Complete block with its original equations and initialization.
    """
    variables: dict[int, Var] = factory.get_vars_dict()
    constants: dict[int, Const] = factory.get_const_dict()
    derivatives: dict[int, Var] = factory.get_diff_var_dict()
    # Reuse expression objects so shared formulas retain their graph structure.
    block: Block = Block(name='', uid=1927)
    return block


def _build_block__304(factory: VarFactory, blocks: dict[int, Block]) -> Block:
    """Construct .

    :param factory: Circuit-wide symbolic namespace.
    :param blocks: Already constructed children indexed by stable identity.
    :return: Complete block with its original equations and initialization.
    """
    variables: dict[int, Var] = factory.get_vars_dict()
    constants: dict[int, Const] = factory.get_const_dict()
    derivatives: dict[int, Var] = factory.get_diff_var_dict()
    # Reuse expression objects so shared formulas retain their graph structure.
    block: Block = Block(name='', uid=1926)
    return block


def _build_block__305(factory: VarFactory, blocks: dict[int, Block]) -> Block:
    """Construct .

    :param factory: Circuit-wide symbolic namespace.
    :param blocks: Already constructed children indexed by stable identity.
    :return: Complete block with its original equations and initialization.
    """
    variables: dict[int, Var] = factory.get_vars_dict()
    constants: dict[int, Const] = factory.get_const_dict()
    derivatives: dict[int, Var] = factory.get_diff_var_dict()
    # Reuse expression objects so shared formulas retain their graph structure.
    block: Block = Block(name='', uid=1925)
    return block


def _build_block__306(factory: VarFactory, blocks: dict[int, Block]) -> Block:
    """Construct .

    :param factory: Circuit-wide symbolic namespace.
    :param blocks: Already constructed children indexed by stable identity.
    :return: Complete block with its original equations and initialization.
    """
    variables: dict[int, Var] = factory.get_vars_dict()
    constants: dict[int, Const] = factory.get_const_dict()
    derivatives: dict[int, Var] = factory.get_diff_var_dict()
    # Reuse expression objects so shared formulas retain their graph structure.
    block: Block = Block(name='', uid=1924)
    return block


def _build_block__307(factory: VarFactory, blocks: dict[int, Block]) -> Block:
    """Construct .

    :param factory: Circuit-wide symbolic namespace.
    :param blocks: Already constructed children indexed by stable identity.
    :return: Complete block with its original equations and initialization.
    """
    variables: dict[int, Var] = factory.get_vars_dict()
    constants: dict[int, Const] = factory.get_const_dict()
    derivatives: dict[int, Var] = factory.get_diff_var_dict()
    # Reuse expression objects so shared formulas retain their graph structure.
    block: Block = Block(name='', uid=1923)
    return block


def _build_block__308(factory: VarFactory, blocks: dict[int, Block]) -> Block:
    """Construct .

    :param factory: Circuit-wide symbolic namespace.
    :param blocks: Already constructed children indexed by stable identity.
    :return: Complete block with its original equations and initialization.
    """
    variables: dict[int, Var] = factory.get_vars_dict()
    constants: dict[int, Const] = factory.get_const_dict()
    derivatives: dict[int, Var] = factory.get_diff_var_dict()
    # Reuse expression objects so shared formulas retain their graph structure.
    block: Block = Block(name='', uid=1922)
    return block


def _build_block__309(factory: VarFactory, blocks: dict[int, Block]) -> Block:
    """Construct .

    :param factory: Circuit-wide symbolic namespace.
    :param blocks: Already constructed children indexed by stable identity.
    :return: Complete block with its original equations and initialization.
    """
    variables: dict[int, Var] = factory.get_vars_dict()
    constants: dict[int, Const] = factory.get_const_dict()
    derivatives: dict[int, Var] = factory.get_diff_var_dict()
    # Reuse expression objects so shared formulas retain their graph structure.
    block: Block = Block(name='', uid=1921)
    return block


def _build_block__310(factory: VarFactory, blocks: dict[int, Block]) -> Block:
    """Construct .

    :param factory: Circuit-wide symbolic namespace.
    :param blocks: Already constructed children indexed by stable identity.
    :return: Complete block with its original equations and initialization.
    """
    variables: dict[int, Var] = factory.get_vars_dict()
    constants: dict[int, Const] = factory.get_const_dict()
    derivatives: dict[int, Var] = factory.get_diff_var_dict()
    # Reuse expression objects so shared formulas retain their graph structure.
    block: Block = Block(name='', uid=1920)
    return block


def _build_block__311(factory: VarFactory, blocks: dict[int, Block]) -> Block:
    """Construct .

    :param factory: Circuit-wide symbolic namespace.
    :param blocks: Already constructed children indexed by stable identity.
    :return: Complete block with its original equations and initialization.
    """
    variables: dict[int, Var] = factory.get_vars_dict()
    constants: dict[int, Const] = factory.get_const_dict()
    derivatives: dict[int, Var] = factory.get_diff_var_dict()
    # Reuse expression objects so shared formulas retain their graph structure.
    block: Block = Block(name='', uid=1919)
    return block


def _build_block__312(factory: VarFactory, blocks: dict[int, Block]) -> Block:
    """Construct .

    :param factory: Circuit-wide symbolic namespace.
    :param blocks: Already constructed children indexed by stable identity.
    :return: Complete block with its original equations and initialization.
    """
    variables: dict[int, Var] = factory.get_vars_dict()
    constants: dict[int, Const] = factory.get_const_dict()
    derivatives: dict[int, Var] = factory.get_diff_var_dict()
    # Reuse expression objects so shared formulas retain their graph structure.
    block: Block = Block(name='', uid=1918)
    return block


def _build_block__313(factory: VarFactory, blocks: dict[int, Block]) -> Block:
    """Construct .

    :param factory: Circuit-wide symbolic namespace.
    :param blocks: Already constructed children indexed by stable identity.
    :return: Complete block with its original equations and initialization.
    """
    variables: dict[int, Var] = factory.get_vars_dict()
    constants: dict[int, Const] = factory.get_const_dict()
    derivatives: dict[int, Var] = factory.get_diff_var_dict()
    # Reuse expression objects so shared formulas retain their graph structure.
    expr_000: Expr = BinOp(variables[1765], '**', constants[1917])
    expr_001: Expr = BinOp(variables[1775], '/', constants[1915])
    expr_002: Expr = BinOp(expr_001, '+', variables[1777])
    expr_003: Expr = BinOp(expr_000, '*', expr_002)
    expr_004: Expr = BinOp(variables[1773], '*', variables[1771])
    expr_005: Expr = BinOp(expr_004, '**', constants[1910])
    expr_006: Expr = BinOp(expr_003, '/', expr_005)
    expr_007: Expr = BinOp(variables[1773], '*', variables[1771])
    expr_008: Expr = BinOp(expr_007, '*', variables[1770])
    expr_009: Expr = BinOp(variables[1777], '/', expr_008)
    expr_010: Expr = BinOp(expr_009, '*', variables[1765])
    expr_011: Expr = BinOp(expr_010, '*', variables[1763])
    expr_012: Expr = BinOp(variables[1764], '-', variables[1762])
    expr_013: Expr = BinOp(expr_012, '-', variables[1772])
    expr_014: Expr = Func(expr_013, 'cos')
    expr_015: Expr = BinOp(expr_011, '*', expr_014)
    expr_016: Expr = BinOp(expr_006, '-', expr_015)
    expr_017: Expr = BinOp(variables[1773], '*', variables[1771])
    expr_018: Expr = BinOp(expr_017, '*', variables[1770])
    expr_019: Expr = BinOp(variables[1776], '/', expr_018)
    expr_020: Expr = BinOp(expr_019, '*', variables[1765])
    expr_021: Expr = BinOp(expr_020, '*', variables[1763])
    expr_022: Expr = BinOp(expr_012, '-', variables[1772])
    expr_023: Expr = BinOp(expr_022, '-', constants[1891])
    expr_024: Expr = Func(expr_023, 'sin')
    expr_025: Expr = BinOp(expr_021, '*', expr_024)
    expr_026: Expr = BinOp(expr_016, '-', expr_025)
    expr_027: Expr = BinOp(variables[1769], '*', expr_026)
    expr_028: Expr = BinOp(variables[1761], '-', expr_027)
    expr_029: Expr = BinOp(variables[1765], '**', constants[1884])
    expr_030: Expr = UnOp('-', expr_029)
    expr_031: Expr = BinOp(variables[1774], '/', constants[1881])
    expr_032: Expr = BinOp(expr_031, '+', variables[1776])
    expr_033: Expr = BinOp(expr_030, '*', expr_032)
    expr_034: Expr = BinOp(variables[1773], '*', variables[1771])
    expr_035: Expr = BinOp(expr_034, '**', constants[1876])
    expr_036: Expr = BinOp(expr_033, '/', expr_035)
    expr_037: Expr = BinOp(variables[1773], '*', variables[1771])
    expr_038: Expr = BinOp(expr_037, '*', variables[1770])
    expr_039: Expr = BinOp(variables[1777], '/', expr_038)
    expr_040: Expr = BinOp(expr_039, '*', variables[1765])
    expr_041: Expr = BinOp(expr_040, '*', variables[1763])
    expr_042: Expr = BinOp(variables[1764], '-', variables[1762])
    expr_043: Expr = BinOp(expr_042, '-', variables[1772])
    expr_044: Expr = Func(expr_043, 'sin')
    expr_045: Expr = BinOp(expr_041, '*', expr_044)
    expr_046: Expr = BinOp(expr_036, '-', expr_045)
    expr_047: Expr = BinOp(variables[1773], '*', variables[1771])
    expr_048: Expr = BinOp(expr_047, '*', variables[1770])
    expr_049: Expr = BinOp(variables[1776], '/', expr_048)
    expr_050: Expr = BinOp(expr_049, '*', variables[1765])
    expr_051: Expr = BinOp(expr_050, '*', variables[1763])
    expr_052: Expr = BinOp(expr_042, '-', variables[1772])
    expr_053: Expr = BinOp(expr_052, '-', constants[1857])
    expr_054: Expr = Func(expr_053, 'cos')
    expr_055: Expr = BinOp(expr_051, '*', expr_054)
    expr_056: Expr = BinOp(expr_046, '+', expr_055)
    expr_057: Expr = BinOp(variables[1769], '*', expr_056)
    expr_058: Expr = BinOp(variables[1760], '-', expr_057)
    expr_059: Expr = BinOp(variables[1763], '**', constants[1850])
    expr_060: Expr = BinOp(variables[1775], '/', constants[1848])
    expr_061: Expr = BinOp(expr_060, '+', variables[1777])
    expr_062: Expr = BinOp(expr_059, '*', expr_061)
    expr_063: Expr = BinOp(variables[1770], '**', constants[1844])
    expr_064: Expr = BinOp(expr_062, '/', expr_063)
    expr_065: Expr = BinOp(variables[1773], '*', variables[1771])
    expr_066: Expr = BinOp(expr_065, '*', variables[1770])
    expr_067: Expr = BinOp(variables[1777], '/', expr_066)
    expr_068: Expr = BinOp(expr_067, '*', variables[1763])
    expr_069: Expr = BinOp(expr_068, '*', variables[1765])
    expr_070: Expr = BinOp(variables[1764], '-', variables[1762])
    expr_071: Expr = BinOp(expr_070, '-', variables[1772])
    expr_072: Expr = Func(expr_071, 'cos')
    expr_073: Expr = BinOp(expr_069, '*', expr_072)
    expr_074: Expr = BinOp(expr_064, '-', expr_073)
    expr_075: Expr = BinOp(variables[1773], '*', variables[1771])
    expr_076: Expr = BinOp(expr_075, '*', variables[1770])
    expr_077: Expr = BinOp(variables[1776], '/', expr_076)
    expr_078: Expr = BinOp(expr_077, '*', variables[1763])
    expr_079: Expr = BinOp(expr_078, '*', variables[1765])
    expr_080: Expr = BinOp(expr_070, '-', variables[1772])
    expr_081: Expr = BinOp(expr_080, '-', constants[1825])
    expr_082: Expr = Func(expr_081, 'sin')
    expr_083: Expr = BinOp(expr_079, '*', expr_082)
    expr_084: Expr = BinOp(expr_074, '+', expr_083)
    expr_085: Expr = BinOp(variables[1769], '*', expr_084)
    expr_086: Expr = BinOp(variables[1759], '-', expr_085)
    expr_087: Expr = BinOp(variables[1763], '**', constants[1818])
    expr_088: Expr = UnOp('-', expr_087)
    expr_089: Expr = BinOp(variables[1774], '/', constants[1815])
    expr_090: Expr = BinOp(expr_089, '+', variables[1776])
    expr_091: Expr = BinOp(expr_088, '*', expr_090)
    expr_092: Expr = BinOp(variables[1770], '**', constants[1811])
    expr_093: Expr = BinOp(expr_091, '/', expr_092)
    expr_094: Expr = BinOp(variables[1773], '*', variables[1771])
    expr_095: Expr = BinOp(expr_094, '*', variables[1770])
    expr_096: Expr = BinOp(variables[1777], '/', expr_095)
    expr_097: Expr = BinOp(expr_096, '*', variables[1763])
    expr_098: Expr = BinOp(expr_097, '*', variables[1765])
    expr_099: Expr = BinOp(variables[1764], '-', variables[1762])
    expr_100: Expr = BinOp(expr_099, '-', variables[1772])
    expr_101: Expr = Func(expr_100, 'sin')
    expr_102: Expr = BinOp(expr_098, '*', expr_101)
    expr_103: Expr = BinOp(expr_093, '+', expr_102)
    expr_104: Expr = BinOp(variables[1773], '*', variables[1771])
    expr_105: Expr = BinOp(expr_104, '*', variables[1770])
    expr_106: Expr = BinOp(variables[1776], '/', expr_105)
    expr_107: Expr = BinOp(expr_106, '*', variables[1763])
    expr_108: Expr = BinOp(expr_107, '*', variables[1765])
    expr_109: Expr = BinOp(expr_099, '-', variables[1772])
    expr_110: Expr = BinOp(expr_109, '-', constants[1792])
    expr_111: Expr = Func(expr_110, 'cos')
    expr_112: Expr = BinOp(expr_108, '*', expr_111)
    expr_113: Expr = BinOp(expr_103, '+', expr_112)
    expr_114: Expr = BinOp(variables[1769], '*', expr_113)
    expr_115: Expr = BinOp(variables[1758], '-', expr_114)
    block: Block = Block(name='', uid=1766,
        algebraic_vars=list((variables[1761], variables[1760], variables[1759], variables[1758])),
        in_vars=list((variables[1765], variables[1764], variables[1763], variables[1762])),
        out_vars=list((variables[1761], variables[1760], variables[1759], variables[1758])),
        algebraic_eqs=list((expr_028, expr_058, expr_086, expr_115)),
        parameters=dict(((variables[1777], constants[1785]), (variables[1776], constants[1784]), (variables[1775], constants[1783]), (variables[1774], constants[1782]), (variables[1773], constants[1781]), (variables[1772], constants[1780]), (variables[1771], constants[1779]), (variables[1770], constants[1778]))),
        event_dict=dict(((variables[1769], constants[1768]),)),
        external_mapping=dict(((enums.VarPowerFlowReferenceType.Pf, variables[1761]), (enums.VarPowerFlowReferenceType.Pt, variables[1759]), (enums.VarPowerFlowReferenceType.Qf, variables[1760]), (enums.VarPowerFlowReferenceType.Qt, variables[1758]), (enums.VarPowerFlowReferenceType.Vaf, variables[1764]), (enums.VarPowerFlowReferenceType.Vmf, variables[1765]), (enums.VarPowerFlowReferenceType.Vmt, variables[1763]), (enums.VarPowerFlowReferenceType.Vat, variables[1762]))),
        api_obj_mapping=dict(((enums.ParamPowerFlowReferenceType.g, variables[1777]), (enums.ParamPowerFlowReferenceType.b, variables[1776]), (enums.ParamPowerFlowReferenceType.gFe, variables[1775]), (enums.ParamPowerFlowReferenceType.bsh, variables[1774]), (enums.ParamPowerFlowReferenceType.tap_module, variables[1773]), (enums.ParamPowerFlowReferenceType.tap_phase, variables[1772]), (enums.ParamPowerFlowReferenceType.vtap_f, variables[1771]), (enums.ParamPowerFlowReferenceType.vtap_t, variables[1770]))))
    return block


def _build_block_rms_trafo_template_314(factory: VarFactory, blocks: dict[int, Block]) -> Block:
    """Construct rms_trafo_template.

    :param factory: Circuit-wide symbolic namespace.
    :param blocks: Already constructed children indexed by stable identity.
    :return: Complete block with its original equations and initialization.
    """
    variables: dict[int, Var] = factory.get_vars_dict()
    constants: dict[int, Const] = factory.get_const_dict()
    derivatives: dict[int, Var] = factory.get_diff_var_dict()
    # Reuse expression objects so shared formulas retain their graph structure.
    block: Block = Block(name='rms_trafo_template', uid=1767,
        in_vars=list((variables[1765], variables[1764], variables[1763], variables[1762])),
        out_vars=list((variables[1761], variables[1760], variables[1759], variables[1758])),
        external_mapping=dict(((enums.VarPowerFlowReferenceType.Pf, variables[1761]), (enums.VarPowerFlowReferenceType.Pt, variables[1759]), (enums.VarPowerFlowReferenceType.Qf, variables[1760]), (enums.VarPowerFlowReferenceType.Qt, variables[1758]), (enums.VarPowerFlowReferenceType.Vaf, variables[1764]), (enums.VarPowerFlowReferenceType.Vmf, variables[1765]), (enums.VarPowerFlowReferenceType.Vmt, variables[1763]), (enums.VarPowerFlowReferenceType.Vat, variables[1762]))),
        children=list((blocks[1766],)))
    return block


def _build_block__315(factory: VarFactory, blocks: dict[int, Block]) -> Block:
    """Construct .

    :param factory: Circuit-wide symbolic namespace.
    :param blocks: Already constructed children indexed by stable identity.
    :return: Complete block with its original equations and initialization.
    """
    variables: dict[int, Var] = factory.get_vars_dict()
    constants: dict[int, Const] = factory.get_const_dict()
    derivatives: dict[int, Var] = factory.get_diff_var_dict()
    # Reuse expression objects so shared formulas retain their graph structure.
    block: Block = Block(name='', uid=1757)
    return block


def _build_block__316(factory: VarFactory, blocks: dict[int, Block]) -> Block:
    """Construct .

    :param factory: Circuit-wide symbolic namespace.
    :param blocks: Already constructed children indexed by stable identity.
    :return: Complete block with its original equations and initialization.
    """
    variables: dict[int, Var] = factory.get_vars_dict()
    constants: dict[int, Const] = factory.get_const_dict()
    derivatives: dict[int, Var] = factory.get_diff_var_dict()
    # Reuse expression objects so shared formulas retain their graph structure.
    expr_000: Expr = BinOp(variables[1604], '**', constants[1756])
    expr_001: Expr = BinOp(variables[1614], '/', constants[1754])
    expr_002: Expr = BinOp(expr_001, '+', variables[1616])
    expr_003: Expr = BinOp(expr_000, '*', expr_002)
    expr_004: Expr = BinOp(variables[1612], '*', variables[1610])
    expr_005: Expr = BinOp(expr_004, '**', constants[1749])
    expr_006: Expr = BinOp(expr_003, '/', expr_005)
    expr_007: Expr = BinOp(variables[1612], '*', variables[1610])
    expr_008: Expr = BinOp(expr_007, '*', variables[1609])
    expr_009: Expr = BinOp(variables[1616], '/', expr_008)
    expr_010: Expr = BinOp(expr_009, '*', variables[1604])
    expr_011: Expr = BinOp(expr_010, '*', variables[1602])
    expr_012: Expr = BinOp(variables[1603], '-', variables[1601])
    expr_013: Expr = BinOp(expr_012, '-', variables[1611])
    expr_014: Expr = Func(expr_013, 'cos')
    expr_015: Expr = BinOp(expr_011, '*', expr_014)
    expr_016: Expr = BinOp(expr_006, '-', expr_015)
    expr_017: Expr = BinOp(variables[1612], '*', variables[1610])
    expr_018: Expr = BinOp(expr_017, '*', variables[1609])
    expr_019: Expr = BinOp(variables[1615], '/', expr_018)
    expr_020: Expr = BinOp(expr_019, '*', variables[1604])
    expr_021: Expr = BinOp(expr_020, '*', variables[1602])
    expr_022: Expr = BinOp(expr_012, '-', variables[1611])
    expr_023: Expr = BinOp(expr_022, '-', constants[1730])
    expr_024: Expr = Func(expr_023, 'sin')
    expr_025: Expr = BinOp(expr_021, '*', expr_024)
    expr_026: Expr = BinOp(expr_016, '-', expr_025)
    expr_027: Expr = BinOp(variables[1608], '*', expr_026)
    expr_028: Expr = BinOp(variables[1600], '-', expr_027)
    expr_029: Expr = BinOp(variables[1604], '**', constants[1723])
    expr_030: Expr = UnOp('-', expr_029)
    expr_031: Expr = BinOp(variables[1613], '/', constants[1720])
    expr_032: Expr = BinOp(expr_031, '+', variables[1615])
    expr_033: Expr = BinOp(expr_030, '*', expr_032)
    expr_034: Expr = BinOp(variables[1612], '*', variables[1610])
    expr_035: Expr = BinOp(expr_034, '**', constants[1715])
    expr_036: Expr = BinOp(expr_033, '/', expr_035)
    expr_037: Expr = BinOp(variables[1612], '*', variables[1610])
    expr_038: Expr = BinOp(expr_037, '*', variables[1609])
    expr_039: Expr = BinOp(variables[1616], '/', expr_038)
    expr_040: Expr = BinOp(expr_039, '*', variables[1604])
    expr_041: Expr = BinOp(expr_040, '*', variables[1602])
    expr_042: Expr = BinOp(variables[1603], '-', variables[1601])
    expr_043: Expr = BinOp(expr_042, '-', variables[1611])
    expr_044: Expr = Func(expr_043, 'sin')
    expr_045: Expr = BinOp(expr_041, '*', expr_044)
    expr_046: Expr = BinOp(expr_036, '-', expr_045)
    expr_047: Expr = BinOp(variables[1612], '*', variables[1610])
    expr_048: Expr = BinOp(expr_047, '*', variables[1609])
    expr_049: Expr = BinOp(variables[1615], '/', expr_048)
    expr_050: Expr = BinOp(expr_049, '*', variables[1604])
    expr_051: Expr = BinOp(expr_050, '*', variables[1602])
    expr_052: Expr = BinOp(expr_042, '-', variables[1611])
    expr_053: Expr = BinOp(expr_052, '-', constants[1696])
    expr_054: Expr = Func(expr_053, 'cos')
    expr_055: Expr = BinOp(expr_051, '*', expr_054)
    expr_056: Expr = BinOp(expr_046, '+', expr_055)
    expr_057: Expr = BinOp(variables[1608], '*', expr_056)
    expr_058: Expr = BinOp(variables[1599], '-', expr_057)
    expr_059: Expr = BinOp(variables[1602], '**', constants[1689])
    expr_060: Expr = BinOp(variables[1614], '/', constants[1687])
    expr_061: Expr = BinOp(expr_060, '+', variables[1616])
    expr_062: Expr = BinOp(expr_059, '*', expr_061)
    expr_063: Expr = BinOp(variables[1609], '**', constants[1683])
    expr_064: Expr = BinOp(expr_062, '/', expr_063)
    expr_065: Expr = BinOp(variables[1612], '*', variables[1610])
    expr_066: Expr = BinOp(expr_065, '*', variables[1609])
    expr_067: Expr = BinOp(variables[1616], '/', expr_066)
    expr_068: Expr = BinOp(expr_067, '*', variables[1602])
    expr_069: Expr = BinOp(expr_068, '*', variables[1604])
    expr_070: Expr = BinOp(variables[1603], '-', variables[1601])
    expr_071: Expr = BinOp(expr_070, '-', variables[1611])
    expr_072: Expr = Func(expr_071, 'cos')
    expr_073: Expr = BinOp(expr_069, '*', expr_072)
    expr_074: Expr = BinOp(expr_064, '-', expr_073)
    expr_075: Expr = BinOp(variables[1612], '*', variables[1610])
    expr_076: Expr = BinOp(expr_075, '*', variables[1609])
    expr_077: Expr = BinOp(variables[1615], '/', expr_076)
    expr_078: Expr = BinOp(expr_077, '*', variables[1602])
    expr_079: Expr = BinOp(expr_078, '*', variables[1604])
    expr_080: Expr = BinOp(expr_070, '-', variables[1611])
    expr_081: Expr = BinOp(expr_080, '-', constants[1664])
    expr_082: Expr = Func(expr_081, 'sin')
    expr_083: Expr = BinOp(expr_079, '*', expr_082)
    expr_084: Expr = BinOp(expr_074, '+', expr_083)
    expr_085: Expr = BinOp(variables[1608], '*', expr_084)
    expr_086: Expr = BinOp(variables[1598], '-', expr_085)
    expr_087: Expr = BinOp(variables[1602], '**', constants[1657])
    expr_088: Expr = UnOp('-', expr_087)
    expr_089: Expr = BinOp(variables[1613], '/', constants[1654])
    expr_090: Expr = BinOp(expr_089, '+', variables[1615])
    expr_091: Expr = BinOp(expr_088, '*', expr_090)
    expr_092: Expr = BinOp(variables[1609], '**', constants[1650])
    expr_093: Expr = BinOp(expr_091, '/', expr_092)
    expr_094: Expr = BinOp(variables[1612], '*', variables[1610])
    expr_095: Expr = BinOp(expr_094, '*', variables[1609])
    expr_096: Expr = BinOp(variables[1616], '/', expr_095)
    expr_097: Expr = BinOp(expr_096, '*', variables[1602])
    expr_098: Expr = BinOp(expr_097, '*', variables[1604])
    expr_099: Expr = BinOp(variables[1603], '-', variables[1601])
    expr_100: Expr = BinOp(expr_099, '-', variables[1611])
    expr_101: Expr = Func(expr_100, 'sin')
    expr_102: Expr = BinOp(expr_098, '*', expr_101)
    expr_103: Expr = BinOp(expr_093, '+', expr_102)
    expr_104: Expr = BinOp(variables[1612], '*', variables[1610])
    expr_105: Expr = BinOp(expr_104, '*', variables[1609])
    expr_106: Expr = BinOp(variables[1615], '/', expr_105)
    expr_107: Expr = BinOp(expr_106, '*', variables[1602])
    expr_108: Expr = BinOp(expr_107, '*', variables[1604])
    expr_109: Expr = BinOp(expr_099, '-', variables[1611])
    expr_110: Expr = BinOp(expr_109, '-', constants[1631])
    expr_111: Expr = Func(expr_110, 'cos')
    expr_112: Expr = BinOp(expr_108, '*', expr_111)
    expr_113: Expr = BinOp(expr_103, '+', expr_112)
    expr_114: Expr = BinOp(variables[1608], '*', expr_113)
    expr_115: Expr = BinOp(variables[1597], '-', expr_114)
    block: Block = Block(name='', uid=1605,
        algebraic_vars=list((variables[1600], variables[1599], variables[1598], variables[1597])),
        in_vars=list((variables[1604], variables[1603], variables[1602], variables[1601])),
        out_vars=list((variables[1600], variables[1599], variables[1598], variables[1597])),
        algebraic_eqs=list((expr_028, expr_058, expr_086, expr_115)),
        parameters=dict(((variables[1616], constants[1624]), (variables[1615], constants[1623]), (variables[1614], constants[1622]), (variables[1613], constants[1621]), (variables[1612], constants[1620]), (variables[1611], constants[1619]), (variables[1610], constants[1618]), (variables[1609], constants[1617]))),
        event_dict=dict(((variables[1608], constants[1607]),)),
        external_mapping=dict(((enums.VarPowerFlowReferenceType.Pf, variables[1600]), (enums.VarPowerFlowReferenceType.Pt, variables[1598]), (enums.VarPowerFlowReferenceType.Qf, variables[1599]), (enums.VarPowerFlowReferenceType.Qt, variables[1597]), (enums.VarPowerFlowReferenceType.Vaf, variables[1603]), (enums.VarPowerFlowReferenceType.Vmf, variables[1604]), (enums.VarPowerFlowReferenceType.Vmt, variables[1602]), (enums.VarPowerFlowReferenceType.Vat, variables[1601]))),
        api_obj_mapping=dict(((enums.ParamPowerFlowReferenceType.g, variables[1616]), (enums.ParamPowerFlowReferenceType.b, variables[1615]), (enums.ParamPowerFlowReferenceType.gFe, variables[1614]), (enums.ParamPowerFlowReferenceType.bsh, variables[1613]), (enums.ParamPowerFlowReferenceType.tap_module, variables[1612]), (enums.ParamPowerFlowReferenceType.tap_phase, variables[1611]), (enums.ParamPowerFlowReferenceType.vtap_f, variables[1610]), (enums.ParamPowerFlowReferenceType.vtap_t, variables[1609]))))
    return block


def _build_block_rms_trafo_template_317(factory: VarFactory, blocks: dict[int, Block]) -> Block:
    """Construct rms_trafo_template.

    :param factory: Circuit-wide symbolic namespace.
    :param blocks: Already constructed children indexed by stable identity.
    :return: Complete block with its original equations and initialization.
    """
    variables: dict[int, Var] = factory.get_vars_dict()
    constants: dict[int, Const] = factory.get_const_dict()
    derivatives: dict[int, Var] = factory.get_diff_var_dict()
    # Reuse expression objects so shared formulas retain their graph structure.
    block: Block = Block(name='rms_trafo_template', uid=1606,
        in_vars=list((variables[1604], variables[1603], variables[1602], variables[1601])),
        out_vars=list((variables[1600], variables[1599], variables[1598], variables[1597])),
        external_mapping=dict(((enums.VarPowerFlowReferenceType.Pf, variables[1600]), (enums.VarPowerFlowReferenceType.Pt, variables[1598]), (enums.VarPowerFlowReferenceType.Qf, variables[1599]), (enums.VarPowerFlowReferenceType.Qt, variables[1597]), (enums.VarPowerFlowReferenceType.Vaf, variables[1603]), (enums.VarPowerFlowReferenceType.Vmf, variables[1604]), (enums.VarPowerFlowReferenceType.Vmt, variables[1602]), (enums.VarPowerFlowReferenceType.Vat, variables[1601]))),
        children=list((blocks[1605],)))
    return block


def _build_block__318(factory: VarFactory, blocks: dict[int, Block]) -> Block:
    """Construct .

    :param factory: Circuit-wide symbolic namespace.
    :param blocks: Already constructed children indexed by stable identity.
    :return: Complete block with its original equations and initialization.
    """
    variables: dict[int, Var] = factory.get_vars_dict()
    constants: dict[int, Const] = factory.get_const_dict()
    derivatives: dict[int, Var] = factory.get_diff_var_dict()
    # Reuse expression objects so shared formulas retain their graph structure.
    block: Block = Block(name='', uid=1596)
    return block


def _build_block__319(factory: VarFactory, blocks: dict[int, Block]) -> Block:
    """Construct .

    :param factory: Circuit-wide symbolic namespace.
    :param blocks: Already constructed children indexed by stable identity.
    :return: Complete block with its original equations and initialization.
    """
    variables: dict[int, Var] = factory.get_vars_dict()
    constants: dict[int, Const] = factory.get_const_dict()
    derivatives: dict[int, Var] = factory.get_diff_var_dict()
    # Reuse expression objects so shared formulas retain their graph structure.
    expr_000: Expr = BinOp(variables[1443], '**', constants[1595])
    expr_001: Expr = BinOp(variables[1453], '/', constants[1593])
    expr_002: Expr = BinOp(expr_001, '+', variables[1455])
    expr_003: Expr = BinOp(expr_000, '*', expr_002)
    expr_004: Expr = BinOp(variables[1451], '*', variables[1449])
    expr_005: Expr = BinOp(expr_004, '**', constants[1588])
    expr_006: Expr = BinOp(expr_003, '/', expr_005)
    expr_007: Expr = BinOp(variables[1451], '*', variables[1449])
    expr_008: Expr = BinOp(expr_007, '*', variables[1448])
    expr_009: Expr = BinOp(variables[1455], '/', expr_008)
    expr_010: Expr = BinOp(expr_009, '*', variables[1443])
    expr_011: Expr = BinOp(expr_010, '*', variables[1441])
    expr_012: Expr = BinOp(variables[1442], '-', variables[1440])
    expr_013: Expr = BinOp(expr_012, '-', variables[1450])
    expr_014: Expr = Func(expr_013, 'cos')
    expr_015: Expr = BinOp(expr_011, '*', expr_014)
    expr_016: Expr = BinOp(expr_006, '-', expr_015)
    expr_017: Expr = BinOp(variables[1451], '*', variables[1449])
    expr_018: Expr = BinOp(expr_017, '*', variables[1448])
    expr_019: Expr = BinOp(variables[1454], '/', expr_018)
    expr_020: Expr = BinOp(expr_019, '*', variables[1443])
    expr_021: Expr = BinOp(expr_020, '*', variables[1441])
    expr_022: Expr = BinOp(expr_012, '-', variables[1450])
    expr_023: Expr = BinOp(expr_022, '-', constants[1569])
    expr_024: Expr = Func(expr_023, 'sin')
    expr_025: Expr = BinOp(expr_021, '*', expr_024)
    expr_026: Expr = BinOp(expr_016, '-', expr_025)
    expr_027: Expr = BinOp(variables[1447], '*', expr_026)
    expr_028: Expr = BinOp(variables[1439], '-', expr_027)
    expr_029: Expr = BinOp(variables[1443], '**', constants[1562])
    expr_030: Expr = UnOp('-', expr_029)
    expr_031: Expr = BinOp(variables[1452], '/', constants[1559])
    expr_032: Expr = BinOp(expr_031, '+', variables[1454])
    expr_033: Expr = BinOp(expr_030, '*', expr_032)
    expr_034: Expr = BinOp(variables[1451], '*', variables[1449])
    expr_035: Expr = BinOp(expr_034, '**', constants[1554])
    expr_036: Expr = BinOp(expr_033, '/', expr_035)
    expr_037: Expr = BinOp(variables[1451], '*', variables[1449])
    expr_038: Expr = BinOp(expr_037, '*', variables[1448])
    expr_039: Expr = BinOp(variables[1455], '/', expr_038)
    expr_040: Expr = BinOp(expr_039, '*', variables[1443])
    expr_041: Expr = BinOp(expr_040, '*', variables[1441])
    expr_042: Expr = BinOp(variables[1442], '-', variables[1440])
    expr_043: Expr = BinOp(expr_042, '-', variables[1450])
    expr_044: Expr = Func(expr_043, 'sin')
    expr_045: Expr = BinOp(expr_041, '*', expr_044)
    expr_046: Expr = BinOp(expr_036, '-', expr_045)
    expr_047: Expr = BinOp(variables[1451], '*', variables[1449])
    expr_048: Expr = BinOp(expr_047, '*', variables[1448])
    expr_049: Expr = BinOp(variables[1454], '/', expr_048)
    expr_050: Expr = BinOp(expr_049, '*', variables[1443])
    expr_051: Expr = BinOp(expr_050, '*', variables[1441])
    expr_052: Expr = BinOp(expr_042, '-', variables[1450])
    expr_053: Expr = BinOp(expr_052, '-', constants[1535])
    expr_054: Expr = Func(expr_053, 'cos')
    expr_055: Expr = BinOp(expr_051, '*', expr_054)
    expr_056: Expr = BinOp(expr_046, '+', expr_055)
    expr_057: Expr = BinOp(variables[1447], '*', expr_056)
    expr_058: Expr = BinOp(variables[1438], '-', expr_057)
    expr_059: Expr = BinOp(variables[1441], '**', constants[1528])
    expr_060: Expr = BinOp(variables[1453], '/', constants[1526])
    expr_061: Expr = BinOp(expr_060, '+', variables[1455])
    expr_062: Expr = BinOp(expr_059, '*', expr_061)
    expr_063: Expr = BinOp(variables[1448], '**', constants[1522])
    expr_064: Expr = BinOp(expr_062, '/', expr_063)
    expr_065: Expr = BinOp(variables[1451], '*', variables[1449])
    expr_066: Expr = BinOp(expr_065, '*', variables[1448])
    expr_067: Expr = BinOp(variables[1455], '/', expr_066)
    expr_068: Expr = BinOp(expr_067, '*', variables[1441])
    expr_069: Expr = BinOp(expr_068, '*', variables[1443])
    expr_070: Expr = BinOp(variables[1442], '-', variables[1440])
    expr_071: Expr = BinOp(expr_070, '-', variables[1450])
    expr_072: Expr = Func(expr_071, 'cos')
    expr_073: Expr = BinOp(expr_069, '*', expr_072)
    expr_074: Expr = BinOp(expr_064, '-', expr_073)
    expr_075: Expr = BinOp(variables[1451], '*', variables[1449])
    expr_076: Expr = BinOp(expr_075, '*', variables[1448])
    expr_077: Expr = BinOp(variables[1454], '/', expr_076)
    expr_078: Expr = BinOp(expr_077, '*', variables[1441])
    expr_079: Expr = BinOp(expr_078, '*', variables[1443])
    expr_080: Expr = BinOp(expr_070, '-', variables[1450])
    expr_081: Expr = BinOp(expr_080, '-', constants[1503])
    expr_082: Expr = Func(expr_081, 'sin')
    expr_083: Expr = BinOp(expr_079, '*', expr_082)
    expr_084: Expr = BinOp(expr_074, '+', expr_083)
    expr_085: Expr = BinOp(variables[1447], '*', expr_084)
    expr_086: Expr = BinOp(variables[1437], '-', expr_085)
    expr_087: Expr = BinOp(variables[1441], '**', constants[1496])
    expr_088: Expr = UnOp('-', expr_087)
    expr_089: Expr = BinOp(variables[1452], '/', constants[1493])
    expr_090: Expr = BinOp(expr_089, '+', variables[1454])
    expr_091: Expr = BinOp(expr_088, '*', expr_090)
    expr_092: Expr = BinOp(variables[1448], '**', constants[1489])
    expr_093: Expr = BinOp(expr_091, '/', expr_092)
    expr_094: Expr = BinOp(variables[1451], '*', variables[1449])
    expr_095: Expr = BinOp(expr_094, '*', variables[1448])
    expr_096: Expr = BinOp(variables[1455], '/', expr_095)
    expr_097: Expr = BinOp(expr_096, '*', variables[1441])
    expr_098: Expr = BinOp(expr_097, '*', variables[1443])
    expr_099: Expr = BinOp(variables[1442], '-', variables[1440])
    expr_100: Expr = BinOp(expr_099, '-', variables[1450])
    expr_101: Expr = Func(expr_100, 'sin')
    expr_102: Expr = BinOp(expr_098, '*', expr_101)
    expr_103: Expr = BinOp(expr_093, '+', expr_102)
    expr_104: Expr = BinOp(variables[1451], '*', variables[1449])
    expr_105: Expr = BinOp(expr_104, '*', variables[1448])
    expr_106: Expr = BinOp(variables[1454], '/', expr_105)
    expr_107: Expr = BinOp(expr_106, '*', variables[1441])
    expr_108: Expr = BinOp(expr_107, '*', variables[1443])
    expr_109: Expr = BinOp(expr_099, '-', variables[1450])
    expr_110: Expr = BinOp(expr_109, '-', constants[1470])
    expr_111: Expr = Func(expr_110, 'cos')
    expr_112: Expr = BinOp(expr_108, '*', expr_111)
    expr_113: Expr = BinOp(expr_103, '+', expr_112)
    expr_114: Expr = BinOp(variables[1447], '*', expr_113)
    expr_115: Expr = BinOp(variables[1436], '-', expr_114)
    block: Block = Block(name='', uid=1444,
        algebraic_vars=list((variables[1439], variables[1438], variables[1437], variables[1436])),
        in_vars=list((variables[1443], variables[1442], variables[1441], variables[1440])),
        out_vars=list((variables[1439], variables[1438], variables[1437], variables[1436])),
        algebraic_eqs=list((expr_028, expr_058, expr_086, expr_115)),
        parameters=dict(((variables[1455], constants[1463]), (variables[1454], constants[1462]), (variables[1453], constants[1461]), (variables[1452], constants[1460]), (variables[1451], constants[1459]), (variables[1450], constants[1458]), (variables[1449], constants[1457]), (variables[1448], constants[1456]))),
        event_dict=dict(((variables[1447], constants[1446]),)),
        external_mapping=dict(((enums.VarPowerFlowReferenceType.Pf, variables[1439]), (enums.VarPowerFlowReferenceType.Pt, variables[1437]), (enums.VarPowerFlowReferenceType.Qf, variables[1438]), (enums.VarPowerFlowReferenceType.Qt, variables[1436]), (enums.VarPowerFlowReferenceType.Vaf, variables[1442]), (enums.VarPowerFlowReferenceType.Vmf, variables[1443]), (enums.VarPowerFlowReferenceType.Vmt, variables[1441]), (enums.VarPowerFlowReferenceType.Vat, variables[1440]))),
        api_obj_mapping=dict(((enums.ParamPowerFlowReferenceType.g, variables[1455]), (enums.ParamPowerFlowReferenceType.b, variables[1454]), (enums.ParamPowerFlowReferenceType.gFe, variables[1453]), (enums.ParamPowerFlowReferenceType.bsh, variables[1452]), (enums.ParamPowerFlowReferenceType.tap_module, variables[1451]), (enums.ParamPowerFlowReferenceType.tap_phase, variables[1450]), (enums.ParamPowerFlowReferenceType.vtap_f, variables[1449]), (enums.ParamPowerFlowReferenceType.vtap_t, variables[1448]))))
    return block


def _build_block_rms_trafo_template_320(factory: VarFactory, blocks: dict[int, Block]) -> Block:
    """Construct rms_trafo_template.

    :param factory: Circuit-wide symbolic namespace.
    :param blocks: Already constructed children indexed by stable identity.
    :return: Complete block with its original equations and initialization.
    """
    variables: dict[int, Var] = factory.get_vars_dict()
    constants: dict[int, Const] = factory.get_const_dict()
    derivatives: dict[int, Var] = factory.get_diff_var_dict()
    # Reuse expression objects so shared formulas retain their graph structure.
    block: Block = Block(name='rms_trafo_template', uid=1445,
        in_vars=list((variables[1443], variables[1442], variables[1441], variables[1440])),
        out_vars=list((variables[1439], variables[1438], variables[1437], variables[1436])),
        external_mapping=dict(((enums.VarPowerFlowReferenceType.Pf, variables[1439]), (enums.VarPowerFlowReferenceType.Pt, variables[1437]), (enums.VarPowerFlowReferenceType.Qf, variables[1438]), (enums.VarPowerFlowReferenceType.Qt, variables[1436]), (enums.VarPowerFlowReferenceType.Vaf, variables[1442]), (enums.VarPowerFlowReferenceType.Vmf, variables[1443]), (enums.VarPowerFlowReferenceType.Vmt, variables[1441]), (enums.VarPowerFlowReferenceType.Vat, variables[1440]))),
        children=list((blocks[1444],)))
    return block


def _build_block__321(factory: VarFactory, blocks: dict[int, Block]) -> Block:
    """Construct .

    :param factory: Circuit-wide symbolic namespace.
    :param blocks: Already constructed children indexed by stable identity.
    :return: Complete block with its original equations and initialization.
    """
    variables: dict[int, Var] = factory.get_vars_dict()
    constants: dict[int, Const] = factory.get_const_dict()
    derivatives: dict[int, Var] = factory.get_diff_var_dict()
    # Reuse expression objects so shared formulas retain their graph structure.
    block: Block = Block(name='', uid=1435)
    return block


def _build_block__322(factory: VarFactory, blocks: dict[int, Block]) -> Block:
    """Construct .

    :param factory: Circuit-wide symbolic namespace.
    :param blocks: Already constructed children indexed by stable identity.
    :return: Complete block with its original equations and initialization.
    """
    variables: dict[int, Var] = factory.get_vars_dict()
    constants: dict[int, Const] = factory.get_const_dict()
    derivatives: dict[int, Var] = factory.get_diff_var_dict()
    # Reuse expression objects so shared formulas retain their graph structure.
    expr_000: Expr = BinOp(variables[1282], '**', constants[1434])
    expr_001: Expr = BinOp(variables[1292], '/', constants[1432])
    expr_002: Expr = BinOp(expr_001, '+', variables[1294])
    expr_003: Expr = BinOp(expr_000, '*', expr_002)
    expr_004: Expr = BinOp(variables[1290], '*', variables[1288])
    expr_005: Expr = BinOp(expr_004, '**', constants[1427])
    expr_006: Expr = BinOp(expr_003, '/', expr_005)
    expr_007: Expr = BinOp(variables[1290], '*', variables[1288])
    expr_008: Expr = BinOp(expr_007, '*', variables[1287])
    expr_009: Expr = BinOp(variables[1294], '/', expr_008)
    expr_010: Expr = BinOp(expr_009, '*', variables[1282])
    expr_011: Expr = BinOp(expr_010, '*', variables[1280])
    expr_012: Expr = BinOp(variables[1281], '-', variables[1279])
    expr_013: Expr = BinOp(expr_012, '-', variables[1289])
    expr_014: Expr = Func(expr_013, 'cos')
    expr_015: Expr = BinOp(expr_011, '*', expr_014)
    expr_016: Expr = BinOp(expr_006, '-', expr_015)
    expr_017: Expr = BinOp(variables[1290], '*', variables[1288])
    expr_018: Expr = BinOp(expr_017, '*', variables[1287])
    expr_019: Expr = BinOp(variables[1293], '/', expr_018)
    expr_020: Expr = BinOp(expr_019, '*', variables[1282])
    expr_021: Expr = BinOp(expr_020, '*', variables[1280])
    expr_022: Expr = BinOp(expr_012, '-', variables[1289])
    expr_023: Expr = BinOp(expr_022, '-', constants[1408])
    expr_024: Expr = Func(expr_023, 'sin')
    expr_025: Expr = BinOp(expr_021, '*', expr_024)
    expr_026: Expr = BinOp(expr_016, '-', expr_025)
    expr_027: Expr = BinOp(variables[1286], '*', expr_026)
    expr_028: Expr = BinOp(variables[1278], '-', expr_027)
    expr_029: Expr = BinOp(variables[1282], '**', constants[1401])
    expr_030: Expr = UnOp('-', expr_029)
    expr_031: Expr = BinOp(variables[1291], '/', constants[1398])
    expr_032: Expr = BinOp(expr_031, '+', variables[1293])
    expr_033: Expr = BinOp(expr_030, '*', expr_032)
    expr_034: Expr = BinOp(variables[1290], '*', variables[1288])
    expr_035: Expr = BinOp(expr_034, '**', constants[1393])
    expr_036: Expr = BinOp(expr_033, '/', expr_035)
    expr_037: Expr = BinOp(variables[1290], '*', variables[1288])
    expr_038: Expr = BinOp(expr_037, '*', variables[1287])
    expr_039: Expr = BinOp(variables[1294], '/', expr_038)
    expr_040: Expr = BinOp(expr_039, '*', variables[1282])
    expr_041: Expr = BinOp(expr_040, '*', variables[1280])
    expr_042: Expr = BinOp(variables[1281], '-', variables[1279])
    expr_043: Expr = BinOp(expr_042, '-', variables[1289])
    expr_044: Expr = Func(expr_043, 'sin')
    expr_045: Expr = BinOp(expr_041, '*', expr_044)
    expr_046: Expr = BinOp(expr_036, '-', expr_045)
    expr_047: Expr = BinOp(variables[1290], '*', variables[1288])
    expr_048: Expr = BinOp(expr_047, '*', variables[1287])
    expr_049: Expr = BinOp(variables[1293], '/', expr_048)
    expr_050: Expr = BinOp(expr_049, '*', variables[1282])
    expr_051: Expr = BinOp(expr_050, '*', variables[1280])
    expr_052: Expr = BinOp(expr_042, '-', variables[1289])
    expr_053: Expr = BinOp(expr_052, '-', constants[1374])
    expr_054: Expr = Func(expr_053, 'cos')
    expr_055: Expr = BinOp(expr_051, '*', expr_054)
    expr_056: Expr = BinOp(expr_046, '+', expr_055)
    expr_057: Expr = BinOp(variables[1286], '*', expr_056)
    expr_058: Expr = BinOp(variables[1277], '-', expr_057)
    expr_059: Expr = BinOp(variables[1280], '**', constants[1367])
    expr_060: Expr = BinOp(variables[1292], '/', constants[1365])
    expr_061: Expr = BinOp(expr_060, '+', variables[1294])
    expr_062: Expr = BinOp(expr_059, '*', expr_061)
    expr_063: Expr = BinOp(variables[1287], '**', constants[1361])
    expr_064: Expr = BinOp(expr_062, '/', expr_063)
    expr_065: Expr = BinOp(variables[1290], '*', variables[1288])
    expr_066: Expr = BinOp(expr_065, '*', variables[1287])
    expr_067: Expr = BinOp(variables[1294], '/', expr_066)
    expr_068: Expr = BinOp(expr_067, '*', variables[1280])
    expr_069: Expr = BinOp(expr_068, '*', variables[1282])
    expr_070: Expr = BinOp(variables[1281], '-', variables[1279])
    expr_071: Expr = BinOp(expr_070, '-', variables[1289])
    expr_072: Expr = Func(expr_071, 'cos')
    expr_073: Expr = BinOp(expr_069, '*', expr_072)
    expr_074: Expr = BinOp(expr_064, '-', expr_073)
    expr_075: Expr = BinOp(variables[1290], '*', variables[1288])
    expr_076: Expr = BinOp(expr_075, '*', variables[1287])
    expr_077: Expr = BinOp(variables[1293], '/', expr_076)
    expr_078: Expr = BinOp(expr_077, '*', variables[1280])
    expr_079: Expr = BinOp(expr_078, '*', variables[1282])
    expr_080: Expr = BinOp(expr_070, '-', variables[1289])
    expr_081: Expr = BinOp(expr_080, '-', constants[1342])
    expr_082: Expr = Func(expr_081, 'sin')
    expr_083: Expr = BinOp(expr_079, '*', expr_082)
    expr_084: Expr = BinOp(expr_074, '+', expr_083)
    expr_085: Expr = BinOp(variables[1286], '*', expr_084)
    expr_086: Expr = BinOp(variables[1276], '-', expr_085)
    expr_087: Expr = BinOp(variables[1280], '**', constants[1335])
    expr_088: Expr = UnOp('-', expr_087)
    expr_089: Expr = BinOp(variables[1291], '/', constants[1332])
    expr_090: Expr = BinOp(expr_089, '+', variables[1293])
    expr_091: Expr = BinOp(expr_088, '*', expr_090)
    expr_092: Expr = BinOp(variables[1287], '**', constants[1328])
    expr_093: Expr = BinOp(expr_091, '/', expr_092)
    expr_094: Expr = BinOp(variables[1290], '*', variables[1288])
    expr_095: Expr = BinOp(expr_094, '*', variables[1287])
    expr_096: Expr = BinOp(variables[1294], '/', expr_095)
    expr_097: Expr = BinOp(expr_096, '*', variables[1280])
    expr_098: Expr = BinOp(expr_097, '*', variables[1282])
    expr_099: Expr = BinOp(variables[1281], '-', variables[1279])
    expr_100: Expr = BinOp(expr_099, '-', variables[1289])
    expr_101: Expr = Func(expr_100, 'sin')
    expr_102: Expr = BinOp(expr_098, '*', expr_101)
    expr_103: Expr = BinOp(expr_093, '+', expr_102)
    expr_104: Expr = BinOp(variables[1290], '*', variables[1288])
    expr_105: Expr = BinOp(expr_104, '*', variables[1287])
    expr_106: Expr = BinOp(variables[1293], '/', expr_105)
    expr_107: Expr = BinOp(expr_106, '*', variables[1280])
    expr_108: Expr = BinOp(expr_107, '*', variables[1282])
    expr_109: Expr = BinOp(expr_099, '-', variables[1289])
    expr_110: Expr = BinOp(expr_109, '-', constants[1309])
    expr_111: Expr = Func(expr_110, 'cos')
    expr_112: Expr = BinOp(expr_108, '*', expr_111)
    expr_113: Expr = BinOp(expr_103, '+', expr_112)
    expr_114: Expr = BinOp(variables[1286], '*', expr_113)
    expr_115: Expr = BinOp(variables[1275], '-', expr_114)
    block: Block = Block(name='', uid=1283,
        algebraic_vars=list((variables[1278], variables[1277], variables[1276], variables[1275])),
        in_vars=list((variables[1282], variables[1281], variables[1280], variables[1279])),
        out_vars=list((variables[1278], variables[1277], variables[1276], variables[1275])),
        algebraic_eqs=list((expr_028, expr_058, expr_086, expr_115)),
        parameters=dict(((variables[1294], constants[1302]), (variables[1293], constants[1301]), (variables[1292], constants[1300]), (variables[1291], constants[1299]), (variables[1290], constants[1298]), (variables[1289], constants[1297]), (variables[1288], constants[1296]), (variables[1287], constants[1295]))),
        event_dict=dict(((variables[1286], constants[1285]),)),
        external_mapping=dict(((enums.VarPowerFlowReferenceType.Pf, variables[1278]), (enums.VarPowerFlowReferenceType.Pt, variables[1276]), (enums.VarPowerFlowReferenceType.Qf, variables[1277]), (enums.VarPowerFlowReferenceType.Qt, variables[1275]), (enums.VarPowerFlowReferenceType.Vaf, variables[1281]), (enums.VarPowerFlowReferenceType.Vmf, variables[1282]), (enums.VarPowerFlowReferenceType.Vmt, variables[1280]), (enums.VarPowerFlowReferenceType.Vat, variables[1279]))),
        api_obj_mapping=dict(((enums.ParamPowerFlowReferenceType.g, variables[1294]), (enums.ParamPowerFlowReferenceType.b, variables[1293]), (enums.ParamPowerFlowReferenceType.gFe, variables[1292]), (enums.ParamPowerFlowReferenceType.bsh, variables[1291]), (enums.ParamPowerFlowReferenceType.tap_module, variables[1290]), (enums.ParamPowerFlowReferenceType.tap_phase, variables[1289]), (enums.ParamPowerFlowReferenceType.vtap_f, variables[1288]), (enums.ParamPowerFlowReferenceType.vtap_t, variables[1287]))))
    return block


def _build_block_rms_trafo_template_323(factory: VarFactory, blocks: dict[int, Block]) -> Block:
    """Construct rms_trafo_template.

    :param factory: Circuit-wide symbolic namespace.
    :param blocks: Already constructed children indexed by stable identity.
    :return: Complete block with its original equations and initialization.
    """
    variables: dict[int, Var] = factory.get_vars_dict()
    constants: dict[int, Const] = factory.get_const_dict()
    derivatives: dict[int, Var] = factory.get_diff_var_dict()
    # Reuse expression objects so shared formulas retain their graph structure.
    block: Block = Block(name='rms_trafo_template', uid=1284,
        in_vars=list((variables[1282], variables[1281], variables[1280], variables[1279])),
        out_vars=list((variables[1278], variables[1277], variables[1276], variables[1275])),
        external_mapping=dict(((enums.VarPowerFlowReferenceType.Pf, variables[1278]), (enums.VarPowerFlowReferenceType.Pt, variables[1276]), (enums.VarPowerFlowReferenceType.Qf, variables[1277]), (enums.VarPowerFlowReferenceType.Qt, variables[1275]), (enums.VarPowerFlowReferenceType.Vaf, variables[1281]), (enums.VarPowerFlowReferenceType.Vmf, variables[1282]), (enums.VarPowerFlowReferenceType.Vmt, variables[1280]), (enums.VarPowerFlowReferenceType.Vat, variables[1279]))),
        children=list((blocks[1283],)))
    return block


def _build_block__324(factory: VarFactory, blocks: dict[int, Block]) -> Block:
    """Construct .

    :param factory: Circuit-wide symbolic namespace.
    :param blocks: Already constructed children indexed by stable identity.
    :return: Complete block with its original equations and initialization.
    """
    variables: dict[int, Var] = factory.get_vars_dict()
    constants: dict[int, Const] = factory.get_const_dict()
    derivatives: dict[int, Var] = factory.get_diff_var_dict()
    # Reuse expression objects so shared formulas retain their graph structure.
    block: Block = Block(name='', uid=1274)
    return block


def _build_block_dgs_passive_branch_rms_shell_325(factory: VarFactory, blocks: dict[int, Block]) -> Block:
    """Construct DGS passive branch RMS shell.

    :param factory: Circuit-wide symbolic namespace.
    :param blocks: Already constructed children indexed by stable identity.
    :return: Complete block with its original equations and initialization.
    """
    variables: dict[int, Var] = factory.get_vars_dict()
    constants: dict[int, Const] = factory.get_const_dict()
    derivatives: dict[int, Var] = factory.get_diff_var_dict()
    # Reuse expression objects so shared formulas retain their graph structure.
    expr_000: Expr = BinOp(variables[1159], '/', variables[1165])
    expr_001: Expr = BinOp(expr_000, '**', constants[1272])
    expr_002: Expr = BinOp(variables[1166], '/', constants[1270])
    expr_003: Expr = BinOp(variables[1169], '+', expr_002)
    expr_004: Expr = BinOp(expr_001, '*', expr_003)
    expr_005: Expr = BinOp(variables[1169], '*', expr_000)
    expr_006: Expr = BinOp(variables[1157], '/', variables[1164])
    expr_007: Expr = BinOp(expr_005, '*', expr_006)
    expr_008: Expr = BinOp(variables[1158], '-', variables[1156])
    expr_009: Expr = Func(expr_008, 'cos')
    expr_010: Expr = BinOp(expr_007, '*', expr_009)
    expr_011: Expr = BinOp(expr_004, '-', expr_010)
    expr_012: Expr = BinOp(variables[1168], '*', expr_000)
    expr_013: Expr = BinOp(expr_012, '*', expr_006)
    expr_014: Expr = BinOp(variables[1158], '-', variables[1156])
    expr_015: Expr = BinOp(expr_014, '+', constants[1256])
    expr_016: Expr = Func(expr_015, 'cos')
    expr_017: Expr = BinOp(expr_013, '*', expr_016)
    expr_018: Expr = BinOp(expr_011, '+', expr_017)
    expr_019: Expr = BinOp(variables[1163], '*', expr_018)
    expr_020: Expr = BinOp(variables[1155], '-', expr_019)
    expr_021: Expr = BinOp(variables[1157], '/', variables[1164])
    expr_022: Expr = BinOp(expr_021, '**', constants[1248])
    expr_023: Expr = BinOp(variables[1166], '/', constants[1246])
    expr_024: Expr = BinOp(variables[1169], '+', expr_023)
    expr_025: Expr = BinOp(expr_022, '*', expr_024)
    expr_026: Expr = BinOp(variables[1169], '*', expr_021)
    expr_027: Expr = BinOp(variables[1159], '/', variables[1165])
    expr_028: Expr = BinOp(expr_026, '*', expr_027)
    expr_029: Expr = BinOp(variables[1156], '-', variables[1158])
    expr_030: Expr = Func(expr_029, 'cos')
    expr_031: Expr = BinOp(expr_028, '*', expr_030)
    expr_032: Expr = BinOp(expr_025, '-', expr_031)
    expr_033: Expr = BinOp(variables[1168], '*', expr_021)
    expr_034: Expr = BinOp(expr_033, '*', expr_027)
    expr_035: Expr = BinOp(variables[1156], '-', variables[1158])
    expr_036: Expr = BinOp(expr_035, '+', constants[1232])
    expr_037: Expr = Func(expr_036, 'cos')
    expr_038: Expr = BinOp(expr_034, '*', expr_037)
    expr_039: Expr = BinOp(expr_032, '+', expr_038)
    expr_040: Expr = BinOp(variables[1163], '*', expr_039)
    expr_041: Expr = BinOp(variables[1154], '-', expr_040)
    expr_042: Expr = BinOp(variables[1159], '/', variables[1165])
    expr_043: Expr = BinOp(expr_042, '**', constants[1224])
    expr_044: Expr = UnOp('-', variables[1167])
    expr_045: Expr = BinOp(expr_044, '/', constants[1221])
    expr_046: Expr = BinOp(expr_045, '-', variables[1168])
    expr_047: Expr = BinOp(expr_043, '*', expr_046)
    expr_048: Expr = BinOp(variables[1169], '*', expr_042)
    expr_049: Expr = BinOp(variables[1157], '/', variables[1164])
    expr_050: Expr = BinOp(expr_048, '*', expr_049)
    expr_051: Expr = BinOp(variables[1158], '-', variables[1156])
    expr_052: Expr = Func(expr_051, 'sin')
    expr_053: Expr = BinOp(expr_050, '*', expr_052)
    expr_054: Expr = BinOp(expr_047, '-', expr_053)
    expr_055: Expr = BinOp(variables[1168], '*', expr_042)
    expr_056: Expr = BinOp(expr_055, '*', expr_049)
    expr_057: Expr = BinOp(variables[1158], '-', variables[1156])
    expr_058: Expr = BinOp(expr_057, '+', constants[1207])
    expr_059: Expr = Func(expr_058, 'sin')
    expr_060: Expr = BinOp(expr_056, '*', expr_059)
    expr_061: Expr = BinOp(expr_054, '+', expr_060)
    expr_062: Expr = BinOp(variables[1163], '*', expr_061)
    expr_063: Expr = BinOp(variables[1153], '-', expr_062)
    expr_064: Expr = BinOp(variables[1157], '/', variables[1164])
    expr_065: Expr = BinOp(expr_064, '**', constants[1199])
    expr_066: Expr = UnOp('-', variables[1167])
    expr_067: Expr = BinOp(expr_066, '/', constants[1196])
    expr_068: Expr = BinOp(expr_067, '-', variables[1168])
    expr_069: Expr = BinOp(expr_065, '*', expr_068)
    expr_070: Expr = BinOp(variables[1169], '*', expr_064)
    expr_071: Expr = BinOp(variables[1159], '/', variables[1165])
    expr_072: Expr = BinOp(expr_070, '*', expr_071)
    expr_073: Expr = BinOp(variables[1156], '-', variables[1158])
    expr_074: Expr = Func(expr_073, 'sin')
    expr_075: Expr = BinOp(expr_072, '*', expr_074)
    expr_076: Expr = BinOp(expr_069, '-', expr_075)
    expr_077: Expr = BinOp(variables[1168], '*', expr_064)
    expr_078: Expr = BinOp(expr_077, '*', expr_071)
    expr_079: Expr = BinOp(variables[1156], '-', variables[1158])
    expr_080: Expr = BinOp(expr_079, '+', constants[1182])
    expr_081: Expr = Func(expr_080, 'sin')
    expr_082: Expr = BinOp(expr_078, '*', expr_081)
    expr_083: Expr = BinOp(expr_076, '+', expr_082)
    expr_084: Expr = BinOp(variables[1163], '*', expr_083)
    expr_085: Expr = BinOp(variables[1152], '-', expr_084)
    block: Block = Block(name='DGS passive branch RMS shell', uid=1160,
        algebraic_vars=list((variables[1155], variables[1154], variables[1153], variables[1152])),
        in_vars=list((variables[1159], variables[1158], variables[1157], variables[1156])),
        out_vars=list((variables[1155], variables[1154], variables[1153], variables[1152])),
        algebraic_eqs=list((expr_020, expr_041, expr_063, expr_085)),
        parameters=dict(((variables[1169], constants[1175]), (variables[1168], constants[1174]), (variables[1167], constants[1173]), (variables[1166], constants[1172]), (variables[1165], constants[1171]), (variables[1164], constants[1170]))),
        event_dict=dict(((variables[1163], constants[1162]),)),
        api_obj_mapping=dict(((enums.ParamPowerFlowReferenceType.g, variables[1169]), (enums.ParamPowerFlowReferenceType.b, variables[1168]), (enums.ParamPowerFlowReferenceType.bsh, variables[1167]), (enums.ParamPowerFlowReferenceType.shunt_g_pu, variables[1166]), (enums.ParamPowerFlowReferenceType.vtap_f, variables[1165]), (enums.ParamPowerFlowReferenceType.vtap_t, variables[1164]))))
    return block


def _build_block_dgs_passive_branch_rms_shell_326(factory: VarFactory, blocks: dict[int, Block]) -> Block:
    """Construct DGS passive branch RMS shell.

    :param factory: Circuit-wide symbolic namespace.
    :param blocks: Already constructed children indexed by stable identity.
    :return: Complete block with its original equations and initialization.
    """
    variables: dict[int, Var] = factory.get_vars_dict()
    constants: dict[int, Const] = factory.get_const_dict()
    derivatives: dict[int, Var] = factory.get_diff_var_dict()
    # Reuse expression objects so shared formulas retain their graph structure.
    block: Block = Block(name='DGS passive branch RMS shell', uid=1161,
        in_vars=list((variables[1159], variables[1158], variables[1157], variables[1156])),
        out_vars=list((variables[1155], variables[1154], variables[1153], variables[1152])),
        external_mapping=dict(((enums.VarPowerFlowReferenceType.Vaf, variables[1158]), (enums.VarPowerFlowReferenceType.Vat, variables[1156]), (enums.VarPowerFlowReferenceType.Vmf, variables[1159]), (enums.VarPowerFlowReferenceType.Vmt, variables[1157]), (enums.VarPowerFlowReferenceType.Pf, variables[1155]), (enums.VarPowerFlowReferenceType.Pt, variables[1154]), (enums.VarPowerFlowReferenceType.Qf, variables[1153]), (enums.VarPowerFlowReferenceType.Qt, variables[1152]))),
        children=list((blocks[1160],)))
    return block


def _build_block__327(factory: VarFactory, blocks: dict[int, Block]) -> Block:
    """Construct .

    :param factory: Circuit-wide symbolic namespace.
    :param blocks: Already constructed children indexed by stable identity.
    :return: Complete block with its original equations and initialization.
    """
    variables: dict[int, Var] = factory.get_vars_dict()
    constants: dict[int, Const] = factory.get_const_dict()
    derivatives: dict[int, Var] = factory.get_diff_var_dict()
    # Reuse expression objects so shared formulas retain their graph structure.
    block: Block = Block(name='', uid=1151)
    return block


def _build_block_dgs_passive_branch_rms_shell_328(factory: VarFactory, blocks: dict[int, Block]) -> Block:
    """Construct DGS passive branch RMS shell.

    :param factory: Circuit-wide symbolic namespace.
    :param blocks: Already constructed children indexed by stable identity.
    :return: Complete block with its original equations and initialization.
    """
    variables: dict[int, Var] = factory.get_vars_dict()
    constants: dict[int, Const] = factory.get_const_dict()
    derivatives: dict[int, Var] = factory.get_diff_var_dict()
    # Reuse expression objects so shared formulas retain their graph structure.
    expr_000: Expr = BinOp(variables[1036], '/', variables[1042])
    expr_001: Expr = BinOp(expr_000, '**', constants[1149])
    expr_002: Expr = BinOp(variables[1043], '/', constants[1147])
    expr_003: Expr = BinOp(variables[1046], '+', expr_002)
    expr_004: Expr = BinOp(expr_001, '*', expr_003)
    expr_005: Expr = BinOp(variables[1046], '*', expr_000)
    expr_006: Expr = BinOp(variables[1034], '/', variables[1041])
    expr_007: Expr = BinOp(expr_005, '*', expr_006)
    expr_008: Expr = BinOp(variables[1035], '-', variables[1033])
    expr_009: Expr = Func(expr_008, 'cos')
    expr_010: Expr = BinOp(expr_007, '*', expr_009)
    expr_011: Expr = BinOp(expr_004, '-', expr_010)
    expr_012: Expr = BinOp(variables[1045], '*', expr_000)
    expr_013: Expr = BinOp(expr_012, '*', expr_006)
    expr_014: Expr = BinOp(variables[1035], '-', variables[1033])
    expr_015: Expr = BinOp(expr_014, '+', constants[1133])
    expr_016: Expr = Func(expr_015, 'cos')
    expr_017: Expr = BinOp(expr_013, '*', expr_016)
    expr_018: Expr = BinOp(expr_011, '+', expr_017)
    expr_019: Expr = BinOp(variables[1040], '*', expr_018)
    expr_020: Expr = BinOp(variables[1032], '-', expr_019)
    expr_021: Expr = BinOp(variables[1034], '/', variables[1041])
    expr_022: Expr = BinOp(expr_021, '**', constants[1125])
    expr_023: Expr = BinOp(variables[1043], '/', constants[1123])
    expr_024: Expr = BinOp(variables[1046], '+', expr_023)
    expr_025: Expr = BinOp(expr_022, '*', expr_024)
    expr_026: Expr = BinOp(variables[1046], '*', expr_021)
    expr_027: Expr = BinOp(variables[1036], '/', variables[1042])
    expr_028: Expr = BinOp(expr_026, '*', expr_027)
    expr_029: Expr = BinOp(variables[1033], '-', variables[1035])
    expr_030: Expr = Func(expr_029, 'cos')
    expr_031: Expr = BinOp(expr_028, '*', expr_030)
    expr_032: Expr = BinOp(expr_025, '-', expr_031)
    expr_033: Expr = BinOp(variables[1045], '*', expr_021)
    expr_034: Expr = BinOp(expr_033, '*', expr_027)
    expr_035: Expr = BinOp(variables[1033], '-', variables[1035])
    expr_036: Expr = BinOp(expr_035, '+', constants[1109])
    expr_037: Expr = Func(expr_036, 'cos')
    expr_038: Expr = BinOp(expr_034, '*', expr_037)
    expr_039: Expr = BinOp(expr_032, '+', expr_038)
    expr_040: Expr = BinOp(variables[1040], '*', expr_039)
    expr_041: Expr = BinOp(variables[1031], '-', expr_040)
    expr_042: Expr = BinOp(variables[1036], '/', variables[1042])
    expr_043: Expr = BinOp(expr_042, '**', constants[1101])
    expr_044: Expr = UnOp('-', variables[1044])
    expr_045: Expr = BinOp(expr_044, '/', constants[1098])
    expr_046: Expr = BinOp(expr_045, '-', variables[1045])
    expr_047: Expr = BinOp(expr_043, '*', expr_046)
    expr_048: Expr = BinOp(variables[1046], '*', expr_042)
    expr_049: Expr = BinOp(variables[1034], '/', variables[1041])
    expr_050: Expr = BinOp(expr_048, '*', expr_049)
    expr_051: Expr = BinOp(variables[1035], '-', variables[1033])
    expr_052: Expr = Func(expr_051, 'sin')
    expr_053: Expr = BinOp(expr_050, '*', expr_052)
    expr_054: Expr = BinOp(expr_047, '-', expr_053)
    expr_055: Expr = BinOp(variables[1045], '*', expr_042)
    expr_056: Expr = BinOp(expr_055, '*', expr_049)
    expr_057: Expr = BinOp(variables[1035], '-', variables[1033])
    expr_058: Expr = BinOp(expr_057, '+', constants[1084])
    expr_059: Expr = Func(expr_058, 'sin')
    expr_060: Expr = BinOp(expr_056, '*', expr_059)
    expr_061: Expr = BinOp(expr_054, '+', expr_060)
    expr_062: Expr = BinOp(variables[1040], '*', expr_061)
    expr_063: Expr = BinOp(variables[1030], '-', expr_062)
    expr_064: Expr = BinOp(variables[1034], '/', variables[1041])
    expr_065: Expr = BinOp(expr_064, '**', constants[1076])
    expr_066: Expr = UnOp('-', variables[1044])
    expr_067: Expr = BinOp(expr_066, '/', constants[1073])
    expr_068: Expr = BinOp(expr_067, '-', variables[1045])
    expr_069: Expr = BinOp(expr_065, '*', expr_068)
    expr_070: Expr = BinOp(variables[1046], '*', expr_064)
    expr_071: Expr = BinOp(variables[1036], '/', variables[1042])
    expr_072: Expr = BinOp(expr_070, '*', expr_071)
    expr_073: Expr = BinOp(variables[1033], '-', variables[1035])
    expr_074: Expr = Func(expr_073, 'sin')
    expr_075: Expr = BinOp(expr_072, '*', expr_074)
    expr_076: Expr = BinOp(expr_069, '-', expr_075)
    expr_077: Expr = BinOp(variables[1045], '*', expr_064)
    expr_078: Expr = BinOp(expr_077, '*', expr_071)
    expr_079: Expr = BinOp(variables[1033], '-', variables[1035])
    expr_080: Expr = BinOp(expr_079, '+', constants[1059])
    expr_081: Expr = Func(expr_080, 'sin')
    expr_082: Expr = BinOp(expr_078, '*', expr_081)
    expr_083: Expr = BinOp(expr_076, '+', expr_082)
    expr_084: Expr = BinOp(variables[1040], '*', expr_083)
    expr_085: Expr = BinOp(variables[1029], '-', expr_084)
    block: Block = Block(name='DGS passive branch RMS shell', uid=1037,
        algebraic_vars=list((variables[1032], variables[1031], variables[1030], variables[1029])),
        in_vars=list((variables[1036], variables[1035], variables[1034], variables[1033])),
        out_vars=list((variables[1032], variables[1031], variables[1030], variables[1029])),
        algebraic_eqs=list((expr_020, expr_041, expr_063, expr_085)),
        parameters=dict(((variables[1046], constants[1052]), (variables[1045], constants[1051]), (variables[1044], constants[1050]), (variables[1043], constants[1049]), (variables[1042], constants[1048]), (variables[1041], constants[1047]))),
        event_dict=dict(((variables[1040], constants[1039]),)),
        api_obj_mapping=dict(((enums.ParamPowerFlowReferenceType.g, variables[1046]), (enums.ParamPowerFlowReferenceType.b, variables[1045]), (enums.ParamPowerFlowReferenceType.bsh, variables[1044]), (enums.ParamPowerFlowReferenceType.shunt_g_pu, variables[1043]), (enums.ParamPowerFlowReferenceType.vtap_f, variables[1042]), (enums.ParamPowerFlowReferenceType.vtap_t, variables[1041]))))
    return block


def _build_block_dgs_passive_branch_rms_shell_329(factory: VarFactory, blocks: dict[int, Block]) -> Block:
    """Construct DGS passive branch RMS shell.

    :param factory: Circuit-wide symbolic namespace.
    :param blocks: Already constructed children indexed by stable identity.
    :return: Complete block with its original equations and initialization.
    """
    variables: dict[int, Var] = factory.get_vars_dict()
    constants: dict[int, Const] = factory.get_const_dict()
    derivatives: dict[int, Var] = factory.get_diff_var_dict()
    # Reuse expression objects so shared formulas retain their graph structure.
    block: Block = Block(name='DGS passive branch RMS shell', uid=1038,
        in_vars=list((variables[1036], variables[1035], variables[1034], variables[1033])),
        out_vars=list((variables[1032], variables[1031], variables[1030], variables[1029])),
        external_mapping=dict(((enums.VarPowerFlowReferenceType.Vaf, variables[1035]), (enums.VarPowerFlowReferenceType.Vat, variables[1033]), (enums.VarPowerFlowReferenceType.Vmf, variables[1036]), (enums.VarPowerFlowReferenceType.Vmt, variables[1034]), (enums.VarPowerFlowReferenceType.Pf, variables[1032]), (enums.VarPowerFlowReferenceType.Pt, variables[1031]), (enums.VarPowerFlowReferenceType.Qf, variables[1030]), (enums.VarPowerFlowReferenceType.Qt, variables[1029]))),
        children=list((blocks[1037],)))
    return block


def _build_block__330(factory: VarFactory, blocks: dict[int, Block]) -> Block:
    """Construct .

    :param factory: Circuit-wide symbolic namespace.
    :param blocks: Already constructed children indexed by stable identity.
    :return: Complete block with its original equations and initialization.
    """
    variables: dict[int, Var] = factory.get_vars_dict()
    constants: dict[int, Const] = factory.get_const_dict()
    derivatives: dict[int, Var] = factory.get_diff_var_dict()
    # Reuse expression objects so shared formulas retain their graph structure.
    block: Block = Block(name='', uid=1028)
    return block


def _build_block_dgs_passive_branch_rms_shell_331(factory: VarFactory, blocks: dict[int, Block]) -> Block:
    """Construct DGS passive branch RMS shell.

    :param factory: Circuit-wide symbolic namespace.
    :param blocks: Already constructed children indexed by stable identity.
    :return: Complete block with its original equations and initialization.
    """
    variables: dict[int, Var] = factory.get_vars_dict()
    constants: dict[int, Const] = factory.get_const_dict()
    derivatives: dict[int, Var] = factory.get_diff_var_dict()
    # Reuse expression objects so shared formulas retain their graph structure.
    expr_000: Expr = BinOp(variables[913], '/', variables[919])
    expr_001: Expr = BinOp(expr_000, '**', constants[1026])
    expr_002: Expr = BinOp(variables[920], '/', constants[1024])
    expr_003: Expr = BinOp(variables[923], '+', expr_002)
    expr_004: Expr = BinOp(expr_001, '*', expr_003)
    expr_005: Expr = BinOp(variables[923], '*', expr_000)
    expr_006: Expr = BinOp(variables[911], '/', variables[918])
    expr_007: Expr = BinOp(expr_005, '*', expr_006)
    expr_008: Expr = BinOp(variables[912], '-', variables[910])
    expr_009: Expr = Func(expr_008, 'cos')
    expr_010: Expr = BinOp(expr_007, '*', expr_009)
    expr_011: Expr = BinOp(expr_004, '-', expr_010)
    expr_012: Expr = BinOp(variables[922], '*', expr_000)
    expr_013: Expr = BinOp(expr_012, '*', expr_006)
    expr_014: Expr = BinOp(variables[912], '-', variables[910])
    expr_015: Expr = BinOp(expr_014, '+', constants[1010])
    expr_016: Expr = Func(expr_015, 'cos')
    expr_017: Expr = BinOp(expr_013, '*', expr_016)
    expr_018: Expr = BinOp(expr_011, '+', expr_017)
    expr_019: Expr = BinOp(variables[917], '*', expr_018)
    expr_020: Expr = BinOp(variables[909], '-', expr_019)
    expr_021: Expr = BinOp(variables[911], '/', variables[918])
    expr_022: Expr = BinOp(expr_021, '**', constants[1002])
    expr_023: Expr = BinOp(variables[920], '/', constants[1000])
    expr_024: Expr = BinOp(variables[923], '+', expr_023)
    expr_025: Expr = BinOp(expr_022, '*', expr_024)
    expr_026: Expr = BinOp(variables[923], '*', expr_021)
    expr_027: Expr = BinOp(variables[913], '/', variables[919])
    expr_028: Expr = BinOp(expr_026, '*', expr_027)
    expr_029: Expr = BinOp(variables[910], '-', variables[912])
    expr_030: Expr = Func(expr_029, 'cos')
    expr_031: Expr = BinOp(expr_028, '*', expr_030)
    expr_032: Expr = BinOp(expr_025, '-', expr_031)
    expr_033: Expr = BinOp(variables[922], '*', expr_021)
    expr_034: Expr = BinOp(expr_033, '*', expr_027)
    expr_035: Expr = BinOp(variables[910], '-', variables[912])
    expr_036: Expr = BinOp(expr_035, '+', constants[986])
    expr_037: Expr = Func(expr_036, 'cos')
    expr_038: Expr = BinOp(expr_034, '*', expr_037)
    expr_039: Expr = BinOp(expr_032, '+', expr_038)
    expr_040: Expr = BinOp(variables[917], '*', expr_039)
    expr_041: Expr = BinOp(variables[908], '-', expr_040)
    expr_042: Expr = BinOp(variables[913], '/', variables[919])
    expr_043: Expr = BinOp(expr_042, '**', constants[978])
    expr_044: Expr = UnOp('-', variables[921])
    expr_045: Expr = BinOp(expr_044, '/', constants[975])
    expr_046: Expr = BinOp(expr_045, '-', variables[922])
    expr_047: Expr = BinOp(expr_043, '*', expr_046)
    expr_048: Expr = BinOp(variables[923], '*', expr_042)
    expr_049: Expr = BinOp(variables[911], '/', variables[918])
    expr_050: Expr = BinOp(expr_048, '*', expr_049)
    expr_051: Expr = BinOp(variables[912], '-', variables[910])
    expr_052: Expr = Func(expr_051, 'sin')
    expr_053: Expr = BinOp(expr_050, '*', expr_052)
    expr_054: Expr = BinOp(expr_047, '-', expr_053)
    expr_055: Expr = BinOp(variables[922], '*', expr_042)
    expr_056: Expr = BinOp(expr_055, '*', expr_049)
    expr_057: Expr = BinOp(variables[912], '-', variables[910])
    expr_058: Expr = BinOp(expr_057, '+', constants[961])
    expr_059: Expr = Func(expr_058, 'sin')
    expr_060: Expr = BinOp(expr_056, '*', expr_059)
    expr_061: Expr = BinOp(expr_054, '+', expr_060)
    expr_062: Expr = BinOp(variables[917], '*', expr_061)
    expr_063: Expr = BinOp(variables[907], '-', expr_062)
    expr_064: Expr = BinOp(variables[911], '/', variables[918])
    expr_065: Expr = BinOp(expr_064, '**', constants[953])
    expr_066: Expr = UnOp('-', variables[921])
    expr_067: Expr = BinOp(expr_066, '/', constants[950])
    expr_068: Expr = BinOp(expr_067, '-', variables[922])
    expr_069: Expr = BinOp(expr_065, '*', expr_068)
    expr_070: Expr = BinOp(variables[923], '*', expr_064)
    expr_071: Expr = BinOp(variables[913], '/', variables[919])
    expr_072: Expr = BinOp(expr_070, '*', expr_071)
    expr_073: Expr = BinOp(variables[910], '-', variables[912])
    expr_074: Expr = Func(expr_073, 'sin')
    expr_075: Expr = BinOp(expr_072, '*', expr_074)
    expr_076: Expr = BinOp(expr_069, '-', expr_075)
    expr_077: Expr = BinOp(variables[922], '*', expr_064)
    expr_078: Expr = BinOp(expr_077, '*', expr_071)
    expr_079: Expr = BinOp(variables[910], '-', variables[912])
    expr_080: Expr = BinOp(expr_079, '+', constants[936])
    expr_081: Expr = Func(expr_080, 'sin')
    expr_082: Expr = BinOp(expr_078, '*', expr_081)
    expr_083: Expr = BinOp(expr_076, '+', expr_082)
    expr_084: Expr = BinOp(variables[917], '*', expr_083)
    expr_085: Expr = BinOp(variables[906], '-', expr_084)
    block: Block = Block(name='DGS passive branch RMS shell', uid=914,
        algebraic_vars=list((variables[909], variables[908], variables[907], variables[906])),
        in_vars=list((variables[913], variables[912], variables[911], variables[910])),
        out_vars=list((variables[909], variables[908], variables[907], variables[906])),
        algebraic_eqs=list((expr_020, expr_041, expr_063, expr_085)),
        parameters=dict(((variables[923], constants[929]), (variables[922], constants[928]), (variables[921], constants[927]), (variables[920], constants[926]), (variables[919], constants[925]), (variables[918], constants[924]))),
        event_dict=dict(((variables[917], constants[916]),)),
        api_obj_mapping=dict(((enums.ParamPowerFlowReferenceType.g, variables[923]), (enums.ParamPowerFlowReferenceType.b, variables[922]), (enums.ParamPowerFlowReferenceType.bsh, variables[921]), (enums.ParamPowerFlowReferenceType.shunt_g_pu, variables[920]), (enums.ParamPowerFlowReferenceType.vtap_f, variables[919]), (enums.ParamPowerFlowReferenceType.vtap_t, variables[918]))))
    return block


def _build_block_dgs_passive_branch_rms_shell_332(factory: VarFactory, blocks: dict[int, Block]) -> Block:
    """Construct DGS passive branch RMS shell.

    :param factory: Circuit-wide symbolic namespace.
    :param blocks: Already constructed children indexed by stable identity.
    :return: Complete block with its original equations and initialization.
    """
    variables: dict[int, Var] = factory.get_vars_dict()
    constants: dict[int, Const] = factory.get_const_dict()
    derivatives: dict[int, Var] = factory.get_diff_var_dict()
    # Reuse expression objects so shared formulas retain their graph structure.
    block: Block = Block(name='DGS passive branch RMS shell', uid=915,
        in_vars=list((variables[913], variables[912], variables[911], variables[910])),
        out_vars=list((variables[909], variables[908], variables[907], variables[906])),
        external_mapping=dict(((enums.VarPowerFlowReferenceType.Vaf, variables[912]), (enums.VarPowerFlowReferenceType.Vat, variables[910]), (enums.VarPowerFlowReferenceType.Vmf, variables[913]), (enums.VarPowerFlowReferenceType.Vmt, variables[911]), (enums.VarPowerFlowReferenceType.Pf, variables[909]), (enums.VarPowerFlowReferenceType.Pt, variables[908]), (enums.VarPowerFlowReferenceType.Qf, variables[907]), (enums.VarPowerFlowReferenceType.Qt, variables[906]))),
        children=list((blocks[914],)))
    return block


def _build_block__333(factory: VarFactory, blocks: dict[int, Block]) -> Block:
    """Construct .

    :param factory: Circuit-wide symbolic namespace.
    :param blocks: Already constructed children indexed by stable identity.
    :return: Complete block with its original equations and initialization.
    """
    variables: dict[int, Var] = factory.get_vars_dict()
    constants: dict[int, Const] = factory.get_const_dict()
    derivatives: dict[int, Var] = factory.get_diff_var_dict()
    # Reuse expression objects so shared formulas retain their graph structure.
    block: Block = Block(name='', uid=905)
    return block


def _build_block_dgs_passive_branch_rms_shell_334(factory: VarFactory, blocks: dict[int, Block]) -> Block:
    """Construct DGS passive branch RMS shell.

    :param factory: Circuit-wide symbolic namespace.
    :param blocks: Already constructed children indexed by stable identity.
    :return: Complete block with its original equations and initialization.
    """
    variables: dict[int, Var] = factory.get_vars_dict()
    constants: dict[int, Const] = factory.get_const_dict()
    derivatives: dict[int, Var] = factory.get_diff_var_dict()
    # Reuse expression objects so shared formulas retain their graph structure.
    expr_000: Expr = BinOp(variables[790], '/', variables[796])
    expr_001: Expr = BinOp(expr_000, '**', constants[903])
    expr_002: Expr = BinOp(variables[797], '/', constants[901])
    expr_003: Expr = BinOp(variables[800], '+', expr_002)
    expr_004: Expr = BinOp(expr_001, '*', expr_003)
    expr_005: Expr = BinOp(variables[800], '*', expr_000)
    expr_006: Expr = BinOp(variables[788], '/', variables[795])
    expr_007: Expr = BinOp(expr_005, '*', expr_006)
    expr_008: Expr = BinOp(variables[789], '-', variables[787])
    expr_009: Expr = Func(expr_008, 'cos')
    expr_010: Expr = BinOp(expr_007, '*', expr_009)
    expr_011: Expr = BinOp(expr_004, '-', expr_010)
    expr_012: Expr = BinOp(variables[799], '*', expr_000)
    expr_013: Expr = BinOp(expr_012, '*', expr_006)
    expr_014: Expr = BinOp(variables[789], '-', variables[787])
    expr_015: Expr = BinOp(expr_014, '+', constants[887])
    expr_016: Expr = Func(expr_015, 'cos')
    expr_017: Expr = BinOp(expr_013, '*', expr_016)
    expr_018: Expr = BinOp(expr_011, '+', expr_017)
    expr_019: Expr = BinOp(variables[794], '*', expr_018)
    expr_020: Expr = BinOp(variables[786], '-', expr_019)
    expr_021: Expr = BinOp(variables[788], '/', variables[795])
    expr_022: Expr = BinOp(expr_021, '**', constants[879])
    expr_023: Expr = BinOp(variables[797], '/', constants[877])
    expr_024: Expr = BinOp(variables[800], '+', expr_023)
    expr_025: Expr = BinOp(expr_022, '*', expr_024)
    expr_026: Expr = BinOp(variables[800], '*', expr_021)
    expr_027: Expr = BinOp(variables[790], '/', variables[796])
    expr_028: Expr = BinOp(expr_026, '*', expr_027)
    expr_029: Expr = BinOp(variables[787], '-', variables[789])
    expr_030: Expr = Func(expr_029, 'cos')
    expr_031: Expr = BinOp(expr_028, '*', expr_030)
    expr_032: Expr = BinOp(expr_025, '-', expr_031)
    expr_033: Expr = BinOp(variables[799], '*', expr_021)
    expr_034: Expr = BinOp(expr_033, '*', expr_027)
    expr_035: Expr = BinOp(variables[787], '-', variables[789])
    expr_036: Expr = BinOp(expr_035, '+', constants[863])
    expr_037: Expr = Func(expr_036, 'cos')
    expr_038: Expr = BinOp(expr_034, '*', expr_037)
    expr_039: Expr = BinOp(expr_032, '+', expr_038)
    expr_040: Expr = BinOp(variables[794], '*', expr_039)
    expr_041: Expr = BinOp(variables[785], '-', expr_040)
    expr_042: Expr = BinOp(variables[790], '/', variables[796])
    expr_043: Expr = BinOp(expr_042, '**', constants[855])
    expr_044: Expr = UnOp('-', variables[798])
    expr_045: Expr = BinOp(expr_044, '/', constants[852])
    expr_046: Expr = BinOp(expr_045, '-', variables[799])
    expr_047: Expr = BinOp(expr_043, '*', expr_046)
    expr_048: Expr = BinOp(variables[800], '*', expr_042)
    expr_049: Expr = BinOp(variables[788], '/', variables[795])
    expr_050: Expr = BinOp(expr_048, '*', expr_049)
    expr_051: Expr = BinOp(variables[789], '-', variables[787])
    expr_052: Expr = Func(expr_051, 'sin')
    expr_053: Expr = BinOp(expr_050, '*', expr_052)
    expr_054: Expr = BinOp(expr_047, '-', expr_053)
    expr_055: Expr = BinOp(variables[799], '*', expr_042)
    expr_056: Expr = BinOp(expr_055, '*', expr_049)
    expr_057: Expr = BinOp(variables[789], '-', variables[787])
    expr_058: Expr = BinOp(expr_057, '+', constants[838])
    expr_059: Expr = Func(expr_058, 'sin')
    expr_060: Expr = BinOp(expr_056, '*', expr_059)
    expr_061: Expr = BinOp(expr_054, '+', expr_060)
    expr_062: Expr = BinOp(variables[794], '*', expr_061)
    expr_063: Expr = BinOp(variables[784], '-', expr_062)
    expr_064: Expr = BinOp(variables[788], '/', variables[795])
    expr_065: Expr = BinOp(expr_064, '**', constants[830])
    expr_066: Expr = UnOp('-', variables[798])
    expr_067: Expr = BinOp(expr_066, '/', constants[827])
    expr_068: Expr = BinOp(expr_067, '-', variables[799])
    expr_069: Expr = BinOp(expr_065, '*', expr_068)
    expr_070: Expr = BinOp(variables[800], '*', expr_064)
    expr_071: Expr = BinOp(variables[790], '/', variables[796])
    expr_072: Expr = BinOp(expr_070, '*', expr_071)
    expr_073: Expr = BinOp(variables[787], '-', variables[789])
    expr_074: Expr = Func(expr_073, 'sin')
    expr_075: Expr = BinOp(expr_072, '*', expr_074)
    expr_076: Expr = BinOp(expr_069, '-', expr_075)
    expr_077: Expr = BinOp(variables[799], '*', expr_064)
    expr_078: Expr = BinOp(expr_077, '*', expr_071)
    expr_079: Expr = BinOp(variables[787], '-', variables[789])
    expr_080: Expr = BinOp(expr_079, '+', constants[813])
    expr_081: Expr = Func(expr_080, 'sin')
    expr_082: Expr = BinOp(expr_078, '*', expr_081)
    expr_083: Expr = BinOp(expr_076, '+', expr_082)
    expr_084: Expr = BinOp(variables[794], '*', expr_083)
    expr_085: Expr = BinOp(variables[783], '-', expr_084)
    block: Block = Block(name='DGS passive branch RMS shell', uid=791,
        algebraic_vars=list((variables[786], variables[785], variables[784], variables[783])),
        in_vars=list((variables[790], variables[789], variables[788], variables[787])),
        out_vars=list((variables[786], variables[785], variables[784], variables[783])),
        algebraic_eqs=list((expr_020, expr_041, expr_063, expr_085)),
        parameters=dict(((variables[800], constants[806]), (variables[799], constants[805]), (variables[798], constants[804]), (variables[797], constants[803]), (variables[796], constants[802]), (variables[795], constants[801]))),
        event_dict=dict(((variables[794], constants[793]),)),
        api_obj_mapping=dict(((enums.ParamPowerFlowReferenceType.g, variables[800]), (enums.ParamPowerFlowReferenceType.b, variables[799]), (enums.ParamPowerFlowReferenceType.bsh, variables[798]), (enums.ParamPowerFlowReferenceType.shunt_g_pu, variables[797]), (enums.ParamPowerFlowReferenceType.vtap_f, variables[796]), (enums.ParamPowerFlowReferenceType.vtap_t, variables[795]))))
    return block


def _build_block_dgs_passive_branch_rms_shell_335(factory: VarFactory, blocks: dict[int, Block]) -> Block:
    """Construct DGS passive branch RMS shell.

    :param factory: Circuit-wide symbolic namespace.
    :param blocks: Already constructed children indexed by stable identity.
    :return: Complete block with its original equations and initialization.
    """
    variables: dict[int, Var] = factory.get_vars_dict()
    constants: dict[int, Const] = factory.get_const_dict()
    derivatives: dict[int, Var] = factory.get_diff_var_dict()
    # Reuse expression objects so shared formulas retain their graph structure.
    block: Block = Block(name='DGS passive branch RMS shell', uid=792,
        in_vars=list((variables[790], variables[789], variables[788], variables[787])),
        out_vars=list((variables[786], variables[785], variables[784], variables[783])),
        external_mapping=dict(((enums.VarPowerFlowReferenceType.Vaf, variables[789]), (enums.VarPowerFlowReferenceType.Vat, variables[787]), (enums.VarPowerFlowReferenceType.Vmf, variables[790]), (enums.VarPowerFlowReferenceType.Vmt, variables[788]), (enums.VarPowerFlowReferenceType.Pf, variables[786]), (enums.VarPowerFlowReferenceType.Pt, variables[785]), (enums.VarPowerFlowReferenceType.Qf, variables[784]), (enums.VarPowerFlowReferenceType.Qt, variables[783]))),
        children=list((blocks[791],)))
    return block


def _build_block__336(factory: VarFactory, blocks: dict[int, Block]) -> Block:
    """Construct .

    :param factory: Circuit-wide symbolic namespace.
    :param blocks: Already constructed children indexed by stable identity.
    :return: Complete block with its original equations and initialization.
    """
    variables: dict[int, Var] = factory.get_vars_dict()
    constants: dict[int, Const] = factory.get_const_dict()
    derivatives: dict[int, Var] = factory.get_diff_var_dict()
    # Reuse expression objects so shared formulas retain their graph structure.
    block: Block = Block(name='', uid=782)
    return block


def _build_block_dgs_passive_branch_rms_shell_337(factory: VarFactory, blocks: dict[int, Block]) -> Block:
    """Construct DGS passive branch RMS shell.

    :param factory: Circuit-wide symbolic namespace.
    :param blocks: Already constructed children indexed by stable identity.
    :return: Complete block with its original equations and initialization.
    """
    variables: dict[int, Var] = factory.get_vars_dict()
    constants: dict[int, Const] = factory.get_const_dict()
    derivatives: dict[int, Var] = factory.get_diff_var_dict()
    # Reuse expression objects so shared formulas retain their graph structure.
    expr_000: Expr = BinOp(variables[667], '/', variables[673])
    expr_001: Expr = BinOp(expr_000, '**', constants[780])
    expr_002: Expr = BinOp(variables[674], '/', constants[778])
    expr_003: Expr = BinOp(variables[677], '+', expr_002)
    expr_004: Expr = BinOp(expr_001, '*', expr_003)
    expr_005: Expr = BinOp(variables[677], '*', expr_000)
    expr_006: Expr = BinOp(variables[665], '/', variables[672])
    expr_007: Expr = BinOp(expr_005, '*', expr_006)
    expr_008: Expr = BinOp(variables[666], '-', variables[664])
    expr_009: Expr = Func(expr_008, 'cos')
    expr_010: Expr = BinOp(expr_007, '*', expr_009)
    expr_011: Expr = BinOp(expr_004, '-', expr_010)
    expr_012: Expr = BinOp(variables[676], '*', expr_000)
    expr_013: Expr = BinOp(expr_012, '*', expr_006)
    expr_014: Expr = BinOp(variables[666], '-', variables[664])
    expr_015: Expr = BinOp(expr_014, '+', constants[764])
    expr_016: Expr = Func(expr_015, 'cos')
    expr_017: Expr = BinOp(expr_013, '*', expr_016)
    expr_018: Expr = BinOp(expr_011, '+', expr_017)
    expr_019: Expr = BinOp(variables[671], '*', expr_018)
    expr_020: Expr = BinOp(variables[663], '-', expr_019)
    expr_021: Expr = BinOp(variables[665], '/', variables[672])
    expr_022: Expr = BinOp(expr_021, '**', constants[756])
    expr_023: Expr = BinOp(variables[674], '/', constants[754])
    expr_024: Expr = BinOp(variables[677], '+', expr_023)
    expr_025: Expr = BinOp(expr_022, '*', expr_024)
    expr_026: Expr = BinOp(variables[677], '*', expr_021)
    expr_027: Expr = BinOp(variables[667], '/', variables[673])
    expr_028: Expr = BinOp(expr_026, '*', expr_027)
    expr_029: Expr = BinOp(variables[664], '-', variables[666])
    expr_030: Expr = Func(expr_029, 'cos')
    expr_031: Expr = BinOp(expr_028, '*', expr_030)
    expr_032: Expr = BinOp(expr_025, '-', expr_031)
    expr_033: Expr = BinOp(variables[676], '*', expr_021)
    expr_034: Expr = BinOp(expr_033, '*', expr_027)
    expr_035: Expr = BinOp(variables[664], '-', variables[666])
    expr_036: Expr = BinOp(expr_035, '+', constants[740])
    expr_037: Expr = Func(expr_036, 'cos')
    expr_038: Expr = BinOp(expr_034, '*', expr_037)
    expr_039: Expr = BinOp(expr_032, '+', expr_038)
    expr_040: Expr = BinOp(variables[671], '*', expr_039)
    expr_041: Expr = BinOp(variables[662], '-', expr_040)
    expr_042: Expr = BinOp(variables[667], '/', variables[673])
    expr_043: Expr = BinOp(expr_042, '**', constants[732])
    expr_044: Expr = UnOp('-', variables[675])
    expr_045: Expr = BinOp(expr_044, '/', constants[729])
    expr_046: Expr = BinOp(expr_045, '-', variables[676])
    expr_047: Expr = BinOp(expr_043, '*', expr_046)
    expr_048: Expr = BinOp(variables[677], '*', expr_042)
    expr_049: Expr = BinOp(variables[665], '/', variables[672])
    expr_050: Expr = BinOp(expr_048, '*', expr_049)
    expr_051: Expr = BinOp(variables[666], '-', variables[664])
    expr_052: Expr = Func(expr_051, 'sin')
    expr_053: Expr = BinOp(expr_050, '*', expr_052)
    expr_054: Expr = BinOp(expr_047, '-', expr_053)
    expr_055: Expr = BinOp(variables[676], '*', expr_042)
    expr_056: Expr = BinOp(expr_055, '*', expr_049)
    expr_057: Expr = BinOp(variables[666], '-', variables[664])
    expr_058: Expr = BinOp(expr_057, '+', constants[715])
    expr_059: Expr = Func(expr_058, 'sin')
    expr_060: Expr = BinOp(expr_056, '*', expr_059)
    expr_061: Expr = BinOp(expr_054, '+', expr_060)
    expr_062: Expr = BinOp(variables[671], '*', expr_061)
    expr_063: Expr = BinOp(variables[661], '-', expr_062)
    expr_064: Expr = BinOp(variables[665], '/', variables[672])
    expr_065: Expr = BinOp(expr_064, '**', constants[707])
    expr_066: Expr = UnOp('-', variables[675])
    expr_067: Expr = BinOp(expr_066, '/', constants[704])
    expr_068: Expr = BinOp(expr_067, '-', variables[676])
    expr_069: Expr = BinOp(expr_065, '*', expr_068)
    expr_070: Expr = BinOp(variables[677], '*', expr_064)
    expr_071: Expr = BinOp(variables[667], '/', variables[673])
    expr_072: Expr = BinOp(expr_070, '*', expr_071)
    expr_073: Expr = BinOp(variables[664], '-', variables[666])
    expr_074: Expr = Func(expr_073, 'sin')
    expr_075: Expr = BinOp(expr_072, '*', expr_074)
    expr_076: Expr = BinOp(expr_069, '-', expr_075)
    expr_077: Expr = BinOp(variables[676], '*', expr_064)
    expr_078: Expr = BinOp(expr_077, '*', expr_071)
    expr_079: Expr = BinOp(variables[664], '-', variables[666])
    expr_080: Expr = BinOp(expr_079, '+', constants[690])
    expr_081: Expr = Func(expr_080, 'sin')
    expr_082: Expr = BinOp(expr_078, '*', expr_081)
    expr_083: Expr = BinOp(expr_076, '+', expr_082)
    expr_084: Expr = BinOp(variables[671], '*', expr_083)
    expr_085: Expr = BinOp(variables[660], '-', expr_084)
    block: Block = Block(name='DGS passive branch RMS shell', uid=668,
        algebraic_vars=list((variables[663], variables[662], variables[661], variables[660])),
        in_vars=list((variables[667], variables[666], variables[665], variables[664])),
        out_vars=list((variables[663], variables[662], variables[661], variables[660])),
        algebraic_eqs=list((expr_020, expr_041, expr_063, expr_085)),
        parameters=dict(((variables[677], constants[683]), (variables[676], constants[682]), (variables[675], constants[681]), (variables[674], constants[680]), (variables[673], constants[679]), (variables[672], constants[678]))),
        event_dict=dict(((variables[671], constants[670]),)),
        api_obj_mapping=dict(((enums.ParamPowerFlowReferenceType.g, variables[677]), (enums.ParamPowerFlowReferenceType.b, variables[676]), (enums.ParamPowerFlowReferenceType.bsh, variables[675]), (enums.ParamPowerFlowReferenceType.shunt_g_pu, variables[674]), (enums.ParamPowerFlowReferenceType.vtap_f, variables[673]), (enums.ParamPowerFlowReferenceType.vtap_t, variables[672]))))
    return block


def _build_block_dgs_passive_branch_rms_shell_338(factory: VarFactory, blocks: dict[int, Block]) -> Block:
    """Construct DGS passive branch RMS shell.

    :param factory: Circuit-wide symbolic namespace.
    :param blocks: Already constructed children indexed by stable identity.
    :return: Complete block with its original equations and initialization.
    """
    variables: dict[int, Var] = factory.get_vars_dict()
    constants: dict[int, Const] = factory.get_const_dict()
    derivatives: dict[int, Var] = factory.get_diff_var_dict()
    # Reuse expression objects so shared formulas retain their graph structure.
    block: Block = Block(name='DGS passive branch RMS shell', uid=669,
        in_vars=list((variables[667], variables[666], variables[665], variables[664])),
        out_vars=list((variables[663], variables[662], variables[661], variables[660])),
        external_mapping=dict(((enums.VarPowerFlowReferenceType.Vaf, variables[666]), (enums.VarPowerFlowReferenceType.Vat, variables[664]), (enums.VarPowerFlowReferenceType.Vmf, variables[667]), (enums.VarPowerFlowReferenceType.Vmt, variables[665]), (enums.VarPowerFlowReferenceType.Pf, variables[663]), (enums.VarPowerFlowReferenceType.Pt, variables[662]), (enums.VarPowerFlowReferenceType.Qf, variables[661]), (enums.VarPowerFlowReferenceType.Qt, variables[660]))),
        children=list((blocks[668],)))
    return block


def _build_block__339(factory: VarFactory, blocks: dict[int, Block]) -> Block:
    """Construct .

    :param factory: Circuit-wide symbolic namespace.
    :param blocks: Already constructed children indexed by stable identity.
    :return: Complete block with its original equations and initialization.
    """
    variables: dict[int, Var] = factory.get_vars_dict()
    constants: dict[int, Const] = factory.get_const_dict()
    derivatives: dict[int, Var] = factory.get_diff_var_dict()
    # Reuse expression objects so shared formulas retain their graph structure.
    block: Block = Block(name='', uid=659)
    return block


def _build_block_dgs_passive_branch_rms_shell_340(factory: VarFactory, blocks: dict[int, Block]) -> Block:
    """Construct DGS passive branch RMS shell.

    :param factory: Circuit-wide symbolic namespace.
    :param blocks: Already constructed children indexed by stable identity.
    :return: Complete block with its original equations and initialization.
    """
    variables: dict[int, Var] = factory.get_vars_dict()
    constants: dict[int, Const] = factory.get_const_dict()
    derivatives: dict[int, Var] = factory.get_diff_var_dict()
    # Reuse expression objects so shared formulas retain their graph structure.
    expr_000: Expr = BinOp(variables[544], '/', variables[550])
    expr_001: Expr = BinOp(expr_000, '**', constants[657])
    expr_002: Expr = BinOp(variables[551], '/', constants[655])
    expr_003: Expr = BinOp(variables[554], '+', expr_002)
    expr_004: Expr = BinOp(expr_001, '*', expr_003)
    expr_005: Expr = BinOp(variables[554], '*', expr_000)
    expr_006: Expr = BinOp(variables[542], '/', variables[549])
    expr_007: Expr = BinOp(expr_005, '*', expr_006)
    expr_008: Expr = BinOp(variables[543], '-', variables[541])
    expr_009: Expr = Func(expr_008, 'cos')
    expr_010: Expr = BinOp(expr_007, '*', expr_009)
    expr_011: Expr = BinOp(expr_004, '-', expr_010)
    expr_012: Expr = BinOp(variables[553], '*', expr_000)
    expr_013: Expr = BinOp(expr_012, '*', expr_006)
    expr_014: Expr = BinOp(variables[543], '-', variables[541])
    expr_015: Expr = BinOp(expr_014, '+', constants[641])
    expr_016: Expr = Func(expr_015, 'cos')
    expr_017: Expr = BinOp(expr_013, '*', expr_016)
    expr_018: Expr = BinOp(expr_011, '+', expr_017)
    expr_019: Expr = BinOp(variables[548], '*', expr_018)
    expr_020: Expr = BinOp(variables[540], '-', expr_019)
    expr_021: Expr = BinOp(variables[542], '/', variables[549])
    expr_022: Expr = BinOp(expr_021, '**', constants[633])
    expr_023: Expr = BinOp(variables[551], '/', constants[631])
    expr_024: Expr = BinOp(variables[554], '+', expr_023)
    expr_025: Expr = BinOp(expr_022, '*', expr_024)
    expr_026: Expr = BinOp(variables[554], '*', expr_021)
    expr_027: Expr = BinOp(variables[544], '/', variables[550])
    expr_028: Expr = BinOp(expr_026, '*', expr_027)
    expr_029: Expr = BinOp(variables[541], '-', variables[543])
    expr_030: Expr = Func(expr_029, 'cos')
    expr_031: Expr = BinOp(expr_028, '*', expr_030)
    expr_032: Expr = BinOp(expr_025, '-', expr_031)
    expr_033: Expr = BinOp(variables[553], '*', expr_021)
    expr_034: Expr = BinOp(expr_033, '*', expr_027)
    expr_035: Expr = BinOp(variables[541], '-', variables[543])
    expr_036: Expr = BinOp(expr_035, '+', constants[617])
    expr_037: Expr = Func(expr_036, 'cos')
    expr_038: Expr = BinOp(expr_034, '*', expr_037)
    expr_039: Expr = BinOp(expr_032, '+', expr_038)
    expr_040: Expr = BinOp(variables[548], '*', expr_039)
    expr_041: Expr = BinOp(variables[539], '-', expr_040)
    expr_042: Expr = BinOp(variables[544], '/', variables[550])
    expr_043: Expr = BinOp(expr_042, '**', constants[609])
    expr_044: Expr = UnOp('-', variables[552])
    expr_045: Expr = BinOp(expr_044, '/', constants[606])
    expr_046: Expr = BinOp(expr_045, '-', variables[553])
    expr_047: Expr = BinOp(expr_043, '*', expr_046)
    expr_048: Expr = BinOp(variables[554], '*', expr_042)
    expr_049: Expr = BinOp(variables[542], '/', variables[549])
    expr_050: Expr = BinOp(expr_048, '*', expr_049)
    expr_051: Expr = BinOp(variables[543], '-', variables[541])
    expr_052: Expr = Func(expr_051, 'sin')
    expr_053: Expr = BinOp(expr_050, '*', expr_052)
    expr_054: Expr = BinOp(expr_047, '-', expr_053)
    expr_055: Expr = BinOp(variables[553], '*', expr_042)
    expr_056: Expr = BinOp(expr_055, '*', expr_049)
    expr_057: Expr = BinOp(variables[543], '-', variables[541])
    expr_058: Expr = BinOp(expr_057, '+', constants[592])
    expr_059: Expr = Func(expr_058, 'sin')
    expr_060: Expr = BinOp(expr_056, '*', expr_059)
    expr_061: Expr = BinOp(expr_054, '+', expr_060)
    expr_062: Expr = BinOp(variables[548], '*', expr_061)
    expr_063: Expr = BinOp(variables[538], '-', expr_062)
    expr_064: Expr = BinOp(variables[542], '/', variables[549])
    expr_065: Expr = BinOp(expr_064, '**', constants[584])
    expr_066: Expr = UnOp('-', variables[552])
    expr_067: Expr = BinOp(expr_066, '/', constants[581])
    expr_068: Expr = BinOp(expr_067, '-', variables[553])
    expr_069: Expr = BinOp(expr_065, '*', expr_068)
    expr_070: Expr = BinOp(variables[554], '*', expr_064)
    expr_071: Expr = BinOp(variables[544], '/', variables[550])
    expr_072: Expr = BinOp(expr_070, '*', expr_071)
    expr_073: Expr = BinOp(variables[541], '-', variables[543])
    expr_074: Expr = Func(expr_073, 'sin')
    expr_075: Expr = BinOp(expr_072, '*', expr_074)
    expr_076: Expr = BinOp(expr_069, '-', expr_075)
    expr_077: Expr = BinOp(variables[553], '*', expr_064)
    expr_078: Expr = BinOp(expr_077, '*', expr_071)
    expr_079: Expr = BinOp(variables[541], '-', variables[543])
    expr_080: Expr = BinOp(expr_079, '+', constants[567])
    expr_081: Expr = Func(expr_080, 'sin')
    expr_082: Expr = BinOp(expr_078, '*', expr_081)
    expr_083: Expr = BinOp(expr_076, '+', expr_082)
    expr_084: Expr = BinOp(variables[548], '*', expr_083)
    expr_085: Expr = BinOp(variables[537], '-', expr_084)
    block: Block = Block(name='DGS passive branch RMS shell', uid=545,
        algebraic_vars=list((variables[540], variables[539], variables[538], variables[537])),
        in_vars=list((variables[544], variables[543], variables[542], variables[541])),
        out_vars=list((variables[540], variables[539], variables[538], variables[537])),
        algebraic_eqs=list((expr_020, expr_041, expr_063, expr_085)),
        parameters=dict(((variables[554], constants[560]), (variables[553], constants[559]), (variables[552], constants[558]), (variables[551], constants[557]), (variables[550], constants[556]), (variables[549], constants[555]))),
        event_dict=dict(((variables[548], constants[547]),)),
        api_obj_mapping=dict(((enums.ParamPowerFlowReferenceType.g, variables[554]), (enums.ParamPowerFlowReferenceType.b, variables[553]), (enums.ParamPowerFlowReferenceType.bsh, variables[552]), (enums.ParamPowerFlowReferenceType.shunt_g_pu, variables[551]), (enums.ParamPowerFlowReferenceType.vtap_f, variables[550]), (enums.ParamPowerFlowReferenceType.vtap_t, variables[549]))))
    return block


def _build_block_dgs_passive_branch_rms_shell_341(factory: VarFactory, blocks: dict[int, Block]) -> Block:
    """Construct DGS passive branch RMS shell.

    :param factory: Circuit-wide symbolic namespace.
    :param blocks: Already constructed children indexed by stable identity.
    :return: Complete block with its original equations and initialization.
    """
    variables: dict[int, Var] = factory.get_vars_dict()
    constants: dict[int, Const] = factory.get_const_dict()
    derivatives: dict[int, Var] = factory.get_diff_var_dict()
    # Reuse expression objects so shared formulas retain their graph structure.
    block: Block = Block(name='DGS passive branch RMS shell', uid=546,
        in_vars=list((variables[544], variables[543], variables[542], variables[541])),
        out_vars=list((variables[540], variables[539], variables[538], variables[537])),
        external_mapping=dict(((enums.VarPowerFlowReferenceType.Vaf, variables[543]), (enums.VarPowerFlowReferenceType.Vat, variables[541]), (enums.VarPowerFlowReferenceType.Vmf, variables[544]), (enums.VarPowerFlowReferenceType.Vmt, variables[542]), (enums.VarPowerFlowReferenceType.Pf, variables[540]), (enums.VarPowerFlowReferenceType.Pt, variables[539]), (enums.VarPowerFlowReferenceType.Qf, variables[538]), (enums.VarPowerFlowReferenceType.Qt, variables[537]))),
        children=list((blocks[545],)))
    return block


def _build_block__342(factory: VarFactory, blocks: dict[int, Block]) -> Block:
    """Construct .

    :param factory: Circuit-wide symbolic namespace.
    :param blocks: Already constructed children indexed by stable identity.
    :return: Complete block with its original equations and initialization.
    """
    variables: dict[int, Var] = factory.get_vars_dict()
    constants: dict[int, Const] = factory.get_const_dict()
    derivatives: dict[int, Var] = factory.get_diff_var_dict()
    # Reuse expression objects so shared formulas retain their graph structure.
    block: Block = Block(name='', uid=536)
    return block


def _build_block_dgs_passive_branch_rms_shell_343(factory: VarFactory, blocks: dict[int, Block]) -> Block:
    """Construct DGS passive branch RMS shell.

    :param factory: Circuit-wide symbolic namespace.
    :param blocks: Already constructed children indexed by stable identity.
    :return: Complete block with its original equations and initialization.
    """
    variables: dict[int, Var] = factory.get_vars_dict()
    constants: dict[int, Const] = factory.get_const_dict()
    derivatives: dict[int, Var] = factory.get_diff_var_dict()
    # Reuse expression objects so shared formulas retain their graph structure.
    expr_000: Expr = BinOp(variables[421], '/', variables[427])
    expr_001: Expr = BinOp(expr_000, '**', constants[534])
    expr_002: Expr = BinOp(variables[428], '/', constants[532])
    expr_003: Expr = BinOp(variables[431], '+', expr_002)
    expr_004: Expr = BinOp(expr_001, '*', expr_003)
    expr_005: Expr = BinOp(variables[431], '*', expr_000)
    expr_006: Expr = BinOp(variables[419], '/', variables[426])
    expr_007: Expr = BinOp(expr_005, '*', expr_006)
    expr_008: Expr = BinOp(variables[420], '-', variables[418])
    expr_009: Expr = Func(expr_008, 'cos')
    expr_010: Expr = BinOp(expr_007, '*', expr_009)
    expr_011: Expr = BinOp(expr_004, '-', expr_010)
    expr_012: Expr = BinOp(variables[430], '*', expr_000)
    expr_013: Expr = BinOp(expr_012, '*', expr_006)
    expr_014: Expr = BinOp(variables[420], '-', variables[418])
    expr_015: Expr = BinOp(expr_014, '+', constants[518])
    expr_016: Expr = Func(expr_015, 'cos')
    expr_017: Expr = BinOp(expr_013, '*', expr_016)
    expr_018: Expr = BinOp(expr_011, '+', expr_017)
    expr_019: Expr = BinOp(variables[425], '*', expr_018)
    expr_020: Expr = BinOp(variables[417], '-', expr_019)
    expr_021: Expr = BinOp(variables[419], '/', variables[426])
    expr_022: Expr = BinOp(expr_021, '**', constants[510])
    expr_023: Expr = BinOp(variables[428], '/', constants[508])
    expr_024: Expr = BinOp(variables[431], '+', expr_023)
    expr_025: Expr = BinOp(expr_022, '*', expr_024)
    expr_026: Expr = BinOp(variables[431], '*', expr_021)
    expr_027: Expr = BinOp(variables[421], '/', variables[427])
    expr_028: Expr = BinOp(expr_026, '*', expr_027)
    expr_029: Expr = BinOp(variables[418], '-', variables[420])
    expr_030: Expr = Func(expr_029, 'cos')
    expr_031: Expr = BinOp(expr_028, '*', expr_030)
    expr_032: Expr = BinOp(expr_025, '-', expr_031)
    expr_033: Expr = BinOp(variables[430], '*', expr_021)
    expr_034: Expr = BinOp(expr_033, '*', expr_027)
    expr_035: Expr = BinOp(variables[418], '-', variables[420])
    expr_036: Expr = BinOp(expr_035, '+', constants[494])
    expr_037: Expr = Func(expr_036, 'cos')
    expr_038: Expr = BinOp(expr_034, '*', expr_037)
    expr_039: Expr = BinOp(expr_032, '+', expr_038)
    expr_040: Expr = BinOp(variables[425], '*', expr_039)
    expr_041: Expr = BinOp(variables[416], '-', expr_040)
    expr_042: Expr = BinOp(variables[421], '/', variables[427])
    expr_043: Expr = BinOp(expr_042, '**', constants[486])
    expr_044: Expr = UnOp('-', variables[429])
    expr_045: Expr = BinOp(expr_044, '/', constants[483])
    expr_046: Expr = BinOp(expr_045, '-', variables[430])
    expr_047: Expr = BinOp(expr_043, '*', expr_046)
    expr_048: Expr = BinOp(variables[431], '*', expr_042)
    expr_049: Expr = BinOp(variables[419], '/', variables[426])
    expr_050: Expr = BinOp(expr_048, '*', expr_049)
    expr_051: Expr = BinOp(variables[420], '-', variables[418])
    expr_052: Expr = Func(expr_051, 'sin')
    expr_053: Expr = BinOp(expr_050, '*', expr_052)
    expr_054: Expr = BinOp(expr_047, '-', expr_053)
    expr_055: Expr = BinOp(variables[430], '*', expr_042)
    expr_056: Expr = BinOp(expr_055, '*', expr_049)
    expr_057: Expr = BinOp(variables[420], '-', variables[418])
    expr_058: Expr = BinOp(expr_057, '+', constants[469])
    expr_059: Expr = Func(expr_058, 'sin')
    expr_060: Expr = BinOp(expr_056, '*', expr_059)
    expr_061: Expr = BinOp(expr_054, '+', expr_060)
    expr_062: Expr = BinOp(variables[425], '*', expr_061)
    expr_063: Expr = BinOp(variables[415], '-', expr_062)
    expr_064: Expr = BinOp(variables[419], '/', variables[426])
    expr_065: Expr = BinOp(expr_064, '**', constants[461])
    expr_066: Expr = UnOp('-', variables[429])
    expr_067: Expr = BinOp(expr_066, '/', constants[458])
    expr_068: Expr = BinOp(expr_067, '-', variables[430])
    expr_069: Expr = BinOp(expr_065, '*', expr_068)
    expr_070: Expr = BinOp(variables[431], '*', expr_064)
    expr_071: Expr = BinOp(variables[421], '/', variables[427])
    expr_072: Expr = BinOp(expr_070, '*', expr_071)
    expr_073: Expr = BinOp(variables[418], '-', variables[420])
    expr_074: Expr = Func(expr_073, 'sin')
    expr_075: Expr = BinOp(expr_072, '*', expr_074)
    expr_076: Expr = BinOp(expr_069, '-', expr_075)
    expr_077: Expr = BinOp(variables[430], '*', expr_064)
    expr_078: Expr = BinOp(expr_077, '*', expr_071)
    expr_079: Expr = BinOp(variables[418], '-', variables[420])
    expr_080: Expr = BinOp(expr_079, '+', constants[444])
    expr_081: Expr = Func(expr_080, 'sin')
    expr_082: Expr = BinOp(expr_078, '*', expr_081)
    expr_083: Expr = BinOp(expr_076, '+', expr_082)
    expr_084: Expr = BinOp(variables[425], '*', expr_083)
    expr_085: Expr = BinOp(variables[414], '-', expr_084)
    block: Block = Block(name='DGS passive branch RMS shell', uid=422,
        algebraic_vars=list((variables[417], variables[416], variables[415], variables[414])),
        in_vars=list((variables[421], variables[420], variables[419], variables[418])),
        out_vars=list((variables[417], variables[416], variables[415], variables[414])),
        algebraic_eqs=list((expr_020, expr_041, expr_063, expr_085)),
        parameters=dict(((variables[431], constants[437]), (variables[430], constants[436]), (variables[429], constants[435]), (variables[428], constants[434]), (variables[427], constants[433]), (variables[426], constants[432]))),
        event_dict=dict(((variables[425], constants[424]),)),
        api_obj_mapping=dict(((enums.ParamPowerFlowReferenceType.g, variables[431]), (enums.ParamPowerFlowReferenceType.b, variables[430]), (enums.ParamPowerFlowReferenceType.bsh, variables[429]), (enums.ParamPowerFlowReferenceType.shunt_g_pu, variables[428]), (enums.ParamPowerFlowReferenceType.vtap_f, variables[427]), (enums.ParamPowerFlowReferenceType.vtap_t, variables[426]))))
    return block


def _build_block_dgs_passive_branch_rms_shell_344(factory: VarFactory, blocks: dict[int, Block]) -> Block:
    """Construct DGS passive branch RMS shell.

    :param factory: Circuit-wide symbolic namespace.
    :param blocks: Already constructed children indexed by stable identity.
    :return: Complete block with its original equations and initialization.
    """
    variables: dict[int, Var] = factory.get_vars_dict()
    constants: dict[int, Const] = factory.get_const_dict()
    derivatives: dict[int, Var] = factory.get_diff_var_dict()
    # Reuse expression objects so shared formulas retain their graph structure.
    block: Block = Block(name='DGS passive branch RMS shell', uid=423,
        in_vars=list((variables[421], variables[420], variables[419], variables[418])),
        out_vars=list((variables[417], variables[416], variables[415], variables[414])),
        external_mapping=dict(((enums.VarPowerFlowReferenceType.Vaf, variables[420]), (enums.VarPowerFlowReferenceType.Vat, variables[418]), (enums.VarPowerFlowReferenceType.Vmf, variables[421]), (enums.VarPowerFlowReferenceType.Vmt, variables[419]), (enums.VarPowerFlowReferenceType.Pf, variables[417]), (enums.VarPowerFlowReferenceType.Pt, variables[416]), (enums.VarPowerFlowReferenceType.Qf, variables[415]), (enums.VarPowerFlowReferenceType.Qt, variables[414]))),
        children=list((blocks[422],)))
    return block


def _build_block__345(factory: VarFactory, blocks: dict[int, Block]) -> Block:
    """Construct .

    :param factory: Circuit-wide symbolic namespace.
    :param blocks: Already constructed children indexed by stable identity.
    :return: Complete block with its original equations and initialization.
    """
    variables: dict[int, Var] = factory.get_vars_dict()
    constants: dict[int, Const] = factory.get_const_dict()
    derivatives: dict[int, Var] = factory.get_diff_var_dict()
    # Reuse expression objects so shared formulas retain their graph structure.
    block: Block = Block(name='', uid=413)
    return block


def _build_block_dgs_passive_branch_rms_shell_346(factory: VarFactory, blocks: dict[int, Block]) -> Block:
    """Construct DGS passive branch RMS shell.

    :param factory: Circuit-wide symbolic namespace.
    :param blocks: Already constructed children indexed by stable identity.
    :return: Complete block with its original equations and initialization.
    """
    variables: dict[int, Var] = factory.get_vars_dict()
    constants: dict[int, Const] = factory.get_const_dict()
    derivatives: dict[int, Var] = factory.get_diff_var_dict()
    # Reuse expression objects so shared formulas retain their graph structure.
    expr_000: Expr = BinOp(variables[298], '/', variables[304])
    expr_001: Expr = BinOp(expr_000, '**', constants[411])
    expr_002: Expr = BinOp(variables[305], '/', constants[409])
    expr_003: Expr = BinOp(variables[308], '+', expr_002)
    expr_004: Expr = BinOp(expr_001, '*', expr_003)
    expr_005: Expr = BinOp(variables[308], '*', expr_000)
    expr_006: Expr = BinOp(variables[296], '/', variables[303])
    expr_007: Expr = BinOp(expr_005, '*', expr_006)
    expr_008: Expr = BinOp(variables[297], '-', variables[295])
    expr_009: Expr = Func(expr_008, 'cos')
    expr_010: Expr = BinOp(expr_007, '*', expr_009)
    expr_011: Expr = BinOp(expr_004, '-', expr_010)
    expr_012: Expr = BinOp(variables[307], '*', expr_000)
    expr_013: Expr = BinOp(expr_012, '*', expr_006)
    expr_014: Expr = BinOp(variables[297], '-', variables[295])
    expr_015: Expr = BinOp(expr_014, '+', constants[395])
    expr_016: Expr = Func(expr_015, 'cos')
    expr_017: Expr = BinOp(expr_013, '*', expr_016)
    expr_018: Expr = BinOp(expr_011, '+', expr_017)
    expr_019: Expr = BinOp(variables[302], '*', expr_018)
    expr_020: Expr = BinOp(variables[294], '-', expr_019)
    expr_021: Expr = BinOp(variables[296], '/', variables[303])
    expr_022: Expr = BinOp(expr_021, '**', constants[387])
    expr_023: Expr = BinOp(variables[305], '/', constants[385])
    expr_024: Expr = BinOp(variables[308], '+', expr_023)
    expr_025: Expr = BinOp(expr_022, '*', expr_024)
    expr_026: Expr = BinOp(variables[308], '*', expr_021)
    expr_027: Expr = BinOp(variables[298], '/', variables[304])
    expr_028: Expr = BinOp(expr_026, '*', expr_027)
    expr_029: Expr = BinOp(variables[295], '-', variables[297])
    expr_030: Expr = Func(expr_029, 'cos')
    expr_031: Expr = BinOp(expr_028, '*', expr_030)
    expr_032: Expr = BinOp(expr_025, '-', expr_031)
    expr_033: Expr = BinOp(variables[307], '*', expr_021)
    expr_034: Expr = BinOp(expr_033, '*', expr_027)
    expr_035: Expr = BinOp(variables[295], '-', variables[297])
    expr_036: Expr = BinOp(expr_035, '+', constants[371])
    expr_037: Expr = Func(expr_036, 'cos')
    expr_038: Expr = BinOp(expr_034, '*', expr_037)
    expr_039: Expr = BinOp(expr_032, '+', expr_038)
    expr_040: Expr = BinOp(variables[302], '*', expr_039)
    expr_041: Expr = BinOp(variables[293], '-', expr_040)
    expr_042: Expr = BinOp(variables[298], '/', variables[304])
    expr_043: Expr = BinOp(expr_042, '**', constants[363])
    expr_044: Expr = UnOp('-', variables[306])
    expr_045: Expr = BinOp(expr_044, '/', constants[360])
    expr_046: Expr = BinOp(expr_045, '-', variables[307])
    expr_047: Expr = BinOp(expr_043, '*', expr_046)
    expr_048: Expr = BinOp(variables[308], '*', expr_042)
    expr_049: Expr = BinOp(variables[296], '/', variables[303])
    expr_050: Expr = BinOp(expr_048, '*', expr_049)
    expr_051: Expr = BinOp(variables[297], '-', variables[295])
    expr_052: Expr = Func(expr_051, 'sin')
    expr_053: Expr = BinOp(expr_050, '*', expr_052)
    expr_054: Expr = BinOp(expr_047, '-', expr_053)
    expr_055: Expr = BinOp(variables[307], '*', expr_042)
    expr_056: Expr = BinOp(expr_055, '*', expr_049)
    expr_057: Expr = BinOp(variables[297], '-', variables[295])
    expr_058: Expr = BinOp(expr_057, '+', constants[346])
    expr_059: Expr = Func(expr_058, 'sin')
    expr_060: Expr = BinOp(expr_056, '*', expr_059)
    expr_061: Expr = BinOp(expr_054, '+', expr_060)
    expr_062: Expr = BinOp(variables[302], '*', expr_061)
    expr_063: Expr = BinOp(variables[292], '-', expr_062)
    expr_064: Expr = BinOp(variables[296], '/', variables[303])
    expr_065: Expr = BinOp(expr_064, '**', constants[338])
    expr_066: Expr = UnOp('-', variables[306])
    expr_067: Expr = BinOp(expr_066, '/', constants[335])
    expr_068: Expr = BinOp(expr_067, '-', variables[307])
    expr_069: Expr = BinOp(expr_065, '*', expr_068)
    expr_070: Expr = BinOp(variables[308], '*', expr_064)
    expr_071: Expr = BinOp(variables[298], '/', variables[304])
    expr_072: Expr = BinOp(expr_070, '*', expr_071)
    expr_073: Expr = BinOp(variables[295], '-', variables[297])
    expr_074: Expr = Func(expr_073, 'sin')
    expr_075: Expr = BinOp(expr_072, '*', expr_074)
    expr_076: Expr = BinOp(expr_069, '-', expr_075)
    expr_077: Expr = BinOp(variables[307], '*', expr_064)
    expr_078: Expr = BinOp(expr_077, '*', expr_071)
    expr_079: Expr = BinOp(variables[295], '-', variables[297])
    expr_080: Expr = BinOp(expr_079, '+', constants[321])
    expr_081: Expr = Func(expr_080, 'sin')
    expr_082: Expr = BinOp(expr_078, '*', expr_081)
    expr_083: Expr = BinOp(expr_076, '+', expr_082)
    expr_084: Expr = BinOp(variables[302], '*', expr_083)
    expr_085: Expr = BinOp(variables[291], '-', expr_084)
    block: Block = Block(name='DGS passive branch RMS shell', uid=299,
        algebraic_vars=list((variables[294], variables[293], variables[292], variables[291])),
        in_vars=list((variables[298], variables[297], variables[296], variables[295])),
        out_vars=list((variables[294], variables[293], variables[292], variables[291])),
        algebraic_eqs=list((expr_020, expr_041, expr_063, expr_085)),
        parameters=dict(((variables[308], constants[314]), (variables[307], constants[313]), (variables[306], constants[312]), (variables[305], constants[311]), (variables[304], constants[310]), (variables[303], constants[309]))),
        event_dict=dict(((variables[302], constants[301]),)),
        api_obj_mapping=dict(((enums.ParamPowerFlowReferenceType.g, variables[308]), (enums.ParamPowerFlowReferenceType.b, variables[307]), (enums.ParamPowerFlowReferenceType.bsh, variables[306]), (enums.ParamPowerFlowReferenceType.shunt_g_pu, variables[305]), (enums.ParamPowerFlowReferenceType.vtap_f, variables[304]), (enums.ParamPowerFlowReferenceType.vtap_t, variables[303]))))
    return block


def _build_block_dgs_passive_branch_rms_shell_347(factory: VarFactory, blocks: dict[int, Block]) -> Block:
    """Construct DGS passive branch RMS shell.

    :param factory: Circuit-wide symbolic namespace.
    :param blocks: Already constructed children indexed by stable identity.
    :return: Complete block with its original equations and initialization.
    """
    variables: dict[int, Var] = factory.get_vars_dict()
    constants: dict[int, Const] = factory.get_const_dict()
    derivatives: dict[int, Var] = factory.get_diff_var_dict()
    # Reuse expression objects so shared formulas retain their graph structure.
    block: Block = Block(name='DGS passive branch RMS shell', uid=300,
        in_vars=list((variables[298], variables[297], variables[296], variables[295])),
        out_vars=list((variables[294], variables[293], variables[292], variables[291])),
        external_mapping=dict(((enums.VarPowerFlowReferenceType.Vaf, variables[297]), (enums.VarPowerFlowReferenceType.Vat, variables[295]), (enums.VarPowerFlowReferenceType.Vmf, variables[298]), (enums.VarPowerFlowReferenceType.Vmt, variables[296]), (enums.VarPowerFlowReferenceType.Pf, variables[294]), (enums.VarPowerFlowReferenceType.Pt, variables[293]), (enums.VarPowerFlowReferenceType.Qf, variables[292]), (enums.VarPowerFlowReferenceType.Qt, variables[291]))),
        children=list((blocks[299],)))
    return block


def _build_block__348(factory: VarFactory, blocks: dict[int, Block]) -> Block:
    """Construct .

    :param factory: Circuit-wide symbolic namespace.
    :param blocks: Already constructed children indexed by stable identity.
    :return: Complete block with its original equations and initialization.
    """
    variables: dict[int, Var] = factory.get_vars_dict()
    constants: dict[int, Const] = factory.get_const_dict()
    derivatives: dict[int, Var] = factory.get_diff_var_dict()
    # Reuse expression objects so shared formulas retain their graph structure.
    block: Block = Block(name='', uid=290)
    return block


def _build_block_dgs_passive_branch_rms_shell_349(factory: VarFactory, blocks: dict[int, Block]) -> Block:
    """Construct DGS passive branch RMS shell.

    :param factory: Circuit-wide symbolic namespace.
    :param blocks: Already constructed children indexed by stable identity.
    :return: Complete block with its original equations and initialization.
    """
    variables: dict[int, Var] = factory.get_vars_dict()
    constants: dict[int, Const] = factory.get_const_dict()
    derivatives: dict[int, Var] = factory.get_diff_var_dict()
    # Reuse expression objects so shared formulas retain their graph structure.
    expr_000: Expr = BinOp(variables[175], '/', variables[181])
    expr_001: Expr = BinOp(expr_000, '**', constants[288])
    expr_002: Expr = BinOp(variables[182], '/', constants[286])
    expr_003: Expr = BinOp(variables[185], '+', expr_002)
    expr_004: Expr = BinOp(expr_001, '*', expr_003)
    expr_005: Expr = BinOp(variables[185], '*', expr_000)
    expr_006: Expr = BinOp(variables[173], '/', variables[180])
    expr_007: Expr = BinOp(expr_005, '*', expr_006)
    expr_008: Expr = BinOp(variables[174], '-', variables[172])
    expr_009: Expr = Func(expr_008, 'cos')
    expr_010: Expr = BinOp(expr_007, '*', expr_009)
    expr_011: Expr = BinOp(expr_004, '-', expr_010)
    expr_012: Expr = BinOp(variables[184], '*', expr_000)
    expr_013: Expr = BinOp(expr_012, '*', expr_006)
    expr_014: Expr = BinOp(variables[174], '-', variables[172])
    expr_015: Expr = BinOp(expr_014, '+', constants[272])
    expr_016: Expr = Func(expr_015, 'cos')
    expr_017: Expr = BinOp(expr_013, '*', expr_016)
    expr_018: Expr = BinOp(expr_011, '+', expr_017)
    expr_019: Expr = BinOp(variables[179], '*', expr_018)
    expr_020: Expr = BinOp(variables[171], '-', expr_019)
    expr_021: Expr = BinOp(variables[173], '/', variables[180])
    expr_022: Expr = BinOp(expr_021, '**', constants[264])
    expr_023: Expr = BinOp(variables[182], '/', constants[262])
    expr_024: Expr = BinOp(variables[185], '+', expr_023)
    expr_025: Expr = BinOp(expr_022, '*', expr_024)
    expr_026: Expr = BinOp(variables[185], '*', expr_021)
    expr_027: Expr = BinOp(variables[175], '/', variables[181])
    expr_028: Expr = BinOp(expr_026, '*', expr_027)
    expr_029: Expr = BinOp(variables[172], '-', variables[174])
    expr_030: Expr = Func(expr_029, 'cos')
    expr_031: Expr = BinOp(expr_028, '*', expr_030)
    expr_032: Expr = BinOp(expr_025, '-', expr_031)
    expr_033: Expr = BinOp(variables[184], '*', expr_021)
    expr_034: Expr = BinOp(expr_033, '*', expr_027)
    expr_035: Expr = BinOp(variables[172], '-', variables[174])
    expr_036: Expr = BinOp(expr_035, '+', constants[248])
    expr_037: Expr = Func(expr_036, 'cos')
    expr_038: Expr = BinOp(expr_034, '*', expr_037)
    expr_039: Expr = BinOp(expr_032, '+', expr_038)
    expr_040: Expr = BinOp(variables[179], '*', expr_039)
    expr_041: Expr = BinOp(variables[170], '-', expr_040)
    expr_042: Expr = BinOp(variables[175], '/', variables[181])
    expr_043: Expr = BinOp(expr_042, '**', constants[240])
    expr_044: Expr = UnOp('-', variables[183])
    expr_045: Expr = BinOp(expr_044, '/', constants[237])
    expr_046: Expr = BinOp(expr_045, '-', variables[184])
    expr_047: Expr = BinOp(expr_043, '*', expr_046)
    expr_048: Expr = BinOp(variables[185], '*', expr_042)
    expr_049: Expr = BinOp(variables[173], '/', variables[180])
    expr_050: Expr = BinOp(expr_048, '*', expr_049)
    expr_051: Expr = BinOp(variables[174], '-', variables[172])
    expr_052: Expr = Func(expr_051, 'sin')
    expr_053: Expr = BinOp(expr_050, '*', expr_052)
    expr_054: Expr = BinOp(expr_047, '-', expr_053)
    expr_055: Expr = BinOp(variables[184], '*', expr_042)
    expr_056: Expr = BinOp(expr_055, '*', expr_049)
    expr_057: Expr = BinOp(variables[174], '-', variables[172])
    expr_058: Expr = BinOp(expr_057, '+', constants[223])
    expr_059: Expr = Func(expr_058, 'sin')
    expr_060: Expr = BinOp(expr_056, '*', expr_059)
    expr_061: Expr = BinOp(expr_054, '+', expr_060)
    expr_062: Expr = BinOp(variables[179], '*', expr_061)
    expr_063: Expr = BinOp(variables[169], '-', expr_062)
    expr_064: Expr = BinOp(variables[173], '/', variables[180])
    expr_065: Expr = BinOp(expr_064, '**', constants[215])
    expr_066: Expr = UnOp('-', variables[183])
    expr_067: Expr = BinOp(expr_066, '/', constants[212])
    expr_068: Expr = BinOp(expr_067, '-', variables[184])
    expr_069: Expr = BinOp(expr_065, '*', expr_068)
    expr_070: Expr = BinOp(variables[185], '*', expr_064)
    expr_071: Expr = BinOp(variables[175], '/', variables[181])
    expr_072: Expr = BinOp(expr_070, '*', expr_071)
    expr_073: Expr = BinOp(variables[172], '-', variables[174])
    expr_074: Expr = Func(expr_073, 'sin')
    expr_075: Expr = BinOp(expr_072, '*', expr_074)
    expr_076: Expr = BinOp(expr_069, '-', expr_075)
    expr_077: Expr = BinOp(variables[184], '*', expr_064)
    expr_078: Expr = BinOp(expr_077, '*', expr_071)
    expr_079: Expr = BinOp(variables[172], '-', variables[174])
    expr_080: Expr = BinOp(expr_079, '+', constants[198])
    expr_081: Expr = Func(expr_080, 'sin')
    expr_082: Expr = BinOp(expr_078, '*', expr_081)
    expr_083: Expr = BinOp(expr_076, '+', expr_082)
    expr_084: Expr = BinOp(variables[179], '*', expr_083)
    expr_085: Expr = BinOp(variables[168], '-', expr_084)
    block: Block = Block(name='DGS passive branch RMS shell', uid=176,
        algebraic_vars=list((variables[171], variables[170], variables[169], variables[168])),
        in_vars=list((variables[175], variables[174], variables[173], variables[172])),
        out_vars=list((variables[171], variables[170], variables[169], variables[168])),
        algebraic_eqs=list((expr_020, expr_041, expr_063, expr_085)),
        parameters=dict(((variables[185], constants[191]), (variables[184], constants[190]), (variables[183], constants[189]), (variables[182], constants[188]), (variables[181], constants[187]), (variables[180], constants[186]))),
        event_dict=dict(((variables[179], constants[178]),)),
        api_obj_mapping=dict(((enums.ParamPowerFlowReferenceType.g, variables[185]), (enums.ParamPowerFlowReferenceType.b, variables[184]), (enums.ParamPowerFlowReferenceType.bsh, variables[183]), (enums.ParamPowerFlowReferenceType.shunt_g_pu, variables[182]), (enums.ParamPowerFlowReferenceType.vtap_f, variables[181]), (enums.ParamPowerFlowReferenceType.vtap_t, variables[180]))))
    return block


def _build_block_dgs_passive_branch_rms_shell_350(factory: VarFactory, blocks: dict[int, Block]) -> Block:
    """Construct DGS passive branch RMS shell.

    :param factory: Circuit-wide symbolic namespace.
    :param blocks: Already constructed children indexed by stable identity.
    :return: Complete block with its original equations and initialization.
    """
    variables: dict[int, Var] = factory.get_vars_dict()
    constants: dict[int, Const] = factory.get_const_dict()
    derivatives: dict[int, Var] = factory.get_diff_var_dict()
    # Reuse expression objects so shared formulas retain their graph structure.
    block: Block = Block(name='DGS passive branch RMS shell', uid=177,
        in_vars=list((variables[175], variables[174], variables[173], variables[172])),
        out_vars=list((variables[171], variables[170], variables[169], variables[168])),
        external_mapping=dict(((enums.VarPowerFlowReferenceType.Vaf, variables[174]), (enums.VarPowerFlowReferenceType.Vat, variables[172]), (enums.VarPowerFlowReferenceType.Vmf, variables[175]), (enums.VarPowerFlowReferenceType.Vmt, variables[173]), (enums.VarPowerFlowReferenceType.Pf, variables[171]), (enums.VarPowerFlowReferenceType.Pt, variables[170]), (enums.VarPowerFlowReferenceType.Qf, variables[169]), (enums.VarPowerFlowReferenceType.Qt, variables[168]))),
        children=list((blocks[176],)))
    return block


def _build_block__351(factory: VarFactory, blocks: dict[int, Block]) -> Block:
    """Construct .

    :param factory: Circuit-wide symbolic namespace.
    :param blocks: Already constructed children indexed by stable identity.
    :return: Complete block with its original equations and initialization.
    """
    variables: dict[int, Var] = factory.get_vars_dict()
    constants: dict[int, Const] = factory.get_const_dict()
    derivatives: dict[int, Var] = factory.get_diff_var_dict()
    # Reuse expression objects so shared formulas retain their graph structure.
    block: Block = Block(name='', uid=167)
    return block


def _build_block_dgs_passive_branch_rms_shell_352(factory: VarFactory, blocks: dict[int, Block]) -> Block:
    """Construct DGS passive branch RMS shell.

    :param factory: Circuit-wide symbolic namespace.
    :param blocks: Already constructed children indexed by stable identity.
    :return: Complete block with its original equations and initialization.
    """
    variables: dict[int, Var] = factory.get_vars_dict()
    constants: dict[int, Const] = factory.get_const_dict()
    derivatives: dict[int, Var] = factory.get_diff_var_dict()
    # Reuse expression objects so shared formulas retain their graph structure.
    expr_000: Expr = BinOp(variables[52], '/', variables[58])
    expr_001: Expr = BinOp(expr_000, '**', constants[165])
    expr_002: Expr = BinOp(variables[59], '/', constants[163])
    expr_003: Expr = BinOp(variables[62], '+', expr_002)
    expr_004: Expr = BinOp(expr_001, '*', expr_003)
    expr_005: Expr = BinOp(variables[62], '*', expr_000)
    expr_006: Expr = BinOp(variables[50], '/', variables[57])
    expr_007: Expr = BinOp(expr_005, '*', expr_006)
    expr_008: Expr = BinOp(variables[51], '-', variables[49])
    expr_009: Expr = Func(expr_008, 'cos')
    expr_010: Expr = BinOp(expr_007, '*', expr_009)
    expr_011: Expr = BinOp(expr_004, '-', expr_010)
    expr_012: Expr = BinOp(variables[61], '*', expr_000)
    expr_013: Expr = BinOp(expr_012, '*', expr_006)
    expr_014: Expr = BinOp(variables[51], '-', variables[49])
    expr_015: Expr = BinOp(expr_014, '+', constants[149])
    expr_016: Expr = Func(expr_015, 'cos')
    expr_017: Expr = BinOp(expr_013, '*', expr_016)
    expr_018: Expr = BinOp(expr_011, '+', expr_017)
    expr_019: Expr = BinOp(variables[56], '*', expr_018)
    expr_020: Expr = BinOp(variables[48], '-', expr_019)
    expr_021: Expr = BinOp(variables[50], '/', variables[57])
    expr_022: Expr = BinOp(expr_021, '**', constants[141])
    expr_023: Expr = BinOp(variables[59], '/', constants[139])
    expr_024: Expr = BinOp(variables[62], '+', expr_023)
    expr_025: Expr = BinOp(expr_022, '*', expr_024)
    expr_026: Expr = BinOp(variables[62], '*', expr_021)
    expr_027: Expr = BinOp(variables[52], '/', variables[58])
    expr_028: Expr = BinOp(expr_026, '*', expr_027)
    expr_029: Expr = BinOp(variables[49], '-', variables[51])
    expr_030: Expr = Func(expr_029, 'cos')
    expr_031: Expr = BinOp(expr_028, '*', expr_030)
    expr_032: Expr = BinOp(expr_025, '-', expr_031)
    expr_033: Expr = BinOp(variables[61], '*', expr_021)
    expr_034: Expr = BinOp(expr_033, '*', expr_027)
    expr_035: Expr = BinOp(variables[49], '-', variables[51])
    expr_036: Expr = BinOp(expr_035, '+', constants[125])
    expr_037: Expr = Func(expr_036, 'cos')
    expr_038: Expr = BinOp(expr_034, '*', expr_037)
    expr_039: Expr = BinOp(expr_032, '+', expr_038)
    expr_040: Expr = BinOp(variables[56], '*', expr_039)
    expr_041: Expr = BinOp(variables[47], '-', expr_040)
    expr_042: Expr = BinOp(variables[52], '/', variables[58])
    expr_043: Expr = BinOp(expr_042, '**', constants[117])
    expr_044: Expr = UnOp('-', variables[60])
    expr_045: Expr = BinOp(expr_044, '/', constants[114])
    expr_046: Expr = BinOp(expr_045, '-', variables[61])
    expr_047: Expr = BinOp(expr_043, '*', expr_046)
    expr_048: Expr = BinOp(variables[62], '*', expr_042)
    expr_049: Expr = BinOp(variables[50], '/', variables[57])
    expr_050: Expr = BinOp(expr_048, '*', expr_049)
    expr_051: Expr = BinOp(variables[51], '-', variables[49])
    expr_052: Expr = Func(expr_051, 'sin')
    expr_053: Expr = BinOp(expr_050, '*', expr_052)
    expr_054: Expr = BinOp(expr_047, '-', expr_053)
    expr_055: Expr = BinOp(variables[61], '*', expr_042)
    expr_056: Expr = BinOp(expr_055, '*', expr_049)
    expr_057: Expr = BinOp(variables[51], '-', variables[49])
    expr_058: Expr = BinOp(expr_057, '+', constants[100])
    expr_059: Expr = Func(expr_058, 'sin')
    expr_060: Expr = BinOp(expr_056, '*', expr_059)
    expr_061: Expr = BinOp(expr_054, '+', expr_060)
    expr_062: Expr = BinOp(variables[56], '*', expr_061)
    expr_063: Expr = BinOp(variables[46], '-', expr_062)
    expr_064: Expr = BinOp(variables[50], '/', variables[57])
    expr_065: Expr = BinOp(expr_064, '**', constants[92])
    expr_066: Expr = UnOp('-', variables[60])
    expr_067: Expr = BinOp(expr_066, '/', constants[89])
    expr_068: Expr = BinOp(expr_067, '-', variables[61])
    expr_069: Expr = BinOp(expr_065, '*', expr_068)
    expr_070: Expr = BinOp(variables[62], '*', expr_064)
    expr_071: Expr = BinOp(variables[52], '/', variables[58])
    expr_072: Expr = BinOp(expr_070, '*', expr_071)
    expr_073: Expr = BinOp(variables[49], '-', variables[51])
    expr_074: Expr = Func(expr_073, 'sin')
    expr_075: Expr = BinOp(expr_072, '*', expr_074)
    expr_076: Expr = BinOp(expr_069, '-', expr_075)
    expr_077: Expr = BinOp(variables[61], '*', expr_064)
    expr_078: Expr = BinOp(expr_077, '*', expr_071)
    expr_079: Expr = BinOp(variables[49], '-', variables[51])
    expr_080: Expr = BinOp(expr_079, '+', constants[75])
    expr_081: Expr = Func(expr_080, 'sin')
    expr_082: Expr = BinOp(expr_078, '*', expr_081)
    expr_083: Expr = BinOp(expr_076, '+', expr_082)
    expr_084: Expr = BinOp(variables[56], '*', expr_083)
    expr_085: Expr = BinOp(variables[45], '-', expr_084)
    block: Block = Block(name='DGS passive branch RMS shell', uid=53,
        algebraic_vars=list((variables[48], variables[47], variables[46], variables[45])),
        in_vars=list((variables[52], variables[51], variables[50], variables[49])),
        out_vars=list((variables[48], variables[47], variables[46], variables[45])),
        algebraic_eqs=list((expr_020, expr_041, expr_063, expr_085)),
        parameters=dict(((variables[62], constants[68]), (variables[61], constants[67]), (variables[60], constants[66]), (variables[59], constants[65]), (variables[58], constants[64]), (variables[57], constants[63]))),
        event_dict=dict(((variables[56], constants[55]),)),
        api_obj_mapping=dict(((enums.ParamPowerFlowReferenceType.g, variables[62]), (enums.ParamPowerFlowReferenceType.b, variables[61]), (enums.ParamPowerFlowReferenceType.bsh, variables[60]), (enums.ParamPowerFlowReferenceType.shunt_g_pu, variables[59]), (enums.ParamPowerFlowReferenceType.vtap_f, variables[58]), (enums.ParamPowerFlowReferenceType.vtap_t, variables[57]))))
    return block


def _build_block_dgs_passive_branch_rms_shell_353(factory: VarFactory, blocks: dict[int, Block]) -> Block:
    """Construct DGS passive branch RMS shell.

    :param factory: Circuit-wide symbolic namespace.
    :param blocks: Already constructed children indexed by stable identity.
    :return: Complete block with its original equations and initialization.
    """
    variables: dict[int, Var] = factory.get_vars_dict()
    constants: dict[int, Const] = factory.get_const_dict()
    derivatives: dict[int, Var] = factory.get_diff_var_dict()
    # Reuse expression objects so shared formulas retain their graph structure.
    block: Block = Block(name='DGS passive branch RMS shell', uid=54,
        in_vars=list((variables[52], variables[51], variables[50], variables[49])),
        out_vars=list((variables[48], variables[47], variables[46], variables[45])),
        external_mapping=dict(((enums.VarPowerFlowReferenceType.Vaf, variables[51]), (enums.VarPowerFlowReferenceType.Vat, variables[49]), (enums.VarPowerFlowReferenceType.Vmf, variables[52]), (enums.VarPowerFlowReferenceType.Vmt, variables[50]), (enums.VarPowerFlowReferenceType.Pf, variables[48]), (enums.VarPowerFlowReferenceType.Pt, variables[47]), (enums.VarPowerFlowReferenceType.Qf, variables[46]), (enums.VarPowerFlowReferenceType.Qt, variables[45]))),
        children=list((blocks[53],)))
    return block


def _build_block__354(factory: VarFactory, blocks: dict[int, Block]) -> Block:
    """Construct .

    :param factory: Circuit-wide symbolic namespace.
    :param blocks: Already constructed children indexed by stable identity.
    :return: Complete block with its original equations and initialization.
    """
    variables: dict[int, Var] = factory.get_vars_dict()
    constants: dict[int, Const] = factory.get_const_dict()
    derivatives: dict[int, Var] = factory.get_diff_var_dict()
    # Reuse expression objects so shared formulas retain their graph structure.
    block: Block = Block(name='', uid=44)
    return block


def _build_block_dgs_ideal_ac_connector_rms_shell_355(factory: VarFactory, blocks: dict[int, Block]) -> Block:
    """Construct DGS ideal AC connector RMS shell.

    :param factory: Circuit-wide symbolic namespace.
    :param blocks: Already constructed children indexed by stable identity.
    :return: Complete block with its original equations and initialization.
    """
    variables: dict[int, Var] = factory.get_vars_dict()
    constants: dict[int, Const] = factory.get_const_dict()
    derivatives: dict[int, Var] = factory.get_diff_var_dict()
    # Reuse expression objects so shared formulas retain their graph structure.
    expr_000: Expr = BinOp(variables[15], '*', variables[11])
    expr_001: Expr = BinOp(variables[5], '+', variables[4])
    expr_002: Expr = BinOp(expr_000, '*', expr_001)
    expr_003: Expr = BinOp(constants[40], '-', expr_000)
    expr_004: Expr = BinOp(expr_003, '*', variables[5])
    expr_005: Expr = BinOp(expr_002, '+', expr_004)
    expr_006: Expr = BinOp(variables[15], '*', variables[11])
    expr_007: Expr = BinOp(variables[3], '+', variables[2])
    expr_008: Expr = BinOp(expr_006, '*', expr_007)
    expr_009: Expr = BinOp(constants[33], '-', expr_006)
    expr_010: Expr = BinOp(expr_009, '*', variables[3])
    expr_011: Expr = BinOp(expr_008, '+', expr_010)
    expr_012: Expr = BinOp(variables[15], '*', variables[11])
    expr_013: Expr = BinOp(variables[9], '-', variables[7])
    expr_014: Expr = BinOp(expr_012, '*', expr_013)
    expr_015: Expr = BinOp(constants[26], '-', expr_012)
    expr_016: Expr = BinOp(expr_015, '*', variables[4])
    expr_017: Expr = BinOp(expr_014, '+', expr_016)
    expr_018: Expr = BinOp(variables[15], '*', variables[11])
    expr_019: Expr = BinOp(variables[8], '-', variables[6])
    expr_020: Expr = BinOp(expr_018, '*', expr_019)
    expr_021: Expr = BinOp(constants[19], '-', expr_018)
    expr_022: Expr = BinOp(expr_021, '*', variables[2])
    expr_023: Expr = BinOp(expr_020, '+', expr_022)
    block: Block = Block(name='DGS ideal AC connector RMS shell', uid=10,
        algebraic_vars=list((variables[5], variables[4], variables[3], variables[2])),
        in_vars=list((variables[9], variables[8], variables[7], variables[6])),
        out_vars=list((variables[5], variables[4], variables[3], variables[2])),
        algebraic_eqs=list((expr_005, expr_011, expr_017, expr_023)),
        event_dict=dict(((variables[15], constants[14]), (variables[11], constants[13]))))
    return block


def _build_block_dgs_ideal_ac_connector_rms_shell_356(factory: VarFactory, blocks: dict[int, Block]) -> Block:
    """Construct DGS ideal AC connector RMS shell.

    :param factory: Circuit-wide symbolic namespace.
    :param blocks: Already constructed children indexed by stable identity.
    :return: Complete block with its original equations and initialization.
    """
    variables: dict[int, Var] = factory.get_vars_dict()
    constants: dict[int, Const] = factory.get_const_dict()
    derivatives: dict[int, Var] = factory.get_diff_var_dict()
    # Reuse expression objects so shared formulas retain their graph structure.
    block: Block = Block(name='DGS ideal AC connector RMS shell', uid=12,
        in_vars=list((variables[9], variables[8], variables[7], variables[6])),
        out_vars=list((variables[5], variables[4], variables[3], variables[2])),
        external_mapping=dict(((enums.VarPowerFlowReferenceType.Vaf, variables[8]), (enums.VarPowerFlowReferenceType.Vat, variables[6]), (enums.VarPowerFlowReferenceType.Vmf, variables[9]), (enums.VarPowerFlowReferenceType.Vmt, variables[7]), (enums.VarPowerFlowReferenceType.Pf, variables[5]), (enums.VarPowerFlowReferenceType.Pt, variables[4]), (enums.VarPowerFlowReferenceType.Qf, variables[3]), (enums.VarPowerFlowReferenceType.Qt, variables[2]), (enums.VarPowerFlowReferenceType.topology_constraint_status, variables[11]))),
        children=list((blocks[10],)))
    return block


def _build_block__357(factory: VarFactory, blocks: dict[int, Block]) -> Block:
    """Construct .

    :param factory: Circuit-wide symbolic namespace.
    :param blocks: Already constructed children indexed by stable identity.
    :return: Complete block with its original equations and initialization.
    """
    variables: dict[int, Var] = factory.get_vars_dict()
    constants: dict[int, Const] = factory.get_const_dict()
    derivatives: dict[int, Var] = factory.get_diff_var_dict()
    # Reuse expression objects so shared formulas retain their graph structure.
    block: Block = Block(name='', uid=1)
    return block


def _build_models(factory: VarFactory) -> dict[int, Block]:
    """Assemble all independent model roots and their controller children.

    :param factory: Shared circuit namespace.
    :return: Constructed blocks indexed by stable identity.
    """
    blocks: dict[int, Block] = dict()
    blocks[6929] = _build_block_dgs_passive_branch_rms_shell_000(factory, blocks)
    blocks[6930] = _build_block__001(factory, blocks)
    blocks[6813] = _build_block_dgs_passive_branch_rms_shell_002(factory, blocks)
    blocks[6814] = _build_block__003(factory, blocks)
    blocks[4211] = _build_block_rms_gsc_control_004(factory, blocks)
    blocks[6526] = _build_block_1_1_st_005(factory, blocks)
    blocks[6525] = _build_block_1_s_006(factory, blocks)
    blocks[6524] = _build_block_2pi_007(factory, blocks)
    blocks[6523] = _build_block_c_008(factory, blocks)
    blocks[6522] = _build_block_cos_009(factory, blocks)
    blocks[6521] = _build_block_cos_010(factory, blocks)
    blocks[6520] = _build_block_divisor_011(factory, blocks)
    blocks[6519] = _build_block_divisor_1_012(factory, blocks)
    blocks[6518] = _build_block_kp_ki_s_013(factory, blocks)
    blocks[6517] = _build_block_modulo_014(factory, blocks)
    blocks[6516] = _build_block_multiplier_2_015(factory, blocks)
    blocks[6515] = _build_block_sin_016(factory, blocks)
    blocks[6514] = _build_block_sin_017(factory, blocks)
    blocks[6513] = _build_block_summation_point_018(factory, blocks)
    blocks[6512] = _build_block_ab2dq1_019(factory, blocks)
    blocks[4193] = _build_block_pll_uq_020(factory, blocks)
    blocks[6416] = _build_block_lpf_021(factory, blocks)
    blocks[6415] = _build_block_lpf_022(factory, blocks)
    blocks[6414] = _build_block_lpf_023(factory, blocks)
    blocks[6413] = _build_block_lpf_024(factory, blocks)
    blocks[6412] = _build_block_ab2dq0_025(factory, blocks)
    blocks[6411] = _build_block_ab2dq0_026(factory, blocks)
    blocks[4204] = _build_block_alphabeta2dqpn_027(factory, blocks)
    blocks[6316] = _build_block_lpf_028(factory, blocks)
    blocks[6315] = _build_block_lpf_029(factory, blocks)
    blocks[6314] = _build_block_lpf_030(factory, blocks)
    blocks[6313] = _build_block_lpf_031(factory, blocks)
    blocks[6312] = _build_block_ab2dq0_032(factory, blocks)
    blocks[6311] = _build_block_ab2dq0_033(factory, blocks)
    blocks[4205] = _build_block_alphabeta2dqpn_034(factory, blocks)
    blocks[6216] = _build_block_lpf_035(factory, blocks)
    blocks[6215] = _build_block_lpf_036(factory, blocks)
    blocks[6214] = _build_block_lpf_037(factory, blocks)
    blocks[6213] = _build_block_lpf_038(factory, blocks)
    blocks[6212] = _build_block_ab2dq0_039(factory, blocks)
    blocks[6211] = _build_block_ab2dq0_040(factory, blocks)
    blocks[4196] = _build_block_alphabeta2dqpn_041(factory, blocks)
    blocks[6104] = _build_block_lpf_042(factory, blocks)
    blocks[6103] = _build_block_lpf_043(factory, blocks)
    blocks[6102] = _build_block_lpf_044(factory, blocks)
    blocks[6101] = _build_block_lpf_045(factory, blocks)
    blocks[6100] = _build_block_ab2dq0_046(factory, blocks)
    blocks[6099] = _build_block_ab2dq0_047(factory, blocks)
    blocks[4206] = _build_block_alphabeta2dqpn_048(factory, blocks)
    blocks[5802] = _build_block_1_049(factory, blocks)
    blocks[5801] = _build_block_0_050(factory, blocks)
    blocks[5800] = _build_block_0_051(factory, blocks)
    blocks[5799] = _build_block_0_052(factory, blocks)
    blocks[5798] = _build_block_0_053(factory, blocks)
    blocks[5797] = _build_block_0_054(factory, blocks)
    blocks[5796] = _build_block_0_055(factory, blocks)
    blocks[5795] = _build_block_0_056(factory, blocks)
    blocks[5794] = _build_block_0_057(factory, blocks)
    blocks[5793] = _build_block_1_s_058(factory, blocks)
    blocks[5792] = _build_block_1_s_059(factory, blocks)
    blocks[5791] = _build_block_c_060(factory, blocks)
    blocks[5790] = _build_block_c_061(factory, blocks)
    blocks[5789] = _build_block_c_062(factory, blocks)
    blocks[5788] = _build_block_c_063(factory, blocks)
    blocks[5787] = _build_block_c_064(factory, blocks)
    blocks[5786] = _build_block_c_065(factory, blocks)
    blocks[5785] = _build_block_c_066(factory, blocks)
    blocks[5784] = _build_block_c_067(factory, blocks)
    blocks[5783] = _build_block_c_068(factory, blocks)
    blocks[5782] = _build_block_c_069(factory, blocks)
    blocks[5781] = _build_block_c_070(factory, blocks)
    blocks[5780] = _build_block_divisor_071(factory, blocks)
    blocks[5779] = _build_block_divisor_1_072(factory, blocks)
    blocks[5778] = _build_block_divisor_2_073(factory, blocks)
    blocks[5777] = _build_block_k_074(factory, blocks)
    blocks[5776] = _build_block_k_075(factory, blocks)
    blocks[5775] = _build_block_k_076(factory, blocks)
    blocks[5774] = _build_block_k_077(factory, blocks)
    blocks[5773] = _build_block_kp_ki_s_078(factory, blocks)
    blocks[5772] = _build_block_kp_ki_s_079(factory, blocks)
    blocks[5771] = _build_block_mul_080(factory, blocks)
    blocks[5770] = _build_block_mul_081(factory, blocks)
    blocks[5769] = _build_block_mul_082(factory, blocks)
    blocks[5768] = _build_block_mul_083(factory, blocks)
    blocks[5767] = _build_block_mul_084(factory, blocks)
    blocks[5766] = _build_block_mul_085(factory, blocks)
    blocks[5765] = _build_block_multiplier_086(factory, blocks)
    blocks[5764] = _build_block_summation_point_087(factory, blocks)
    blocks[5763] = _build_block_summation_point_1_088(factory, blocks)
    blocks[5762] = _build_block_summation_point_2_089(factory, blocks)
    blocks[5761] = _build_block_summation_point_3_090(factory, blocks)
    blocks[5760] = _build_block_summation_point_4_091(factory, blocks)
    blocks[5759] = _build_block_summation_point_5_092(factory, blocks)
    blocks[5758] = _build_block_dqg_dqs_add_093(factory, blocks)
    blocks[5757] = _build_block_dqg_dqs_add_094(factory, blocks)
    blocks[5756] = _build_block_dqg_dqs_sub_095(factory, blocks)
    blocks[4203] = _build_block_rotor_state_and_internal_voltage_096(factory, blocks)
    blocks[5551] = _build_block_1_097(factory, blocks)
    blocks[5550] = _build_block_0_098(factory, blocks)
    blocks[5549] = _build_block_1_099(factory, blocks)
    blocks[5548] = _build_block_1_1_st_100(factory, blocks)
    blocks[5547] = _build_block_1_1_st_101(factory, blocks)
    blocks[5546] = _build_block_c_102(factory, blocks)
    blocks[5545] = _build_block_c_103(factory, blocks)
    blocks[5544] = _build_block_c_104(factory, blocks)
    blocks[5543] = _build_block_c_105(factory, blocks)
    blocks[5542] = _build_block_c1_c2_106(factory, blocks)
    blocks[5541] = _build_block_k_107(factory, blocks)
    blocks[5540] = _build_block_k_108(factory, blocks)
    blocks[5539] = _build_block_kp_ki_s_109(factory, blocks)
    blocks[5538] = _build_block_kp_ki_s_110(factory, blocks)
    blocks[5537] = _build_block_mul_111(factory, blocks)
    blocks[5536] = _build_block_mul_112(factory, blocks)
    blocks[5535] = _build_block_summation_point_113(factory, blocks)
    blocks[5534] = _build_block_summation_point_1_114(factory, blocks)
    blocks[5533] = _build_block_summation_point_2_115(factory, blocks)
    blocks[5532] = _build_block_summation_point_3_116(factory, blocks)
    blocks[5531] = _build_block_dqg_dqs_sub_117(factory, blocks)
    blocks[5530] = _build_block_lastvalue_118(factory, blocks)
    blocks[5529] = _build_block_lastvalue_119(factory, blocks)
    blocks[4194] = _build_block_gsc_inner_loop_and_internal_voltage_120(factory, blocks)
    blocks[5402] = _build_block_1_k_121(factory, blocks)
    blocks[5401] = _build_block_1_k_122(factory, blocks)
    blocks[5400] = _build_block_1_s_123(factory, blocks)
    blocks[5399] = _build_block_divisor_124(factory, blocks)
    blocks[5398] = _build_block_limit_125(factory, blocks)
    blocks[5397] = _build_block_summation_point_126(factory, blocks)
    blocks[4198] = _build_block_vdc_calc_127(factory, blocks)
    blocks[5335] = _build_block_1_128(factory, blocks)
    blocks[5334] = _build_block_c_129(factory, blocks)
    blocks[5333] = _build_block_c_130(factory, blocks)
    blocks[5332] = _build_block_divisor_131(factory, blocks)
    blocks[5331] = _build_block_divisor_1_132(factory, blocks)
    blocks[5330] = _build_block_k1_k2_133(factory, blocks)
    blocks[5329] = _build_block_mag_134(factory, blocks)
    blocks[5328] = _build_block_summation_point_135(factory, blocks)
    blocks[4202] = _build_block_p_to_ird_ref_136(factory, blocks)
    blocks[5165] = _build_block_1_k_137(factory, blocks)
    blocks[5164] = _build_block_c_138(factory, blocks)
    blocks[5163] = _build_block_frt_139(factory, blocks)
    blocks[5162] = _build_block_k_140(factory, blocks)
    blocks[5161] = _build_block_k1_k2_141(factory, blocks)
    blocks[5160] = _build_block_mag_142(factory, blocks)
    blocks[5159] = _build_block_summation_point_143(factory, blocks)
    blocks[5158] = _build_block_summation_point_1_144(factory, blocks)
    blocks[4201] = _build_block_lv_volt_regulator_145(factory, blocks)
    blocks[4984] = _build_block_1_146(factory, blocks)
    blocks[4983] = _build_block_1_147(factory, blocks)
    blocks[4982] = _build_block_c_148(factory, blocks)
    blocks[4981] = _build_block_c_149(factory, blocks)
    blocks[4980] = _build_block_c_150(factory, blocks)
    blocks[4979] = _build_block_limit_151(factory, blocks)
    blocks[4978] = _build_block_limit_152(factory, blocks)
    blocks[4977] = _build_block_limit_hi_lo_153(factory, blocks)
    blocks[4976] = _build_block_limit_hi_lo_154(factory, blocks)
    blocks[4975] = _build_block_rate_limit_155(factory, blocks)
    blocks[4974] = _build_block_sqrt_156(factory, blocks)
    blocks[4973] = _build_block_sqrt_157(factory, blocks)
    blocks[4972] = _build_block_summation_point_158(factory, blocks)
    blocks[4971] = _build_block_summation_point_1_159(factory, blocks)
    blocks[4970] = _build_block_switch_for_block_diagrams_160(factory, blocks)
    blocks[4969] = _build_block_switch_for_block_diagrams_1_161(factory, blocks)
    blocks[4968] = _build_block_switch_for_block_diagrams_2_162(factory, blocks)
    blocks[4967] = _build_block_x_2_163(factory, blocks)
    blocks[4966] = _build_block_x_2_164(factory, blocks)
    blocks[4965] = _build_block_x_2_165(factory, blocks)
    blocks[4964] = _build_block_x_2_166(factory, blocks)
    blocks[4200] = _build_block_rotor_current_limiter_167(factory, blocks)
    blocks[4814] = _build_block_1_168(factory, blocks)
    blocks[4813] = _build_block_1_169(factory, blocks)
    blocks[4812] = _build_block_c_170(factory, blocks)
    blocks[4811] = _build_block_c_171(factory, blocks)
    blocks[4810] = _build_block_limit_172(factory, blocks)
    blocks[4809] = _build_block_limit_173(factory, blocks)
    blocks[4808] = _build_block_limit_hi_lo_174(factory, blocks)
    blocks[4807] = _build_block_limit_hi_lo_175(factory, blocks)
    blocks[4806] = _build_block_sqrt_176(factory, blocks)
    blocks[4805] = _build_block_sqrt_177(factory, blocks)
    blocks[4804] = _build_block_summation_point_178(factory, blocks)
    blocks[4803] = _build_block_summation_point_1_179(factory, blocks)
    blocks[4802] = _build_block_switch_for_block_diagrams_180(factory, blocks)
    blocks[4801] = _build_block_switch_for_block_diagrams_2_181(factory, blocks)
    blocks[4800] = _build_block_x_2_182(factory, blocks)
    blocks[4799] = _build_block_x_2_183(factory, blocks)
    blocks[4798] = _build_block_x_2_184(factory, blocks)
    blocks[4797] = _build_block_x_2_185(factory, blocks)
    blocks[4199] = _build_block_current_limiter_pos_186(factory, blocks)
    blocks[4695] = _build_block_1_187(factory, blocks)
    blocks[4694] = _build_block_1_k_188(factory, blocks)
    blocks[4693] = _build_block_c_189(factory, blocks)
    blocks[4692] = _build_block_c_190(factory, blocks)
    blocks[4691] = _build_block_kp_ki_s_191(factory, blocks)
    blocks[4690] = _build_block_limit_192(factory, blocks)
    blocks[4689] = _build_block_summation_point_193(factory, blocks)
    blocks[4197] = _build_block_vdc_controller_194(factory, blocks)
    blocks[4490] = _build_block_1_k_195(factory, blocks)
    blocks[4489] = _build_block_c_196(factory, blocks)
    blocks[4488] = _build_block_c_197(factory, blocks)
    blocks[4487] = _build_block_frt_198(factory, blocks)
    blocks[4486] = _build_block_k_199(factory, blocks)
    blocks[4485] = _build_block_k1_k2_200(factory, blocks)
    blocks[4484] = _build_block_limit_201(factory, blocks)
    blocks[4483] = _build_block_mag_202(factory, blocks)
    blocks[4482] = _build_block_summation_point_203(factory, blocks)
    blocks[4481] = _build_block_summation_point_1_204(factory, blocks)
    blocks[4195] = _build_block_lv_volt_regulator_secondary_205(factory, blocks)
    blocks[4439] = _build_block_1_206(factory, blocks)
    blocks[4438] = _build_block_multiplier_2_207(factory, blocks)
    blocks[4437] = _build_block_multiplier_3_208(factory, blocks)
    blocks[4436] = _build_block_multiplier_4_209(factory, blocks)
    blocks[4435] = _build_block_multiplier_5_210(factory, blocks)
    blocks[4434] = _build_block_summation_point_2_211(factory, blocks)
    blocks[4433] = _build_block_summation_point_3_212(factory, blocks)
    blocks[4192] = _build_block_dq_ab_pll_213(factory, blocks)
    blocks[4210] = _build_block_current_meter_1161_214(factory, blocks)
    blocks[4209] = _build_block_current_meter_1162_215(factory, blocks)
    blocks[4208] = _build_block_voltage_meter_1193_216(factory, blocks)
    blocks[4207] = _build_block_voltage_meter_1194_217(factory, blocks)
    blocks[4222] = _build_block_rms_gsc_218(factory, blocks)
    blocks[3966] = _build_block_rms_stator_control_219(factory, blocks)
    blocks[3994] = _build_block_1_220(factory, blocks)
    blocks[3993] = _build_block_multiplier_2_221(factory, blocks)
    blocks[3992] = _build_block_multiplier_3_222(factory, blocks)
    blocks[3991] = _build_block_multiplier_4_223(factory, blocks)
    blocks[3990] = _build_block_multiplier_5_224(factory, blocks)
    blocks[3989] = _build_block_summation_point_2_225(factory, blocks)
    blocks[3988] = _build_block_summation_point_3_226(factory, blocks)
    blocks[3964] = _build_block_dq_ab_pll_227(factory, blocks)
    blocks[3965] = _build_block_interconnection_gsc_228(factory, blocks)
    blocks[3977] = _build_block_rms_stator_229(factory, blocks)
    blocks[3856] = _build_block_dgs_passive_branch_rms_shell_230(factory, blocks)
    blocks[3857] = _build_block__231(factory, blocks)
    blocks[3740] = _build_block_dgs_passive_branch_rms_shell_232(factory, blocks)
    blocks[3741] = _build_block__233(factory, blocks)
    blocks[3624] = _build_block_dgs_passive_branch_rms_shell_234(factory, blocks)
    blocks[3625] = _build_block__235(factory, blocks)
    blocks[3508] = _build_block_dgs_passive_branch_rms_shell_236(factory, blocks)
    blocks[3509] = _build_block__237(factory, blocks)
    blocks[3392] = _build_block_dgs_passive_branch_rms_shell_238(factory, blocks)
    blocks[3393] = _build_block__239(factory, blocks)
    blocks[3276] = _build_block_dgs_passive_branch_rms_shell_240(factory, blocks)
    blocks[3277] = _build_block__241(factory, blocks)
    blocks[3119] = _build_block__242(factory, blocks)
    blocks[3120] = _build_block__243(factory, blocks)
    blocks[2962] = _build_block__244(factory, blocks)
    blocks[2963] = _build_block__245(factory, blocks)
    blocks[2805] = _build_block__246(factory, blocks)
    blocks[2806] = _build_block__247(factory, blocks)
    blocks[2648] = _build_block__248(factory, blocks)
    blocks[2649] = _build_block__249(factory, blocks)
    blocks[2532] = _build_block_dgs_passive_branch_rms_shell_250(factory, blocks)
    blocks[2533] = _build_block__251(factory, blocks)
    blocks[2416] = _build_block_dgs_passive_branch_rms_shell_252(factory, blocks)
    blocks[2417] = _build_block__253(factory, blocks)
    blocks[2377] = _build_block_dgs_ideal_ac_connector_rms_shell_254(factory, blocks)
    blocks[2379] = _build_block__255(factory, blocks)
    blocks[2368] = _build_block_dgs_elmlod_general_load_256(factory, blocks)
    blocks[2351] = _build_block_dgs_elmlod_load1_257(factory, blocks)
    blocks[2247] = _build_block_voltage_source_equations_258(factory, blocks)
    blocks[2248] = _build_block_voltage_source_259(factory, blocks)
    blocks[2242] = _build_block__260(factory, blocks)
    blocks[2218] = _build_block__261(factory, blocks)
    blocks[2194] = _build_block__262(factory, blocks)
    blocks[2189] = _build_block__263(factory, blocks)
    blocks[2188] = _build_block__264(factory, blocks)
    blocks[2183] = _build_block__265(factory, blocks)
    blocks[2182] = _build_block__266(factory, blocks)
    blocks[2177] = _build_block__267(factory, blocks)
    blocks[2176] = _build_block__268(factory, blocks)
    blocks[2171] = _build_block__269(factory, blocks)
    blocks[2170] = _build_block__270(factory, blocks)
    blocks[2165] = _build_block__271(factory, blocks)
    blocks[2164] = _build_block__272(factory, blocks)
    blocks[2159] = _build_block__273(factory, blocks)
    blocks[2158] = _build_block__274(factory, blocks)
    blocks[2153] = _build_block__275(factory, blocks)
    blocks[2152] = _build_block__276(factory, blocks)
    blocks[2147] = _build_block__277(factory, blocks)
    blocks[2146] = _build_block__278(factory, blocks)
    blocks[2141] = _build_block__279(factory, blocks)
    blocks[2140] = _build_block__280(factory, blocks)
    blocks[2135] = _build_block__281(factory, blocks)
    blocks[2134] = _build_block__282(factory, blocks)
    blocks[2129] = _build_block__283(factory, blocks)
    blocks[2128] = _build_block__284(factory, blocks)
    blocks[2123] = _build_block__285(factory, blocks)
    blocks[2122] = _build_block__286(factory, blocks)
    blocks[2117] = _build_block__287(factory, blocks)
    blocks[2116] = _build_block__288(factory, blocks)
    blocks[2111] = _build_block__289(factory, blocks)
    blocks[2110] = _build_block_dgs_elmlod_general_load_290(factory, blocks)
    blocks[2092] = _build_block__291(factory, blocks)
    blocks[2091] = _build_block_dgs_elmlod_load1_292(factory, blocks)
    blocks[2073] = _build_block__293(factory, blocks)
    blocks[2072] = _build_block__294(factory, blocks)
    blocks[2071] = _build_block__295(factory, blocks)
    blocks[2070] = _build_block_dgs_shunt_rms_shell_296(factory, blocks)
    blocks[2046] = _build_block__297(factory, blocks)
    blocks[2045] = _build_block_dgs_shunt_rms_shell_298(factory, blocks)
    blocks[2021] = _build_block__299(factory, blocks)
    blocks[1933] = _build_block_voltage_source_equations_300(factory, blocks)
    blocks[1934] = _build_block_dgs_external_grid_rms_shell_301(factory, blocks)
    blocks[1928] = _build_block__302(factory, blocks)
    blocks[1927] = _build_block__303(factory, blocks)
    blocks[1926] = _build_block__304(factory, blocks)
    blocks[1925] = _build_block__305(factory, blocks)
    blocks[1924] = _build_block__306(factory, blocks)
    blocks[1923] = _build_block__307(factory, blocks)
    blocks[1922] = _build_block__308(factory, blocks)
    blocks[1921] = _build_block__309(factory, blocks)
    blocks[1920] = _build_block__310(factory, blocks)
    blocks[1919] = _build_block__311(factory, blocks)
    blocks[1918] = _build_block__312(factory, blocks)
    blocks[1766] = _build_block__313(factory, blocks)
    blocks[1767] = _build_block_rms_trafo_template_314(factory, blocks)
    blocks[1757] = _build_block__315(factory, blocks)
    blocks[1605] = _build_block__316(factory, blocks)
    blocks[1606] = _build_block_rms_trafo_template_317(factory, blocks)
    blocks[1596] = _build_block__318(factory, blocks)
    blocks[1444] = _build_block__319(factory, blocks)
    blocks[1445] = _build_block_rms_trafo_template_320(factory, blocks)
    blocks[1435] = _build_block__321(factory, blocks)
    blocks[1283] = _build_block__322(factory, blocks)
    blocks[1284] = _build_block_rms_trafo_template_323(factory, blocks)
    blocks[1274] = _build_block__324(factory, blocks)
    blocks[1160] = _build_block_dgs_passive_branch_rms_shell_325(factory, blocks)
    blocks[1161] = _build_block_dgs_passive_branch_rms_shell_326(factory, blocks)
    blocks[1151] = _build_block__327(factory, blocks)
    blocks[1037] = _build_block_dgs_passive_branch_rms_shell_328(factory, blocks)
    blocks[1038] = _build_block_dgs_passive_branch_rms_shell_329(factory, blocks)
    blocks[1028] = _build_block__330(factory, blocks)
    blocks[914] = _build_block_dgs_passive_branch_rms_shell_331(factory, blocks)
    blocks[915] = _build_block_dgs_passive_branch_rms_shell_332(factory, blocks)
    blocks[905] = _build_block__333(factory, blocks)
    blocks[791] = _build_block_dgs_passive_branch_rms_shell_334(factory, blocks)
    blocks[792] = _build_block_dgs_passive_branch_rms_shell_335(factory, blocks)
    blocks[782] = _build_block__336(factory, blocks)
    blocks[668] = _build_block_dgs_passive_branch_rms_shell_337(factory, blocks)
    blocks[669] = _build_block_dgs_passive_branch_rms_shell_338(factory, blocks)
    blocks[659] = _build_block__339(factory, blocks)
    blocks[545] = _build_block_dgs_passive_branch_rms_shell_340(factory, blocks)
    blocks[546] = _build_block_dgs_passive_branch_rms_shell_341(factory, blocks)
    blocks[536] = _build_block__342(factory, blocks)
    blocks[422] = _build_block_dgs_passive_branch_rms_shell_343(factory, blocks)
    blocks[423] = _build_block_dgs_passive_branch_rms_shell_344(factory, blocks)
    blocks[413] = _build_block__345(factory, blocks)
    blocks[299] = _build_block_dgs_passive_branch_rms_shell_346(factory, blocks)
    blocks[300] = _build_block_dgs_passive_branch_rms_shell_347(factory, blocks)
    blocks[290] = _build_block__348(factory, blocks)
    blocks[176] = _build_block_dgs_passive_branch_rms_shell_349(factory, blocks)
    blocks[177] = _build_block_dgs_passive_branch_rms_shell_350(factory, blocks)
    blocks[167] = _build_block__351(factory, blocks)
    blocks[53] = _build_block_dgs_passive_branch_rms_shell_352(factory, blocks)
    blocks[54] = _build_block_dgs_passive_branch_rms_shell_353(factory, blocks)
    blocks[44] = _build_block__354(factory, blocks)
    blocks[10] = _build_block_dgs_ideal_ac_connector_rms_shell_355(factory, blocks)
    blocks[12] = _build_block_dgs_ideal_ac_connector_rms_shell_356(factory, blocks)
    blocks[1] = _build_block__357(factory, blocks)
    return blocks


def build_dfig_grid() -> MultiCircuit:
    """Build the original network and RMS model entirely from Python objects.

    :return: Circuit ready for native export and further initialization work.
    """
    grid: MultiCircuit = MultiCircuit(name='DFIG RMS from Python', Sbase=100.0, fbase=60.0)
    grid.comments = 'DFIG RMS: uk=10 %, Pcu=0 kW defaults for GSC/Stator; native initialization retained.'
    _build_variables(grid.var_factory)
    blocks: dict[int, Block] = _build_models(grid.var_factory)
    _normalize_editor_symbols(grid.var_factory, blocks)
    # Create each physical device and reusable template before wiring pointers.
    scenario_00: dev.StochasticScenario = dev.StochasticScenario(idtag='deterministic')
    scenario_00.disable_auto_updates()
    rms_model_template_00: dev.RmsModelTemplate = dev.RmsModelTemplate(idtag='1a65780795534f0e9ac74a9cdb793447')
    rms_model_template_00.disable_auto_updates()
    rms_model_template_01: dev.RmsModelTemplate = dev.RmsModelTemplate(idtag='cf281a2f41594637a513273da1a90386')
    rms_model_template_01.disable_auto_updates()
    rms_model_template_02: dev.RmsModelTemplate = dev.RmsModelTemplate(idtag='779de6e2f3974f2f8bec6e180faf8861')
    rms_model_template_02.disable_auto_updates()
    rms_model_template_03: dev.RmsModelTemplate = dev.RmsModelTemplate(idtag='b2a612a64d8f4cb9b8c9951179c9ea0a')
    rms_model_template_03.disable_auto_updates()
    rms_model_template_04: dev.RmsModelTemplate = dev.RmsModelTemplate(idtag='a2cf0cfe78dd403681d27e776308d2b9')
    rms_model_template_04.disable_auto_updates()
    rms_model_template_05: dev.RmsModelTemplate = dev.RmsModelTemplate(idtag='6d32349b006f46d7bf140505a3ad2fd7')
    rms_model_template_05.disable_auto_updates()
    rms_model_template_06: dev.RmsModelTemplate = dev.RmsModelTemplate(idtag='a3a6efc3357347de959cd169c5fe4ecf')
    rms_model_template_06.disable_auto_updates()
    rms_model_template_07: dev.RmsModelTemplate = dev.RmsModelTemplate(idtag='ad3b02dacae14744a65dea6fc40eabd2')
    rms_model_template_07.disable_auto_updates()
    rms_model_template_08: dev.RmsModelTemplate = dev.RmsModelTemplate(idtag='80cab7a9683849ce97575cd636c740ba')
    rms_model_template_08.disable_auto_updates()
    rms_model_template_09: dev.RmsModelTemplate = dev.RmsModelTemplate(idtag='d37ba861e10c4da2ab67fd9434368686')
    rms_model_template_09.disable_auto_updates()
    rms_model_template_10: dev.RmsModelTemplate = dev.RmsModelTemplate(idtag='787aa990ec9248e197ae27e1fbf4f3a6')
    rms_model_template_10.disable_auto_updates()
    rms_model_template_11: dev.RmsModelTemplate = dev.RmsModelTemplate(idtag='117bab9caaa043d48aa3514e831dc367')
    rms_model_template_11.disable_auto_updates()
    rms_model_template_12: dev.RmsModelTemplate = dev.RmsModelTemplate(idtag='3cae5bb7ead548fb881f2879b515fba5')
    rms_model_template_12.disable_auto_updates()
    rms_model_template_13: dev.RmsModelTemplate = dev.RmsModelTemplate(idtag='19e7b512b6c54014a67ea08e738724d3')
    rms_model_template_13.disable_auto_updates()
    rms_model_template_14: dev.RmsModelTemplate = dev.RmsModelTemplate(idtag='ce7205c7bc624647b2a1e07c82bf1ab0')
    rms_model_template_14.disable_auto_updates()
    rms_model_template_15: dev.RmsModelTemplate = dev.RmsModelTemplate(idtag='8017e94e191e41198debef27394cc11d')
    rms_model_template_15.disable_auto_updates()
    rms_model_template_16: dev.RmsModelTemplate = dev.RmsModelTemplate(idtag='ab7f009eb00645db9085db10b3891257')
    rms_model_template_16.disable_auto_updates()
    rms_model_template_17: dev.RmsModelTemplate = dev.RmsModelTemplate(idtag='b893123cf654450b938bda583d0b06b2')
    rms_model_template_17.disable_auto_updates()
    rms_model_template_18: dev.RmsModelTemplate = dev.RmsModelTemplate(idtag='f9888edde68943df83d29c06f002ae5e')
    rms_model_template_18.disable_auto_updates()
    rms_model_template_19: dev.RmsModelTemplate = dev.RmsModelTemplate(idtag='fee033c7d6c34792a5f9cf9f63f473f6')
    rms_model_template_19.disable_auto_updates()
    rms_model_template_20: dev.RmsModelTemplate = dev.RmsModelTemplate(idtag='525f19971b7e48e1b31d714d9a5b169d')
    rms_model_template_20.disable_auto_updates()
    rms_model_template_21: dev.RmsModelTemplate = dev.RmsModelTemplate(idtag='1a39885a9ecb4b5889fea96456f6d2f2')
    rms_model_template_21.disable_auto_updates()
    bus_00: dev.Bus = dev.Bus(idtag='981')
    bus_00.disable_auto_updates()
    bus_01: dev.Bus = dev.Bus(idtag='982')
    bus_01.disable_auto_updates()
    bus_02: dev.Bus = dev.Bus(idtag='983')
    bus_02.disable_auto_updates()
    bus_03: dev.Bus = dev.Bus(idtag='984')
    bus_03.disable_auto_updates()
    bus_04: dev.Bus = dev.Bus(idtag='985')
    bus_04.disable_auto_updates()
    bus_05: dev.Bus = dev.Bus(idtag='986')
    bus_05.disable_auto_updates()
    bus_06: dev.Bus = dev.Bus(idtag='987')
    bus_06.disable_auto_updates()
    bus_07: dev.Bus = dev.Bus(idtag='988')
    bus_07.disable_auto_updates()
    bus_08: dev.Bus = dev.Bus(idtag='989')
    bus_08.disable_auto_updates()
    bus_09: dev.Bus = dev.Bus(idtag='990')
    bus_09.disable_auto_updates()
    bus_10: dev.Bus = dev.Bus(idtag='991')
    bus_10.disable_auto_updates()
    bus_11: dev.Bus = dev.Bus(idtag='992')
    bus_11.disable_auto_updates()
    bus_12: dev.Bus = dev.Bus(idtag='993')
    bus_12.disable_auto_updates()
    bus_13: dev.Bus = dev.Bus(idtag='998:internal')
    bus_13.disable_auto_updates()
    load_00: dev.Load = dev.Load(idtag='973')
    load_00.disable_auto_updates()
    load_01: dev.Load = dev.Load(idtag='974')
    load_01.disable_auto_updates()
    static_generator_00: dev.StaticGenerator = dev.StaticGenerator(idtag='965')
    static_generator_00.disable_auto_updates()
    static_generator_01: dev.StaticGenerator = dev.StaticGenerator(idtag='966')
    static_generator_01.disable_auto_updates()
    shunt_00: dev.Shunt = dev.Shunt(idtag='976')
    shunt_00.disable_auto_updates()
    shunt_01: dev.Shunt = dev.Shunt(idtag='977')
    shunt_01.disable_auto_updates()
    external_grid_00: dev.ExternalGrid = dev.ExternalGrid(idtag='998')
    external_grid_00.disable_auto_updates()
    sequence_line_types_00: dev.SequenceLineType = dev.SequenceLineType(idtag='a386d7030ae34d4b9c04aad40d8cd3a3')
    sequence_line_types_00.disable_auto_updates()
    sequence_line_types_01: dev.SequenceLineType = dev.SequenceLineType(idtag='7c7113695b29409e96f52810e5d649ef')
    sequence_line_types_01.disable_auto_updates()
    transformer_types_00: dev.TransformerType = dev.TransformerType(idtag='269dfba226e646fc8d7d78e1c3324b64')
    transformer_types_00.disable_auto_updates()
    transformer_types_01: dev.TransformerType = dev.TransformerType(idtag='41ccd9b5e4384aa38cdc7a3fb7963b48')
    transformer_types_01.disable_auto_updates()
    transformer_types_02: dev.TransformerType = dev.TransformerType(idtag='278b9d99259d446498c5ef2ea6ca2046')
    transformer_types_02.disable_auto_updates()
    transformer2w_00: dev.Transformer2W = dev.Transformer2W(idtag='994')
    transformer2w_00.disable_auto_updates()
    transformer2w_01: dev.Transformer2W = dev.Transformer2W(idtag='995')
    transformer2w_01.disable_auto_updates()
    transformer2w_02: dev.Transformer2W = dev.Transformer2W(idtag='996')
    transformer2w_02.disable_auto_updates()
    transformer2w_03: dev.Transformer2W = dev.Transformer2W(idtag='997')
    transformer2w_03.disable_auto_updates()
    line_00: dev.Line = dev.Line(idtag='967')
    line_00.disable_auto_updates()
    line_01: dev.Line = dev.Line(idtag='968')
    line_01.disable_auto_updates()
    line_02: dev.Line = dev.Line(idtag='969')
    line_02.disable_auto_updates()
    line_03: dev.Line = dev.Line(idtag='970')
    line_03.disable_auto_updates()
    line_04: dev.Line = dev.Line(idtag='971')
    line_04.disable_auto_updates()
    line_05: dev.Line = dev.Line(idtag='972')
    line_05.disable_auto_updates()
    series_reactance_00: dev.SeriesReactance = dev.SeriesReactance(idtag='998:impedance')
    series_reactance_00.disable_auto_updates()
    series_reactance_01: dev.SeriesReactance = dev.SeriesReactance(idtag='978')
    series_reactance_01.disable_auto_updates()
    series_reactance_02: dev.SeriesReactance = dev.SeriesReactance(idtag='979')
    series_reactance_02.disable_auto_updates()
    series_reactance_03: dev.SeriesReactance = dev.SeriesReactance(idtag='980')
    series_reactance_03.disable_auto_updates()
    switch_00: dev.Switch = dev.Switch(idtag='948')
    switch_00.disable_auto_updates()
    # scenario: Deterministic
    scenario_00.name = 'Deterministic'
    # rms_model_template: DGS passive branch RMS shell
    rms_model_template_00.name = 'DGS passive branch RMS shell'
    rms_model_template_00.comment = 'AC line RMS pi-equivalent model'
    rms_model_template_00.tpe = enums.DeviceType.LineDevice
    rms_model_template_00.block = blocks[6930]
    # rms_model_template: DGS passive branch RMS shell
    rms_model_template_01.name = 'DGS passive branch RMS shell'
    rms_model_template_01.comment = 'AC line RMS pi-equivalent model'
    rms_model_template_01.tpe = enums.DeviceType.LineDevice
    rms_model_template_01.block = blocks[6814]
    # rms_model_template: RMS / GSC
    rms_model_template_02.name = 'RMS / GSC'
    rms_model_template_02.comment = 'PowerFactory DGS composite 947; device 965'
    rms_model_template_02.tpe = enums.DeviceType.StaticGeneratorDevice
    rms_model_template_02.block = blocks[4222]
    # rms_model_template: RMS / Stator
    rms_model_template_03.name = 'RMS / Stator'
    rms_model_template_03.comment = 'PowerFactory DGS composite 947; device 966'
    rms_model_template_03.tpe = enums.DeviceType.StaticGeneratorDevice
    rms_model_template_03.block = blocks[3977]
    # rms_model_template: DGS passive branch RMS shell
    rms_model_template_04.name = 'DGS passive branch RMS shell'
    rms_model_template_04.comment = 'AC line RMS pi-equivalent model'
    rms_model_template_04.tpe = enums.DeviceType.LineDevice
    rms_model_template_04.block = blocks[3857]
    # rms_model_template: DGS passive branch RMS shell
    rms_model_template_05.name = 'DGS passive branch RMS shell'
    rms_model_template_05.comment = 'AC line RMS pi-equivalent model'
    rms_model_template_05.tpe = enums.DeviceType.LineDevice
    rms_model_template_05.block = blocks[3741]
    # rms_model_template: DGS passive branch RMS shell
    rms_model_template_06.name = 'DGS passive branch RMS shell'
    rms_model_template_06.comment = 'AC line RMS pi-equivalent model'
    rms_model_template_06.tpe = enums.DeviceType.LineDevice
    rms_model_template_06.block = blocks[3625]
    # rms_model_template: DGS passive branch RMS shell
    rms_model_template_07.name = 'DGS passive branch RMS shell'
    rms_model_template_07.comment = 'AC line RMS pi-equivalent model'
    rms_model_template_07.tpe = enums.DeviceType.LineDevice
    rms_model_template_07.block = blocks[3509]
    # rms_model_template: DGS passive branch RMS shell
    rms_model_template_08.name = 'DGS passive branch RMS shell'
    rms_model_template_08.comment = 'AC line RMS pi-equivalent model'
    rms_model_template_08.tpe = enums.DeviceType.LineDevice
    rms_model_template_08.block = blocks[3393]
    # rms_model_template: DGS passive branch RMS shell
    rms_model_template_09.name = 'DGS passive branch RMS shell'
    rms_model_template_09.comment = 'AC line RMS pi-equivalent model'
    rms_model_template_09.tpe = enums.DeviceType.LineDevice
    rms_model_template_09.block = blocks[3277]
    # rms_model_template: rms_trafo_template
    rms_model_template_10.name = 'rms_trafo_template'
    rms_model_template_10.tpe = enums.DeviceType.Transformer2WDevice
    rms_model_template_10.block = blocks[3120]
    # rms_model_template: rms_trafo_template
    rms_model_template_11.name = 'rms_trafo_template'
    rms_model_template_11.tpe = enums.DeviceType.Transformer2WDevice
    rms_model_template_11.block = blocks[2963]
    # rms_model_template: rms_trafo_template
    rms_model_template_12.name = 'rms_trafo_template'
    rms_model_template_12.tpe = enums.DeviceType.Transformer2WDevice
    rms_model_template_12.block = blocks[2806]
    # rms_model_template: rms_trafo_template
    rms_model_template_13.name = 'rms_trafo_template'
    rms_model_template_13.tpe = enums.DeviceType.Transformer2WDevice
    rms_model_template_13.block = blocks[2649]
    # rms_model_template: DGS passive branch RMS shell
    rms_model_template_14.name = 'DGS passive branch RMS shell'
    rms_model_template_14.comment = 'AC line RMS pi-equivalent model'
    rms_model_template_14.tpe = enums.DeviceType.LineDevice
    rms_model_template_14.block = blocks[2533]
    # rms_model_template: DGS passive branch RMS shell
    rms_model_template_15.name = 'DGS passive branch RMS shell'
    rms_model_template_15.comment = 'AC line RMS pi-equivalent model'
    rms_model_template_15.tpe = enums.DeviceType.LineDevice
    rms_model_template_15.block = blocks[2417]
    # rms_model_template: DGS ideal AC connector RMS shell
    rms_model_template_16.name = 'DGS ideal AC connector RMS shell'
    rms_model_template_16.comment = 'Ideal AC connector RMS model'
    rms_model_template_16.tpe = enums.DeviceType.LineDevice
    rms_model_template_16.block = blocks[2379]
    # rms_model_template: DGS ElmLod General Load
    rms_model_template_17.name = 'DGS ElmLod General Load'
    rms_model_template_17.tpe = enums.DeviceType.LoadDevice
    rms_model_template_17.block = blocks[2368]
    # rms_model_template: DGS ElmLod Load1
    rms_model_template_18.name = 'DGS ElmLod Load1'
    rms_model_template_18.tpe = enums.DeviceType.LoadDevice
    rms_model_template_18.block = blocks[2351]
    # rms_model_template: DGS external grid RMS shell
    rms_model_template_19.name = 'DGS external grid RMS shell'
    rms_model_template_19.tpe = enums.DeviceType.GeneratorDevice
    rms_model_template_19.block = blocks[2248]
    # rms_model_template: DGS shunt RMS shell
    rms_model_template_20.name = 'DGS shunt RMS shell'
    rms_model_template_20.comment = 'Shunt RMS constant-admittance polar model'
    rms_model_template_20.tpe = enums.DeviceType.ShuntDevice
    rms_model_template_20.block = blocks[2242]
    # rms_model_template: DGS shunt RMS shell
    rms_model_template_21.name = 'DGS shunt RMS shell'
    rms_model_template_21.comment = 'Shunt RMS constant-admittance polar model'
    rms_model_template_21.tpe = enums.DeviceType.ShuntDevice
    rms_model_template_21.block = blocks[2218]
    # bus: BUS1
    bus_00.name = 'BUS1'
    bus_00.rms_model = blocks[2194]
    bus_00.emt_model = blocks[2189]
    bus_00.Vnom = 120.0
    bus_00.Vm0 = 1.01693175928485
    bus_00.Va0 = 0.009972513073351003
    bus_00.x = 623.4375
    bus_00.y = -437.5
    # bus: BUS2
    bus_01.name = 'BUS2'
    bus_01.rms_model = blocks[2188]
    bus_01.emt_model = blocks[2183]
    bus_01.Vnom = 120.0
    bus_01.Vm0 = 1.00000000006445
    bus_01.Va0 = 3.145869823225648e-11
    bus_01.x = 667.1875
    bus_01.y = -809.375
    # bus: BUS3
    bus_02.name = 'BUS3'
    bus_02.rms_model = blocks[2182]
    bus_02.emt_model = blocks[2177]
    bus_02.Vnom = 120.0
    bus_02.Vm0 = 0.97937067157435
    bus_02.Va0 = -0.025671292921913034
    bus_02.x = 710.9375
    bus_02.y = -656.25
    # bus: BUS4
    bus_03.name = 'BUS4'
    bus_03.rms_model = blocks[2176]
    bus_03.emt_model = blocks[2171]
    bus_03.Vnom = 120.0
    bus_03.Vm0 = 0.96793730327798
    bus_03.Va0 = -0.03494417614306389
    bus_03.x = 809.375
    bus_03.y = -721.875
    # bus: BUS5
    bus_04.name = 'BUS5'
    bus_04.rms_model = blocks[2170]
    bus_04.emt_model = blocks[2165]
    bus_04.Vnom = 25.0
    bus_04.Vm0 = 0.92018875647105
    bus_04.Va0 = -0.6532682713104834
    bus_04.x = 731.682
    bus_04.y = -458.39585
    # bus: BUS7
    bus_05.name = 'BUS7'
    bus_05.rms_model = blocks[2164]
    bus_05.emt_model = blocks[2159]
    bus_05.Vnom = 25.0
    bus_05.Vm0 = 0.90781044022963
    bus_05.Va0 = -0.6652144151526352
    bus_05.x = 853.125
    bus_05.y = -612.5
    # bus: CollectorGrid
    bus_06.name = 'CollectorGrid'
    bus_06.rms_model = blocks[2158]
    bus_06.emt_model = blocks[2153]
    bus_06.Vnom = 66.0
    bus_06.Vm0 = 1.04549121186444
    bus_06.Va0 = -0.46931646189607473
    bus_06.x = 459.375
    bus_06.y = -831.25
    # bus: DFIG_GSC_Bus
    bus_07.name = 'DFIG_GSC_Bus'
    bus_07.rms_model = blocks[2152]
    bus_07.emt_model = blocks[2147]
    bus_07.graphic_type = enums.BusGraphicType.Connectivity
    bus_07.Vnom = 0.575
    bus_07.Vm0 = 1.05150908964766
    bus_07.Va0 = 0.08912516873838701
    bus_07.x = 459.375
    bus_07.y = -350.0
    # bus: DFIG_Stator__Bus
    bus_08.name = 'DFIG_Stator__Bus'
    bus_08.rms_model = blocks[2146]
    bus_08.emt_model = blocks[2141]
    bus_08.graphic_type = enums.BusGraphicType.Connectivity
    bus_08.Vnom = 0.575
    bus_08.Vm0 = 1.05341845502701
    bus_08.Va0 = 0.10878010590080957
    bus_08.x = 590.625
    bus_08.y = -328.125
    # bus: LV
    bus_09.name = 'LV'
    bus_09.rms_model = blocks[2140]
    bus_09.emt_model = blocks[2135]
    bus_09.Vnom = 0.575
    bus_09.Vm0 = 1.05147715202889
    bus_09.Va0 = 0.07284448855117635
    bus_09.x = 525.0
    bus_09.y = -612.5
    # bus: MV
    bus_10.name = 'MV'
    bus_10.rms_model = blocks[2134]
    bus_10.emt_model = blocks[2129]
    bus_10.Vnom = 66.0
    bus_10.Vm0 = 1.04671142420326
    bus_10.Va0 = -0.4687366010361677
    bus_10.x = 459.375
    bus_10.y = -743.75
    # bus: POI
    bus_11.name = 'POI'
    bus_11.rms_model = blocks[2128]
    bus_11.emt_model = blocks[2123]
    bus_11.Vnom = 120.0
    bus_11.Vm0 = 1.0169317593142
    bus_11.Va0 = 0.009972513057150858
    bus_11.x = 459.375
    bus_11.y = -940.625
    # bus: SeriesReactor
    bus_12.name = 'SeriesReactor'
    bus_12.rms_model = blocks[2122]
    bus_12.emt_model = blocks[2117]
    bus_12.Vnom = 0.575
    bus_12.Vm0 = 1.05147723564495
    bus_12.Va0 = 0.07284457288829388
    bus_12.x = 525.0
    bus_12.y = -481.25
    # bus: AC Voltage Source internal
    bus_13.name = 'AC Voltage Source internal'
    bus_13.rms_model = blocks[2116]
    bus_13.emt_model = blocks[2111]
    bus_13.is_slack = True
    bus_13.Vnom = 120.0
    # load: General Load
    load_00.name = 'General Load'
    load_00.rms_model = blocks[2110]
    load_00.emt_model = blocks[2092]
    load_00.P = 30.0
    load_00.Pa = 10.0
    load_00.Pb = 10.0
    load_00.Pc = 10.0
    load_00.Q = 15.0
    load_00.Qa = 5.0
    load_00.Qb = 5.0
    load_00.Qc = 5.0
    # load: Load1
    load_01.name = 'Load1'
    load_01.rms_model = blocks[2091]
    load_01.emt_model = blocks[2073]
    load_01.P = 30.0
    load_01.Pa = 10.0
    load_01.Pb = 10.0
    load_01.Pc = 10.0
    load_01.Q = 15.0
    load_01.Qa = 5.0
    load_01.Qb = 5.0
    load_01.Qc = 5.0
    # static_generator: GSC
    static_generator_00.name = 'GSC'
    static_generator_00.rms_model = blocks[4222]
    static_generator_00.emt_model = blocks[2072]
    static_generator_00.conn = enums.ShuntConnectionType.FloatingStar
    static_generator_00.P = 3.33333192225439
    static_generator_00.Q = 4.1764853997428e-07
    static_generator_00.Snom = 167.0
    # static_generator: Stator
    static_generator_01.name = 'Stator'
    static_generator_01.rms_model = blocks[3977]
    static_generator_01.emt_model = blocks[2071]
    static_generator_01.conn = enums.ShuntConnectionType.FloatingStar
    static_generator_01.P = 6.66666322957723
    static_generator_01.Q = 9.53664354449065e-07
    static_generator_01.Snom = 167.0
    # shunt: Filter1
    shunt_00.name = 'Filter1'
    shunt_00.rms_model = blocks[2070]
    shunt_00.emt_model = blocks[2046]
    shunt_00.conn = enums.ShuntConnectionType.FloatingStar
    shunt_00.G = 4.6912135216268704e-08
    shunt_00.Ga = 1.56373784054229e-08
    shunt_00.Gb = 1.56373784054229e-08
    shunt_00.Gc = 1.56373784054229e-08
    shunt_00.B = 3.376948999998871
    shunt_00.Ba = 1.1256496666662903
    shunt_00.Bb = 1.1256496666662903
    shunt_00.Bc = 1.1256496666662903
    shunt_00.ysh.parse(dict((('size', 4), ('values_r', list((list((3.12747568108458e-08, -1.56373784054229e-08, -1.56373784054229e-08, -1.56373784054229e-08)), list((-1.56373784054229e-08, 3.12747568108458e-08, -1.56373784054229e-08, -1.56373784054229e-08)), list((-1.56373784054229e-08, -1.56373784054229e-08, 3.12747568108458e-08, -1.56373784054229e-08)), list((-1.56373784054229e-08, -1.56373784054229e-08, -1.56373784054229e-08, 3.12747568108458e-08))))), ('values_i', list((list((2.2512993333325806, -1.1256496666662903, -1.1256496666662903, -1.1256496666662903)), list((-1.1256496666662903, 2.2512993333325806, -1.1256496666662903, -1.1256496666662903)), list((-1.1256496666662903, -1.1256496666662903, 2.2512993333325806, -1.1256496666662903)), list((-1.1256496666662903, -1.1256496666662903, -1.1256496666662903, 2.2512993333325806))))), ('phase_n', False), ('phase_a', True), ('phase_b', True), ('phase_c', True))))
    # shunt: Filter2
    shunt_01.name = 'Filter2'
    shunt_01.rms_model = blocks[2045]
    shunt_01.emt_model = blocks[2021]
    shunt_01.conn = enums.ShuntConnectionType.FloatingStar
    shunt_01.G = 5.703723510331312e-09
    shunt_01.Ga = 1.9012411701104373e-09
    shunt_01.Gb = 1.9012411701104373e-09
    shunt_01.Gc = 1.9012411701104373e-09
    shunt_01.B = 3.375479999999932
    shunt_01.Ba = 1.1251599999999773
    shunt_01.Bb = 1.1251599999999773
    shunt_01.Bc = 1.1251599999999773
    shunt_01.ysh.parse(dict((('size', 4), ('values_r', list((list((3.8024823402208746e-09, -1.9012411701104373e-09, -1.9012411701104373e-09, -1.9012411701104373e-09)), list((-1.9012411701104373e-09, 3.8024823402208746e-09, -1.9012411701104373e-09, -1.9012411701104373e-09)), list((-1.9012411701104373e-09, -1.9012411701104373e-09, 3.8024823402208746e-09, -1.9012411701104373e-09)), list((-1.9012411701104373e-09, -1.9012411701104373e-09, -1.9012411701104373e-09, 3.8024823402208746e-09))))), ('values_i', list((list((2.2503199999999546, -1.1251599999999773, -1.1251599999999773, -1.1251599999999773)), list((-1.1251599999999773, 2.2503199999999546, -1.1251599999999773, -1.1251599999999773)), list((-1.1251599999999773, -1.1251599999999773, 2.2503199999999546, -1.1251599999999773)), list((-1.1251599999999773, -1.1251599999999773, -1.1251599999999773, 2.2503199999999546))))), ('phase_n', False), ('phase_a', True), ('phase_b', True), ('phase_c', True))))
    # external_grid: AC Voltage Source
    external_grid_00.name = 'AC Voltage Source'
    external_grid_00.rms_model = blocks[1934]
    external_grid_00.emt_model = blocks[1928]
    external_grid_00.mode = enums.ExternalGridMode.VD
    # sequence_line_types: TransmissionLine
    sequence_line_types_00.name = 'TransmissionLine'
    sequence_line_types_00.rms_model = blocks[1927]
    sequence_line_types_00.emt_model = blocks[1926]
    sequence_line_types_00.Imax = 0.360843
    sequence_line_types_00.Vnom = 120.0
    sequence_line_types_00.R = 0.127
    sequence_line_types_00.X = 0.4794
    sequence_line_types_00.B = 3.4788
    sequence_line_types_00.R0 = 0.3125
    sequence_line_types_00.X0 = 1.6621
    sequence_line_types_00.B0 = 1.8166
    sequence_line_types_00.Cnf = 0.0
    sequence_line_types_00.Cnf0 = 0.0
    # sequence_line_types: CollectorGrid
    sequence_line_types_01.name = 'CollectorGrid'
    sequence_line_types_01.rms_model = blocks[1925]
    sequence_line_types_01.emt_model = blocks[1924]
    sequence_line_types_01.Imax = 0.65608
    sequence_line_types_01.Vnom = 66.0
    sequence_line_types_01.R = 0.1265
    sequence_line_types_01.X = 0.144425
    sequence_line_types_01.B = 2638.938
    sequence_line_types_01.R0 = 0.1265
    sequence_line_types_01.X0 = 0.144425
    sequence_line_types_01.B0 = 2638.938
    sequence_line_types_01.Cnf = 0.0
    sequence_line_types_01.Cnf0 = 0.0
    # transformer_types: LoadTx
    transformer_types_00.name = 'LoadTx'
    transformer_types_00.rms_model = blocks[1923]
    transformer_types_00.emt_model = blocks[1922]
    transformer_types_00.HV = 120.0
    transformer_types_00.LV = 25.0
    transformer_types_00.Sn = 50.0
    transformer_types_00.Pcu = 187.5
    transformer_types_00.Vsc = 15.78446
    transformer_types_00.total_positions = 1
    transformer_types_00.dV = 0.0
    transformer_types_00.neutral_position = 0
    transformer_types_00.asymmetry_angle = 0.0
    transformer_types_00.conn_hv = enums.WindingType.Delta
    transformer_types_00.conn_lv = enums.WindingType.GroundedStar
    transformer_types_00.vector_group_number = 1
    # transformer_types: WPTx
    transformer_types_01.name = 'WPTx'
    transformer_types_01.rms_model = blocks[1921]
    transformer_types_01.emt_model = blocks[1920]
    transformer_types_01.HV = 120.0
    transformer_types_01.LV = 66.0
    transformer_types_01.Sn = 75.0
    transformer_types_01.Pcu = 225.0
    transformer_types_01.Vsc = 12.00375
    transformer_types_01.tc_type = enums.TapChangerTypes.VoltageRegulation
    transformer_types_01.total_positions = 1
    transformer_types_01.dV = 0.0
    transformer_types_01.neutral_position = 0
    transformer_types_01.asymmetry_angle = 0.0
    transformer_types_01.vector_group_number = 1
    # transformer_types: WTTx
    transformer_types_02.name = 'WTTx'
    transformer_types_02.rms_model = blocks[1919]
    transformer_types_02.emt_model = blocks[1918]
    transformer_types_02.HV = 66.0
    transformer_types_02.LV = 0.575
    transformer_types_02.Sn = 75.0
    transformer_types_02.Pcu = 150.0
    transformer_types_02.Vsc = 5.003998
    transformer_types_02.tc_type = enums.TapChangerTypes.VoltageRegulation
    transformer_types_02.total_positions = 1
    transformer_types_02.dV = 0.0
    transformer_types_02.neutral_position = 0
    transformer_types_02.asymmetry_angle = 0.0
    transformer_types_02.conn_hv = enums.WindingType.Delta
    transformer_types_02.conn_lv = enums.WindingType.GroundedStar
    transformer_types_02.vector_group_number = 11
    # transformer2w: 2-Winding Transformer
    transformer2w_00.name = '2-Winding Transformer'
    transformer2w_00.rms_model = blocks[1767]
    transformer2w_00.emt_model = blocks[1757]
    transformer2w_00.rate = 50.0
    transformer2w_00.R = 0.0075
    transformer2w_00.X = 0.31560009663598015
    transformer2w_00.G = 0.0
    transformer2w_00.B = 0.0
    transformer2w_00.R0 = 0.0075
    transformer2w_00.X0 = 0.31560009663598015
    transformer2w_00.R2 = 0.0075
    transformer2w_00.X2 = 0.31560009663598015
    transformer2w_00.tap_changer.parse(dict((('asymmetry_angle', 0.0), ('total_positions', 1), ('dV', 0.0), ('neutral_position', 0), ('normal_position', 2), ('tap_position', 0), ('type', 'NoRegulation'), ('low_step', 0), ('negative_low', False), ('tap_module_table', list((1.0,))), ('tap_phase_table', list((0.0,))), ('uses_explicit_table', False), ('impedance_factor_real', list((1.0,))), ('impedance_factor_imag', list((1.0,))))))
    transformer2w_00.tap_module_max = 1.0
    transformer2w_00.tap_module_min = 1.0
    transformer2w_00.tap_phase_max = 0.0
    transformer2w_00.tap_phase_min = 0.0
    transformer2w_00.HV = 120.0
    transformer2w_00.LV = 25.0
    transformer2w_00.Sn = 50.0
    transformer2w_00.Pcu = 187.5
    transformer2w_00.Vsc = 15.78446
    transformer2w_00.conn_f = enums.WindingType.Delta
    transformer2w_00.vector_group_number = 1
    # transformer2w: WPTx
    transformer2w_01.name = 'WPTx'
    transformer2w_01.rms_model = blocks[1606]
    transformer2w_01.emt_model = blocks[1596]
    transformer2w_01.rate = 75.0
    transformer2w_01.R = 0.004
    transformer2w_01.X = 0.16000000781249982
    transformer2w_01.G = 0.0
    transformer2w_01.B = 0.0
    transformer2w_01.R0 = 0.004
    transformer2w_01.X0 = 0.16000000781249982
    transformer2w_01.R2 = 0.004
    transformer2w_01.X2 = 0.16000000781249982
    transformer2w_01.tap_changer.parse(dict((('asymmetry_angle', 0.0), ('total_positions', 1), ('dV', 0.0), ('neutral_position', 0), ('normal_position', 2), ('tap_position', 0), ('type', 'VoltageRegulation'), ('low_step', 0), ('negative_low', False), ('tap_module_table', list((1.0,))), ('tap_phase_table', list((0.0,))), ('uses_explicit_table', True), ('impedance_factor_real', list((1.0,))), ('impedance_factor_imag', list((1.0,))))))
    transformer2w_01.tap_module_max = 1.0
    transformer2w_01.tap_module_min = 1.0
    transformer2w_01.tap_phase_max = 0.0
    transformer2w_01.tap_phase_min = 0.0
    transformer2w_01.HV = 120.0
    transformer2w_01.LV = 66.0
    transformer2w_01.Sn = 75.0
    transformer2w_01.Pcu = 225.0
    transformer2w_01.Vsc = 12.00375
    transformer2w_01.conn_t = enums.WindingType.Delta
    transformer2w_01.vector_group_number = 1
    # transformer2w: WTTx
    transformer2w_02.name = 'WTTx'
    transformer2w_02.rms_model = blocks[1445]
    transformer2w_02.emt_model = blocks[1435]
    transformer2w_02.rate = 75.0
    transformer2w_02.R = 0.002666666666666667
    transformer2w_02.X = 0.06666666131200513
    transformer2w_02.G = 0.0
    transformer2w_02.B = 0.0
    transformer2w_02.R0 = 0.0026666666666666666
    transformer2w_02.X0 = 0.06666666131200512
    transformer2w_02.R2 = 0.002666666666666667
    transformer2w_02.X2 = 0.06666666131200513
    transformer2w_02.tap_changer.parse(dict((('asymmetry_angle', 0.0), ('total_positions', 1), ('dV', 0.0), ('neutral_position', 0), ('normal_position', 2), ('tap_position', 0), ('type', 'VoltageRegulation'), ('low_step', 0), ('negative_low', False), ('tap_module_table', list((1.0,))), ('tap_phase_table', list((0.0,))), ('uses_explicit_table', True), ('impedance_factor_real', list((1.0,))), ('impedance_factor_imag', list((1.0,))))))
    transformer2w_02.tap_module_max = 1.0
    transformer2w_02.tap_module_min = 1.0
    transformer2w_02.tap_phase_max = 0.0
    transformer2w_02.tap_phase_min = 0.0
    transformer2w_02.HV = 66.0
    transformer2w_02.LV = 0.575
    transformer2w_02.Sn = 75.0
    transformer2w_02.Pcu = 150.0
    transformer2w_02.Vsc = 5.003998
    transformer2w_02.conn_f = enums.WindingType.Delta
    transformer2w_02.vector_group_number = 11
    # transformer2w: LoadTx1
    transformer2w_03.name = 'LoadTx1'
    transformer2w_03.rms_model = blocks[1284]
    transformer2w_03.emt_model = blocks[1274]
    transformer2w_03.rate = 50.0
    transformer2w_03.R = 0.0075
    transformer2w_03.X = 0.31560009663598015
    transformer2w_03.G = 0.0
    transformer2w_03.B = 0.0
    transformer2w_03.R0 = 0.0075
    transformer2w_03.X0 = 0.31560009663598015
    transformer2w_03.R2 = 0.0075
    transformer2w_03.X2 = 0.31560009663598015
    transformer2w_03.tap_changer.parse(dict((('asymmetry_angle', 0.0), ('total_positions', 1), ('dV', 0.0), ('neutral_position', 0), ('normal_position', 2), ('tap_position', 0), ('type', 'NoRegulation'), ('low_step', 0), ('negative_low', False), ('tap_module_table', list((1.0,))), ('tap_phase_table', list((0.0,))), ('uses_explicit_table', False), ('impedance_factor_real', list((1.0,))), ('impedance_factor_imag', list((1.0,))))))
    transformer2w_03.tap_module_max = 1.0
    transformer2w_03.tap_module_min = 1.0
    transformer2w_03.tap_phase_max = 0.0
    transformer2w_03.tap_phase_min = 0.0
    transformer2w_03.HV = 120.0
    transformer2w_03.LV = 25.0
    transformer2w_03.Sn = 50.0
    transformer2w_03.Pcu = 187.5
    transformer2w_03.Vsc = 15.78446
    transformer2w_03.conn_f = enums.WindingType.Delta
    transformer2w_03.vector_group_number = 1
    # line: Line(6)
    line_00.name = 'Line(6)'
    line_00.rms_model = blocks[1161]
    line_00.emt_model = blocks[1151]
    line_00.rate = 75.0000169928147
    line_00.R = 0.0029040404040404
    line_00.X = 0.0033155417814509
    line_00.B = 0.11495213928
    line_00.R0 = 0.0029040404040404
    line_00.X0 = 0.0033155417814509
    line_00.B0 = 0.11495213928
    line_00.ys.parse(dict((('size', 4), ('values_r', list((list((0.0, 0.0, 0.0, 0.0)), list((0.0, 149.49039146889672, 0.0, 0.0)), list((0.0, 0.0, 149.49039146889672, 0.0)), list((0.0, 0.0, 0.0, 149.49039146889672))))), ('values_i', list((list((0.0, 0.0, 0.0, 0.0)), list((0.0, -170.6731208529298, -0.0, -0.0)), list((0.0, -0.0, -170.6731208529298, -0.0)), list((0.0, 0.0, 0.0, -170.6731208529298))))), ('phase_n', False), ('phase_a', True), ('phase_b', True), ('phase_c', True))))
    line_00.ysh.parse(dict((('size', 4), ('values_r', list((list((0.0, 0.0, 0.0, 0.0)), list((0.0, 0.0, 0.0, 0.0)), list((0.0, 0.0, 0.0, 0.0)), list((0.0, 0.0, 0.0, 0.0))))), ('values_i', list((list((0.0, 0.0, 0.0, 0.0)), list((0.0, 114952.13928, 0.0, 0.0)), list((0.0, 0.0, 114952.13928, 0.0)), list((0.0, 0.0, 0.0, 114952.13928))))), ('phase_n', False), ('phase_a', True), ('phase_b', True), ('phase_c', True))))
    # line: Line(1)
    line_01.name = 'Line(1)'
    line_01.rms_model = blocks[1038]
    line_01.emt_model = blocks[1028]
    line_01.rate = 74.9998091467178
    line_01.R = 0.04403595547160111
    line_01.X = 0.16635079979067183
    line_01.B = 0.025056065958725546
    line_01.G = 2.3073640409233647e-06
    line_01.R0 = 0.10823407823040226
    line_01.X0 = 0.5764179107335238
    line_01.B0 = 0.013087753478818276
    line_01.G0 = 1.5492296353473671e-06
    line_01.ys.parse(dict((('size', 4), ('values_r', list((list((0.0, 0.0, 0.0, 0.0)), list((0.0, 1.0962935695685008, -0.39081710692888655, -0.39081710692888644)), list((0.0, -0.39081710692888655, 1.0962935695685012, -0.3908171069288867)), list((0.0, -0.3908171069288865, -0.3908171069288867, 1.096293569568501))))), ('values_i', list((list((0.0, 0.0, 0.0, 0.0)), list((0.0, -4.303742050329612, 1.3139866389485095, 1.3139866389485095)), list((0.0, 1.31398663894851, -4.303742050329613, 1.3139866389485104)), list((0.0, 1.3139866389485098, 1.3139866389485106, -4.303742050329613))))), ('phase_n', False), ('phase_a', True), ('phase_b', True), ('phase_c', True))))
    line_01.ysh.parse(dict((('size', 4), ('values_r', list((list((0.0, 0.0, 0.0, 0.0)), list((0.0, 2.0546525723980325, -0.2527114685253326, -0.2527114685253326)), list((0.0, -0.2527114685253326, 2.0546525723980325, -0.2527114685253326)), list((0.0, -0.2527114685253326, -0.2527114685253326, 2.0546525723980325))))), ('values_i', list((list((0.0, 0.0, 0.0, 0.0)), list((0.0, 21066.628465423124, -3989.437493302424, -3989.437493302424)), list((0.0, -3989.437493302424, 21066.628465423124, -3989.437493302424)), list((0.0, -3989.437493302424, -3989.437493302424, 21066.628465423124))))), ('phase_n', False), ('phase_a', True), ('phase_b', True), ('phase_c', True))))
    line_01.length = 50.0
    # line: Line(2)
    line_02.name = 'Line(2)'
    line_02.rms_model = blocks[915]
    line_02.emt_model = blocks[905]
    line_02.rate = 74.9998091467178
    line_02.R = 0.06593913697449587
    line_02.X = 0.2493246545851186
    line_02.B = 0.03760043686035023
    line_02.G = 7.795480218748834e-06
    line_02.R0 = 0.16184013709112782
    line_02.X0 = 0.863315127486533
    line_02.B0 = 0.019647093323442333
    line_02.G0 = 5.238538496018781e-06
    line_02.ys.parse(dict((('size', 4), ('values_r', list((list((0.0, 0.0, 0.0, 0.0)), list((0.0, 0.7308610790711761, -0.26054457840225054, -0.26054457840225054)), list((0.0, -0.2605445784022506, 0.730861079071176, -0.26054457840225054)), list((0.0, -0.26054457840225054, -0.26054457840225054, 0.7308610790711761))))), ('values_i', list((list((0.0, 0.0, 0.0, 0.0)), list((0.0, -2.8720915069359627, 0.8765452578870317, 0.8765452578870317)), list((0.0, 0.876545257887032, -2.8720915069359627, 0.876545257887032)), list((0.0, 0.8765452578870317, 0.876545257887032, -2.8720915069359627))))), ('phase_n', False), ('phase_a', True), ('phase_b', True), ('phase_c', True))))
    line_02.ysh.parse(dict((('size', 4), ('values_r', list((list((0.0, 0.0, 0.0, 0.0)), list((0.0, 6.943166311172149, -0.8523139075766842, -0.8523139075766842)), list((0.0, -0.8523139075766842, 6.943166311172149, -0.8523139075766842)), list((0.0, -0.8523139075766842, -0.8523139075766842, 6.943166311172149))))), ('values_i', list((list((0.0, 0.0, 0.0, 0.0)), list((0.0, 31615.98901471426, -5984.447845635966, -5984.447845635966)), list((0.0, -5984.447845635966, 31615.98901471426, -5984.447845635966)), list((0.0, -5984.447845635966, -5984.447845635966, 31615.98901471426))))), ('phase_n', False), ('phase_a', True), ('phase_b', True), ('phase_c', True))))
    line_02.length = 75.0
    # line: Line(3)
    line_03.name = 'Line(3)'
    line_03.rms_model = blocks[792]
    line_03.emt_model = blocks[782]
    line_03.rate = 74.9998091467178
    line_03.R = 0.04403595547160111
    line_03.X = 0.16635079979067183
    line_03.B = 0.025056065958725546
    line_03.G = 2.3073640409233647e-06
    line_03.R0 = 0.10823407823040226
    line_03.X0 = 0.5764179107335238
    line_03.B0 = 0.013087753478818276
    line_03.G0 = 1.5492296353473671e-06
    line_03.ys.parse(dict((('size', 4), ('values_r', list((list((0.0, 0.0, 0.0, 0.0)), list((0.0, 1.0962935695685008, -0.39081710692888655, -0.39081710692888644)), list((0.0, -0.39081710692888655, 1.0962935695685012, -0.3908171069288867)), list((0.0, -0.3908171069288865, -0.3908171069288867, 1.096293569568501))))), ('values_i', list((list((0.0, 0.0, 0.0, 0.0)), list((0.0, -4.303742050329612, 1.3139866389485095, 1.3139866389485095)), list((0.0, 1.31398663894851, -4.303742050329613, 1.3139866389485104)), list((0.0, 1.3139866389485098, 1.3139866389485106, -4.303742050329613))))), ('phase_n', False), ('phase_a', True), ('phase_b', True), ('phase_c', True))))
    line_03.ysh.parse(dict((('size', 4), ('values_r', list((list((0.0, 0.0, 0.0, 0.0)), list((0.0, 2.0546525723980325, -0.2527114685253326, -0.2527114685253326)), list((0.0, -0.2527114685253326, 2.0546525723980325, -0.2527114685253326)), list((0.0, -0.2527114685253326, -0.2527114685253326, 2.0546525723980325))))), ('values_i', list((list((0.0, 0.0, 0.0, 0.0)), list((0.0, 21066.628465423124, -3989.437493302424, -3989.437493302424)), list((0.0, -3989.437493302424, 21066.628465423124, -3989.437493302424)), list((0.0, -3989.437493302424, -3989.437493302424, 21066.628465423124))))), ('phase_n', False), ('phase_a', True), ('phase_b', True), ('phase_c', True))))
    line_03.length = 50.0
    # line: Line(4)
    line_04.name = 'Line(4)'
    line_04.rms_model = blocks[669]
    line_04.emt_model = blocks[659]
    line_04.rate = 74.9998091467178
    line_04.R = 0.08770475933322605
    line_04.X = 0.332056855036687
    line_04.B = 0.050164448785361415
    line_04.G = 1.8505193638238605e-05
    line_04.R0 = 0.2148346207349429
    line_04.X0 = 1.1486408271136326
    line_04.B0 = 0.026225052122911697
    line_04.G0 = 1.245020338756288e-05
    line_04.ys.parse(dict((('size', 4), ('values_r', list((list((0.0, 0.0, 0.0, 0.0)), list((0.0, 0.5481431767315051, -0.19540811205978958, -0.1954081120597897)), list((0.0, -0.19540811205978964, 0.5481431767315051, -0.1954081120597897)), list((0.0, -0.19540811205978975, -0.1954081120597897, 0.5481431767315054))))), ('values_i', list((list((0.0, 0.0, 0.0, 0.0)), list((0.0, -2.1571505305229204, 0.6579909098228004, 0.6579909098228004)), list((0.0, 0.6579909098228005, -2.157150530522921, 0.6579909098228005)), list((0.0, 0.6579909098228005, 0.6579909098228005, -2.157150530522921))))), ('phase_n', False), ('phase_a', True), ('phase_b', True), ('phase_c', True))))
    line_04.ysh.parse(dict((('size', 4), ('values_r', list((list((0.0, 0.0, 0.0, 0.0)), list((0.0, 16.48686355468003, -2.0183300835585753, -2.0183300835585753)), list((0.0, -2.0183300835585753, 16.48686355468003, -2.0183300835585753)), list((0.0, -2.0183300835585753, -2.0183300835585753, 16.48686355468003))))), ('values_i', list((list((0.0, 0.0, 0.0, 0.0)), list((0.0, 42184.649897878175, -7979.798887483238, -7979.798887483238)), list((0.0, -7979.798887483238, 42184.649897878175, -7979.798887483238)), list((0.0, -7979.798887483238, -7979.798887483238, 42184.649897878175))))), ('phase_n', False), ('phase_a', True), ('phase_b', True), ('phase_c', True))))
    line_04.length = 100.0
    # line: Line
    line_05.rms_model = blocks[546]
    line_05.emt_model = blocks[536]
    line_05.rate = 74.9998091467178
    line_05.R = 0.04403595547160111
    line_05.X = 0.16635079979067183
    line_05.B = 0.025056065958725546
    line_05.G = 2.3073640409233647e-06
    line_05.R0 = 0.10823407823040226
    line_05.X0 = 0.5764179107335238
    line_05.B0 = 0.013087753478818276
    line_05.G0 = 1.5492296353473671e-06
    line_05.ys.parse(dict((('size', 4), ('values_r', list((list((0.0, 0.0, 0.0, 0.0)), list((0.0, 1.0962935695685008, -0.39081710692888655, -0.39081710692888644)), list((0.0, -0.39081710692888655, 1.0962935695685012, -0.3908171069288867)), list((0.0, -0.3908171069288865, -0.3908171069288867, 1.096293569568501))))), ('values_i', list((list((0.0, 0.0, 0.0, 0.0)), list((0.0, -4.303742050329612, 1.3139866389485095, 1.3139866389485095)), list((0.0, 1.31398663894851, -4.303742050329613, 1.3139866389485104)), list((0.0, 1.3139866389485098, 1.3139866389485106, -4.303742050329613))))), ('phase_n', False), ('phase_a', True), ('phase_b', True), ('phase_c', True))))
    line_05.ysh.parse(dict((('size', 4), ('values_r', list((list((0.0, 0.0, 0.0, 0.0)), list((0.0, 2.0546525723980325, -0.2527114685253326, -0.2527114685253326)), list((0.0, -0.2527114685253326, 2.0546525723980325, -0.2527114685253326)), list((0.0, -0.2527114685253326, -0.2527114685253326, 2.0546525723980325))))), ('values_i', list((list((0.0, 0.0, 0.0, 0.0)), list((0.0, 21066.628465423124, -3989.437493302424, -3989.437493302424)), list((0.0, -3989.437493302424, 21066.628465423124, -3989.437493302424)), list((0.0, -3989.437493302424, -3989.437493302424, 21066.628465423124))))), ('phase_n', False), ('phase_a', True), ('phase_b', True), ('phase_c', True))))
    line_05.length = 50.0
    # series_reactance: AC Voltage Source impedance
    series_reactance_00.name = 'AC Voltage Source impedance'
    series_reactance_00.rms_model = blocks[423]
    series_reactance_00.emt_model = blocks[413]
    series_reactance_00.R = 0.006944444444444444
    series_reactance_00.X = 0.0625
    series_reactance_00.R0 = 0.020833333333333332
    series_reactance_00.X0 = 0.20833333333333334
    series_reactance_00.R2 = 0.006944444444444444
    series_reactance_00.X2 = 0.0625
    # series_reactance: Series Reactor
    series_reactance_01.name = 'Series Reactor'
    series_reactance_01.rms_model = blocks[300]
    series_reactance_01.emt_model = blocks[290]
    series_reactance_01.rate = 75.0
    series_reactance_01.R = 3.0245333333333333e-07
    series_reactance_01.X = 3.02461621532121e-07
    series_reactance_01.R0 = 3.0245333333333333e-07
    series_reactance_01.X0 = 3.02461621532121e-07
    series_reactance_01.R2 = 3.0245333333333333e-07
    series_reactance_01.X2 = 3.02461621532121e-07
    # series_reactance: choke
    series_reactance_02.name = 'choke'
    series_reactance_02.rms_model = blocks[177]
    series_reactance_02.emt_model = blocks[167]
    series_reactance_02.rate = 75.0
    series_reactance_02.R = 0.0017999644444444444
    series_reactance_02.X = 0.17999633373056015
    series_reactance_02.R0 = 0.0017999644444444444
    series_reactance_02.X0 = 0.17999633373056015
    series_reactance_02.R2 = 0.0017999644444444444
    series_reactance_02.X2 = 0.17999633373056015
    # series_reactance: stator
    series_reactance_03.name = 'stator'
    series_reactance_03.rms_model = blocks[54]
    series_reactance_03.emt_model = blocks[44]
    series_reactance_03.rate = 75.0
    series_reactance_03.R = 0.013799713777777774
    series_reactance_03.X = 0.19897617747711033
    series_reactance_03.R0 = 0.013799713777777774
    series_reactance_03.X0 = 0.19897617747711033
    series_reactance_03.R2 = 0.013799713777777774
    series_reactance_03.X2 = 0.19897617747711033
    # switch: Breaker/Switch
    switch_00.name = 'Breaker/Switch'
    switch_00.code = None
    switch_00.rms_model = blocks[12]
    switch_00.emt_model = blocks[1]
    bus_00.active_prof.default_value = True
    bus_00.is_slack_prof.default_value = False
    bus_00.Vm0_prof.default_value = 1.01693175928485
    bus_00.Va0_prof.default_value = 0.009972513073351003
    bus_00.Vmin_prof.default_value = 0.9
    bus_00.Vmax_prof.default_value = 1.1
    bus_01.active_prof.default_value = True
    bus_01.is_slack_prof.default_value = False
    bus_01.Vm0_prof.default_value = 1.00000000006445
    bus_01.Va0_prof.default_value = 3.145869823225648e-11
    bus_01.Vmin_prof.default_value = 0.9
    bus_01.Vmax_prof.default_value = 1.1
    bus_02.active_prof.default_value = True
    bus_02.is_slack_prof.default_value = False
    bus_02.Vm0_prof.default_value = 0.97937067157435
    bus_02.Va0_prof.default_value = -0.025671292921913034
    bus_02.Vmin_prof.default_value = 0.9
    bus_02.Vmax_prof.default_value = 1.1
    bus_03.active_prof.default_value = True
    bus_03.is_slack_prof.default_value = False
    bus_03.Vm0_prof.default_value = 0.96793730327798
    bus_03.Va0_prof.default_value = -0.03494417614306389
    bus_03.Vmin_prof.default_value = 0.9
    bus_03.Vmax_prof.default_value = 1.1
    bus_04.active_prof.default_value = True
    bus_04.is_slack_prof.default_value = False
    bus_04.Vm0_prof.default_value = 0.92018875647105
    bus_04.Va0_prof.default_value = -0.6532682713104834
    bus_04.Vmin_prof.default_value = 0.9
    bus_04.Vmax_prof.default_value = 1.1
    bus_05.active_prof.default_value = True
    bus_05.is_slack_prof.default_value = False
    bus_05.Vm0_prof.default_value = 0.90781044022963
    bus_05.Va0_prof.default_value = -0.6652144151526352
    bus_05.Vmin_prof.default_value = 0.9
    bus_05.Vmax_prof.default_value = 1.1
    bus_06.active_prof.default_value = True
    bus_06.is_slack_prof.default_value = False
    bus_06.Vm0_prof.default_value = 1.04549121186444
    bus_06.Va0_prof.default_value = -0.46931646189607473
    bus_06.Vmin_prof.default_value = 0.9
    bus_06.Vmax_prof.default_value = 1.1
    bus_07.active_prof.default_value = True
    bus_07.is_slack_prof.default_value = False
    bus_07.Vm0_prof.default_value = 1.05150908964766
    bus_07.Va0_prof.default_value = 0.08912516873838701
    bus_07.Vmin_prof.default_value = 0.9
    bus_07.Vmax_prof.default_value = 1.1
    bus_08.active_prof.default_value = True
    bus_08.is_slack_prof.default_value = False
    bus_08.Vm0_prof.default_value = 1.05341845502701
    bus_08.Va0_prof.default_value = 0.10878010590080957
    bus_08.Vmin_prof.default_value = 0.9
    bus_08.Vmax_prof.default_value = 1.1
    bus_09.active_prof.default_value = True
    bus_09.is_slack_prof.default_value = False
    bus_09.Vm0_prof.default_value = 1.05147715202889
    bus_09.Va0_prof.default_value = 0.07284448855117635
    bus_09.Vmin_prof.default_value = 0.9
    bus_09.Vmax_prof.default_value = 1.1
    bus_10.active_prof.default_value = True
    bus_10.is_slack_prof.default_value = False
    bus_10.Vm0_prof.default_value = 1.04671142420326
    bus_10.Va0_prof.default_value = -0.4687366010361677
    bus_10.Vmin_prof.default_value = 0.9
    bus_10.Vmax_prof.default_value = 1.1
    bus_11.active_prof.default_value = True
    bus_11.is_slack_prof.default_value = False
    bus_11.Vm0_prof.default_value = 1.0169317593142
    bus_11.Va0_prof.default_value = 0.009972513057150858
    bus_11.Vmin_prof.default_value = 0.9
    bus_11.Vmax_prof.default_value = 1.1
    bus_12.active_prof.default_value = True
    bus_12.is_slack_prof.default_value = False
    bus_12.Vm0_prof.default_value = 1.05147723564495
    bus_12.Va0_prof.default_value = 0.07284457288829388
    bus_12.Vmin_prof.default_value = 0.9
    bus_12.Vmax_prof.default_value = 1.1
    bus_13.active_prof.default_value = True
    bus_13.is_slack_prof.default_value = True
    bus_13.Vm0_prof.default_value = 1.0
    bus_13.Va0_prof.default_value = 0.0
    bus_13.Vmin_prof.default_value = 0.9
    bus_13.Vmax_prof.default_value = 1.1
    load_00.active_prof.default_value = True
    load_00.Cost_prof.default_value = 1200.0
    load_00.shift_key_prof.default_value = 1.0
    load_00.P_prof.default_value = 30.0
    load_00.Pa_prof.default_value = 10.0
    load_00.Pb_prof.default_value = 10.0
    load_00.Pc_prof.default_value = 10.0
    load_00.Q_prof.default_value = 15.0
    load_00.Qa_prof.default_value = 5.0
    load_00.Qb_prof.default_value = 5.0
    load_00.Qc_prof.default_value = 5.0
    load_00.Ir_prof.default_value = 0.0
    load_00.Ir1_prof.default_value = 0.0
    load_00.Ir2_prof.default_value = 0.0
    load_00.Ir3_prof.default_value = 0.0
    load_00.Ii_prof.default_value = 0.0
    load_00.Ii1_prof.default_value = 0.0
    load_00.Ii2_prof.default_value = 0.0
    load_00.Ii3_prof.default_value = 0.0
    load_00.G_prof.default_value = 0.0
    load_00.G1_prof.default_value = 0.0
    load_00.G2_prof.default_value = 0.0
    load_00.G3_prof.default_value = 0.0
    load_00.B_prof.default_value = 0.0
    load_00.B1_prof.default_value = 0.0
    load_00.B2_prof.default_value = 0.0
    load_00.B3_prof.default_value = 0.0
    load_00.n_customers_prof.default_value = 0
    load_01.active_prof.default_value = True
    load_01.Cost_prof.default_value = 1200.0
    load_01.shift_key_prof.default_value = 1.0
    load_01.P_prof.default_value = 30.0
    load_01.Pa_prof.default_value = 10.0
    load_01.Pb_prof.default_value = 10.0
    load_01.Pc_prof.default_value = 10.0
    load_01.Q_prof.default_value = 15.0
    load_01.Qa_prof.default_value = 5.0
    load_01.Qb_prof.default_value = 5.0
    load_01.Qc_prof.default_value = 5.0
    load_01.Ir_prof.default_value = 0.0
    load_01.Ir1_prof.default_value = 0.0
    load_01.Ir2_prof.default_value = 0.0
    load_01.Ir3_prof.default_value = 0.0
    load_01.Ii_prof.default_value = 0.0
    load_01.Ii1_prof.default_value = 0.0
    load_01.Ii2_prof.default_value = 0.0
    load_01.Ii3_prof.default_value = 0.0
    load_01.G_prof.default_value = 0.0
    load_01.G1_prof.default_value = 0.0
    load_01.G2_prof.default_value = 0.0
    load_01.G3_prof.default_value = 0.0
    load_01.B_prof.default_value = 0.0
    load_01.B1_prof.default_value = 0.0
    load_01.B2_prof.default_value = 0.0
    load_01.B3_prof.default_value = 0.0
    load_01.n_customers_prof.default_value = 0
    static_generator_00.active_prof.default_value = True
    static_generator_00.Cost_prof.default_value = 1200.0
    static_generator_00.shift_key_prof.default_value = 1.0
    static_generator_00.P_prof.default_value = 3.33333192225439
    static_generator_00.Pa_prof.default_value = 0.0
    static_generator_00.Pb_prof.default_value = 0.0
    static_generator_00.Pc_prof.default_value = 0.0
    static_generator_00.Q_prof.default_value = 4.1764853997428e-07
    static_generator_00.Qa_prof.default_value = 0.0
    static_generator_00.Qb_prof.default_value = 0.0
    static_generator_00.Qc_prof.default_value = 0.0
    static_generator_01.active_prof.default_value = True
    static_generator_01.Cost_prof.default_value = 1200.0
    static_generator_01.shift_key_prof.default_value = 1.0
    static_generator_01.P_prof.default_value = 6.66666322957723
    static_generator_01.Pa_prof.default_value = 0.0
    static_generator_01.Pb_prof.default_value = 0.0
    static_generator_01.Pc_prof.default_value = 0.0
    static_generator_01.Q_prof.default_value = 9.53664354449065e-07
    static_generator_01.Qa_prof.default_value = 0.0
    static_generator_01.Qb_prof.default_value = 0.0
    static_generator_01.Qc_prof.default_value = 0.0
    shunt_00.active_prof.default_value = True
    shunt_00.Cost_prof.default_value = 0.0
    shunt_00.shift_key_prof.default_value = 1.0
    shunt_00.G_prof.default_value = 4.6912135216268704e-08
    shunt_00.G0_prof.default_value = 0.0
    shunt_00.Ga_prof.default_value = 1.56373784054229e-08
    shunt_00.Gb_prof.default_value = 1.56373784054229e-08
    shunt_00.Gc_prof.default_value = 1.56373784054229e-08
    shunt_00.B_prof.default_value = 3.376948999998871
    shunt_00.B0_prof.default_value = 0.0
    shunt_00.Ba_prof.default_value = 1.1256496666662903
    shunt_00.Bb_prof.default_value = 1.1256496666662903
    shunt_00.Bc_prof.default_value = 1.1256496666662903
    shunt_01.active_prof.default_value = True
    shunt_01.Cost_prof.default_value = 0.0
    shunt_01.shift_key_prof.default_value = 1.0
    shunt_01.G_prof.default_value = 5.703723510331312e-09
    shunt_01.G0_prof.default_value = 0.0
    shunt_01.Ga_prof.default_value = 1.9012411701104373e-09
    shunt_01.Gb_prof.default_value = 1.9012411701104373e-09
    shunt_01.Gc_prof.default_value = 1.9012411701104373e-09
    shunt_01.B_prof.default_value = 3.375479999999932
    shunt_01.B0_prof.default_value = 0.0
    shunt_01.Ba_prof.default_value = 1.1251599999999773
    shunt_01.Bb_prof.default_value = 1.1251599999999773
    shunt_01.Bc_prof.default_value = 1.1251599999999773
    external_grid_00.active_prof.default_value = True
    external_grid_00.Cost_prof.default_value = 0.0
    external_grid_00.shift_key_prof.default_value = 1.0
    external_grid_00.P_prof.default_value = 0.0
    external_grid_00.Pa_prof.default_value = 0.0
    external_grid_00.Pb_prof.default_value = 0.0
    external_grid_00.Pc_prof.default_value = 0.0
    external_grid_00.Q_prof.default_value = 0.0
    external_grid_00.Qa_prof.default_value = 0.0
    external_grid_00.Qb_prof.default_value = 0.0
    external_grid_00.Qc_prof.default_value = 0.0
    external_grid_00.Vm_prof.default_value = 1.0
    external_grid_00.Va_prof.default_value = 0.0
    transformer2w_00.active_prof.default_value = True
    transformer2w_00.rate_prof.default_value = 50.0
    transformer2w_00.contingency_factor_prof.default_value = 1.0
    transformer2w_00.protection_rating_factor_prof.default_value = 1.4
    transformer2w_00.Cost_prof.default_value = 100.0
    transformer2w_00.temp_oper_prof.default_value = 20.0
    transformer2w_00.tap_module_prof.default_value = 1.0
    transformer2w_00.tap_module_control_mode_prof.default_value = enums.TapModuleControl.fixed
    transformer2w_00.vset_prof.default_value = 1.0
    transformer2w_00.Qset_prof.default_value = 0.0
    transformer2w_00.tap_phase_prof.default_value = 0.0
    transformer2w_00.tap_phase_control_mode_prof.default_value = enums.TapPhaseControl.fixed
    transformer2w_00.Pset_prof.default_value = 0.0
    transformer2w_01.active_prof.default_value = True
    transformer2w_01.rate_prof.default_value = 75.0
    transformer2w_01.contingency_factor_prof.default_value = 1.0
    transformer2w_01.protection_rating_factor_prof.default_value = 1.4
    transformer2w_01.Cost_prof.default_value = 100.0
    transformer2w_01.temp_oper_prof.default_value = 20.0
    transformer2w_01.tap_module_prof.default_value = 1.0
    transformer2w_01.tap_module_control_mode_prof.default_value = enums.TapModuleControl.fixed
    transformer2w_01.vset_prof.default_value = 1.0
    transformer2w_01.Qset_prof.default_value = 0.0
    transformer2w_01.tap_phase_prof.default_value = 0.0
    transformer2w_01.tap_phase_control_mode_prof.default_value = enums.TapPhaseControl.fixed
    transformer2w_01.Pset_prof.default_value = 0.0
    transformer2w_02.active_prof.default_value = True
    transformer2w_02.rate_prof.default_value = 75.0
    transformer2w_02.contingency_factor_prof.default_value = 1.0
    transformer2w_02.protection_rating_factor_prof.default_value = 1.4
    transformer2w_02.Cost_prof.default_value = 100.0
    transformer2w_02.temp_oper_prof.default_value = 20.0
    transformer2w_02.tap_module_prof.default_value = 1.0
    transformer2w_02.tap_module_control_mode_prof.default_value = enums.TapModuleControl.fixed
    transformer2w_02.vset_prof.default_value = 1.0
    transformer2w_02.Qset_prof.default_value = 0.0
    transformer2w_02.tap_phase_prof.default_value = 0.0
    transformer2w_02.tap_phase_control_mode_prof.default_value = enums.TapPhaseControl.fixed
    transformer2w_02.Pset_prof.default_value = 0.0
    transformer2w_03.active_prof.default_value = True
    transformer2w_03.rate_prof.default_value = 50.0
    transformer2w_03.contingency_factor_prof.default_value = 1.0
    transformer2w_03.protection_rating_factor_prof.default_value = 1.4
    transformer2w_03.Cost_prof.default_value = 100.0
    transformer2w_03.temp_oper_prof.default_value = 20.0
    transformer2w_03.tap_module_prof.default_value = 1.0
    transformer2w_03.tap_module_control_mode_prof.default_value = enums.TapModuleControl.fixed
    transformer2w_03.vset_prof.default_value = 1.0
    transformer2w_03.Qset_prof.default_value = 0.0
    transformer2w_03.tap_phase_prof.default_value = 0.0
    transformer2w_03.tap_phase_control_mode_prof.default_value = enums.TapPhaseControl.fixed
    transformer2w_03.Pset_prof.default_value = 0.0
    line_00.active_prof.default_value = True
    line_00.rate_prof.default_value = 9999.0
    line_00.contingency_factor_prof.default_value = 1.0
    line_00.protection_rating_factor_prof.default_value = 1.4
    line_00.Cost_prof.default_value = 100.0
    line_00.temp_oper_prof.default_value = 20.0
    line_01.active_prof.default_value = True
    line_01.rate_prof.default_value = 9999.0
    line_01.contingency_factor_prof.default_value = 1.0
    line_01.protection_rating_factor_prof.default_value = 1.4
    line_01.Cost_prof.default_value = 100.0
    line_01.temp_oper_prof.default_value = 20.0
    line_02.active_prof.default_value = True
    line_02.rate_prof.default_value = 9999.0
    line_02.contingency_factor_prof.default_value = 1.0
    line_02.protection_rating_factor_prof.default_value = 1.4
    line_02.Cost_prof.default_value = 100.0
    line_02.temp_oper_prof.default_value = 20.0
    line_03.active_prof.default_value = True
    line_03.rate_prof.default_value = 9999.0
    line_03.contingency_factor_prof.default_value = 1.0
    line_03.protection_rating_factor_prof.default_value = 1.4
    line_03.Cost_prof.default_value = 100.0
    line_03.temp_oper_prof.default_value = 20.0
    line_04.active_prof.default_value = True
    line_04.rate_prof.default_value = 9999.0
    line_04.contingency_factor_prof.default_value = 1.0
    line_04.protection_rating_factor_prof.default_value = 1.4
    line_04.Cost_prof.default_value = 100.0
    line_04.temp_oper_prof.default_value = 20.0
    line_05.active_prof.default_value = True
    line_05.rate_prof.default_value = 9999.0
    line_05.contingency_factor_prof.default_value = 1.0
    line_05.protection_rating_factor_prof.default_value = 1.4
    line_05.Cost_prof.default_value = 100.0
    line_05.temp_oper_prof.default_value = 20.0
    series_reactance_00.active_prof.default_value = True
    series_reactance_00.rate_prof.default_value = 9999.0
    series_reactance_00.contingency_factor_prof.default_value = 1.0
    series_reactance_00.protection_rating_factor_prof.default_value = 1.4
    series_reactance_00.Cost_prof.default_value = 100.0
    series_reactance_00.temp_oper_prof.default_value = 20.0
    series_reactance_01.active_prof.default_value = True
    series_reactance_01.rate_prof.default_value = 75.0
    series_reactance_01.contingency_factor_prof.default_value = 1.0
    series_reactance_01.protection_rating_factor_prof.default_value = 1.4
    series_reactance_01.Cost_prof.default_value = 100.0
    series_reactance_01.temp_oper_prof.default_value = 20.0
    series_reactance_02.active_prof.default_value = True
    series_reactance_02.rate_prof.default_value = 75.0
    series_reactance_02.contingency_factor_prof.default_value = 1.0
    series_reactance_02.protection_rating_factor_prof.default_value = 1.4
    series_reactance_02.Cost_prof.default_value = 100.0
    series_reactance_02.temp_oper_prof.default_value = 20.0
    series_reactance_03.active_prof.default_value = True
    series_reactance_03.rate_prof.default_value = 75.0
    series_reactance_03.contingency_factor_prof.default_value = 1.0
    series_reactance_03.protection_rating_factor_prof.default_value = 1.4
    series_reactance_03.Cost_prof.default_value = 100.0
    series_reactance_03.temp_oper_prof.default_value = 20.0
    switch_00.active_prof.default_value = True
    switch_00.rate_prof.default_value = 9999.0
    switch_00.contingency_factor_prof.default_value = 1.0
    switch_00.protection_rating_factor_prof.default_value = 1.4
    switch_00.Cost_prof.default_value = 0.0
    switch_00.temp_oper_prof.default_value = 25.0
    # Preserve pointers without re-instantiating already connected symbolic models.
    load_00.rms_template = rms_model_template_17
    load_00.bus = bus_04
    load_01.rms_template = rms_model_template_18
    load_01.bus = bus_05
    static_generator_00.rms_template = rms_model_template_02
    static_generator_00.bus = bus_07
    static_generator_01.rms_template = rms_model_template_03
    static_generator_01.bus = bus_08
    shunt_00.rms_template = rms_model_template_20
    shunt_00.bus = bus_09
    shunt_01.rms_template = rms_model_template_21
    shunt_01.bus = bus_09
    external_grid_00.rms_template = rms_model_template_19
    external_grid_00.bus = bus_13
    transformer2w_00.rms_template = rms_model_template_10
    transformer2w_00.bus_from = bus_02
    transformer2w_00.bus_to = bus_04
    transformer2w_00.template = transformer_types_00
    transformer2w_01.rms_template = rms_model_template_11
    transformer2w_01.bus_from = bus_11
    transformer2w_01.bus_to = bus_06
    transformer2w_01.template = transformer_types_01
    transformer2w_02.rms_template = rms_model_template_12
    transformer2w_02.bus_from = bus_10
    transformer2w_02.bus_to = bus_09
    transformer2w_02.template = transformer_types_02
    transformer2w_03.rms_template = rms_model_template_13
    transformer2w_03.bus_from = bus_03
    transformer2w_03.bus_to = bus_05
    transformer2w_03.template = transformer_types_00
    line_00.rms_template = rms_model_template_04
    line_00.bus_from = bus_06
    line_00.bus_to = bus_10
    line_00.template = sequence_line_types_01
    line_01.rms_template = rms_model_template_05
    line_01.bus_from = bus_03
    line_01.bus_to = bus_02
    line_01.template = sequence_line_types_00
    line_02.rms_template = rms_model_template_06
    line_02.bus_from = bus_01
    line_02.bus_to = bus_02
    line_02.template = sequence_line_types_00
    line_03.rms_template = rms_model_template_07
    line_03.bus_from = bus_02
    line_03.bus_to = bus_00
    line_03.template = sequence_line_types_00
    line_04.rms_template = rms_model_template_08
    line_04.bus_from = bus_01
    line_04.bus_to = bus_00
    line_04.template = sequence_line_types_00
    line_05.rms_template = rms_model_template_09
    line_05.bus_from = bus_01
    line_05.bus_to = bus_03
    line_05.template = sequence_line_types_00
    series_reactance_00.rms_template = rms_model_template_14
    series_reactance_00.bus_from = bus_13
    series_reactance_00.bus_to = bus_01
    series_reactance_01.rms_template = rms_model_template_15
    series_reactance_01.bus_from = bus_09
    series_reactance_01.bus_to = bus_12
    series_reactance_02.rms_template = rms_model_template_00
    series_reactance_02.bus_from = bus_12
    series_reactance_02.bus_to = bus_07
    series_reactance_03.rms_template = rms_model_template_01
    series_reactance_03.bus_from = bus_12
    series_reactance_03.bus_to = bus_08
    switch_00.rms_template = rms_model_template_16
    switch_00.bus_from = bus_00
    switch_00.bus_to = bus_11
    grid.add_element(scenario_00)
    grid.add_element(rms_model_template_00)
    grid.add_element(rms_model_template_01)
    grid.add_element(rms_model_template_02)
    grid.add_element(rms_model_template_03)
    grid.add_element(rms_model_template_04)
    grid.add_element(rms_model_template_05)
    grid.add_element(rms_model_template_06)
    grid.add_element(rms_model_template_07)
    grid.add_element(rms_model_template_08)
    grid.add_element(rms_model_template_09)
    grid.add_element(rms_model_template_10)
    grid.add_element(rms_model_template_11)
    grid.add_element(rms_model_template_12)
    grid.add_element(rms_model_template_13)
    grid.add_element(rms_model_template_14)
    grid.add_element(rms_model_template_15)
    grid.add_element(rms_model_template_16)
    grid.add_element(rms_model_template_17)
    grid.add_element(rms_model_template_18)
    grid.add_element(rms_model_template_19)
    grid.add_element(rms_model_template_20)
    grid.add_element(rms_model_template_21)
    grid.add_element(bus_00)
    grid.add_element(bus_01)
    grid.add_element(bus_02)
    grid.add_element(bus_03)
    grid.add_element(bus_04)
    grid.add_element(bus_05)
    grid.add_element(bus_06)
    grid.add_element(bus_07)
    grid.add_element(bus_08)
    grid.add_element(bus_09)
    grid.add_element(bus_10)
    grid.add_element(bus_11)
    grid.add_element(bus_12)
    grid.add_element(bus_13)
    grid.add_element(load_00)
    grid.add_element(load_01)
    grid.add_element(static_generator_00)
    grid.add_element(static_generator_01)
    grid.add_element(shunt_00)
    grid.add_element(shunt_01)
    grid.add_element(external_grid_00)
    grid.add_element(sequence_line_types_00)
    grid.add_element(sequence_line_types_01)
    grid.add_element(transformer_types_00)
    grid.add_element(transformer_types_01)
    grid.add_element(transformer_types_02)
    grid.add_element(transformer2w_00)
    grid.add_element(transformer2w_01)
    grid.add_element(transformer2w_02)
    grid.add_element(transformer2w_03)
    grid.add_element(line_00)
    grid.add_element(line_01)
    grid.add_element(line_02)
    grid.add_element(line_03)
    grid.add_element(line_04)
    grid.add_element(line_05)
    grid.add_element(series_reactance_00)
    grid.add_element(series_reactance_01)
    grid.add_element(series_reactance_02)
    grid.add_element(series_reactance_03)
    grid.add_element(switch_00)
    scenario_00.enable_auto_updates()
    rms_model_template_00.enable_auto_updates()
    rms_model_template_01.enable_auto_updates()
    rms_model_template_02.enable_auto_updates()
    rms_model_template_03.enable_auto_updates()
    rms_model_template_04.enable_auto_updates()
    rms_model_template_05.enable_auto_updates()
    rms_model_template_06.enable_auto_updates()
    rms_model_template_07.enable_auto_updates()
    rms_model_template_08.enable_auto_updates()
    rms_model_template_09.enable_auto_updates()
    rms_model_template_10.enable_auto_updates()
    rms_model_template_11.enable_auto_updates()
    rms_model_template_12.enable_auto_updates()
    rms_model_template_13.enable_auto_updates()
    rms_model_template_14.enable_auto_updates()
    rms_model_template_15.enable_auto_updates()
    rms_model_template_16.enable_auto_updates()
    rms_model_template_17.enable_auto_updates()
    rms_model_template_18.enable_auto_updates()
    rms_model_template_19.enable_auto_updates()
    rms_model_template_20.enable_auto_updates()
    rms_model_template_21.enable_auto_updates()
    bus_00.enable_auto_updates()
    bus_01.enable_auto_updates()
    bus_02.enable_auto_updates()
    bus_03.enable_auto_updates()
    bus_04.enable_auto_updates()
    bus_05.enable_auto_updates()
    bus_06.enable_auto_updates()
    bus_07.enable_auto_updates()
    bus_08.enable_auto_updates()
    bus_09.enable_auto_updates()
    bus_10.enable_auto_updates()
    bus_11.enable_auto_updates()
    bus_12.enable_auto_updates()
    bus_13.enable_auto_updates()
    load_00.enable_auto_updates()
    load_01.enable_auto_updates()
    static_generator_00.enable_auto_updates()
    static_generator_01.enable_auto_updates()
    shunt_00.enable_auto_updates()
    shunt_01.enable_auto_updates()
    external_grid_00.enable_auto_updates()
    sequence_line_types_00.enable_auto_updates()
    sequence_line_types_01.enable_auto_updates()
    transformer_types_00.enable_auto_updates()
    transformer_types_01.enable_auto_updates()
    transformer_types_02.enable_auto_updates()
    transformer2w_00.enable_auto_updates()
    transformer2w_01.enable_auto_updates()
    transformer2w_02.enable_auto_updates()
    transformer2w_03.enable_auto_updates()
    line_00.enable_auto_updates()
    line_01.enable_auto_updates()
    line_02.enable_auto_updates()
    line_03.enable_auto_updates()
    line_04.enable_auto_updates()
    line_05.enable_auto_updates()
    series_reactance_00.enable_auto_updates()
    series_reactance_01.enable_auto_updates()
    series_reactance_02.enable_auto_updates()
    series_reactance_03.enable_auto_updates()
    switch_00.enable_auto_updates()
    return grid


def main() -> None:
    """Construct and export a native archive without reading any source model.

    :return: None.
    """
    parser: argparse.ArgumentParser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, default=Path(__file__).resolve().parent / "output" / "DFIG_RMS_from_python.veragrid")
    arguments: argparse.Namespace = parser.parse_args()
    grid: MultiCircuit = build_dfig_grid()
    output: Path = arguments.output.resolve()
    output.parent.mkdir(parents=True, exist_ok=True)
    logger: Logger = save_veragrid_circuit(grid, str(output), FileSavingOptions(scn_idx=0))
    if logger.error_count() > 0:
        raise RuntimeError(str(logger))
    else:
        print(f"Saved {output}")
        print("Defaults: GSC/Stator uk=0 %, Pcu=0 kW; missing RMS load settings retain static impedance.")


if __name__ == "__main__":
    main()
else:
    pass
