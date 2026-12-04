"""Application Streamlit : tableau de bord F1 (cercle animé + stratégie), tout synchronisé.

Lancer :  streamlit run app.py
Streamlit ne sert qu'à choisir et charger la course ; tout le reste (animation, pilote suivi,
projection de pit stop, analyse par gomme, secteurs) tourne dans le navigateur (f1/anim.py).
"""
import hmac
import os

import streamlit as st
import streamlit.components.v1 as components

from f1.anim import build_html, build_live_html
from f1.i18n import tr
from f1.data import SESSION_FR, RaceDataUnavailable, list_events, load_race
from f1.strategy import estimate_pit_loss, fit_tyre_models

_lang = "en" if st.session_state.get("lang_sel") == "EN" else "fr"   # ➜ langue choisie (FR par défaut)


# ➜ Traduit un texte de l'interface dans la langue choisie.
def T(text: str) -> str:
    return tr(text, _lang)


st.set_page_config(page_title="F1 Circle Map", page_icon="🏎️", layout="wide", initial_sidebar_state="collapsed")
st.markdown("""
<style>
.block-container{padding:4.2rem 2.5rem 2rem;max-width:1560px}
[data-testid="stSidebar"],[data-testid="stSidebarCollapsedControl"],[data-testid="collapsedControl"]{display:none}
[data-testid="stSidebar"]{background:#12151b;border-right:1px solid #232933}
.brand{font-size:25px;font-weight:800;letter-spacing:.4px;margin:0;line-height:1.1}
.brand span{color:#e5484d}
.sub{color:#7d8696;font-size:12.5px;margin:2px 0 14px}
.lbl{color:#7d8696;font-size:11px;font-weight:700;text-transform:uppercase;letter-spacing:.8px;margin:12px 0 6px}
/* liste de courses : cartes cliquables */
.st-key-racelist .stButton{margin:0 0 5px}
.st-key-racelist .stButton button{width:100%;justify-content:flex-start;text-align:left;border-radius:10px;
 padding:.5rem .75rem;font-size:13.5px;font-weight:600;background:#171b23;border:1px solid #232933;color:#d7dce5;
 transition:all .12s}
.st-key-racelist .stButton button:hover:not(:disabled){border-color:#f5c542;background:#1d222c;color:#fff}
.st-key-racelist .stButton button:disabled{opacity:.38}
.st-key-racelist button[kind="primary"],.st-key-racelist [data-testid="stBaseButton-primary"]{
 background:linear-gradient(90deg,rgba(245,197,66,.20),rgba(245,197,66,.05));border:1px solid #f5c542;color:#f5c542}
.st-key-racelist,.st-key-racelist [data-testid="stElementContainer"],.st-key-racelist .stButton{width:100% !important}
.st-key-racelist .stButton button{width:100% !important;box-sizing:border-box;height:44px;min-height:44px;padding-left:44px;position:relative}
.st-key-racelist .stButton button>div,.st-key-racelist .stButton button [data-testid="stMarkdownContainer"]{justify-content:flex-start !important;text-align:left !important;width:100%}
.st-key-racelist .stButton button p{text-align:left !important;white-space:nowrap;overflow:hidden;text-overflow:ellipsis;margin:0}
.st-key-racelist .stButton button::before{content:"";position:absolute;left:12px;top:50%;width:22px;height:15px;
 margin-top:-7px;border-radius:2px;background-size:cover;background-position:center;background-color:#2a303b}
[class*="st-key-sess_"]{background:#1b2230;border:1px solid #f5c542;border-radius:10px;padding:6px 14px 10px;margin:2px 0 10px}
[class*="st-key-sess_"] .lbl{margin:6px 0 4px;color:#f5c542}
.race-card{margin:0 0 10px;background:#171b23;border:1px solid #232933;border-left:3px solid #3fb950;border-radius:10px;
 padding:10px 12px;margin-top:12px;font-size:13px;line-height:1.5}
.race-card b{font-size:14px}
</style>
""", unsafe_allow_html=True)

