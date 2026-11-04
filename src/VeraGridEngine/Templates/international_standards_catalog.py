# This Source Code Form is subject to the terms of the Mozilla Public
# License, v. 2.0. If a copy of the MPL was not distributed with this
# file, You can obtain one at https://mozilla.org/MPL/2.0/.
# SPDX-License-Identifier: MPL-2.0
"""Typed catalog of international-standard RMS dynamic models."""

from __future__ import annotations

from typing import Sequence

from VeraGridEngine.Devices.Dynamic.rms_template import RmsModelTemplate
from VeraGridEngine.Devices.Dynamic.var_factory import VarFactory
from VeraGridEngine.enumerations import DeviceType, InternationalStandardModel
from VeraGridEngine.IO.cim.cgmes.dynamics.schema import (
    GenericNonLinearLoadModelKind,
    RotorKind,
    SynchronousMachineModelKind,
)
from VeraGridEngine.Templates.Rms.international_standards import build_international_standard_template
from VeraGridEngine.Templates.Rms.international_standards.load_characteristics.load_generic_non_linear import (
    build_load_generic_non_linear_template,
)
from VeraGridEngine.Templates.Rms.international_standards.synchronous_machines.synchronous_machine_time_constant_reactance import (
    build_synchronous_machine_time_constant_reactance_template,
)
from VeraGridEngine.Templates.Rms.international_standards.wind_generation.wind_cont_curr_lim_iec import (
    build_wind_cont_curr_lim_i_e_c_template,
)
from VeraGridEngine.Templates.Rms.international_standards.wind_generation.wind_cont_p_type3_iec import (
    build_wind_cont_p_type3_i_e_c_template,
)
from VeraGridEngine.Templates.Rms.international_standards.wind_generation.wind_cont_q_p_q_u_lim_iec import (
    build_wind_cont_q_p_q_u_lim_i_e_c_template,
)
from VeraGridEngine.Templates.Rms.international_standards.wind_generation.wind_cont_rotor_r_iec import (
    build_wind_cont_rotor_r_i_e_c_template,
)
from VeraGridEngine.Templates.Rms.international_standards.wind_generation.wind_pitch_cont_power_iec import (
    build_wind_pitch_cont_power_i_e_c_template,
)
from VeraGridEngine.Templates.Rms.international_standards.wind_generation.wind_plant_freq_pcontrol_iec import (
    build_wind_plant_freq_pcontrol_i_e_c_template,
)
from VeraGridEngine.Templates.Rms.international_standards.wind_generation.wind_protection_iec import (
    build_wind_protection_i_e_c_template,
)
from VeraGridEngine.Utils.Symbolic.block import Block


def expose_runtime_connector_block(template: RmsModelTemplate) -> RmsModelTemplate:
    """Expose a parameter wrapper's one executable child at catalogue level.

    :param template: Template returned by an international-standard builder.
    :return: Template whose root exposes the runtime public connectors.
    """
    wrapper_block: Block = template.block
    runtime_blocks: list[Block] = list()
    child_block: Block
    for child_block in wrapper_block.children:
        if len(child_block.in_vars) > 0 and len(child_block.out_vars) > 0:
            runtime_blocks.append(child_block)
        else:
            pass
    if len(wrapper_block.in_vars) > 0 or len(wrapper_block.out_vars) > 0:
        result: RmsModelTemplate = template
    else:
        if len(runtime_blocks) == 1:
            runtime_block: Block = runtime_blocks[0]
            for child_block in wrapper_block.children:
                if child_block is runtime_block:
                    pass
                else:
                    runtime_block.children.append(child_block)
            template.block = runtime_block
            result = template
        else:
            result = template
    return result


class InternationalStandardTemplateDescriptor:
    """Describe one draggable international-standard RMS model."""

    __slots__ = ("_model", "_display_label", "_category_path", "_module_folder", "_module_name", "_device_type")

    def __init__(
            self,
            model: InternationalStandardModel,
            display_label: str,
            category_path: Sequence[str],
            module_folder: str,
            device_type: DeviceType | None = None,
            module_name: str | None = None,
    ) -> None:
        """Store the stable catalog metadata for one RMS model.

        :param model: Enumerated model used for type-explicit materialization.
        :param display_label: Human-facing Dynamic Editor label.
        :param category_path: Nested branch below International standards.
        :param module_folder: Physical subpackage containing the model module.
        :param device_type: MultiCircuit device type represented by a complete
            device model, or ``None`` when the template is a control component.
        :param module_name: Source module name when it differs from the model key.
        :return: None.
        """
        self._model: InternationalStandardModel = model
        self._display_label: str = display_label
        self._category_path: tuple[str, ...] = tuple(category_path)
        self._module_folder: str = module_folder
        self._module_name: str | None = module_name
        self._device_type: DeviceType | None = device_type

    @property
    def model(self) -> InternationalStandardModel:
        """Return the international-standard model identifier.

        :return: Enumerated model identifier.
        """
        return self._model

    @property
    def display_label(self) -> str:
        """Return the label displayed in the Dynamic Editor library.

        :return: Human-facing model label.
        """
        return self._display_label

    @property
    def category_path(self) -> Sequence[str]:
        """Return the ordered Dynamic Editor category path.

        :return: Immutable category sequence.
        """
        return self._category_path

    @property
    def module_folder(self) -> str:
        """Return the physical model-family package name.

        :return: Subpackage below international_standards.
        """
        return self._module_folder

    @property
    def device_type(self) -> DeviceType | None:
        """Return the MultiCircuit device type represented by the template.

        Control and protection templates return ``None`` because they are
        building blocks inside a device model rather than device templates.

        :return: Associated device type, or ``None`` for non-device models.
        """
        return self._device_type

    @property
    def template_key(self) -> str:
        """Return the stable serialization-independent catalog key.

        :return: Standard model code used by the existing model enum.
        """
        return self._model.value

    @property
    def search_text(self) -> str:
        """Return searchable model, family, and module terms.

        :return: Space-separated case-insensitive search text.
        """
        category_text: str = " ".join(self._category_path)
        model_text: str = f"{self._model.name} {self._model.value}"
        return f"{self._display_label} {model_text} {category_text}".strip()

    @property
    def module_relative_path(self) -> str:
        """Return the model path relative to international_standards.

        :return: Slash-separated Python source path.
        """
        if self._module_name is not None:
            model_name: str = self._module_name
        else:
            model_name = self._model.value
        return f"{self._module_folder}/{model_name}.py"


