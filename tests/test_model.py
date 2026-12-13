import numpy as np
import pytest

from bems.model import (CEILING, DT, FLOOR, N_STEPS, SETBACK, SETPOINT, Room, is_occupied,
                        make_inputs)
from bems.simulate import metrics, run_baseline

room = Room()


def test_step_matches_analytic_solution():
    T0, P, t_out, hours = 15.0, 3.0, 2.0, 10.0
    T = T0
    for _ in range(int(hours / DT)):
        T = room.step(T, P, t_out)
    T_inf = t_out + room.R * P
    assert T == pytest.approx(T_inf + (T0 - T_inf) * np.exp(-hours / (room.R * room.C)))


def test_steady_state():
    t_out, P = 0.0, 4.0
    assert room.step(t_out + room.R * P, P, t_out) == pytest.approx(t_out + room.R * P)


def test_power_to_reach_and_limits():
    P = room.power_to_reach(19.0, 19.2, 3.0)
    assert 0 < P < room.p_max
    assert room.step(19.0, P, 3.0) == pytest.approx(19.2)
    assert room.power_to_reach(19.0, 30.0, 3.0) == room.p_max
    assert room.power_to_reach(22.0, 15.0, 3.0) == 0.0


def test_occupancy_and_setpoint_schedule():
    assert is_occupied(6.0) and is_occupied(22.75) and is_occupied(30.0)
    assert not is_occupied(5.75) and not is_occupied(9.0) and not is_occupied(23.0)
    inputs = make_inputs("dynamic")
    k = lambda h: int(h / DT)
    assert inputs.setpoint[k(4.0)] == SETPOINT
    assert inputs.setpoint[k(3.75)] == SETBACK
    assert inputs.setpoint[k(23.0)] == SETBACK


def test_constant_price_is_dynamic_mean():
    dyn, const = make_inputs("dynamic"), make_inputs("constant")
    assert np.allclose(const.price, dyn.price[:N_STEPS].mean())
    for name in ("hour", "t_out", "occupied", "setpoint"):
        assert np.array_equal(getattr(dyn, name), getattr(const, name))


def test_baseline_is_price_blind_and_keeps_comfort():
    runs = {s: run_baseline(room, make_inputs(s)) for s in ("constant", "dynamic")}
    assert np.array_equal(runs["constant"].T, runs["dynamic"].T)
    for s, res in runs.items():
        assert res.P.min() >= 0 and res.P.max() <= room.p_max
        m = metrics(res, make_inputs(s))
        assert m["violation_degCh"] == 0.0
        occ = make_inputs(s).occupied[:N_STEPS]
        assert res.T[:N_STEPS][occ].min() >= FLOOR
        assert res.T[:N_STEPS][occ].max() <= CEILING
