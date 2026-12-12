#!/usr/bin/env python3
"""
Smartphone Battery Life and Power Consumption Estimator
Applied Physics (GER112) - Complex Computing Problem, Topic 7
(Course unit: Current & Resistance)

Physics used
------------
    Q = I t              charge, current, time
    E = Q V              energy stored in the battery
    P = V I = I^2 R      electrical power, Joule heating
    V_t = V_oc - I R_int terminal voltage of a real battery
    P_dyn = C V^2 f      dynamic (switching) power of a CPU

All internal calculations use SI units (A, V, ohm, W, J, C, s).
Inputs given in mAh, Wh, hours or GHz are converted at the start.

Run:
    python battery_estimator.py                 # default phone and day
    python battery_estimator.py --interactive   # type your own values
    python battery_estimator.py --capacity 4500 --temp 5 --soh 0.85
"""
import argparse
import math
from dataclasses import dataclass, field, replace

import numpy as np

# ----------------------------------------------------------------------
# 1. Unit helpers (convert to SI once, at the start)
# ----------------------------------------------------------------------
def mah_to_coulomb(q_mah):
    """mAh -> coulomb (1 mAh = 1e-3 A * 3600 s = 3.6 C)."""
    return q_mah * 1e-3 * 3600.0


def joule_to_wh(e_joule):
    return e_joule / 3600.0


# ----------------------------------------------------------------------
# 2. Battery model
# ----------------------------------------------------------------------
# Open-circuit voltage of a typical Li-ion cell versus state of charge
SOC_TABLE = np.array([0.00, 0.05, 0.10, 0.20, 0.40, 0.60, 0.80, 0.90, 1.00])
OCV_TABLE = np.array([3.30, 3.52, 3.60, 3.66, 3.74, 3.85, 4.00, 4.10, 4.20])


def ocv_li_ion(soc):
    """Open-circuit voltage V_oc (V) for a state of charge between 0 and 1."""
    return float(np.interp(soc, SOC_TABLE, OCV_TABLE))


@dataclass
class Battery:
    capacity_mah: float = 5000.0   # rated capacity (mAh)
    nominal_v: float = 3.85        # nominal voltage (V)
    r_internal_25c: float = 0.080  # internal resistance at 25 C (ohm)
    soh: float = 1.0               # state of health (1.0 = new battery)
    temp_c: float = 25.0           # ambient temperature (deg C)
    cutoff_v: float = 3.30         # phone shuts down below this terminal voltage

    def ideal_energy_wh(self):
        """Ideal stored energy E = Q * V_nom in watt-hours."""
        return self.capacity_mah * 1e-3 * self.nominal_v

    def capacity_factor(self):
        """Usable fraction of rated capacity: cold loses ~0.8 % per deg C below 25 C."""
        f_temp = 1.0 - 0.008 * max(25.0 - self.temp_c, 0.0)
        return max(f_temp, 0.3) * self.soh

    def charge_c(self):
        """Usable charge in coulomb after temperature and ageing."""
        return mah_to_coulomb(self.capacity_mah) * self.capacity_factor()

    def resistance(self):
        """Internal resistance (ohm): rises 2 % per deg C below 25 C and with ageing."""
        k_temp = 1.0 + 0.02 * max(25.0 - self.temp_c, 0.0)
        k_age = 1.0 + 1.5 * (1.0 - self.soh)
        return self.r_internal_25c * k_temp * k_age


# ----------------------------------------------------------------------
# 3. Phone power model
# ----------------------------------------------------------------------
@dataclass
class Phone:
    c_eff: float = 1.0e-9        # effective switched capacitance (F)
    v_core: float = 0.90         # CPU core voltage (V)
    f_max_hz: float = 2.4e9      # CPU clock (Hz)
    p_leak: float = 0.02         # CPU leakage power (W)
    disp_base: float = 0.20      # display power at zero brightness (W)
    disp_slope: float = 1.00     # extra display power at full brightness (W)
    base_w: float = 0.03         # always-on system (RAM, sensors, PMIC) (W)
    gps_w: float = 0.40
    camera_w: float = 1.00
    audio_w: float = 0.25
    converter_eff: float = 0.90  # battery-to-load efficiency of the power IC
    # network: (idle power W, active power W)
    net: dict = field(default_factory=lambda: {
        "off": (0.00, 0.00), "wifi": (0.02, 0.80),
        "4g": (0.10, 1.40), "5g": (0.15, 2.00)})


@dataclass
class Activity:
    name: str
    screen_on: bool
    brightness: float      # 0 ... 1
    cpu_util: float        # 0 ... 1
    network: str
    net_duty: float        # fraction of time the radio is actively transferring
    gps: bool = False
    camera: bool = False
    audio: bool = False


