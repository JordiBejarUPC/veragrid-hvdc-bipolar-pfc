# This Source Code Form is subject to the terms of the Mozilla Public
# License, v. 2.0. If a copy of the MPL was not distributed with this
# file, You can obtain one at https://mozilla.org/MPL/2.0/.
# SPDX-License-Identifier: MPL-2.0
from __future__ import annotations

from typing import Union
import numpy as np
from PySide6 import QtCore, QtGui
import VeraGridEngine.Devices as dev
import VeraGridEngine.Simulations as sim
import VeraGrid.Gui.Visualization.visualization as viz
from VeraGridEngine.enumerations import SimulationTypes, Colormaps, DeviceType, MethodShortCircuit
from VeraGridEngine.Devices.Diagrams.schematic_diagram import SchematicDiagram
from VeraGridEngine.Simulations import PowerFlowResults, ContinuationPowerFlowResults, PowerFlowTimeSeriesResults
from VeraGridEngine.Simulations.PowerFlow3ph.power_flow_results_3ph import PowerFlowResults3Ph
from VeraGridEngine.Simulations.PowerFlow3ph.power_flow_ts_results_3ph import PowerFlowTimeSeriesResults3Ph
from VeraGridEngine.Simulations.ProtectionCoordination.protection_sequence_driver import ProtectionSequenceResults
from VeraGridEngine.Simulations.StateEstimation.state_estimation_results import StateEstimationResults
from VeraGrid.Gui.Diagrams.SchematicWidget.Branches.line_graphics_template import LineGraphicTemplateItem
from VeraGrid.Gui.Diagrams.SchematicWidget.Substation.bus_graphics import BusGraphicItem


