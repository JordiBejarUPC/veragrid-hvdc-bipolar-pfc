# This Source Code Form is subject to the terms of the Mozilla Public
# License, v. 2.0. If a copy of the MPL was not distributed with this
# file, You can obtain one at https://mozilla.org/MPL/2.0/.
# SPDX-License-Identifier: MPL-2.0
import pandas as pd
import networkx as nx
from scipy.sparse import lil_matrix, csc_matrix

from typing import List, Sequence

from VeraGridEngine.Devices.multi_circuit import MultiCircuit
from VeraGridEngine.Devices.Branches.branch import Branch, BranchType
from VeraGridEngine.Devices.Substation.bus import Bus
from VeraGridEngine.Devices.types import BRANCH_TYPES
from VeraGridEngine.enumerations import DeviceType, SimulationTypes
from VeraGridEngine.Simulations.driver_template import DriverTemplate

pd.set_option('display.max_rows', 500)
pd.set_option('display.max_columns', 500)
pd.set_option('display.width', 1000)


def get_branches_of_bus(B, j):
    """
    Get the indices of the Branches connected to the bus j
    :param B: Branch-bus CSC matrix
    :param j: bus index
    :return: list of Branches in the bus
    """
    return [B.indices[k] for k in range(B.indptr[j], B.indptr[j + 1])]


def _get_branch_type(branch: BRANCH_TYPES) -> BranchType:
    """
    Resolve the BranchType corresponding to a branch device.

    :param branch: Branch device instance
    :return: Matching BranchType enum member
    """
    if isinstance(branch, Branch):
        return branch.branch_type
    elif branch.device_type == DeviceType.LineDevice:
        return BranchType.Line
    elif branch.device_type == DeviceType.Transformer2WDevice:
        return BranchType.Transformer
    elif branch.device_type == DeviceType.SwitchDevice:
        return BranchType.Switch
    elif branch.device_type == DeviceType.DCLineDevice or branch.device_type == DeviceType.HVDCLineDevice:
        return BranchType.DCLine
    elif branch.device_type == DeviceType.VscDevice:
        return BranchType.VSC
    elif branch.device_type == DeviceType.UpfcDevice:
        return BranchType.UPFC
    elif branch.device_type == DeviceType.SeriesReactanceDevice:
        return BranchType.Reactance
    elif branch.device_type == DeviceType.WindingDevice:
        return BranchType.Winding
    else:
        return BranchType.Branch


def select_branches_to_reduce(
    circuit: MultiCircuit,
    rx_criteria: bool = True,
    rx_threshold: float = 1e-5,
    selected_types: BranchType | Sequence[BranchType] | set[BranchType] = BranchType.Branch,
) -> list[int]:
    """
    Find branches eligible for topology reduction.

    :param circuit: Circuit to inspect
    :param rx_criteria: Use the R + X threshold to select branches
    :param rx_threshold: Maximum R + X threshold
    :param selected_types: BranchType or collection of BranchType values to select
    :return: List of branch indices to remove
    """
    branches_to_remove_idx: list[int] = list()
    branches: list[BRANCH_TYPES] = circuit.get_branches()
    allowed_types: set[BranchType] = (
        {selected_types} if isinstance(selected_types, BranchType) else set(selected_types)
    )
    impedance_types: tuple[BranchType, ...] = (
        BranchType.Branch,
        BranchType.Line,
        BranchType.Transformer,
        BranchType.Reactance,
        BranchType.Winding,
    )

    for i in range(len(branches)):
        branch: BRANCH_TYPES = branches[i]
        branch_type: BranchType = _get_branch_type(branch)

        # Check if this branch is of the selected type
        if branch_type in allowed_types:
            if rx_criteria and branch_type in impedance_types:
                # Compute R + X and compare against threshold
                rx: float = float(branch.R + branch.X)
                if rx < rx_threshold:
                    branches_to_remove_idx.append(i)
                else:
                    pass
            else:
                # Switches or branches without R+X filtering are added directly
                branches_to_remove_idx.append(i)
        else:
            pass

    return branches_to_remove_idx


