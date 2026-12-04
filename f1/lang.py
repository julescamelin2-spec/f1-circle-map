"""Langues de l'interface : français (par défaut) et anglais.

Le texte source est en français ; pour l'anglais on remplace chaque fragment français par sa traduction.
Pour ajouter une langue : ajouter une entrée dans LANGS et un dictionnaire de traductions (voir EN).
"""
from __future__ import annotations

LANGS = {"fr": "Français", "en": "English"}

# ➜ Paires « fragment français ⟹ traduction anglaise » (une par ligne). L'apostrophe droite échappée \' est telle qu'écrite dans le code JS.
_EN_SRC = r"""
Replay circulaire & stratégie ⟹ Circular replay & strategy
Tour précédent ⟹ Previous lap
Tour suivant ⟹ Next lap
"n":"EL ⟹ "n":"FP
 · Qualifs ⟹  · Qualifying
 · Essais 1 ⟹  · Practice 1
 · Essais 2 ⟹  · Practice 2
 · Essais 3 ⟹  · Practice 3
 · Q. Sprint ⟹  · Sprint Quali
"n":"Essais" ⟹ "n":"Practice"
<span class="lbl">Tour</span> ⟹ <span class="lbl">Lap</span>
<span class="lbl">Vitesse</span> ⟹ <span class="lbl">Speed</span>
<span class="lbl">Pilote</span> ⟹ <span class="lbl">Driver</span>
<div class="ch">Météo <small id="wxs"> ⟹ <div class="ch">Weather <small id="wxs">
<div class="ch">Classement <small>· clic = suivre</small></div> ⟹ <div class="ch">Standings <small>· click = follow</small></div>
<div class="ch">Usure des pneus <small>· modèle</small></div> ⟹ <div class="ch">Tyre wear <small>· model</small></div>
· mesures sur le circuit ⟹ · measured at the track
· prévisions ⟹ · forecast
Vue : ⟹ View:
Cercle ⟹ Circle
Tracé réel ⟹ Real track
Autres : ⟹ Others:
Pilote seul ⟹ Driver only
+ voisins ⟹ + neighbours
Tous (discret) ⟹ All (subtle)
Projection : ⟹ Projection:
PISTE LIBRE ⟹ TRACK CLEAR
JAUNE ⟹ YELLOW FLAG
DRAPEAU ROUGE ⟹ RED FLAG
PILOTE SUIVI ⟹ FOLLOWED DRIVER
ARRIVÉE ⟹ FINISH
ABANDONS ( ⟹ RETIRED (
Clic = suivre ce pilote ⟹ Click = follow this driver
du leader ⟹ from the leader
Leader ⟹ Leader
Tour précédent ⟹ Previous lap
départ stand ⟹ pit lane start
départ P ⟹ start P
 · PIT ⟹  · PIT
Tour  ⟹ Lap 
Tours de  ⟹ Laps of 
 tours : <b> ⟹  laps: <b>
 tours ⟹  laps
 tour ⟹  lap
 restantes ⟹  remaining
 terminée ⟹  finished
 · drapeau à damier ⟹  · chequered flag
 · départ ⟹  · start
Qualifications terminées ⟹ Qualifying finished
Séance terminée ⟹ Session finished
EN ATTENTE ⟹ WAITING
Éliminé en  ⟹ Eliminated in 
En zone d\'élimination ⟹ In the elimination zone
Dès le tour 5 ⟹ From lap 5
Disponible à partir du tour 4. ⟹ Available from lap 4.
Disponible à partir du tour 5. ⟹ Available from lap 5.
Pilote hors course. ⟹ Driver out of the race.
Fin de course : aucun arrêt utile. ⟹ End of race: no useful stop.
Pas assez de données de rythme. ⟹ Not enough pace data.
Aucun plan valide. ⟹ No valid plan.
Aucun arrêt. ⟹ No stops.
Pas encore de temps de secteur. ⟹ No sector times yet.
Pas de modèle pour ce pneu. ⟹ No model for this tyre.
Pas de donnée ⟹ No data
 : le choix dépend d\'abord de la météo (voir l\'analyse des gommes). Le plan d\'usure reprendra quand la piste sera sèche.</div> ⟹ : the choice depends on the weather first (see the tyre analysis). The wear plan resumes once the track is dry.</div>
<div class="note">Piste  ⟹ <div class="note">Track 
<div class="ch">Analyse des gommes <small>· tour  ⟹ <div class="ch">Tyre analysis <small>· lap 
<div class="ch" style="margin-top:8px">Stratégie conseillée <small>· ⟹ <div class="ch" style="margin-top:8px">Recommended strategy <small>· 
<div class="ch" style="margin-top:8px">Si arrêt maintenant</div> ⟹ <div class="ch" style="margin-top:8px">If we pit now</div>
<div class="ch">Si arrêt maintenant <small>· estimation</small></div> ⟹ <div class="ch">If we pit now <small>· estimate</small></div>
<div class="ch" style="margin-top:6px">Arrêts réels</div> ⟹ <div class="ch" style="margin-top:6px">Actual stops</div>
<div class="ch" style="margin-top:8px">Arrêts réels <small>· voie des stands · perte</small></div> ⟹ <div class="ch" style="margin-top:8px">Actual stops <small>· pit lane · loss</small></div>
<div class="ch">Secteurs <small>· ⟹ <div class="ch">Sectors <small>· 
<table class="tt"><tr><th>Pit</th><th>Plan</th><th title="Temps perdu aux stands, trafic compris">Perdu</th><th title="Position estimée à la sortie du 1er arrêt">Sortie</th><th>Écart</th></tr> ⟹ <table class="tt"><tr><th>Pits</th><th>Plan</th><th title="Time lost in the pits, traffic included">Lost</th><th title="Estimated position leaving the pits after the 1st stop">Exit</th><th>Gap</th></tr>
<span style="color:var(--mut)">aucun</span> ⟹ <span style="color:var(--mut)">none</span>
<span class="pos2">meilleur</span> ⟹ <span class="pos2">best</span>
<span style="color:var(--mut)">réf.</span> ⟹ <span style="color:var(--mut)">ref.</span>
<table class="tt"><tr><th>Gomme</th><th title="Écart de rythme par tour vs votre pneu actuel, sans compter l\'arrêt">Rythme</th><th title="Temps gagné (+) ou perdu (−) sur le reste de la course, ARRÊT AUX STANDS INCLUS">Bilan arrêt</th><th>Avis</th></tr> ⟹ <table class="tt"><tr><th>Tyre</th><th title="Pace gap per lap vs your current tyre, not counting the stop">Pace</th><th title="Time gained (+) or lost (−) over the rest of the race, PIT STOP INCLUDED">Stop balance</th><th>Verdict</th></tr>
<table class="tt sx"><colgroup><col style="width:11%"><col style="width:21%"><col style="width:21%"><col style="width:31%"><col style="width:16%"></colgroup><tr><th>S</th><th>Dernier</th><th>Perso</th><th>Record</th><th>Écart</th></tr> ⟹ <table class="tt sx"><colgroup><col style="width:11%"><col style="width:21%"><col style="width:21%"><col style="width:31%"><col style="width:16%"></colgroup><tr><th>S</th><th>Last</th><th>Own</th><th>Record</th><th>Gap</th></tr>
<tr><td colspan="2"><b>Idéal</b></td><td> ⟹ <tr><td colspan="2"><b>Ideal</b></td><td>
</td><td colspan="3" style="color:var(--mut)">tour de rentrée / sortie / annulé</td></tr> ⟹ </td><td colspan="3" style="color:var(--mut)">in / out / deleted lap</td></tr>
<small>· les plus récents d\'abord</small></div><table class="tt"><tr><th>Tour</th><th>Temps</th><th>Gomme</th><th>vs meilleur</th></tr> ⟹ <small>· most recent first</small></div><table class="tt"><tr><th>Lap</th><th>Time</th><th>Tyre</th><th>vs best</th></tr>
</table><div class="note">Violet = meilleur de la séance · vert = meilleur du pilote.</div> ⟹ </table><div class="note">Purple = session best · green = driver’s best.</div>
<div class="note"><span class="sp">Violet</span> = record de la séance · <span class="sg">vert</span> = meilleur du pilote · Écart = meilleur du pilote − record. ★ = détient le record.</div> ⟹ <div class="note"><span class="sp">Purple</span> = session record · <span class="sg">green</span> = driver’s best · Gap = driver’s best − record. ★ = holds the record.</div>
<div class="kv"><span>Arrêts effectués</span> ⟹ <div class="kv"><span>Stops made</span>
<div class="kv"><span>Dernier tour</span> ⟹ <div class="kv"><span>Last lap</span>
<div class="kv"><span>Derrière</span> ⟹ <div class="kv"><span>Behind</span>
<div class="kv"><span>Devant</span> ⟹ <div class="kv"><span>Ahead</span>
<div class="kv"><span>Meilleur tour</span> ⟹ <div class="kv"><span>Best lap</span>
<div class="kv"><span>Piste</span> ⟹ <div class="kv"><span>Track</span>
<div class="kv"><span>Pneu</span> ⟹ <div class="kv"><span>Tyre</span>
<div class="kv"><span>Rythme (5 derniers)</span> ⟹ <div class="kv"><span>Pace (last 5)</span>
<div class="kv"><span>Temps perdu (vert)</span> ⟹ <div class="kv"><span>Time lost (green)</span>
<div class="kv"><span>Tours chronométrés</span> ⟹ <div class="kv"><span>Timed laps</span>
<div class="kv"><span>Écart au P1</span> ⟹ <div class="kv"><span>Gap to P1</span>
<div class="kv"><span>Écart au leader</span> ⟹ <div class="kv"><span>Gap to leader</span>
<div class="note">Actuel : P ⟹ <div class="note">Current: P
 appliqué (piste neutralisée) ⟹  applied (track neutralised)
 · tarif  ⟹  · rate 
<div class="wt"><small>Air</small> ⟹ <div class="wt"><small>Air</small>
<div class="wt"><small>Humidité</small> ⟹ <div class="wt"><small>Humidity</small>
<div class="wt"><small>Mesures</small><i>En attente des mesures…</i></div> ⟹ <div class="wt"><small>Readings</small><i>Waiting for measurements…</i></div>
<div class="wt"><small>Météo</small><i>Pas de données météo disponibles pour cette séance (FastF1 ne les a pas publiées ⟹ <div class="wt"><small>Weather</small><i>No weather data available for this session (FastF1 did not publish it
 et prévisions injoignables – connexion internet ? ⟹  and forecasts unreachable – internet connection?
<div class="wt"><small>Piste (10 min)</small> ⟹ <div class="wt"><small>Track (10 min)</small>
<div class="wt"><small>Piste</small> ⟹ <div class="wt"><small>Track</small>
<div class="wt"><small>Pluie</small> ⟹ <div class="wt"><small>Rain</small>
<div class="wt"><small>Vent moyen</small> ⟹ <div class="wt"><small>Avg wind</small>
<div class="wt"><small>Vent ⟹ <div class="wt"><small>Wind
<div class="wt"><small>Rafale (10 min)</small> ⟹ <div class="wt"><small>Gust (10 min)</small>
 km/h · humidité  ⟹  km/h · humidity 
 % · vent  ⟹  % · wind 
 °C · pluie  ⟹  °C · rain 
Prévision :  ⟹ Forecast: 
Prévisions météo indisponibles pour le moment ⟹ Weather forecast unavailable for now
VENT ⟹ WIND
▲ voiture ⟹ ▲ car
de face ⟹ headwind
de travers ⟹ crosswind
arrière ⟹ tailwind
orientation approx. ⟹ approx. orientation
'NNO' ⟹ 'NNW'
'ONO' ⟹ 'WNW'
'OSO' ⟹ 'WSW'
'SSO' ⟹ 'SSW'
'SO' ⟹ 'SW'
'NO' ⟹ 'NW'
,'O',' ⟹ ,'W','
↦ Retour au direct ⟹ ↦ Back to live
● EN DIRECT ⟹ ● LIVE
● Piste ⟹ ● Track
▮ Pluie ⟹ ▮ Rain
● Air ⟹ ● Air
☀ La pluie s\'arrête · piste encore humide ⟹ ☀ Rain is stopping · track still damp
🌦 <b>Pluie probable dans ~ ⟹ 🌦 <b>Rain likely in ~
🌧 <b>Attention : pluie sur le circuit</b> · piste  ⟹ 🌧 <b>Warning: rain on the track</b> · track 
âge du pneu (tours) ⟹ tyre age (laps)
.<br>Dégradation :  ⟹ .<br>Degradation: 
</b> · dégradation ≈  ⟹ </b> · degradation ≈ 
 s/tour<br>Points = vos tours réels (corrigés du carburant) ⟹  s/lap<br>Points = your actual laps (fuel-corrected)
. <span style="color:#58a6ff">Piste humide : courbes slick estompées (temps non représentatifs)</span> ⟹ . <span style="color:#58a6ff">Damp track: slick curves faded (times not representative)</span>
Adapté (forte pluie) ⟹ Suitable (heavy rain)
Adapté piste mouillée ⟹ Suitable for a wet track
Adapté piste qui sèche ⟹ Suitable for a drying track
Arrêt inutile (fin de course) ⟹ Stop pointless (end of race)
Attendre : piste encore humide. ⟹ Wait: track still damp.
Bonne idée ⟹ Good idea
Pas rentable ⟹ Not worth it
Neutre ⟹ Neutral
Pneu actuel ⟹ Current tyre
Piste mouillée : slick interdit ⟹ Wet track: no slicks
Slick possible si trajectoire sèche ⟹ Slick possible on a dry line
Trop de pluie pour la piste ⟹ Too much rain for the track
Trop tôt : piste encore humide ⟹ Too early: track still damp
Piste sèche : repasser en slick dès que possible. ⟹ Dry track: switch back to slicks as soon as possible.
Piste mouillée : passer en  ⟹ Wet track: switch to 
Piste mouillée : pneus pluie nécessaires. ⟹ Wet track: rain tyres needed.
Dernier tour : aucun arrêt possible. ⟹ Last lap: no stop possible.
Garder les  ⟹ Keep the 
 tant que la piste n\'est pas sèche. ⟹  until the track is dry.
Rester sur  ⟹ Stay on 
 (piste mouillée). ⟹  (wet track).
Rester en piste : aucun arrêt ne fait gagner du temps. ⟹ Stay out: no stop gains time.
Rester en piste pour l\'instant : un arrêt reste obligatoire (2 gommes), voir la stratégie conseillée. ⟹ Stay out for now: a stop is still mandatory (2 compounds), see the recommended strategy.
Meilleure option :  ⟹ Best option: 
 s vs rester en piste). ⟹  s vs staying out).
 % du plateau en pneus pluie ⟹  % of the field on wet tyres
pluie en cours ⟹ rain falling
pluie il y a  ⟹ rain 
piste humide, elle sèche ⟹ damp track, drying
piste mouillée ⟹ wet track
piste sèche ⟹ dry track
Piste sèche ⟹ Dry track
piste chaude  ⟹ hot track 
piste froide  ⟹ cold track 
usure forte ⟹ heavy wear
perte  ⟹ loss 
estimé : ce pneu n\'a pas roulé ⟹ estimated: this tyre has not run
Écart de rythme par tour vs votre pneu actuel, sans compter l\'arrêt ⟹ Pace gap per lap vs your current tyre, not counting the stop
Temps gagné (+) ou perdu (−) sur le reste de la course, ARRÊT AUX STANDS INCLUS ⟹ Time gained (+) or lost (−) over the rest of the race, PIT STOP INCLUDED
Temps perdu aux stands, trafic compris ⟹ Time lost in the pits, traffic included
Position estimée à la sortie du 1er arrêt ⟹ Estimated position leaving the pits after the 1st stop
Référence ⟹ Reference
Vert ⟹ Green
Pluie ⟹ Rain
Soft ⟹ Soft
Pas de connexion au flux direct ( ⟹ No connection to the live feed (
En attente des données du direct… ⟹ Waiting for live data…
PROCHAINE SÉANCE ⟹ NEXT SESSION
SÉANCE EN COURS DE DÉMARRAGE ⟹ SESSION STARTING
Fermer ⟹ Close
 (actuel) ⟹  (current)
'Non' ⟹ 'No'
OUI 🌧 ⟹ YES 🌧
'Oui' ⟹ 'Yes'
'Direct' ⟹ 'Live'
</b> à  ⟹ </b> at 
'mouillée' ⟹ 'wet'
'humide' ⟹ 'damp'
Le service de données démarre avec la page (ou lancez python live_worker.py). ⟹ The data service starts with the page (or run python live_worker.py).
</span><button title="Fermer">✕</button> ⟹ </span><button title="Close">✕</button>
'fr-FR' ⟹ 'en-GB'
"""

