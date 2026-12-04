<<<<<<< HEAD
@echo off
REM Lance F1 Circle Map : installe au premier lancement, connecte le compte F1 si besoin, ouvre l'application.
cd /d "%~dp0"
set PY=".venv\Scripts\python.exe"

if not exist ".venv\Scripts\python.exe" (
    echo Premier lancement : installation, patientez quelques minutes...
    python -m venv .venv
    if errorlevel 1 (
        echo Python est introuvable. Installez Python 3.10 ou plus recent depuis python.org en cochant "Add Python to PATH".
        pause
        exit /b 1
    )
    %PY% -m pip install --upgrade pip
    %PY% -m pip install -r requirements.txt
)

REM --- Connexion au compte F1 : automatique au premier lancement, puis sur demande ---
set ASK=0
if not exist ".f1_connecte" set ASK=1
if "%ASK%"=="0" (
    echo.
    choice /c NC /t 5 /d N /m "Lancer directement [N] ou se reconnecter a F1 [C] (auto dans 5 s : N)"
    if errorlevel 2 set ASK=1
)
if "%ASK%"=="1" (
    echo.
    echo Connexion a votre compte F1 : suivez les instructions ci-dessous.
    %PY% -m fastf1 auth f1tv --authenticate
    if errorlevel 1 (
        echo.
        echo La connexion a echoue ou la commande n'existe pas dans cette version. L'application demarre quand meme.
        echo Pour voir les options : %PY% -m fastf1 auth --help
    ) else (
        echo ok> ".f1_connecte"
    )
)

echo.
%PY% -m streamlit run app.py
pause
=======
@echo off
REM Lance F1 Circle Map : installe au premier lancement, connecte le compte F1 si besoin, ouvre l'application.
cd /d "%~dp0"
set PY=".venv\Scripts\python.exe"

if not exist ".venv\Scripts\python.exe" (
    echo Premier lancement : installation, patientez quelques minutes...
    python -m venv .venv
    if errorlevel 1 (
        echo Python est introuvable. Installez Python 3.10 ou plus recent depuis python.org en cochant "Add Python to PATH".
        pause
        exit /b 1
    )
    %PY% -m pip install --upgrade pip
    %PY% -m pip install -r requirements.txt
)

REM --- Connexion au compte F1 : automatique au premier lancement, puis sur demande ---
set ASK=0
if not exist ".f1_connecte" set ASK=1
if "%ASK%"=="0" (
    echo.
    choice /c NC /t 5 /d N /m "Lancer directement [N] ou se reconnecter a F1 [C] (auto dans 5 s : N)"
    if errorlevel 2 set ASK=1
)
if "%ASK%"=="1" (
    echo.
    echo Connexion a votre compte F1 : suivez les instructions ci-dessous.
    %PY% -m fastf1 auth f1tv --authenticate
    if errorlevel 1 (
        echo.
        echo La connexion a echoue ou la commande n'existe pas dans cette version. L'application demarre quand meme.
        echo Pour voir les options : %PY% -m fastf1 auth --help
    ) else (
        echo ok> ".f1_connecte"
    )
)

echo.
%PY% -m streamlit run app.py
pause
>>>>>>> 6f67bba (stratégie + cercle)
