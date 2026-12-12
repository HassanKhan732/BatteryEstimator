#!/usr/bin/env python3
"""
run_report.py - validation tests, parameter sweeps and figures for the
Smartphone Battery Life and Power Consumption Estimator (GER112, Topic 7).
Run:  python run_report.py      (needs numpy and matplotlib)
Creates figs/*.png and results.json
"""
import json
import os
from dataclasses import replace

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np

import battery_estimator as be

plt.rcParams.update({"font.family": "serif", "font.size": 10, "axes.grid": True,
                     "grid.alpha": 0.3, "figure.dpi": 100})
os.makedirs("figs", exist_ok=True)

bat = be.Battery()
phone = be.Phone()
acts = be.default_activities()
sched = be.DEFAULT_SCHEDULE
day = be.daily_summary(sched, acts, phone)
R = {}  # results collected for the report


def pct_err(measured, reference):
    return 100.0 * abs(measured - reference) / abs(reference)


# ----------------------------------------------------------------------
# 1. Testing and validation against hand calculations
# ----------------------------------------------------------------------
tests = []

# T1 stored energy  E = Q V
hand = 5.0 * 3.85                      # 5 Ah x 3.85 V = 19.25 Wh
code = be.Battery(5000, 3.85).ideal_energy_wh()
tests.append(("T1", "Stored energy, 5000 mAh at 3.85 V", "Wh", hand, code))

# T2 ideal constant load, constant voltage, no resistance: t = E/P
const_v = lambda s: 3.85
sim = be.simulate_discharge(lambda t: 2.5, be.Battery(5000, 3.85, 0.0, cutoff_v=0.0),
                            eta=1.0, dt=1.0, ocv=const_v)
hand = 19.25 / 2.5                     # 7.70 h
tests.append(("T2", "Ideal life at constant 2.5 W (R = 0)", "h", hand, sim["life_h"]))

# T3 CPU dynamic power  P = P_leak + u C V^2 f
hand = 0.02 + 0.5 * 1.0e-9 * 0.9 ** 2 * 2.4e9   # 0.992 W
code = be.cpu_power(0.5, be.Phone())
tests.append(("T3", "CPU power at 50 % utilisation", "W", hand, code))

# T4 real battery with internal resistance (closed-form current)
P, V, Rint = 3.0, 3.85, 0.12
i_hand = (V - (V ** 2 - 4 * Rint * P) ** 0.5) / (2 * Rint)   # 0.7991 A
hand = 5.0 / i_hand                                            # Q / I
sim = be.simulate_discharge(lambda t: P, be.Battery(5000, 3.85, Rint, cutoff_v=0.0),
                            eta=1.0, dt=1.0, ocv=const_v)
tests.append(("T4", "Life at 3.0 W with R_int = 0.12 ohm", "h", hand, sim["life_h"]))
R["t4_current_a"] = i_hand

# T5 linearly varying V_oc: t = Q * mean(V) / P  (integral done by hand)
lin = lambda s: 3.3 + 0.9 * s
hand = 5.0 * 3.75 / 2.0                                        # 9.375 h
sim = be.simulate_discharge(lambda t: 2.0, be.Battery(5000, 3.85, 0.0, cutoff_v=0.0),
                            eta=1.0, dt=1.0, ocv=lin)
tests.append(("T5", "Life at 2.0 W with V_oc = 3.3 + 0.9 SoC", "h", hand, sim["life_h"]))

# T6 daily average power:  (20 h x 0.1 W + 4 h x 2 W) / 24 h
p_avg = (20 * 0.1 + 4 * 2.0) / 24.0
hand = 19.25 / p_avg
a1 = {"S": be.Activity("S", False, 0, 0, "off", 0), "A": be.Activity("A", False, 0, 0, "off", 0)}
ph0 = be.Phone(p_leak=0.0, base_w=0.1)
ph0.net = {"off": (0, 0)}
a1["A"] = be.Activity("A", True, 0.0, 0, "off", 0)
ph0.disp_base, ph0.disp_slope = 1.9, 0.0       # display 1.9 W + base 0.1 W = 2.0 W
d = be.daily_summary([("S", 20), ("A", 4)], a1, ph0)
code = be.ideal_life_h(be.Battery(5000, 3.85), d["avg_power_w"])
tests.append(("T6", "Ideal life, 20 h at 0.1 W + 4 h at 2 W", "h", hand, code))

R["tests"] = [{"id": t[0], "name": t[1], "unit": t[2], "hand": t[3], "code": t[4],
               "err": pct_err(t[4], t[3])} for t in tests]

# ----------------------------------------------------------------------
# 2. Baseline results
# ----------------------------------------------------------------------
comps = {k: be.component_powers(acts[k], phone) for k in acts}
R["activities"] = {k: {"name": acts[k].name, "hours": day["hours"][k],
                       "power": day["power_w"][k], "energy": day["energy_wh"][k],
                       "components": comps[k]} for k in day["hours"]}
