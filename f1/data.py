"""Chargement d'une course avec FastF1 et préparation des données d'animation."""
from __future__ import annotations

import os
from dataclasses import dataclass, field
from pathlib import Path

import numpy as np
import pandas as pd

from .track import build_reference, progress_along, race_cum


# ➜ Erreur claire levée quand une course n'a pas de données exploitables.
class RaceDataUnavailable(Exception):
    """Données de course absentes ou incomplètes (message lisible pour l'utilisateur)."""


# ➜ Conteneur de toutes les données d'une course (positions, tours, statuts, météo…).
@dataclass
class RaceData:
    title: str
    t: np.ndarray                      # grille de temps (s, temps de session)
    drivers: list[str]                 # abréviations
    colors: dict[str, str]
    xy: dict[str, np.ndarray]          # [n,2] position réelle par pilote
    progress: dict[str, np.ndarray]    # [n] progression 0..1 sur le tour
    cum: dict[str, np.ndarray]         # [n] distance de course (tours) pour le classement
    ref_xy: np.ndarray                 # polyligne du circuit
    laps: pd.DataFrame                 # laps FastF1 (brut)
    total_laps: int
    status: list[tuple[float, float, str]]          # (début, fin, 'VSC'|'SC'|'RED'|'YELLOW')
    pit_windows: dict[str, list[tuple[float, float]]] = field(default_factory=dict)
    lap_end: dict[str, np.ndarray] = field(default_factory=dict)  # fin de chaque tour (s)
    out_t: dict[str, float | None] = field(default_factory=dict)  # instant d'abandon (None = classé)
    full: dict[str, str] = field(default_factory=dict)            # nom complet
    team: dict[str, str] = field(default_factory=dict)            # écurie
    grid: dict[str, int] = field(default_factory=dict)            # place sur la grille (0 = départ stand)
    sectors: tuple[float, float] = (1 / 3, 2 / 3)                 # fins des secteurs 1 et 2 (progression 0..1)
    total_known: bool = True                                      # False en direct si le nombre de tours est inconnu
    quali: dict | None = None                                     # qualifs : segments Q1/Q2/Q3, éliminations
    pit_lane: dict | None = None                                  # tracé de la voie des stands + progression d'entrée/sortie
    clock: list | None = None                                     # horloge de séance (Q1/Q2/Q3 ou essais libres)
    timed: bool = False                                           # essais / qualifs : classement au meilleur tour
    rotation: float | None = None                                 # angle du circuit (°) pour orienter le vent / le nord
    weather: dict | None = None                                   # météo mesurée (séries temporelles)


_STATUS_MAP = {"2": "YELLOW", "4": "SC", "5": "RED", "6": "VSC", "7": "VSC"}
_FALLBACK_COLORS = ["#e8590c", "#1c7ed6", "#2f9e44", "#ae3ec9", "#f08c00", "#0c8599", "#c2255c", "#5c7cfa"]


# ➜ Active le cache disque de FastF1 (hors OneDrive) pour ne pas retélécharger.
def _enable_cache(env: str = "F1_CACHE", default: str = ".f1_cache", force_renew: bool = False):
    import fastf1
    # Cache HORS OneDrive (OneDrive synchronise des milliers de fichiers et peut les verrouiller).
    cache = Path(os.environ.get(env, Path.home() / default))
    cache.mkdir(parents=True, exist_ok=True)
    if force_renew:
        fastf1.Cache.enable_cache(str(cache), force_renew=True)
    else:
        fastf1.Cache.enable_cache(str(cache))
    return fastf1


# ➜ Liste les Grands Prix d'une saison : manche, nom, date, à venir ou non, pays.
SESSION_FR = {"Practice 1": "Essais 1", "Practice 2": "Essais 2", "Practice 3": "Essais 3", "Qualifying": "Qualifs",
              "Sprint Qualifying": "Q. Sprint", "Sprint Shootout": "Q. Sprint", "Sprint": "Sprint", "Race": "Course"}


