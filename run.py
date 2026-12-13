"""Run both controllers on both price scenarios and write results/."""
import csv
from pathlib import Path

from bems.model import Room, make_inputs
from bems.plot import plot_results
from bems.simulate import metrics, run_baseline, run_multi_agent

OUT = Path(__file__).parent / "results"
CONTROLLERS = {"Thermostat baseline": run_baseline, "Multi-agent": run_multi_agent}


def fmt(value):
    return f"{value:.3f}" if isinstance(value, float) else value


def main():
    OUT.mkdir(exist_ok=True)
    room = Room()
    inputs = {s: make_inputs(s) for s in ("constant", "dynamic")}
    runs = {s: {name: run(room, inp) for name, run in CONTROLLERS.items()} for s, inp in inputs.items()}

    summary = []
    for scenario, by_controller in runs.items():
        for name, res in by_controller.items():
            m = metrics(res, inputs[scenario])
            if name == "Thermostat baseline":
                m["overrides"] = m["infeasible"] = ""
            summary.append({"scenario": scenario, "controller": name, **m})

    with open(OUT / "summary.csv", "w", newline="") as f:
        writer = csv.DictWriter(f, fieldnames=list(summary[0]))
        writer.writeheader()
        writer.writerows({k: fmt(v) for k, v in row.items()} for row in summary)

    rows = [{"scenario": s, **r} for s in runs for r in runs[s]["Multi-agent"].log]
    with open(OUT / "decision_log.csv", "w", newline="") as f:
        writer = csv.DictWriter(f, fieldnames=list(rows[0]))
        writer.writeheader()
        writer.writerows({k: fmt(v) for k, v in row.items()} for row in rows)

    plot_results(runs, inputs, OUT / "figure.png")

    print(f"{'scenario':10}{'controller':22}{'energy kWh':>12}{'cost EUR':>10}{'viol degC.h':>13}{'overrides':>11}")
    for r in summary:
        print(f"{r['scenario']:10}{r['controller']:22}{r['energy_kWh']:12.2f}{r['cost_eur']:10.2f}"
              f"{r['violation_degCh']:13.2f}{r['overrides']!s:>11}")


if __name__ == "__main__":
    main()