R["daily_energy_wh"] = day["total_energy_wh"]
R["avg_power_w"] = day["avg_power_w"]
t_ideal = be.ideal_life_h(bat, day["avg_power_w"])
res = be.simulate_discharge(be.make_power_fn(sched, acts, phone), bat, phone.converter_eff, dt=10)
R["life_ideal_h"] = t_ideal
R["life_real_h"] = res["life_h"]
R["peak_current_a"] = float(res["i_a"].max())
R["loss_wh"] = float(np.trapezoid(res["p_loss_w"], res["t_s"]) / 3600.0)
R["ocv_mean"] = float(np.trapezoid(be.OCV_TABLE, be.SOC_TABLE))
R["energy_ideal_wh"] = bat.ideal_energy_wh()

# ---- Fig 1: component power per activity (stacked) ----
keys = list(day["hours"].keys())
names = [acts[k].name for k in keys]
cnames = ["Display", "CPU", "Network", "GPS", "Camera", "Audio", "Base"]
colors = ["#4c72b0", "#dd8452", "#55a868", "#c44e52", "#8172b3", "#937860", "#8c8c8c"]
fig, ax = plt.subplots(figsize=(6.3, 3.4))
bottom = np.zeros(len(keys))
for c, col in zip(cnames, colors):
    vals = np.array([comps[k][c] for k in keys])
    ax.bar(names, vals, bottom=bottom, label=c, color=col)
    bottom += vals
ax.set_ylabel("Load power (W)")
ax.set_title("Power consumption by component for each activity")
ax.legend(ncol=4, fontsize=8, loc="upper right")
plt.setp(ax.get_xticklabels(), rotation=25, ha="right")
ax.set_ylim(0, bottom.max() * 1.3)
fig.tight_layout(); fig.savefig("figs/fig1_power_components.png", dpi=200); plt.close(fig)

# ---- Fig 2: SoC and terminal voltage over time ----
th = res["t_s"] / 3600.0
ideal_soc = 1 - th * day["avg_power_w"] / bat.ideal_energy_wh()
fig, (a1_, a2_) = plt.subplots(2, 1, figsize=(6.3, 4.6), sharex=True)
a1_.plot(th, res["soc"] * 100, label="Real battery (numerical)", color="#c44e52")
a1_.plot(th[ideal_soc >= 0], ideal_soc[ideal_soc >= 0] * 100, "--",
         label="Ideal (E = QV, no losses)", color="#4c72b0")
a1_.set_ylabel("State of charge (%)")
a1_.set_title("Discharge of the 5000 mAh battery over the daily usage profile")
a1_.legend(fontsize=8)
a2_.plot(th, res["v_t"], color="#55a868")
a2_.set_xlabel("Time (h)"); a2_.set_ylabel("Terminal voltage (V)")
fig.tight_layout(); fig.savefig("figs/fig2_soc_voltage.png", dpi=200); plt.close(fig)

# ---- Fig 3: daily energy by activity ----
fig, ax = plt.subplots(figsize=(6.3, 3.0))
en = [day["energy_wh"][k] for k in keys]
hrs = [day["hours"][k] for k in keys]
bars = ax.barh(names, en, color="#4c72b0")
for b, e, h in zip(bars, en, hrs):
    ax.text(b.get_width() + 0.05, b.get_y() + b.get_height() / 2,
            f"{e:.2f} Wh ({h:.2f} h)", va="center", fontsize=8)
ax.set_xlabel("Energy used per day (Wh)")
ax.set_title("Daily energy by activity")
ax.set_xlim(0, max(en) * 1.4); ax.invert_yaxis()
fig.tight_layout(); fig.savefig("figs/fig3_energy_share.png", dpi=200); plt.close(fig)

# ----------------------------------------------------------------------
# 3. Parameter studies
# ----------------------------------------------------------------------
# 3a brightness: continuous use of three activities
bvals = np.linspace(0.0, 1.0, 11)
sweep_b = {}
for k in ("Social", "Video", "Gaming"):
    ideal, real = [], []
    for b in bvals:
        a = replace(acts[k], brightness=float(b))
        p = be.total_power(a, phone)
        ideal.append(be.ideal_life_h(bat, p))
        real.append(be.real_life_h(p, bat, phone.converter_eff))
    sweep_b[k] = (ideal, real)
fig, ax = plt.subplots(figsize=(6.3, 3.6))
for k, col in zip(sweep_b, ["#4c72b0", "#55a868", "#c44e52"]):
    ax.plot(bvals * 100, sweep_b[k][0], "--", color=col)
    ax.plot(bvals * 100, sweep_b[k][1], "-", color=col, label=acts[k].name)
ax.plot([], [], "k--", label="dashed: ideal"); ax.plot([], [], "k-", label="solid: real")
ax.set_xlabel("Screen brightness (%)"); ax.set_ylabel("Continuous screen-on time (h)")
ax.set_title("Battery life versus brightness")
ax.legend(fontsize=8)
fig.tight_layout(); fig.savefig("figs/fig4_brightness.png", dpi=200); plt.close(fig)
R["brightness"] = {k: {"b": bvals.tolist(), "ideal": v[0], "real": v[1]} for k, v in sweep_b.items()}

