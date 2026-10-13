"""Tests for solver-independent remedial action group conditions."""

import pytest

import VeraGridEngine.Devices as dev
from VeraGridEngine.enumerations import RemedialActionPropertyEnum


def test_remedial_action_group_exposes_only_device_specific_limits() -> None:
    """
    Check that each supported device exposes only its applicable limits.

    :return: None.
    """
    group: dev.RemedialActionGroup = dev.RemedialActionGroup()
    assert group.conn_group is None
    assert group.get_allowed_property_types() == []
    assert group.is_condition_met(observed_value=0.0)

    bus: dev.Bus = dev.Bus()
    group.monitored_device = bus
    assert group.get_allowed_property_types() == [
        RemedialActionPropertyEnum.Vmin,
        RemedialActionPropertyEnum.Vmax,
    ]

    line: dev.Line = dev.Line()
    group.monitored_device = line
    assert group.get_allowed_property_types() == [
        RemedialActionPropertyEnum.Loading,
        RemedialActionPropertyEnum.ContingencyLoading,
    ]

    transformer: dev.Transformer2W = dev.Transformer2W()
    group.monitored_device = transformer
    assert group.get_allowed_property_types() == [
        RemedialActionPropertyEnum.Loading,
        RemedialActionPropertyEnum.ContingencyLoading,
    ]

    with pytest.raises(ValueError, match='property_type is not applicable'):
        group.property_type = RemedialActionPropertyEnum.Vmin

    with pytest.raises(ValueError, match='bus, line, or two-winding transformer'):
        group.monitored_device = dev.Generator()


def test_remedial_action_group_evaluates_bus_voltage_limits() -> None:
    """
    Check strict lower and upper bus-voltage limit violations.

    :return: None.
    """
    bus: dev.Bus = dev.Bus(vmin=0.9, vmax=1.1)
    group: dev.RemedialActionGroup = dev.RemedialActionGroup(
        monitored_device=bus,
        property_type=RemedialActionPropertyEnum.Vmin,
    )

    assert group.get_limit_value() == pytest.approx(0.9)
    assert group.is_condition_met(observed_value=0.899j)
    assert not group.is_condition_met(observed_value=0.9)

    group.property_type = RemedialActionPropertyEnum.Vmax
    assert group.get_limit_value() == pytest.approx(1.1)
    assert not group.is_condition_met(observed_value=1.1)
    assert group.is_condition_met(observed_value=1.101j)


def test_remedial_action_group_evaluates_branch_loading_limits() -> None:
    """
    Check normal and contingency per-unit loading limit violations.

    :return: None.
    """
    line: dev.Line = dev.Line(contingency_factor=1.2)
    group: dev.RemedialActionGroup = dev.RemedialActionGroup(
        monitored_device=line,
        property_type=RemedialActionPropertyEnum.Loading,
    )

    assert group.get_limit_value() == pytest.approx(1.0)
    assert not group.is_condition_met(observed_value=1.0)
    assert group.is_condition_met(observed_value=-1.01)

    group.property_type = RemedialActionPropertyEnum.ContingencyLoading
    assert group.get_limit_value() == pytest.approx(1.2)
    assert not group.is_condition_met(observed_value=1.2)
    assert group.is_condition_met(observed_value=1.201)


def test_changing_monitored_device_clears_an_incompatible_limit() -> None:
    """
    Check that a stale property cannot survive a monitored-device change.

    :return: None.
    """
    group: dev.RemedialActionGroup = dev.RemedialActionGroup(
        monitored_device=dev.Line(),
        property_type=RemedialActionPropertyEnum.Loading,
    )

    group.monitored_device = dev.Bus()

    assert group.property_type is None
    assert 'lower_bound' not in group.registered_properties
    assert 'upper_bound' not in group.registered_properties


def test_remedial_action_group_dependency_builds_an_acyclic_cascade() -> None:
    """
    Check independent, cascaded, self-referencing, and cyclic dependencies.

    :return: None.
    """
    first_group: dev.RemedialActionGroup = dev.RemedialActionGroup(name='First')
    second_group: dev.RemedialActionGroup = dev.RemedialActionGroup(
        name='Second',
        remedial_action_dependency=first_group,
    )
    third_group: dev.RemedialActionGroup = dev.RemedialActionGroup(
        name='Third',
        remedial_action_dependency=second_group,
    )

    assert first_group.remedial_action_dependency is None
    assert second_group.remedial_action_dependency is first_group
    assert third_group.remedial_action_dependency is second_group

    with pytest.raises(ValueError, match='cannot depend on itself'):
        first_group.remedial_action_dependency = first_group

    with pytest.raises(ValueError, match='cannot depend on itself'):
        first_group.remedial_action_dependency = third_group

    with pytest.raises(TypeError, match='RemedialActionGroup or None'):
        first_group.remedial_action_dependency = dev.Bus()

    assert first_group.remedial_action_dependency is None
