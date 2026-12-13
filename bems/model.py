"""Single-zone RC room, deterministic input profiles and the thermostat baseline.

Units: temperature in °C, power in kW, energy in kWh, time in hours, price in €/kWh.
"""
from dataclasses import dataclass

import numpy as np

DT = 0.25
HOURS = 48
N_STEPS = int(HOURS / DT)

FLOOR, CEILING = 20.0, 23.0
SETPOINT, SETBACK = 20.5, 18.0
WARMUP_LEAD = 2.0
OCCUPIED_HOURS = ((6, 9), (16, 23))
T_INITIAL = 18.0


@dataclass(frozen=True)
class Room:
    R: float = 5.0  # °C/kW
    C: float = 3.0  # kWh/°C
    p_max: float = 8.0  # kW

    @property
    def decay(self):
        return np.exp(-DT / (self.R * self.C))

    def step(self, T, P, t_out):
        """Exact solution over one step, with P and t_out held constant."""
        a = self.decay
        return t_out + self.R * P + (T - t_out - self.R * P) * a

    def power_to_reach(self, T, target, t_out):
        a = self.decay
        P = (target - t_out - (T - t_out) * a) / (self.R * (1 - a))
        return float(min(max(P, 0.0), self.p_max))


@dataclass
class Inputs:
    hour: np.ndarray  # hours since start, one entry per step boundary (N_STEPS + 1)
    t_out: np.ndarray
    occupied: np.ndarray
    setpoint: np.ndarray
    price: np.ndarray


def is_occupied(hour):
    h = hour % 24
    return any(start <= h < end for start, end in OCCUPIED_HOURS)


def dynamic_price(hour):
    # Stylised on the mean Dutch weekday day-ahead profile, 13-24 January 2025.
    h = hour % 24
    if h < 6 or h >= 22:
        return 0.10
    if 7 <= h < 9 or 17 <= h < 20:
        return 0.20
    return 0.14


def make_inputs(scenario):
    hour = np.arange(N_STEPS + 1) * DT
    t_out = 3.0 + 4.0 * np.cos(2 * np.pi * (hour - 15) / 24)
    occupied = np.array([is_occupied(h) for h in hour])
    warm = np.array([is_occupied(h) or is_occupied(h + WARMUP_LEAD) for h in hour])
    setpoint = np.where(warm, SETPOINT, SETBACK)
    price = np.array([dynamic_price(h) for h in hour])
    if scenario == "constant":
        price = np.full_like(price, price[:N_STEPS].mean())
    elif scenario != "dynamic":
        raise ValueError(f"unknown scenario {scenario!r}")
    return Inputs(hour, t_out, occupied, setpoint, price)


def comfort_violation(T, occupied, tol=1e-9):
    """Distance outside the comfort band (°C) if occupied, else 0."""
    if not occupied:
        return 0.0
    v = max(0.0, FLOOR - T, T - CEILING)
    return v if v > tol else 0.0


def thermostat(room, inputs, T, k):
    """Fixed-schedule thermostat: power to reach the scheduled setpoint at the next step."""
    return room.power_to_reach(T, inputs.setpoint[k], inputs.t_out[k])
