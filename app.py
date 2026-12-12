#!/usr/bin/env python3
"""
Applied Physics Simulation Portal
Interactive Streamlit web application for:
  - battery_estimator.py (Smartphone Battery Life & Power Consumption Estimator)
  - run_report.py (Validation Tests, Parameter Sweeps & Figures)
"""
import json
import os
import subprocess
import sys

import matplotlib.pyplot as plt
import numpy as np
import streamlit as st

import battery_estimator as be

# ----------------------------------------------------------------------
# Page configuration & academic styling
# ----------------------------------------------------------------------
st.set_page_config(
    page_title="Applied Physics Simulation Portal",
    page_icon="⚡",
    layout="wide",
    initial_sidebar_state="expanded",
)

plt.rcParams.update({
    "font.family": "serif",
    "font.size": 10,
    "axes.grid": True,
    "grid.alpha": 0.3,
    "figure.dpi": 100,
})

st.markdown(
    """
    <style>
    .main-header {
        font-size: 2.2rem;
        font-weight: 700;
        color: #1B365D;
        margin-bottom: 0.2rem;
    }
    .sub-header {
        font-size: 1.05rem;
        color: #4A5568;
        margin-bottom: 1.5rem;
    }
    .stMetric {
        background-color: #F8FAFC;
        padding: 0.75rem;
        border-radius: 0.5rem;
        border: 1px solid #E2E8F0;
    }
    </style>
    """,
    unsafe_allow_html=True,
)


def file_download_button(label: str, filepath: str, mime: str, key: str):
    """Render a Streamlit download button if the file exists."""
    if os.path.exists(filepath):
        with open(filepath, "rb") as f:
            st.download_button(
                label=label,
                data=f.read(),
                file_name=os.path.basename(filepath),
                mime=mime,
                key=key,
            )


# ----------------------------------------------------------------------
# Sidebar navigation & source downloads
# ----------------------------------------------------------------------
with st.sidebar:
    st.title("⚡ Navigation")
    page = st.radio(
        "Select Section",
        ["Home", "Battery Estimator", "Simulation Report"],
        index=0,
    )

    st.divider()
    st.subheader("📥 Source Code")
    file_download_button(
        "Download battery_estimator.py",
        "battery_estimator.py",
        "text/x-python",
        key="dl_bat_sidebar",
    )
    file_download_button(
        "Download run_report.py",
        "run_report.py",
        "text/x-python",
        key="dl_rep_sidebar",
    )


# ----------------------------------------------------------------------
# 1. Home Page
# ----------------------------------------------------------------------
if page == "Home":
    st.markdown(
        '<div class="main-header">Applied Physics Simulation Portal</div>',
        unsafe_allow_html=True,
    )
    st.markdown(
        '<div class="sub-header">'
        "Smartphone Battery Life and Power Consumption Estimator &mdash; "
        "Applied Physics (GER112), Topic 7: Current &amp; Resistance"
        "</div>",
        unsafe_allow_html=True,
    )

    st.write(
        "This interactive portal wraps the original Applied Physics Python "
        "simulation suite (`battery_estimator.py` and `run_report.py`) in a "
        "web-based interface while preserving every underlying physical "
        "equation, numerical solver, and Matplotlib visualization."
    )

    col1, col2 = st.columns(2)
    with col1:
        st.subheader("🔋 Battery Estimator")
        st.write(
            "Interactively configure battery capacity, nominal voltage, "
            "internal resistance, ambient temperature, state of health (SoH), "
            "and power-converter efficiency. Compare **Method A (ideal E/P)** "
            "against **Method B (numerical Euler discharge)** and inspect "
            "component power and discharge curves."
        )
    with col2:
        st.subheader("📊 Simulation Report")
        st.write(
            "Execute `run_report.py` to run the full suite of hand-calculation "
            "validation tests (T1–T6), parameter sweeps (brightness, "
            "temperature, SoH, constant load, network technology, DVFS, "
            "real-world scenarios), and step-size convergence checks."
        )

    st.divider()
    st.subheader("Core Physics Equations")
    st.latex(r"Q = I \, t \qquad E = Q \, V \qquad P = V I = I^2 R")
    st.latex(r"V_t = V_{\mathrm{oc}}(\mathrm{SoC}) - I \, R_{\mathrm{int}} \qquad P_{\mathrm{dyn}} = P_{\mathrm{leak}} + u \, C_{\mathrm{eff}} V_{\mathrm{core}}^2 f")


