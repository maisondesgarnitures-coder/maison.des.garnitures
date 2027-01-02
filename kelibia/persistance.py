# -*- coding: utf-8 -*-
"""Garde durable des donnees quand le site tourne dans un conteneur Cloudflare.

Le disque d'un conteneur est efface a chaque redemarrage. Ce module garde donc hors du conteneur, par une
« passerelle » tenue par le Worker Cloudflare (voir cloudflare/worker.js), tout ce qui doit durer :

  - la base SQLite : rechargee au demarrage, puis renvoyee apres chaque requete qui l'a modifiee ;
  - les fichiers envoyes par les gens (photos des maisons, photos des destinations, recus de paiement).

Actif seulement si la variable PASSERELLE_URL est posee (c'est le Worker qui la pose). Sans elle, sur un PC ou
un serveur a disque durable, ce module ne fait rien du tout."""
import hashlib
import http.client
import mimetypes
import os
import signal
import sqlite3
import sys
import tempfile
import threading
import time
from urllib.parse import quote, urlparse

URL = (os.environ.get("PASSERELLE_URL") or "").strip().rstrip("/")
ENTETE_SQLITE = b"SQLite format 3\x00"

_verrou = threading.Lock()
_base = None            # chemin du fichier SQLite
_generation = 0         # numero de la version de la base gardee par la passerelle
_empreinte = ""         # empreinte de la derniere version envoyee
_etat_disque = None     # (date, taille) du fichier au dernier controle
_dossiers = []          # [(dossier absolu, prefixe de cle)]


def actif():
    return bool(URL)


def journal(message):
    print("[persistance] " + message, file=sys.stderr, flush=True)


def _requete(methode, chemin, corps=None, entetes=None, delai=120):
    """-> (statut, entetes de la reponse en minuscules, contenu)."""
    u = urlparse(URL)
    cnx = http.client.HTTPConnection(u.netloc, timeout=delai)
    try:
        cnx.request(methode, (u.path or "") + chemin, body=corps, headers=entetes or {})
        rep = cnx.getresponse()
        return rep.status, {k.lower(): v for k, v in rep.getheaders()}, rep.read()
    finally:
        cnx.close()


# --- La base ---------------------------------------------------------------------------------------------

def preparer(chemin_base):
    """A appeler avant la premiere ouverture de la base : recharge la derniere version gardee.
    Sans base gardee, on refuse de demarrer : mieux vaut un site arrete qu'un site reparti de zero."""
    global _base, _generation, _empreinte, _etat_disque
    if not actif() or not chemin_base:
        return
    _base = chemin_base
    dernier = None
    for essai in range(8):
        try:
            statut, entetes, contenu = _requete("GET", "/base")
        except OSError as e:
            dernier = "passerelle injoignable : %s" % e
            time.sleep(1 + essai)
            continue
        if statut == 200 and contenu.startswith(ENTETE_SQLITE):
            for reste in ("", "-wal", "-shm", "-journal"):
                try:
                    os.remove(chemin_base + reste)
                except OSError:
                    pass
            with open(chemin_base + ".recu", "wb") as f:
                f.write(contenu)
            os.replace(chemin_base + ".recu", chemin_base)
            _generation = int(entetes.get("x-generation") or 0)
            _empreinte = hashlib.sha256(contenu).hexdigest()
            _etat_disque = _etat()
            journal("base rechargee : %d octets, version %d" % (len(contenu), _generation))
            return
        if statut == 404 and os.environ.get("BASE_VIDE_PERMISE") == "1":
            journal("aucune base gardee : depart d'une base neuve (BASE_VIDE_PERMISE=1)")
            return
        dernier = "reponse %s de la passerelle" % statut
        if statut == 404:
            break   # la passerelle repond, mais ne garde aucune base : inutile d'insister
        time.sleep(1 + essai)
    raise SystemExit("[persistance] impossible de recharger la base (%s) : arret." % dernier)


def _etat():
    etat = []
    for reste in ("", "-wal"):
        try:
            s = os.stat(_base + reste)
            etat.append((s.st_mtime_ns, s.st_size))
        except OSError:
            etat.append(None)
    return tuple(etat)


def sauvegarder(force=False):
    """Envoie la base a la passerelle si elle a change depuis le dernier envoi. Renvoie True si tout est a jour."""
    global _generation, _empreinte, _etat_disque
    if not actif() or not _base:
        return True
    with _verrou:
        etat = _etat()
        if etat == _etat_disque and not force:
            return True
        copie = tempfile.NamedTemporaryFile(prefix="base-", suffix=".db", delete=False)
        copie.close()
        try:
            source = sqlite3.connect(_base, timeout=30)
            cible = sqlite3.connect(copie.name)
            try:
                source.backup(cible)   # copie coherente, meme si une autre requete ecrit au meme moment
            finally:
                cible.close()
                source.close()
            with open(copie.name, "rb") as f:
                contenu = f.read()
        except (sqlite3.Error, OSError) as e:
            journal("copie de la base impossible : %s" % e)
            return False
        finally:
            try:
                os.remove(copie.name)
            except OSError:
                pass
        empreinte = hashlib.sha256(contenu).hexdigest()
        if empreinte == _empreinte:
            _etat_disque = etat
            return True
        try:
            statut, entetes, reponse = _requete("PUT", "/base", corps=contenu, entetes={
                "Content-Type": "application/octet-stream", "Content-Length": str(len(contenu)),
                "X-Generation-Precedente": str(_generation)})
        except OSError as e:
            journal("envoi de la base impossible : %s" % e)
            return False
        if statut == 200:
            _generation = int(entetes.get("x-generation") or (_generation + 1))
            _empreinte, _etat_disque = empreinte, etat
            return True
        if statut == 409:
            # Une version plus recente existe deja ailleurs (base restauree a la main, par exemple) :
            # ce conteneur n'est plus a jour. Il s'arrete ; le Worker le relance sur la bonne version.
            journal("la passerelle garde une version plus recente que la mienne : arret pour repartir dessus.")
            os._exit(3)
        journal("envoi de la base refuse : %s %s" % (statut, reponse[:200]))
        return False