# pays -> code ISO2 (drapeaux)
_ISO = {"Australia": "AU", "China": "CN", "Japan": "JP", "Bahrain": "BH", "Saudi Arabia": "SA", "United States": "US",
        "USA": "US", "Italy": "IT", "Monaco": "MC", "Canada": "CA", "Spain": "ES", "Austria": "AT",
        "United Kingdom": "GB", "UK": "GB", "Great Britain": "GB", "Hungary": "HU", "Belgium": "BE",
        "Netherlands": "NL", "Azerbaijan": "AZ", "Singapore": "SG", "Mexico": "MX", "Brazil": "BR", "Qatar": "QA",
        "United Arab Emirates": "AE", "UAE": "AE", "Portugal": "PT", "France": "FR", "Germany": "DE", "Turkey": "TR",
        "Russia": "RU", "Malaysia": "MY", "Korea": "KR", "South Korea": "KR", "India": "IN", "Vietnam": "VN",
        "Argentina": "AR", "South Africa": "ZA", "Sweden": "SE", "Switzerland": "CH", "Morocco": "MA"}


# ➜ CSS qui affiche le drapeau (image) d'un pays sur le bouton d'une course.
def flag_css(year: int, rnd: int, country: str) -> str:
    """Drapeau en image (flagcdn.com) : les emojis drapeaux ne s'affichent pas sous Windows."""
    iso = _ISO.get(country)
    if not iso:
        return ""
    return (f'.st-key-race_{year}_{rnd} button::before{{background-image:url("https://flagcdn.com/w40/'
            f'{iso.lower()}.png")}}')


# ➜ Démarre (ou remplace) en arrière-plan le service qui fournit les données du direct.
# ➜ Séance à ouvrir par défaut quand on clique sur un Grand Prix : la course si elle a eu lieu, sinon la dernière séance disputée.
def default_session(sessions) -> str | None:
    done = [s for s in sessions if s["started"]]
    if not done:
        return None
    race = [s for s in done if s["name"] == "Race"]
    return (race or done)[-1]["name"]


@st.cache_resource
def ensure_worker():
    """Lance live_worker.py (mode auto) en arrière-plan s'il ne tourne pas déjà sur le port 8765."""
    import socket
    import subprocess
    import sys
    from pathlib import Path
    import json
    import time
    import urllib.request
    with socket.socket() as s:
        busy = s.connect_ex(("127.0.0.1", 8765)) == 0
    if busy:
        try:
            ver = json.loads(urllib.request.urlopen("http://127.0.0.1:8765/live.json", timeout=3).read()).get("worker", 0)
        except Exception:
            ver = 0
        if ver >= 3:
            return "externe"           # service à jour déjà lancé (par exemple en mode simulation)
        try:
            urllib.request.urlopen("http://127.0.0.1:8765/shutdown", timeout=3)   # ancien service : on le remplace
        except Exception:
            pass
        time.sleep(1.5)
    import atexit
    p = subprocess.Popen([sys.executable, str(Path(__file__).with_name("live_worker.py")), "auto"],
                         cwd=str(Path(__file__).parent))
    atexit.register(p.terminate)   # s'arrête avec Streamlit
    return p


# ➜ Récupère le calendrier d'une saison (mis en cache pour ne pas le recharger).
@st.cache_data(show_spinner=tr("Chargement du calendrier…", _lang))
def get_events(year):
    return list_events(year)


# ➜ Charge une course complète depuis FastF1 (mis en cache, long la 1re fois).
@st.cache_data(show_spinner=tr("Chargement de la course (premier appel : plusieurs minutes)…", _lang))
def get_race(year, rnd, session, v=5):
    return load_race(year, rnd, session=session)  # lève RaceDataUnavailable si pas de télémétrie (course en cours, pas encore publiée…)


# ➜ Calcule le modèle d'usure des pneus et la perte d'un arrêt pour la course chargée.
@st.cache_data
def get_models(_rd, key):
    return fit_tyre_models(_rd.laps), estimate_pit_loss(_rd.laps)


# ➜ Fabrique la page HTML du tableau de bord (données + animation) pour la course.
@st.cache_data
def get_html(_rd, key, pit_loss, _models, lang="fr"):
    return build_html(_rd, None, pit_loss, _models, lang=lang)


# ---------------- En-tête : mode + saison, puis liste des courses repliable (la page garde toute sa largeur) ----------------
top = st.container()
hc1, hc2, hc3, hc4 = top.columns([3, 2, 2, 1])
hc4.radio("Langue", ["FR", "EN"], horizontal=True, label_visibility="collapsed", key="lang_sel")
hc1.markdown('<div class="brand">🏎️ F1 <span>Circle</span> Map</div><div class="sub">' + T("Replay circulaire & stratégie") + '</div>',
             unsafe_allow_html=True)