# ➜ Nom du circuit d'après la ville (champ « Location » de FastF1) ; à défaut, on affiche la ville.
CIRCUITS = {
    "Sakhir": "Bahrain International Circuit", "Jeddah": "Jeddah Corniche Circuit", "Melbourne": "Albert Park Circuit",
    "Suzuka": "Suzuka International Racing Course", "Shanghai": "Shanghai International Circuit",
    "Miami": "Miami International Autodrome", "Miami Gardens": "Miami International Autodrome",
    "Imola": "Autodromo Enzo e Dino Ferrari (Imola)", "Monaco": "Circuit de Monaco", "Monte Carlo": "Circuit de Monaco",
    "Montréal": "Circuit Gilles-Villeneuve", "Montreal": "Circuit Gilles-Villeneuve",
    "Barcelona": "Circuit de Barcelona-Catalunya", "Spielberg": "Red Bull Ring", "Silverstone": "Silverstone Circuit",
    "Budapest": "Hungaroring", "Spa-Francorchamps": "Circuit de Spa-Francorchamps", "Zandvoort": "Circuit Zandvoort",
    "Monza": "Autodromo Nazionale Monza", "Baku": "Baku City Circuit", "Marina Bay": "Marina Bay Street Circuit",
    "Singapore": "Marina Bay Street Circuit", "Austin": "Circuit of the Americas", "Mexico City": "Autódromo Hermanos Rodríguez",
    "São Paulo": "Autódromo José Carlos Pace (Interlagos)", "Sao Paulo": "Autódromo José Carlos Pace (Interlagos)",
    "Las Vegas": "Las Vegas Strip Circuit", "Lusail": "Lusail International Circuit", "Yas Island": "Yas Marina Circuit",
    "Abu Dhabi": "Yas Marina Circuit", "Yas Marina": "Yas Marina Circuit", "Madrid": "Madring (Madrid)",
    "Le Castellet": "Circuit Paul Ricard", "Mugello": "Autodromo del Mugello", "Portimão": "Autódromo do Algarve",
    "Nürburgring": "Nürburgring", "Istanbul": "Istanbul Park", "Sochi": "Sochi Autodrom", "Hockenheim": "Hockenheimring",
}


def circuit_name(location: str, event: str = "") -> str:
    """Nom du circuit pour une ville donnée (ou la ville elle-même si inconnue)."""
    return CIRCUITS.get(location) or location or event


def list_events(year: int) -> list[tuple]:
    """Toutes les manches d'une saison : [(n° de manche, nom du GP, date, à_venir, pays)].

    On liste TOUT le calendrier (au lieu de filtrer sur la date du jour, ce qui faisait
    disparaître la course du jour selon le fuseau horaire). `à_venir` vaut True si la date
    est dépassée de plus d'un jour.
    """
    fastf1 = _enable_cache()
    sch = fastf1.get_event_schedule(year, include_testing=False)
    limit = pd.Timestamp.now().normalize() + pd.Timedelta(days=1)   # marge fuseau horaire
    out = []
    for _, r in sch.iterrows():
        d = pd.to_datetime(r.get("EventDate"), errors="coerce")
        if pd.isna(d):
            d = pd.to_datetime(r.get("Session5Date"), errors="coerce")
        if pd.notna(d) and getattr(d, "tzinfo", None) is not None:
            d = d.tz_localize(None)
        label = d.strftime("%d/%m/%Y") if pd.notna(d) else "date inconnue"
        future = bool(pd.notna(d) and d.normalize() > limit)
        now_utc = pd.Timestamp.now(tz="UTC").tz_localize(None)
        sessions = []                       # séances réellement au programme de CE week-end (avec sprint ou non)
        for i in range(1, 6):
            nm, ds = r.get(f"Session{i}"), r.get(f"Session{i}DateUtc")
            if not isinstance(nm, str) or not nm or pd.isna(ds):
                continue
            ds = pd.Timestamp(ds)
            ds = ds.tz_localize(None) if ds.tzinfo is not None else ds
            sessions.append(dict(name=nm, label=SESSION_FR.get(nm, nm), started=bool(ds <= now_utc)))
        out.append((int(r["RoundNumber"]), str(r["EventName"]), label, future, str(r.get("Country") or ""), sessions,
                    circuit_name(str(r.get("Location") or ""), str(r["EventName"]))))
    return out


# ➜ Convertit les statuts de piste FastF1 en périodes VSC / SC / drapeau rouge.
def _status_intervals(track_status: pd.DataFrame, t_end: float):
    out = []
    ts = track_status.reset_index(drop=True)
    for i, row in ts.iterrows():
        label = _STATUS_MAP.get(str(row["Status"]))
        if not label:
            continue
        start = row["Time"].total_seconds()
        end = ts.loc[i + 1, "Time"].total_seconds() if i + 1 < len(ts) else t_end
        out.append((start, end, label))
    return out


# ➜ Détecte l'instant où une voiture s'arrête définitivement (abandon).
def _retirement_time(t: np.ndarray, xy: np.ndarray, finished: bool,
                     min_idle_s: float | None = None) -> float | None:
    """Instant où la voiture s'immobilise définitivement (abandon), sinon None.

    En direct (`min_idle_s` renseigné), on exige que la voiture soit immobile depuis au moins
    ce délai à la fin des données, pour ne pas confondre un arrêt au stand avec un abandon.
    """
    if finished:
        return None
    step = np.hypot(*np.diff(xy, axis=0).T)        # unités FastF1 : 1/10 de mètre
    moving = np.where(step > 30)[0]                # > 3 m par pas de temps
    if len(moving) == 0 or moving[-1] >= len(t) - 3:
        return None
    t_stop = float(t[moving[-1] + 1])
    if min_idle_s is not None and (t[-1] - t_stop) < min_idle_s:
        return None
    return t_stop


# ➜ Lit une valeur d'une ligne de résultats en gérant les cas vides.
def _get(info, key, default=None):
    try:
        v = info.get(key)
    except Exception:
        return default
    return default if v is None or (isinstance(v, float) and np.isnan(v)) else v


