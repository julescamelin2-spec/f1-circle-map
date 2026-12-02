"""Géométrie du circuit : passage des coordonnées X/Y à une progression 0..1 sur le tour.

Cette progression est ce qui permet de dessiner le circuit "en cercle" :
angle = 90° - 360° * progression  (ligne d'arrivée en haut, sens horaire).
Pas de dépendance à fastf1 ici : uniquement numpy.
"""
from __future__ import annotations

import numpy as np


# ➜ Construit le tracé de référence (polyligne) et la distance cumulée le long du circuit.
def build_reference(x: np.ndarray, y: np.ndarray, n_points: int = 2000):
    """Construit une polyligne fermée et densifiée du circuit.

    Retourne (ref_xy [n,2], ref_s [n]) où ref_s est l'abscisse curviligne
    normalisée dans [0, 1).
    """
    pts = np.column_stack([x, y]).astype(float)
    pts = np.vstack([pts, pts[:1]])  # fermer la boucle
    seg = np.hypot(*np.diff(pts, axis=0).T)
    cum = np.concatenate([[0.0], np.cumsum(seg)])
    total = cum[-1]
    s_dense = np.linspace(0, total, n_points, endpoint=False)
    xd = np.interp(s_dense, cum, pts[:, 0])
    yd = np.interp(s_dense, cum, pts[:, 1])
    return np.column_stack([xd, yd]), s_dense / total


# ➜ Projette des positions X/Y sur le tracé : progression de 0 à 1 dans le tour.
def progress_along(ref_xy: np.ndarray, ref_s: np.ndarray,
                   px: np.ndarray, py: np.ndarray, chunk: int = 4000) -> np.ndarray:
    """Projette des points (px, py) sur la polyligne et renvoie leur progression [0,1)."""
    px = np.asarray(px, float)
    py = np.asarray(py, float)
    out = np.empty(len(px))
    for i in range(0, len(px), chunk):
        dx = px[i:i + chunk, None] - ref_xy[None, :, 0]
        dy = py[i:i + chunk, None] - ref_xy[None, :, 1]
        out[i:i + chunk] = ref_s[np.argmin(dx * dx + dy * dy, axis=1)]
    return out


# ➜ Cumule la progression pour obtenir la distance de course en nombre de tours.
def cumulative_progress(p: np.ndarray) -> np.ndarray:
    """Transforme une progression modulo 1 en distance cumulée (en tours).

    Sert à classer les pilotes (leader = valeur la plus grande).
    La valeur initiale est conservée : la grille est derrière la ligne (≈0.98),
    donc le pole-sitter démarre légèrement "négatif" par rapport au tour 1.
    """
    d = np.diff(p)
    d = (d + 0.5) % 1.0 - 0.5  # ramener dans [-0.5, 0.5)
    d = np.where(d < -0.2, 0.0, d)  # ignorer les petits retours en arrière (bruit, GPS)
    return p[0] + np.concatenate([[0.0], np.cumsum(d)])


# ➜ Place une progression 0..1 sur un cercle (arrivée en haut, sens horaire).
def to_circle(progress: np.ndarray, radius: float | np.ndarray = 1.0):
    """Progression [0,1) -> (x, y) sur un cercle. Ligne d'arrivée en haut, sens horaire."""
    ang = np.pi / 2 - 2 * np.pi * np.asarray(progress)
    return radius * np.cos(ang), radius * np.sin(ang)


# ➜ Calcule la distance de course fiable (passages de ligne + position) pour le classement.
def race_cum(t, p, lap_end, t_start, grid_slot, finished,
             off_per_slot: float = 0.0014) -> np.ndarray:
    """Distance de course cumulée (en tours) robuste, pour le CLASSEMENT.

    On s'appuie sur les passages officiels de la ligne (`lap_end`) : le nombre de
    tours terminés est exact. Entre deux passages on prend la fraction de tour
    donnée par la position (p) quand elle est cohérente avec la fraction de temps
    écoulé, sinon la fraction de temps. Ça évite les dérives du simple cumul de p.

    t          : grille de temps (s)
    p          : progression 0..1 sur le tour à chaque t
    lap_end    : instants (s) de fin de chaque tour terminé
    t_start    : instant de départ du tour 1
    grid_slot  : place sur la grille (décalage de départ)
    finished   : le pilote a vu le drapeau à damier (classé)
    """
    t = np.asarray(t, float)
    p = np.asarray(p, float)
    e = np.asarray(lap_end, float)
    e = np.sort(e[~np.isnan(e)])
    off = off_per_slot * grid_slot
    if len(e) == 0:
        return p - p[0] - off
    j = np.searchsorted(e, t, side="right")            # tours terminés
    bounds = np.concatenate([[t_start], e])
    start = bounds[j]
    has_end = j < len(e)
    end = np.where(has_end, e[np.minimum(j, len(e) - 1)], np.nan)
    span = np.where(has_end & (end > start), end - start, np.nan)
    frac_t = np.clip((t - start) / span, 0.0, 0.999)
    d = (p - frac_t + 0.5) % 1.0 - 0.5
    frac = np.where(np.abs(d) < 0.25, frac_t + d, frac_t)
    frac = np.where(has_end & ~np.isnan(span), np.clip(frac, 0.0, 0.999), np.clip(p, 0.0, 0.999))
    cum = j + frac
    cum = np.where(j == 0, frac - off * (1 - frac), cum)
    if finished:  # après le damier : on fige, départage par heure de passage
        cum = np.where(j == len(e), len(e) + 0.5 - 1e-6 * e[-1], cum)
    return cum