def load_international_standard_template(
        descriptor: InternationalStandardTemplateDescriptor,
        var_factory: VarFactory,
        name: str | None = None,
) -> RmsModelTemplate:
    """Materialize a fresh RMS model represented by one catalog descriptor.

    :param descriptor: Typed model and catalog metadata.
    :param var_factory: Factory allocating fresh symbolic identities.
    :param name: Optional explicit runtime instance name.
    :return: Materialized international-standard RMS template.
    """
    if descriptor.model == InternationalStandardModel.LoadGenericNonLinear:
        template: RmsModelTemplate = build_load_generic_non_linear_template(
            vfactory=var_factory,
            name=name,
            model_kind=GenericNonLinearLoadModelKind.exponentialRecovery,
        )
    elif descriptor.model == InternationalStandardModel.SynchronousMachineTimeConstantReactance:
        template = build_synchronous_machine_time_constant_reactance_template(
            vfactory=var_factory,
            name=name,
            rotor_type=RotorKind.salientPole,
            model_type=SynchronousMachineModelKind.subtransientSimplifiedDirectAxis,
            parameters=(
                ("nominalFrequency", 50.0), ("inertia", 3.0),
                ("xDirectSync", 1.8), ("xDirectTrans", 0.3),
                ("xDirectSubtrans", 0.2), ("xQuadSync", 1.7),
                ("xQuadSubtrans", 0.2), ("tpdo", 5.0), ("tppdo", 0.04),
                ("tppqo", 0.04), ("statorLeakageReactance", 0.1),
                ("statorResistance", 0.01), ("ratedS", 100.0),
                ("systemBaseMVA", 100.0),
            ),
        )
    elif descriptor.model == InternationalStandardModel.WindContCurrLimIEC:
        template = build_wind_cont_curr_lim_i_e_c_template(
            vfactory=var_factory,
            name=name,
            ipmax_curve=((0.0, 1.0), (1.0, 1.0)),
            iqmax_curve=((0.0, 1.0), (1.0, 1.0)),
        )
    elif descriptor.model == InternationalStandardModel.WindContPType3IEC:
        template = build_wind_cont_p_type3_i_e_c_template(
            vfactory=var_factory,
            name=name,
            omegap_curve=((0.0, 0.0), (1.0, 1.0)),
        )
    elif descriptor.model == InternationalStandardModel.WindContQPQULimIEC:
        template = build_wind_cont_q_p_q_u_lim_i_e_c_template(
            vfactory=var_factory,
            name=name,
            qmaxp_curve=((0.0, 1.0), (1.0, 1.0)),
            qminp_curve=((0.0, -1.0), (1.0, -1.0)),
            qmaxu_curve=((0.0, 1.0), (1.0, 1.0)),
            qminu_curve=((0.0, -1.0), (1.0, -1.0)),
        )
    elif descriptor.model == InternationalStandardModel.WindContRotorRIEC:
        template = build_wind_cont_rotor_r_i_e_c_template(
            vfactory=var_factory,
            name=name,
            prr_curve=((0.0, 0.0), (1.0, 1.0)),
        )
    elif descriptor.model == InternationalStandardModel.WindPitchContPowerIEC:
        template = build_wind_pitch_cont_power_i_e_c_template(
            vfactory=var_factory,
            name=name,
            tduwt_curve=((0.0, 0.0), (1.0, 0.0)),
        )
    elif descriptor.model == InternationalStandardModel.WindPlantFreqPcontrolIEC:
        template = build_wind_plant_freq_pcontrol_i_e_c_template(
            vfactory=var_factory,
            name=name,
            frequency_power_curve=((0.0, 0.0), (1.0, 0.0)),
        )
    elif descriptor.model == InternationalStandardModel.WindProtectionIEC:
        template = build_wind_protection_i_e_c_template(
            vfactory=var_factory,
            name=name,
            tuover_curve=((1.2, 0.0),),
            tuunder_curve=((0.8, 0.0),),
            tfover_curve=((1.0, 0.0),),
            tfunder_curve=((1.0, 0.0),),
        )
    else:
        template = build_international_standard_template(
            model=descriptor.model,
            vf=var_factory,
            name=name,
        )
    return expose_runtime_connector_block(template)
