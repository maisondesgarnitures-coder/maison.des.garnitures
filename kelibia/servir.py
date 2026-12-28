# -*- coding: utf-8 -*-
"""Serveur de production : waitress, sur le port donne par l'hebergeur."""
import os
from waitress import serve
from app import app

if __name__ == "__main__":
    port = int(os.environ.get("PORT", "8000"))
    threads = int(os.environ.get("THREADS", "8"))
    print("Ikrilidar ecoute sur le port %d" % port)
    # Derriere le proxy de l'hebergeur : on lit les en-tetes X-Forwarded-* (hote public, https)
    serve(app, host="0.0.0.0", port=port, threads=threads,
          trusted_proxy="*", trusted_proxy_count=1, clear_untrusted_proxy_headers=True,
          trusted_proxy_headers={"x-forwarded-for", "x-forwarded-host", "x-forwarded-proto", "x-forwarded-port"})