# ➜ Code d'accès au direct (secret DIRECT_CODE ou variable F1_DIRECT_CODE) : s'il n'existe pas, le direct est libre.
def _direct_code() -> str:
    code = os.environ.get("F1_DIRECT_CODE", "")
    try:
        code = code or str(st.secrets.get("DIRECT_CODE", ""))
    except Exception:
        pass
    return code


# ➜ Pop-up « code d'accès » : valider ouvre le direct, annuler laisse en replay (le pop-up revient au prochain clic sur Direct).
@st.dialog(tr("🔒 Accès au direct", _lang))
def code_dialog():
    st.write(T("Le direct est réservé aux personnes qui ont le code d'accès. Les replays restent libres."))
    typed = st.text_input(T("Code d'accès"), type="password", key="code_typed")
    c1, c2 = st.columns(2)
    if c1.button(T("Valider"), type="primary", use_container_width=True):
        if hmac.compare_digest(typed.encode(), _direct_code().encode()):
            st.session_state.unlocked = True
            st.session_state.goto_direct = True
            st.rerun()
        else:
            st.error(T("Code incorrect."))
    if c2.button(T("Rester en replay"), use_container_width=True):
        st.rerun()


# ➜ Quand on clique sur « Direct » sans avoir le code : on ouvre le pop-up et on reste sur Replay.
def _on_mode_change():
    if st.session_state.get("mode") == "Direct" and _direct_code() and not st.session_state.get("unlocked"):
        st.session_state.ask_code = True
        st.session_state.mode = "Replay"


if st.session_state.pop("goto_direct", False):
    st.session_state.mode = "Direct"
mode = hc2.radio("Mode", ["Replay", "Direct"], format_func=T, horizontal=True, label_visibility="collapsed", key="mode", on_change=_on_mode_change)
if st.session_state.pop("ask_code", False):
    code_dialog()
if mode == "Direct":
    # ➜ Adresse publique du service de direct (ex. tunnel Cloudflare vers votre PC) : secret Streamlit LIVE_URL ou variable F1_LIVE_URL.
    live_url = os.environ.get("F1_LIVE_URL", "")
    try:
        live_url = live_url or str(st.secrets.get("LIVE_URL", ""))
    except Exception:
        pass
    try:
        host = str(st.context.headers.get("Host", ""))
    except Exception:
        host = "localhost"
    is_local = host.startswith(("localhost", "127.0.0.1"))
    if live_url:
        components.html(build_live_html(live_url.rstrip("/") + "/live.json", lang=_lang), height=1500, scrolling=True)
    elif is_local:
        ensure_worker()
        with top.expander(T("Options avancées (test / manuel)")):
            st.markdown("""
Le service de données démarre tout seul : il détecte la séance en cours (essais, qualifs, sprint, course)
ou affiche la prochaine avec un compte à rebours. Pour **tester** avec une course passée, arrêtez l'application,
puis dans un terminal : `python live_worker.py simulate --year 2025 --round 22 --start-min 10`
(l'application utilisera ce service tant qu'il tourne). Vrai direct : `python -m fastf1 auth f1tv --authenticate` une fois.
""")
        components.html(build_live_html("http://127.0.0.1:8765/live.json", lang=_lang), height=1500, scrolling=True)
    else:
        st.info(T("📡 Le direct n'est pas disponible sur ce site pour le moment. Utilisez le mode **Replay** pour revoir les séances passées."))
    st.stop()

year = hc3.selectbox(T("Saison"), list(range(2026, 2017, -1)), key="year", label_visibility="collapsed")

try:
    events = get_events(int(year))
except Exception as e:  # réseau coupé, calendrier indisponible…
    events = []
    top.warning(f"{T('Calendrier indisponible')} ({type(e).__name__}).")