def default_activities():
    return {
        "Standby":    Activity("Standby", False, 0.0, 0.01, "wifi", 0.02),
        "Social":     Activity("Social media", True, 0.5, 0.30, "4g", 0.50),
        "Video":      Activity("Video streaming", True, 0.6, 0.35, "wifi", 0.80, audio=True),
        "Gaming":     Activity("Gaming", True, 0.8, 0.80, "wifi", 0.50, audio=True),
        "Navigation": Activity("Navigation", True, 0.7, 0.45, "4g", 0.40, gps=True, audio=True),
        "Camera":     Activity("Camera", True, 0.7, 0.60, "4g", 0.05, camera=True),
        "Calls":      Activity("Voice calls", False, 0.0, 0.10, "4g", 0.30, audio=True),
    }


# One 24-hour day in time order: (activity key, duration in hours)
DEFAULT_SCHEDULE = [
    ("Standby", 7.00), ("Social", 0.50), ("Navigation", 0.50), ("Standby", 4.00),
    ("Social", 0.50), ("Calls", 1.00), ("Standby", 2.00), ("Camera", 0.25),
    ("Social", 1.50), ("Video", 2.00), ("Gaming", 1.00), ("Standby", 3.75),
]


def cpu_power(util, phone, f_hz=None, v_core=None):
    """P = P_leak + u * C * V^2 * f   (dynamic switching power)."""
    f = phone.f_max_hz if f_hz is None else f_hz
    v = phone.v_core if v_core is None else v_core
    return phone.p_leak + util * phone.c_eff * v ** 2 * f


def display_power(brightness, phone):
    """Display power rises linearly with brightness (OLED/LCD approximation)."""
    return phone.disp_base + phone.disp_slope * brightness


def network_power(kind, duty, phone):
    p_idle, p_active = phone.net[kind]
    return p_idle + duty * (p_active - p_idle)


def component_powers(act, phone, network=None, f_hz=None, v_core=None):
    """Return a dict of component powers in watt for one activity."""
    net_kind = act.network if network is None else network
    return {
        "Display": display_power(act.brightness, phone) if act.screen_on else 0.0,
        "CPU": cpu_power(act.cpu_util, phone, f_hz, v_core),
        "Network": network_power(net_kind, act.net_duty, phone),
        "GPS": phone.gps_w if act.gps else 0.0,
        "Camera": phone.camera_w if act.camera else 0.0,
        "Audio": phone.audio_w if act.audio else 0.0,
        "Base": phone.base_w,
    }


def total_power(act, phone, **kw):
    return sum(component_powers(act, phone, **kw).values())


def daily_summary(schedule, acts, phone):
    """Hours, load power and energy per activity, and the 24-hour average power."""
    hours, energy_wh = {}, {}
    for key, h in schedule:
        hours[key] = hours.get(key, 0.0) + h
    power = {k: total_power(acts[k], phone) for k in hours}
    for k in hours:
        energy_wh[k] = power[k] * hours[k]
    total_h = sum(hours.values())
    total_e = sum(energy_wh.values())
    return {"hours": hours, "power_w": power, "energy_wh": energy_wh,
            "total_energy_wh": total_e, "avg_power_w": total_e / total_h}


# ----------------------------------------------------------------------
# 4. Battery life: ideal (analytic) and real (numerical)
# ----------------------------------------------------------------------
def ideal_life_h(battery, avg_power_w):
    """Method A: t = E / P  (no losses, constant voltage, no derating)."""
    return battery.ideal_energy_wh() / avg_power_w


def make_power_fn(schedule, acts, phone):
    """Load power (W) as a function of time (s); the day repeats every 24 h."""
    edges, powers, t = [], [], 0.0
    for key, h in schedule:
        t += h * 3600.0
        edges.append(t)
        powers.append(total_power(acts[key], phone))
    period = edges[-1]

    def power_fn(t_s):
        tm = t_s % period
        for e, p in zip(edges, powers):
            if tm < e:
                return p
        return powers[-1]
    return power_fn