# 3b temperature and state of health (equivalent constant load)
pf = be.make_power_fn(sched, acts, phone)
temps = np.arange(-10, 41, 5)
p_eq = day["avg_power_w"]          # equivalent constant load for a clean comparison
life_T = [be.real_life_h(p_eq, be.Battery(temp_c=float(T)), phone.converter_eff) for T in temps]
sohs = np.linspace(1.0, 0.6, 9)
life_S = [be.real_life_h(p_eq, be.Battery(soh=float(s)), phone.converter_eff) for s in sohs]
fig, (a1_, a2_) = plt.subplots(1, 2, figsize=(6.3, 3.0))
a1_.plot(temps, life_T, "o-", color="#4c72b0"); a1_.set_xlabel("Temperature (deg C)")
a1_.set_ylabel("Battery life (h)"); a1_.set_title("Effect of temperature")
a2_.plot(sohs * 100, life_S, "s-", color="#c44e52"); a2_.set_xlabel("State of health (%)")
a2_.set_title("Effect of battery ageing"); a2_.invert_xaxis()
fig.tight_layout(); fig.savefig("figs/fig5_temp_soh.png", dpi=200); plt.close(fig)
R["temp"] = {"T": temps.tolist(), "life": life_T}
R["soh"] = {"soh": sohs.tolist(), "life": life_S}

# 3c ideal vs real at constant load power
pw = np.logspace(np.log10(0.2), np.log10(8.0), 40)
li = [be.ideal_life_h(bat, p) for p in pw]
lr = [be.real_life_h(p, bat, phone.converter_eff, dt=30) for p in pw]
fig, ax = plt.subplots(figsize=(6.3, 3.4))
ax.loglog(pw, li, "--", label="Ideal  t = E/P", color="#4c72b0")
ax.loglog(pw, lr, "-", label="Real (R_int, converter, V_oc(SoC))", color="#c44e52")
from matplotlib.ticker import ScalarFormatter, NullFormatter
for axis in (ax.xaxis, ax.yaxis):
    axis.set_major_formatter(ScalarFormatter()); axis.set_minor_formatter(NullFormatter())
ax.set_xticks([0.2, 0.5, 1, 2, 4, 8]); ax.set_yticks([2, 5, 10, 20, 50, 100])
ax.set_xlabel("Constant load power (W)"); ax.set_ylabel("Battery life (h)")
ax.set_title("Ideal versus real battery life"); ax.legend(fontsize=8)
fig.tight_layout(); fig.savefig("figs/fig6_ideal_real.png", dpi=200); plt.close(fig)
R["ideal_real"] = {"p": pw.tolist(), "ideal": li, "real": lr}
sel = {}
for p in (0.5, 1.0, 2.0, 4.0, 6.0):
    sel[str(p)] = (be.ideal_life_h(bat, p), be.real_life_h(p, bat, phone.converter_eff, dt=20))
R["ideal_real_table"] = sel

# 3d network technology for video streaming
net_res = {}
for n in ("wifi", "4g", "5g"):
    p = be.total_power(acts["Video"], phone, network=n)
    net_res[n] = {"power": p, "life": be.real_life_h(p, bat, phone.converter_eff)}
R["network"] = net_res

# 3e DVFS: gaming at full and reduced clock (V scales roughly with f)
dv = {}
for label, f, v in (("2.4 GHz, 0.90 V", 2.4e9, 0.90), ("1.8 GHz, 0.80 V", 1.8e9, 0.80),
                    ("1.2 GHz, 0.70 V", 1.2e9, 0.70)):
    pc = be.cpu_power(acts["Gaming"].cpu_util, phone, f, v)
    p = be.total_power(acts["Gaming"], phone, f_hz=f, v_core=v)
    dv[label] = {"cpu_w": pc, "total_w": p, "life": be.real_life_h(p, bat, phone.converter_eff)}
R["dvfs"] = dv

# 3f real-world daily scenarios
scen = {}
for label, b in (("New, 25 C", be.Battery()),
                 ("Cold, 0 C", be.Battery(temp_c=0.0)),
                 ("Aged, SoH 80 %", be.Battery(soh=0.80)),
                 ("Cold and aged", be.Battery(temp_c=0.0, soh=0.80))):
    s = be.simulate_discharge(pf, b, phone.converter_eff, dt=20)
    scen[label] = {"life": s["life_h"], "life_eq": be.real_life_h(p_eq, b, phone.converter_eff),
                   "r_mohm": b.resistance() * 1000, "cap_factor": b.capacity_factor()}
R["scenarios"] = scen

# step-size convergence of the numerical method
conv = {}
for dt in (60, 30, 10, 1):
    conv[str(dt)] = be.simulate_discharge(pf, bat, phone.converter_eff, dt=dt)["life_h"]
R["convergence"] = conv

with open("results.json", "w") as f:
    json.dump(R, f, indent=1)
print(json.dumps({k: R[k] for k in ("life_ideal_h", "life_real_h", "loss_wh", "ocv_mean",
                                    "network", "dvfs", "scenarios", "convergence")}, indent=1))
for t in R["tests"]:
    print(t["id"], f"{t['hand']:.4f} {t['code']:.4f} {t['err']:.4f}%")
