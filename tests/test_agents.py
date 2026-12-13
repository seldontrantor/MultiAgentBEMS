import numpy as np
import pytest

from bems.agents import HORIZON, arbitrate, energy_agent, horizon_cost
from bems.model import CEILING, DT, Room, make_inputs, thermostat
from bems.simulate import metrics, run_multi_agent

room = Room()
dynamic = make_inputs("dynamic")
PEAK_OCCUPIED = int(17.5 / DT)


def test_cheaper_feasible_proposal_wins():
    power, row = arbitrate(room, dynamic, 20.55, PEAK_OCCUPIED)
    assert row["energy_intent"] == "curtail"
    assert row["rule"] == "min horizon cost"
    assert row["selected"] == "energy" and power == 0.0
    assert row["energy_cost"] < row["comfort_cost"]


def test_comfort_overrides_infeasible_energy_proposal():
    power, row = arbitrate(room, dynamic, 20.05, PEAK_OCCUPIED)
    assert row["rule"] == "feasibility"
    assert row["selected"] == "comfort" and power > 0
    assert row["comfort_override"] and not row["infeasible"]


def test_min_violation_when_nothing_is_feasible():
    power, row = arbitrate(room, dynamic, 15.0, PEAK_OCCUPIED)
    assert row["rule"] == "min violation"
    assert row["infeasible"] and not row["comfort_override"]
    assert row["selected"] == "comfort" and power == room.p_max


def test_equal_infeasible_proposals_are_flagged():
    constant = make_inputs("constant")
    power, row = arbitrate(room, constant, 15.0, int(16.5 / DT))
    assert row["comfort_kW"] == row["energy_kW"] == power == room.p_max
    assert row["rule"] == "min violation" and row["infeasible"]


def test_horizon_cost_uses_thermostat_continuation():
    k = int(15.0 / DT)
    for first in (0.0, 3.0, room.p_max):
        T, expected = 20.5, 0.0
        for j in range(k, k + HORIZON):
            P = first if j == k else thermostat(room, dynamic, T, j)
            expected += dynamic.price[j] * P * DT
            T = room.step(T, P, dynamic.t_out[j])
        assert horizon_cost(room, dynamic, 20.5, k, first) == pytest.approx(expected)


def test_preheat_stays_below_ceiling():
    k = int(16.5 / DT)
    for T in np.linspace(18.0, CEILING, 21):
        p = energy_agent(room, dynamic, T, k)
        assert p.intent == "preheat"
        assert room.step(T, p.power, dynamic.t_out[k]) <= CEILING + 1e-9


def test_multi_agent_run_is_bounded_and_deterministic():
    for scenario in ("constant", "dynamic"):
        inputs = make_inputs(scenario)
        a, b = run_multi_agent(room, inputs), run_multi_agent(room, inputs)
        assert np.array_equal(a.T, b.T) and a.log == b.log
        assert a.P.min() >= 0 and a.P.max() <= room.p_max
        assert a.T.max() <= CEILING
        assert len(a.log) == len(a.P)
        assert metrics(a, inputs)["energy_kWh"] > 0