def _veilleur():
    """Les ecritures faites hors d'une requete (minuteries, fils d'arriere-plan) sont envoyees elles aussi."""
    while True:
        time.sleep(3)
        try:
            sauvegarder()
        except Exception as e:  # ne jamais laisser mourir le veilleur
            journal("veilleur : %s" % e)


def _arret(*_):
    try:
        sauvegarder()
    finally:
        os._exit(0)


def installer(app):
    """Branche l'envoi apres chaque requete, le veilleur d'arriere-plan et l'envoi final a l'arret."""
    if not actif() or not _base:
        return

    @app.after_request
    def envoyer_la_base(reponse):
        try:
            sauvegarder()
        except Exception as e:
            journal("apres requete : %s" % e)
        return reponse

    threading.Thread(target=_veilleur, name="persistance", daemon=True).start()
    try:
        signal.signal(signal.SIGTERM, _arret)
    except ValueError:   # pas dans le fil principal : tant pis, le veilleur suffit
        pass


# --- Les fichiers ----------------------------------------------------------------------------------------

def declarer_dossier(dossier, prefixe):
    """Les fichiers de ce dossier sont gardes par la passerelle sous « prefixe/nom »."""
    _dossiers.append((os.path.abspath(dossier), prefixe.strip("/")))


def cle_de(chemin):
    chemin = os.path.abspath(chemin)
    for dossier, prefixe in _dossiers:
        if chemin.startswith(dossier + os.sep):
            return prefixe + "/" + chemin[len(dossier) + 1:].replace(os.sep, "/")
    return None


def deposer(cle, chemin, type_mime=None):
    """Envoie un fichier local sous la cle donnee. Leve une exception si la passerelle refuse."""
    type_mime = type_mime or mimetypes.guess_type(chemin)[0] or "application/octet-stream"
    dernier = None
    for essai in range(3):
        try:
            with open(chemin, "rb") as f:
                statut, _, reponse = _requete("PUT", "/objets/" + quote(cle), corps=f, delai=900, entetes={
                    "Content-Type": type_mime, "Content-Length": str(os.path.getsize(chemin))})
        except OSError as e:
            dernier = str(e)
        else:
            if statut in (200, 201, 204):
                return True
            dernier = "%s %s" % (statut, reponse[:200])
        time.sleep(1 + essai)
    raise RuntimeError("fichier non garde (%s) : %s" % (cle, dernier))


def retirer(cle):
    try:
        statut, _, _ = _requete("DELETE", "/objets/" + quote(cle))
        return statut in (200, 204, 404)
    except OSError:
        return False


def garder(chemin):
    """A appeler juste apres avoir ecrit un fichier envoye par quelqu'un : il est confie a la passerelle."""
    if not actif():
        return
    cle = cle_de(chemin)
    if cle:
        deposer(cle, chemin)


def effacer(chemin):
    """Efface un fichier, sur le disque et chez la passerelle. Ne leve jamais d'exception."""
    try:
        os.remove(chemin)
    except OSError:
        pass
    if actif():
        cle = cle_de(chemin)
        if cle:
            retirer(cle)


def rapatrier(chemin):
    """S'assure que le fichier est sur le disque (il a pu etre envoye avant le dernier redemarrage)."""
    if os.path.exists(chemin) or not actif():
        return os.path.exists(chemin)
    cle = cle_de(chemin)
    if not cle:
        return False
    try:
        statut, _, contenu = _requete("GET", "/objets/" + quote(cle))
    except OSError:
        return False
    if statut != 200:
        return False
    os.makedirs(os.path.dirname(chemin), exist_ok=True)
    with open(chemin, "wb") as f:
        f.write(contenu)
    return True


# --- Les e-mails -----------------------------------------------------------------------------------------

def courriel_possible():
    """Le Worker sait-il envoyer des e-mails ? (il pose COURRIEL_PASSERELLE=1 quand son service e-mail est branche)"""
    return actif() and os.environ.get("COURRIEL_PASSERELLE") == "1"


def courriel(destinataire, sujet, corps):
    import json
    charge = json.dumps({"a": destinataire, "sujet": sujet, "texte": corps}).encode()
    try:
        statut, _, _ = _requete("POST", "/courriel", corps=charge, delai=30, entetes={
            "Content-Type": "application/json", "Content-Length": str(len(charge))})
    except OSError:
        return False
    return statut == 200
