"""Mode direct : un petit serveur local publie `live.json`, le tableau de bord l'interroge.

Deux sources de données :

* ``simulate`` : rejoue une vraie course passée comme si elle était en direct. Sert à tester
  tout le mode direct sans attendre un Grand Prix.
* ``record``  : enregistre le flux officiel F1 avec FastF1 (`python -m fastf1.livetiming save`,
  abonnement F1 TV requis) puis reconstruit périodiquement les données depuis le fichier.
  FastF1 ne supporte pas officiellement le traitement en temps réel : cette source est
  expérimentale (à valider pendant une vraie séance).

Le navigateur lit http://127.0.0.1:<port>/live.json (CORS ouvert) toutes les quelques secondes.
"""
from __future__ import annotations

import argparse
import dataclasses
import json
import os
import subprocess
import sys
import threading
import time
import traceback
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

import numpy as np
import pandas as pd

from .anim import build_payload, skeleton_payload
from .data import RaceData, RaceDataUnavailable, _enable_cache, load_race, race_from_session, race_from_positions
from .strategy import estimate_pit_loss, fit_tyre_models

WORKER_VERSION = 3
_TD_COLS = ["Time", "LapTime", "Sector1Time", "Sector2Time", "Sector3Time", "PitInTime", "PitOutTime"]


# --------------------------------------------------------------------------- prévisions (Open-Meteo)
_FC_CACHE: dict = {}


# ➜ Télécharge une adresse web et la décode en JSON.
def _http_json(url: str, timeout: float = 10.0):
    import urllib.request
    with urllib.request.urlopen(url, timeout=timeout) as r:
        return json.loads(r.read().decode("utf-8"))


# ➜ Convertit la réponse Open-Meteo en liste de prévisions horaires simples.
def parse_forecast(j: dict) -> list[dict]:
    h = j["hourly"]
    out = []
    for i, tm in enumerate(h["time"]):
        ms = int(pd.Timestamp(tm).tz_localize("UTC").timestamp() * 1000)
        out.append(dict(ms=ms, temp=h["temperature_2m"][i], hum=h["relative_humidity_2m"][i],
                        rain=h["precipitation_probability"][i], mm=h["precipitation"][i],
                        wind=h["wind_speed_10m"][i], dir=h["wind_direction_10m"][i]))
    return out


# ➜ Cherche les prévisions météo du circuit (avec cache de 30 min).
def get_forecast(location: str, country: str = "") -> list[dict] | None:
    """Prévisions horaires (UTC) pour le lieu du circuit. Mises en cache 30 min ; None si indisponible."""
    from urllib.parse import quote
    key = (location, country)
    ent = _FC_CACHE.get(key)
    if ent and time.time() - ent[0] < 1800:
        return ent[1]
    try:
        g = _http_json("https://geocoding-api.open-meteo.com/v1/search?count=5&language=en&name=" + quote(location))
        res = g.get("results") or []
        best = next((r for r in res if country and country.lower() in str(r.get("country", "")).lower()), None) \
            or (res[0] if res else None)
        if best is None:
            g = _http_json("https://geocoding-api.open-meteo.com/v1/search?count=1&language=en&name=" + quote(country))
            best = (g.get("results") or [None])[0]
        if best is None:
            raise ValueError("lieu introuvable")
        j = _http_json("https://api.open-meteo.com/v1/forecast?latitude=%s&longitude=%s&timezone=UTC&forecast_days=7"
                       "&wind_speed_unit=kmh&hourly=temperature_2m,relative_humidity_2m,precipitation_probability,"
                       "precipitation,wind_speed_10m,wind_direction_10m" % (best["latitude"], best["longitude"]))
        fc = parse_forecast(j)
    except Exception as e:
        print(f"[météo] prévisions indisponibles ({type(e).__name__}: {e})")
        fc = ent[1] if ent else None
    _FC_CACHE[key] = (time.time(), fc)
    return fc


# --------------------------------------------------------------------------- serveur local
# ➜ Boîte aux lettres : garde la dernière donnée JSON à servir au navigateur.
class Hub:
    """Contient la dernière charge utile JSON (octets) servie à tous les clients."""

    # ➜ Prépare le Hub avec une donnée « en attente » et un verrou de sécurité.
    def __init__(self):
        self._lock = threading.Lock()
        self._body = json.dumps(skeleton_payload()).encode()

    # ➜ Remplace la donnée publiée (et y ajoute la version du service).
    def set(self, payload: dict):
        data = json.dumps({**payload, "worker": WORKER_VERSION}, separators=(",", ":"), allow_nan=False).encode()
        with self._lock:
            self._body = data

    # ➜ Renvoie la dernière donnée publiée.
    def get(self) -> bytes:
        with self._lock:
            return self._body


