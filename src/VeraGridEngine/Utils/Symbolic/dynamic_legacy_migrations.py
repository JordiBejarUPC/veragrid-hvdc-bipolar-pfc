# This Source Code Form is subject to the terms of the Mozilla Public
# License, v. 2.0. If a copy of the MPL was not distributed with this
# file, You can obtain one at https://mozilla.org/MPL/2.0/.
# SPDX-License-Identifier: MPL-2.0

"""Versioned compatibility declarations for persisted dynamic models.

This module is the catalogue for versioned parameter-binding migrations. It
detects the outer persisted schema and declares narrowly identified changes to
parameter storage and mapping lifetime. Graph mutation remains in
``BlockParser`` because it can only happen after symbolic
identities have been reconstructed. Older structural repairs unrelated to
parameter bindings remain at their existing persistence boundaries.

The current contract has one unambiguous ownership signal: the presence of an
``api_obj_mapping`` entry means that the device supplies the initial value. A
legacy value which must remain model-owned is therefore migrated by removing
that entry after its storage role has been normalized.
"""

from typing import Mapping

from VeraGridEngine.basic_structures import Logger
from VeraGridEngine.enumerations import (
    DynamicParameterMappingMigration,
    DynamicParameterStorage,
    DynamicSchemaVersion,
    ParamPowerFlowReferenceType,
)
from VeraGridEngine.Utils.Symbolic.block import Block


def read_dynamic_schema_version(
        symbolic_data: Mapping[str, object] | None,
        logger: Logger,
) -> DynamicSchemaVersion:
    """Read the symbolic schema version from one VeraGrid archive payload.

    Archives written before versioned parameter ownership contain no version
    field and are classified as unversioned. Unknown newer values use the
    latest known structural contract for best-effort recovery and emit a
    warning instead of being silently treated as historical data.

    :param symbolic_data: Raw symbolic archive payload, or ``None`` when absent.
    :param logger: File-open logger receiving recoverable schema diagnostics.
    :return: Supported schema used by the ordered compatibility migrations.
    """
    if symbolic_data is None:
        result: DynamicSchemaVersion = DynamicSchemaVersion.LegacyUnversioned
    else:
        raw_schema_version: object | None = symbolic_data.get(
            "dynamic_schema_version",
            None,
        )
        if raw_schema_version is None:
            result = DynamicSchemaVersion.LegacyUnversioned
        else:
            # ``bool`` is an ``int`` subclass in Python, but it is not a valid
            # persisted schema number. Keep that malformed state visible.
            if isinstance(raw_schema_version, bool):
                schema_is_legacy: bool = False
                schema_is_current: bool = False
            else:
                schema_is_legacy = (
                    raw_schema_version
                    == DynamicSchemaVersion.LegacyUnversioned.value
                )
                schema_is_current = (
                    raw_schema_version
                    == DynamicSchemaVersion.ParameterOwnership.value
                )

            if schema_is_legacy:
                result = DynamicSchemaVersion.LegacyUnversioned
            elif schema_is_current:
                result = DynamicSchemaVersion.ParameterOwnership
            else:
                logger.add_warning(
                    msg="Unknown dynamic symbolic schema version",
                    value=raw_schema_version,
                    expected_value=DynamicSchemaVersion.ParameterOwnership.value,
                    device_class="Dynamic model compatibility",
                    device_property="dynamic_schema_version",
                )
                result = DynamicSchemaVersion.ParameterOwnership
    return result


class DynamicLegacyParameterMigrationRule:
    """Declarative compatibility rule for one historical parameter contract."""

    __slots__ = (
        "source_schema_version",
        "model_family_name",
        "required_mapping_references",
        "affected_references",
        "source_storage",
        "target_storage",
        "mapping_migration",
    )

    def __init__(
            self,
            source_schema_version: DynamicSchemaVersion,
            model_family_name: str | None,
            required_mapping_references: tuple[ParamPowerFlowReferenceType, ...],
            affected_references: tuple[ParamPowerFlowReferenceType, ...],
            source_storage: DynamicParameterStorage,
            target_storage: DynamicParameterStorage,
            mapping_migration: DynamicParameterMappingMigration,
    ) -> None:
        """Create one versioned parameter migration declaration.

        :param source_schema_version: Persisted schema to which the rule applies.
        :param model_family_name: Stable model family, or ``None`` when legacy files lack it.
        :param required_mapping_references: Joint mapping signature identifying the old contract.
        :param affected_references: References whose storage or mapping lifetime changed.
        :param source_storage: Parameter storage role used by the historical contract.
        :param target_storage: Canonical storage role used after migration.
        :param mapping_migration: Whether the historical API mapping remains meaningful.
        :return: None.
        """
        self.source_schema_version: DynamicSchemaVersion = source_schema_version
        self.model_family_name: str | None = model_family_name
        self.required_mapping_references: tuple[ParamPowerFlowReferenceType, ...] = (
            required_mapping_references
        )
        self.affected_references: tuple[ParamPowerFlowReferenceType, ...] = (
            affected_references
        )
        self.source_storage: DynamicParameterStorage = source_storage
        self.target_storage: DynamicParameterStorage = target_storage
        self.mapping_migration: DynamicParameterMappingMigration = mapping_migration

    def matches(
            self,
            block: Block,
            reference: ParamPowerFlowReferenceType,
            source_schema_version: DynamicSchemaVersion,
    ) -> bool:
        """Return whether this rule owns one mapping in a parsed legacy block.

        :param block: Parsed block containing the candidate mapping.
        :param reference: Candidate API-object reference.
        :param source_schema_version: Schema detected on the opened archive.
        :return: ``True`` when every declarative rule condition matches.
        """
        if source_schema_version != self.source_schema_version:
            result: bool = False
        elif reference not in self.affected_references:
            result = False
        elif self.model_family_name is not None and block.model_family_name != self.model_family_name:
            result = False
        else:
            result = True
            required_reference: ParamPowerFlowReferenceType
            for required_reference in self.required_mapping_references:
                if required_reference in block.api_obj_mapping:
                    pass
                else:
                    result = False
        return result


