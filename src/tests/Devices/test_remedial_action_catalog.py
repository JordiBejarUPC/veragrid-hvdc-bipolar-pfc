"""Tests for the runtime remedial-action trigger catalogue."""

import pytest

import VeraGridEngine.Devices as dev
from VeraGridEngine.enumerations import ContingencyOperationTypes, RemedialActionPropertyEnum


def make_action(name: str,
                group: dev.RemedialActionGroup | None) -> dev.RemedialAction:
    """
    Create a simple generator curtailment action.

    :param name: Action name.
    :param group: Owning remedial-action group.
    :return: Configured remedial action.
    """
    return dev.RemedialAction(
        name=name,
        device=dev.Generator(name=f'{name} generator'),
        prop=ContingencyOperationTypes.PowerPercentage,
        value=90.0,
        group=group,
    )


def test_catalog_indexes_alternative_packages_and_cascaded_actions() -> None:
    """
    Check root alternatives, multi-action packages, and dependent alternatives.

    :return: None.
    """
    line: dev.Line = dev.Line(name='Monitored line')
    contingency_group: dev.ContingencyGroup = dev.ContingencyGroup(name='N-1 combination')
    first_root: dev.RemedialActionGroup = dev.RemedialActionGroup(
        name='Redispatch package',
        conn_group=contingency_group,
        monitored_device=line,
        property_type=RemedialActionPropertyEnum.ContingencyLoading,
    )
    second_root: dev.RemedialActionGroup = dev.RemedialActionGroup(
        name='Topology package',
        conn_group=contingency_group,
        monitored_device=line,
        property_type=RemedialActionPropertyEnum.ContingencyLoading,
    )
    first_child: dev.RemedialActionGroup = dev.RemedialActionGroup(
        name='Additional redispatch',
        conn_group=contingency_group,
        remedial_action_dependency=first_root,
        monitored_device=line,
        property_type=RemedialActionPropertyEnum.ContingencyLoading,
    )
    second_child: dev.RemedialActionGroup = dev.RemedialActionGroup(
        name='Last redispatch alternative',
        conn_group=contingency_group,
        remedial_action_dependency=first_root,
        monitored_device=line,
        property_type=RemedialActionPropertyEnum.ContingencyLoading,
    )
    first_action: dev.RemedialAction = make_action(name='Curtail A', group=first_root)
    second_action: dev.RemedialAction = make_action(name='Curtail B', group=first_root)
    topology_action: dev.RemedialAction = make_action(name='Open branch', group=second_root)
    child_action: dev.RemedialAction = make_action(name='Curtail C', group=first_child)

    catalog: dev.RemedialActionCatalog = dev.RemedialActionCatalog(
        groups=[first_root, second_root, first_child, second_child],
        actions=[first_action, second_action, topology_action, child_action],
    )
    bucket: dev.RemedialActionBucket | None = catalog.get_bucket(
        monitored_device=line,
        contingency_group=contingency_group,
        property_type=RemedialActionPropertyEnum.ContingencyLoading,
    )

    assert bucket is not None
    assert bucket.root_groups == (first_root, second_root)
    assert catalog.get_actions(group=first_root) == (first_action, second_action)
    assert catalog.get_actions(group=second_root) == (topology_action,)
    assert catalog.get_actions(group=second_child) == ()
    assert catalog.get_dependent_groups(group=first_root) == (first_child, second_child)
    assert catalog.get_dependent_groups(group=first_child) == ()


def test_catalog_distinguishes_base_and_contingency_scenarios() -> None:
    """
    Check that the same monitored limit has distinct scenario buckets.

    :return: None.
    """
    line: dev.Line = dev.Line(name='Monitored line')
    contingency_group: dev.ContingencyGroup = dev.ContingencyGroup(name='N-1 combination')
    base_group: dev.RemedialActionGroup = dev.RemedialActionGroup(
        name='Base action',
        monitored_device=line,
        property_type=RemedialActionPropertyEnum.Loading,
    )
    contingency_action_group: dev.RemedialActionGroup = dev.RemedialActionGroup(
        name='Contingency action',
        conn_group=contingency_group,
        monitored_device=line,
        property_type=RemedialActionPropertyEnum.Loading,
    )
    catalog: dev.RemedialActionCatalog = dev.RemedialActionCatalog(
        groups=[base_group, contingency_action_group],
        actions=[],
    )

    base_bucket: dev.RemedialActionBucket | None = catalog.get_bucket(
        monitored_device=line,
        contingency_group=None,
        property_type=RemedialActionPropertyEnum.Loading,
    )
    contingency_bucket: dev.RemedialActionBucket | None = catalog.get_bucket(
        monitored_device=line,
        contingency_group=contingency_group,
        property_type=RemedialActionPropertyEnum.Loading,
    )

    assert base_bucket is not None
    assert contingency_bucket is not None
    assert base_bucket.root_groups == (base_group,)
    assert contingency_bucket.root_groups == (contingency_action_group,)


def test_catalog_rejects_inconsistent_dependencies_and_orphan_actions() -> None:
    """
    Check that invalid references cannot create incomplete cascade dictionaries.

    :return: None.
    """
    first_line: dev.Line = dev.Line(name='First line')
    second_line: dev.Line = dev.Line(name='Second line')
    root: dev.RemedialActionGroup = dev.RemedialActionGroup(
        monitored_device=first_line,
        property_type=RemedialActionPropertyEnum.Loading,
    )
    wrong_trigger_child: dev.RemedialActionGroup = dev.RemedialActionGroup(
        remedial_action_dependency=root,
        monitored_device=second_line,
        property_type=RemedialActionPropertyEnum.Loading,
    )

    with pytest.raises(ValueError, match='same trigger'):
        dev.RemedialActionCatalog(groups=[root, wrong_trigger_child], actions=[])

    outside_group: dev.RemedialActionGroup = dev.RemedialActionGroup()
    group_with_external_dependency: dev.RemedialActionGroup = dev.RemedialActionGroup(
        remedial_action_dependency=outside_group,
    )
    with pytest.raises(ValueError, match='depends on a group outside the catalogue'):
        dev.RemedialActionCatalog(groups=[group_with_external_dependency], actions=[])

    orphan_action: dev.RemedialAction = make_action(name='Orphan', group=outside_group)
    with pytest.raises(ValueError, match='outside the catalogue'):
        dev.RemedialActionCatalog(groups=[root], actions=[orphan_action])

    duplicate_idtag_group: dev.RemedialActionGroup = dev.RemedialActionGroup(idtag=root.idtag)
    with pytest.raises(ValueError, match='Duplicate remedial-action group idtag'):
        dev.RemedialActionCatalog(groups=[root, duplicate_idtag_group], actions=[])
