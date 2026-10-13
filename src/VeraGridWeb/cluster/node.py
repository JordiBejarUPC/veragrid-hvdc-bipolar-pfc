# This Source Code Form is subject to the terms of the Mozilla Public
# License, v. 2.0. If a copy of the MPL was not distributed with this
# file, You can obtain one at https://mozilla.org/MPL/2.0/.
# SPDX-License-Identifier: MPL-2.0
from __future__ import annotations

import time
from enum import Enum
from typing import Dict, Any


class NodeState(Enum):
    """
    Lifecycle and operational state of a cluster worker backend node.
    """
    ONLINE = "ONLINE"
    DEGRADED = "DEGRADED"
    OFFLINE = "OFFLINE"
    DRAINING = "DRAINING"


class BackendNode:
    """
    Represents an individual VeraGridServer backend worker in the cluster.
    """

    __slots__ = (
        "_url",
        "_state",
        "_latency_ms",
        "_active_sessions",
        "_consecutive_failures",
        "_last_heartbeat",
        "_error_message",
    )

    def __init__(self, url: str) -> None:
        """
        Initialize a cluster backend worker node descriptor.

        :param url: Canonical root HTTP URL of the worker (e.g. http://127.0.0.1:8000).
        :return: None.
        """
        self._url: str = url.rstrip("/")
        self._state: NodeState = NodeState.ONLINE
        self._latency_ms: float = 0.0
        self._active_sessions: int = 0
        self._consecutive_failures: int = 0
        self._last_heartbeat: float = time.time()
        self._error_message: str = ""

    def get_url(self) -> str:
        """
        Get the worker root URL.

        :return: Clean URL string.
        """
        return self._url

    def get_state(self) -> NodeState:
        """
        Get current operational state of the node.

        :return: NodeState enum member.
        """
        return self._state

    def set_state(self, state: NodeState) -> None:
        """
        Set operational state of the node.

        :param state: Target NodeState enum member.
        :return: None.
        """
        self._state = state

    def get_latency_ms(self) -> float:
        """
        Get last measured round-trip ping latency in milliseconds.

        :return: Latency in ms.
        """
        return self._latency_ms

    def set_latency_ms(self, latency_ms: float) -> None:
        """
        Set measured ping latency in milliseconds.

        :param latency_ms: Latency in ms.
        :return: None.
        """
        self._latency_ms = latency_ms

    def get_active_sessions(self) -> int:
        """
        Get count of active circuit sessions routed to this node.

        :return: Active sessions count.
        """
        return self._active_sessions

    def increment_sessions(self) -> None:
        """
        Increment the active sessions count.

        :return: None.
        """
        self._active_sessions += 1

    def decrement_sessions(self) -> None:
        """
        Decrement the active sessions count without dropping below zero.

        :return: None.
        """
        if self._active_sessions > 0:
            self._active_sessions -= 1
        else:
            self._active_sessions = 0

    def get_consecutive_failures(self) -> int:
        """
        Get the number of consecutive health check failures.

        :return: Failure count.
        """
        return self._consecutive_failures

    def get_last_heartbeat(self) -> float:
        """
        Get timestamp of last successful or attempted heartbeat.

        :return: Unix timestamp float.
        """
        return self._last_heartbeat

    def get_error_message(self) -> str:
        """
        Get last recorded error or status detail string.

        :return: Error message string.
        """
        return self._error_message

    def is_available(self) -> bool:
        """
        Check if the node can accept new simulation assignments.

        :return: True if ONLINE or DEGRADED, False if OFFLINE or DRAINING.
        """
        if self._state == NodeState.ONLINE:
            return True
        elif self._state == NodeState.DEGRADED:
            return True
        else:
            return False

    def record_success(self, latency_ms: float) -> None:
        """
        Record a successful health probe and update latency and state.

        :param latency_ms: Measured round-trip latency in ms.
        :return: None.
        """
        self._latency_ms = latency_ms
        self._last_heartbeat = time.time()
        self._consecutive_failures = 0
        self._error_message = ""

        # Do not override manually set DRAINING state
        if self._state == NodeState.DRAINING:
            pass
        elif latency_ms > 1500.0:
            self._state = NodeState.DEGRADED
        else:
            self._state = NodeState.ONLINE

    def record_failure(self, error_msg: str, failure_threshold: int = 3) -> None:
        """
        Record a failed health probe and trigger circuit breaker if threshold is reached.

        :param error_msg: Detailed error description.
        :param failure_threshold: Consecutive failures needed to mark node OFFLINE.
        :return: None.
        """
        self._consecutive_failures += 1
        self._last_heartbeat = time.time()
        self._error_message = error_msg

        # Do not override manually set DRAINING state
        if self._state == NodeState.DRAINING:
            pass
        elif self._consecutive_failures >= failure_threshold:
            self._state = NodeState.OFFLINE
        else:
            self._state = NodeState.DEGRADED

    def to_dict(self) -> Dict[str, Any]:
        """
        Serialize node status and metrics to a dictionary for API delivery.

        :return: Node metrics payload dictionary.
        """
        return dict({
            "url": self._url,
            "state": self._state.value,
            "latency_ms": round(self._latency_ms, 2),
            "active_sessions": self._active_sessions,
            "consecutive_failures": self._consecutive_failures,
            "last_heartbeat": round(self._last_heartbeat, 2),
            "error_message": self._error_message,
            "available": self.is_available(),
        })