def get_dynamic_legacy_parameter_migration_rules(
) -> tuple[DynamicLegacyParameterMigrationRule, ...]:
    """Build the immutable ordered rules for historical parameter ownership.

    Rules are created on demand instead of stored as module globals. This keeps
    compatibility state explicit and avoids mutable process-wide registries.

    :return: Ordered migration rules from the oldest supported schema.
    """
    # The complete eleven-reference signature is present in every inspected
    # historical standalone governor and in wrappers which copied that
    # governor interface. A three-key K/Pmin/Pmax check is intentionally not
    # sufficient because those references are generic and may coexist in
    # unrelated limited controllers.
    governor_signature: tuple[ParamPowerFlowReferenceType, ...] = (
        ParamPowerFlowReferenceType.K,
        ParamPowerFlowReferenceType.Pmin,
        ParamPowerFlowReferenceType.Pmax,
        ParamPowerFlowReferenceType.Uc,
        ParamPowerFlowReferenceType.Uo,
        ParamPowerFlowReferenceType.T_aux,
        ParamPowerFlowReferenceType.Kp,
        ParamPowerFlowReferenceType.Ki,
        ParamPowerFlowReferenceType.omega_ref,
        ParamPowerFlowReferenceType.p0,
        ParamPowerFlowReferenceType.P0,
    )
    governor_dynamic_rule: DynamicLegacyParameterMigrationRule = (
        DynamicLegacyParameterMigrationRule(
            source_schema_version=DynamicSchemaVersion.LegacyUnversioned,
            model_family_name=None,
            required_mapping_references=governor_signature,
            affected_references=(
                ParamPowerFlowReferenceType.K,
                ParamPowerFlowReferenceType.Uc,
                ParamPowerFlowReferenceType.Uo,
                ParamPowerFlowReferenceType.T_aux,
                ParamPowerFlowReferenceType.Kp,
                ParamPowerFlowReferenceType.Ki,
                ParamPowerFlowReferenceType.omega_ref,
                ParamPowerFlowReferenceType.p0,
                ParamPowerFlowReferenceType.P0,
            ),
            source_storage=DynamicParameterStorage.Event,
            target_storage=DynamicParameterStorage.Event,
            mapping_migration=DynamicParameterMappingMigration.Remove,
        )
    )
    governor_limit_rule: DynamicLegacyParameterMigrationRule = (
        DynamicLegacyParameterMigrationRule(
            source_schema_version=DynamicSchemaVersion.LegacyUnversioned,
            model_family_name=None,
            required_mapping_references=governor_signature,
            affected_references=(
                ParamPowerFlowReferenceType.Pmin,
                ParamPowerFlowReferenceType.Pmax,
            ),
            source_storage=DynamicParameterStorage.Event,
            target_storage=DynamicParameterStorage.Parameter,
            mapping_migration=DynamicParameterMappingMigration.Remove,
        )
    )
    rules: tuple[DynamicLegacyParameterMigrationRule, ...] = (
        governor_dynamic_rule,
        governor_limit_rule,
    )
    return rules


def find_dynamic_legacy_parameter_migration_rule(
        block: Block,
        reference: ParamPowerFlowReferenceType,
        source_schema_version: DynamicSchemaVersion,
) -> DynamicLegacyParameterMigrationRule | None:
    """Find the ordered migration rule for one historical mapping.

    :param block: Parsed block containing the mapping.
    :param reference: API-object reference being migrated.
    :param source_schema_version: Schema detected on the opened archive.
    :return: Matching rule, or ``None`` when the mapping already follows the current contract.
    """
    result: DynamicLegacyParameterMigrationRule | None = None
    rule: DynamicLegacyParameterMigrationRule
    for rule in get_dynamic_legacy_parameter_migration_rules():
        if result is None:
            if rule.matches(
                    block=block,
                    reference=reference,
                    source_schema_version=source_schema_version,
            ):
                result = rule
            else:
                pass
        else:
            pass
    return result
