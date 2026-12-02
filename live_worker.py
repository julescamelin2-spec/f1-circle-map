"""Point d'entrée du mode direct.

  python live_worker.py simulate --year 2026 --round 22          # tester avec une course passée
  python live_worker.py record   --year 2026 --round 24          # enregistrer le vrai direct (F1 TV)

Voir le README. Laissez ce script tourner pendant que vous utilisez le mode Direct de l'application.
"""
from f1.live import main

if __name__ == "__main__":
    main()
