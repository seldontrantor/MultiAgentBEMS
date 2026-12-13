"""Rule-based comfort and energy agents and the lexicographic arbiter."""
from dataclasses import dataclass

from .model import DT, FLOOR, N_STEPS, SETBACK, comfort_violation, thermostat

HORIZON = 16  # steps, 4 h
PREHEAT_TARGET = 22.5
PEAK_FACTOR = 1.25  # a step is a peak if its price exceeds this multiple of the mean
TOL = 1e-9


@dataclass
class Proposal:
    agent: str
    intent: str
    power: float
    T_next: float = 0.0
    violation: float = 0.0
    cost: float = 0.0


def comfort_agent(room, inputs, T, k):
    return Proposal("comfort", "setpoint", thermostat(room, inputs, T, k))


def energy_agent(room, inputs, T, k):
    price = inputs.price
    peak = price > PEAK_FACTOR * price[:N_STEPS].mean()
    t_out = inputs.t_out[k]
    if peak[k]:
        return Proposal("energy", "curtail", 0.0)
    if peak[k + 1:min(k + HORIZON, N_STEPS)].any():
        return Proposal("energy", "preheat", room.power_to_reach(T, PREHEAT_TARGET, t_out))
    lower = FLOOR if inputs.setpoint[k] > SETBACK else SETBACK
    return Proposal("energy", "coast", room.power_to_reach(T, lower, t_out))


def horizon_cost(room, inputs, T, k, power):
    """Cost of `power` now, then the thermostat rule, over the horizon (truncated at the end)."""
    cost = 0.0
    for j in range(k, min(k + HORIZON, N_STEPS)):
        P = power if j == k else thermostat(room, inputs, T, j)
        cost += inputs.price[j] * P * DT
        T = room.step(T, P, inputs.t_out[j])
    return cost


def arbitrate(room, inputs, T, k):
    comfort, energy = comfort_agent(room, inputs, T, k), energy_agent(room, inputs, T, k)
    for p in (comfort, energy):
        p.T_next = room.step(T, p.power, inputs.t_out[k])
        p.violation = comfort_violation(p.T_next, inputs.occupied[k + 1])
        p.cost = horizon_cost(room, inputs, T, k, p.power)
    feasible = [p for p in (comfort, energy) if p.violation == 0]

    if not feasible:
        chosen = min((comfort, energy), key=lambda p: p.violation)
        rule = "min violation"
        if abs(comfort.violation - energy.violation) < TOL:
            reason = f"No proposal keeps comfort; equal violation ({chosen.violation:.2f} °C), comfort kept."
        else:
            reason = f"No proposal keeps comfort; {chosen.agent} has the smaller violation ({chosen.violation:.2f} °C)."
    elif abs(comfort.power - energy.power) < TOL:
        chosen, rule = comfort, "agree"
        reason = "Both agents propose the same power."
    elif len(feasible) == 2:
        chosen = energy if energy.cost < comfort.cost - TOL else comfort
        other = comfort if chosen is energy else energy
        rule = "min horizon cost"
        verdict = "ties, so comfort is kept" if chosen.cost >= other.cost - TOL else f"{chosen.agent} is cheaper"
        hours = (min(k + HORIZON, N_STEPS) - k) * DT
        reason = (f"Both feasible; over {hours:g} h {verdict} "
                  f"(€{chosen.cost:.3f} vs €{other.cost:.3f}).")
    else:
        chosen = feasible[0]
        other = comfort if chosen is energy else energy
        rule = "feasibility"
        reason = f"{other.agent.capitalize()} proposal would reach {other.T_next:.2f} °C, outside the comfort band."

    conflict = "" if abs(comfort.power - energy.power) < TOL else f"comfort (reach setpoint) vs cost ({energy.intent})"
    row = {
        "hour": inputs.hour[k],
        "occupied": bool(inputs.occupied[k]),
        "price": inputs.price[k],
        "T_out": inputs.t_out[k],
        "T_start": T,
        "comfort_kW": comfort.power,
        "comfort_T_next": comfort.T_next,
        "comfort_cost": comfort.cost,
        "energy_intent": energy.intent,
        "energy_kW": energy.power,
        "energy_T_next": energy.T_next,
        "energy_cost": energy.cost,
        "conflict": conflict,
        "rule": rule,
        "selected": chosen.agent,
        "action_kW": chosen.power,
        "reason": reason,
        "infeasible": not feasible,
        "comfort_override": chosen is comfort and comfort.violation == 0 and energy.violation > 0,
    }
    return chosen.power, row