# ➜ Dictionnaire {français: anglais}, trié du plus long au plus court pour que les longs fragments passent avant les mots isolés.
EN = {}
for _l in _EN_SRC.strip().split("\n"):
    if " ⟹ " in _l:
        _a, _b = _l.split(" ⟹ ", 1)
        EN[_a] = _b
_ORDER = sorted(EN, key=len, reverse=True)


# ➜ Traduit un texte (page HTML, titre, message d'erreur) vers la langue demandée ; le français est renvoyé tel quel.
def localize(text: str, lang: str) -> str:
    if lang != "en" or not text:
        return text
    for k in _ORDER:
        if k in text:
            text = text.replace(k, EN[k])
    return text


# ➜ Messages de l'application (Streamlit, titres, erreurs de chargement) : texte exact français → anglais.
APP_EN = {
    "Replay circulaire & stratégie": "Circular replay & strategy",
    "Replay": "Replay", "Direct": "Live",
    "🔒 Accès au direct": "🔒 Live access",
    "Le direct est réservé aux personnes qui ont le code d'accès. Les replays restent libres.": "Live is reserved for people with the access code. Replays stay free.",
    "Code d'accès": "Access code", "Valider": "Confirm", "Rester en replay": "Stay on replay", "Code incorrect.": "Wrong code.",
    "Options avancées (test / manuel)": "Advanced options (test / manual)",
    "📡 Le direct n'est pas disponible sur ce site pour le moment. Utilisez le mode **Replay** pour revoir les séances passées.":
        "📡 Live is not available on this site right now. Use **Replay** mode to watch past sessions.",
    "Chargement du calendrier…": "Loading the calendar…",
    "Chargement de la course (premier appel : plusieurs minutes)…": "Loading the race (first call: several minutes)…",
    "Calendrier indisponible": "Calendar unavailable",
    "disputés": "completed", "cliquez pour choisir une course et une séance": "click to choose a race and a session",
    "choisissez la séance": "choose the session", "Séance": "Session", "à venir": "upcoming",
    "N° de manche": "Round no.", "Charger la course": "Load the race", "manche": "round",
    "Chargement impossible": "Could not load",
    "Choisissez un Grand Prix dans la liste ci-dessus pour le charger.": "Pick a Grand Prix from the list above to load it.",
    "séance chronométrée": "timed session", "tours": "laps", "pilotes": "drivers",
    "Saison": "Season", "Langue": "Language", "Grands Prix": "Grands Prix",
    "Essais 1": "Practice 1", "Essais 2": "Practice 2", "Essais 3": "Practice 3", "Qualifs": "Qualifying",
    "Q. Sprint": "Sprint Quali", "Course": "Race", "Sprint": "Sprint",
    "Les données de F1 sont inaccessibles depuis ce serveur : FastF1 exige désormais un compte F1 connecté (F1_USERNAME / F1_PASSWORD) et ce site n'en a pas. En local, où vous êtes connecté, ça fonctionne.":
        "F1 data is not reachable from this server: FastF1 now requires a signed-in F1 account (F1_USERNAME / F1_PASSWORD) and this site has none. Locally, where you are signed in, it works.",
    " · Qualifs": " · Qualifying", " · Essais 1": " · Practice 1", " · Essais 2": " · Practice 2", " · Essais 3": " · Practice 3",
    " · Q. Sprint": " · Sprint Quali", "date inconnue": "unknown date",
    "Tours indisponibles pour cette course": "Laps unavailable for this race",
    "Aucun tour enregistré : la course n'a pas (encore) de données de chronométrage.": "No lap recorded: the race has no timing data (yet).",
    "Pas de données de position (télémétrie) pour cette course : ": "No position data (telemetry) for this race: ",
    "elle n'est pas encore disputée, ou les données ne sont pas publiées.": "it has not been run yet, or the data is not published.",
    "Aucun tour complet pour l'instant : en attente du premier tour.": "No complete lap yet: waiting for the first lap.",
    "Pas de données de position exploitables pour cette course ": "No usable position data for this race ",
    "(non disputée, ou données de télémétrie non publiées).": "(not run yet, or telemetry data not published).",
    "Pas encore assez de données depuis le départ.": "Not enough data since the start yet.",
    "Aucun pilote avec des données de position.": "No driver with position data.",
    "Cette séance n'existe pas pour ce Grand Prix (week-end sans cette séance ?).": "This session does not exist for this Grand Prix (weekend without it?).",
    "Cette séance n'existe pas pour ce Grand Prix.": "This session does not exist for this Grand Prix.",
    "Impossible de charger cette séance": "Could not load this session",
    " : elle n'est peut-être pas encore disputée ou ses données ne sont pas publiées.": ": it may not have been run yet, or its data is not published.",
    "Si la séance a bien eu lieu, FastF1 n'est sans doute pas connecté à votre compte F1 : lancez « python -m fastf1 auth f1tv --authenticate » puis relancez.":
        "If the session did take place, FastF1 is probably not signed in to your F1 account: run “python -m fastf1 auth f1tv --authenticate” and try again.",
}
_APP_ORDER = sorted(APP_EN, key=len, reverse=True)


# ➜ Traduit un message de l'application : texte exact d'abord, sinon fragments connus (titres, messages d'erreur de data.py).
def tr(text: str, lang: str) -> str:
    if lang != "en" or not text:
        return text
    if text in APP_EN:
        return APP_EN[text]
    for k in _APP_ORDER:
        if k in text and (len(k) > 12 or k.startswith(" ·")):   # les mots courts (Course…) ne servent qu'en correspondance exacte
            text = text.replace(k, APP_EN[k])
    return localize(text, lang)
