# Applied Physics Simulation Portal

An interactive web-based **Applied Physics Simulation Platform** built with **Streamlit**, wrapping the Smartphone Battery Life and Power Consumption Estimator (`battery_estimator.py`) and its validation/parameter-sweep suite (`run_report.py`).

## Project Overview

This project models smartphone battery discharge and power consumption using fundamental principles of electricity and circuits (Applied Physics GER112, Topic 7: Current & Resistance):

- **Charge & Energy**: $Q = I t$, $E = Q V$
- **Electrical Power & Joule Heating**: $P = V I = I^2 R$
- **Real Battery Terminal Voltage**: $V_t = V_{\text{oc}}(\text{SoC}) - I R_{\text{int}}$
- **CPU Dynamic Switching Power**: $P_{\text{dyn}} = P_{\text{leak}} + u \, C_{\text{eff}} V_{\text{core}}^2 f$

All original physics formulas, numerical Euler discharge integration, and Matplotlib visualizations are preserved intact.

## Features

- **Home**: Overview of the project, core physics equations, and direct source-code downloads.
- **Battery Estimator**: Interactive parameter controls (capacity, nominal voltage, internal resistance, ambient temperature, state of health, converter efficiency) with live metric updates, activity breakdown table, and Matplotlib visualizations.
- **Simulation Report**: One-click execution of `run_report.py`, displaying hand-calculation validation tests (T1–T6), 6 publication-ready Matplotlib figures, parameter studies (network technology, DVFS, real-world scenarios), step-size convergence, and downloadable `results.json` and PNG figures.

## Project Structure

```text
Applied_Physics_Project/
├── app.py                  # Streamlit web application
├── battery_estimator.py    # Original battery & phone power model
├── run_report.py           # Original validation tests & parameter sweeps
├── requirements.txt        # Python dependencies
├── README.md               # Project documentation
└── assets/                 # Optional images and resources
```

## Technologies Used

- **Python 3**
- **Streamlit** — Interactive web interface
- **NumPy** — Numerical computation & interpolation
- **Matplotlib** — Publication-quality scientific plotting

## Installation & Running Locally

1. Clone the repository:
   ```bash
   git clone https://github.com/<your-username>/<your-repo-name>.git
   cd <your-repo-name>
   ```

2. Install dependencies:
   ```bash
   pip install -r requirements.txt
   ```

3. Run the Streamlit app:
   ```bash
   streamlit run app.py
   ```

## Deploying on Streamlit Community Cloud

1. Push this project to a public (or private) GitHub repository.
2. Go to [share.streamlit.io](https://share.streamlit.io/) and sign in with GitHub.
3. Click **New app**, select your repository, branch (`main`), and set **Main file path** to `app.py`.
4. Click **Deploy**.