# ----------------------------------------------------------------------
# 2. Battery Estimator Page
# ----------------------------------------------------------------------
elif page == "Battery Estimator":
    st.markdown(
        '<div class="main-header">🔋 Battery Estimator</div>',
        unsafe_allow_html=True,
    )
    st.write(
        "Adjust the battery and power-converter parameters below to recompute "
        "daily energy consumption and simulate real-battery discharge using "
        "`battery_estimator.py`."
    )

    with st.expander("⚙️ Simulation Parameters", expanded=True):
        c1, c2, c3 = st.columns(3)
        with c1:
            capacity_mah = st.number_input(
                "Battery capacity (mAh)", min_value=500.0, max_value=20000.0,
                value=5000.0, step=100.0,
            )
            nominal_v = st.number_input(
                "Nominal voltage (V)", min_value=2.5, max_value=5.0,
                value=3.85, step=0.05,
            )
        with c2:
            r_int_25c = st.number_input(
                "Internal resistance at 25 °C (Ω)", min_value=0.0, max_value=1.0,
                value=0.080, step=0.005, format="%.3f",
            )
            temp_c = st.slider(
                "Ambient temperature (°C)", min_value=-20.0, max_value=50.0,
                value=25.0, step=1.0,
            )
        with c3:
            soh = st.slider(
                "State of health (SoH)", min_value=0.50, max_value=1.00,
                value=1.00, step=0.01,
            )
            converter_eff = st.slider(
                "Converter efficiency (η)", min_value=0.70, max_value=1.00,
                value=0.90, step=0.01,
            )

    # Run original battery_estimator.py logic
    bat = be.Battery(
        capacity_mah=capacity_mah,
        nominal_v=nominal_v,
        r_internal_25c=r_int_25c,
        soh=soh,
        temp_c=temp_c,
    )
    phone = be.Phone(converter_eff=converter_eff)
    acts = be.default_activities()
    day = be.daily_summary(be.DEFAULT_SCHEDULE, acts, phone)

    t_ideal = be.ideal_life_h(bat, day["avg_power_w"])
    res = be.simulate_discharge(
        be.make_power_fn(be.DEFAULT_SCHEDULE, acts, phone),
        bat,
        phone.converter_eff,
    )

    # Key metrics
    m1, m2, m3, m4, m5 = st.columns(5)
    m1.metric("Ideal Energy", f"{bat.ideal_energy_wh():.2f} Wh")
    m2.metric("Effective R_int", f"{bat.resistance() * 1000:.1f} mΩ")
    m3.metric("Method A (Ideal E/P)", f"{t_ideal:.2f} h")
    m4.metric("Method B (Real)", f"{res['life_h']:.2f} h")
    m5.metric("Real / Ideal", f"{100 * res['life_h'] / t_ideal:.1f} %")

    st.caption(
        f"Daily load energy: **{day['total_energy_wh']:.2f} Wh** | "
        f"Average load power: **{day['avg_power_w']:.3f} W** | "
        f"Peak battery current: **{res['i_a'].max():.2f} A**"
    )

    # Activity breakdown table
    st.subheader("Daily Activity Breakdown")
    table_rows = []
    for k, h in day["hours"].items():
        table_rows.append({
            "Activity": acts[k].name,
            "Hours": round(h, 2),
            "Power (W)": round(day["power_w"][k], 3),
            "Energy (Wh)": round(day["energy_wh"][k], 3),
        })
    st.dataframe(table_rows, use_container_width=True, hide_index=True)

    # Matplotlib visualizations
    st.subheader("Visualizations")
    keys = list(day["hours"].keys())
    names = [acts[k].name for k in keys]
    comps = {k: be.component_powers(acts[k], phone) for k in acts}
    cnames = ["Display", "CPU", "Network", "GPS", "Camera", "Audio", "Base"]
    colors = ["#4c72b0", "#dd8452", "#55a868", "#c44e52", "#8172b3", "#937860", "#8c8c8c"]

    col_g1, col_g2 = st.columns(2)

    with col_g1:
        fig1, ax1 = plt.subplots(figsize=(6.3, 3.6))
        bottom = np.zeros(len(keys))
        for c, col in zip(cnames, colors):
            vals = np.array([comps[k][c] for k in keys])
            ax1.bar(names, vals, bottom=bottom, label=c, color=col)
            bottom += vals
        ax1.set_ylabel("Load power (W)")
        ax1.set_title("Power consumption by component for each activity")
        ax1.legend(ncol=4, fontsize=8, loc="upper right")
        plt.setp(ax1.get_xticklabels(), rotation=25, ha="right")
        ax1.set_ylim(0, bottom.max() * 1.3)
        fig1.tight_layout()
        st.pyplot(fig1)
        plt.close(fig1)

    with col_g2:
        fig3, ax3 = plt.subplots(figsize=(6.3, 3.6))
        en = [day["energy_wh"][k] for k in keys]
        hrs = [day["hours"][k] for k in keys]
        bars = ax3.barh(names, en, color="#4c72b0")
        for b, e, h in zip(bars, en, hrs):
            ax3.text(
                b.get_width() + 0.05,
                b.get_y() + b.get_height() / 2,
                f"{e:.2f} Wh ({h:.2f} h)",
                va="center",
                fontsize=8,
            )
        ax3.set_xlabel("Energy used per day (Wh)")
        ax3.set_title("Daily energy by activity")
        ax3.set_xlim(0, max(en) * 1.4)
        ax3.invert_yaxis()
        fig3.tight_layout()
        st.pyplot(fig3)
        plt.close(fig3)

    th = res["t_s"] / 3600.0
    ideal_soc = 1 - th * day["avg_power_w"] / bat.ideal_energy_wh()
    fig2, (a1_, a2_) = plt.subplots(2, 1, figsize=(8.0, 4.6), sharex=True)
    a1_.plot(th, res["soc"] * 100, label="Real battery (numerical)", color="#c44e52")
    a1_.plot(
        th[ideal_soc >= 0],
        ideal_soc[ideal_soc >= 0] * 100,
        "--",
        label="Ideal (E = QV, no losses)",
        color="#4c72b0",
    )
    a1_.set_ylabel("State of charge (%)")
    a1_.set_title(f"Discharge of the {bat.capacity_mah:.0f} mAh battery over the daily usage profile")
    a1_.legend(fontsize=8)
    a2_.plot(th, res["v_t"], color="#55a868")
    a2_.set_xlabel("Time (h)")
    a2_.set_ylabel("Terminal voltage (V)")
    fig2.tight_layout()
    st.pyplot(fig2)
    plt.close(fig2)