class DiagramColouring:
    """Colour the owning diagram using results from its GUI session."""

    __slots__ = ()

    def colour_diagram(self, allow_popups: bool = True) -> None:
        """Colour this diagram using its selected study and time.

        :param allow_popups: Whether colouring may display warnings.
        :return: None.
        """
        if self.results_combo.currentIndex() >= 0:
            offset: int = max(0, self.time_slider.minimum())
            value: int = self.time_slider.value() - offset
            self.grid_colour_function(current_study=self.results_combo.currentData(),
                                      t_idx=value if value >= 0 else None,
                                      allow_popups=allow_popups)
        else:
            pass

    def pf_colouring(self, results: PowerFlowResults,
                     cmap: Colormaps,
                     use_flow_based_width: bool = False,
                     min_branch_width: int = 2,
                     max_branch_width: int = 5,
                     min_bus_width: int = 2,
                     max_bus_width: int = 5) -> None:
        """

        :param results:
        :param cmap:
        :param use_flow_based_width:
        :param min_branch_width:
        :param max_branch_width:
        :param min_bus_width:
        :param max_bus_width:
        :return:
        """
        bus_active = self.gui.circuit.get_bus_actives(t_idx=None, scn_idx=self.gui.database_tab.get_time_series_scn_idx())
        br_active = self.gui.circuit.get_branch_actives(t_idx=None, scn_idx=self.gui.database_tab.get_time_series_scn_idx(), add_vsc=False, add_hvdc=False, add_switch=True)
        hvdc_active = self.gui.circuit.get_hvdc_actives(t_idx=None, scn_idx=self.gui.database_tab.get_time_series_scn_idx())
        vsc_active = self.gui.circuit.get_converter_actives(t_idx=None, scn_idx=self.gui.database_tab.get_time_series_scn_idx())

        return self.colour_results(
            Sbus=results.Sbus,
            bus_active=bus_active,
            Sf=results.Sf,
            St=results.St,
            voltages=results.voltage,
            loadings=np.abs(results.loading),
            types=results.bus_types,
            losses=results.losses,
            br_active=br_active,
            hvdc_Pf=results.Pf_hvdc,
            hvdc_Pt=results.Pt_hvdc,
            hvdc_losses=results.losses_hvdc,
            hvdc_loading=results.loading_hvdc,
            hvdc_active=hvdc_active,
            vsc_Pf=results.Pfp_vsc,
            vsc_Pfn=results.Pfn_vsc,
            vsc_Pt=results.St_vsc.real,
            vsc_Qt=results.St_vsc.imag,
            vsc_losses=results.losses_vsc,
            vsc_loading=results.loading_vsc,
            vsc_active=vsc_active,
            ma=results.tap_module,
            tau=results.tap_angle,
            use_flow_based_width=use_flow_based_width,
            min_branch_width=min_branch_width,
            max_branch_width=max_branch_width,
            min_bus_width=min_bus_width,
            max_bus_width=max_bus_width,
            cmap=cmap,
            gen_p=results.gen_p,
            gen_q=results.gen_q,
            gen_names=results.gen_names,
            battery_p=results.battery_p,
            battery_q=results.battery_q,
            battery_names=results.batt_names,
            shunt_q=results.shunt_q,
            shunt_names=results.sh_names
        )

    def pf_3ph_colouring(self, results: PowerFlowResults3Ph,
                         cmap: Colormaps,
                         use_flow_based_width: bool = False,
                         min_branch_width: int = 2,
                         max_branch_width: int = 5,
                         min_bus_width: int = 2,
                         max_bus_width: int = 5) -> None:
        """

        :param results:
        :param cmap:
        :param use_flow_based_width:
        :param min_branch_width:
        :param max_branch_width:
        :param min_bus_width:
        :param max_bus_width:
        :return:
        """
        bus_active = self.gui.circuit.get_bus_actives(t_idx=None, scn_idx=self.gui.database_tab.get_time_series_scn_idx())
        br_active = self.gui.circuit.get_branch_actives(t_idx=None, scn_idx=self.gui.database_tab.get_time_series_scn_idx(), add_vsc=False, add_hvdc=False, add_switch=True)
        hvdc_active = self.gui.circuit.get_hvdc_actives(t_idx=None, scn_idx=self.gui.database_tab.get_time_series_scn_idx())
        vsc_active = self.gui.circuit.get_converter_actives(t_idx=None, scn_idx=self.gui.database_tab.get_time_series_scn_idx())

        return self.colour_results_3ph(
            SbusA=results.Sbus_A,
            SbusB=results.Sbus_B,
            SbusC=results.Sbus_C,
            voltagesA=results.voltage_A,
            voltagesB=results.voltage_B,
            voltagesC=results.voltage_C,
            bus_active=bus_active,
            types=results.bus_types,
            SfA=results.Sf_A,
            SfB=results.Sf_B,
            SfC=results.Sf_C,
            StA=results.St_A,
            StB=results.St_B,
            StC=results.St_C,
            loadingsA=results.loading_A,
            loadingsB=results.loading_B,
            loadingsC=results.loading_C,
            lossesA=results.losses_A,
            lossesB=results.losses_B,
            lossesC=results.losses_C,
            br_active=br_active,
            ma=results.tap_module,
            tau=results.tap_angle,
            hvdc_PfA=results.Pf_hvdc_A,
            hvdc_PfB=results.Pf_hvdc_B,
            hvdc_PfC=results.Pf_hvdc_C,
            hvdc_PtA=results.Pt_hvdc_A,
            hvdc_PtB=results.Pt_hvdc_B,
            hvdc_PtC=results.Pt_hvdc_C,
            hvdc_losses=results.losses_hvdc,
            hvdc_loading=results.loading_hvdc,
            hvdc_active=hvdc_active,
            vsc_Pf=results.Pfp_vsc,
            vsc_PtA=results.St_vsc_A.real,
            vsc_PtB=results.St_vsc_B.real,
            vsc_PtC=results.St_vsc_C.real,
            vsc_QtA=results.St_vsc_A.imag,
            vsc_QtB=results.St_vsc_B.imag,
            vsc_QtC=results.St_vsc_C.imag,
            vsc_losses=results.losses_vsc,
            vsc_loading=results.loading_vsc,
            vsc_active=vsc_active,
            loading_label='loading',
            use_flow_based_width=use_flow_based_width,
            min_branch_width=min_branch_width,
            max_branch_width=max_branch_width,
            min_bus_width=min_bus_width,
            max_bus_width=max_bus_width,
            cmap=cmap,
            gen_q_a=results.gen_q_A,
            gen_q_b=results.gen_q_B,
            gen_q_c=results.gen_q_C,
            gen_names=results.gen_names,
            battery_q_a=results.battery_q_A,
            battery_q_b=results.battery_q_B,
            battery_q_c=results.battery_q_C,
            battery_names=results.batt_names,
            shunt_q_a=results.shunt_q_A,
            shunt_q_b=results.shunt_q_B,
            shunt_q_c=results.shunt_q_C,
            shunt_names=results.sh_names)

    def se_colouring(self, results: StateEstimationResults,
                     cmap: Colormaps,
                     use_flow_based_width: bool = False,
                     min_branch_width: int = 2,
                     max_branch_width: int = 5,
                     min_bus_width: int = 2,
                     max_bus_width: int = 5) -> None:
        """

        :param results:
        :param cmap:
        :param use_flow_based_width:
        :param min_branch_width:
        :param max_branch_width:
        :param min_bus_width:
        :param max_bus_width:
        :return:
        """
        bus_active = self.gui.circuit.get_bus_actives(t_idx=None, scn_idx=self.gui.database_tab.get_time_series_scn_idx())
        br_active = self.gui.circuit.get_branch_actives(t_idx=None, scn_idx=self.gui.database_tab.get_time_series_scn_idx(), add_vsc=False, add_hvdc=False, add_switch=True)
        hvdc_active = self.gui.circuit.get_hvdc_actives(t_idx=None, scn_idx=self.gui.database_tab.get_time_series_scn_idx())
        vsc_active = self.gui.circuit.get_converter_actives(t_idx=None, scn_idx=self.gui.database_tab.get_time_series_scn_idx())

        return self.colour_results(
            Sbus=results.Sbus,
            bus_active=bus_active,
            Sf=results.Sf,
            St=results.St,
            voltages=results.voltage,
            loadings=np.abs(results.loading),
            types=results.bus_types,
            losses=results.losses,
            br_active=br_active,
            hvdc_Pf=results.Pf_hvdc,
            hvdc_Pt=results.Pt_hvdc,
            hvdc_losses=results.losses_hvdc,
            hvdc_loading=results.loading_hvdc,
            hvdc_active=hvdc_active,
            vsc_Pf=results.Pf_vsc,
            vsc_Pt=results.St_vsc.real,
            vsc_Qt=results.St_vsc.imag,
            vsc_losses=results.losses_vsc,
            vsc_loading=results.loading_vsc,
            vsc_active=vsc_active,
            ma=results.tap_module,
            tau=results.tap_angle,
            use_flow_based_width=use_flow_based_width,
            min_branch_width=min_branch_width,
            max_branch_width=max_branch_width,
            min_bus_width=min_bus_width,
            max_bus_width=max_bus_width,
            cmap=cmap,
            gen_p=None,
            gen_q=results.gen_q,
            gen_names=results.gen_names,
            battery_p=None,
            battery_q=results.battery_q,
            battery_names=results.batt_names,
            shunt_q=results.shunt_q,
            shunt_names=results.sh_names
        )

    def pf_ts_colouring(self, t_idx: int,
                        results: PowerFlowTimeSeriesResults, cmap: Colormaps,
                        use_flow_based_width: bool = False,
                        min_branch_width: int = 2,
                        max_branch_width: int = 5,
                        min_bus_width: int = 2,
                        max_bus_width: int = 5) -> None:
        """

        :param t_idx:
        :param results:
        :param cmap:
        :param use_flow_based_width:
        :param min_branch_width:
        :param max_branch_width:
        :param min_bus_width:
        :param max_bus_width:
        :return:
        """
        bus_active = self.gui.circuit.get_bus_actives(t_idx=t_idx, scn_idx=self.gui.database_tab.get_time_series_scn_idx())
        br_active = self.gui.circuit.get_branch_actives(t_idx=t_idx, scn_idx=self.gui.database_tab.get_time_series_scn_idx(), add_vsc=False, add_hvdc=False, add_switch=True)
        hvdc_active = self.gui.circuit.get_hvdc_actives(t_idx=t_idx, scn_idx=self.gui.database_tab.get_time_series_scn_idx())
        vsc_active = self.gui.circuit.get_converter_actives(t_idx=t_idx, scn_idx=self.gui.database_tab.get_time_series_scn_idx())

        return self.colour_results(Sbus=results.S[t_idx, :],
                                             bus_active=bus_active,
                                             Sf=results.Sf[t_idx, :],
                                             St=results.St[t_idx, :],
                                             voltages=results.voltage[t_idx, :],
                                             loadings=np.abs(results.loading[t_idx, :]),
                                             types=results.bus_types,
                                             losses=results.losses[t_idx, :],
                                             br_active=br_active,
                                             hvdc_Pf=results.hvdc_Pf[t_idx, :],
                                             hvdc_Pt=results.hvdc_Pt[t_idx, :],
                                             hvdc_losses=results.hvdc_losses[t_idx, :],
                                             hvdc_loading=results.hvdc_loading[t_idx, :],
                                             hvdc_active=hvdc_active,
                                             vsc_Pf=results.Pf_vsc[t_idx, :],
                                             vsc_Pfn=results.Pfn_vsc[t_idx, :],
                                             vsc_Pt=results.St_vsc[t_idx, :].real,
                                             vsc_Qt=results.St_vsc[t_idx, :].imag,
                                             vsc_losses=results.losses_vsc[t_idx, :],
                                             vsc_loading=results.loading_vsc[t_idx, :],
                                             vsc_active=vsc_active,
                                             use_flow_based_width=use_flow_based_width,
                                             min_branch_width=min_branch_width,
                                             max_branch_width=max_branch_width,
                                             min_bus_width=min_bus_width,
                                             max_bus_width=max_bus_width,
                                             cmap=cmap,
                                             gen_p=results.gen_p[t_idx, :],
                                             gen_q=results.gen_q[t_idx, :],
                                             gen_names=results.gen_names,
                                             battery_p=results.battery_p[t_idx, :],
                                             battery_q=results.battery_q[t_idx, :],
                                             battery_names=results.batt_names,
                                             shunt_q=results.shunt_q[t_idx, :],
                                             shunt_names=results.sh_names,
                                             t_idx=t_idx)

    def pf_3ph_ts_colouring(self, t_idx: int,
                            results: PowerFlowTimeSeriesResults3Ph, cmap: Colormaps,
                            use_flow_based_width: bool = False,
                            min_branch_width: int = 2,
                            max_branch_width: int = 5,
                            min_bus_width: int = 2,
                            max_bus_width: int = 5) -> None:
        """

        :param t_idx:
        :param results:
        :param cmap:
        :param use_flow_based_width:
        :param min_branch_width:
        :param max_branch_width:
        :param min_bus_width:
        :param max_bus_width:
        :return:
        """
        bus_active = self.gui.circuit.get_bus_actives(t_idx=t_idx, scn_idx=self.gui.database_tab.get_time_series_scn_idx())
        br_active = self.gui.circuit.get_branch_actives(t_idx=t_idx, scn_idx=self.gui.database_tab.get_time_series_scn_idx(), add_vsc=False, add_hvdc=False, add_switch=True)
        hvdc_active = self.gui.circuit.get_hvdc_actives(t_idx=t_idx, scn_idx=self.gui.database_tab.get_time_series_scn_idx())
        vsc_active = self.gui.circuit.get_converter_actives(t_idx=t_idx, scn_idx=self.gui.database_tab.get_time_series_scn_idx())

        return self.colour_results_3ph(
            SbusA=results.Sbus_A[t_idx, :],
            SbusB=results.Sbus_B[t_idx, :],
            SbusC=results.Sbus_C[t_idx, :],
            voltagesA=results.voltage_A[t_idx, :],
            voltagesB=results.voltage_B[t_idx, :],
            voltagesC=results.voltage_C[t_idx, :],
            bus_active=bus_active,
            types=results.bus_types,
            SfA=results.Sf_A[t_idx, :],
            SfB=results.Sf_B[t_idx, :],
            SfC=results.Sf_C[t_idx, :],
            StA=results.St_A[t_idx, :],
            StB=results.St_B[t_idx, :],
            StC=results.St_C[t_idx, :],
            loadingsA=results.loading_A[t_idx, :],
            loadingsB=results.loading_B[t_idx, :],
            loadingsC=results.loading_C[t_idx, :],
            lossesA=results.losses_A[t_idx, :],
            lossesB=results.losses_B[t_idx, :],
            lossesC=results.losses_C[t_idx, :],
            br_active=br_active,
            ma=results.tap_module[t_idx, :],
            tau=results.tap_angle[t_idx, :],
            hvdc_PfA=results.Pf_hvdc_A[t_idx, :],
            hvdc_PfB=results.Pf_hvdc_B[t_idx, :],
            hvdc_PfC=results.Pf_hvdc_C[t_idx, :],
            hvdc_PtA=results.Pt_hvdc_A[t_idx, :],
            hvdc_PtB=results.Pt_hvdc_B[t_idx, :],
            hvdc_PtC=results.Pt_hvdc_C[t_idx, :],
            hvdc_losses=results.losses_hvdc[t_idx, :],
            hvdc_loading=results.loading_hvdc[t_idx, :],
            hvdc_active=hvdc_active,
            vsc_Pf=results.Pfp_vsc[t_idx, :],
            vsc_PtA=results.St_vsc_A[t_idx, :].real,
            vsc_PtB=results.St_vsc_B[t_idx, :].real,
            vsc_PtC=results.St_vsc_C[t_idx, :].real,
            vsc_QtA=results.St_vsc_A[t_idx, :].imag,
            vsc_QtB=results.St_vsc_B[t_idx, :].imag,
            vsc_QtC=results.St_vsc_C[t_idx, :].imag,
            vsc_losses=results.losses_vsc[t_idx, :],
            vsc_loading=results.loading_vsc[t_idx, :],
            vsc_active=vsc_active,
            loading_label='loading',
            use_flow_based_width=use_flow_based_width,
            min_branch_width=min_branch_width,
            max_branch_width=max_branch_width,
            min_bus_width=min_bus_width,
            max_bus_width=max_bus_width,
            cmap=cmap,
            gen_q_a=results.gen_q_A[t_idx, :],
            gen_q_b=results.gen_q_B[t_idx, :],
            gen_q_c=results.gen_q_C[t_idx, :],
            gen_names=results.gen_names,
            battery_q_a=results.battery_q_A[t_idx, :],
            battery_q_b=results.battery_q_B[t_idx, :],
            battery_q_c=results.battery_q_C[t_idx, :],
            battery_names=results.batt_names,
            shunt_q_a=results.shunt_q_A[t_idx, :],
            shunt_q_b=results.shunt_q_B[t_idx, :],
            shunt_q_c=results.shunt_q_C[t_idx, :],
            shunt_names=results.sh_names)

    def cpf_colouring(self, results: ContinuationPowerFlowResults, cmap: Colormaps,
                      use_flow_based_width: bool = False,
                      min_branch_width: int = 2,
                      max_branch_width: int = 5,
                      min_bus_width: int = 2,
                      max_bus_width: int = 5) -> None:
        """

        :param results:
        :param cmap:
        :param use_flow_based_width:
        :param min_branch_width:
        :param max_branch_width:
        :param min_bus_width:
        :param max_bus_width:
        :return:
        """
        bus_active = self.gui.circuit.get_bus_actives(t_idx=None, scn_idx=self.gui.database_tab.get_time_series_scn_idx())
        br_active = self.gui.circuit.get_branch_actives(t_idx=None, scn_idx=self.gui.database_tab.get_time_series_scn_idx(), add_vsc=False, add_hvdc=False, add_switch=True)
        hvdc_active = self.gui.circuit.get_hvdc_actives(t_idx=None, scn_idx=self.gui.database_tab.get_time_series_scn_idx())
        vsc_active = self.gui.circuit.get_converter_actives(t_idx=None, scn_idx=self.gui.database_tab.get_time_series_scn_idx())

        if results.Sbus.shape[0] > 0:
            return self.colour_results(Sbus=results.Sbus[-1, :],
                                                 bus_active=bus_active,
                                                 Sf=results.Sf[-1, :],
                                                 St=results.St[-1, :],
                                                 voltages=results.voltages[-1, :],
                                                 types=results.bus_types,
                                                 loadings=np.abs(results.loading[-1, :]),
                                                 br_active=br_active,
                                                 hvdc_Pf=None,
                                                 hvdc_Pt=None,
                                                 hvdc_losses=None,
                                                 hvdc_loading=None,
                                                 hvdc_active=hvdc_active,
                                                 use_flow_based_width=use_flow_based_width,
                                                 min_branch_width=min_branch_width,
                                                 max_branch_width=max_branch_width,
                                                 min_bus_width=min_bus_width,
                                                 max_bus_width=max_bus_width,
                                                 cmap=cmap)

    def spf_colouring(self, results: sim.StochasticPowerFlowResults, cmap: Colormaps,
                      use_flow_based_width: bool = False,
                      min_branch_width: int = 2,
                      max_branch_width: int = 5,
                      min_bus_width: int = 2,
                      max_bus_width: int = 5) -> None:
        """

        :param results:
        :param cmap:
        :param use_flow_based_width:
        :param min_branch_width:
        :param max_branch_width:
        :param min_bus_width:
        :param max_bus_width:
        :return:
        """
        bus_active = self.gui.circuit.get_bus_actives(t_idx=None, scn_idx=self.gui.database_tab.get_time_series_scn_idx())
        br_active = self.gui.circuit.get_branch_actives(t_idx=None, scn_idx=self.gui.database_tab.get_time_series_scn_idx(), add_vsc=False, add_hvdc=False, add_switch=True)
        hvdc_active = self.gui.circuit.get_hvdc_actives(t_idx=None, scn_idx=self.gui.database_tab.get_time_series_scn_idx())
        vsc_active = self.gui.circuit.get_converter_actives(t_idx=None, scn_idx=self.gui.database_tab.get_time_series_scn_idx())

        return self.colour_results(Sbus=results.S_points.mean(axis=0),
                                             types=results.bus_types,
                                             voltages=results.V_points.mean(axis=0),
                                             bus_active=bus_active,
                                             loadings=np.abs(results.loading_points).mean(axis=0),
                                             Sf=results.Sbr_points.mean(axis=0),
                                             St=-results.Sbr_points.mean(axis=0),
                                             br_active=br_active,
                                             hvdc_Pf=None,
                                             hvdc_Pt=None,
                                             hvdc_losses=None,
                                             hvdc_loading=None,
                                             hvdc_active=None,
                                             use_flow_based_width=use_flow_based_width,
                                             min_branch_width=min_branch_width,
                                             max_branch_width=max_branch_width,
                                             min_bus_width=min_bus_width,
                                             max_bus_width=max_bus_width,
                                             cmap=cmap)

    def sc_colouring(self, results: sim.ShortCircuitResults,
                     cmap: Colormaps,
                     use_flow_based_width: bool = False,
                     min_branch_width: int = 2,
                     max_branch_width: int = 5,
                     min_bus_width: int = 2,
                     max_bus_width: int = 5,
                     sc_index: int = 0) -> None:
        """

        :param results:
        :param cmap:
        :param use_flow_based_width:
        :param min_branch_width:
        :param max_branch_width:
        :param min_bus_width:
        :param max_bus_width:
        :param sc_index:
        :return:
        """
        bus_active = self.gui.circuit.get_bus_actives(t_idx=None, scn_idx=self.gui.database_tab.get_time_series_scn_idx())
        br_active = self.gui.circuit.get_branch_actives(t_idx=None, scn_idx=self.gui.database_tab.get_time_series_scn_idx(), add_vsc=False, add_hvdc=False, add_switch=True)
        hvdc_active = self.gui.circuit.get_hvdc_actives(t_idx=None, scn_idx=self.gui.database_tab.get_time_series_scn_idx())
        vsc_active = self.gui.circuit.get_converter_actives(t_idx=None, scn_idx=self.gui.database_tab.get_time_series_scn_idx())
        method = self.gui.circuit.short_circuit_event[sc_index].method

        if method == MethodShortCircuit.phases:
            has_phase_results = (
                np.any(np.abs(results.voltageA[:, sc_index]) > 0.0)
                or np.any(np.abs(results.voltageB[:, sc_index]) > 0.0)
                or np.any(np.abs(results.voltageC[:, sc_index]) > 0.0)
            )
            if not has_phase_results and np.any(np.abs(results.voltage1[:, sc_index]) > 0.0):
                method = MethodShortCircuit.sequences
            else:
                return self.colour_results_3ph(
                    SbusA=results.SbusA[:, sc_index],
                    SbusB=results.SbusB[:, sc_index],
                    SbusC=results.SbusC[:, sc_index],
                    bus_active=bus_active,
                    SfA=results.SfA[:, sc_index],
                    SfB=results.SfB[:, sc_index],
                    SfC=results.SfC[:, sc_index],
                    StA=results.StA[:, sc_index],
                    StB=results.StB[:, sc_index],
                    StC=results.StC[:, sc_index],
                    voltagesA=results.voltageA[:, sc_index],
                    voltagesB=results.voltageB[:, sc_index],
                    voltagesC=results.voltageC[:, sc_index],
                    types=results.bus_types,
                    loadingsA=results.loadingA[:, sc_index],
                    loadingsB=results.loadingB[:, sc_index],
                    loadingsC=results.loadingC[:, sc_index],
                    lossesA=results.lossesA[:, sc_index],
                    lossesB=results.lossesB[:, sc_index],
                    lossesC=results.lossesC[:, sc_index],
                    br_active=br_active,
                    hvdc_PfA=results.hvdc_Pf[:, sc_index],
                    hvdc_PfB=results.hvdc_Pf[:, sc_index],
                    hvdc_PfC=results.hvdc_Pf[:, sc_index],
                    hvdc_PtA=results.hvdc_Pt[:, sc_index],
                    hvdc_PtB=results.hvdc_Pt[:, sc_index],
                    hvdc_PtC=results.hvdc_Pt[:, sc_index],
                    hvdc_losses=results.hvdc_losses[:, sc_index],
                    hvdc_loading=results.hvdc_loading[:, sc_index],
                    hvdc_active=hvdc_active,
                    vsc_Pf=results.vsc_Pfp[:, sc_index],
                    vsc_PtA=results.vsc_St.real[:, sc_index],
                    vsc_PtB=results.vsc_St.real[:, sc_index],
                    vsc_PtC=results.vsc_St.real[:, sc_index],
                    vsc_QtA=results.vsc_St.imag[:, sc_index],
                    vsc_QtB=results.vsc_St.imag[:, sc_index],
                    vsc_QtC=results.vsc_St.imag[:, sc_index],
                    vsc_losses=results.vsc_losses[:, sc_index],
                    vsc_loading=results.vsc_loading[:, sc_index],
                    vsc_active=vsc_active,
                    use_flow_based_width=use_flow_based_width,
                    min_branch_width=min_branch_width,
                    max_branch_width=max_branch_width,
                    min_bus_width=min_bus_width,
                    max_bus_width=max_bus_width,
                    cmap=cmap,
                )

        if method in (MethodShortCircuit.sequences, MethodShortCircuit.sequences_vsc):
            return self.colour_results(Sbus=results.Sbus1[:, sc_index],
                                                 bus_active=bus_active,
                                                 Sf=results.Sf1[:, sc_index],
                                                 St=results.St1[:, sc_index],
                                                 voltages=results.voltage1[:, sc_index],
                                                 types=results.bus_types,
                                                 loadings=results.loading1[:, sc_index],
                                                 br_active=br_active,
                                                 hvdc_Pf=None,
                                                 hvdc_Pt=None,
                                                 hvdc_losses=None,
                                                 hvdc_loading=None,
                                                 hvdc_active=hvdc_active,
                                                 vsc_Pf=results.vsc_Pfp[:, sc_index],
                                                 vsc_Pt=results.vsc_St.real[:, sc_index],
                                                 vsc_Qt=results.vsc_St.imag[:, sc_index],
                                                 vsc_losses=results.vsc_losses[:, sc_index],
                                                 vsc_loading=results.vsc_loading[:, sc_index],
                                                 vsc_active=vsc_active,
                                                 use_flow_based_width=use_flow_based_width,
                                                 min_branch_width=min_branch_width,
                                                 max_branch_width=max_branch_width,
                                                 min_bus_width=min_bus_width,
                                                 max_bus_width=max_bus_width,
                                                 cmap=cmap)

        return None

    def opf_colouring(self, results: sim.OptimalPowerFlowResults, cmap: Colormaps,
                      use_flow_based_width: bool = False,
                      min_branch_width: int = 2,
                      max_branch_width: int = 5,
                      min_bus_width: int = 2,
                      max_bus_width: int = 5) -> None:
        """

        :param results:
        :param cmap:
        :param use_flow_based_width:
        :param min_branch_width:
        :param max_branch_width:
        :param min_bus_width:
        :param max_bus_width:
        :return:
        """
        bus_active = self.gui.circuit.get_bus_actives(t_idx=None, scn_idx=self.gui.database_tab.get_time_series_scn_idx())
        br_active = self.gui.circuit.get_branch_actives(t_idx=None, scn_idx=self.gui.database_tab.get_time_series_scn_idx(), add_vsc=False, add_hvdc=False, add_switch=True)
        hvdc_active = self.gui.circuit.get_hvdc_actives(t_idx=None, scn_idx=self.gui.database_tab.get_time_series_scn_idx())
        vsc_active = self.gui.circuit.get_converter_actives(t_idx=None, scn_idx=self.gui.database_tab.get_time_series_scn_idx())

        return self.colour_results(Sbus=results.Sbus,
                                             voltages=results.voltage,
                                             bus_active=bus_active,
                                             loadings=results.loading,
                                             types=results.bus_types,

                                             Sf=results.Sf,
                                             St=results.St,
                                             br_active=br_active,

                                             hvdc_Pf=results.hvdc_Pf,
                                             hvdc_Pt=-results.hvdc_Pf,
                                             hvdc_loading=results.hvdc_loading,
                                             hvdc_active=hvdc_active,

                                             vsc_Pf=results.vsc_Pf,
                                             vsc_Pt=-results.vsc_Pf,
                                             vsc_Qt=np.zeros_like(results.vsc_Pf),
                                             vsc_loading=results.vsc_loading,
                                             vsc_active=vsc_active,

                                             fluid_node_p2x_flow=results.fluid_node_p2x_flow,
                                             fluid_node_current_level=results.fluid_node_current_level,
                                             fluid_node_spillage=results.fluid_node_spillage,
                                             fluid_node_flow_in=results.fluid_node_flow_in,
                                             fluid_node_flow_out=results.fluid_node_flow_out,
                                             fluid_path_flow=results.fluid_path_flow,
                                             fluid_injection_flow=results.fluid_injection_flow,
                                             use_flow_based_width=use_flow_based_width,
                                             min_branch_width=min_branch_width,
                                             max_branch_width=max_branch_width,
                                             min_bus_width=min_bus_width,
                                             max_bus_width=max_bus_width,
                                             cmap=cmap,
                                             gen_p=results.generator_power,
                                             gen_q=results.generator_reactive_power,
                                             gen_names=results.generator_names,
                                             battery_p=results.battery_power,
                                             battery_q=None,
                                             battery_names=results.battery_names,
                                             shunt_q=results.shunt_like_reactive_power,
                                             shunt_names=results.shunt_like_names)

    def opf_ts_colouring(self, t_idx: int,
                         results: sim.OptimalPowerFlowTimeSeriesResults,
                         cmap: Colormaps,
                         use_flow_based_width: bool = False,
                         min_branch_width: int = 2,
                         max_branch_width: int = 5,
                         min_bus_width: int = 2,
                         max_bus_width: int = 5) -> None:
        """

        :param t_idx:
        :param results:
        :param cmap:
        :param use_flow_based_width:
        :param min_branch_width:
        :param max_branch_width:
        :param min_bus_width:
        :param max_bus_width:
        :return:
        """
        bus_active = self.gui.circuit.get_bus_actives(t_idx=t_idx, scn_idx=self.gui.database_tab.get_time_series_scn_idx())
        br_active = self.gui.circuit.get_branch_actives(t_idx=t_idx, scn_idx=self.gui.database_tab.get_time_series_scn_idx(), add_vsc=False, add_hvdc=False, add_switch=True)
        hvdc_active = self.gui.circuit.get_hvdc_actives(t_idx=t_idx, scn_idx=self.gui.database_tab.get_time_series_scn_idx())
        vsc_active = self.gui.circuit.get_converter_actives(t_idx=t_idx, scn_idx=self.gui.database_tab.get_time_series_scn_idx())

        return self.colour_results(voltages=results.voltage[t_idx, :],
                                             Sbus=results.Sbus[t_idx, :],
                                             types=results.bus_types,
                                             bus_active=bus_active,
                                             Sf=results.Sf[t_idx, :],
                                             St=results.St[t_idx, :],
                                             loadings=np.abs(results.loading[t_idx, :]),
                                             br_active=br_active,
                                             hvdc_Pf=results.hvdc_Pf[t_idx, :],
                                             hvdc_Pt=-results.hvdc_Pf[t_idx, :],
                                             hvdc_loading=results.hvdc_loading[t_idx, :],
                                             hvdc_active=hvdc_active,
                                             fluid_node_p2x_flow=results.fluid_node_p2x_flow[t_idx, :],
                                             fluid_node_current_level=results.fluid_node_current_level[t_idx, :],
                                             fluid_node_spillage=results.fluid_node_spillage[t_idx, :],
                                             fluid_node_flow_in=results.fluid_node_flow_in[t_idx, :],
                                             fluid_node_flow_out=results.fluid_node_flow_out[t_idx, :],
                                             fluid_path_flow=results.fluid_path_flow[t_idx, :],
                                             fluid_injection_flow=results.fluid_injection_flow[t_idx, :],
                                             use_flow_based_width=use_flow_based_width,
                                             min_branch_width=min_branch_width,
                                             max_branch_width=max_branch_width,
                                             min_bus_width=min_bus_width,
                                             max_bus_width=max_bus_width,
                                             cmap=cmap,
                                             gen_p=results.generator_power[t_idx, :],
                                             gen_q=results.generator_reactive_power[t_idx, :],
                                             gen_names=results.generator_names,
                                             battery_p=results.battery_power[t_idx, :],
                                             battery_q=None,
                                             battery_names=results.battery_names,
                                             shunt_q=results.shunt_like_reactive_power[t_idx, :],
                                             shunt_names=results.shunt_like_names,
                                             t_idx=t_idx)

    def ntc_colouring(self, results: sim.OptimalNetTransferCapacityResults, cmap: Colormaps,
                      use_flow_based_width: bool = False,
                      min_branch_width: int = 2,
                      max_branch_width: int = 5,
                      min_bus_width: int = 2,
                      max_bus_width: int = 5) -> None:
        """

        :param results:
        :param cmap:
        :param use_flow_based_width:
        :param min_branch_width:
        :param max_branch_width:
        :param min_bus_width:
        :param max_bus_width:
        :return:
        """
        bus_active = self.gui.circuit.get_bus_actives(t_idx=None, scn_idx=self.gui.database_tab.get_time_series_scn_idx())
        br_active = self.gui.circuit.get_branch_actives(t_idx=None, scn_idx=self.gui.database_tab.get_time_series_scn_idx(), add_vsc=False, add_hvdc=False, add_switch=True)
        hvdc_active = self.gui.circuit.get_hvdc_actives(t_idx=None, scn_idx=self.gui.database_tab.get_time_series_scn_idx())
        vsc_active = self.gui.circuit.get_converter_actives(t_idx=None, scn_idx=self.gui.database_tab.get_time_series_scn_idx())

        return self.colour_results(Sbus=results.Sbus,
                                             voltages=results.voltage,
                                             bus_active=bus_active,
                                             loadings=results.loading,
                                             types=results.bus_types,

                                             Sf=results.Sf,
                                             St=results.St,
                                             br_active=br_active,

                                             hvdc_Pf=results.hvdc_Pf,
                                             hvdc_Pt=-results.hvdc_Pf,
                                             hvdc_loading=results.hvdc_loading,
                                             hvdc_active=hvdc_active,

                                             vsc_Pf=results.vsc_Pf,
                                             vsc_Pt=-results.vsc_Pf,
                                             vsc_loading=results.vsc_loading,
                                             vsc_active=vsc_active,

                                             use_flow_based_width=use_flow_based_width,
                                             min_branch_width=min_branch_width,
                                             max_branch_width=max_branch_width,
                                             min_bus_width=min_bus_width,
                                             max_bus_width=max_bus_width,
                                             cmap=cmap)

    def ntc_ts_colouring(self, t_idx: int,
                         results: sim.OptimalNetTransferCapacityTimeSeriesResults,
                         cmap: Colormaps,
                         use_flow_based_width: bool = False,
                         min_branch_width: int = 2,
                         max_branch_width: int = 5,
                         min_bus_width: int = 2,
                         max_bus_width: int = 5) -> None:
        """

        :param t_idx:
        :param results:
        :param cmap:
        :param use_flow_based_width:
        :param min_branch_width:
        :param max_branch_width:
        :param min_bus_width:
        :param max_bus_width:
        :return:
        """
        bus_active = self.gui.circuit.get_bus_actives(t_idx=t_idx, scn_idx=self.gui.database_tab.get_time_series_scn_idx())
        br_active = self.gui.circuit.get_branch_actives(t_idx=t_idx, scn_idx=self.gui.database_tab.get_time_series_scn_idx(), add_vsc=False, add_hvdc=False, add_switch=True)
        hvdc_active = self.gui.circuit.get_hvdc_actives(t_idx=t_idx, scn_idx=self.gui.database_tab.get_time_series_scn_idx())
        vsc_active = self.gui.circuit.get_converter_actives(t_idx=t_idx, scn_idx=self.gui.database_tab.get_time_series_scn_idx())

        return self.colour_results(voltages=results.voltage[t_idx, :],
                                             Sbus=results.Sbus[t_idx, :],
                                             types=np.ones(self.gui.circuit.get_bus_number(), dtype=int),
                                             bus_active=bus_active,
                                             Sf=results.Sf[t_idx, :],
                                             St=results.St[t_idx, :],
                                             loadings=np.abs(results.loading[t_idx, :]),
                                             br_active=br_active,
                                             hvdc_Pf=results.hvdc_Pf[t_idx, :],
                                             hvdc_Pt=-results.hvdc_Pf[t_idx, :],
                                             hvdc_loading=results.hvdc_loading[t_idx, :],
                                             hvdc_active=hvdc_active,
                                             vsc_Pf=results.vsc_Pf[t_idx, :],
                                             vsc_Pt=-results.vsc_Pf[t_idx, :],
                                             vsc_loading=results.vsc_loading[t_idx, :],
                                             vsc_active=vsc_active,
                                             use_flow_based_width=use_flow_based_width,
                                             min_branch_width=min_branch_width,
                                             max_branch_width=max_branch_width,
                                             min_bus_width=min_bus_width,
                                             max_bus_width=max_bus_width,
                                             cmap=cmap)

    def nc_ts_colouring(self, t_idx: int | None,
                        results: sim.NodalCapacityTimeSeriesResults,
                        cmap: Colormaps,
                        use_flow_based_width: bool = False,
                        min_branch_width: int = 2,
                        max_branch_width: int = 5,
                        min_bus_width: int = 2,
                        max_bus_width: int = 5) -> None:
        """

        :param t_idx:
        :param results:
        :param cmap:
        :param use_flow_based_width:
        :param min_branch_width:
        :param max_branch_width:
        :param min_bus_width:
        :param max_bus_width:
        :return:
        """
        t_idx2 = 0 if t_idx is None else t_idx
        bus_active = self.gui.circuit.get_bus_actives(t_idx=t_idx, scn_idx=self.gui.database_tab.get_time_series_scn_idx())
        br_active = self.gui.circuit.get_branch_actives(t_idx=t_idx, scn_idx=self.gui.database_tab.get_time_series_scn_idx(), add_vsc=False, add_hvdc=False, add_switch=True)
        hvdc_active = self.gui.circuit.get_hvdc_actives(t_idx=t_idx, scn_idx=self.gui.database_tab.get_time_series_scn_idx())
        vsc_active = self.gui.circuit.get_converter_actives(t_idx=t_idx, scn_idx=self.gui.database_tab.get_time_series_scn_idx())

        return self.colour_results(voltages=results.voltage[t_idx2, :],
                                             Sbus=results.Sbus[t_idx2, :],
                                             types=results.bus_types,
                                             bus_active=bus_active,
                                             Sf=results.Sf[t_idx2, :],
                                             St=results.St[t_idx2, :],
                                             loadings=np.abs(results.loading[t_idx2, :]),
                                             br_active=br_active,
                                             hvdc_Pf=results.hvdc_Pf[t_idx2, :],
                                             hvdc_Pt=-results.hvdc_Pf[t_idx2, :],
                                             hvdc_loading=results.hvdc_loading[t_idx2, :],
                                             hvdc_active=hvdc_active,
                                             use_flow_based_width=use_flow_based_width,
                                             min_branch_width=min_branch_width,
                                             max_branch_width=max_branch_width,
                                             min_bus_width=min_bus_width,
                                             max_bus_width=max_bus_width,
                                             cmap=cmap)

    def nc_colouring(self, results: sim.NodalCapacityResults,
                     cmap: Colormaps,
                     use_flow_based_width: bool = False,
                     min_branch_width: int = 2,
                     max_branch_width: int = 5,
                     min_bus_width: int = 2,
                     max_bus_width: int = 5) -> None:
        bus_active = self.gui.circuit.get_bus_actives(t_idx=None, scn_idx=self.gui.database_tab.get_time_series_scn_idx())
        br_active = self.gui.circuit.get_branch_actives(t_idx=None, scn_idx=self.gui.database_tab.get_time_series_scn_idx(), add_vsc=False, add_hvdc=False, add_switch=True)
        hvdc_active = self.gui.circuit.get_hvdc_actives(t_idx=None, scn_idx=self.gui.database_tab.get_time_series_scn_idx())

        return self.colour_results(voltages=results.voltage,
                                             Sbus=results.Sbus,
                                             types=results.bus_types,
                                             bus_active=bus_active,
                                             Sf=results.Sf,
                                             St=results.St,
                                             loadings=np.abs(results.loading),
                                             br_active=br_active,
                                             hvdc_Pf=results.hvdc_Pf,
                                             hvdc_Pt=-results.hvdc_Pf,
                                             hvdc_loading=results.hvdc_loading,
                                             hvdc_active=hvdc_active,
                                             use_flow_based_width=use_flow_based_width,
                                             min_branch_width=min_branch_width,
                                             max_branch_width=max_branch_width,
                                             min_bus_width=min_bus_width,
                                             max_bus_width=max_bus_width,
                                             cmap=cmap)

    def linpf_colouring(self, results: sim.LinearAnalysisResults, cmap: Colormaps,
                        use_flow_based_width: bool = False,
                        min_branch_width: int = 2,
                        max_branch_width: int = 5,
                        min_bus_width: int = 2,
                        max_bus_width: int = 5) -> None:
        """

        :param results:
        :param cmap:
        :param use_flow_based_width:
        :param min_branch_width:
        :param max_branch_width:
        :param min_bus_width:
        :param max_bus_width:
        :return:
        """
        bus_active = self.gui.circuit.get_bus_actives(t_idx=None, scn_idx=self.gui.database_tab.get_time_series_scn_idx())
        br_active = self.gui.circuit.get_branch_actives(t_idx=None, scn_idx=self.gui.database_tab.get_time_series_scn_idx(), add_vsc=False, add_hvdc=False, add_switch=True)
        hvdc_active = self.gui.circuit.get_hvdc_actives(t_idx=None, scn_idx=self.gui.database_tab.get_time_series_scn_idx())
        vsc_active = self.gui.circuit.get_converter_actives(t_idx=None, scn_idx=self.gui.database_tab.get_time_series_scn_idx())

        voltage = np.ones(self.gui.circuit.get_bus_number(), dtype=complex)

        return self.colour_results(voltages=voltage,
                                             Sbus=results.Sbus.astype(complex),
                                             types=results.bus_types.astype(int),
                                             bus_active=bus_active,
                                             Sf=results.Sf.astype(complex),
                                             St=-results.Sf.astype(complex),
                                             loadings=results.loading.astype(complex),
                                             br_active=br_active,
                                             hvdc_active=hvdc_active,
                                             loading_label='Loading',
                                             use_flow_based_width=use_flow_based_width,
                                             min_branch_width=min_branch_width,
                                             max_branch_width=max_branch_width,
                                             min_bus_width=min_bus_width,
                                             max_bus_width=max_bus_width,
                                             cmap=cmap)

    def linpf_ts_colouring(self, t_idx: int,
                           results: sim.LinearAnalysisTimeSeriesResults,
                           cmap: Colormaps,
                           use_flow_based_width: bool = False,
                           min_branch_width: int = 2,
                           max_branch_width: int = 5,
                           min_bus_width: int = 2,
                           max_bus_width: int = 5) -> None:
        """

        :param t_idx:
        :param results:
        :param cmap:
        :param use_flow_based_width:
        :param min_branch_width:
        :param max_branch_width:
        :param min_bus_width:
        :param max_bus_width:
        :return:
        """
        bus_active = self.gui.circuit.get_bus_actives(t_idx=t_idx, scn_idx=self.gui.database_tab.get_time_series_scn_idx())
        br_active = self.gui.circuit.get_branch_actives(t_idx=t_idx, scn_idx=self.gui.database_tab.get_time_series_scn_idx(), add_vsc=False, add_hvdc=False, add_switch=True)
        hvdc_active = self.gui.circuit.get_hvdc_actives(t_idx=t_idx, scn_idx=self.gui.database_tab.get_time_series_scn_idx())
        vsc_active = self.gui.circuit.get_converter_actives(t_idx=t_idx, scn_idx=self.gui.database_tab.get_time_series_scn_idx())

        return self.colour_results(Sbus=results.S[t_idx],
                                             voltages=results.voltage[t_idx],
                                             types=results.bus_types,
                                             bus_active=bus_active,
                                             Sf=results.Sf[t_idx],
                                             St=-results.Sf[t_idx],
                                             loadings=np.abs(results.loading[t_idx]),
                                             br_active=br_active,
                                             hvdc_active=hvdc_active,
                                             use_flow_based_width=use_flow_based_width,
                                             min_branch_width=min_branch_width,
                                             max_branch_width=max_branch_width,
                                             min_bus_width=min_bus_width,
                                             max_bus_width=max_bus_width,
                                             cmap=cmap)

    def con_colouring(self, results: sim.ContingencyAnalysisResults, cmap: Colormaps,
                      use_flow_based_width: bool = False,
                      min_branch_width: int = 2,
                      max_branch_width: int = 5,
                      min_bus_width: int = 2,
                      max_bus_width: int = 5) -> None:
        """

        :param results:
        :param cmap:
        :param use_flow_based_width:
        :param min_branch_width:
        :param max_branch_width:
        :param min_bus_width:
        :param max_bus_width:
        :return:
        """
        bus_active = self.gui.circuit.get_bus_actives(t_idx=None, scn_idx=self.gui.database_tab.get_time_series_scn_idx())
        br_active = self.gui.circuit.get_branch_actives(t_idx=None, scn_idx=self.gui.database_tab.get_time_series_scn_idx(), add_vsc=False, add_hvdc=False, add_switch=True)
        hvdc_active = self.gui.circuit.get_hvdc_actives(t_idx=None, scn_idx=self.gui.database_tab.get_time_series_scn_idx())
        vsc_active = self.gui.circuit.get_converter_actives(t_idx=None, scn_idx=self.gui.database_tab.get_time_series_scn_idx())
        con_idx = 0
        return self.colour_results(Sbus=results.Sbus[con_idx, :],
                                             voltages=results.voltage[con_idx, :],
                                             types=results.bus_types,
                                             bus_active=bus_active,
                                             Sf=results.Sf[con_idx, :],
                                             St=-results.Sf[con_idx, :],
                                             loadings=np.abs(results.loading[con_idx, :]),
                                             br_active=br_active,
                                             hvdc_active=hvdc_active,
                                             use_flow_based_width=use_flow_based_width,
                                             min_branch_width=min_branch_width,
                                             max_branch_width=max_branch_width,
                                             min_bus_width=min_bus_width,
                                             max_bus_width=max_bus_width,
                                             cmap=cmap)

    def con_ts_colouring(self, t_idx: int,
                         results: sim.ContingencyAnalysisTimeSeriesResults,
                         cmap: Colormaps,
                         use_flow_based_width: bool = False,
                         min_branch_width: int = 2,
                         max_branch_width: int = 5,
                         min_bus_width: int = 2,
                         max_bus_width: int = 5) -> None:
        """

        :param t_idx:
        :param results:
        :param cmap:
        :param use_flow_based_width:
        :param min_branch_width:
        :param max_branch_width:
        :param min_bus_width:
        :param max_bus_width:
        :return:
        """
        bus_active = self.gui.circuit.get_bus_actives(t_idx=t_idx, scn_idx=self.gui.database_tab.get_time_series_scn_idx())
        br_active = self.gui.circuit.get_branch_actives(t_idx=t_idx, scn_idx=self.gui.database_tab.get_time_series_scn_idx(), add_vsc=False, add_hvdc=False, add_switch=True)
        hvdc_active = self.gui.circuit.get_hvdc_actives(t_idx=t_idx, scn_idx=self.gui.database_tab.get_time_series_scn_idx())
        vsc_active = self.gui.circuit.get_converter_actives(t_idx=t_idx, scn_idx=self.gui.database_tab.get_time_series_scn_idx())

        return self.colour_results(voltages=np.ones(results.nbus, dtype=complex),
                                             Sbus=results.S[t_idx, :].astype(complex),
                                             types=results.bus_types,
                                             bus_active=bus_active,
                                             Sf=results.max_flows[t_idx, :].astype(complex),
                                             St=-results.max_flows[t_idx, :].astype(complex),
                                             loadings=results.max_loading[t_idx].astype(complex),
                                             br_active=br_active,
                                             hvdc_active=hvdc_active,
                                             use_flow_based_width=use_flow_based_width,
                                             min_branch_width=min_branch_width,
                                             max_branch_width=max_branch_width,
                                             min_bus_width=min_bus_width,
                                             max_bus_width=max_bus_width,
                                             cmap=cmap)

    def node_group_colouring(self,
                             results: sim.NodeGroupsResults) -> None:
        """

        :param results:
        :return:
        """
        colours = viz.get_n_colours(n=len(results.groups_by_index))

        bus_graphics_dict = self.graphics_manager.get_device_type_dict(DeviceType.BusDevice)
        for c, group in enumerate(results.groups_by_index):
            for i in group:
                bus = self.gui.circuit.buses[i]
                bus_graphic: BusGraphicItem = bus_graphics_dict.get(bus.idtag, None)
                if bus_graphic is not None:
                    r, g, b, a = colours[c]
                    color = QtGui.QColor(r * 255, g * 255, b * 255, a * 255)
                    bus_graphic.set_tile_color(brush=color)
                    bus_graphic.setToolTip('Group ' + str(c))

    def default_colouring(self, t_idx: int | None,
                          cmap: Colormaps,
                          use_flow_based_width: bool = False,
                          min_branch_width: int = 2,
                          max_branch_width: int = 5,
                          min_bus_width: int = 2,
                          max_bus_width: int = 5) -> None:
        """

        :param t_idx:
        :param cmap:
        :param use_flow_based_width:
        :param min_branch_width:
        :param max_branch_width:
        :param min_bus_width:
        :param max_bus_width:
        :return:
        """
        nbus = self.gui.circuit.get_bus_number()
        nbr = self.gui.circuit.get_branch_number(add_vsc=False, add_hvdc=False, add_switch=True)
        nhvdc = self.gui.circuit.get_hvdc_number()
        nvsc = self.gui.circuit.get_converter_number()

        bus_active = self.gui.circuit.get_bus_actives(t_idx=t_idx, scn_idx=self.gui.database_tab.get_time_series_scn_idx())
        br_active = self.gui.circuit.get_branch_actives(t_idx=t_idx, scn_idx=self.gui.database_tab.get_time_series_scn_idx(), add_vsc=False, add_hvdc=False, add_switch=True)
        hvdc_active = self.gui.circuit.get_hvdc_actives(t_idx=t_idx, scn_idx=self.gui.database_tab.get_time_series_scn_idx())
        vsc_active = self.gui.circuit.get_converter_actives(t_idx=t_idx, scn_idx=self.gui.database_tab.get_time_series_scn_idx())

        if isinstance(self.diagram, SchematicDiagram):
            return self.colour_results(Sbus=np.zeros(nbus, dtype=complex),
                                                 voltages=np.ones(nbus, dtype=complex),
                                                 bus_active=bus_active,
                                                 Sf=np.zeros(nbr, dtype=complex),
                                                 St=np.zeros(nbr, dtype=complex),
                                                 loadings=np.zeros(nbr, dtype=complex),
                                                 br_active=br_active,
                                                 hvdc_active=hvdc_active,
                                                 hvdc_loading=np.zeros(nhvdc, dtype=float),
                                                 hvdc_Pf=np.zeros(nhvdc, dtype=float),
                                                 hvdc_Pt=np.zeros(nhvdc, dtype=float),
                                                 vsc_active=vsc_active,
                                                 vsc_loading=np.zeros(nvsc, dtype=float),
                                                 vsc_Pf=np.zeros(nvsc, dtype=float),
                                                 vsc_Pt=np.zeros(nvsc, dtype=float),
                                                 vsc_Qt=np.zeros(nvsc, dtype=float),
                                                 use_flow_based_width=use_flow_based_width,
                                                 min_branch_width=min_branch_width,
                                                 max_branch_width=max_branch_width,
                                                 min_bus_width=min_bus_width,
                                                 max_bus_width=max_bus_width,
                                                 cmap=cmap,
                                                 apply_bus_result_coloring=False)
        else:
            return self.colour_results(Sbus=np.zeros(nbus, dtype=complex),
                                                 voltages=np.ones(nbus, dtype=complex),
                                                 bus_active=bus_active,
                                                 Sf=np.zeros(nbr, dtype=complex),
                                                 St=np.zeros(nbr, dtype=complex),
                                                 loadings=np.zeros(nbr, dtype=complex),
                                                 br_active=br_active,
                                                 hvdc_active=hvdc_active,
                                                 hvdc_loading=np.zeros(nhvdc, dtype=float),
                                                 hvdc_Pf=np.zeros(nhvdc, dtype=float),
                                                 hvdc_Pt=np.zeros(nhvdc, dtype=float),
                                                 vsc_active=vsc_active,
                                                 vsc_loading=np.zeros(nvsc, dtype=float),
                                                 vsc_Pf=np.zeros(nvsc, dtype=float),
                                                 vsc_Pt=np.zeros(nvsc, dtype=float),
                                                 vsc_Qt=np.zeros(nvsc, dtype=float),
                                                 use_flow_based_width=use_flow_based_width,
                                                 min_branch_width=min_branch_width,
                                                 max_branch_width=max_branch_width,
                                                 min_bus_width=min_bus_width,
                                                 max_bus_width=max_bus_width,
                                                 cmap=cmap)

    def grid_colour_function(self,
                             current_study: SimulationTypes | str | None,
                             t_idx: Union[None, int],
                             allow_popups: bool = True) -> None:
        """
        Colour the schematic or the map
        :param current_study: Simulation type or label; None uses design colouring.
        :param t_idx: current time step (if None, the snapshot is taken)
        :param allow_popups: if true, messages me pop up
        """
        use_flow_based_width = self.diagram.use_flow_based_width
        min_branch_width = self.diagram.min_branch_width
        max_branch_width = self.diagram.max_branch_width
        min_bus_width = self.diagram.min_bus_width
        max_bus_width = self.diagram.max_bus_width
        cmap = self.diagram.palette
        normalized_current_study: SimulationTypes | None = None
        current_study_label: str
        simulation_type_candidate: SimulationTypes

        # Qt models in the source branch expose the enum value text, while the
        # target branch passes the enum itself. Normalize both public forms at
        # this GUI boundary so the dispatch below remains enum-based.
        if current_study is None:
            normalized_current_study = SimulationTypes.DesignView
            current_study_label = str(SimulationTypes.DesignView.value)
        elif isinstance(current_study, SimulationTypes):
            normalized_current_study = current_study
            current_study_label = str(current_study.value)
        else:
            current_study_label = current_study
            for simulation_type_candidate in SimulationTypes:
                if simulation_type_candidate.value == current_study:
                    normalized_current_study = simulation_type_candidate
                    break
                else:
                    pass

        if normalized_current_study == sim.PowerFlowDriver.tpe:
            if t_idx is None:
                results: sim.PowerFlowResults = self.gui.session.get_results(SimulationTypes.PowerFlow_run)
                self.pf_colouring(results=results,
                                  cmap=cmap,
                                  use_flow_based_width=use_flow_based_width,
                                  min_branch_width=min_branch_width,
                                  max_branch_width=max_branch_width,
                                  min_bus_width=min_bus_width,
                                  max_bus_width=max_bus_width)

            else:
                if allow_popups:
                    self.gui.show_warning_toast(f"{current_study_label} " + self.tr("only has values for the snapshot"))

        elif normalized_current_study == sim.PowerFlowDriver3Ph.tpe:
            if t_idx is None:
                results: sim.PowerFlowResults3Ph = self.gui.session.get_results(SimulationTypes.PowerFlow3ph_run)
                self.pf_3ph_colouring(results=results,
                                      cmap=cmap,
                                      use_flow_based_width=use_flow_based_width,
                                      min_branch_width=min_branch_width,
                                      max_branch_width=max_branch_width,
                                      min_bus_width=min_bus_width,
                                      max_bus_width=max_bus_width)

            else:
                if allow_popups:
                    self.gui.show_warning_toast(f"{current_study_label} " + self.tr("only has values for the snapshot"))

        elif normalized_current_study == sim.PowerFlowTimeSeriesDriver.tpe:
            if t_idx is not None:
                drv, results = self.gui.session.power_flow_ts
                if results.S.shape[0] > 0:
                    self.pf_ts_colouring(t_idx=t_idx,
                                         results=results,
                                         cmap=cmap,
                                         use_flow_based_width=use_flow_based_width,
                                         min_branch_width=min_branch_width,
                                         max_branch_width=max_branch_width,
                                         min_bus_width=min_bus_width,
                                         max_bus_width=max_bus_width)
                else:
                    if allow_popups:
                        self.gui.show_warning_toast(self.tr("No time series values to show :/"))
                    else:
                        pass

            else:
                if allow_popups:
                    self.gui.show_warning_toast(f"{current_study_label} " + self.tr("does not have values for the snapshot"))

        elif normalized_current_study == sim.PowerFlowTimeSeriesDriver3Ph.tpe:
            if t_idx is not None:
                _, results = self.gui.session.power_flow_3ph_ts
                if results.Sbus_A.shape[0] > 0:
                    self.pf_3ph_ts_colouring(t_idx=t_idx,
                                             results=results,
                                             cmap=cmap,
                                             use_flow_based_width=use_flow_based_width,
                                             min_branch_width=min_branch_width,
                                             max_branch_width=max_branch_width,
                                             min_bus_width=min_bus_width,
                                             max_bus_width=max_bus_width)
                else:
                    if allow_popups:
                        self.gui.show_warning_toast(self.tr("No time series values to show :/"))
                    else:
                        pass

            else:
                if allow_popups:
                    self.gui.show_warning_toast(f"{current_study_label} " + self.tr("does not have values for the snapshot"))

        elif normalized_current_study == sim.StateEstimationDriver.tpe:
            if t_idx is None:
                results: sim.StateEstimationResults = self.gui.session.get_results(SimulationTypes.StateEstimation_run)
                self.se_colouring(results=results,
                                  cmap=cmap,
                                  use_flow_based_width=use_flow_based_width,
                                  min_branch_width=min_branch_width,
                                  max_branch_width=max_branch_width,
                                  min_bus_width=min_bus_width,
                                  max_bus_width=max_bus_width)

            else:
                if allow_popups:
                    self.gui.show_warning_toast(f"{current_study_label} " + self.tr("only has values for the snapshot"))

        elif normalized_current_study == sim.ContinuationPowerFlowDriver.tpe:
            if t_idx is None:
                results: sim.ContinuationPowerFlowResults = self.gui.session.get_results(
                    SimulationTypes.ContinuationPowerFlow_run
                )
                if results.Sbus.shape[0] > 0:
                    self.cpf_colouring(results=results,
                                       cmap=cmap,
                                       use_flow_based_width=use_flow_based_width,
                                       min_branch_width=min_branch_width,
                                       max_branch_width=max_branch_width,
                                       min_bus_width=min_bus_width,
                                       max_bus_width=max_bus_width)
                else:
                    if allow_popups:
                        self.gui.show_warning_toast(self.tr("No continuation power flow values to show :/"))
                    else:
                        pass
            else:
                if allow_popups:
                    self.gui.show_warning_toast(f"{current_study_label} " + self.tr("only has values for the snapshot"))

        elif normalized_current_study == sim.StochasticPowerFlowDriver.tpe:

            # the time is not relevant in this study
            results: sim.StochasticPowerFlowResults = self.gui.session.get_results(
                SimulationTypes.StochasticPowerFlow
            )
            if results.S_points.shape[0] > 0:
                self.spf_colouring(results=results,
                                   cmap=cmap,
                                   use_flow_based_width=use_flow_based_width,
                                   min_branch_width=min_branch_width,
                                   max_branch_width=max_branch_width,
                                   min_bus_width=min_bus_width,
                                   max_bus_width=max_bus_width)
            else:
                if allow_popups:
                    self.gui.show_warning_toast(self.tr("No stochastic power flow values to show :/"))
                else:
                    pass

        elif normalized_current_study == sim.ShortCircuitDriver.tpe:
            if t_idx is None:
                results: sim.ShortCircuitResults = self.gui.session.get_results(SimulationTypes.ShortCircuit_run)
                self.sc_colouring(results=results,
                                  cmap=cmap,
                                  use_flow_based_width=use_flow_based_width,
                                  min_branch_width=min_branch_width,
                                  max_branch_width=max_branch_width,
                                  min_bus_width=min_bus_width,
                                  max_bus_width=max_bus_width)
            else:
                if allow_popups:
                    self.gui.show_warning_toast(f"{current_study_label} " + self.tr(" only has values for the snapshot"))

        elif normalized_current_study == SimulationTypes.ProtectionSequence_run:
            self.default_colouring(t_idx=None, cmap=cmap,
                                   use_flow_based_width=False, min_branch_width=min_branch_width,
                                   max_branch_width=max_branch_width, min_bus_width=min_bus_width,
                                   max_bus_width=max_bus_width)
            sequence_results = self.gui.session.get_results(SimulationTypes.ProtectionSequence_run)
            if isinstance(self.diagram, SchematicDiagram) and isinstance(sequence_results, ProtectionSequenceResults):
                switches: dict[str, dev.Switch] = {switch.idtag: switch for switch in self.gui.circuit.switch_devices}
                selected_cases = self.gui.diagrams_tab.ui.combinationsTreeView.selectedIndexes()
                selected_id: str = selected_cases[0].data(QtCore.Qt.ItemDataRole.UserRole) if selected_cases else ''
                case_matches: list[int] = [index for index, case_id in enumerate(sequence_results.case_idtags)
                                           if case_id == selected_id]
                case_index: int = (case_matches[0] if case_matches else
                                   (0 if not selected_cases and len(sequence_results.case_names) <= 1 else -1))
                for index, idtag in enumerate(sequence_results.switch_idtags):
                    if (len(sequence_results.switch_case_indices) > index
                            and sequence_results.switch_case_indices[index] != case_index):
                        switch: dev.Switch | None = None
                    else:
                        switch = switches.get(idtag, None)
                    if switch is not None and index < len(sequence_results.switch_states):
                        graphic = self.graphics_manager.query(switch)
                        if isinstance(graphic, LineGraphicTemplateItem):
                            states = sequence_results.switch_states[index]
                            closed: int = int(np.count_nonzero(states))
                            if closed == 3:
                                color: QtGui.QColor = QtGui.QColor('#16833d')
                                style: QtCore.Qt.PenStyle = QtCore.Qt.PenStyle.SolidLine
                            elif closed == 0:
                                color = QtGui.QColor('#c52a2a')
                                style = QtCore.Qt.PenStyle.DotLine
                            else:
                                color = QtGui.QColor('#d07700')
                                style = QtCore.Qt.PenStyle.DashLine
                            graphic.set_colour(color, max(2, min_branch_width), style)
                            phase_labels: list[str] = [self.tr('closed') if value else self.tr('open')
                                                       for value in states]
                            graphic.setToolTipText(self.tr('Final switch state: A {0}, B {1}, C {2}').format(
                                phase_labels[0], phase_labels[1], phase_labels[2]))
                        else:
                            pass
                    else:
                        pass
            else:
                pass

        elif normalized_current_study == sim.OptimalPowerFlowDriver.tpe:
            if t_idx is None:
                results: sim.OptimalPowerFlowResults = self.gui.session.get_results(SimulationTypes.OPF_run)
                self.opf_colouring(results=results,
                                   cmap=cmap,
                                   use_flow_based_width=use_flow_based_width,
                                   min_branch_width=min_branch_width,
                                   max_branch_width=max_branch_width,
                                   min_bus_width=min_bus_width,
                                   max_bus_width=max_bus_width)
            else:
                if allow_popups:
                    self.gui.show_warning_toast(f"{current_study_label} " + self.tr(" only has values for the snapshot"))

        elif normalized_current_study in (sim.OptimalPowerFlowTimeSeriesDriver.tpe, sim.SddpDriver.tpe):

            if t_idx is not None:
                results: sim.OptimalPowerFlowTimeSeriesResults = self.gui.session.get_results(
                    normalized_current_study
                )
                if results.Sbus.shape[0] > 0:
                    self.opf_ts_colouring(t_idx=t_idx,
                                          results=results,
                                          cmap=cmap,
                                          use_flow_based_width=use_flow_based_width,
                                          min_branch_width=min_branch_width,
                                          max_branch_width=max_branch_width,
                                          min_bus_width=min_bus_width,
                                          max_bus_width=max_bus_width)
                else:
                    if allow_popups:
                        self.gui.show_warning_toast(self.tr("No OPF time series values to show :/"))
                    else:
                        pass
            else:
                if allow_popups:
                    self.gui.show_warning_toast(f"{current_study_label} " + self.tr("does not have values for the snapshot"))

        elif normalized_current_study == sim.NodalCapacityDriver.tpe:

            _, results = self.gui.session.nodal_capacity_optimization
            self.nc_colouring(results=results,
                              cmap=cmap,
                              use_flow_based_width=use_flow_based_width,
                              min_branch_width=min_branch_width,
                              max_branch_width=max_branch_width,
                              min_bus_width=min_bus_width,
                              max_bus_width=max_bus_width)

        elif normalized_current_study == sim.NodalCapacityTimeSeriesDriver.tpe:

            _, results = self.gui.session.nodal_capacity_optimization_ts
            if results.Sbus.shape[0] > 0:
                self.nc_ts_colouring(t_idx=t_idx,
                                     results=results,
                                     cmap=cmap,
                                     use_flow_based_width=use_flow_based_width,
                                     min_branch_width=min_branch_width,
                                     max_branch_width=max_branch_width,
                                     min_bus_width=min_bus_width,
                                     max_bus_width=max_bus_width)
            else:
                if allow_popups:
                    self.gui.show_warning_toast(self.tr("No nodal capacity time series values to show :/"))
                else:
                    pass

        elif normalized_current_study == sim.LinearAnalysisDriver.tpe:
            if t_idx is None:
                results: sim.LinearAnalysisResults = self.gui.session.get_results(SimulationTypes.LinearAnalysis_run)
                self.linpf_colouring(results=results,
                                     cmap=cmap,
                                     use_flow_based_width=use_flow_based_width,
                                     min_branch_width=min_branch_width,
                                     max_branch_width=max_branch_width,
                                     min_bus_width=min_bus_width,
                                     max_bus_width=max_bus_width)
            else:
                if allow_popups:
                    self.gui.show_warning_toast(f"{current_study_label} " + self.tr("only has values for the snapshot"))

        elif normalized_current_study == sim.LinearAnalysisTimeSeriesDriver.tpe:
            if t_idx is not None:
                results: sim.LinearAnalysisTimeSeriesResults = self.gui.session.get_results(
                    SimulationTypes.LinearAnalysis_TS_run
                )
                if results.S.shape[0] > 0:
                    self.linpf_ts_colouring(t_idx=t_idx,
                                            results=results,
                                            cmap=cmap,
                                            use_flow_based_width=use_flow_based_width,
                                            min_branch_width=min_branch_width,
                                            max_branch_width=max_branch_width,
                                            min_bus_width=min_bus_width,
                                            max_bus_width=max_bus_width)
                else:
                    if allow_popups:
                        self.gui.show_warning_toast(self.tr("No linear analysis time series values to show :/"))
                    else:
                        pass
            else:
                if allow_popups:
                    self.gui.show_warning_toast(f"{current_study_label} " + self.tr("does not have values for the snapshot"))

        elif normalized_current_study == sim.ContingencyAnalysisDriver.tpe:

            if t_idx is None:
                results: sim.ContingencyAnalysisResults = self.gui.session.get_results(
                    SimulationTypes.ContingencyAnalysis_run
                )
                if results.Sbus.shape[0] > 0:
                    self.con_colouring(results=results,
                                       cmap=cmap,
                                       use_flow_based_width=use_flow_based_width,
                                       min_branch_width=min_branch_width,
                                       max_branch_width=max_branch_width,
                                       min_bus_width=min_bus_width,
                                       max_bus_width=max_bus_width)
                else:
                    if allow_popups:
                        self.gui.show_warning_toast(self.tr("No contingencies to show :/"))
                    else:
                        pass

            else:
                if allow_popups:
                    self.gui.show_warning_toast(f"{current_study_label} " + self.tr("only has values for the snapshot"))

        elif normalized_current_study == sim.ContingencyAnalysisTimeSeriesDriver.tpe:
            if t_idx is not None:
                results: sim.ContingencyAnalysisTimeSeriesResults = self.gui.session.get_results(
                    SimulationTypes.ContingencyAnalysisTS_run
                )
                if results.S.shape[0] > 0:
                    self.con_ts_colouring(t_idx=t_idx,
                                          results=results,
                                          cmap=cmap,
                                          use_flow_based_width=use_flow_based_width,
                                          min_branch_width=min_branch_width,
                                          max_branch_width=max_branch_width,
                                          min_bus_width=min_bus_width,
                                          max_bus_width=max_bus_width)
                else:
                    if allow_popups:
                        self.gui.show_warning_toast(self.tr("No contingency time series values to show :/"))
                    else:
                        pass
            else:
                if allow_popups:
                    self.gui.show_warning_toast(f"{current_study_label} " + self.tr("does not have values for the snapshot"))

        elif normalized_current_study == sim.AvailableTransferCapacityDriver.tpe:
            self.default_colouring(t_idx=t_idx,
                                   cmap=cmap,
                                   use_flow_based_width=use_flow_based_width,
                                   min_branch_width=min_branch_width,
                                   max_branch_width=max_branch_width,
                                   min_bus_width=min_bus_width,
                                   max_bus_width=max_bus_width)

        elif normalized_current_study == sim.AvailableTransferCapacityTimeSeriesDriver.tpe:
            self.default_colouring(t_idx=t_idx,
                                   cmap=cmap,
                                   use_flow_based_width=use_flow_based_width,
                                   min_branch_width=min_branch_width,
                                   max_branch_width=max_branch_width,
                                   min_bus_width=min_bus_width,
                                   max_bus_width=max_bus_width)

        elif normalized_current_study == sim.OptimalNetTransferCapacityDriver.tpe:
            if t_idx is None:
                results: sim.OptimalNetTransferCapacityResults = self.gui.session.get_results(
                    SimulationTypes.OPF_NTC_run
                )
                self.ntc_colouring(results=results,
                                   cmap=cmap,
                                   use_flow_based_width=use_flow_based_width,
                                   min_branch_width=min_branch_width,
                                   max_branch_width=max_branch_width,
                                   min_bus_width=min_bus_width,
                                   max_bus_width=max_bus_width)
            else:
                if allow_popups:
                    self.gui.show_warning_toast(f"{current_study_label} " + self.tr("only has values for the snapshot"))

        elif normalized_current_study == sim.OptimalNetTransferCapacityTimeSeriesDriver.tpe:
            if t_idx is not None:
                results: sim.OptimalNetTransferCapacityTimeSeriesResults = self.gui.session.get_results(
                    SimulationTypes.OPF_NTC_TS_run
                )
                if results.Sbus.shape[0] > 0:
                    self.ntc_ts_colouring(t_idx=t_idx,
                                          results=results,
                                          cmap=cmap,
                                          use_flow_based_width=use_flow_based_width,
                                          min_branch_width=min_branch_width,
                                          max_branch_width=max_branch_width,
                                          min_bus_width=min_bus_width,
                                          max_bus_width=max_bus_width)
                else:
                    if allow_popups:
                        self.gui.show_warning_toast(self.tr("No NTC time series values to show :/"))
                    else:
                        pass
            else:
                if allow_popups:
                    self.gui.show_warning_toast(f"{current_study_label} " + self.tr("does not have values for the snapshot"))

        elif normalized_current_study == sim.InputsAnalysisDriver.tpe:

            self.default_colouring(t_idx=t_idx,
                                   cmap=cmap,
                                   use_flow_based_width=use_flow_based_width,
                                   min_branch_width=min_branch_width,
                                   max_branch_width=max_branch_width,
                                   min_bus_width=min_bus_width,
                                   max_bus_width=max_bus_width)

        elif normalized_current_study == SimulationTypes.DesignView:

            self.default_colouring(t_idx=t_idx,
                                   cmap=cmap,
                                   use_flow_based_width=use_flow_based_width,
                                   min_branch_width=min_branch_width,
                                   max_branch_width=max_branch_width,
                                   min_bus_width=min_bus_width,
                                   max_bus_width=max_bus_width)

        elif normalized_current_study == SimulationTypes.RmsDynamic_run:

            # RMS trajectories expose a typed variable catalogue rather than
            # one network-flow snapshot. Keep the design colouring until a
            # user selects a result-specific RMS projection.
            self.default_colouring(t_idx=t_idx,
                                   cmap=cmap,
                                   use_flow_based_width=use_flow_based_width,
                                   min_branch_width=min_branch_width,
                                   max_branch_width=max_branch_width,
                                   min_bus_width=min_bus_width,
                                   max_bus_width=max_bus_width)

        elif normalized_current_study == SimulationTypes.NodeGrouping_run:
            if t_idx is None:
                results: sim.OptimalNetTransferCapacityResults = self.gui.session.get_results(
                    SimulationTypes.NodeGrouping_run
                )
                self.node_group_colouring(results=results)
            else:
                if allow_popups:
                    self.gui.show_warning_toast(f"{current_study_label} " + self.tr("only has values for the snapshot"))

        else:
            print("grid_colour_function: <" + current_study_label + "> Not implemented :(")
