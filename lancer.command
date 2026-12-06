#!/bin/bash
# Lance F1 Circle Map sur Mac/Linux : installe au premier lancement, connecte le compte F1 si besoin, ouvre l'application.
cd "$(dirname "$0")"
PY=".venv/bin/python"

# ➜ Premier lancement : crée l'environnement et installe les dépendances.
if [ ! -x "$PY" ]; then
    echo "Premier lancement : installation, patientez quelques minutes..."
    if ! command -v python3 >/dev/null 2>&1; then
        echo "Python 3 est introuvable. Installez Python 3.10 ou plus récent depuis python.org, puis relancez."
        read -p "Appuyez sur Entrée pour fermer..."
        exit 1
    fi
    python3 -m venv .venv || { read -p "Échec. Entrée pour fermer..."; exit 1; }
    "$PY" -m pip install --upgrade pip
    "$PY" -m pip install -r requirements.txt
fi

# ➜ Connexion au compte F1 : automatique au premier lancement, puis sur demande.
ASK=0
[ ! -f ".f1_connecte" ] && ASK=1
if [ "$ASK" = "0" ]; then
    echo
    read -t 5 -n 1 -p "Lancer directement [N] ou se reconnecter à F1 [C] (auto dans 5 s : N) " REP
    echo
    [ "$REP" = "C" ] || [ "$REP" = "c" ] && ASK=1
fi
if [ "$ASK" = "1" ]; then
    echo
    echo "Connexion à votre compte F1 : suivez les instructions ci-dessous."
    if "$PY" -m fastf1 auth f1tv --authenticate; then
        echo ok > .f1_connecte
    else
        echo "La connexion a échoué ou la commande n'existe pas dans cette version. L'application démarre quand même."
    fi
fi

echo
"$PY" -m streamlit run app.py
