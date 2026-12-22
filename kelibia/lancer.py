# -*- coding: utf-8 -*-
"""
Lanceur de Dar Kelibia : installe ce qui manque, demarre, ouvre le navigateur.

    python lancer.py
"""
import os
import subprocess
import sys
import threading
import time
import webbrowser

DOSSIER = os.path.abspath(os.path.dirname(__file__))
PORT = int(os.environ.get("PORT", "5000"))


def installer_si_absent(module, paquet):
    try:
        __import__(module)
    except ImportError:
        print("  Installation de %s..." % paquet)
        subprocess.call([sys.executable, "-m", "pip", "install", "--quiet", paquet])


def ouvrir_navigateur():
    time.sleep(1.5)
    webbrowser.open("http://127.0.0.1:%d/" % PORT)


if __name__ == "__main__":
    os.chdir(DOSSIER)
    print("=" * 62)
    print("  Dar Kelibia - location de maisons a Kelibia")
    print("=" * 62)
    installer_si_absent("flask", "Flask==3.0.3")
    installer_si_absent("flask_sqlalchemy", "Flask-SQLAlchemy==3.1.1")
    installer_si_absent("waitress", "waitress==3.0.0")
    print("  Site      : http://127.0.0.1:%d/" % PORT)
    print("  Admin     : http://127.0.0.1:%d/admin" % PORT)
    print("  Compte    : admin@darkelibia.tn / ChangeMoi123!  (a changer dans Parametres)")
    print("  Arreter   : Ctrl+C dans cette fenetre")
    print("=" * 62)
    threading.Thread(target=ouvrir_navigateur, daemon=True).start()
    from waitress import serve
    from app import app
    serve(app, host="127.0.0.1", port=PORT, threads=6)