# ➜ Lance le mini serveur web local (127.0.0.1) qui publie live.json.
def serve(hub: Hub, port: int) -> ThreadingHTTPServer:
    # ➜ Répond aux requêtes du navigateur (live.json, shutdown).
    class Handler(BaseHTTPRequestHandler):
        # ➜ Ajoute les en-têtes autorisant la page du tableau de bord à lire les données.
        def _cors(self):
            self.send_header("Access-Control-Allow-Origin", "*")
            self.send_header("Access-Control-Allow-Methods", "GET, OPTIONS")
            self.send_header("Access-Control-Allow-Headers", "*")
            self.send_header("Cache-Control", "no-store")

        # ➜ Répond à la vérification préalable du navigateur (CORS).
        def do_OPTIONS(self):
            self.send_response(204)
            self._cors()
            self.end_headers()

        # ➜ Sert live.json au navigateur, ou arrête le service sur /shutdown.
        def do_GET(self):
            if self.path.startswith("/shutdown"):
                self.send_response(200)
                self._cors()
                self.end_headers()
                self.wfile.write(b"bye")
                self.wfile.flush()
                threading.Timer(0.3, lambda: os._exit(0)).start()
                return
            if not self.path.startswith("/live.json"):
                self.send_response(404)
                self.end_headers()
                return
            body = hub.get()
            self.send_response(200)
            self._cors()
            self.send_header("Content-Type", "application/json")
            self.send_header("Content-Length", str(len(body)))
            self.end_headers()
            self.wfile.write(body)

        # ➜ Désactive les messages de log du serveur pour garder le terminal propre.
        def log_message(self, *a):  # silence
            pass

    srv = ThreadingHTTPServer(("127.0.0.1", port), Handler)
    threading.Thread(target=srv.serve_forever, daemon=True).start()
    return srv


# --------------------------------------------------------------------------- simulation
# ➜ Coupe une course à l'instant donné : simule ce qu'on saurait en direct.
def truncate_race(rd: RaceData, tnow: float) -> RaceData:
    """Vue de la course telle qu'on la connaîtrait à l'instant `tnow` (rien du futur)."""
    n = max(int(np.searchsorted(rd.t, tnow, side="right")), 5)
    t = rd.t[:n]
    tn = float(t[-1])
    cut = pd.Timedelta(seconds=tn)

    L = rd.laps
    if "LapStartTime" in L.columns:
        L = L[L["LapStartTime"].isna() | (L["LapStartTime"] <= cut)]
    L = L.copy()
    if "Time" in L.columns:
        late = L["Time"] > cut                 # tours pas encore terminés : on masque tout ce qui est futur
        for c in _TD_COLS:
            if c in L.columns:
                L.loc[late, c] = pd.NaT
    for c in ("PitInTime", "PitOutTime"):      # arrêts commencés dans le futur
        if c in L.columns:
            L.loc[L[c] > cut, c] = pd.NaT

    wx = rd.weather
    if wx:
        k = int(np.searchsorted(np.asarray(wx["t"]), tn, side="right"))
        wx = {key: v[:k] for key, v in wx.items()}
    return dataclasses.replace(
        rd,
        weather=wx,
        t=t,
        xy={d: v[:n] for d, v in rd.xy.items()},
        progress={d: v[:n] for d, v in rd.progress.items()},
        cum={d: v[:n] for d, v in rd.cum.items()},
        laps=L,
        status=[(a, min(b, tn), lab) for a, b, lab in rd.status if a <= tn],
        pit_windows={d: [(a, b) for a, b in w if a <= tn] for d, w in rd.pit_windows.items()},
        lap_end={d: e[e <= tn] for d, e in rd.lap_end.items()},
        out_t={d: (v if v is not None and v <= tn else None) for d, v in rd.out_t.items()},
    )


# ➜ Calcule la charge utile complète et la publie sur le serveur local.
def _publish(hub: Hub, rd: RaceData, title: str, models, pit_loss, speed: float, interval: float, forecast=None):
    payload = build_payload(rd, None, pit_loss, models)
    payload["forecast"] = forecast
    payload.update(title=title, version=int(time.time() * 1000), liveSpeed=float(speed),
                   liveDelay=round(1.5 * interval * speed, 1))
    hub.set(payload)


