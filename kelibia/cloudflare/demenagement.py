#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Demenagement d'Ikrilidar de l'ancien hebergeur vers Cloudflare. A lancer UNE fois sur l'ancien serveur.

Ce programme fait deux choses, et rien d'autre :

  1. tout de suite : il envoie a Cloudflare une copie de la base, des photos, des videos et des recus.
     L'ancien site continue de fonctionner pendant ce temps, rien n'y est modifie ;
  2. plus tard, quand on lui donne le signal du basculement depuis Cloudflare : il ferme l'ancien site (page
     « le site demenage »), envoie la copie finale, puis s'arrete. Sans signal dans les 24 h, il s'arrete
     sans avoir rien ferme.

Reglages (variables d'environnement) : CIBLE = adresse de transfert du Worker, CLE = cle de transfert
temporaire, APP = dossier du site (par defaut /srv/app)."""
import os
import shutil
import signal
import sqlite3
import socket
import subprocess
import sys
import tempfile
import time
import urllib.error
import urllib.parse
import urllib.request

APP = os.path.abspath(os.environ.get("APP", "/srv/app"))
CIBLE = os.environ["CIBLE"].rstrip("/")
CLE = os.environ["CLE"]
ATTENTE_MAX = int(os.environ.get("ATTENTE_MAX", str(24 * 3600)))
BASE = os.path.join(APP, "dar_kelibia.db")
DOSSIERS = [("static/img/maisons", "photos"), ("static/img/destinations", "destinations"), ("preuves", "preuves")]

lignes = []
envoyes = {}   # cle -> taille deja envoyee


def appel(methode, chemin, donnees=None, taille=None, type_contenu="application/octet-stream", delai=600):
    entetes = {"X-Cle-Migration": CLE, "User-Agent": "demenagement-ikrilidar"}
    if donnees is not None:
        entetes["Content-Type"] = type_contenu
        entetes["Content-Length"] = str(len(donnees) if taille is None else taille)
    requete = urllib.request.Request(CIBLE + chemin, data=donnees, method=methode, headers=entetes)
    try:
        with urllib.request.urlopen(requete, timeout=delai) as reponse:
            return reponse.status, reponse.read()
    except urllib.error.HTTPError as e:
        return e.code, e.read()


def note(message):
    lignes.append(time.strftime("%H:%M:%S ") + message)
    print(message, flush=True)
    try:
        appel("PUT", "/journal", "\n".join(lignes).encode("utf-8"), type_contenu="text/plain; charset=utf-8", delai=30)
    except Exception:
        pass


def processus_du_site():
    """Les processus qui font tourner l'ancien site : ceux lances depuis son dossier avec servir.py."""
    trouves = []
    for pid in os.listdir("/proc"):
        if not pid.isdigit() or int(pid) == os.getpid():
            continue
        try:
            with open("/proc/%s/cmdline" % pid, "rb") as f:
                commande = f.read().replace(b"\0", b" ").decode("utf-8", "replace")
            dossier = os.readlink("/proc/%s/cwd" % pid)
        except OSError:
            continue
        if "servir.py" in commande and os.path.abspath(dossier) == APP:
            trouves.append(int(pid))
    return trouves


def environnement(pid):
    try:
        with open("/proc/%d/environ" % pid, "rb") as f:
            paires = [p.split(b"=", 1) for p in f.read().split(b"\0") if b"=" in p]
        return {k.decode("utf-8", "replace"): v.decode("utf-8", "replace") for k, v in paires}
    except OSError:
        return {}


def cle_de_session():
    """La cle de session de l'ancien site, pour que personne ne soit deconnecte. Jamais affichee."""
    for pid in processus_du_site():
        cle = environnement(pid).get("SECRET_KEY", "").strip()
        if len(cle) >= 32:
            return cle
    try:
        with open(os.path.join(APP, ".env"), encoding="utf-8") as f:
            for ligne in f:
                if ligne.strip().startswith("SECRET_KEY="):
                    cle = ligne.split("=", 1)[1].strip().strip('"').strip("'")
                    if len(cle) >= 32:
                        return cle
    except OSError:
        pass
    try:
        with open(os.path.join(APP, ".cle_secrete"), encoding="utf-8") as f:
            cle = f.read().strip()
            if len(cle) >= 32:
                return cle
    except OSError:
        pass
    return None


def envoyer_fichier(cle, chemin, type_contenu=None):
    taille = os.path.getsize(chemin)
    if envoyes.get(cle) == taille:
        return False
    import mimetypes
    type_contenu = type_contenu or mimetypes.guess_type(chemin)[0] or "application/octet-stream"
    for essai in range(3):
        try:
            with open(chemin, "rb") as f:
                statut, reponse = appel("PUT", "/objets/" + urllib.parse.quote(cle), f, taille=taille, type_contenu=type_contenu)
        except Exception as e:
            statut, reponse = 0, str(e).encode()
        if statut == 200:
            envoyes[cle] = taille
            return True
        time.sleep(2 + essai * 3)
    raise RuntimeError("envoi refuse pour %s : %s %s" % (cle, statut, reponse[:200]))


def envoyer_les_fichiers():
    for dossier, prefixe in DOSSIERS:
        chemin_dossier = os.path.join(APP, dossier)
        if not os.path.isdir(chemin_dossier):
            continue
        nouveaux = octets = 0
        for nom in sorted(os.listdir(chemin_dossier)):
            chemin = os.path.join(chemin_dossier, nom)
            if nom.startswith(".") or not os.path.isfile(chemin):
                continue
            if envoyer_fichier(prefixe + "/" + nom, chemin):
                nouveaux += 1
                octets += os.path.getsize(chemin)
        note("%s : %d fichier(s) envoye(s), %.1f Mo" % (prefixe, nouveaux, octets / 1e6))


def envoyer_les_videos():
    """Les videos gardees dans l'ancien stockage objet : telechargees ici puis envoyees a Cloudflare."""
    connexion = sqlite3.connect(BASE, timeout=30)
    try:
        videos = connexion.execute("select video_fichier, video_url from maison where video_fichier like 'videos/%'").fetchall()
    finally:
        connexion.close()
    for cle, url in videos:
        if cle in envoyes or not (url or "").startswith("http"):
            continue
        temporaire = tempfile.NamedTemporaryFile(prefix="video-", delete=False)
        temporaire.close()
        try:
            with urllib.request.urlopen(urllib.request.Request(url, headers={"User-Agent": "demenagement-ikrilidar"}), timeout=600) as source, \
                    open(temporaire.name, "wb") as cible:
                shutil.copyfileobj(source, cible)
            envoyer_fichier(cle, temporaire.name, "video/mp4" if cle.endswith(".mp4") else None)
            note("video %s : %.1f Mo envoyes" % (cle, os.path.getsize(temporaire.name) / 1e6))
        except Exception as e:
            note("ATTENTION video %s non copiee : %s" % (cle, e))
        finally:
            os.remove(temporaire.name)


def envoyer_la_base():
    copie = tempfile.NamedTemporaryFile(prefix="base-", suffix=".db", delete=False)
    copie.close()
    try:
        source = sqlite3.connect(BASE, timeout=30)
        cible = sqlite3.connect(copie.name)
        source.backup(cible)
        source.close()
        # Sur Cloudflare, les videos sont servies par le site lui-meme, sous /media/videos/...
        cible.execute("update maison set video_url = '/media/' || video_fichier where video_fichier like 'videos/%'")
        cible.commit()
        comptes = [cible.execute("select count(*) from " + table).fetchone()[0] for table in ("maison", "utilisateur", "reservation", "photo")]
        cible.close()
        with open(copie.name, "rb") as f:
            contenu = f.read()
    finally:
        os.remove(copie.name)
    statut, reponse = appel("PUT", "/base", contenu)
    if statut != 200:
        raise RuntimeError("base refusee : %s %s" % (statut, reponse[:200]))
    note("base envoyee : %d Ko, %d maisons, %d comptes, %d reservations, %d photos" % ((len(contenu) // 1024,) + tuple(comptes)))


def copie(finale):
    note("--- copie %s ---" % ("finale" if finale else "initiale"))
    envoyer_les_fichiers()
    envoyer_les_videos()
    if not finale:
        cle = cle_de_session()
        if cle:
            statut, _ = appel("PUT", "/cle-session", cle.encode("utf-8"), type_contenu="text/plain")
            note("cle de session transmise" if statut == 200 else "ATTENTION cle de session refusee (%s)" % statut)
        else:
            note("cle de session introuvable : les personnes connectees devront se reconnecter une fois")
        for pid in processus_du_site():
            utiles = ("KAPSO_URL", "TELEGRAM_URL", "SITE_URL", "DATABASE_URL", "ADMIN_EMAIL", "STOCKAGE_JSON", "THREADS", "MODE")
            noms = sorted(k for k in environnement(pid) if k in utiles or k.startswith(("SMTP_", "AMPLE_")))
            note("reglages de l'ancien site (noms seulement) : " + (", ".join(noms) or "aucun"))
            break
    envoyer_la_base()
    note("--- copie %s terminee ---" % ("finale" if finale else "initiale"))


PAGE_FERMEE = '''import http.server, os
PAGE = ("<!doctype html><html lang=fr><meta charset=utf-8><meta name=viewport content='width=device-width,initial-scale=1'>"
        "<meta http-equiv=refresh content=20><title>Ikrilidar</title><body style='font-family:system-ui;padding:48px 24px;"
        "text-align:center;color:#1d3b53'><h1>Ikrilidar</h1><p>Le site d&eacute;m&eacute;nage. Il revient dans quelques minutes ; "
        "cette page se recharge toute seule.</p><p dir=rtl>&#1575;&#1604;&#1605;&#1608;&#1602;&#1593; &#1610;&#1606;&#1578;&#1602;&#1604;. "
        "&#1610;&#1593;&#1608;&#1583; &#1576;&#1593;&#1583; &#1583;&#1602;&#1575;&#1574;&#1602;.</p></body></html>").encode()
class Page(http.server.BaseHTTPRequestHandler):
    def repondre(self):
        self.send_response(503)
        self.send_header("Content-Type", "text/html; charset=utf-8")
        self.send_header("Content-Length", str(len(PAGE)))
        self.send_header("Retry-After", "60")
        self.send_header("Cache-Control", "no-store")
        self.end_headers()
        if self.command != "HEAD":
            self.wfile.write(PAGE)
    do_GET = do_POST = do_HEAD = do_PUT = do_DELETE = repondre
    def log_message(self, *a):
        pass
http.server.ThreadingHTTPServer(("0.0.0.0", int(os.environ.get("PORT", "3000"))), Page).serve_forever()
'''


def port_ouvert(port):
    with socket.socket() as s:
        s.settimeout(2)
        return s.connect_ex(("127.0.0.1", port)) == 0


def fermer_l_ancien_site():
    """L'ancien site ne doit plus rien enregistrer : il est remplace par une page « le site demenage »."""
    pids = processus_du_site()
    port = 3000
    for pid in pids:
        try:
            port = int(environnement(pid).get("PORT") or port)
        except ValueError:
            pass
    lanceur = os.path.join(APP, "servir.py")
    if os.path.exists(lanceur) and not os.path.exists(lanceur + ".avant-demenagement"):
        shutil.copy2(lanceur, lanceur + ".avant-demenagement")
    with open(lanceur, "w", encoding="utf-8") as f:
        f.write(PAGE_FERMEE)
    for pid in pids:
        try:
            os.kill(pid, signal.SIGTERM)
        except OSError:
            pass
    time.sleep(5)
    for pid in pids:
        try:
            os.kill(pid, signal.SIGKILL)
        except OSError:
            pass
    time.sleep(3)
    if not port_ouvert(port):   # personne ne l'a relance a notre place : on affiche la page nous-memes
        subprocess.Popen([sys.executable, lanceur], cwd=APP, env=dict(os.environ, PORT=str(port)), start_new_session=True,
                         stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        time.sleep(2)
    note("ancien site ferme (%d processus arrete(s), page d'attente %s sur le port %d)"
         % (len(pids), "affichee" if port_ouvert(port) else "NON affichee", port))


def principal():
    note("demenagement lance depuis %s" % APP)
    copie(finale=False)
    debut = time.time()
    while time.time() - debut < ATTENTE_MAX:
        try:
            statut, _ = appel("GET", "/bascule", delai=30)
        except Exception:
            statut = 0
        if statut == 200:
            note("signal de basculement recu")
            fermer_l_ancien_site()
            copie(finale=True)
            note("FIN : tout est sur Cloudflare")
            return
        time.sleep(10)
    note("aucun signal de basculement en %d h : arret sans rien fermer" % (ATTENTE_MAX // 3600))


if __name__ == "__main__":
    try:
        principal()
    except Exception as e:
        note("ECHEC : %s" % e)
        raise