loaded = st.session_state.get("loaded")
if events:
    n_done = sum(1 for e in events if not e[3])
    sel = st.session_state.get("sel")                      # Grand Prix cliqué (année, manche) : ses séances s'affichent sous la grille
    exp = top.expander(f"🏁 {T('Grands Prix')} {year} · {n_done} {T('disputés')} — {T('cliquez pour choisir une course et une séance')}",
                       expanded=st.session_state.get("open", True))
    box = exp.container(key="racelist")
    css = "".join(flag_css(int(year), e[0], e[4]) for e in events)
    st.markdown(f"<style>{css}</style>", unsafe_allow_html=True)
    # grille de 4 courses par ligne ; les séances du GP cliqué s'affichent juste sous SA ligne (visibles sans descendre)
    for r0 in range(0, len(events), 4):
        row = events[r0:r0 + 4]
        cols = box.columns(4)
        for n, (rnd, name, date, future, country, sessions, circuit) in enumerate(row):
            short = name.replace(" Grand Prix", "")
            label = f"R{rnd:02d} · {short}  —  {date[:5]}"
            done = [s for s in sessions if s["started"]]         # séances réellement disputées (sprint ou non, selon le week-end)
            is_sel = sel == (int(year), rnd)
            if cols[n].button(label, key=f"race_{year}_{rnd}", help=f"{name} · {circuit} · {date}" + ("" if done else " · " + T("à venir")),
                              disabled=not done, type="primary" if is_sel else "secondary", use_container_width=True):
                st.session_state.sel = (int(year), rnd)
                st.session_state.open = True
                st.session_state.selcnt = st.session_state.get("selcnt", 0) + 1   # remet les boutons de séance à zéro
                st.rerun()
        cur_ev = next((e for e in row if sel == (int(year), e[0])), None)
        if cur_ev:
            rnd, name, date, future, country, sessions, circuit = cur_ev
            done = [s for s in sessions if s["started"]]
            if done:
                labels = [T(s["label"]) for s in done]
                by_label = {T(s["label"]): s["name"] for s in done}
                cur = loaded if (loaded is not None and loaded[:2] == (int(year), rnd)) else None
                cur_label = T(SESSION_FR.get(cur[2], cur[2])) if cur else None
                with box.container(key=f"sess_{year}_{rnd}"):
                    st.markdown(f'<div class="lbl">▶ {name} · {circuit} — {T("choisissez la séance")}</div>', unsafe_allow_html=True)
                    picked = st.pills(T("Séance"), labels, selection_mode="single", default=cur_label if cur_label in labels else None,
                                      key=f"pills_{year}_{rnd}_{st.session_state.get('selcnt', 0)}_{_lang}", label_visibility="collapsed")
                    nxt = next((s for s in sessions if not s["started"]), None)
                    if nxt:
                        st.caption(f"{T('à venir').capitalize()} : {T(nxt['label'])}")
                if picked is not None and (loaded is None or (int(year), rnd, by_label[picked]) != loaded) \
                        and "pending" not in st.session_state and st.session_state.get("failed") != (int(year), rnd, by_label[picked]):
                    st.session_state.pending = (int(year), rnd, by_label[picked])
else:
    rnd_manual = top.number_input(T("N° de manche"), 1, 30, 1)
    if top.button(T("Charger la course")):
        st.session_state.pending = (int(year), int(rnd_manual), "Race")

# chargement dans la zone principale (le spinner s'y affiche), puis rafraîchissement de la liste
pending = st.session_state.pop("pending", None)
if pending:
    try:
        st.session_state.rd = get_race(*pending)
        st.session_state.loaded = pending
        st.session_state.failed = None
        st.session_state.open = False       # liste repliée : le tableau de bord prend toute la largeur
        ok = True
    except RaceDataUnavailable as e:   # la course précédente reste affichée
        st.session_state.failed = pending
        st.error(f"{T(SESSION_FR.get(pending[2], pending[2]))} · {pending[0]} {T('manche')} {pending[1]} : {T(str(e))}")
    except Exception as e:
        st.error(f"{T('Chargement impossible')} ({type(e).__name__}) : {T(str(e))}")
    else:
        st.rerun()

rd = st.session_state.get("rd")
if rd is None:
    st.title("🏎️ F1 Circle Map")
    st.info(T("Choisissez un Grand Prix dans la liste ci-dessus pour le charger."))
    st.stop()

top.markdown(
    f'<div class="race-card">✅ <b>{T(rd.title)}</b> · {(T('séance chronométrée') if rd.timed else str(rd.total_laps) + ' ' + T('tours'))} · {len(rd.drivers)} {T('pilotes')}</div>',
    unsafe_allow_html=True)

models, pit_loss = get_models(rd, rd.title)

# ---------------- Tableau de bord (navigateur) ----------------
components.html(get_html(rd, rd.title, round(pit_loss, 2), models, _lang), height=1500, scrolling=True)