# ➜ Mode simulation : rejoue une course passée comme si elle était en direct.
def run_simulate(args, hub: Hub):
    print(f"[simulation] chargement de {args.year} manche {args.round} (peut prendre plusieurs minutes la 1re fois)…")
    full = load_race(args.year, args.round)
    models, pit_loss = fit_tyre_models(full.laps), estimate_pit_loss(full.laps)
    t0, tend = float(full.t[0]), float(full.t[-1])
    offset = max(0.0, args.start_min * 60.0)
    wall0 = time.time()
    title = f"{full.title} · SIMULATION DIRECT ×{args.speed:g}"
    print(f"[simulation] départ à {args.start_min:g} min de course, vitesse ×{args.speed:g}. Ctrl+C pour arrêter.")
    done = False
    while not done:
        tnow = t0 + offset + (time.time() - wall0) * args.speed
        if tnow >= tend:
            tnow, done = tend, True
        _publish(hub, truncate_race(full, tnow), title, models, pit_loss, args.speed, args.interval)
        print(f"[simulation] course à {(tnow - t0) / 60:5.1f} min", end="\r", flush=True)
        if not done:
            time.sleep(args.interval)
    print("\n[simulation] course terminée (dernières données publiées).")
    while True:
        time.sleep(3600)


# --------------------------------------------------------------------------- enregistrement réel
# ➜ Lance l'enregistrement du flux officiel F1 et le relance s'il s'arrête.
def _recorder(file: str, stop: threading.Event):
    """Lance `python -m fastf1.livetiming save` et le relance s'il s'arrête (coupure après ~2 h)."""
    first = True
    while not stop.is_set():
        cmd = [sys.executable, "-m", "fastf1.livetiming", "save", file, "--timeout", "10800"]
        if not first or os.path.exists(file):
            cmd.append("--append")
        first = False
        print(f"[enregistreur] {' '.join(cmd)}")
        proc = subprocess.Popen(cmd)
        while proc.poll() is None and not stop.is_set():
            time.sleep(1)
        if stop.is_set():
            proc.terminate()
            return
        print(f"[enregistreur] arrêt (code {proc.returncode}), relance dans 5 s…")
        time.sleep(5)



# ➜ Repli du direct : si les temps au tour sont illisibles mais que des positions arrivent, on affiche quand même les pilotes captés.
def _publish_positions(hub: Hub, ses, title: str, interval: float, forecast=None, ld=None) -> bool:
    try:
        rd = race_from_positions(ses, title + " · CHRONO PARTIEL", livedata=ld)
    except Exception as e:
        print(f"[direct] positions seules impossibles : {e}")
        return False
    _publish(hub, rd, rd.title, {}, 21.0, 1.0, interval, forecast)
    print(f"[direct] positions seules : {len(rd.drivers)} pilote(s) affiché(s) (pas encore de temps au tour)")
    return True

# ➜ Mode enregistrement manuel : suit une séance précise (année/manche donnés).
def run_record(args, hub: Hub):
    stop = threading.Event()
    file = str(Path(args.file).resolve())
    threading.Thread(target=_recorder, args=(file, stop), daemon=True).start()
    fastf1 = _enable_cache("F1_CACHE_LIVE", ".f1_cache_live", force_renew=True)  # cache séparé pour le direct
    from fastf1.livetiming.data import LiveTimingData

    last_size, last_payload_ok = -1, False
    print(f"[direct] enregistrement dans {file} · analyse toutes les {args.interval:g} s")
    try:
        while True:
            size = os.path.getsize(file) if os.path.exists(file) else 0
            if size == 0:
                if not last_payload_ok:
                    hub.set({**skeleton_payload(msg="En attente du flux F1 (la séance a-t-elle commencé ?)"),
                             "version": int(time.time() * 1000)})
            elif size != last_size:
                last_size = size
                t_start = time.time()
                try:
                    ses = fastf1.get_session(args.year, args.round, args.session)
                    ses.load(livedata=(ld := LiveTimingData(file)), laps=True, telemetry=True, weather=True, messages=False)
                    title = f"{ses.event['EventName']} {args.year} · {args.session} · DIRECT"
                    rd = race_from_session(ses, title, partial=True, total_laps=args.laps, timed=args.session not in ("R", "S"))
                    models, pit_loss = fit_tyre_models(rd.laps), estimate_pit_loss(rd.laps)
                    _publish(hub, rd, title, models, pit_loss, 1.0, max(args.interval, time.time() - t_start))
                    last_payload_ok = True
                    print(f"[direct] mis à jour : {len(rd.drivers)} pilotes, tour {rd.total_laps}, "
                          f"analyse en {time.time() - t_start:.0f} s")
                except RaceDataUnavailable as e:
                    print(f"[direct] en attente de données exploitables : {e}")
                    if not last_payload_ok and not _publish_positions(hub, ses, f"{ses.event['EventName']} {args.year} · {args.session} · DIRECT", args.interval, ld=ld):
                        hub.set({**skeleton_payload(msg=str(e)), "version": int(time.time() * 1000)})
                except Exception as e:  # analyse impossible sur un fichier partiel : on garde la dernière version
                    print(f"[direct] analyse impossible pour l'instant ({type(e).__name__}: {e})")
                    traceback.print_exc(limit=2)
            time.sleep(args.interval)
    finally:
        stop.set()