def simulate_discharge(power_fn, battery, eta=0.90, dt=10.0, ocv=ocv_li_ion,
                       t_max_h=600.0):
    """
    Method B: step-by-step (Euler) discharge of a real battery.
    At each step:  P_batt = P_load / eta
                   P_batt = V_oc I - I^2 R   ->  I = (V_oc - sqrt(V_oc^2 - 4 R P_batt)) / 2R
                   V_t = V_oc - I R ,  dSoC = I dt / Q
    Stops when V_t < cut-off or the charge is exhausted.
    """
    q = battery.charge_c()
    r = battery.resistance()
    t, soc = 0.0, 1.0
    T, S, V, I, L = [0.0], [1.0], [], [], []
    while t < t_max_h * 3600.0:
        p_batt = power_fn(t) / eta
        voc = ocv(soc)
        if r > 0.0:
            disc = voc * voc - 4.0 * r * p_batt
            if disc < 0.0:            # battery cannot deliver this power
                break
            i = (voc - math.sqrt(disc)) / (2.0 * r)
        else:
            i = p_batt / voc
        vt = voc - i * r
        if vt < battery.cutoff_v:
            break
        d_soc = i * dt / q
        if soc - d_soc <= 0.0:        # last, partial step
            t += dt * soc / d_soc
            soc = 0.0
            T.append(t); S.append(soc); V.append(vt); I.append(i); L.append(i * i * r)
            break
        soc -= d_soc
        t += dt
        T.append(t); S.append(soc); V.append(vt); I.append(i); L.append(i * i * r)
    V.insert(0, V[0] if V else ocv(1.0))
    I.insert(0, I[0] if I else 0.0)
    L.insert(0, L[0] if L else 0.0)
    return {"t_s": np.array(T), "soc": np.array(S), "v_t": np.array(V),
            "i_a": np.array(I), "p_loss_w": np.array(L), "life_h": t / 3600.0}


def real_life_h(power_w, battery, eta=0.90, dt=20.0):
    """Battery life (h) at a constant load power, real-battery model."""
    return simulate_discharge(lambda t: power_w, battery, eta, dt)["life_h"]


# ----------------------------------------------------------------------
# 5. Command-line interface
# ----------------------------------------------------------------------
def ask(prompt, default):
    """Prompt for a number; Enter keeps the default."""
    txt = input(f"{prompt} [{default}]: ").strip()
    return float(txt) if txt else default


def parse_args():
    p = argparse.ArgumentParser(description=__doc__,
                                formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("--capacity", type=float, default=5000.0, help="battery capacity (mAh)")
    p.add_argument("--voltage", type=float, default=3.85, help="nominal voltage (V)")
    p.add_argument("--rint", type=float, default=0.080, help="internal resistance at 25 C (ohm)")
    p.add_argument("--temp", type=float, default=25.0, help="ambient temperature (deg C)")
    p.add_argument("--soh", type=float, default=1.0, help="state of health, 0.5-1.0")
    p.add_argument("--eff", type=float, default=0.90, help="power-converter efficiency")
    p.add_argument("--interactive", action="store_true", help="enter values at the keyboard")
    return p.parse_args()


def main():
    a = parse_args()
    if a.interactive:
        a.capacity = ask("Battery capacity (mAh)", a.capacity)
        a.voltage = ask("Nominal voltage (V)", a.voltage)
        a.rint = ask("Internal resistance at 25 C (ohm)", a.rint)
        a.temp = ask("Ambient temperature (deg C)", a.temp)
        a.soh = ask("State of health (0.5-1.0)", a.soh)
        a.eff = ask("Converter efficiency (0.7-1.0)", a.eff)

    bat = Battery(a.capacity, a.voltage, a.rint, a.soh, a.temp)
    phone = Phone(converter_eff=a.eff)
    acts = default_activities()
    day = daily_summary(DEFAULT_SCHEDULE, acts, phone)

    print("=" * 66)
    print(f"Battery: {bat.capacity_mah:.0f} mAh, {bat.nominal_v:.2f} V, "
          f"ideal energy {bat.ideal_energy_wh():.2f} Wh "
          f"({bat.ideal_energy_wh() * 3600:.0f} J)")
    print(f"Temperature {bat.temp_c:.1f} C, SoH {bat.soh:.2f}, "
          f"R_int {bat.resistance() * 1000:.1f} mOhm, converter eff {phone.converter_eff:.2f}")
    print("-" * 66)
    print(f"{'Activity':<18}{'Hours':>7}{'Power (W)':>12}{'Energy (Wh)':>14}")
    for k, h in day["hours"].items():
        print(f"{acts[k].name:<18}{h:>7.2f}{day['power_w'][k]:>12.3f}"
              f"{day['energy_wh'][k]:>14.3f}")
    print("-" * 66)
    print(f"Daily load energy : {day['total_energy_wh']:.2f} Wh")
    print(f"Average load power: {day['avg_power_w']:.3f} W")

    t_ideal = ideal_life_h(bat, day["avg_power_w"])
    res = simulate_discharge(make_power_fn(DEFAULT_SCHEDULE, acts, phone), bat, phone.converter_eff)
    print("-" * 66)
    print(f"Method A  ideal (E/P)          : {t_ideal:6.2f} h  ({t_ideal / 24:.2f} days)")
    print(f"Method B  real  (numerical)    : {res['life_h']:6.2f} h  ({res['life_h'] / 24:.2f} days)")
    print(f"Real / ideal                   : {100 * res['life_h'] / t_ideal:6.1f} %")
    print(f"Peak battery current           : {res['i_a'].max():.2f} A")
    print("=" * 66)


if __name__ == "__main__":
    main()
