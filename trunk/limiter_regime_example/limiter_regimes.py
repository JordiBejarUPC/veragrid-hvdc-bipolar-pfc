"""Explore limiter regimes without enumerating their Cartesian product.

Run directly with the repository's Python environment. Only NumPy is required.
"""

from enum import Enum

import numpy as np
from numpy.typing import NDArray


class LimiterBranch(Enum):
    """Identify the adjacent branch of a lower output limiter."""

    SATURATED = 0
    FREE = 1


class DynamicsKind(Enum):
    """Select the original nonlinear model or its switching linearization."""

    NONLINEAR = 0
    LINEARIZED = 1


class RegimeCache:
    """Store a bounded collection of DAE reductions encountered by trajectories."""

    __slots__ = ("normals", "drift", "coupling", "signatures", "matrices", "count", "exhausted")

    def __init__(self, capacity: int) -> None:
        """Allocate fixed storage for the six-limiter demonstration.

        :param capacity: Maximum number of distinct cached regimes.
        :return: None.
        """
        # Six distinct lines through the origin partition the plane into 12 sectors.
        angles: NDArray[np.float64] = np.arange(6, dtype=float) * np.pi / 6.0
        self.normals: NDArray[np.float64] = np.column_stack((np.cos(angles), np.sin(angles)))
        self.drift: NDArray[np.float64] = np.array(((-0.4, -1.0), (1.0, -0.4)))
        self.coupling: NDArray[np.float64] = -0.04 * self.normals.T
        self.signatures: list[tuple[LimiterBranch, ...] | None] = [None] * capacity
        self.matrices: NDArray[np.float64] = np.empty((capacity, 2, 2), dtype=float)
        self.count: int = 0
        self.exhausted: bool = False

    def find_matrix(self, state: NDArray[np.float64]) -> NDArray[np.float64] | None:
        """Select a consistent regime and reduce its algebraic equations.

        :param state: Differential perturbation from the zero equilibrium.
        :return: Cached state matrix, or None when the regime budget is exhausted.
        """
        # Here u=Cx has no algebraic feedback, so its sign selects branches directly.
        inputs: NDArray[np.float64] = self.normals @ state
        signature: tuple[LimiterBranch, ...] = tuple(
            LimiterBranch.FREE if value > 0.0 else LimiterBranch.SATURATED
            for value in inputs
        )
        index: int
        for index in range(self.count):
            if self.signatures[index] == signature:
                return self.matrices[index]
            else:
                pass
        if self.count >= len(self.signatures):
            # Do not silently substitute another regime when coverage is incomplete.
            self.exhausted = True
            return None
        else:
            # DAE: xdot=Dx+Bz-||x||²x, 0=z-max(0,Cx).
            # Select z_i=0 or z_i=C_i x BEFORE forming Gx and eliminating z.
            gains: NDArray[np.float64] = np.array(
                [1.0 if branch == LimiterBranch.FREE else 0.0 for branch in signature]
            )
            algebraic_x: NDArray[np.float64] = -gains[:, None] * self.normals
            algebraic_z: NDArray[np.float64] = np.eye(6)
            matrix: NDArray[np.float64] = self.drift - self.coupling @ np.linalg.solve(
                algebraic_z, algebraic_x
            )
            self.signatures[self.count] = signature
            self.matrices[self.count] = matrix
            self.count += 1
            return self.matrices[self.count - 1]

    def evaluate(self, state: NDArray[np.float64], kind: DynamicsKind) -> NDArray[np.float64] | None:
        """Evaluate the nonlinear RHS or the currently valid linear branch.

        :param state: Differential state with algebraic variables solved exactly.
        :param kind: Dynamics to evaluate.
        :return: State derivative, or None if a new linear regime exceeds the budget.
        """
        if kind == DynamicsKind.NONLINEAR:
            # Solve the original algebraic equations independently of the matrix cache.
            algebraic: NDArray[np.float64] = np.maximum(0.0, self.normals @ state)
            return self.drift @ state + self.coupling @ algebraic - float(state @ state) * state
        else:
            # Re-select the regime at every stage, allowing switching within a step.
            matrix: NDArray[np.float64] | None = self.find_matrix(state)
            if matrix is None:
                return None
            else:
                return matrix @ state

    def print_regimes(self) -> None:
        """Report cached spectra and their validity inequalities.

        :return: None.
        """
        index: int
        for index in range(self.count):
            signature: tuple[LimiterBranch, ...] | None = self.signatures[index]
            if signature is None:
                pass
            else:
                label: str = "".join("F" if branch == LimiterBranch.FREE else "S" for branch in signature)
                signs: str = ", ".join(
                    f"C{i} dx {'>=' if branch == LimiterBranch.FREE else '<='} 0"
                    for i, branch in enumerate(signature)
                )
                eigenvalues: NDArray[np.complex128] = np.linalg.eigvals(self.matrices[index])
                print(f"  {label}: eigenvalues={eigenvalues}; {signs}")


