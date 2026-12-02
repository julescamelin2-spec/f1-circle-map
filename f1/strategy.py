"""Modèle simple de stratégie : usure des pneus, perte au stand, scénarios VSC / SC.

Pas de dépendance à fastf1 : travaille sur le DataFrame `laps` de FastF1
(colonnes utilisées : Driver, LapNumber, LapTime, Compound, TyreLife,
TrackStatus, PitInTime, PitOutTime). LapTime doit être en timedelta.
"""
from __future__ import annotations

from dataclasses import dataclass

import numpy as np
import pandas as pd

# Part de la perte au stand "verte" qu'il reste à payer sous neutralisation.
# Valeurs indicatives (le peloton ralentit, donc on perd moins de temps relatif).
NEUTRAL_FACTOR = {"VSC": 0.55, "SC": 0.40}
FUEL_EFFECT_S_PER_LAP = 0.035   # gain de temps/tour dû à l'allègement de la voiture
DEFAULT_DEG = 0.08              # s/tour si pas assez de données pour un pneu
DEFAULT_PIT_LOSS = 21.0         # s, repli si aucun arrêt exploitable


# ➜ Modèle d'un pneu : temps de base et dégradation en secondes par tour.
@dataclass
class TyreModel:
    base: float   # temps au tour d'un pneu neuf, voiture "pleine", en secondes
    deg: float    # dégradation en s par tour de vie du pneu


# ➜ Convertit des durées en secondes.
def _secs(td: pd.Series) -> pd.Series:
    return td.dt.total_seconds()


# ➜ Garde les tours « propres » (drapeau vert, sans arrêt, hors tour 1).
def clean_laps(laps: pd.DataFrame) -> pd.DataFrame:
    """Tours "propres" : drapeau vert, hors tour de rentrée/sortie, hors 1er tour."""
    m = (
        laps["LapTime"].notna()
        & (laps["LapNumber"] > 1)
        & laps["PitInTime"].isna()
        & laps["PitOutTime"].isna()
        & (laps["TrackStatus"].astype(str) == "1")
    )
    df = laps[m].copy()
    df["lap_s"] = _secs(df["LapTime"])
    return df


# ➜ Ajuste, par gomme, le temps de base et la dégradation (régression linéaire).
def fit_tyre_models(laps: pd.DataFrame, fuel: float = FUEL_EFFECT_S_PER_LAP) -> dict[str, TyreModel]:
    """Régression linéaire par gomme : lap_s + fuel*LapNumber = base + deg*TyreLife."""
    df = clean_laps(laps)
    df = df[np.isfinite(pd.to_numeric(df["TyreLife"], errors="coerce")) & df["Compound"].notna()]
    models: dict[str, TyreModel] = {}
    global_med = df["lap_s"].median() if len(df) else 90.0
    for comp, g in df.groupby("Compound"):
        g = g[g["lap_s"] < g["lap_s"].median() * 1.07]  # retirer les tours lents anormaux
        if len(g) >= 12 and g["TyreLife"].nunique() >= 6:
            y = g["lap_s"] + fuel * g["LapNumber"]
            try:
                deg, base = np.polyfit(g["TyreLife"].astype(float), y, 1)
                if not (np.isfinite(deg) and np.isfinite(base)):
                    raise ValueError
                models[str(comp)] = TyreModel(base=float(base), deg=float(deg) if deg >= 0.01 else DEFAULT_DEG)
            except (np.linalg.LinAlgError, ValueError):
                models[str(comp)] = TyreModel(base=float(y.median()), deg=DEFAULT_DEG)
        elif len(g):
            models[str(comp)] = TyreModel(
                base=float((g["lap_s"] + fuel * g["LapNumber"]).median()), deg=DEFAULT_DEG)
    if not models:
        models["MEDIUM"] = TyreModel(base=global_med, deg=DEFAULT_DEG)
    return models


# ➜ Estime le temps perdu lors d'un arrêt sous drapeau vert.
def estimate_pit_loss(laps: pd.DataFrame) -> float:
    """Perte moyenne d'un arrêt sous drapeau vert (secondes).

    perte = tour de rentrée + tour de sortie - 2 x tour de référence du pilote.
    On ne garde que les arrêts où les deux tours sont sous drapeau vert.
    """
    clean = clean_laps(laps)
    ref = clean.groupby("Driver")["lap_s"].median()
    losses = []
    for drv, g in laps.sort_values("LapNumber").groupby("Driver"):
        g = g.reset_index(drop=True)
        for i in range(len(g) - 1):
            a, b = g.loc[i], g.loc[i + 1]
            if pd.isna(a["PitInTime"]) or pd.isna(b["PitOutTime"]):
                continue
            if pd.isna(a["LapTime"]) or pd.isna(b["LapTime"]) or drv not in ref.index:
                continue
            if str(a["TrackStatus"]) != "1" or str(b["TrackStatus"]) != "1":
                continue
            loss = a["LapTime"].total_seconds() + b["LapTime"].total_seconds() - 2 * ref[drv]
            if 8 < loss < 40:  # filtrer arrêts anormaux (drive-through, longs arrêts, etc.)
                losses.append(loss)
    return float(np.median(losses)) if len(losses) >= 3 else DEFAULT_PIT_LOSS


