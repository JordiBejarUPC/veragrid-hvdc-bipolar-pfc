# This Source Code Form is subject to the terms of the Mozilla Public
# License, v. 2.0. If a copy of the MPL was not distributed with this
# file, You can obtain one at https://mozilla.org/MPL/2.0/.
# SPDX-License-Identifier: MPL-2.0
from __future__ import annotations

from dataclasses import dataclass
from typing import Dict, List, Sequence, Tuple

from VeraGridEngine.Devices.Events.contingency_group import ContingencyGroup
from VeraGridEngine.Devices.Events.remedial_action import RemedialAction
from VeraGridEngine.Devices.Events.remedial_action_group import RemedialActionGroup
from VeraGridEngine.Devices.Parents.physical_device import PhysicalDevice
from VeraGridEngine.enumerations import RemedialActionPropertyEnum


@dataclass(frozen=True)
class RemedialActionTriggerKey:
    """
    Identify one monitored limit under one network scenario.

    A missing contingency identifier represents the base scenario. A missing
    monitored device or property is retained to support unconditional legacy
    remedial-action groups.
    """
    monitored_device_idtag: str | None
    contingency_group_idtag: str | None
    property_type: RemedialActionPropertyEnum | None

    @classmethod
    def from_group(cls, group: RemedialActionGroup) -> RemedialActionTriggerKey:
        """
        Create a trigger key from a remedial-action group.

        :param group: Group whose trigger identifies the catalogue bucket.
        :return: Trigger key for the group.
        """
        return cls.from_condition(
            monitored_device=group.monitored_device,
            contingency_group=group.conn_group,
            property_type=group.property_type,
        )

    @classmethod
    def from_condition(cls,
                       monitored_device: PhysicalDevice | None,
                       contingency_group: ContingencyGroup | None,
                       property_type: RemedialActionPropertyEnum | None) -> RemedialActionTriggerKey:
        """
        Create a trigger key from condition objects.

        :param monitored_device: Monitored model element, or None.
        :param contingency_group: Contingency combination, or None for the base scenario.
        :param property_type: Monitored device limit, or None for an unconditional group.
        :return: Trigger key containing stable model identifiers.
        """
        monitored_device_idtag: str | None
        contingency_group_idtag: str | None

        if monitored_device is None:
            monitored_device_idtag = None
        else:
            monitored_device_idtag = monitored_device.idtag

        if contingency_group is None:
            contingency_group_idtag = None
        else:
            contingency_group_idtag = contingency_group.idtag

        return cls(
            monitored_device_idtag=monitored_device_idtag,
            contingency_group_idtag=contingency_group_idtag,
            property_type=property_type,
        )


@dataclass(frozen=True)
class RemedialActionBucket:
    """
    Hold the available remedial-action alternatives for one trigger.

    Actions belonging to one group form an action package. Root groups are
    alternative starting packages, while entries in ``children_by_group`` are
    alternative dependent packages that may follow their parent.
    """
    root_groups: Tuple[RemedialActionGroup, ...]
    children_by_group: Dict[str, Tuple[RemedialActionGroup, ...]]
    actions_by_group: Dict[str, Tuple[RemedialAction, ...]]