def integrate(model: RegimeCache, initial: NDArray[np.float64], kind: DynamicsKind,
              step: float, steps: int) -> NDArray[np.float64] | None:
    """Integrate with RK4, re-evaluating active branches at every stage.

    :param model: Demonstration DAE and regime cache.
    :param initial: Initial differential perturbation; z is solved by the RHS.
    :param kind: Nonlinear or switching linearized dynamics.
    :param step: Integration time step in seconds.
    :param steps: Number of integration steps.
    :return: Complete trajectory, or None when the regime budget is exhausted.
    """
    trajectory: NDArray[np.float64] = np.empty((steps + 1, 2), dtype=float)
    trajectory[0] = initial
    index: int
    for index in range(steps):
        state: NDArray[np.float64] = trajectory[index]
        first: NDArray[np.float64] | None = model.evaluate(state, kind)
        if first is None:
            return None
        else:
            second: NDArray[np.float64] | None = model.evaluate(state + 0.5 * step * first, kind)
        if second is None:
            return None
        else:
            third: NDArray[np.float64] | None = model.evaluate(state + 0.5 * step * second, kind)
        if third is None:
            return None
        else:
            fourth: NDArray[np.float64] | None = model.evaluate(state + step * third, kind)
        if fourth is None:
            return None
        else:
            trajectory[index + 1] = state + step * (first + 2.0 * second + 2.0 * third + fourth) / 6.0
    return trajectory


def run_example() -> None:
    """Compare nonlinear perturbations with the switching DAE linearization.

    :return: None.
    """
    model: RegimeCache = RegimeCache(capacity=16)
    steps: int = 4000
    step: float = 0.002
    errors: NDArray[np.float64] = np.zeros(2)
    amplitude_index: int
    amplitude: float
    for amplitude_index, amplitude in enumerate((0.01, 0.001)):
        angle: float
        # Sample both sides of every switching line without enumerating branch tuples.
        for angle in (np.arange(24, dtype=float) + 0.5) * np.pi / 12.0:
            initial: NDArray[np.float64] = amplitude * np.array((np.cos(angle), np.sin(angle)))
            nonlinear: NDArray[np.float64] | None = integrate(model, initial, DynamicsKind.NONLINEAR, step, steps)
            linearized: NDArray[np.float64] | None = integrate(model, initial, DynamicsKind.LINEARIZED, step, steps)
            if nonlinear is None or linearized is None:
                print("Regime budget exhausted: exploration incomplete.")
                return
            else:
                # Normalize by perturbation size to check first-order approximation.
                error: float = float(np.max(np.linalg.norm(nonlinear - linearized, axis=1))) / amplitude
                errors[amplitude_index] = max(errors[amplitude_index], error)
        print(f"amplitude={amplitude:g}: maximum trajectory error / amplitude={errors[amplitude_index]:.6g}")
    print(f"Discovered {model.count} regimes; theoretical branch assignments={2 ** 6}; budget=16.")
    model.print_regimes()
    # Check a user-visible convergence property, not implementation details.
    assert errors[0] > 0.0 and errors[1] < errors[0] / 50.0, "Perturbation convergence failed"
    limited: RegimeCache = RegimeCache(capacity=1)
    limited_trajectory: NDArray[np.float64] | None = integrate(
        limited, np.array((0.01, 0.003)), DynamicsKind.LINEARIZED, step, steps
    )
    assert limited_trajectory is None and limited.exhausted, "Budget exhaustion was not reported"
    print("Passed perturbation convergence and explicit budget-exhaustion checks.")
    print("Branch spectra and sampled trajectories do not certify switching-system stability.")


if __name__ == "__main__":
    run_example()
else:
    pass
