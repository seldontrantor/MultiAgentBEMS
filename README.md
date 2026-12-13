# MultiAgentBEMS

A concept-level prototype of multi-agent coordination for building energy management. Two rule-based agents, one for comfort and one for energy cost, propose heating actions for a single room. A lexicographic arbiter picks one at every 15-minute step and logs why. The result is compared with a fixed thermostat under a constant and a dynamic electricity price.

## Purpose

The prototype shows three things in a form that can be inspected step by step:

- **Coordination:** two agents with different objectives act on one shared heater.
- **Competing priorities:** high prices coincide with occupied hours that need heating.
- **Explainable decisions:** every step records both proposals, the rule applied and the reason.

It is a small, reproducible experiment, not an optimisation or learning method. All inputs are deterministic, so every run gives the same output.

## Model

- **Room:** a single-zone RC model with thermal resistance R = 5 °C/kW and heat capacity C = 3 kWh/°C, giving a time constant of 15 h. It is stepped with the exact solution for constant input over each step:

  `T[k+1] = T_out + R·P + (T[k] − T_out − R·P)·exp(−Δt/RC)`
- **Heater:** an electric resistance heater, 0–8 kW.
- **Weather:** outdoor temperature of 3 ± 4 °C over a daily cycle, warmest at 15:00.
- **Occupancy:** 06:00–09:00 and 16:00–23:00.
  - Comfort band 20–23 °C when occupied.
  - Setback of 18 °C otherwise.
  - The 20.5 °C setpoint starts 2 h before occupancy.
- **Simulation:** 48 h in 15-minute steps, starting from 18 °C.

## Agents

- **Comfort agent:** proposes the power needed to reach the scheduled setpoint at the next step, within the heater limit.
- **Energy agent:** knows the price schedule and looks 4 h ahead. A step counts as a peak if its price is more than 1.25 × the mean price. It proposes one of three actions:
  - **curtail:** 0 kW during a peak step.
  - **pre-heat:** heat towards 22.5 °C, below the 23 °C ceiling, when a peak step falls inside the 4 h cost horizon (the current step and the next 15).
  - **coast:** otherwise, the minimum power that keeps the next step at the lower bound: 20 °C from the start of warm-up, 18 °C otherwise.

Both agents are rule-based.

## Workflow

At every 15-minute step:

```mermaid
flowchart LR
    W["Weather, occupancy,<br/>setpoint schedule"] --> CA["Comfort agent<br/>reach setpoint"]
    W --> EA["Energy agent<br/>curtail / pre-heat / coast"]
    P["Price schedule"] --> EA
    T["Room temperature"] --> CA & EA
    CA -- proposal --> AR{"Arbiter"}
    EA -- proposal --> AR
    M["RC model<br/>(prediction)"] -. "next-step temperature,<br/>4 h cost with thermostat continuation" .-> AR
    AR -- "1. comfort band, if next step occupied<br/>2. lowest 4 h cost<br/>3. else least violation" --> H["Heater power"]
    AR --> L[("Decision log")]
    H --> R["RC model<br/>(simulation)"] --> T
```

## Arbitration rule

The arbiter is lexicographic: comfort is checked first, cost second.

1. **Feasibility.** A proposal is feasible if the predicted temperature at the next step lies within 20–23 °C whenever that step is occupied.
2. **Cost.** Among feasible proposals, choose the lowest predicted cost over the next 4 h, or until the end of the simulation if that comes sooner; the log reason states the duration used. Both candidates are costed the same way: the proposed power for the first step, then the thermostat rule for the remaining steps. Ties go to the comfort proposal.
3. **Fallback.** If neither proposal is feasible, choose the one with the smaller comfort violation and flag the step as infeasible.

A step is flagged `comfort_override` when the comfort proposal was feasible, the energy proposal was not, and the comfort proposal was selected.

## Baseline and scenarios

**Baseline.** The thermostat uses the same setpoint schedule, heater limit, weather, occupancy and initial temperature as the multi-agent controller, and never looks at prices. It applies the same rule as the comfort agent, so the comparison shows what the energy agent and the arbiter add.

**Scenarios.** The two scenarios differ only in price:

| Scenario | Price |
|---|---|
| Dynamic | €0.10/kWh at night (22–06), €0.20/kWh in peaks (07–09 and 17–20), €0.14/kWh otherwise |
| Constant | The time-average of the dynamic profile, €0.139/kWh |

The dynamic levels are stylised on the mean Dutch weekday day-ahead price for 13–24 January 2025, by hour in CET. The source query is `https://api.energy-charts.info/price?bzn=NL&start=2025-01-13&end=2025-01-25`. That profile is about €0.10/kWh at night, with peaks of €0.17–0.23/kWh around 07–09 and 16–19. They are wholesale prices; taxes and network charges are omitted.

## How to run

```
pip install -r requirements.txt pytest
python run.py          # writes results/summary.csv, results/decision_log.csv, results/figure.png
python -m pytest -q
```

Tested with Python 3.9, numpy 1.21 and matplotlib 3.5.

