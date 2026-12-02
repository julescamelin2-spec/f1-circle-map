F1 Circle Map

Carte circulaire d'une course de F1 (replay) + projection de pit stop sous drapeau vert / VSC / SC.

Installation et lancement
bash
pip install -r requirements.txt
streamlit run app.py

Le premier chargement d'une course télécharge les données FastF1 (plusieurs minutes), puis elles sont mises en cache.

Structure
f1/track.py : XY -> progression 0..1 sur le tour -> position sur le cercle
f1/strategy.py : modèle d'usure par gomme, perte au stand, scénarios VSC/SC
f1/data.py : chargement FastF1, grille de temps, statuts piste, fenêtres de stand
app.py : interface Streamlit + Plotly
tests/test_synthetic.py : test sans réseau (python tests/test_synthetic.py)
Limites connues
Perte sous VSC/SC = facteurs fixes (NEUTRAL_FACTOR), pas mesurés.
Un seul arrêt restant, pas de trafic, pas de règle des deux gommes.
Live (OpenF1) : pas encore implémenté.
Mode direct

Dans l'application, choisir Direct (en haut à gauche), puis dans un 2ᵉ terminal (venv activé) :

Test immédiat : python live_worker.py simulate --year 2025 --round 22 --start-min 10
Vrai direct (F1 TV) : une fois python -m fastf1 auth f1tv --authenticate, puis, avant la séance, python live_worker.py record --year 2026 --round 24 (--session Q pour les qualifs).

Le script publie http://127.0.0.1:8765/live.json ; le tableau de bord le lit toutes les 4 s. Mode record expérimental : FastF1 ne supporte pas officiellement le temps réel.