def reduce_grid_brute(circuit: MultiCircuit, removed_br_idx):
    """
    Remove the first branch found to be removed.
    this function is meant to be called until it returns false
    Args:
        circuit: Circuit to modify in-place
        removed_br_idx: branch index

    Returns: Nothing
    """

    # form C
    m = circuit.get_branch_number(add_vsc=False,
                                  add_hvdc=False,
                                  add_switch=True)
    n = len(circuit.buses)
    buses_dict = {bus: i for i, bus in enumerate(circuit.buses)}
    C = lil_matrix((m, n), dtype=int)
    graph = nx.DiGraph()

    # TODO: Fix the topology reduction with the GC example, see what is going on
    branches = circuit.get_branches()
    for i, elm in enumerate(branches):
        # get the from and to bus indices
        f = buses_dict[elm.bus_from]
        t = buses_dict[elm.bus_to]
        graph.add_edge(f, t)
        C[i, f] = 1
        C[i, t] = -1

    C = csc_matrix(C)

    # get branch buses
    bus_f = branches[removed_br_idx].bus_from
    bus_t = branches[removed_br_idx].bus_to
    f = buses_dict[bus_f]
    t = buses_dict[bus_t]

    updated_branches = list()

    # get the number of paths
    n_paths = len(list(nx.all_simple_paths(graph, f, t)))

    if n_paths == 1:  # if there is only one path, merge the buses

        # get the Branches that are connected to the bus f
        adjacent_br_idx = get_branches_of_bus(C, f)

        for k, modified_branch in enumerate(adjacent_br_idx):  # for each adjacent branch, reassign the removed bus

            # get the indices of the buses
            f2 = buses_dict[modified_branch.bus_from]
            t2 = buses_dict[modified_branch.bus_to]

            # re-assign the right bus
            if f2 == f:
                modified_branch.bus_from = bus_t
            elif t2 == f:
                modified_branch.bus_to = bus_t

            # copy the state of the removed branch
            modified_branch.active = branches[removed_br_idx].active

            # remember the updated Branches
            updated_branches.append(modified_branch)

        # merge buses
        circuit.merge_buses(bus1=bus_t, bus2=bus_f)
        updated_bus = bus_t

        # delete_with_dialogue bus
        removed_bus = circuit.buses.pop(f)

        # delete the branch and that's it
        removed_branch = branches.pop(removed_br_idx)

    else:
        # delete the branch and that's it
        removed_branch = branches.pop(removed_br_idx)
        removed_bus = None
        updated_bus = None

    # return the removed branch and the possible removed bus
    return removed_branch, removed_bus, updated_bus, updated_branches


def reduce_buses(circuit: MultiCircuit, buses_to_reduce: List[Bus], text_func=None, prog_func=None):
    """
    Reduce the uses in the grid
    This function removes the buses but whenever a bus is removed, the devices connected to it
    are inherited by the bus of higher voltage that is connected.
    If the bus is isolated, those devices are lost.
    :param circuit: MultiCircuit instance
    :param buses_to_reduce: list of Bus objects
    :param text_func:
    :param prog_func:
    :return: Nothing
    """

    if text_func is not None:
        text_func('Removing and merging buses...')

    # create dictionary of bus relationships
    bus_bus = dict()
    branches = circuit.get_branches()
    for branch in branches:
        f = branch.bus_from
        t = branch.bus_to

        # add that "t" is related to "f"
        if f in bus_bus.keys():
            bus_bus[f].append(t)
        else:
            bus_bus[f] = [t]

        # add that "f" is related to "t"
        if t in bus_bus.keys():
            bus_bus[t].append(f)
        else:
            bus_bus[t] = [f]

    # sort on voltage
    for bus, related in bus_bus.items():
        related.sort(key=lambda x: x.Vnom, reverse=True)

    buses_merged = list()

    # delete
    total = len(buses_to_reduce)
    for k, bus in enumerate(buses_to_reduce):

        if bus in bus_bus.keys():
            related_buses = bus_bus[bus]

            if len(related_buses) > 0:
                selected = related_buses.pop(0)
                while selected not in circuit.buses and len(related_buses) > 0:
                    selected = related_buses.pop(0)

                # merge the bus with the selected one
                print('Assigning', bus.name, 'to', selected.name)
                circuit.merge_buses(bus1=selected, bus2=bus)

                # remember the buses that keep the devices
                buses_merged.append(selected)

                # delete_with_dialogue the bus from the circuit and the dictionary
                circuit.delete_bus(bus, delete_associated=True)
                bus_bus.__delitem__(bus)
            else:
                # the bus is isolated, so delete_with_dialogue it
                circuit.delete_bus(bus, delete_associated=True)

        else:
            # the bus is isolated, so delete_with_dialogue it
            circuit.delete_bus(bus, delete_associated=True)

        if text_func is not None:
            text_func('Removing ' + bus.name + '...')

        if prog_func is not None:
            prog_func((k + 1) / total * 100.0)

    return buses_merged