class RemedialActionCatalog:
    """
    Build a runtime index of remedial actions by trigger and dependency.

    The catalogue is derived from model objects and is intentionally not
    persisted. Rebuild it after editing remedial-action groups or actions.
    """

    def __init__(self,
                 groups: Sequence[RemedialActionGroup],
                 actions: Sequence[RemedialAction]) -> None:
        """
        Build and validate the remedial-action catalogue.

        :param groups: Remedial-action groups to index.
        :param actions: Remedial actions to associate with their groups.
        """
        self.groups_by_idtag: Dict[str, RemedialActionGroup] = dict()
        self.actions_by_group: Dict[str, Tuple[RemedialAction, ...]] = dict()
        self.children_by_group: Dict[str, Tuple[RemedialActionGroup, ...]] = dict()
        self.buckets: Dict[RemedialActionTriggerKey, RemedialActionBucket] = dict()

        group: RemedialActionGroup
        for group in groups:
            if group.idtag in self.groups_by_idtag:
                raise ValueError(f'Duplicate remedial-action group idtag: {group.idtag}')
            else:
                self.groups_by_idtag[group.idtag] = group

        self._validate_dependencies(groups=groups)
        mutable_actions_by_group: Dict[str, List[RemedialAction]] = {
            group.idtag: list() for group in groups
        }
        action: RemedialAction
        for action in actions:
            action_group: RemedialActionGroup | None = action.group
            if action_group is None:
                raise ValueError(f'Remedial action {action.idtag} has no group')
            else:
                registered_group: RemedialActionGroup | None = self.groups_by_idtag.get(action_group.idtag, None)
                if registered_group is not action_group:
                    raise ValueError(
                        f'Remedial action {action.idtag} references a group outside the catalogue'
                    )
                else:
                    mutable_actions_by_group[action_group.idtag].append(action)

        self.actions_by_group = {
            group_idtag: tuple(group_actions)
            for group_idtag, group_actions in mutable_actions_by_group.items()
        }
        self._build_buckets(groups=groups)

    def _validate_dependencies(self, groups: Sequence[RemedialActionGroup]) -> None:
        """
        Check that dependency chains are local, acyclic, and trigger-compatible.

        :param groups: Groups being indexed.
        :return: None.
        """
        group: RemedialActionGroup
        for group in groups:
            group_key: RemedialActionTriggerKey = RemedialActionTriggerKey.from_group(group=group)
            dependency: RemedialActionGroup | None = group.remedial_action_dependency
            visited_idtags: set[str] = {group.idtag}
            while dependency is not None:
                registered_dependency: RemedialActionGroup | None = self.groups_by_idtag.get(
                    dependency.idtag,
                    None,
                )
                if registered_dependency is not dependency:
                    raise ValueError(
                        f'Remedial-action group {group.idtag} depends on a group outside the catalogue'
                    )
                else:
                    pass

                if dependency.idtag in visited_idtags:
                    raise ValueError(f'Remedial-action dependency cycle found at group {dependency.idtag}')
                else:
                    visited_idtags.add(dependency.idtag)

                dependency_key: RemedialActionTriggerKey = RemedialActionTriggerKey.from_group(group=dependency)
                if dependency_key != group_key:
                    raise ValueError(
                        f'Remedial-action group {group.idtag} and its dependency must use the same trigger'
                    )
                else:
                    dependency = dependency.remedial_action_dependency

    def _build_buckets(self, groups: Sequence[RemedialActionGroup]) -> None:
        """
        Populate immutable bucket values while preserving model order.

        :param groups: Validated groups to index.
        :return: None.
        """
        mutable_roots_by_key: Dict[RemedialActionTriggerKey, List[RemedialActionGroup]] = dict()
        mutable_groups_by_key: Dict[RemedialActionTriggerKey, List[RemedialActionGroup]] = dict()
        mutable_children_by_group: Dict[str, List[RemedialActionGroup]] = {
            group.idtag: list() for group in groups
        }

        group: RemedialActionGroup
        for group in groups:
            trigger_key: RemedialActionTriggerKey = RemedialActionTriggerKey.from_group(group=group)
            mutable_groups_by_key.setdefault(trigger_key, list()).append(group)
            dependency: RemedialActionGroup | None = group.remedial_action_dependency
            if dependency is None:
                mutable_roots_by_key.setdefault(trigger_key, list()).append(group)
            else:
                mutable_children_by_group[dependency.idtag].append(group)

        self.children_by_group = {
            group_idtag: tuple(children)
            for group_idtag, children in mutable_children_by_group.items()
        }

        trigger_key: RemedialActionTriggerKey
        trigger_groups: List[RemedialActionGroup]
        for trigger_key, trigger_groups in mutable_groups_by_key.items():
            self.buckets[trigger_key] = RemedialActionBucket(
                root_groups=tuple(mutable_roots_by_key.get(trigger_key, list())),
                children_by_group={
                    group.idtag: self.children_by_group[group.idtag]
                    for group in trigger_groups
                },
                actions_by_group={
                    group.idtag: self.actions_by_group[group.idtag]
                    for group in trigger_groups
                },
            )

    def get_bucket(self,
                   monitored_device: PhysicalDevice | None,
                   contingency_group: ContingencyGroup | None,
                   property_type: RemedialActionPropertyEnum | None) -> RemedialActionBucket | None:
        """
        Return the actions indexed for one monitored scenario and limit.

        :param monitored_device: Monitored model element, or None.
        :param contingency_group: Contingency combination, or None for the base scenario.
        :param property_type: Monitored device limit, or None.
        :return: Matching action bucket, if configured.
        """
        trigger_key: RemedialActionTriggerKey = RemedialActionTriggerKey.from_condition(
            monitored_device=monitored_device,
            contingency_group=contingency_group,
            property_type=property_type,
        )
        return self.buckets.get(trigger_key, None)

    def get_actions(self, group: RemedialActionGroup) -> Tuple[RemedialAction, ...]:
        """
        Return the action package belonging to one group.

        :param group: Group whose actions are requested.
        :return: Actions to apply together, in model order.
        """
        registered_group: RemedialActionGroup | None = self.groups_by_idtag.get(group.idtag, None)
        if registered_group is not group:
            raise ValueError('The remedial-action group does not belong to this catalogue')
        else:
            return self.actions_by_group[group.idtag]

    def get_dependent_groups(self, group: RemedialActionGroup) -> Tuple[RemedialActionGroup, ...]:
        """
        Return the alternative groups that may follow one applied group.

        :param group: Previously applied group.
        :return: Direct dependent groups, in model order.
        """
        registered_group: RemedialActionGroup | None = self.groups_by_idtag.get(group.idtag, None)
        if registered_group is not group:
            raise ValueError('The remedial-action group does not belong to this catalogue')
        else:
            return self.children_by_group[group.idtag]