## Results

| Scenario | Controller | Energy (kWh) | Cost (€) | Occupied comfort violation (°C·h) | Comfort overrides |
|---|---|---|---|---|---|
| Constant | Thermostat | 162.11 | 22.56 | 0.00 | |
| Constant | Multi-agent | 157.81 | 21.96 | 0.00 | 0 |
| Dynamic | Thermostat | 162.11 | 22.08 | 0.00 | |
| Dynamic | Multi-agent | 159.61 | 21.00 | 0.00 | 12 |

![Price, indoor temperature, heater power and arbiter decisions for both controllers under constant and dynamic prices](results/figure.png)

The bottom panel shows, for every step of the multi-agent run, how the arbiter decided:
- the agents agreed;
- the energy proposal was chosen as cheaper;
- the comfort proposal was chosen as cheaper or on a tie;
- the comfort agent overrode an infeasible energy proposal;
- no proposal was feasible.

- **Constant price:** the multi-agent controller costs 2.7% less than the thermostat. With no peaks, the energy agent only coasts. The arbiter accepts this because it is cheaper over the horizon, so the room is held at the 20 °C floor instead of 20.5 °C. The saving here comes entirely from lower total energy.
- **Dynamic price:** the multi-agent controller costs 4.9% less, using 1.5% less energy.
  - **Pre-heating, evening:** the arbiter rejects pre-heating until 30 minutes before the 17:00 peak. Earlier, the extra heat costs more within the 4 h horizon than it saves. From 16:30 it accepts, and the room enters the peak at 21.4 °C.
  - **Pre-heating, morning:** the arbiter accepts pre-heating in two single steps, at 05:45 and 06:45. The room enters the 07:00 peak at 20.8 °C.
  - **Overrides:** during occupied peaks, curtailment is accepted while the room is above the floor. When curtailing would take it below 20 °C, the comfort agent overrides. This happened 12 times and produces the sawtooth in the figure.
- **Where the savings come from:** cost differences come from both when the heating happens and how much energy is used in total. The constant scenario is a reference comparison. The gap between the two scenarios also reflects changes in temperature, heat loss and total energy, so it does not isolate the effect of timing.

<sub>Side note: a second baseline holding 20.0 °C would separate savings from shifting heat in time from savings from the lower temperature. It is not included in this prototype.</sub>

## Decision log

`results/decision_log.csv` has one row per step and scenario for the multi-agent controller. Each row holds:

- **Inputs:** time, occupancy, price, outdoor temperature and starting temperature.
- **Proposals:** each agent's power, predicted next temperature and 4 h cost, and the energy agent's intent.
- **Decision:** the conflicting objectives, the rule applied, the selected agent, the action, the reason and the resulting temperature.
- **Flags:** `infeasible` and `comfort_override`.

Three rows from the dynamic scenario:

| Hour | Price | T start | Comfort kW | Energy intent, kW | Rule | Selected | Reason |
|---|---|---|---|---|---|---|---|
| 16.50 | 0.14 | 20.50 | 2.76 | pre-heat, 8.00 | min horizon cost | energy | Both feasible; over 4 h energy is cheaper (€2.199 vs €2.230). |
| 17.75 | 0.20 | 20.62 | 1.43 | curtail, 0.00 | min horizon cost | energy | Both feasible; over 4 h energy is cheaper (€2.148 vs €2.149). |
| 19.00 | 0.20 | 20.00 | 8.00 | curtail, 0.00 | feasibility | comfort | Energy proposal would reach 19.75 °C, outside the comfort band. |

## Limitations

- **Simplified physics:** one thermal zone with one resistance and one capacity, no solar or internal gains, and an ideal heater.
- **Perfect foresight:** the agents predict with the same model that is simulated, so predictions are exact.
- **Two agents:** a single heater and no negotiation beyond one proposal each per step.
- **Rule-based arbiter:** the feasibility check looks one step ahead. The cost comparison uses a fixed 4 h horizon and ignores the value of heat still stored in the room at its end. This is why pre-heating is accepted only shortly before a peak. The horizon is shorter in the last 4 h of the simulation.
- **Synthetic data:** a stylised price profile, a sinusoidal outdoor temperature and a fixed occupancy schedule over two identical days.

## Further development

- **Learning agents:** replace rule-based proposals with agents that learn policies, for example through reinforcement learning, while the arbiter's comfort check remains a safety layer that a learned agent cannot bypass.
- **Language interface:** use a language model to explain decisions to occupants in plain language and to turn their requests into constraints the agents can act on, with the arbiter keeping the final say.
- **Scaling coordination:** move from two agents and one room to many agents across rooms, occupants and the grid, coordinating through negotiation rather than a single fixed rule, with every exchange logged.

## Data and licence

The price levels are stylised on day-ahead prices for the Netherlands obtained from [Energy-Charts](https://www.energy-charts.info) (Fraunhofer ISE), which credits Bundesnetzagentur | SMARD.de as the source, under CC BY 4.0. Code under the MIT licence; see `LICENSE`.