class TopologyReductionOptions:
    """
    TopologyReductionOptions
    """
    __slots__ = (
        "rx_criteria",
        "rx_threshold",
        "selected_type",
    )

    def __init__(self, rx_criteria=False, rx_threshold=1e-5, selected_types=BranchType.Branch):
        """
        Topology reduction options
        :param rx_criteria:
        :param rx_threshold:
        :param selected_types:
        """

        self.rx_criteria = rx_criteria
        self.rx_threshold = rx_threshold
        self.selected_type = selected_types


class TopologyReduction(DriverTemplate):
    __slots__ = ("br_to_remove",)

    tpe = SimulationTypes.TopologyReduction_run

    def __init__(self, grid: MultiCircuit, branch_indices):
        """
        Topology reduction driver
        :param grid: MultiCircuit instance
        :param branch_indices: indices of branches to reduce
        """
        DriverTemplate.__init__(self, grid=grid)

        self.br_to_remove = branch_indices

        self.__cancel__ = False

    def run(self):
        """
        Run the monte carlo simulation
        @return:
        """
        self.tic()
        self.report_text("Compiling and configuring...")
        self.report_progress(0.0)
        self.report_text('Detecting which Branches to delete...')

        # sort the Branches in reverse order
        self.br_to_remove.sort(reverse=True)

        total = len(self.br_to_remove)

        # for every branch in reverse order...
        for i, br_idx in enumerate(self.br_to_remove):
            # delete_with_dialogue branch
            removed_branch, removed_bus, updated_bus, updated_branches = reduce_grid_brute(circuit=self.grid,
                                                                                           removed_br_idx=br_idx)

            # display progress
            self.report_text('Removed branch ' + str(br_idx) + ': ' + removed_branch.name)
            self.report_progress2(i, total)

        self.toc()

    def cancel(self) -> None:
        """
        Cancel the simulation

        :return: None
        """
        self.__cancel__ = True


class DeleteAndReduce(DriverTemplate):
    __slots__ = (
        "objects",
        "sel_idx",
        "buses_merged",
    )

    def __init__(self, grid: MultiCircuit, objects, sel_idx):
        """

        :param grid:
        :param objects: list of objects to reduce (buses in this cases)
        :param sel_idx: indices
        """
        DriverTemplate.__init__(self, grid=grid)

        self.objects = objects

        self.sel_idx = sel_idx

        self.buses_merged = list()

        self.__cancel__ = False

    def run(self):
        """
        Run the monte carlo simulation
        @return:
        """
        self.tic()
        self.report_text("Compiling and configuring...")
        self._is_running = True
        self.report_progress(0.0)
        self.report_text('Detecting which Branches to delete...')

        # get the selected buses
        buses = [self.objects[idx.row()] for idx in self.sel_idx]

        # reduce
        self.buses_merged = reduce_buses(circuit=self.grid,
                                         buses_to_reduce=buses,
                                         text_func=self.report_text,
                                         prog_func=self.report_progress)

        # display progress
        self.report_done()
        self._is_running = False
        self.toc()

    def cancel(self) -> None:
        """
        Cancel the simulation

        :return: None
        """
        self.__cancel__ = True

    def start(self):
        self.run()
