"""Test sans réseau ni fastf1 : circuit elliptique + course synthétique."""
import sys
from pathlib import Path

import numpy as np
import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from f1.strategy import compare_scenarios, estimate_pit_loss, fit_tyre_models  # noqa: E402
from f1.track import (build_reference, cumulative_progress, progress_along,  # noqa: E402
                      to_circle)


def test_track():
    th = np.linspace(0, 2 * np.pi, 400, endpoint=False)
    ref_xy, ref_s = build_reference(3000 * np.cos(th), 1500 * np.sin(th))
    # une voiture fait 3 tours à vitesse constante, avec bruit GPS
    n = 3000
    true_p = (np.arange(n) / n * 3) % 1.0
    ang = 2 * np.pi * true_p
    rng = np.random.default_rng(0)
    x0, y0 = 3000 * np.cos(ang), 1500 * np.sin(ang)
    p_ref = progress_along(ref_xy, ref_s, x0, y0)  # vérité terrain en abscisse curviligne
    p = progress_along(ref_xy, ref_s, x0 + rng.normal(0, 5, n), y0 + rng.normal(0, 5, n))
    err = np.abs(((p - p_ref) + 0.5) % 1 - 0.5)
    assert err.max() < 0.01, err.max()
    cum = cumulative_progress(p)
    assert abs(cum[-1] - cum[0] - 3.0) < 0.05, cum[-1]
    x, y = to_circle(np.array([0.0, 0.25]))
    assert np.allclose([x[0], y[0]], [0, 1]) and np.allclose([x[1], y[1]], [1, 0], atol=1e-9)


def synthetic_laps():
    rows = []
    rng = np.random.default_rng(1)
    for drv, stop_lap in [("AAA", 20), ("BBB", 24), ("CCC", 28)]:
        comp, age, t_end = "MEDIUM", 0, 0.0
        for lap in range(1, 51):
            age += 1
            base = {"MEDIUM": 90.0, "HARD": 90.6}[comp]
            lt = base + 0.07 * age - 0.035 * lap + rng.normal(0, 0.15)
            pit_in = pit_out = pd.NaT
            if lap == stop_lap:
                lt += 10.5
                pit_in = pd.Timedelta(seconds=t_end + lt - 5)
            if lap == stop_lap + 1:
                lt += 10.5
                pit_out = pd.Timedelta(seconds=t_end + 5)
                comp, age = "HARD", 1
            t_end += lt
            rows.append(dict(Driver=drv, LapNumber=lap, LapTime=pd.Timedelta(seconds=lt),
                             Compound=comp if lap != stop_lap else "MEDIUM", TyreLife=age,
                             TrackStatus="1", PitInTime=pit_in, PitOutTime=pit_out))
    return pd.DataFrame(rows)


def test_strategy():
    laps = synthetic_laps()
    models = fit_tyre_models(laps)
    assert abs(models["MEDIUM"].deg - 0.07) < 0.02, models
    loss = estimate_pit_loss(laps)
    assert 19 < loss < 23, loss  # 2 x 10.5 = 21 s
    df = compare_scenarios(models, 15, 50, "MEDIUM", 15, loss)
    green = df[df.scenario == "Vert (optimal)"]
    vsc = df[df.scenario == "VSC maintenant"]
    sc = df[df.scenario == "SC maintenant"]
    # sous neutralisation on doit gagner du temps, et plus sous SC que sous VSC
    assert vsc.gain_s.max() > 0  # au moins une gomme gagne sous VSC
    assert (sc.gain_s.values > vsc.gain_s.values).all()  # SC toujours plus favorable que VSC
    print(df.round(1).to_string(index=False))
    print(f"perte vert estimée : {loss:.1f}s ; modèles : {models}")


if __name__ == "__main__":
    test_track()
    test_strategy()
    print("OK")