# ➜ Extrait la météo mesurée (air, piste, humidité, vent, pluie) en 1 point par minute.
def weather_series(ses, step_s: float = 60.0) -> dict | None:
    """Météo mesurée sur le circuit : listes alignées (t en s de session). None si indisponible."""
    try:
        w = ses.weather_data
        if w is None or len(w) == 0:
            return None
        w = w.copy()
        w["ts"] = w["Time"].dt.total_seconds()
        w = w.dropna(subset=["ts"]).sort_values("ts")
        w = w.groupby((w["ts"] // step_s).astype(int)).last()   # un point par minute

        # ➜ Convertit une colonne météo en liste arrondie (None si valeur manquante).
        def col(name, nd=1):
            if name not in w.columns:
                return [None] * len(w)
            return [None if pd.isna(v) else round(float(v), nd) for v in w[name]]

        rain = [bool(v) if not pd.isna(v) else False for v in w["Rainfall"]] if "Rainfall" in w.columns else [False] * len(w)
        return dict(t=[round(float(v), 1) for v in w["ts"]], air=col("AirTemp"), track=col("TrackTemp"),
                    hum=col("Humidity", 0), wind=col("WindSpeed"), dir=col("WindDirection", 0),
                    press=col("Pressure", 0), rain=rain)
    except Exception:
        return None


# ➜ Angle de rotation du circuit (pour savoir où est le nord sur la carte) ; None si inconnu.
def _rotation(ses):
    try:
        return float(ses.get_circuit_info().rotation)
    except Exception:
        return None


# ➜ Pour les qualifs : fenêtres Q1/Q2/Q3 (début, fin, pauses drapeau rouge), segment de chaque tour, qui est éliminé où.
def quali_info(ses, laps):
    name = str(getattr(ses, "name", ""))
    if name not in ("Qualifying", "Sprint Qualifying", "Sprint Shootout"):
        return None
    try:
        parts = laps.split_qualifying_sessions()
    except Exception:
        return None
    if not parts:
        return None
    dur = [1080, 900, 720] if name == "Qualifying" else [720, 600, 480]
    pref = "Q" if name == "Qualifying" else "SQ"
    try:
        rows = [(float(r.Time.total_seconds()), str(r.Status)) for r in ses.session_status.itertuples()]
    except Exception:
        rows = []
    segs, lap_seg, last_seg = [], {}, {}
    adv = [None, None]
    for i, p in enumerate(parts):
        if p is None or len(p) == 0:
            continue
        firsts = p["LapStartTime"].dropna()
        lasts = p["Time"].dropna()
        if not len(lasts):
            continue
        first = firsts.min().total_seconds() if len(firsts) else lasts.min().total_seconds() - 120
        last = lasts.max().total_seconds()
        prev_end = segs[-1]["e"] if segs else -1.0
        starts = [ts for ts, s in rows if s == "Started" and ts > prev_end and ts <= first + 10]
        start = min(starts) if starts else first - 20
        fins = [ts for ts, s in rows if s in ("Finished", "Finalised", "Ends") and ts > start + dur[i] * 0.5]
        end = max(last, min(fins)) if fins else last
        pauses = []
        for ts, s in rows:
            if s == "Aborted" and start <= ts <= end:
                nxt = [t2 for t2, s2 in rows if s2 == "Started" and t2 > ts]
                if nxt:
                    pauses.append([round(ts, 1), round(min(nxt), 1)])
        segs.append(dict(i=i, n=f"{pref}{i + 1}", s=round(start, 1), e=round(end, 1), dur=dur[i], p=pauses))
        for _, r in p.iterrows():
            ab = r["Driver"]
            lap_seg.setdefault(ab, {})[int(r["LapNumber"])] = i
            last_seg[ab] = max(last_seg.get(ab, 0), i)
        if i > 0:
            adv[i - 1] = int(p["Driver"].nunique())      # pilotes qualifiés pour ce segment = places du segment précédent
    if not segs:
        return None
    return dict(seg=segs, lapSeg=lap_seg, elim=last_seg, adv=adv)


# ➜ Pour les essais libres : une seule fenêtre de 60 min (début, fin, pauses drapeau rouge) pour afficher le temps restant.
def practice_info(ses, laps):
    name = str(getattr(ses, "name", ""))
    if not name.startswith("Practice"):
        return None
    try:
        rows = [(float(r.Time.total_seconds()), str(r.Status)) for r in ses.session_status.itertuples()]
    except Exception:
        rows = []
    try:
        first = float(laps["LapStartTime"].dropna().min().total_seconds())
        last = float(laps["Time"].dropna().max().total_seconds())
    except Exception:
        return None
    starts = [ts for ts, st in rows if st == "Started" and ts <= first + 10]
    start = min(starts) if starts else first - 20
    pauses = []
    for ts, st in rows:
        if st == "Aborted" and ts >= start:
            nxt = [t2 for t2, s2 in rows if s2 == "Started" and t2 > ts]
            if nxt:
                pauses.append([round(ts, 1), round(min(nxt), 1)])
    fins = [ts for ts, st in rows if st in ("Finished", "Finalised", "Ends") and ts > start + 1800]
    end = min(fins) if fins else max(last, start + 3600 + sum(b - a for a, b in pauses))
    label = "EL" + name.split()[-1] if name.split()[-1].isdigit() else "Essais"
    return [dict(i=0, n=label, s=round(start, 1), e=round(end, 1), dur=3600, p=pauses)]


# ➜ Horloge de séance : segments Q1/Q2/Q3 pour les qualifs, fenêtre de 60 min pour les essais libres.
def _clock(ses, laps):
    q = quali_info(ses, laps)
    return q["seg"] if q else practice_info(ses, laps)


# ➜ Exécute une fonction et renvoie None si elle échoue (donnée facultative : ne doit jamais bloquer le chargement).
def _safe(fn):
    try:
        return fn()
    except Exception:
        return None


# ➜ Reconstruit la voie des stands : trajectoire d'un arrêt typique (entrée → sortie) + progression d'entrée et de sortie sur la piste.
def _pit_lane(t, xy, prog, pits):
    cands, pin, pout = [], [], []
    for abbr, wins in pits.items():
        for a, b in wins:
            i0, i1 = int(np.searchsorted(t, a)), int(np.searchsorted(t, b))
            if i1 - i0 < 4 or i1 - i0 > 90 or i1 >= len(t):
                continue
            seg = np.asarray(xy[abbr][max(i0 - 1, 0):i1 + 2], dtype=float)
            if not np.isfinite(seg).all():
                continue
            ln = float(np.hypot(*np.diff(seg, axis=0).T).sum())
            cands.append((ln, seg))
            pin.append(float(prog[abbr][i0]))
            pout.append(float(prog[abbr][min(i1, len(t) - 1)]))
    if len(cands) < 1:
        return None
    cands.sort(key=lambda c: c[0])
    seg = cands[min(len(cands) - 1, int(len(cands) * 0.75))][1]
    pts = [seg[0]]
    for q in seg[1:]:                        # on enlève les points quasi immobiles (voiture arrêtée à son stand)
        if np.hypot(*(q - pts[-1])) > 15:     # unités FastF1 = 1/10 de mètre → 1,5 m
            pts.append(q)
    if len(pts) < 3:
        return None

    def circ_mean(v):                        # moyenne d'angles : la progression est cyclique (0 = ligne d'arrivée)
        a = np.asarray(v) * 2 * np.pi
        return float((np.arctan2(np.sin(a).mean(), np.cos(a).mean()) / (2 * np.pi)) % 1)
    return dict(xy=[[round(float(x), 1), round(float(y), 1)] for x, y in pts], pin=round(circ_mean(pin), 4), pout=round(circ_mean(pout), 4))


# ➜ Construit un RaceData depuis une session FastF1 : projection sur le circuit, classement, abandons.
def race_from_session(ses, title: str, step: float = 2.0, partial: bool = False,
                      total_laps: int | None = None, timed: bool = False) -> RaceData:
    """Construit un RaceData depuis une Session FastF1 chargée.

    partial=True : course en cours (données jusqu'à maintenant) : tolérant aux données manquantes.
    """
    try:
        laps = ses.laps
    except Exception as e:
        raise RaceDataUnavailable(f"Tours indisponibles pour cette course ({type(e).__name__}).") from e
    if timed and laps is not None and len(laps) and "Deleted" in laps.columns:
        laps = laps.copy()                      # tours annulés (limites de piste) : pas de temps valable
        laps.loc[laps["Deleted"].fillna(False).astype(bool), "LapTime"] = pd.NaT
    if laps is None or len(laps) == 0:
        raise RaceDataUnavailable("Aucun tour enregistré : la course n'a pas (encore) de données de chronométrage.")
    try:
        pos_all = ses.pos_data
    except Exception as e:
        raise RaceDataUnavailable("Pas de données de position (télémétrie) pour cette course : "
                                  "elle n'est pas encore disputée, ou les données ne sont pas publiées."
                                  " Si la séance a bien eu lieu, FastF1 n'est sans doute pas connecté à votre compte F1 : lancez « python -m fastf1 auth f1tv --authenticate » puis relancez.") from e
    if not pos_all:
        raise RaceDataUnavailable("Pas de données de position (télémétrie) pour cette course : "
                                  "elle n'est pas encore disputée, ou les données ne sont pas publiées."
                                  " Si la séance a bien eu lieu, FastF1 n'est sans doute pas connecté à votre compte F1 : lancez « python -m fastf1 auth f1tv --authenticate » puis relancez.")

    # circuit de référence : tour le plus rapide ayant des positions ; sinon on essaie les suivants
    valid = laps[laps["LapTime"].notna()].sort_values("LapTime")
    if len(valid) == 0:
        raise RaceDataUnavailable("Aucun tour complet pour l'instant : en attente du premier tour.")
    cand, ref = None, None
    # les tours "propres" d'abord (hors tour 1 et tours de stand), puis tous
    order = [valid[(valid["LapNumber"] > 1) & valid["PitInTime"].isna() & valid["PitOutTime"].isna()], valid]
    tried = 0
    for pool in order:
        for _, row in pool.iterrows():
            if tried >= 60:
                break
            tried += 1
            try:
                r = laps[(laps["DriverNumber"] == row["DriverNumber"]) & (laps["LapNumber"] == row["LapNumber"])].iloc[0]
                p = r.get_pos_data()
            except Exception:
                continue
            if p is not None and not p.empty and "X" in p.columns and len(p) >= 30 and p["X"].notna().sum() >= 30:
                cand, ref = r, p
                break
        if cand is not None:
            break
    if cand is None:
        raise RaceDataUnavailable("Pas de données de position exploitables pour cette course "
                                  "(non disputée, ou données de télémétrie non publiées)."
                                  " Si la séance a bien eu lieu, FastF1 n'est sans doute pas connecté à votre compte F1 : lancez « python -m fastf1 auth f1tv --authenticate » puis relancez.")
    ref_xy, ref_s = build_reference(ref["X"].to_numpy(), ref["Y"].to_numpy())

    # limites des secteurs : position de la voiture de référence à la fin des secteurs 1 et 2
    sectors = (1 / 3, 2 / 3)
    try:
        fpos = ses.pos_data[str(cand["DriverNumber"])]
        fts = fpos["Time"].dt.total_seconds().to_numpy()
        pts = []
        for col in ("Sector1SessionTime", "Sector2SessionTime"):
            tt = cand[col].total_seconds()
            bx = np.interp(tt, fts, fpos["X"].to_numpy())
            by = np.interp(tt, fts, fpos["Y"].to_numpy())
            pts.append(float(progress_along(ref_xy, ref_s, np.array([bx]), np.array([by]))[0]))
        if 0 < pts[0] < pts[1] < 1:
            sectors = (pts[0], pts[1])
    except Exception:
        pass  # on garde des tiers égaux

    first = laps["LapStartTime"].dropna() if timed else laps.loc[laps["LapNumber"] == 1, "LapStartTime"].dropna()
    t0 = first.min().total_seconds() - (30 if timed else 0) if len(first) else laps["Time"].min().total_seconds() - 120
    if partial:
        t1 = max(float(p["Time"].dt.total_seconds().iloc[-1]) for p in pos_all.values() if len(p))
    else:
        t1 = laps["Time"].max().total_seconds() + (30 if timed else 0)
    t = np.arange(t0, t1, step)
    if len(t) < 5:
        raise RaceDataUnavailable("Pas encore assez de données depuis le départ.")

    num_to_abbr = {}
    try:
        num_to_abbr = dict(zip(laps["DriverNumber"].astype(str), laps["Driver"]))
    except Exception:
        pass

    drivers, colors, xy, prog, cum, pits, lap_end, out_t = [], {}, {}, {}, {}, {}, {}, {}
    full, team, gridpos = {}, {}, {}
    for idx, num in enumerate(ses.drivers):
        try:
            info = ses.get_driver(num)
        except Exception:
            info = {}
        abbr = _get(info, "Abbreviation") or num_to_abbr.get(str(num))
        pos = pos_all.get(num)
        if abbr is None or pos is None or pos.empty:
            continue
        ts = pos["Time"].dt.total_seconds().to_numpy()
        x = np.interp(t, ts, pos["X"].to_numpy())
        y = np.interp(t, ts, pos["Y"].to_numpy())
        p = progress_along(ref_xy, ref_s, x, y)

        dl = laps[laps["Driver"] == abbr].sort_values("LapNumber")
        ends = dl["Time"].dropna().dt.total_seconds().to_numpy()
        status = str(_get(info, "Status", "") or "")
        finished = (not partial) and (status == "" or status in ("Finished", "Lapped") or status.startswith("+"))
        grid = _get(info, "GridPosition")
        slot = int(grid) if grid is not None and pd.notna(grid) and grid > 0 else 22  # départ stand = derrière

        drivers.append(abbr)
        full[abbr] = str(_get(info, "FullName") or abbr)
        team[abbr] = str(_get(info, "TeamName") or "")
        gridpos[abbr] = int(grid) if grid is not None and pd.notna(grid) and grid > 0 else 0
        colors[abbr] = "#" + str(_get(info, "TeamColor") or "").lstrip("#") if _get(info, "TeamColor") \
            else _FALLBACK_COLORS[idx % len(_FALLBACK_COLORS)]
        xy[abbr] = np.column_stack([x, y])
        prog[abbr] = p
        if timed:      # essais / qualifs : pas de distance de course, pas d'abandon (les voitures stationnent au garage)
            cum[abbr] = np.searchsorted(ends, t, side="right") + p
            out_t[abbr] = None
        else:
            cum[abbr] = race_cum(t, p, ends, t0, slot, finished)
            out_t[abbr] = _retirement_time(t, xy[abbr], finished, min_idle_s=240 if partial else None)
        pits[abbr] = [
            (a.total_seconds(), b.total_seconds())
            for a, b in zip(dl["PitInTime"], dl["PitOutTime"].shift(-1))
            if pd.notna(a) and pd.notna(b)
        ]
        lap_end[abbr] = ends
    if not drivers:
        raise RaceDataUnavailable("Aucun pilote avec des données de position.")

    try:
        status_iv = _status_intervals(ses.track_status, t1)
    except Exception:
        status_iv = []
    if partial:  # arrêt généralisé (drapeau rouge) : ne pas déclarer d'abandons
        if any(lab == "RED" and b >= t1 - 1 for a, b, lab in status_iv):
            out_t = {k: None for k in out_t}

    max_lap = int(laps["LapNumber"].max())
    tl = total_laps or (getattr(ses, "total_laps", None) if partial else None)
    return RaceData(
        title=title, t=t, drivers=drivers, colors=colors,
        xy=xy, progress=prog, cum=cum, ref_xy=ref_xy, laps=laps,
        total_laps=int(tl) if tl else max_lap,
        status=status_iv, pit_windows=pits, lap_end=lap_end,
        out_t=out_t, full=full, team=team, grid=gridpos, sectors=sectors,
        total_known=bool(tl) or not partial,
        weather=weather_series(ses),
        timed=timed,
        quali=quali_info(ses, laps) if timed else None,
        clock=_clock(ses, laps) if timed else None,
        pit_lane=_safe(lambda: _pit_lane(t, xy, prog, pits)),
        rotation=_rotation(ses),
    )


# ➜ Lit dans l'enregistrement du direct les infos de chronométrage F1 (noms, tours, stands, abandons, drapeaux) sans passer par les tours FastF1.
def _read_live(livedata) -> dict:
    out = {"names": {}, "laps": {}, "pits": {}, "retired": {}, "status": [], "total": None}
    if livedata is None:
        return out

    def cat(name):
        try:
            return list(livedata.get(name)) if livedata.has(name) else []
        except Exception:
            return []

    def secs(ts):
        try:
            return float(pd.Timedelta(ts).total_seconds())
        except Exception:
            return None

    for _, m in cat("DriverList"):
        if isinstance(m, dict):
            for num, d in m.items():
                if isinstance(d, dict):
                    out["names"].setdefault(str(num), {}).update(d)
    for ts, m in cat("TimingData"):
        t, lines = secs(ts), (m.get("Lines") if isinstance(m, dict) else None)
        if t is None or not isinstance(lines, dict):
            continue
        for num, d in lines.items():
            if not isinstance(d, dict):
                continue
            num = str(num)
            if "NumberOfLaps" in d:
                try:
                    out["laps"].setdefault(num, []).append((t, int(d["NumberOfLaps"])))
                except Exception:
                    pass
            if "InPit" in d:
                out["pits"].setdefault(num, []).append((t, bool(d["InPit"])))
            if d.get("Retired") is True and num not in out["retired"]:
                out["retired"][num] = t
    for _, m in cat("LapCount"):
        if isinstance(m, dict) and m.get("TotalLaps"):
            try:
                out["total"] = int(m["TotalLaps"])
            except Exception:
                pass
    for ts, m in cat("TrackStatus"):
        t = secs(ts)
        if t is not None and isinstance(m, dict) and "Status" in m:
            out["status"].append((t, str(m["Status"])))
    return out


# ➜ Mode « positions seules » (direct) : quand les temps au tour sont illisibles (enregistrement démarré en retard…), on affiche quand même les pilotes captés, sans chronos ni stratégie.
def race_from_positions(ses, title: str, step: float = 2.0, livedata=None) -> RaceData:
    try:
        pos_all = {str(k): v for k, v in ses.pos_data.items() if v is not None and len(v) > 20}
    except Exception as e:
        raise RaceDataUnavailable("Pas de position reçue pour l'instant.") from e
    if not pos_all:
        raise RaceDataUnavailable("Pas de position reçue pour l'instant.")

    def track(df):          # points sur la piste uniquement, avec le temps en secondes
        d = df
        if "Status" in d.columns:
            on = d[d["Status"].astype(str).str.contains("OnTrack", case=False, na=False)]
            d = on if len(on) > 20 else d
        d = d[d["X"].notna() & d["Y"].notna()]
        return d["Time"].dt.total_seconds().to_numpy(), d["X"].to_numpy(float), d["Y"].to_numpy(float)

    # circuit de référence : un tour fermé tiré de la trajectoire du pilote qui a le plus roulé
    ref_xy = ref_s = None
    for num, df in sorted(pos_all.items(), key=lambda kv: -len(kv[1])):
        _, x, y = track(df)
        if len(x) < 50:
            continue
        seg = np.hypot(np.diff(x), np.diff(y))
        d = np.concatenate([[0.0], np.cumsum(seg)])
        mv = np.where(d > 50)[0]
        if not len(mv):
            continue
        i0 = int(mv[0])
        far = np.where(d - d[i0] > 20000)[0]          # au moins ~2 km parcourus
        if not len(far):
            continue
        dist = np.hypot(x[far[0]:] - x[i0], y[far[0]:] - y[i0])
        near = np.where(dist < 800)[0]                 # retour à moins de 80 m du point de départ
        if not len(near):
            continue
        j = far[0] + int(near[0])
        j = far[0] + int(np.argmin(dist[: int(near[0]) + 40])) if len(dist) else j
        ref_xy, ref_s = build_reference(x[i0:j + 1], y[i0:j + 1])
        break
    if ref_xy is None:
        raise RaceDataUnavailable("Pas encore un tour complet de position pour dessiner le circuit.")

    t0 = min(float(track(df)[0][0]) for df in pos_all.values())
    t1 = max(float(track(df)[0][-1]) for df in pos_all.values())
    t = np.arange(t0, t1, step)
    if len(t) < 5:
        raise RaceDataUnavailable("Pas encore assez de données depuis le départ.")

    live = _read_live(livedata)
    nums = sorted(pos_all)
    P, C = {}, {}
    for num in nums:                                   # progression sur le tour et tours « déroulés » d'après les positions
        ts, x0, y0 = track(pos_all[num])
        x, y = np.interp(t, ts, x0), np.interp(t, ts, y0)
        P[num] = progress_along(ref_xy, ref_s, x, y)
        dp = np.diff(P[num], prepend=P[num][0])
        C[num] = P[num] + np.cumsum((dp < -0.5).astype(float) - (dp > 0.5).astype(float))
        P[num] = (num, x, y)                           # (rangé pour la suite)
    # ligne d'arrivée réelle : là où le compteur de tours de F1 change, on la lit sur les positions
    phs = []
    for num in nums:
        ev = live["laps"].get(num, [])
        for (t1_, l1), (t2_, l2) in zip(ev, ev[1:]):
            if l2 == l1 + 1 and t[0] <= t2_ <= t[-1]:
                phs.append(float(np.interp(t2_, t, C[num])) % 1.0)
    p_fin = None
    if len(phs) >= 3:
        ang = np.array(phs) * 2 * np.pi
        p_fin = float((np.arctan2(np.sin(ang).mean(), np.cos(ang).mean()) / (2 * np.pi)) % 1.0)
        ref_xy = np.roll(ref_xy, -int(round(p_fin * len(ref_xy))), axis=0)    # le point 0 du circuit = la ligne d'arrivée
        for num in nums:
            C[num] = C[num] - p_fin
    k0s = {}
    for num in nums:                                   # décalage entier : le tour F1 officiel = partie entière
        ev = [(t_, l_) for t_, l_ in live["laps"].get(num, []) if t[0] <= t_ <= t[-1]]
        if ev:
            k0s[num] = int(round(np.median([l_ - np.floor(np.interp(t_, t, C[num])) for t_, l_ in ev])))
    k_def = int(round(np.median(list(k0s.values())))) if k0s else 0

    drivers, colors, xy, prog, cum, full, team, pits, out_t = [], {}, {}, {}, {}, {}, {}, {}, {}
    for idx, num in enumerate(nums):
        nm = live["names"].get(num, {})
        try:
            info = ses.get_driver(num)
        except Exception:
            info = {}
        abbr = nm.get("Tla") or _get(info, "Abbreviation") or f"#{num}"
        _, x, y = P[num]
        c = C[num] + k0s.get(num, k_def)
        pp = (c % 1.0) if p_fin is not None else (c % 1.0)
        drivers.append(abbr)
        full[abbr] = str(nm.get("FullName") or nm.get("BroadcastName") or _get(info, "FullName") or abbr)
        team[abbr] = str(nm.get("TeamName") or _get(info, "TeamName") or "")
        col = nm.get("TeamColour") or _get(info, "TeamColor")
        colors[abbr] = "#" + str(col).lstrip("#") if col else _FALLBACK_COLORS[idx % len(_FALLBACK_COLORS)]
        xy[abbr], prog[abbr], cum[abbr] = np.column_stack([x, y]), pp, c
        w, st_in = [], None                            # stands : de l'entrée à la sortie
        for t_, inp in live["pits"].get(num, []):
            if inp and st_in is None:
                st_in = t_
            elif not inp and st_in is not None:
                w.append((st_in, t_)); st_in = None
        if st_in is not None:
            w.append((st_in, float(t[-1])))
        pits[abbr] = w
        out_t[abbr] = live["retired"].get(num)

    cols_td = ["LapTime", "Time", "LapStartTime", "PitInTime", "PitOutTime",
               "Sector1Time", "Sector2Time", "Sector3Time", "Sector1SessionTime", "Sector2SessionTime"]
    laps = pd.DataFrame({"Driver": pd.Series(dtype=str), "DriverNumber": pd.Series(dtype=str),
                         "LapNumber": pd.Series(dtype=float), "TrackStatus": pd.Series(dtype=str),
                         "TyreLife": pd.Series(dtype=float), "Compound": pd.Series(dtype=str),
                         "Stint": pd.Series(dtype=float), "Deleted": pd.Series(dtype=bool),
                         **{c: pd.Series(dtype="timedelta64[ns]") for c in cols_td}})
    for num, nm in live["names"].items():              # pilote listé par F1 mais sans aucune position reçue : présent au classement, marqué « hors course »
        abbr = nm.get("Tla") or f"#{num}"
        if abbr in colors or not isinstance(nm, dict) or not nm.get("Tla"):
            continue
        drivers.append(abbr)
        full[abbr] = str(nm.get("FullName") or abbr)
        team[abbr] = str(nm.get("TeamName") or "")
        colors[abbr] = "#" + str(nm["TeamColour"]).lstrip("#") if nm.get("TeamColour") else "#888888"
        xy[abbr] = np.column_stack([np.full(len(t), ref_xy[0][0]), np.full(len(t), ref_xy[0][1])])
        prog[abbr], cum[abbr] = np.zeros(len(t)), np.full(len(t), -1.0)
        pits[abbr], out_t[abbr] = [], float(t[0])

    status_iv = []
    try:
        ev = sorted(live["status"])
        for i, (t_, code) in enumerate(ev):
            lab = _STATUS_MAP.get(code)
            if lab:
                status_iv.append((t_, ev[i + 1][0] if i + 1 < len(ev) else float(t[-1]), lab))
        if not status_iv and livedata is None:
            status_iv = _status_intervals(ses.track_status, t1)
    except Exception:
        status_iv = []
    total = live["total"]
    return RaceData(
        title=title, t=t, drivers=drivers, colors=colors, xy=xy, progress=prog, cum=cum, ref_xy=ref_xy,
        laps=laps, total_laps=int(total) if total else max(1, int(max(float(v.max()) for v in cum.values())) + 1),
        status=status_iv, pit_windows=pits, lap_end={d: np.array([]) for d in drivers},
        out_t=out_t, full=full, team=team, grid={d: 0 for d in drivers},
        total_known=bool(total), weather=_safe(lambda: weather_series(ses)), rotation=_safe(lambda: _rotation(ses)),
    )


# ➜ Charge une course par année/manche et la convertit, avec messages d'erreur lisibles.
SESSIONS = {"Course": "Race", "Qualifs": "Qualifying", "Essais 1": "Practice 1", "Essais 2": "Practice 2",
            "Essais 3": "Practice 3", "Sprint": "Sprint", "Q. Sprint": "Sprint Qualifying"}


def load_race(year: int, gp: int | str, step: float = 2.0, session: str = "Course") -> RaceData:
    fastf1 = _enable_cache()
    name = SESSIONS.get(session, session)
    try:
        ses = fastf1.get_session(year, gp, name)
    except Exception as e:
        # Q. Sprint : le nom officiel a changé selon les années
        if name == "Sprint Qualifying":
            try:
                ses = fastf1.get_session(year, gp, "Sprint Shootout")
            except Exception:
                raise RaceDataUnavailable("Cette séance n'existe pas pour ce Grand Prix.") from e
        else:
            raise RaceDataUnavailable("Cette séance n'existe pas pour ce Grand Prix (week-end sans cette séance ?).") from e
    try:
        ses.load(telemetry=True, weather=True, messages=False)
    except Exception as e:
        raise RaceDataUnavailable(
            f"Impossible de charger cette séance ({type(e).__name__}) : elle n'est peut-être pas encore "
            f"disputée ou ses données ne sont pas publiées.") from e
    try:
        ses.laps                      # FastF1 ne lève pas d'erreur si les serveurs de F1 refusent la connexion : on le détecte ici
    except Exception as e:
        raise RaceDataUnavailable(
            "Les données de F1 sont inaccessibles depuis ce serveur : FastF1 exige désormais un compte F1 connecté "
            "(F1_USERNAME / F1_PASSWORD) et ce site n'en a pas. En local, où vous êtes connecté, ça fonctionne.") from e
    timed = name not in ("Race", "Sprint")
    circ = circuit_name(str(ses.event.get("Location") or ""), "")
    label = f"{ses.event['EventName']} {year}" + (f" · {circ}" if circ else "") + ("" if name == "Race" else f" · {SESSION_FR.get(name, name)}")
    return race_from_session(ses, label, step, timed=timed)


# ➜ Donne le statut de piste (vert, VSC, SC…) à un instant donné.
def status_at(rd: RaceData, ts: float) -> str:
    """Statut piste à l'instant ts : 'RED' > 'SC' > 'VSC' > 'YELLOW' > 'GREEN'."""
    active = {lab for a, b, lab in rd.status if a <= ts < b}
    for lab in ("RED", "SC", "VSC", "YELLOW"):
        if lab in active:
            return lab
    return "GREEN"