# --------------------------------------------------------------------------- mode automatique
_DURATION_H = {"Race": 2.6, "Sprint": 1.5, "Qualifying": 1.4, "Sprint Qualifying": 1.2, "Sprint Shootout": 1.2}
_CODE = {"Race": "R", "Sprint": "S", "Qualifying": "Q", "Sprint Qualifying": "SQ", "Sprint Shootout": "SQ"}


# ➜ Liste toutes les séances de l'année avec début/fin estimés (UTC).
def upcoming_sessions(fastf1, now: pd.Timestamp, year: int) -> list[dict]:
    """Toutes les séances (début UTC, durée estimée) de l'année, triées par date."""
    out = []
    sched = fastf1.get_event_schedule(year, include_testing=False)
    for _, ev in sched.iterrows():
        for i in range(1, 6):
            name, d = ev.get(f"Session{i}"), ev.get(f"Session{i}DateUtc")
            if not isinstance(name, str) or pd.isna(d):
                continue
            start = pd.Timestamp(d).tz_localize(None)
            out.append(dict(year=year, round=int(ev["RoundNumber"]), event=str(ev["EventName"]),
                            location=str(ev["Location"]), country=str(ev["Country"]), session=name,
                            code=_CODE.get(name, name.replace("Practice ", "FP")), start=start,
                            end=start + pd.Timedelta(hours=_DURATION_H.get(name, 1.2))))
    return sorted(out, key=lambda x: x["start"])


# ➜ Choisit la séance en cours ou imminente, sinon la prochaine à venir.
def pick_session(fastf1, now: pd.Timestamp):
    """(séance en cours ou imminente, prochaine séance). Cherche aussi dans l'année suivante."""
    lst = upcoming_sessions(fastf1, now, now.year)
    if not any(s["end"] > now for s in lst):
        try:
            lst += upcoming_sessions(fastf1, now, now.year + 1)
        except Exception:
            pass
    margin = pd.Timedelta(minutes=15)
    for s in lst:
        if s["start"] - margin <= now <= s["end"] + pd.Timedelta(minutes=20):
            return s, s
    nxt = next((s for s in lst if s["start"] > now), None)
    return None, nxt


# ➜ Prépare les infos de la prochaine séance pour l'écran d'attente.
def _next_info(s):
    return None if s is None else dict(session=s["session"], event=s["event"], location=s["location"],
                                       country=s["country"], startMs=int(s["start"].timestamp() * 1000)
                                       if s["start"].tzinfo else int(s["start"].tz_localize("UTC").timestamp() * 1000))


