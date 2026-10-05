# This Source Code Form is subject to the terms of the Mozilla Public
# License, v. 2.0. If a copy of the MPL was not distributed with this
# file, You can obtain one at https://mozilla.org/MPL/2.0/.
# SPDX-License-Identifier: MPL-2.0
import numpy as np

from VeraGridEngine.DataStructures.numerical_circuit import NumericalCircuit
from VeraGridEngine.basic_structures import CxVec, IntVec, Vec, BoolVec
from VeraGridEngine.enumerations import BusMode, GeneratorControlMode, ShuntConnectionType, GeneratorType
from VeraGridEngine.Simulations.PowerFlow.NumericalMethods.common_functions import fortescue_012_to_abc
from VeraGridEngine.Simulations.PowerFlow.NumericalMethods.static_generator_droop import StaticGeneratorDroop


class PositiveSequenceControl:
    """Local U1 control with terminal P/Q and sequence responses set by the connection."""

    __slots__ = ('bus_idx', 'phases', 'regular_idx', 'p', 'q', 'vset', 'qmin', 'qmax',
                 'limited', 'qbound', 'rotation', 'sbase', 'yabc', 'static_droop', 'droop_phases')

    def __init__(self, nc: NumericalCircuit, bus_lookup: IntVec) -> None:
        """Group active U1 regulators on each non-reference bus.

        :param nc: Compiled island, with powers in MW/MVAr.
        :param bus_lookup: Mapping from full NABC slots to retained voltage unknowns.
        """
        asynchronous: BoolVec = nc.generator_data.active.astype(bool) & (
            nc.generator_data.tpe_int == GeneratorType.Asynchronous.idx())
        if np.any(asynchronous & (nc.generator_data.control_mode_int != GeneratorControlMode.Q.idx())):
            raise ValueError('Asynchronous generators require Q control mode in ABC; '
                             'their reactive power is calculated from the equivalent circuit.')
        else:
            pass
        pv: BoolVec = nc.generator_data.active.astype(bool) & (
            nc.generator_data.control_mode_int == GeneratorControlMode.V.idx())
        selected: BoolVec = pv & (
            nc.bus_data.bus_types[nc.generator_data.bus_idx] != BusMode.Slack_tpe.value)
        self.bus_idx: IntVec = np.unique(nc.generator_data.bus_idx[selected])
        self.phases: np.ndarray = bus_lookup[4 * self.bus_idx[:, None] + np.array((1, 2, 3))]
        self.regular_idx: IntVec = np.flatnonzero(nc.generator_data.active.astype(bool) & ~selected)
        count: int = len(self.bus_idx)
        self.p: Vec = np.zeros(count)
        self.q: Vec = np.zeros(count)
        self.vset: Vec = np.ones(count)
        self.qmin: Vec = np.zeros(count)
        self.qmax: Vec = np.zeros(count)
        self.limited: BoolVec = np.zeros(count, dtype=bool)
        self.qbound: Vec = np.zeros(count)
        self.rotation: CxVec = np.exp(-2j * np.pi / 3 * np.arange(3))
        self.sbase: float = nc.Sbase
        self.yabc: np.ndarray = np.zeros((count, 3, 3), dtype=complex)
        self.static_droop: StaticGeneratorDroop = StaticGeneratorDroop(nc)
        self.droop_phases: np.ndarray = bus_lookup[
            4 * self.static_droop.bus_idx[:, None] + np.array((1, 2, 3))]
        if np.any(self.droop_phases < 0):
            raise ValueError('Static generator Q-V droop requires all three terminal phases.')
        else:
            pass

        # Colocated regulators share one voltage constraint and aggregate Q capability.
        index: int
        bus: int
        for index, bus in enumerate(self.bus_idx):
            members: IntVec = np.flatnonzero(selected & (nc.generator_data.bus_idx == bus))
            remote: IntVec = nc.generator_data.controllable_bus_idx[members]
            if np.any(self.phases[index] < 0) or np.any((remote >= 0) & (remote != bus)):
                raise ValueError('Positive-sequence voltage control requires a local ABC bus.')
            else:
                self.vset[index] = nc.generator_data.v[members[0]]
            if not np.allclose(nc.generator_data.v[members], self.vset[index], rtol=0.0, atol=1e-8):
                raise ValueError('Positive-sequence regulators on the same bus need the same voltage setpoint.')
            else:
                self.p[index] = np.sum(nc.generator_data.p[members]) / nc.Sbase
                self.qmin[index] = np.sum(nc.generator_data.qmin[members]) / nc.Sbase
                self.qmax[index] = np.sum(nc.generator_data.qmax[members]) / nc.Sbase

            y0: complex = 0j
            y2: complex = 0j
            member: int
            for member in members:
                connection: int = nc.generator_data.conn[member]
                if connection == ShuntConnectionType.GroundedStar.idx():
                    z0: complex = complex(nc.generator_data.r0[member], nc.generator_data.x0[member])
                    if not np.isfinite(z0) or abs(z0) < 1e-12:
                        raise ValueError('U1 power-flow Z0 must be finite and nonzero for a grounded generator: '
                                         + str(nc.generator_data.names[member])
                                         + '. Check R0/X0; for DGS imports, export r0 and x0 from PowerFactory.')
                    else:
                        y0 += 1.0 / z0
                elif connection in (ShuntConnectionType.FloatingStar.idx(), ShuntConnectionType.Delta.idx()):
                    # Ungrounded connections block the terminal homopolar current.
                    pass
                else:
                    raise ValueError('U1 power-flow control does not support an explicit neutral connection: '
                                     + str(nc.generator_data.names[member]))
                z2: complex = complex(nc.generator_data.r2[member], nc.generator_data.x2[member])
                if not np.isfinite(z2) or abs(z2) < 1e-12:
                    raise ValueError('U1 power-flow Z2 must be finite and nonzero: '
                                     + str(nc.generator_data.names[member])
                                     + '. Check R2/X2; for DGS imports, export r2 and x2 from PowerFactory.')
                else:
                    y2 += 1.0 / z2
            # Reuse Fortescue on admittances: positive sequence is the controlled source,
            # not a passive shunt. A blocked zero sequence is Y0=0, never Z0=0.
            self.yabc[index] = fortescue_012_to_abc(y0, 0j, y2)

    def add_currents(self, currents: CxVec, voltage: CxVec, q: Vec) -> None:
        """Add controlled I1 and passive I0/I2, preserving total terminal P and Q.

        :param currents: Existing generator injections, modified in place (MW / pu voltage).
        :param voltage: Retained phase voltages in pu.
        :param q: Total reactive injection of each regulated group in system pu.
        """
        v1: CxVec = voltage[self.phases] @ self.rotation.conj() / 3.0
        passive_current: np.ndarray = -np.einsum('nij,nj->ni', self.yabc, voltage[self.phases])
        passive_power: CxVec = np.sum(voltage[self.phases] * passive_current.conj(), axis=1) / 3.0
        # P/Q are total terminal injections, including the powers absorbed by Z0/Z2.
        i1: CxVec = np.conj((self.p + 1j * q - passive_power) / v1)
        currents[self.phases] += (i1[:, None] * self.rotation + passive_current) * self.sbase / 3.0
        # Reuse the same U1 projection and ABC rotation for controlled static injections.
        # Their Q is an explicit function of U1, so no additional Newton unknown is needed.
        droop_v1: CxVec = voltage[self.droop_phases] @ self.rotation.conj() / 3.0
        droop_i1: CxVec = np.conj(self.static_droop.power(droop_v1) / droop_v1)
        np.add.at(currents, self.droop_phases,
                  droop_i1[:, None] * self.rotation * self.sbase / 3.0)

    def residual(self, voltage: CxVec, q: Vec) -> Vec:
        """Return U1 constraints, or fixed Q constraints after a capability limit.

        :param voltage: Retained phase voltages in pu.
        :param q: Total group reactive injection in system pu.
        :return: One residual per regulated bus.
        """
        v1: CxVec = voltage[self.phases] @ self.rotation.conj() / 3.0
        return np.where(self.limited, q - self.qbound, np.abs(v1) - self.vset)

    def enforce_limits(self) -> bool:
        """Latch violated Q limits, following the existing one-way PV-to-PQ policy.

        :return: Whether any voltage constraint changed to fixed Q.
        """
        violated: BoolVec = ~self.limited & ((self.q < self.qmin) | (self.q > self.qmax))
        self.qbound[violated] = np.clip(self.q, self.qmin, self.qmax)[violated]
        self.limited |= violated
        return bool(np.any(violated))
