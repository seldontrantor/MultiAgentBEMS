import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np

from .model import CEILING, DT, FLOOR, HOURS, N_STEPS

COLORS = {"Thermostat baseline": "#f47230", "Multi-agent": "#257de0"}
TEXT, MUTED, GRID = "#191919", "#666666", "#e6e6e6"
DECISIONS = ["Agree", "Energy: cheaper", "Comfort: cheaper/tie",
             "Comfort override", "Infeasible"]


def _decision(row):
    if row["infeasible"]:
        return "Infeasible"
    if row["comfort_override"]:
        return "Comfort override"
    if row["rule"] == "agree":
        return "Agree"
    return "Energy: cheaper" if row["selected"] == "energy" else "Comfort: cheaper/tie"


def _shade_occupied(ax, inputs):
    occ = inputs.occupied[:N_STEPS]
    starts = np.flatnonzero(np.diff(np.r_[0, occ.astype(int)]) == 1)
    ends = np.flatnonzero(np.diff(np.r_[occ.astype(int), 0]) == -1) + 1
    for s, e in zip(starts, ends):
        ax.axvspan(s * DT, e * DT, color="#f2f2f2", zorder=0, lw=0)


def plot_results(runs, inputs_by_scenario, path):
    """runs[scenario][controller] -> Result."""
    scenarios = list(runs)
    fig, axes = plt.subplots(4, len(scenarios), figsize=(12, 9.5), sharex=True, sharey="row",
                             gridspec_kw={"height_ratios": [1, 2, 1.6, 1.3]})
    plt.rcParams.update({"font.size": 9})
    edges = np.arange(N_STEPS + 1) * DT

    for col, scenario in enumerate(scenarios):
        inputs = inputs_by_scenario[scenario]
        ax_price, ax_temp, ax_power, ax_dec = axes[:, col]
        ax_price.set_ylim(0, 0.22)
        ax_price.set_title(f"{scenario.capitalize()} price", color=TEXT, fontsize=10, loc="left")
        for ax in axes[:, col]:
            _shade_occupied(ax, inputs)
            ax.grid(axis="y", color=GRID, lw=0.8)
            for spine in ("top", "right"):
                ax.spines[spine].set_visible(False)
            for spine in ("left", "bottom"):
                ax.spines[spine].set_color(MUTED)
            ax.tick_params(colors=MUTED)

        ax_price.stairs(inputs.price[:N_STEPS], edges, color=TEXT, lw=1.5, baseline=None)
        ax_temp.axhline(FLOOR, color=MUTED, lw=0.8, ls="--")
        ax_temp.axhline(CEILING, color=MUTED, lw=0.8, ls="--")
        for name, res in runs[scenario].items():
            ax_temp.plot(edges, res.T, color=COLORS[name], lw=2, label=name)
            ax_power.stairs(res.P, edges, color=COLORS[name], lw=1.5, baseline=None, label=name)
            overrides = [i for i, r in enumerate(res.log) if r["comfort_override"]]
            if overrides:
                ax_power.plot((np.array(overrides) + 0.5) * DT, res.P[overrides], "o", ms=5,
                              mfc="white", mec=COLORS[name], mew=1.5, label="Comfort override")

        for i, row in enumerate(runs[scenario]["Multi-agent"].log):
            y = DECISIONS.index(_decision(row))
            color = MUTED if y == 0 else COLORS["Multi-agent"]
            ax_dec.broken_barh([(i * DT, DT)], (y - 0.35, 0.7), color=color, lw=0)
        ax_dec.set_yticks(range(len(DECISIONS)))
        ax_dec.set_yticklabels(DECISIONS)
        ax_dec.set_ylim(len(DECISIONS) - 0.5, -0.5)
        ax_dec.grid(False)

    axes[0, 0].set_ylabel("Price (€/kWh)", color=TEXT)
    axes[1, 0].set_ylabel("Indoor temperature (°C)", color=TEXT)
    axes[2, 0].set_ylabel("Heater power (kW)", color=TEXT)
    axes[3, 0].set_ylabel("Arbiter decision", color=TEXT)

    dyn = axes[:, -1]
    dyn[1].annotate("Pre-heat before price peak", xy=(17.0, 21.36), xytext=(19.5, 22.3), color=TEXT,
                    fontsize=8, arrowprops=dict(arrowstyle="->", color=MUTED, lw=1))
    dyn[1].annotate("High price: energy agent cuts heating;\n20 °C floor: comfort overrides",
                    xy=(19.0, 20.0), xytext=(23.5, 21.4), color=TEXT, fontsize=8,
                    arrowprops=dict(arrowstyle="->", color=MUTED, lw=1))
    axes[1, 0].text(0.3, CEILING - 0.3, "Comfort band 20–23 °C, occupied hours shaded", color=MUTED, fontsize=8)
    for ax in axes[-1]:
        ax.set_xlabel("Time (h)", color=TEXT)
        ax.set_xticks(np.arange(0, HOURS + 1, 6))
        ax.set_xlim(0, HOURS)

    handles, labels = axes[2, -1].get_legend_handles_labels()
    fig.legend(handles, labels, loc="upper center", ncol=3, frameon=False, labelcolor=TEXT)
    fig.tight_layout(rect=(0, 0, 1, 0.95))
    fig.savefig(path, dpi=150)
    plt.close(fig)