# ➜ Mode automatique : détecte la séance, l'enregistre, publie les données ou le compte à rebours.
def run_auto(args, hub: Hub):
    fastf1 = _enable_cache("F1_CACHE_LIVE", ".f1_cache_live", force_renew=True)
    from fastf1.livetiming.data import LiveTimingData
    stop, current, file, last_size, ok = None, None, None, -1, False
    print("[auto] recherche de la séance en cours / à venir…")
    while True:
        try:
            now = pd.Timestamp.now(tz="UTC").tz_localize(None)
            live, nxt = pick_session(fastf1, now)
            key = (live["year"], live["round"], live["session"]) if live else None
            if key != current:                       # changement de séance : on coupe l'ancien enregistrement
                if stop:
                    stop.set()
                stop, current, last_size, ok = None, key, -1, False
                if live:
                    file = str(Path(f"live_{live['year']}_R{live['round']:02d}_{live['code']}.txt").resolve())
                    stop = threading.Event()
                    threading.Thread(target=_recorder, args=(file, stop), daemon=True).start()
                    print(f"[auto] séance détectée : {live['event']} · {live['session']} → {file}")
            if not live:
                hub.set({**skeleton_payload(title="Direct", msg="Aucune séance en cours.", next_session=_next_info(nxt),
                                                 forecast=get_forecast(nxt["location"], nxt["country"]) if nxt else None),
                         "version": int(time.time())})
            else:
                size = os.path.getsize(file) if os.path.exists(file) else 0
                if size == 0 and not ok:
                    hub.set({**skeleton_payload(title=f"{live['event']} · {live['session']}",
                                                msg="Séance imminente : en attente du flux officiel…",
                                                next_session=_next_info(live),
                                                forecast=get_forecast(live["location"], live["country"])),
                         "version": int(time.time())})
                elif size != last_size and size > 0:
                    last_size, t0 = size, time.time()
                    try:
                        ses = fastf1.get_session(live["year"], live["round"], live["session"])
                        ses.load(livedata=(ld := LiveTimingData(file)), laps=True, telemetry=True, weather=True, messages=False)
                        title = f"{live['event']} {live['year']} · {live['session']} · DIRECT"
                        rd = race_from_session(ses, title, partial=True, total_laps=None, timed=live["code"] not in ("R", "S"))
                        models, pit_loss = fit_tyre_models(rd.laps), estimate_pit_loss(rd.laps)
                        _publish(hub, rd, title, models, pit_loss, 1.0, max(args.interval, time.time() - t0),
                                 get_forecast(live["location"], live["country"]))
                        ok = True
                        print(f"[auto] mis à jour : {len(rd.drivers)} pilotes, analyse en {time.time() - t0:.0f} s")
                    except RaceDataUnavailable as e:
                        print(f"[auto] en attente de données exploitables : {e}")
                        if not ok and not _publish_positions(hub, ses, f"{live['event']} {live['year']} · {live['session']} · DIRECT",
                                                             args.interval, get_forecast(live["location"], live["country"]), ld=ld):
                            hub.set({**skeleton_payload(title=f"{live['event']} · {live['session']}", msg=str(e),
                                                        next_session=_next_info(live)), "version": int(time.time())})
                    except Exception as e:
                        print(f"[auto] analyse impossible pour l'instant ({type(e).__name__}: {e})")
        except Exception as e:
            print(f"[auto] erreur : {type(e).__name__}: {e}")
        time.sleep(args.interval)


# --------------------------------------------------------------------------- CLI
# ➜ Lit les options de la ligne de commande et lance le bon mode.
def main(argv=None):
    ap = argparse.ArgumentParser(description="Serveur de données du mode direct (http://127.0.0.1:PORT/live.json)")
    ap.add_argument("--port", type=int, default=8765)
    sub = ap.add_subparsers(dest="cmd", required=True)

    a = sub.add_parser("auto", help="détecte tout seul la séance F1 en cours / prochaine (recommandé)")
    a.add_argument("--interval", type=float, default=20.0, help="secondes entre deux vérifications")

    s = sub.add_parser("simulate", help="rejouer une course passée comme si elle était en direct")
    s.add_argument("--year", type=int, required=True)
    s.add_argument("--round", type=int, required=True, help="numéro de manche")
    s.add_argument("--speed", type=float, default=1.0, help="secondes de course par seconde réelle (1 = temps réel)")
    s.add_argument("--start-min", type=float, default=10.0, help="minute de course où démarrer")
    s.add_argument("--interval", type=float, default=4.0, help="secondes réelles entre deux mises à jour")

    r = sub.add_parser("record", help="enregistrer le flux F1 réel (F1 TV requis) et le publier")
    r.add_argument("--year", type=int, required=True)
    r.add_argument("--round", type=int, required=True, help="numéro de manche")
    r.add_argument("--session", default="R", help="R (course), Q, FP1, FP2, FP3, S…")
    r.add_argument("--laps", type=int, default=None, help="nombre de tours prévus (sinon inconnu)")
    r.add_argument("--file", default="live_data.txt")
    r.add_argument("--interval", type=float, default=20.0, help="secondes entre deux analyses du fichier")

    args = ap.parse_args(argv if argv is not None else (None if len(sys.argv) > 1 else ["auto"]))
    hub = Hub()
    serve(hub, args.port)
    print(f"[serveur] données sur http://127.0.0.1:{args.port}/live.json — ouvrez le mode Direct dans l'application.")
    try:
        {"simulate": run_simulate, "record": run_record, "auto": run_auto}[args.cmd](args, hub)
    except KeyboardInterrupt:
        print("\n[arrêt]")


if __name__ == "__main__":
    main()
