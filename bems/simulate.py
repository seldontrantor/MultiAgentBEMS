from dataclasses import dataclass, field

import numpy as np

from .agents import arbitrate
from .model import DT, N_STEPS, T_INITIAL, comfort_violation, thermostat


@dataclass
class Result:
    T: np.ndarray  # temperature at each step boundary (N_STEPS + 1)
    P: np.ndarray  # heater power per step (N_STEPS)
    log: list = field(default_factory=list)


def simulate(room, inputs, policy, T0=T_INITIAL):
    """Run a policy(T, k) -> (power, log_row or None) over the whole horizon."""
    T = np.empty(N_STEPS + 1)
    P = np.empty(N_STEPS)
    T[0] = T0
    log = []
    for k in range(N_STEPS):
        P[k], row = policy(T[k], k)
        T[k + 1] = room.step(T[k], P[k], inputs.t_out[k])
        if row is not None:
            row["T_end"] = T[k + 1]
            log.append(row)
    return Result(T, P, log)


def run_baseline(room, inputs):
    return simulate(room, inputs, lambda T, k: (thermostat(room, inputs, T, k), None))


def run_multi_agent(room, inputs):
    return simulate(room, inputs, lambda T, k: arbitrate(room, inputs, T, k))


def metrics(result, inputs):
    # Comfort °C·h samples the temperature at the start of each occupied step.
    occ_violation = sum(comfort_violation(result.T[k], inputs.occupied[k]) for k in range(N_STEPS))
    return {
        "energy_kWh": float(result.P.sum() * DT),
        "cost_eur": float((result.P * inputs.price[:N_STEPS]).sum() * DT),
        "violation_degCh": float(occ_violation * DT),
        "overrides": sum(r["comfort_override"] for r in result.log),
        "infeasible": sum(r["infeasible"] for r in result.log),
    }
