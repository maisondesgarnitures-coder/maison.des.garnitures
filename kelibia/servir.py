# -*- coding: utf-8 -*-
"""Serveur de production : waitress, sur le port donne par l'hebergeur."""
import os
from waitress import serve
from app import app

if __name__ == "__main__":
    port = int(os.environ.get("PORT", "8000"))
    threads = int(os.environ.get("THREADS", "8"))
    print("Dar Kelibia ecoute sur le port %d" % port)
    serve(app, host="0.0.0.0", port=port, threads=threads)
