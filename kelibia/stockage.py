# -*- coding: utf-8 -*-
"""Stockage des gros fichiers (videos des maisons) dans un espace objet compatible S3.

Reglage : un fichier `.stockage.json` a cote de app.py (jamais versionne) :
  {"endpoint": "https://s3...", "bucket": "...", "region": "auto",
   "access_key": "...", "secret_key": "...", "url_publique": "https://....cdn...."}
Sans ce fichier, les videos sont simplement gardees sur le disque, dans static/img/maisons/.
Dans un conteneur Cloudflare (variable PASSERELLE_URL, voir persistance.py), pas besoin de ce fichier :
les videos passent par la passerelle du Worker et sont servies par le site lui-meme, sous /media/.
Aucune dependance : la signature AWS v4 est calculee ici (une vingtaine de lignes)."""
import datetime
import hashlib
import hmac
import http.client
import json
import os
import ssl
from urllib.parse import quote, urlparse

import persistance

BASE_DIR = os.path.dirname(os.path.abspath(__file__))
_config = None


def config():
    global _config
    if _config is None:
        chemin = os.environ.get("STOCKAGE_JSON") or os.path.join(BASE_DIR, ".stockage.json")
        try:
            with open(chemin, encoding="utf-8") as f:
                _config = json.load(f)
        except (OSError, ValueError):
            _config = {}
    return _config


def actif():
    if persistance.actif():
        return True
    c = config()
    return bool(c.get("endpoint") and c.get("bucket") and c.get("access_key") and c.get("secret_key") and c.get("url_publique"))


def url_publique(cle):
    if persistance.actif():
        return "/media/" + quote(cle)
    return config()["url_publique"].rstrip("/") + "/" + quote(cle)


def _signer(cle_secrete, date_courte, region, service):
    k = hmac.new(("AWS4" + cle_secrete).encode(), date_courte.encode(), hashlib.sha256).digest()
    for part in (region, service, "aws4_request"):
        k = hmac.new(k, part.encode(), hashlib.sha256).digest()
    return k


def _requete(methode, cle, corps=None, taille=0, type_contenu=None):
    """Envoie une requete S3 signee (SigV4, charge non hachee) et renvoie (statut, corps_reponse)."""
    c = config()
    u = urlparse(c["endpoint"])
    hote = u.netloc
    chemin = "/" + quote(c["bucket"]) + "/" + quote(cle)
    maintenant = datetime.datetime.now(datetime.timezone.utc)
    horodatage, date_courte = maintenant.strftime("%Y%m%dT%H%M%SZ"), maintenant.strftime("%Y%m%d")
    region = c.get("region") or "auto"
    entetes = {"host": hote, "x-amz-content-sha256": "UNSIGNED-PAYLOAD", "x-amz-date": horodatage}
    if type_contenu:
        entetes["content-type"] = type_contenu
    if methode == "PUT":
        entetes["content-length"] = str(taille)
    signes = ";".join(sorted(entetes))
    canonique = "\n".join([methode, chemin, "", "".join("%s:%s\n" % (k, entetes[k]) for k in sorted(entetes)), signes, "UNSIGNED-PAYLOAD"])
    portee = "%s/%s/s3/aws4_request" % (date_courte, region)
    a_signer = "\n".join(["AWS4-HMAC-SHA256", horodatage, portee, hashlib.sha256(canonique.encode()).hexdigest()])
    signature = hmac.new(_signer(c["secret_key"], date_courte, region, "s3"), a_signer.encode(), hashlib.sha256).hexdigest()
    entetes["Authorization"] = "AWS4-HMAC-SHA256 Credential=%s/%s, SignedHeaders=%s, Signature=%s" % (c["access_key"], portee, signes, signature)
    cnx = (http.client.HTTPSConnection if u.scheme == "https" else http.client.HTTPConnection)(hote, timeout=600, **({"context": ssl.create_default_context()} if u.scheme == "https" else {}))
    try:
        cnx.request(methode, chemin, body=corps, headers=entetes)
        rep = cnx.getresponse()
        return rep.status, rep.read()[:500]
    finally:
        cnx.close()


def deposer(cle, chemin_local, type_contenu="application/octet-stream"):
    """Envoie un fichier local sous la cle donnee ; renvoie son adresse publique. Leve une exception si l'envoi echoue."""
    if persistance.actif():
        persistance.deposer(cle, chemin_local, type_contenu)
        return url_publique(cle)
    taille = os.path.getsize(chemin_local)
    with open(chemin_local, "rb") as f:
        statut, corps = _requete("PUT", cle, corps=f, taille=taille, type_contenu=type_contenu)
    if statut not in (200, 201, 204):
        raise RuntimeError("stockage : envoi refuse (%s) %s" % (statut, corps.decode("utf-8", "replace")))
    return url_publique(cle)


def supprimer(cle):
    if persistance.actif():
        return persistance.retirer(cle)
    try:
        statut, _ = _requete("DELETE", cle)
        return statut in (200, 202, 204, 404)
    except OSError:
        return False
