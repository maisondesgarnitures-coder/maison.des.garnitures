# -*- coding: utf-8 -*-
"""
Lanceur de Dar Kelibia : installe ce qui manque, demarre, ouvre le navigateur.

    python lancer.py               -> sur cet ordinateur seulement
    python lancer.py --telephone   -> aussi depuis un telephone sur le meme Wi-Fi
"""
import os
import socket
import subprocess
import sys
import threading
import time
import webbrowser

DOSSIER = os.path.abspath(os.path.dirname(__file__))
PORT = int(os.environ.get("PORT", "8000"))


def installer_si_absent(module, paquet):
    try:
        __import__(module)
    except ImportError:
        print("  Installation de %s..." % paquet)
        subprocess.call([sys.executable, "-m", "pip", "install", "--quiet", paquet])


def adresse_locale():
    """Adresse IP de cet ordinateur sur le reseau local (Wi-Fi ou cable)."""
    try:
        s = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
        s.connect(("10.255.255.255", 1))
        ip = s.getsockname()[0]
        s.close()
        return ip
    except OSError:
        return "127.0.0.1"


def ouvrir_navigateur():
    time.sleep(1.5)
    webbrowser.open("http://127.0.0.1:%d/" % PORT)


if __name__ == "__main__":
    os.chdir(DOSSIER)
    telephone = "--telephone" in sys.argv
    print("=" * 62)
    print("  Dar Kelibia - location de maisons a Kelibia")
    print("=" * 62)
    installer_si_absent("flask", "Flask==3.0.3")
    installer_si_absent("flask_sqlalchemy", "Flask-SQLAlchemy==3.1.1")
    installer_si_absent("waitress", "waitress==3.0.0")
    print("  Site      : http://127.0.0.1:%d/" % PORT)
    print("  Admin     : http://127.0.0.1:%d/admin" % PORT)
    if telephone:
        print("  Telephone : http://%s:%d/   (meme Wi-Fi que cet ordinateur)" % (adresse_locale(), PORT))
        print("              Si le telephone n'y arrive pas, autorise Python dans le pare-feu Windows.")
    print("  Compte    : admin@darkelibia.tn / ChangeMoi123!  (a changer dans Parametres)")
    print("  Arreter   : Ctrl+C dans cette fenetre")
    print("=" * 62)
    threading.Thread(target=ouvrir_navigateur, daemon=True).start()
    from waitress import serve
    from app import app
    serve(app, host="0.0.0.0" if telephone else "127.0.0.1", port=PORT, threads=6)