# ➜ Simule le temps de fin de course pour un plan d'arrêt donné.
def simulate(models: dict[str, TyreModel], from_lap: int, total_laps: int,
             compound: str, age: int, plan: dict[int, tuple[str, float]],
             fuel: float = FUEL_EFFECT_S_PER_LAP) -> float:
    """Temps cumulé (s) du tour `from_lap` à l'arrivée.

    plan : {tour_d_arrêt: (nouvelle_gomme, perte_en_secondes)}
    Le tour d'arrêt inclut la perte puis le pilote repart avec un pneu neuf.
    """
    t = 0.0
    comp = compound
    for lap in range(from_lap, total_laps + 1):
        m = models.get(comp) or next(iter(models.values()))
        t += m.base + m.deg * age - fuel * lap
        age += 1
        if lap in plan:
            comp, loss = plan[lap]
            t += loss
            age = 1
    return t


# ➜ Compare un arrêt maintenant sous vert / VSC / SC et la place qu'on retrouve.
def compare_scenarios(models: dict[str, TyreModel], from_lap: int, total_laps: int,
                      compound: str, age: int, pit_loss: float,
                      neutral_factor: dict[str, float] | None = None) -> pd.DataFrame:
    """Compare : arrêt vert optimal vs arrêt immédiat sous VSC / SC.

    `gain_s` > 0 : le scénario est plus rapide que le meilleur arrêt sous drapeau vert.
    Simplifications : un seul arrêt restant, pas de trafic, pas de règle des 2 gommes.
    """
    nf = neutral_factor or NEUTRAL_FACTOR
    rows = []
    for new_c in models:
        # meilleur arrêt vert (on balaye les tours restants)
        best_lap, best_t = None, np.inf
        for lap in range(from_lap, total_laps):
            t = simulate(models, from_lap, total_laps, compound, age, {lap: (new_c, pit_loss)})
            if t < best_t:
                best_lap, best_t = lap, t
        rows.append({"scenario": "Vert (optimal)", "gomme": new_c, "tour_arret": best_lap,
                     "temps_restant_s": best_t, "gain_s": 0.0})
    base_by_comp = {r["gomme"]: r["temps_restant_s"] for r in rows}
    for name, f in nf.items():
        for new_c in models:
            t = simulate(models, from_lap, total_laps, compound, age,
                         {from_lap: (new_c, pit_loss * f)})
            rows.append({"scenario": f"{name} maintenant", "gomme": new_c, "tour_arret": from_lap,
                         "temps_restant_s": t, "gain_s": base_by_comp[new_c] - t})
    return pd.DataFrame(rows)


# ➜ Liste les vrais arrêts de chaque pilote (tour, temps voie des stands, perte).
def pit_stops_by_driver(laps: pd.DataFrame) -> dict[str, list[dict]]:
    """Arrêts réels par pilote : tour, temps en voie des stands, perte estimée (vert seulement).

    lane  : PitOutTime - PitInTime (mesure directe, toujours disponible)
    loss  : tour de rentrée + tour de sortie - 2 x tour de référence (None si non fiable,
            p. ex. sous neutralisation)
    """
    clean = clean_laps(laps)
    ref = clean.groupby("Driver")["lap_s"].median()
    out: dict[str, list[dict]] = {}
    for drv, g in laps.sort_values("LapNumber").groupby("Driver"):
        g = g.reset_index(drop=True)
        stops = []
        for i in range(len(g) - 1):
            a, b = g.loc[i], g.loc[i + 1]
            if pd.isna(a["PitInTime"]) or pd.isna(b["PitOutTime"]):
                continue
            lane = (b["PitOutTime"] - a["PitInTime"]).total_seconds()
            if not 5 < lane < 180:
                continue
            ts = str(a["TrackStatus"])
            status = "SC" if ("4" in ts or "5" in ts) else ("VSC" if ("6" in ts or "7" in ts) else "GREEN")
            loss = None
            if (status == "GREEN" and str(b["TrackStatus"]) == "1" and pd.notna(a["LapTime"])
                    and pd.notna(b["LapTime"]) and drv in ref.index):
                v = a["LapTime"].total_seconds() + b["LapTime"].total_seconds() - 2 * ref[drv]
                if 8 < v < 45:
                    loss = round(float(v), 1)
            stops.append(dict(lap=int(a["LapNumber"]), lane=round(float(lane), 1), loss=loss, status=status))
        out[str(drv)] = stops
    return out