# ----------------------------------------------------------------------
# 3. Simulation Report Page
# ----------------------------------------------------------------------
elif page == "Simulation Report":
    st.markdown(
        '<div class="main-header">📊 Simulation Report</div>',
        unsafe_allow_html=True,
    )
    st.write(
        "Run `run_report.py` to execute validation tests (T1–T6), "
        "parameter sweeps, and generate all 6 publication-ready figures "
        "and `results.json`."
    )

    if st.button("▶ Run Simulation Report (run_report.py)", type="primary"):
        with st.spinner("Running run_report.py..."):
            proc = subprocess.run(
                [sys.executable, "run_report.py"],
                capture_output=True,
                text=True,
            )
        if proc.returncode == 0:
            st.success("`run_report.py` completed successfully!")
            with st.expander("Console Output", expanded=False):
                st.code(proc.stdout, language="text")
        else:
            st.error(f"`run_report.py` failed with exit code {proc.returncode}")
            st.code(proc.stderr, language="text")

    if os.path.exists("results.json"):
        with open("results.json", "r") as f:
            R = json.load(f)

        st.divider()
        col_dl1, col_dl2 = st.columns([1, 3])
        with col_dl1:
            file_download_button(
                "📥 Download results.json",
                "results.json",
                "application/json",
                key="dl_results_json",
            )

        # Validation Tests
        st.subheader("1. Validation Tests (Hand Calculations vs Code)")
        st.dataframe(R["tests"], use_container_width=True, hide_index=True)

        # Baseline Summary
        st.subheader("2. Baseline Summary")
        b1, b2, b3, b4 = st.columns(4)
        b1.metric("Ideal Life", f"{R['life_ideal_h']:.2f} h")
        b2.metric("Real Life", f"{R['life_real_h']:.2f} h")
        b3.metric("Internal Loss", f"{R['loss_wh']:.3f} Wh")
        b4.metric("Peak Current", f"{R['peak_current_a']:.2f} A")

        # Figures
        st.subheader("3. Generated Figures")
        fig_files = [
            ("figs/fig1_power_components.png", "Fig 1: Power consumption by component"),
            ("figs/fig2_soc_voltage.png", "Fig 2: SoC and terminal voltage over time"),
            ("figs/fig3_energy_share.png", "Fig 3: Daily energy by activity"),
            ("figs/fig4_brightness.png", "Fig 4: Battery life versus brightness"),
            ("figs/fig5_temp_soh.png", "Fig 5: Effect of temperature and ageing"),
            ("figs/fig6_ideal_real.png", "Fig 6: Ideal versus real battery life"),
        ]
        for idx in range(0, len(fig_files), 2):
            c_left, c_right = st.columns(2)
            for col, (fpath, caption) in zip((c_left, c_right), fig_files[idx:idx + 2]):
                with col:
                    if os.path.exists(fpath):
                        st.image(fpath, caption=caption, use_container_width=True)
                        file_download_button(
                            f"Download {os.path.basename(fpath)}",
                            fpath,
                            "image/png",
                            key=f"dl_{os.path.basename(fpath)}",
                        )

        # Parameter Study Tables
        st.subheader("4. Parameter Studies & Convergence")
        t1, t2 = st.columns(2)
        with t1:
            st.markdown("**Network Technology (Video Streaming)**")
            net_rows = [
                {"Network": k.upper(), "Power (W)": round(v["power"], 3), "Real Life (h)": round(v["life"], 2)}
                for k, v in R["network"].items()
            ]
            st.dataframe(net_rows, use_container_width=True, hide_index=True)

            st.markdown("**Real-World Daily Scenarios**")
            scen_rows = [
                {
                    "Scenario": k,
                    "Life (h)": round(v["life"], 2),
                    "R_int (mΩ)": round(v["r_mohm"], 1),
                    "Cap Factor": round(v["cap_factor"], 3),
                }
                for k, v in R["scenarios"].items()
            ]
            st.dataframe(scen_rows, use_container_width=True, hide_index=True)

        with t2:
            st.markdown("**DVFS (Gaming Clock & Voltage Scaling)**")
            dvfs_rows = [
                {
                    "Setting": k,
                    "CPU (W)": round(v["cpu_w"], 3),
                    "Total (W)": round(v["total_w"], 3),
                    "Real Life (h)": round(v["life"], 2),
                }
                for k, v in R["dvfs"].items()
            ]
            st.dataframe(dvfs_rows, use_container_width=True, hide_index=True)

            st.markdown("**Step-Size Convergence (dt in seconds)**")
            conv_rows = [
                {"dt (s)": k, "Real Life (h)": round(v, 4)}
                for k, v in R["convergence"].items()
            ]
            st.dataframe(conv_rows, use_container_width=True, hide_index=True)
    else:
        st.info("Click **Run Simulation Report** above to generate `results.json` and figures.")
