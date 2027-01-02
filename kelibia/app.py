# -*- coding: utf-8 -*-
"""
Ikrilidar : location de maisons de vacances en Tunisie, destination par destination.

Un seul fichier Flask pour tout le site : la partie publique (recherche par
envie, la cote dessinee, les fiches, les demandes de reservation, le
passeport) et l'administration (maisons, photos, calendrier, reservations,
avis, experiences, parametres).

    python app.py                 -> demarre en local sur http://127.0.0.1:5000
    python lancer.py              -> pareil, avec installation des dependances
    python servir.py              -> serveur de production (waitress)

Base SQLite par defaut (dar_kelibia.db a cote de ce fichier) ; PostgreSQL si
DATABASE_URL est renseignee, comme pour la boutique.
"""

import hashlib
import hmac
import json
import os
import re
import secrets
import smtplib
import threading
import time
import unicodedata
import uuid
from datetime import date, datetime, timedelta
from email.message import EmailMessage
from functools import wraps
from urllib.parse import quote, urlencode, urlparse
from urllib.request import Request, urlopen

from flask import (Flask, Response, abort, flash, g, jsonify, redirect,
                   render_template, request, session, url_for, send_from_directory)
from flask_sqlalchemy import SQLAlchemy
from sqlalchemy import func, or_
from werkzeug.middleware.proxy_fix import ProxyFix
from werkzeug.security import check_password_hash, generate_password_hash
from werkzeug.utils import secure_filename

import donnees
import illustrations
import persistance
import soleil
import stockage
import videos
from traductions import LANGUES, LANGUE_DEFAUT, TEXTES, traduire

BASE_DIR = os.path.abspath(os.path.dirname(__file__))


# ---------------------------------------------------------------------------
# Configuration
# ---------------------------------------------------------------------------

def charger_env():
    """Lit .env s'il existe, sans ecraser les variables deja posees."""
    chemin = os.path.join(BASE_DIR, ".env")
    if not os.path.exists(chemin):
        return
    for ligne in open(chemin, encoding="utf-8"):
        ligne = ligne.strip()
        if not ligne or ligne.startswith("#") or "=" not in ligne:
            continue
        cle, valeur = ligne.split("=", 1)
        os.environ.setdefault(cle.strip(), valeur.strip().strip('"').strip("'"))


charger_env()
EN_PRODUCTION = os.environ.get("MODE", "local").lower() == "production"


def cle_de_session():
    depuis_env = (os.environ.get("SECRET_KEY") or "").strip()
    if len(depuis_env) >= 32:
        return depuis_env
    if EN_PRODUCTION:
        raise RuntimeError("SECRET_KEY absente : genere-la avec "
                           "python -c \"import secrets;print(secrets.token_hex(32))\"")
    fichier = os.path.join(BASE_DIR, ".cle_secrete")
    if os.path.exists(fichier):
        cle = open(fichier, encoding="utf-8").read().strip()
        if len(cle) >= 32:
            return cle
    cle = secrets.token_hex(32)
    with open(fichier, "w", encoding="utf-8") as f:
        f.write(cle)
    return cle


def adresse_base():
    url = (os.environ.get("DATABASE_URL") or "").strip()
    if not url:
        return "sqlite:///" + os.path.join(BASE_DIR, "dar_kelibia.db")
    if url.startswith("postgres://"):
        url = url.replace("postgres://", "postgresql://", 1)
    if url.startswith("postgresql://"):
        url = url.replace("postgresql://", "postgresql+psycopg://", 1)
    return url


app = Flask(__name__)
app.wsgi_app = ProxyFix(app.wsgi_app, x_for=1, x_proto=1, x_host=1)  # derriere le proxy d'hebergement
app.config["SECRET_KEY"] = cle_de_session()
app.config["SQLALCHEMY_DATABASE_URI"] = adresse_base()
app.config["SQLALCHEMY_TRACK_MODIFICATIONS"] = False
if app.config["SQLALCHEMY_DATABASE_URI"].startswith("postgresql"):
    app.config["SQLALCHEMY_ENGINE_OPTIONS"] = {"pool_pre_ping": True, "pool_recycle": 280}
else:  # SQLite : un seul enregistrement a la fois ; le suivant patiente au lieu d'echouer au bout de 5 secondes
    app.config["SQLALCHEMY_ENGINE_OPTIONS"] = {"connect_args": {"timeout": 30}}
app.config["DOSSIER_PHOTOS"] = os.path.join(BASE_DIR, "static", "img", "maisons")
app.config["DOSSIER_PREUVES"] = os.path.join(BASE_DIR, "preuves")  # recus de paiement, jamais servis au public
app.config["MAX_CONTENT_LENGTH"] = 110 * 1024 * 1024  # photos par lots, ou une video de 100 Mo
TAILLE_MAX_VIDEO = 100 * 1024 * 1024
app.config["SESSION_COOKIE_HTTPONLY"] = True
app.config["SESSION_COOKIE_SAMESITE"] = "Lax"
app.config["SESSION_COOKIE_SECURE"] = EN_PRODUCTION
os.makedirs(app.config["DOSSIER_PHOTOS"], exist_ok=True)

# Dans un conteneur (Cloudflare), le disque est efface a chaque redemarrage : la base et les fichiers envoyes
# sont alors gardes ailleurs par persistance.py. Sur un PC ou un serveur classique, ces lignes ne font rien.
persistance.declarer_dossier(app.config["DOSSIER_PHOTOS"], "photos")
persistance.declarer_dossier(app.config["DOSSIER_PREUVES"], "preuves")
persistance.declarer_dossier(os.path.join(BASE_DIR, "static", "img", "destinations"), "destinations")
if app.config["SQLALCHEMY_DATABASE_URI"].startswith("sqlite:///"):
    persistance.preparer(app.config["SQLALCHEMY_DATABASE_URI"][len("sqlite:///"):])
    persistance.installer(app)

db = SQLAlchemy(app)

EXTENSIONS_PHOTO = {"jpg", "jpeg", "png", "webp"}
STATUTS = ["en_attente", "confirmee", "acompte", "refusee", "annulee", "expiree", "terminee"]
STATUTS_BLOQUANTS = ("confirmee", "acompte")
STATUTS_ANNULES = ("refusee", "annulee", "expiree")   # dates liberees ; un paiement deja fait est a rembourser
ACOMPTE_PCT = 30
HAUTE_SAISON = ((7, 1), (8, 31))  # du 1er juillet au 31 aout, chaque annee
# L'annonce d'un hote passe par ces etats : brouillon -> en_validation -> publiee / refusee
STATUTS_ANNONCE = ["brouillon", "en_validation", "publiee", "refusee"]
TYPES_LOGEMENT = {
    "maison": ("Maison", "منزل", "House"),
    "villa": ("Villa avec jardin ou piscine", "فيلا بحديقة أو مسبح", "Villa with garden or pool"),
    "dar": ("Dar traditionnelle", "دار تقليدية", "Traditional dar"),
    "duplex": ("Duplex", "دوبلكس", "Duplex"),
    "etage": ("Étage de villa", "طابق فيلا", "Villa floor"),
    "appartement": ("Appartement", "شقة", "Apartment"),
    "studio": ("Studio", "استوديو", "Studio"),
}
ETAPES_ANNONCE = ["type", "capacite", "equipements", "photos", "texte", "prix", "verif"]
MODES_LOCATION = ("nuit", "annee", "coloc")   # vacances par nuit, location a l'annee, chambre en colocation
PROFILS_COLOC = ("mixte", "femmes", "hommes")   # colocation : qui le proprietaire accueille
# Regles de la maison (cles de traduction regle_*) : True = autorise
REGLES_MAISON = ["enfants", "bebe", "animaux", "fumeurs", "fetes"]
REGLES_DEFAUT = {"enfants": True, "bebe": False, "animaux": False, "fumeurs": False, "fetes": False}
# Ce que l'equipe controle lors de sa visite (cles de traduction verif_*)
VERIFICATIONS = ["photos", "proprete", "eau", "clim", "wifi", "literie", "securite", "acces"]
LANGUES_HOTE = {"fr": "Français", "ar": "العربية", "en": "English", "it": "Italiano", "de": "Deutsch"}
# Notes detaillees d'un avis (cles de traduction crit_*)
CRITERES_AVIS = ["proprete", "emplacement", "communication", "qualite_prix"]


# ---------------------------------------------------------------------------
# Modeles
# ---------------------------------------------------------------------------

class Parametres(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    nom_site = db.Column(db.String(120), default="Ikrilidar")
    whatsapp = db.Column(db.String(30), default="21620000000")
    telephone = db.Column(db.String(30), default="+216 20 000 000")
    email = db.Column(db.String(120), default="bonjour@ikrilidar.tn")
    adresse = db.Column(db.String(200), default="Avenue Habib Bourguiba, Kélibia 8090")
    instagram = db.Column(db.String(120), default="")
    facebook = db.Column(db.String(120), default="")
    commission = db.Column(db.Integer, default=10)   # frais de service, en % : ajoutes au prix du proprietaire
    acompte_pct = db.Column(db.Integer, default=ACOMPTE_PCT)
    rib = db.Column(db.String(200), default="")
    d17 = db.Column(db.String(60), default="")
    # Paiement par carte bancaire en ligne (Visa, Mastercard, cartes tunisiennes, e-DINAR, Flouci) via une passerelle tunisienne
    paiement_fournisseur = db.Column(db.String(20), default="")   # "" (desactive) | konnect | paymee
    paiement_cle = db.Column(db.String(200), default="")          # cle API donnee par la passerelle
    paiement_wallet = db.Column(db.String(100), default="")       # Konnect : identifiant du portefeuille receveur
    paiement_test = db.Column(db.Boolean, default=True)           # bac a sable (aucun vrai debit) tant que le compte n'est pas valide
    notification_email = db.Column(db.String(120), default="")
    # Envoi des e-mails par une boite existante (Gmail...) : adresse et « mot de passe d'application » de la boite
    courriel_hote = db.Column(db.String(120), default="")
    courriel_port = db.Column(db.Integer, default=587)
    courriel_utilisateur = db.Column(db.String(120), default="")
    courriel_mot_de_passe = db.Column(db.String(200), default="")
    # Connexion des hotes d'un clic : identifiants donnes par Facebook (Meta for Developers) et Google (Cloud Console)
    facebook_app_id = db.Column(db.String(60), default="")
    facebook_app_secret = db.Column(db.String(120), default="")
    # Tant que Meta n'a pas publie l'application, Facebook refuse tout le monde sauf son administrateur
    # (« Application inactive ») : on ne montre alors le bouton qu'a l'equipe.
    facebook_public = db.Column(db.Boolean, default=True)
    google_client_id = db.Column(db.String(200), default="")
    google_client_secret = db.Column(db.String(120), default="")
    # Messages WhatsApp automatiques (Kapso) : cle API du projet et identifiant du numero expediteur
    kapso_cle = db.Column(db.String(200), default="")
    kapso_numero_id = db.Column(db.String(40), default="")
    # L'equipe est prevenue de chaque demande sur ce numero WhatsApp : forcement un autre que celui qui envoie
    alerte_whatsapp = db.Column(db.String(30), default="")
    # Mode manuel : rien ne part tout seul sur WhatsApp, l'equipe ecrit elle-meme au proprietaire et au client
    whatsapp_manuel = db.Column(db.Boolean, default=False)
    # Alertes de l'equipe sur Telegram : le jeton du robot (jamais reaffiche), la conversation reliee, et leurs noms
    telegram_jeton = db.Column(db.String(120), default="")
    telegram_chat_id = db.Column(db.String(40), default="")
    telegram_robot = db.Column(db.String(80), default="")
    telegram_contact = db.Column(db.String(80), default="")
    google_analytics_id = db.Column(db.String(40), default="")
    pixel_meta_id = db.Column(db.String(40), default="")
    sous_titre = db.Column(db.String(120), default="Maisons de vacances · Tunisie")
    sous_titre_ar = db.Column(db.String(120), default="بيوت عطل · تونس")
    url_site = db.Column(db.String(200), default="")  # adresse publique (https://ikrilidar.tn), pour les liens envoyes
    annulation_jours = db.Column(db.Integer, default=7)   # annulation gratuite jusqu'a N jours avant l'arrivee
    delai_paiement_h = db.Column(db.Integer, default=48)  # heures pour regler apres confirmation
    delai_reponse_h = db.Column(db.Integer, default=24)   # heures laissees a l'hote pour repondre a une demande
    rappel_hote_min = db.Column(db.Integer, default=5)    # sans reponse apres tant de minutes : l'equipe est invitee a l'appeler (0 = jamais)
    delai_instantane_min = db.Column(db.Integer, default=10)  # minutes laissees au client pour regler apres une reservation instantanee
    frais_annee_pct = db.Column(db.Integer, default=50)  # location a l'annee : frais du site, en % du loyer mensuel, percus une seule fois


class Utilisateur(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    email = db.Column(db.String(120), unique=True, nullable=True)  # facultatif : un hote peut n'avoir qu'un telephone
    nom = db.Column(db.String(120), default="")
    mot_de_passe = db.Column(db.String(300), nullable=False)
    role = db.Column(db.String(20), default="admin")  # admin | proprietaire
    telephone = db.Column(db.String(30), default="")
    actif = db.Column(db.Boolean, default=True)
    cree_le = db.Column(db.DateTime, default=datetime.utcnow)
    facebook_id = db.Column(db.String(40), default="")  # compte Facebook relie : la connexion se fait d'un clic
    google_id = db.Column(db.String(40), default="")    # compte Google relie
    reinit_demandee_le = db.Column(db.DateTime, nullable=True)  # « mot de passe oublie » demande, en attente du lien

    def verifier(self, mdp):
        return check_password_hash(self.mot_de_passe, mdp or "")

    @property
    def identifiant(self):
        return self.email or self.telephone or ""

    @property
    def libelle(self):
        return self.nom or self.email or self.telephone or ""


class Destination(db.Model):
    """Une ville ou une cote : sa page, ses quartiers, sa carte, son passeport. La premiere est Kelibia."""
    id = db.Column(db.Integer, primary_key=True)
    cle = db.Column(db.String(60), unique=True, nullable=False)
    nom = db.Column(db.String(120), nullable=False)
    nom_ar = db.Column(db.String(120), default="")
    nom_en = db.Column(db.String(120), default="")
    region = db.Column(db.String(80), default="")
    region_ar = db.Column(db.String(80), default="")
    region_en = db.Column(db.String(80), default="")
    accroche = db.Column(db.String(200), default="")
    accroche_ar = db.Column(db.String(200), default="")
    accroche_en = db.Column(db.String(200), default="")
    texte = db.Column(db.Text, default="")
    texte_ar = db.Column(db.Text, default="")
    texte_en = db.Column(db.Text, default="")
    lat = db.Column(db.Float, default=36.8)
    lng = db.Column(db.Float, default=10.2)
    zoom = db.Column(db.Integer, default=13)
    rayon_km = db.Column(db.Integer, default=15)  # une maison doit etre a moins de N km du centre
    photo = db.Column(db.String(200), default="")       # chemin sous static/img/ ou nom de fichier televerse
    photo_soir = db.Column(db.String(200), default="")
    photo_nuit = db.Column(db.String(200), default="")
    legende = db.Column(db.String(200), default="")
    legende_ar = db.Column(db.String(200), default="")
    legende_en = db.Column(db.String(200), default="")
    repere_nom = db.Column(db.String(80), default="")   # un monument affiche sur la carte (le Fort...)
    repere_lat = db.Column(db.Float, nullable=True)
    repere_lng = db.Column(db.Float, nullable=True)
    vitrine_json = db.Column(db.Text, default="[]")     # jusqu'a trois cartes « l'ete ici »
    active = db.Column(db.Boolean, default=False)       # page publique et annonces ouvertes
    bientot = db.Column(db.Boolean, default=True)       # annoncee sur l'accueil comme prochaine destination
    ordre = db.Column(db.Integer, default=0)

    def _l(self, champ, langue):
        return (getattr(self, champ + "_" + langue, "") or getattr(self, champ)) if langue != "fr" else getattr(self, champ)

    def nom_l(self, langue):
        return self._l("nom", langue)

    def region_l(self, langue):
        return self._l("region", langue)

    def accroche_l(self, langue):
        return self._l("accroche", langue)

    def texte_l(self, langue):
        return self._l("texte", langue)

    def legende_l(self, langue):
        return self._l("legende", langue)

    def image_url(self, moment="jour"):
        fichier = {"soir": self.photo_soir, "nuit": self.photo_nuit}.get(moment) or self.photo
        if not fichier:
            return ""
        if fichier.startswith("http"):
            return fichier
        if "/" in fichier:
            return url_for("static", filename="img/" + fichier)
        return url_for("static", filename="img/destinations/" + fichier)

    @property
    def liste_vitrine(self):
        try:
            return [c for c in json.loads(self.vitrine_json or "[]") if isinstance(c, dict)][:3]
        except ValueError:
            return []

    def maisons_en_ligne(self):
        return [m for m in self.maisons if m.actif and m.statut == "publiee"]

    @property
    def nb_maisons(self):
        return len(self.maisons_en_ligne())

    def contient(self, lat, lng):
        """Le point est-il dans le rayon de la destination ? (distance de Haversine)"""
        import math
        r = 6371.0
        p1, p2 = math.radians(self.lat), math.radians(lat)
        dp, dl = math.radians(lat - self.lat), math.radians(lng - self.lng)
        a = math.sin(dp / 2) ** 2 + math.cos(p1) * math.cos(p2) * math.sin(dl / 2) ** 2
        return 2 * r * math.asin(math.sqrt(a)) <= max(3, self.rayon_km or 15)


class Quartier(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    cle = db.Column(db.String(60), unique=True, nullable=False)
    destination_id = db.Column(db.Integer, db.ForeignKey("destination.id"))
    destination = db.relationship("Destination", backref=db.backref("quartiers", order_by="Quartier.ordre"))
    nom = db.Column(db.String(120), nullable=False)
    nom_ar = db.Column(db.String(120), default="")
    nom_en = db.Column(db.String(120), default="")
    description = db.Column(db.Text, default="")
    cote_x = db.Column(db.Integer, default=500)
    cote_y = db.Column(db.Integer, default=300)
    lat = db.Column(db.Float, default=36.848)
    lng = db.Column(db.Float, default=11.094)
    ordre = db.Column(db.Integer, default=0)

    def nom_l(self, langue):
        return (getattr(self, "nom_" + langue, "") or self.nom) if langue != "fr" else self.nom


class Maison(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    slug = db.Column(db.String(120), unique=True, nullable=False)
    titre = db.Column(db.String(160), nullable=False)
    titre_ar = db.Column(db.String(160), default="")
    titre_en = db.Column(db.String(160), default="")
    accroche = db.Column(db.String(300), default="")
    accroche_ar = db.Column(db.String(300), default="")
    accroche_en = db.Column(db.String(300), default="")
    description = db.Column(db.Text, default="")
    description_ar = db.Column(db.Text, default="")
    description_en = db.Column(db.Text, default="")
    quartier_id = db.Column(db.Integer, db.ForeignKey("quartier.id"))
    destination_id = db.Column(db.Integer, db.ForeignKey("destination.id"))
    destination = db.relationship("Destination", backref="maisons")
    quartier = db.relationship("Quartier", backref="maisons")
    utilisateur_id = db.Column(db.Integer, db.ForeignKey("utilisateur.id"))
    utilisateur = db.relationship("Utilisateur", backref="maisons")
    cote_x = db.Column(db.Integer, default=500)
    cote_y = db.Column(db.Integer, default=300)
    lat = db.Column(db.Float, default=36.848)
    lng = db.Column(db.Float, default=11.094)
    chambres = db.Column(db.Integer, default=1)
    couchages = db.Column(db.Integer, default=2)
    sdb = db.Column(db.Integer, default=1)
    surface = db.Column(db.Integer, default=0)
    etage = db.Column(db.Integer, nullable=True)  # None : non indique ; 0 : rez-de-chaussee ; 1, 2... : l'etage
    min_plage = db.Column(db.Integer)  # minutes a pied, calculees depuis la position (None : rien a moins d'une heure)
    min_port = db.Column(db.Integer)
    min_centre = db.Column(db.Integer)
    distances_calculees = db.Column(db.Boolean, default=False)  # True : les minutes viennent de la position, pas de l'hote
    km_plage = db.Column(db.Float)  # longueur de l'itineraire a pied (km) ; min_* : sa duree en minutes
    km_port = db.Column(db.Float)
    km_centre = db.Column(db.Float)
    kmv_plage = db.Column(db.Float)  # longueur de l'itineraire en voiture (km) ; voit_* : sa duree en minutes
    kmv_port = db.Column(db.Float)
    kmv_centre = db.Column(db.Float)
    voit_plage = db.Column(db.Integer)
    voit_port = db.Column(db.Integer)
    voit_centre = db.Column(db.Integer)
    distances_mode = db.Column(db.String(12), default="")  # "itineraire" (routes et chemins) ou "estime" (vol d'oiseau)
    video_url = db.Column(db.String(400), default="")  # lien YouTube, Facebook, TikTok... ou adresse de la video envoyee
    video_fichier = db.Column(db.String(200), default="")  # cle de la video envoyee (stockage objet ou static/img/maisons), vide pour un lien

    def video(self):
        """Ce que la fiche affiche : {"type": "fichier" | "cadre" | "lien", "src": ...} ou None."""
        return videos.lecture(self.video_url or "", self.video_fichier or "")

    def trajet(self, cible):
        """{"km", "pied", "kmv", "voiture"} vers la mer, le port ou le centre, ou None si rien n'est connu."""
        km, pied = getattr(self, "km_" + cible), getattr(self, "min_" + cible)
        kmv, voiture = getattr(self, "kmv_" + cible), getattr(self, "voit_" + cible)
        if km is None and kmv is None:
            return None
        if pied is not None and pied > 60:
            pied = None
        return {"km": km, "pied": pied, "kmv": kmv, "voiture": voiture}

    def trajet_court(self, cible, langue):
        """« 28 min à pied de la plage », ou « 15 min en voiture de la plage » quand c'est trop loin pour marcher."""
        t = self.trajet(cible)
        if not t:
            return ""
        if t["pied"] is not None:
            return traduire("court_%s_pied" % cible, langue) % t["pied"]
        if t["voiture"] is not None:
            return traduire("court_%s_voiture" % cible, langue) % t["voiture"]
        return ""

    def trajet_detail(self, cible, langue):
        """« 1,7 km · 28 min à pied · 4 min en voiture »."""
        t = self.trajet(cible)
        if not t:
            return ""
        morceaux = []
        if t["pied"] is not None and t["km"] is not None:
            morceaux.append(traduire("traj_pied_detail", langue) % (km_texte(t["km"], langue), t["pied"]))
        if t["voiture"] is not None and t["kmv"] is not None:
            morceaux.append(traduire("traj_voiture_detail", langue) % (km_texte(t["kmv"], langue), t["voiture"]))
        if not morceaux and t["km"] is not None:
            morceaux.append(traduire("traj_km", langue) % km_texte(t["km"], langue))
        return " · ".join(morceaux)
    prix_base = db.Column(db.Integer, default=100)
    prix_haute = db.Column(db.Integer, default=150)
    prix_mois = db.Column(db.Integer, default=0)
    sejour_min = db.Column(db.Integer, default=2)
    # Periode de location : beaucoup d'hotes ne louent que l'ete. dispo_debut / dispo_fin bornent la
    # premiere et la derniere nuit possibles ; saison_debut / saison_fin ("MM-JJ") decrivent une saison
    # qui revient chaque annee (ex. 06-15 -> 09-15). Vides : toute l'annee.
    # Mode de location : "nuit" (vacances, prix par nuit) ou "annee" (location longue duree, loyer mensuel ;
    # le site percoit une seule fois des frais egaux a une part du loyer mensuel, voir Parametres.frais_annee_pct)
    mode_location = db.Column(db.String(10), default="nuit")
    meuble = db.Column(db.Boolean, default=True)   # location a l'annee : meublee ou non
    # Location au mois ou a l'annee : le locataire veut savoir s'il entre chez lui sans passer chez le proprietaire,
    # et s'il a ses propres compteurs d'electricite (STEG) et d'eau (SONEDE). None : pas encore indique.
    entree_independante = db.Column(db.Boolean, nullable=True)
    steg_independant = db.Column(db.Boolean, nullable=True)
    # Location au mois : ce que le proprietaire demande a l'entree, en mois de loyer (vide : pas indique)
    mois_avance = db.Column(db.Integer, nullable=True)
    mois_caution = db.Column(db.Integer, nullable=True)
    sonede_independant = db.Column(db.Boolean, nullable=True)
    # Colocation (mode "coloc") : des chambres louees separement dans le meme logement, loyer mensuel par chambre
    coloc_places = db.Column(db.Integer, default=1)          # nombre de chambres / places proposees
    coloc_profil = db.Column(db.String(10), default="mixte")  # mixte | femmes | hommes
    coloc_charges = db.Column(db.Boolean, default=True)      # charges (eau, electricite, internet) comprises dans le loyer
    dispo_debut = db.Column(db.Date, nullable=True)
    dispo_fin = db.Column(db.Date, nullable=True)
    saison_debut = db.Column(db.String(5), default="")
    saison_fin = db.Column(db.String(5), default="")
    heure_arrivee = db.Column(db.String(5), default="15:00")
    heure_depart = db.Column(db.String(5), default="11:00")
    equipements = db.Column(db.Text, default="")  # cles separees par des virgules
    ambiances = db.Column(db.Text, default="")
    carnet_json = db.Column(db.Text, default="[]")
    journee_json = db.Column(db.Text, default="[]")
    autour_json = db.Column(db.Text, default="[]")
    palette = db.Column(db.String(20), default="matin")
    vedette = db.Column(db.Boolean, default=False)
    reservation_instantanee = db.Column(db.Boolean, default=False)  # coche : le calendrier fait foi, la reservation est confirmee tout de suite ; sinon le proprietaire accepte ou refuse
    annulations_hote = db.Column(db.Integer, default=0)            # annulations d'une reservation confirmee par l'hote : a 2, l'instantane est retire
    actif = db.Column(db.Boolean, default=True)
    visitee_le = db.Column(db.Date)
    note_equipe = db.Column(db.Float, default=0)
    proprietaire = db.Column(db.String(120), default="")
    proprietaire_depuis = db.Column(db.Integer, default=0)
    proprietaire_whatsapp = db.Column(db.String(30), default="")
    delai_reponse = db.Column(db.String(30), default="quelques heures")
    type_logement = db.Column(db.String(20), default="maison")
    statut = db.Column(db.String(20), default="publiee")  # voir STATUTS_ANNONCE
    note_admin = db.Column(db.Text, default="")
    ical_jeton = db.Column(db.String(40), default="")  # secret du lien d'export iCal
    lits_json = db.Column(db.Text, default="[]")  # [[piece, grands lits, lits simples, canapes-lits], ...]
    regles_json = db.Column(db.Text, default="{}")  # {"animaux": true, ...} voir REGLES_MAISON
    details_json = db.Column(db.Text, default="{}")  # precisions sur les equipements : {"tv": 2, "clim": 3, "clim_btu": 12000}
    langues = db.Column(db.String(80), default="")  # codes separes par des virgules, voir LANGUES_HOTE
    verification_json = db.Column(db.Text, default="[]")  # cles de VERIFICATIONS controlees par l'equipe

    def jeton_ical(self):
        if not self.ical_jeton:
            self.ical_jeton = secrets.token_urlsafe(18)
            db.session.commit()
        return self.ical_jeton
    cree_le = db.Column(db.DateTime, default=datetime.utcnow)
    photos = db.relationship("Photo", backref="maison", cascade="all, delete-orphan", order_by="Photo.ordre")
    tarifs = db.relationship("Tarif", backref="maison", cascade="all, delete-orphan")
    indisponibilites = db.relationship("Indisponibilite", backref="maison", cascade="all, delete-orphan")
    reservations = db.relationship("Reservation", backref="maison", cascade="all, delete-orphan")
    avis = db.relationship("Avis", backref="maison", cascade="all, delete-orphan")

    # --- textes selon la langue ---
    def _l(self, champ, langue):
        if langue != "fr":
            valeur = getattr(self, "%s_%s" % (champ, langue), "")
            if valeur:
                return valeur
        return getattr(self, champ)

    def titre_l(self, langue):
        return self._l("titre", langue)

    def accroche_l(self, langue):
        return self._l("accroche", langue)

    def description_l(self, langue):
        return self._l("description", langue)

    def etage_l(self, langue="fr"):
        """« 2e étage · avec ascenseur », « Rez-de-chaussée »... ; vide quand l'etage n'est pas indique."""
        if self.etage is None:
            return ""
        if self.etage <= 0:
            return traduire("etage_rdc", langue)
        texte = traduire("etage_1", langue) if self.etage == 1 else traduire("etage_n", langue) % self.etage
        equip = self.liste_equipements
        if "ascenseur" in equip:
            texte += " · " + traduire("etage_ascenseur", langue)
        elif "escalier" in equip:
            texte += " · " + traduire("etage_escalier", langue)
        return texte

    # --- listes ---
    @property
    def liste_equipements(self):
        return [e.strip() for e in (self.equipements or "").split(",") if e.strip()]

    @property
    def liste_ambiances(self):
        return [e.strip() for e in (self.ambiances or "").split(",") if e.strip()]

    def _json(self, champ):
        try:
            return json.loads(getattr(self, champ) or "[]")
        except ValueError:
            return []

    @property
    def carnet(self):
        return self._json("carnet_json")

    @property
    def journee(self):
        return self._json("journee_json")

    @property
    def autour(self):
        return self._json("autour_json")

    def formule_l(self, langue=None, detail=False):
        return formule(self.chambres, langue, detail)

    @property
    def lits(self):
        """Pieces avec des lits : [piece, grands lits, lits simples, canapes-lits] (entiers)."""
        pieces = []
        for ligne in self._json("lits_json"):
            try:
                piece = str(ligne[0]).strip()
                nombres = [max(0, int(float(x or 0))) for x in list(ligne[1:4]) + [0, 0, 0]][:3]
            except (ValueError, TypeError, IndexError):
                continue
            if piece and sum(nombres):
                pieces.append([piece] + nombres)
        return pieces

    @property
    def details(self):
        d = self._json("details_json")
        return d if isinstance(d, dict) else {}

    @property
    def nb_lits(self):
        return sum(l[1] + l[2] + l[3] for l in self.lits)

    @property
    def regles(self):
        regles = dict(REGLES_DEFAUT)
        try:
            lues = json.loads(self.regles_json or "{}")
        except ValueError:
            lues = {}
        if isinstance(lues, dict):
            regles.update({k: bool(v) for k, v in lues.items() if k in REGLES_DEFAUT})
        return regles

    @property
    def verifications(self):
        return [v for v in self._json("verification_json") if v in VERIFICATIONS]

    @property
    def liste_langues(self):
        return [c.strip() for c in (self.langues or "").split(",") if c.strip() in LANGUES_HOTE]

    @property
    def notes_criteres(self):
        """Moyenne par critere (proprete, emplacement...) sur les avis publies qui l'ont notee."""
        moyennes = {}
        for c in CRITERES_AVIS:
            notes = [getattr(a, "note_" + c) for a in self.avis_approuves if getattr(a, "note_" + c)]
            if notes:
                moyennes[c] = round(sum(notes) / float(len(notes)), 1)
        return moyennes

    @property
    def photo_principale(self):
        return self.photos[0] if self.photos else None

    def image_url(self):
        if self.photo_principale:
            return url_for("static", filename="img/maisons/" + self.photo_principale.fichier)
        return url_for("illustration", slug=self.slug)

    @property
    def avis_approuves(self):
        return [a for a in self.avis if a.approuve]

    @property
    def note_moyenne(self):
        notes = [a.note for a in self.avis_approuves]
        return round(sum(notes) / len(notes), 1) if notes else None

    @property
    def nb_avis(self):
        return len(self.avis_approuves)

    def prix_du_jour(self, jour):
        """Prix d'une nuit : tarif special > haute saison > base."""
        for t in self.tarifs:
            if t.debut <= jour <= t.fin:
                return t.prix
        debut = date(jour.year, *HAUTE_SAISON[0])
        fin = date(jour.year, *HAUTE_SAISON[1])
        if debut <= jour <= fin:
            return self.prix_haute or self.prix_base
        return self.prix_base

    @property
    def prix_public(self):
        """Le prix « a partir de » montre au client : la nuit, frais de service compris ;
        a l'annee, le loyer mensuel (il se regle directement au proprietaire)."""
        if self.annuelle:
            return self.prix_mois or self.prix_base or 0
        return prix_client(self.prix_base)

    @property
    def annuelle(self):
        """Loyer mensuel, frais du site regles une fois : location a l'annee ou chambre en colocation."""
        return self.mode_location in ("annee", "coloc")

    @property
    def colocation(self):
        return self.mode_location == "coloc"

    @property
    def places_prises(self):
        """Colocation : chambres deja reservees (demandes confirmees ou payees, encore valables)."""
        return sum(1 for r in self.reservations if r.statut in STATUTS_BLOQUANTS and not r.paiement_echu and r.depart > date.today())

    @property
    def places_restantes(self):
        return max(0, (self.coloc_places or 1) - self.places_prises) if self.colocation else (0 if self.louee else 1)

    @property
    def frais_annuels(self):
        """Location a l'annee : ce que le locataire regle au site, une seule fois (une part du loyer mensuel)."""
        pct = g.parametres.frais_annee_pct if getattr(g, "parametres", None) and g.parametres.frais_annee_pct is not None else 50
        return int(round((self.prix_mois or self.prix_base or 0) * pct / 100.0))

    @property
    def louee(self):
        """Location a l'annee : un locataire a-t-il deja reserve la maison ? En colocation : toutes les chambres sont-elles prises ?"""
        if self.colocation:
            return self.places_prises >= (self.coloc_places or 1)
        if any(r.statut in STATUTS_BLOQUANTS and not r.paiement_echu and r.depart > date.today() for r in self.reservations):
            return True
        # Louee ailleurs : le proprietaire a bloque lui-meme une longue periode qui court en ce moment
        return any(i.debut <= date.today() < i.fin and (i.fin - i.debut).days >= 150 for i in self.indisponibilites)

    @property
    def entree_annee(self):
        """Location a l'annee : ce que le locataire doit prevoir a l'entree. L'avance et la caution se remettent au
        proprietaire, les frais de service se reglent au site. None tant que le proprietaire n'a rien indique."""
        if not self.annuelle or self.mois_avance is None:
            return None
        loyer = self.prix_mois or self.prix_base or 0
        avance, caution, frais = (self.mois_avance or 0) * loyer, (self.mois_caution or 0) * loyer, self.frais_annuels
        return dict(mois_avance=self.mois_avance or 0, avance=avance, mois_caution=self.mois_caution or 0, caution=caution,
                    frais=frais, proprietaire=avance + caution, total=avance + caution + frais)

    def devis_annuel(self, arrivee):
        """Location a l'annee : le « devis » tient dans les frais, regles une fois ; le loyer se regle au proprietaire."""
        frais = self.frais_annuels
        return dict(nuits=365, total=frais, acompte=frais, solde=0, detail=[], remise_mois=0, moyenne=self.prix_mois or self.prix_base,
                    loyer=self.prix_mois or self.prix_base, frais=frais, arrivee=arrivee, depart=arrivee + timedelta(days=365))

    def en_saison(self, j):
        """La nuit j est-elle dans la periode ou l'hote loue ?"""
        if self.dispo_debut and j < self.dispo_debut:
            return False
        if self.dispo_fin and j >= self.dispo_fin:
            return False
        sd, sf = (self.saison_debut or "").strip(), (self.saison_fin or "").strip()
        if len(sd) == 5 and len(sf) == 5 and sd != sf:
            md = "%02d-%02d" % (j.month, j.day)
            if sd < sf:
                return sd <= md < sf
            return md >= sd or md < sf   # saison a cheval sur le nouvel an
        return True

    @property
    def periode_texte(self):
        """Phrase pour la fiche : « du 15 juin au 15 sept. chaque année », « à partir du 1 mars 2027 »…"""
        morceaux = []
        sd, sf = (self.saison_debut or "").strip(), (self.saison_fin or "").strip()
        if len(sd) == 5 and len(sf) == 5 and sd != sf:
            an = date.today().year
            morceaux.append(traduire("periode_saison", g.langue) % (date_l(date(an, int(sd[:2]), int(sd[3:]))), date_l(date(an, int(sf[:2]), int(sf[3:])))))
        if self.dispo_debut and self.dispo_debut > date.today():
            morceaux.append(traduire("periode_a_partir", g.langue) % date_l(self.dispo_debut, True))
        if self.dispo_fin:
            morceaux.append(traduire("periode_jusqu_au", g.langue) % date_l(self.dispo_fin - timedelta(days=1), True))
        return " · ".join(morceaux)

    def jours_bloques(self, debut, fin):
        """Ensemble des dates (nuits) occupees entre debut inclus et fin exclu, periode de location comprise."""
        occupes = set()
        if self.dispo_debut or self.dispo_fin or (self.saison_debut and self.saison_fin):
            j = debut
            while j < fin:
                if not self.en_saison(j):
                    occupes.add(j)
                j += timedelta(days=1)
        for r in self.reservations:
            if r.statut in STATUTS_BLOQUANTS and r.arrivee < fin and r.depart > debut and not r.paiement_echu:
                if self.colocation and self.places_prises < (self.coloc_places or 1):
                    continue   # il reste une chambre libre : les autres colocataires ne bloquent pas
                j = max(r.arrivee, debut)
                while j < min(r.depart, fin):
                    occupes.add(j)
                    j += timedelta(days=1)
        for i in self.indisponibilites:
            if i.debut < fin and i.fin > debut:
                j = max(i.debut, debut)
                while j < min(i.fin, fin):
                    occupes.add(j)
                    j += timedelta(days=1)
        return occupes

    def disponible(self, arrivee, depart):
        return not self.jours_bloques(arrivee, depart)

    def devis(self, arrivee, depart, acompte_pct=ACOMPTE_PCT):
        """Ce que paie le client : total, acompte, solde, nombre de nuits et detail par nuit, frais de service compris.
        « part_hote » est ce qui revient au proprietaire : la somme des prix qu'il a saisis."""
        nuits = (depart - arrivee).days
        if nuits <= 0:
            return None
        pct = 0 if self.annuelle else taux_frais()
        detail = []
        j = arrivee
        total = part_hote = 0
        while j < depart:
            p = self.prix_du_jour(j)
            pc = prix_client(p, pct)
            detail.append((j, pc))
            total += pc
            part_hote += p
            j += timedelta(days=1)
        remise_mois = 0
        if nuits >= 28 and self.prix_mois:
            hote_mois = int(round(self.prix_mois * nuits / 30.0))
            total_mois = prix_client(hote_mois, pct)
            if hote_mois < part_hote and total_mois < total:
                remise_mois = total - total_mois
                total, part_hote = total_mois, hote_mois
        acompte = int(round(total * acompte_pct / 100.0))
        return dict(nuits=nuits, total=total, acompte=acompte, solde=total - acompte, part_hote=part_hote,
                    detail=detail, remise_mois=remise_mois, moyenne=int(round(total / nuits)))


class Photo(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    maison_id = db.Column(db.Integer, db.ForeignKey("maison.id"), nullable=False)
    fichier = db.Column(db.String(200), nullable=False)
    legende = db.Column(db.String(200), default="")
    ordre = db.Column(db.Integer, default=0)


class Tarif(db.Model):
    """Prix special sur une periode (Aid, Nouvel An, remise de novembre...)."""
    id = db.Column(db.Integer, primary_key=True)
    maison_id = db.Column(db.Integer, db.ForeignKey("maison.id"), nullable=False)
    debut = db.Column(db.Date, nullable=False)
    fin = db.Column(db.Date, nullable=False)
    prix = db.Column(db.Integer, nullable=False)
    libelle = db.Column(db.String(120), default="")


class Indisponibilite(db.Model):
    """Dates bloquees par le proprietaire (il y habite, travaux...) ou importees d'un autre calendrier."""
    id = db.Column(db.Integer, primary_key=True)
    maison_id = db.Column(db.Integer, db.ForeignKey("maison.id"), nullable=False)
    debut = db.Column(db.Date, nullable=False)
    fin = db.Column(db.Date, nullable=False)  # exclu
    motif = db.Column(db.String(120), default="")
    source = db.Column(db.String(40), default="")  # "" = saisie a la main, "ical:<id>" = importee


class CalendrierExterne(db.Model):
    """Un calendrier iCal d'une autre plateforme (Airbnb, Booking, Google Agenda) relu toutes les heures."""
    id = db.Column(db.Integer, primary_key=True)
    maison_id = db.Column(db.Integer, db.ForeignKey("maison.id"), nullable=False)
    maison = db.relationship("Maison", backref=db.backref("calendriers_externes", cascade="all, delete-orphan"))
    nom = db.Column(db.String(60), default="Airbnb")
    url = db.Column(db.String(600), nullable=False)
    actif = db.Column(db.Boolean, default=True)
    derniere_sync = db.Column(db.DateTime, nullable=True)
    dernier_resultat = db.Column(db.String(200), default="")
    nb_periodes = db.Column(db.Integer, default=0)
    cree_le = db.Column(db.DateTime, default=datetime.utcnow)


class Reservation(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    numero = db.Column(db.String(12), unique=True, nullable=False)
    maison_id = db.Column(db.Integer, db.ForeignKey("maison.id"), nullable=False)
    arrivee = db.Column(db.Date, nullable=False)
    depart = db.Column(db.Date, nullable=False)
    voyageurs = db.Column(db.Integer, default=2)
    piece_identite = db.Column(db.String(30), default="")  # n° de carte d'identite ou de passeport : transmis au proprietaire apres le paiement
    nom = db.Column(db.String(120), nullable=False)
    telephone = db.Column(db.String(30), nullable=False)
    email = db.Column(db.String(120), default="")
    message = db.Column(db.Text, default="")
    langue = db.Column(db.String(2), default="fr")
    total = db.Column(db.Integer, default=0)
    acompte = db.Column(db.Integer, default=0)
    statut = db.Column(db.String(20), default="en_attente")
    note_interne = db.Column(db.Text, default="")
    paiement_choix = db.Column(db.String(10), default="acompte")   # acompte | total
    mode_paiement = db.Column(db.String(10), default="virement")   # virement | d17
    paiement_declare_le = db.Column(db.DateTime, nullable=True)
    paiement_avant = db.Column(db.DateTime, nullable=True)   # date limite pour declarer le paiement ; passee, les dates sont liberees
    paiement_reference = db.Column(db.String(120), default="")
    paiement_en_ligne_ref = db.Column(db.String(120), default="")   # reference de la session de paiement par carte en cours
    preuve = db.Column(db.String(200), default="")
    confirmee_le = db.Column(db.DateTime, nullable=True)
    rappel_hote_le = db.Column(db.DateTime, nullable=True)   # l'equipe a ete invitee a appeler le proprietaire, reste sans reponse
    commission_pct = db.Column(db.Integer, nullable=True)        # figee a la creation, sinon celle des parametres
    part_hote = db.Column(db.Integer, nullable=True)             # ce qui revient au proprietaire (ses prix, sans les frais de service)
    versement_montant = db.Column(db.Integer, nullable=True)     # ce qui a ete reverse au proprietaire
    versement_le = db.Column(db.DateTime, nullable=True)
    versement_reference = db.Column(db.String(120), default="")
    versement_note = db.Column(db.Text, default="")
    encaisse_le = db.Column(db.DateTime, nullable=True)          # quand le paiement du client a ete constate (jamais efface par une annulation)
    annulee_le = db.Column(db.DateTime, nullable=True)           # quand la reservation a ete refusee / annulee / expiree
    annulee_par = db.Column(db.String(12), default="")           # client | hote | equipe | auto | inconnu
    rembourse_montant = db.Column(db.Integer, nullable=True)     # ce qui a ete rendu au client apres une annulation
    rembourse_le = db.Column(db.DateTime, nullable=True)
    rembourse_reference = db.Column(db.String(120), default="")
    rembourse_note = db.Column(db.Text, default="")
    cree_le = db.Column(db.DateTime, default=datetime.utcnow)
    modifie_le = db.Column(db.DateTime, default=datetime.utcnow)

    @property
    def paiement_sur(self):
        """'recu' si le paiement a ete constate, 'declare' si le client dit seulement avoir paye, '' sinon.
        Reste vrai apres une annulation : c'est ce qui dit s'il y a quelque chose a rembourser."""
        if self.encaisse_le or self.statut in ("acompte", "terminee"):
            return "recu"
        return "declare" if self.paiement_declare_le else ""

    @property
    def paye(self):
        return self.a_payer if self.paiement_sur else 0

    @property
    def a_rembourser(self):
        """Montant encore du au client : reservation annulee alors qu'il avait paye, et rien rendu pour l'instant."""
        if self.statut in STATUTS_ANNULES and self.paye and not self.rembourse_le:
            return self.paye
        return 0

    @property
    def annulation_gratuite(self):
        """True si l'annulation est tombee avant la limite d'annulation gratuite des parametres."""
        if not self.annulee_le:
            return None
        p = getattr(g, "parametres", None) or Parametres.query.first()
        return (self.arrivee - self.annulee_le.date()).days >= ((p.annulation_jours if p else 7) or 0)

    @property
    def remboursement_conseille(self):
        """Ce que la politique du site suggere de rendre : tout si ce n'est pas le client qui a annule,
        ou s'il a annule dans le delai gratuit ; sinon rien (acompte conserve), l'equipe tranche."""
        if not self.a_rembourser:
            return 0
        if self.annulee_par != "client" or self.annulation_gratuite:
            return self.a_rembourser
        return 0

    @property
    def nuits(self):
        return (self.depart - self.arrivee).days

    @property
    def a_payer(self):
        """Ce que le client regle apres la confirmation : l'acompte, ou tout s'il l'a choisi."""
        return self.total if self.paiement_choix == "total" else self.acompte

    @property
    def solde_arrivee(self):
        return self.total - self.a_payer

    def limite_paiement(self, heures=None):
        if self.paiement_avant:
            return self.paiement_avant
        base = self.confirmee_le or self.modifie_le or self.cree_le
        if heures is None:
            p = getattr(g, "parametres", None) or Parametres.query.first()
            heures = p.delai_paiement_h if p else 48
        return base + timedelta(hours=heures or 48)

    @property
    def paiement_echu(self):
        """Confirmee, paiement jamais declare, delai depasse : la reservation ne bloque plus les dates."""
        return self.statut == "confirmee" and not self.paiement_declare_le and self.limite_paiement() < datetime.utcnow()

    @property
    def etape(self):
        """1 demande envoyee, 2 confirmee, 3 paiement recu, 4 sejour termine ; 0 si refusee/annulee."""
        return {"en_attente": 1, "confirmee": 2, "acompte": 3, "terminee": 4}.get(self.statut, 0)

    # --- L'argent : ce que la plateforme encaisse, garde et reverse au proprietaire ---
    @property
    def taux_commission(self):
        if self.commission_pct is not None:
            return self.commission_pct
        return g.parametres.commission if getattr(g, "parametres", None) else 12

    @property
    def encaisse(self):
        """Ce que le client a reellement verse a la plateforme (acompte ou totalite)."""
        return self.a_payer if self.statut in ("acompte", "terminee") else 0

    @property
    def commission_montant(self):
        """Ce que le site garde : les frais de service ajoutes au prix du proprietaire.
        (Anciennes reservations, sans part figee : le pourcentage etait retenu sur le total.)"""
        if self.part_hote is not None:
            return max(0, self.total - self.part_hote)
        return int(round(self.total * self.taux_commission / 100.0))

    @property
    def part_proprietaire(self):
        """Ce que le proprietaire touche en tout pour ce sejour (versement du site + solde regle sur place)."""
        return self.total - self.commission_montant

    @property
    def du_proprietaire(self):
        """Encaisse moins les frais de service. Negatif : le proprietaire, qui a touche le solde sur place, doit la difference."""
        return self.encaisse - self.commission_montant

    @property
    def versement_etat(self):
        """verse | a_verser (le client est arrive, l'argent est la) | a_venir | rien (refusee, annulee, en attente)."""
        if self.versement_le:
            return "verse"
        if self.statut not in ("acompte", "terminee"):
            return "rien" if self.statut in ("refusee", "annulee", "en_attente") else "a_venir"
        return "a_verser" if self.arrivee < date.today() else "a_venir"


class Evenement(db.Model):
    """Journal d'une reservation : chaque changement, par qui et quand. Jamais modifie, jamais efface."""
    id = db.Column(db.Integer, primary_key=True)
    reservation_id = db.Column(db.Integer, db.ForeignKey("reservation.id"), nullable=False, index=True)
    quand = db.Column(db.DateTime, default=datetime.utcnow)
    acteur = db.Column(db.String(120), default="")
    type = db.Column(db.String(30), default="")
    detail = db.Column(db.Text, default="")
    reservation = db.relationship("Reservation", backref=db.backref("evenements", order_by="Evenement.quand", cascade="all, delete-orphan"))


def acteur_courant():
    try:
        u = getattr(g, "utilisateur", None)
    except RuntimeError:
        u = None
    return (u.libelle + (" (admin)" if u.role == "admin" else " (propriétaire)")) if u else "équipe"


def journaliser(r, type_, detail="", acteur=None, quand=None):
    """Ajoute une ligne au journal de la reservation. acteur : 'client', 'propriétaire', 'automatique', 'passerelle'
    ou, par defaut, la personne connectee."""
    db.session.add(Evenement(reservation=r, type=type_, detail=detail, acteur=acteur or acteur_courant(), quand=quand or datetime.utcnow()))


def poser_statut(r, statut, par=None):
    """Change le statut en tenant a jour les dates qui en dependent (annulation, encaissement)."""
    maintenant = datetime.utcnow()
    r.statut = statut
    r.modifie_le = maintenant
    if statut in STATUTS_ANNULES:
        r.annulee_le = maintenant
        r.annulee_par = par or ("equipe" if acteur_courant() != "équipe" else "inconnu")
    if statut in ("acompte", "terminee") and not r.encaisse_le:
        r.encaisse_le = maintenant


class Avis(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    maison_id = db.Column(db.Integer, db.ForeignKey("maison.id"), nullable=False)
    auteur = db.Column(db.String(120), nullable=False)
    ville = db.Column(db.String(120), default="")
    periode = db.Column(db.String(20), default="")
    note = db.Column(db.Integer, default=8)
    note_proprete = db.Column(db.Integer)
    note_emplacement = db.Column(db.Integer)
    note_communication = db.Column(db.Integer)
    note_qualite_prix = db.Column(db.Integer)
    texte = db.Column(db.Text, default="")
    approuve = db.Column(db.Boolean, default=False)
    verifie = db.Column(db.Boolean, default=False)  # rattache a un sejour reellement effectue
    reservation_id = db.Column(db.Integer)
    cree_le = db.Column(db.DateTime, default=datetime.utcnow)

    @property
    def criteres(self):
        return [(c, getattr(self, "note_" + c)) for c in CRITERES_AVIS if getattr(self, "note_" + c)]


CATEGORIES_ADRESSES = ["restaurant", "cafe", "loisir", "shopping", "visite"]


class Adresse(db.Model):
    """Une bonne adresse d'une destination : restaurant, cafe, plage ou loisir, boutique, lieu a voir.
    Importee d'OpenStreetMap puis triee par l'equipe (masquer, corriger, ajouter)."""
    id = db.Column(db.Integer, primary_key=True)
    destination_id = db.Column(db.Integer, db.ForeignKey("destination.id"), nullable=False)
    categorie = db.Column(db.String(20), default="restaurant")
    nom = db.Column(db.String(160), nullable=False)
    nom_ar = db.Column(db.String(160), default="")
    nom_en = db.Column(db.String(160), default="")
    detail = db.Column(db.String(160), default="")  # cuisine, type de boutique, nature du lieu
    lat = db.Column(db.Float)
    lng = db.Column(db.Float)
    telephone = db.Column(db.String(40), default="")
    site_web = db.Column(db.String(200), default="")
    osm_id = db.Column(db.String(40), default="")  # "node/123" ; vide pour une adresse saisie a la main
    score = db.Column(db.Integer, default=0)  # richesse de la fiche OSM : sert au tri
    ordre = db.Column(db.Integer, default=0)
    actif = db.Column(db.Boolean, default=True)
    source = db.Column(db.String(10), default="osm")  # osm | equipe
    maj_le = db.Column(db.DateTime, default=datetime.utcnow)
    destination = db.relationship("Destination", backref=db.backref("adresses", cascade="all, delete-orphan"))

    def nom_l(self, langue):
        if langue == "ar":
            return self.nom_ar or self.nom
        if langue == "en" and self.nom_en:
            return self.nom_en
        if re.search(r"[\u0600-\u06FF]", self.nom or "") and (self.nom_en or ""):  # nom arabe seulement : on prefere l'ecriture latine
            return self.nom_en
        return self.nom

    def detail_texte(self):
        d = (self.detail or "").replace(";", ", ").replace("_", " ")
        return "" if d in ("restaurant", "cafe", "fast food", "attraction", "yes") else d

    def lien_google(self):
        ville = self.destination.nom if self.destination else "Tunisie"
        return "https://www.google.com/maps/search/?api=1&query=" + quote("%s, %s, Tunisie" % (self.nom, ville))

    def lien_itineraire(self):
        return "https://www.google.com/maps/dir/?api=1&destination=%s,%s&travelmode=walking" % (self.lat, self.lng)


class Experience(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    cle = db.Column(db.String(60), unique=True, nullable=False)
    titre = db.Column(db.String(200), nullable=False)
    titre_ar = db.Column(db.String(200), default="")
    titre_en = db.Column(db.String(200), default="")
    categorie = db.Column(db.String(30), default="mer")  # mer | patrimoine | table | culture
    duree = db.Column(db.String(40), default="")
    prix = db.Column(db.String(60), default="")
    texte = db.Column(db.Text, default="")
    texte_ar = db.Column(db.Text, default="")
    texte_en = db.Column(db.Text, default="")
    quartier_cle = db.Column(db.String(60), default="")
    destination_id = db.Column(db.Integer, db.ForeignKey("destination.id"))
    destination = db.relationship("Destination", backref="experiences")
    lat = db.Column(db.Float, default=36.848)
    lng = db.Column(db.Float, default=11.094)
    ordre = db.Column(db.Integer, default=0)
    actif = db.Column(db.Boolean, default=True)

    def titre_l(self, langue):
        if langue != "fr":
            return getattr(self, "titre_" + langue, "") or self.titre
        return self.titre

    def texte_l(self, langue):
        if langue != "fr":
            return getattr(self, "texte_" + langue, "") or self.texte
        return self.texte


class DemandeProprietaire(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    nom = db.Column(db.String(120), nullable=False)
    telephone = db.Column(db.String(30), nullable=False)
    email = db.Column(db.String(120), default="")
    adresse = db.Column(db.String(200), default="")
    message = db.Column(db.Text, default="")
    traite = db.Column(db.Boolean, default=False)
    cree_le = db.Column(db.DateTime, default=datetime.utcnow)


# ---------------------------------------------------------------------------
# Outils
# ---------------------------------------------------------------------------

def slugifier(texte):
    texte = unicodedata.normalize("NFKD", texte or "").encode("ascii", "ignore").decode()
    texte = re.sub(r"[^a-zA-Z0-9]+", "-", texte).strip("-").lower()
    return texte or uuid.uuid4().hex[:8]


def lire_date(valeur):
    try:
        return date.fromisoformat((valeur or "").strip())
    except ValueError:
        return None


def entier(valeur, defaut=0):
    try:
        return int(str(valeur).strip())
    except (TypeError, ValueError):
        return defaut


def parametres():
    p = Parametres.query.first()
    if not p:
        p = Parametres()
        db.session.add(p)
        db.session.commit()
    return p


def numero_demande():
    """DK-7 lettres/chiffres lisibles, sans ambiguite O/0 ni I/1."""
    alphabet = "ABCDEFGHJKLMNPQRSTUVWXYZ23456789"
    while True:
        n = "DK-" + "".join(secrets.choice(alphabet) for _ in range(6))
        if not Reservation.query.filter_by(numero=n).first():
            return n


def normaliser_telephone(t):
    """+216 98 123 456, 98123456, 0021698123456 -> +21698123456 : une seule ecriture par numero."""
    chiffres = re.sub(r"\D", "", t or "")
    if chiffres.startswith("00"):
        chiffres = chiffres[2:]
    if len(chiffres) == 8:
        chiffres = "216" + chiffres
    return "+" + chiffres if chiffres else ""


def telephone_valide(t):
    return 10 <= len(normaliser_telephone(t)) <= 16


ETAGE_MAX = 20
# Les logements ou l'etage compte : on le demande, et il est obligatoire pour un appartement ou un studio
TYPES_A_ETAGE = ("appartement", "studio", "etage", "duplex")
TYPES_ETAGE_OBLIGATOIRE = ("appartement", "studio")


def lire_etage(valeur):
    """Le champ « etage » d'un formulaire : vide -> None (non indique), sinon 0 (rez-de-chaussee) a ETAGE_MAX."""
    valeur = (valeur or "").strip()
    if not re.fullmatch(r"\d{1,2}", valeur):
        return None
    return min(ETAGE_MAX, int(valeur))


def attribuer_proprietaire(m, nom, telephone):
    """Depuis l'administration : met la maison sur le compte de son vrai proprietaire, retrouve par son numero
    ou cree s'il n'existe pas encore. Renvoie un message d'erreur, ou None."""
    nom = " ".join((nom or "").split())[:120]
    telephone = normaliser_telephone(telephone)
    if len(nom) < 2:
        return "Indiquez le nom du propriétaire de la maison (champ « Propriétaire »)."
    if not telephone_valide(telephone):
        return "Le numéro WhatsApp du propriétaire ne semble pas valide."
    u = Utilisateur.query.filter(Utilisateur.telephone == telephone).first()
    if u is None:
        u = Utilisateur(nom=nom, telephone=telephone, role="proprietaire", actif=True,
                        mot_de_passe=generate_password_hash(secrets.token_urlsafe(24)))
        db.session.add(u)
        db.session.flush()
    elif not u.nom:
        u.nom = nom
    m.utilisateur_id = u.id
    m.proprietaire = nom
    m.proprietaire_whatsapp = telephone
    return None


def message_acces_proprietaire(m):
    """Le message que l'equipe envoie au proprietaire dont elle a saisi la maison : le lien pour choisir son mot de passe."""
    u = m.utilisateur
    lien = lien_reinit(u)
    site = g.parametres.nom_site
    return ("Bonjour %s, votre maison « %s » est enregistrée sur %s. Pour entrer dans votre espace (calendrier, demandes de "
            "réservation), choisissez votre mot de passe ici (lien valable %d heures) :\n%s\nEnsuite, connectez-vous avec "
            "votre numéro %s.\n\n"
            "مرحبا، تم تسجيل منزلك « %s » على %s. للدخول إلى فضائك (الرزنامة وطلبات الحجز) اختر كلمة السر من هنا "
            "(الرابط صالح %d ساعة) :\n%s\nثم ادخل برقم هاتفك %s."
            % (u.nom or "", m.titre, site, REINIT_VALIDITE_H, lien, u.telephone,
               m.titre_ar or m.titre, site, REINIT_VALIDITE_H, lien, u.telephone))


def lien_acces_proprietaire(m):
    """Le lien WhatsApp pret a envoyer, ou vide si la maison n'est pas sur le compte d'un proprietaire joignable."""
    u = m.utilisateur if m.utilisateur_id else None
    if not u or u.role == "admin" or not u.telephone:
        return ""
    return "https://wa.me/%s?text=%s" % (re.sub(r"\D", "", u.telephone), quote(message_acces_proprietaire(m)))


def trouver_utilisateur(identifiant):
    """Un compte par son e-mail ou par son numero de telephone (sous n'importe quelle ecriture)."""
    identifiant = (identifiant or "").strip()
    if not identifiant:
        return None
    if "@" in identifiant:
        return Utilisateur.query.filter(func.lower(Utilisateur.email) == identifiant.lower()).first()
    return Utilisateur.query.filter(Utilisateur.telephone == normaliser_telephone(identifiant)).first()


def texte_historique(r, lg):
    """L'historique de la reservation en langage client, dans sa langue : pas de note interne,
    pas de versement au proprietaire, pas d'auteur ; seulement les etapes qui le concernent."""
    lg = lg if lg in LANGUES else "fr"
    lignes = ["%s %s · %s" % (traduire("hist_titre", lg), r.numero, r.maison.titre_l(lg)),
              "%s → %s" % (r.arrivee.strftime("%d/%m/%Y"), r.depart.strftime("%d/%m/%Y")), ""]
    for e in r.evenements:
        if e.type in ("note", "versement", "whatsapp", "blocage"):
            continue
        if e.type == "remboursement":
            cle = "hist_remboursement" if (r.rembourse_montant or 0) > 0 else "hist_remboursement_zero"
            if "annulé" in (e.detail or "") and "Remboursement annulé" in e.detail:
                continue
            libelle = traduire(cle, lg) + ((" : %d DT" % r.rembourse_montant) if (r.rembourse_montant or 0) > 0 and cle == "hist_remboursement" else "")
        else:
            libelle = traduire("hist_" + e.type, lg) if ("hist_" + e.type) in TEXTES else traduire("hist_statut", lg)
        lignes.append("• %s — %s" % ((e.quand + timedelta(hours=1)).strftime("%d/%m/%Y %H:%M"), libelle))
    lignes += ["", "%s : %s" % (traduire("hist_statut_actuel", lg), traduire("statut_" + r.statut, lg))]
    if r.paye:
        lignes.append("%s : %d DT" % (traduire("hist_paye", lg), r.paye))
    if r.a_rembourser:
        lignes.append(traduire("hist_a_rembourser", lg))
    lignes += ["", traduire("hist_fin", lg), g.parametres.nom_site if hasattr(g, "parametres") else ""]
    return "\n".join(lignes).strip()


def lien_whatsapp(numero, texte):
    numero = normaliser_telephone(numero).lstrip("+")   # avec l'indicatif : un numero a 8 chiffres n'ouvre pas la bonne conversation
    return "https://wa.me/%s?text=%s" % (numero, quote(texte))


# ---------------------------------------------------------------------------
# Messages WhatsApp automatiques (Kapso, qui relaie l'API WhatsApp de Meta). Hors d'une conversation
# ouverte, WhatsApp n'accepte que des modeles approuves : un pour la demande a accepter ou refuser
# (deux boutons), un pour la reservation confirmee tout de suite.
# ---------------------------------------------------------------------------
KAPSO_URL = os.environ.get("KAPSO_URL", "https://api.kapso.ai/meta/whatsapp/v24.0").rstrip("/")
MODELE_WA_DEMANDE = "ikrilidar_demande_reservation"
MODELE_WA_CONFIRMEE = "ikrilidar_reservation_confirmee"
MODELE_WA_PAIEMENT_HOTE = "ikrilidar_paiement_recu_proprietaire"  # paiement recu : client, telephone, piece d'identite, argent
MODELE_WA_CLIENT_ACCEPTEE = "ikrilidar_client_acceptee"          # demande acceptee : montant a regler, delai, bouton vers le suivi
MODELE_WA_CLIENT_PAIEMENT = "ikrilidar_client_paiement_recu"     # paiement recu : reservation ferme
MODELE_WA_CLIENT_NON_RETENUE = "ikrilidar_client_non_retenue"    # refusee, expiree, annulee : avec le motif
# Location a l'annee : ni nuits ni part a verser, mais une date d'entree, un loyer mensuel et ce qui se remet a l'entree
MODELE_WA_ANNEE_DEMANDE = "ikrilidar_annee_demande"
MODELE_WA_ANNEE_CONFIRMEE = "ikrilidar_annee_confirmee_proprietaire"
MODELE_WA_ANNEE_PAIEMENT_HOTE = "ikrilidar_annee_paiement_proprietaire"
MODELE_WA_ANNEE_CLIENT_ACCEPTEE = "ikrilidar_annee_client_acceptee"
MODELE_WA_ANNEE_CLIENT_PAIEMENT = "ikrilidar_annee_client_paiement"
MODELE_WA_ALERTE_EQUIPE = "ikrilidar_alerte_equipe"               # l'equipe suit chaque demande sur son propre telephone
MOTIFS_WA_CLIENT = {
    "dates_prises": "ces dates viennent d'être réservées par un autre client",
    "expiree": "le propriétaire n'a pas répondu dans le délai, vous n'avez rien à payer",
    "delai_paiement": "le paiement n'a pas été reçu dans le délai, les dates sont libérées",
    "annulee_hote": "le propriétaire a dû annuler, tout paiement déjà fait vous est remboursé",
    "refusee": "le propriétaire n'est pas disponible à ces dates, vous n'avez rien à payer",
    "annulee": "la réservation a été annulée",
}
LANGUE_MODELES_WA = "fr"


def whatsapp_auto_actif(p=None):
    p = p or getattr(g, "parametres", None) or Parametres.query.first()
    return bool(p and p.kapso_cle and p.kapso_numero_id and not p.whatsapp_manuel)


def texte_modele(valeur, maxi=120):
    """Une valeur de modele : WhatsApp refuse les retours a la ligne, les tabulations et les longs blancs."""
    return (re.sub(r"\s+", " ", str(valeur if valeur is not None else "")).strip() or "-")[:maxi]


def envoyer_modele_whatsapp(numero, modele, champs, boutons=(), p=None):
    """Envoie un modele approuve a un numero. champs : [(nom, valeur)] du corps ; boutons : la fin du lien
    de chaque bouton. Retourne (ok, detail) : l'identifiant du message, ou la raison du refus."""
    p = p or getattr(g, "parametres", None) or Parametres.query.first()
    if not whatsapp_auto_actif(p):
        return False, "WhatsApp automatique non réglé"
    destinataire = re.sub(r"\D", "", normaliser_telephone(numero))
    if not 10 <= len(destinataire) <= 15:
        return False, "numéro invalide"
    composants = [{"type": "body", "parameters": [{"type": "text", "parameter_name": nom, "text": texte_modele(valeur)}
                                                  for nom, valeur in champs]}]
    for i, suffixe in enumerate(boutons):
        composants.append({"type": "button", "sub_type": "url", "index": str(i),
                           "parameters": [{"type": "text", "text": texte_modele(suffixe, 200)}]})
    charge = json.dumps({"messaging_product": "whatsapp", "to": destinataire, "type": "template",
                         "template": {"name": modele, "language": {"code": LANGUE_MODELES_WA}, "components": composants}}).encode()
    req = Request("%s/%s/messages" % (KAPSO_URL, quote(p.kapso_numero_id.strip(), safe="")), data=charge, method="POST",
                  headers={"X-API-Key": p.kapso_cle.strip(), "Content-Type": "application/json"})
    try:
        with urlopen(req, timeout=8) as rep:
            donnees_rep = json.loads(rep.read().decode("utf-8", "replace") or "{}")
        messages = donnees_rep.get("messages") or [{}]
        return True, str(messages[0].get("id") or "envoyé")[:80]
    except Exception as e:
        detail = str(getattr(e, "reason", "") or e)
        try:   # Meta explique le refus : modele pas encore approuve, numero sans WhatsApp, cle refusee...
            erreur = json.loads(e.read().decode("utf-8", "replace")).get("error") or {}
            if isinstance(erreur, dict):
                detail = "%s %s" % (erreur.get("message") or detail, (erreur.get("error_data") or {}).get("details") or "")
            elif erreur:
                detail = str(erreur)
        except Exception:
            pass
        app.logger.warning("WhatsApp automatique non parti (%s, %s) : %s", modele, destinataire[-4:], detail)
        return False, detail.strip()[:200]


TELEGRAM_URL = os.environ.get("TELEGRAM_URL", "https://api.telegram.org").rstrip("/")


def telegram_regle(p=None):
    p = p or getattr(g, "parametres", None) or Parametres.query.first()
    return bool(p and p.telegram_jeton and p.telegram_chat_id)


def appel_telegram(methode, donnees_appel=None, p=None, jeton=None):
    """Un appel au robot Telegram. Retourne (ok, resultat ou explication) ; le jeton n'est jamais ecrit dans un message."""
    jeton = (jeton or (p.telegram_jeton if p else "") or "").strip()
    if not re.fullmatch(r"\d{5,15}:[A-Za-z0-9_-]{20,80}", jeton):
        return False, "le jeton du robot n'a pas la bonne forme (il ressemble à 123456789:AAH…)"
    req = Request("%s/bot%s/%s" % (TELEGRAM_URL, jeton, methode), data=json.dumps(donnees_appel or {}).encode(),
                  method="POST", headers={"Content-Type": "application/json"})
    try:
        with urlopen(req, timeout=8) as rep:
            reponse = json.loads(rep.read().decode("utf-8", "replace") or "{}")
        return bool(reponse.get("ok")), reponse.get("result")
    except Exception as e:
        code, detail = getattr(e, "code", None), ""
        try:
            detail = str(json.loads(e.read().decode("utf-8", "replace")).get("description") or "")
        except Exception:
            pass
        if code in (401, 404):
            return False, "Telegram ne reconnaît pas ce jeton : recopiez-le depuis BotFather"
        if code == 409:
            return False, "ce robot est déjà branché sur un autre site : créez un robot à part pour Ikrilidar"
        if code == 403:
            return False, "le robot ne peut plus vous écrire : rouvrez-le dans Telegram et appuyez sur Démarrer"
        return False, (detail or "Telegram ne répond pas, réessayez dans un instant")[:160]


def envoyer_telegram(texte, lien="", libelle="Ouvrir", p=None, autres=()):
    """Un message a l'equipe sur Telegram, avec un bouton vers la page a ouvrir et, au besoin, d'autres boutons
    (libelle, lien) : ecrire au proprietaire ou au client sur WhatsApp. Retourne (ok, explication)."""
    p = p or getattr(g, "parametres", None) or Parametres.query.first()
    if not telegram_regle(p):
        return False, "Telegram n'est pas relié"
    message = {"chat_id": p.telegram_chat_id, "text": texte[:3900], "disable_web_page_preview": True}
    # Telegram refuse les boutons vers une adresse locale
    boutons = [[{"text": t, "url": u}] for t, u in list(autres) + [(libelle, lien)] if u and u.startswith("https://")]
    if boutons:
        message["reply_markup"] = {"inline_keyboard": boutons}
    ok, detail = appel_telegram("sendMessage", message, p=p)
    if not ok and len(boutons) > 1:   # un lien WhatsApp trop long pour Telegram : l'alerte part quand meme, avec la fiche
        message["reply_markup"] = {"inline_keyboard": boutons[-1:]}
        ok, detail = appel_telegram("sendMessage", message, p=p)
    if not ok:
        app.logger.warning("Alerte Telegram non partie : %s", detail)
    return ok, "" if ok else str(detail)


def code_liaison_telegram(jeton):
    """Le code a envoyer au robot pour relier sa conversation : personne d'autre ne le connait."""
    return "%06d" % (int(hmac.new(str(app.secret_key).encode(), (jeton or "").encode(), hashlib.sha256).hexdigest(), 16) % 1000000)


def relier_telegram(p):
    """Cherche, parmi les derniers messages recus par le robot, celui qui porte le code : c'est la conversation a prevenir."""
    ok, robot = appel_telegram("getMe", p=p)
    if not ok:
        return False, str(robot)
    p.telegram_robot = (robot or {}).get("username") or ""
    ok, messages = appel_telegram("getUpdates", {"timeout": 0, "allowed_updates": ["message"]}, p=p)
    if not ok:
        db.session.commit()
        return False, str(messages)
    code = code_liaison_telegram(p.telegram_jeton)
    for m in reversed([u.get("message") or {} for u in (messages or [])]):
        if code in (m.get("text") or "") and (m.get("chat") or {}).get("id"):
            p.telegram_chat_id = str(m["chat"]["id"])
            p.telegram_contact = ((m.get("chat") or {}).get("title") or (m.get("from") or {}).get("first_name") or "")[:80]
            db.session.commit()
            return True, p.telegram_contact
    db.session.commit()
    return False, "le robot n'a pas reçu le code %s : ouvrez @%s dans Telegram, envoyez-lui ce code, puis recommencez" % (code, p.telegram_robot or "votre robot")


def alerter_equipe_telegram(titre, lignes=(), lien="", libelle="Ouvrir"):
    """Une alerte libre (nouveau proprietaire, annonce a valider...). Ne bloque jamais rien."""
    try:
        if telegram_regle():
            envoyer_telegram("🔔 %s\n%s" % (titre, "\n".join(l for l in lignes if l)), lien, libelle)
    except Exception:
        app.logger.exception("Alerte Telegram : erreur inattendue")


def alerte_equipe_reglee(p=None):
    """Un numero d'alerte est donne et ce n'est pas celui du site : WhatsApp n'ecrit pas au numero qui envoie."""
    p = p or getattr(g, "parametres", None) or Parametres.query.first()
    numero = re.sub(r"\D", "", normaliser_telephone(p.alerte_whatsapp or "")) if p else ""
    return bool(numero) and whatsapp_auto_actif(p) and numero != re.sub(r"\D", "", normaliser_telephone(p.whatsapp or ""))


def alerter_equipe(r, evenement, auto="", manuel="", ecrire=(), motif="", toujours=()):
    """Previent l'equipe de ce qui vient d'arriver a une reservation, avec un bouton vers sa fiche : sur Telegram
    et, si un second numero est donne, sur WhatsApp. auto : ce que le site a deja fait tout seul ; manuel : ce qu'il
    reste a faire a la main quand les messages WhatsApp automatiques sont coupes ; ecrire : a qui ("proprietaire",
    "client") un bouton ouvre alors WhatsApp avec le message deja ecrit ; motif : pourquoi la demande n'aboutit pas.
    Un message qui ne part pas ne bloque jamais rien : c'est note au journal."""
    try:
        p = getattr(g, "parametres", None) or Parametres.query.first()
        a_la_main = not whatsapp_auto_actif(p)
        rates = []
        if telegram_regle(p):
            hote = proprietaire_de(r.maison)
            lignes = ["🔔 %s%s" % (evenement, " : " + auto if auto and not a_la_main else ""),
                      "👉 À vous : %s" % manuel if manuel and (a_la_main or toujours) else "",
                      "🧾 Demande %s" % r.numero, "🏠 %s" % r.maison.titre,
                      "📅 %s" % (periode_texte(r)[0].upper() + periode_texte(r)[1:]),
                      "👤 Client : %s, tél. %s" % (r.nom, r.telephone),
                      "🔑 Propriétaire : %s%s" % (hote["nom"] or "—", ", tél. " + hote["lisible"] if hote["lisible"] else ""),
                      "💰 À régler par le client : %d DT%s" % (r.a_payer, " (frais de service ; loyer %d DT / mois, payé au propriétaire)" % loyer_mensuel(r)
                                                                 if r.maison.annuelle else "")]
            if r.maison.entree_annee:
                e = r.maison.entree_annee
                lignes.append("🗝 À l'entrée, au propriétaire : %d mois d'avance%s = %d DT" % (
                    e["mois_avance"], " + %d mois de caution" % e["mois_caution"] if e["mois_caution"] else "", e["proprietaire"]))
            autres = []
            rate = set(getattr(r, "_wa_rate", ())) if not a_la_main else set()
            r._wa_rate = set()
            if rate:   # mode automatique, mais un message n'est pas parti : il se rattrape d'un appui
                qui = " et ".join(n for c, n in (("proprietaire", "au propriétaire"), ("client", "au client")) if c in rate)
                lignes.insert(1, "⚠️ Le WhatsApp automatique %s n'est pas parti : écrivez-lui avec le bouton ci-dessous." % qui)
            if a_la_main or rate or toujours:   # les messages prets a envoyer, d'un appui
                ecrire = tuple(ecrire) if a_la_main else tuple(rate | set(toujours))
                if "proprietaire" in ecrire and hote["chiffres"]:
                    autres.append(("Écrire au propriétaire sur WhatsApp", lien_whatsapp(
                        hote["chiffres"], message_hote_annulation(r) if r.statut in STATUTS_ANNULES else message_hote(r))))
                if "client" in ecrire and r.telephone:
                    autres.append(("Écrire au client sur WhatsApp", lien_whatsapp(normaliser_telephone(r.telephone), message_client(r, p, motif))))
            ok, detail = envoyer_telegram("\n".join(l for l in lignes if l), "%s/admin/reservations/%d" % (racine_site(), r.id),
                                          "Ouvrir la fiche", p=p, autres=autres)
            if not ok:
                rates.append("Telegram : %s" % detail)
        if alerte_equipe_reglee(p):
            ok, detail = envoyer_modele_whatsapp(p.alerte_whatsapp, MODELE_WA_ALERTE_EQUIPE, [
                ("evenement", evenement + (" : " + auto if auto else "")), ("numero", r.numero), ("maison", r.maison.titre),
                ("arrivee", jour_court(r.arrivee)), ("depart", jour_court(r.depart)), ("client", r.nom), ("telephone", r.telephone),
                ("montant", r.a_payer)], boutons=["reservations/%d" % r.id], p=p)
            if not ok:
                rates.append("WhatsApp : %s" % detail)
        if rates:
            journaliser(r, "alerte", "Alerte à l'équipe non partie (%s)." % " ; ".join(rates), acteur="automatique")
            db.session.commit()
        return not rates
    except Exception:
        db.session.rollback()
        app.logger.exception("Alerte équipe : erreur inattendue pour %s", r.numero)
        return False


def periode_texte(r, lg="fr"):
    """« du 12/07/2027 au 15/07/2027 », ou, a l'annee, la date d'entree souhaitee (il n'y a ni nuits ni date de fin)."""
    i = ["fr", "ar", "en"].index(lg if lg in ("fr", "ar", "en") else "fr")
    if r.maison.annuelle:
        return ("location à l'année, entrée souhaitée le %s", "كراء سنوي، تاريخ الدخول المطلوب %s", "yearly rental, move-in wanted on %s")[i] % jour_court(r.arrivee)
    return ("du %s au %s", "من %s إلى %s", "from %s to %s")[i] % (jour_court(r.arrivee), jour_court(r.depart))


def loyer_mensuel(r):
    return r.maison.prix_mois or r.maison.prix_base or 0


def message_client(r, p=None, motif=""):
    """Le texte pret a envoyer au client sur WhatsApp, dans sa langue : ou en est sa demande, ce qu'il doit regler
    et avant quand, les moyens de paiement, son lien de suivi ; ou pourquoi elle n'aboutit pas."""
    p = p or getattr(g, "parametres", None) or Parametres.query.first()
    lg = r.langue if r.langue in LANGUES else "fr"
    choisir = lambda fr, ar, en: (fr, ar, en)[["fr", "ar", "en"].index(lg)]
    annee = r.maison.annuelle
    sejour = ("« %s » (%s)" if annee else "« %s » %s") % (r.maison.titre_l(lg), periode_texte(r, lg))
    loyer = choisir("Ce montant correspond aux frais de service. Le loyer (%d DT / mois) se règle directement au propriétaire.",
                    "هذا المبلغ هو معلوم الخدمة. الكراء (%d د.ت في الشهر) يُدفع مباشرة للمالك.",
                    "This amount is the service fee. The rent (%d TND / month) is paid directly to the owner.") % loyer_mensuel(r)
    suivi = racine_site() + url_for("suivi", numero=r.numero)
    bonjour = choisir("Bonjour %s, c'est %s.", "مرحباً %s، معك %s.", "Hello %s, this is %s.") % (r.nom, p.nom_site)
    if r.statut == "confirmee":
        lignes = [bonjour + " " + choisir("Bonne nouvelle : votre demande %s pour %s est acceptée ✅", "خبر سار: تم قبول طلبك %s للبيت %s ✅",
                                           "Good news: your request %s for %s is accepted ✅") % (r.numero, sejour),
                  traduire("mail_payer_avant", lg) % (r.a_payer, heure_tunis(r.limite_paiement()) if lg == "fr"
                                                      else heure_tunis(r.limite_paiement()).replace(" à ", " – "))]
        if annee:
            lignes.insert(2, loyer)
            if phrase_entree(r.maison, lg):
                lignes.insert(3, phrase_entree(r.maison, lg))
        if p.rib:
            lignes.append(choisir("Virement bancaire (RIB) : %s", "تحويل بنكي (RIB): %s", "Bank transfer (RIB): %s") % p.rib)
        if p.d17:
            lignes.append("D17 : %s" % p.d17)
        lignes += [traduire("mail_reference", lg) % r.numero, "%s %s" % (traduire("mail_suivi", lg), suivi)]
    elif r.statut in STATUTS_PAYES:
        lignes = [bonjour + " " + choisir("Votre réservation %s pour %s est confirmée 🎉", "تم تأكيد حجزك %s للبيت %s 🎉",
                                           "Your booking %s for %s is confirmed 🎉") % (r.numero, sejour),
                  loyer if annee else traduire("mail_recu", lg) % r.solde_arrivee, "%s %s" % (traduire("mail_suivi", lg), suivi)]
    elif r.statut in STATUTS_ANNULES:
        cle = "mail_" + (motif or r.statut)
        raison = traduire(cle, lg) if cle in TEXTES else choisir(
            "Le propriétaire n'est pas disponible à ces dates. Rien ne vous est demandé.", "المالك غير متاح في هذه التواريخ. لا يُطلب منك أي شيء.",
            "The owner is not available on these dates. Nothing is asked of you.")
        lignes = [bonjour + " " + choisir("Votre demande %s pour %s n'a pas abouti.", "لم يكتمل طلبك %s للبيت %s.",
                                           "Your request %s for %s did not go through.") % (r.numero, sejour),
                  raison, "%s %s" % (traduire("mail_autres_maisons", lg), racine_site() + url_for("maisons"))]
    else:
        lignes = [bonjour + " " + choisir("Nous avons bien reçu votre demande %s pour %s. Le propriétaire doit la confirmer : vous ne payez rien pour le moment.",
                                           "وصلنا طلبك %s للبيت %s. يجب أن يؤكده المالك: لا تدفع شيئاً الآن.",
                                           "We received your request %s for %s. The owner has to confirm it: you pay nothing for now.") % (r.numero, sejour),
                  "%s %s" % (traduire("mail_suivi", lg), suivi)]
    return "\n".join(lignes)


def message_hote_annulation(r):
    """Le mot a envoyer au proprietaire quand une demande qu'il connaissait tombe : ses dates sont de nouveau libres."""
    return ("Bonjour, la demande pour « %s » (%s) est annulée : %s.\n%s"
            % (r.maison.titre, periode_texte(r), "la maison est de nouveau proposée" if r.maison.annuelle else "ces dates sont de nouveau libres dans votre calendrier",
               (getattr(g, "parametres", None) or Parametres.query.first()).nom_site))


def proprietaire_de(m):
    """Qui joindre pour cette maison : le nom et le telephone du proprietaire, pour l'administration."""
    compte = m.utilisateur if m.utilisateur_id and m.utilisateur and m.utilisateur.role == "proprietaire" else None
    nom = (compte.libelle if compte else "") or m.proprietaire or ""
    telephone = normaliser_telephone(m.proprietaire_whatsapp or (compte.telephone if compte else "") or "")
    c = telephone.lstrip("+")
    lisible = "+216 %s %s %s" % (c[3:5], c[5:8], c[8:]) if len(c) == 11 and c.startswith("216") else telephone
    return {"nom": nom, "telephone": telephone, "chiffres": c, "lisible": lisible,
            "email": (compte.email if compte else "") or "", "compte": bool(compte)}


def numero_whatsapp_hote(m):
    return m.proprietaire_whatsapp or (m.utilisateur.telephone if m.utilisateur_id and m.utilisateur else "") or ""


def jour_court(d):
    return d.strftime("%d/%m/%Y")


STATUTS_PAYES = ("acompte", "terminee")
CONTACT_APRES_PAIEMENT = "communiqué après le paiement"
MOTS_NOM_COLLECTIF = ("famille", "mme", "m.", "mr", "dr", "si", "hadj", "lalla", "dar", "maison", "villa", "résidence", "residence")


def lire_piece_identite(valeur):
    """Un numero de carte d'identite (8 chiffres en Tunisie) ou de passeport, nettoye ; "" s'il n'est pas plausible."""
    v = re.sub(r"[^A-Za-z0-9]", "", valeur or "").upper()
    return v if 5 <= len(v) <= 20 else ""


def contact_client_visible(r):
    """Comme sur les grandes plateformes : le proprietaire ne recoit le nom complet, le telephone et l'e-mail du
    client qu'une fois le paiement recu. Avant, tout passe par le site, et personne ne traite en direct."""
    return r.statut in STATUTS_PAYES


def voit_contact_client(r):
    """Pour les pages de l'espace connecte : l'equipe voit toujours, le proprietaire apres le paiement."""
    u = getattr(g, "utilisateur", None)
    return bool(u and u.role == "admin") or contact_client_visible(r)


def prenom_client(r):
    mots = (r.nom or "").split()
    return mots[0] if mots else "Client"


def masquer_contacts(texte):
    """Retire d'un texte libre les numeros de telephone, adresses e-mail et liens qu'on y aurait glisses."""
    t = re.sub(r"[\w.+-]+@[\w-]+(?:\.[\w-]+)+", "•••", texte or "")
    t = re.sub(r"(?:https?://|www\.)[^\s,;]+", "•••", t)
    t = re.sub(r"\+?\d(?:[\s.\-/]*\d){5,}", "•••", t)
    return t.strip()


def nom_public_hote(m):
    """Le nom du proprietaire tel que le voit un visiteur : le prenom et l'initiale du nom, pas de quoi le retrouver."""
    mots = (m.proprietaire or "").split()
    if len(mots) < 2 or mots[0].lower() in MOTS_NOM_COLLECTIF:
        return m.proprietaire or ""
    return "%s %s." % (mots[0], mots[-1][:1].upper())


def a_l_entree_texte(m, total=False):
    """Pour les modeles WhatsApp : ce qui se remet au proprietaire a l'entree, sur une seule ligne."""
    e = m.entree_annee
    if not e:
        return "à convenir avec le propriétaire" if total else "à convenir avec le locataire"
    texte = "%d mois d'avance%s, soit %d DT" % (e["mois_avance"], " + %d mois de caution" % e["mois_caution"] if e["mois_caution"] else "", e["proprietaire"])
    return texte + " (total à prévoir avec les frais de service : %d DT)" % e["total"] if total else texte


def wa_rate(r, qui):
    """Retient, le temps de la requete, qu'un WhatsApp automatique n'est pas parti : l'alerte a l'equipe proposera de l'ecrire a la main."""
    r._wa_rate = set(getattr(r, "_wa_rate", ())) | {qui}


def prevenir_hote_whatsapp(r):
    """Le proprietaire recoit tout seul, sur WhatsApp, la demande avec ses boutons Accepter / Refuser
    (ou la reservation confirmee). Le resultat est note au journal de la reservation."""
    p = g.parametres
    if not whatsapp_auto_actif(p):
        return None
    m = r.maison
    numero = numero_whatsapp_hote(m)
    if not numero:
        ok, detail = False, "aucun numéro WhatsApp pour le propriétaire"
    elif m.annuelle:
        champs = [("maison", m.titre), ("entree", jour_court(r.arrivee)), ("personnes", r.voyageurs), ("loyer", loyer_mensuel(r))]
        if r.statut == "en_attente":
            jeton = jeton_decision(r)
            ok, detail = envoyer_modele_whatsapp(numero, MODELE_WA_ANNEE_DEMANDE, champs + [("a_l_entree", a_l_entree_texte(m)), ("delai", p.delai_reponse_h or 24)],
                                                 boutons=["%s/%s/%s" % (r.numero, jeton, d) for d in ("accepter", "refuser")], p=p)
        elif contact_client_visible(r):
            ok, detail = envoyer_modele_whatsapp(numero, MODELE_WA_ANNEE_PAIEMENT_HOTE, champs[:3] + [
                ("client", r.nom), ("telephone", r.telephone), ("cin", r.piece_identite or "non communiquée"),
                ("loyer", loyer_mensuel(r)), ("a_l_entree", a_l_entree_texte(m))], p=p)
        else:
            ok, detail = envoyer_modele_whatsapp(numero, MODELE_WA_ANNEE_CONFIRMEE, champs, p=p)
    else:
        champs = [("maison", m.titre), ("arrivee", jour_court(r.arrivee)), ("depart", jour_court(r.depart)),
                  ("nuits", r.nuits), ("voyageurs", r.voyageurs), ("part", r.part_proprietaire)]
        if r.statut == "en_attente":
            jeton = jeton_decision(r)
            ok, detail = envoyer_modele_whatsapp(numero, MODELE_WA_DEMANDE, champs + [("delai", p.delai_reponse_h or 24)],
                                                 boutons=["%s/%s/%s" % (r.numero, jeton, d) for d in ("accepter", "refuser")], p=p)
        elif contact_client_visible(r):   # paiement recu : tout ce qu'il lui faut pour accueillir le client
            ok, detail = envoyer_modele_whatsapp(numero, MODELE_WA_PAIEMENT_HOTE, champs[:5] + [
                ("client", r.nom), ("telephone", r.telephone), ("cin", r.piece_identite or "non communiquée"),
                ("chez_nous", max(0, r.du_proprietaire)), ("a_l_arrivee", r.solde_arrivee)], p=p)
        else:
            ok, detail = envoyer_modele_whatsapp(numero, MODELE_WA_CONFIRMEE, champs + [
                ("client", prenom_client(r)), ("telephone", CONTACT_APRES_PAIEMENT)], p=p)
    if ok:
        suite = (", avec les boutons Accepter et Refuser" if r.statut == "en_attente"
                 else " : paiement reçu, coordonnées du client transmises" if contact_client_visible(r)
                 else " : dates bloquées, coordonnées du client transmises après le paiement")
        journaliser(r, "whatsapp", "Message WhatsApp envoyé automatiquement au propriétaire (%s)%s." % (normaliser_telephone(numero), suite), acteur="automatique")
    else:
        wa_rate(r, "proprietaire")
        journaliser(r, "whatsapp", "Message WhatsApp automatique au propriétaire non parti : %s. Prévenez-le avec le bouton WhatsApp de cette page." % detail,
                    acteur="automatique")
    db.session.commit()
    return ok


def prevenir_client_whatsapp(r, motif=""):
    """Le client a donne son numero en reservant : il recoit tout seul, sur WhatsApp, la reponse a sa demande
    (acceptee avec le montant et le delai, paiement recu, ou non retenue avec le motif)."""
    p = g.parametres
    if not whatsapp_auto_actif(p) or not r.telephone:
        return None
    champs = [("client", r.nom), ("numero", r.numero), ("maison", r.maison.titre), ("arrivee", jour_court(r.arrivee)), ("depart", jour_court(r.depart))]
    annee = [("client", r.nom), ("numero", r.numero), ("maison", r.maison.titre), ("entree", jour_court(r.arrivee))]
    if r.statut == "confirmee" and r.maison.annuelle:
        quoi = "demande acceptée, frais de service à régler et délai"
        ok, detail = envoyer_modele_whatsapp(r.telephone, MODELE_WA_ANNEE_CLIENT_ACCEPTEE, annee + [
            ("montant", r.a_payer), ("limite", heure_tunis(r.limite_paiement())), ("loyer", loyer_mensuel(r)),
            ("a_l_entree", a_l_entree_texte(r.maison, total=True))], boutons=[r.numero], p=p)
    elif r.statut == "acompte" and r.maison.annuelle:
        quoi = "paiement reçu, location confirmée"
        ok, detail = envoyer_modele_whatsapp(r.telephone, MODELE_WA_ANNEE_CLIENT_PAIEMENT, annee + [
            ("loyer", loyer_mensuel(r)), ("a_l_entree", a_l_entree_texte(r.maison))], boutons=[r.numero], p=p)
    elif r.statut == "confirmee":
        quoi = "demande acceptée, montant à régler et délai"
        ok, detail = envoyer_modele_whatsapp(r.telephone, MODELE_WA_CLIENT_ACCEPTEE,
                                             champs + [("montant", r.a_payer), ("limite", heure_tunis(r.limite_paiement()))], boutons=[r.numero], p=p)
    elif r.statut == "acompte":
        quoi = "paiement reçu, réservation ferme"
        ok, detail = envoyer_modele_whatsapp(r.telephone, MODELE_WA_CLIENT_PAIEMENT, champs + [("solde", r.solde_arrivee)], boutons=[r.numero], p=p)
    elif r.statut in STATUTS_ANNULES:
        quoi = "demande non retenue"
        texte_motif = MOTIFS_WA_CLIENT.get(motif) or MOTIFS_WA_CLIENT.get(r.statut) or MOTIFS_WA_CLIENT["annulee"]
        ok, detail = envoyer_modele_whatsapp(r.telephone, MODELE_WA_CLIENT_NON_RETENUE, champs + [("motif", texte_motif)], p=p)
    else:
        return None
    if ok:
        journaliser(r, "whatsapp", "Message WhatsApp envoyé automatiquement au client : %s." % quoi, acteur="automatique")
    else:
        wa_rate(r, "client")
        journaliser(r, "whatsapp", "Message WhatsApp automatique au client non parti (%s) : %s. Prévenez-le avec le bouton WhatsApp de cette page." % (quoi, detail),
                    acteur="automatique")
    db.session.commit()
    return ok


def reglage_courriel(p=None):
    """La boite qui envoie les e-mails : celle reglee dans Parametres, sinon les variables SMTP_* du serveur."""
    if p is None:
        try:
            p = getattr(g, "parametres", None) or Parametres.query.first()
        except Exception:
            p = None
    if p and p.courriel_utilisateur and p.courriel_mot_de_passe:
        return {"hote": p.courriel_hote or "smtp.gmail.com", "port": p.courriel_port or 587, "utilisateur": p.courriel_utilisateur,
                "mdp": p.courriel_mot_de_passe, "expediteur": "%s <%s>" % (p.nom_site or "Ikrilidar", p.courriel_utilisateur)}
    if os.environ.get("SMTP_HOTE") and os.environ.get("SMTP_UTILISATEUR") and os.environ.get("SMTP_MOTDEPASSE"):
        return {"hote": os.environ["SMTP_HOTE"], "port": int(os.environ.get("SMTP_PORT", "587")), "utilisateur": os.environ["SMTP_UTILISATEUR"],
                "mdp": os.environ["SMTP_MOTDEPASSE"], "expediteur": os.environ.get("SMTP_EXPEDITEUR", os.environ["SMTP_UTILISATEUR"])}
    return None


def courriel_actif(p=None):
    return bool(reglage_courriel(p) or persistance.courriel_possible()
                or (os.environ.get("AMPLE_EMAIL_URL") and os.environ.get("AMPLE_EMAIL_TOKEN")))


def envoyer_courriel_detail(destinataire, sujet, corps, p=None):
    """Envoie un e-mail et dit pourquoi s'il n'est pas parti : (reussi, explication)."""
    if not destinataire:
        return False, "aucune adresse de destination"
    boite = reglage_courriel(p)
    if not boite and persistance.courriel_possible():   # service e-mail de Cloudflare, par la passerelle du Worker
        reussi = persistance.courriel(destinataire, sujet, corps)
        if not reussi:
            app.logger.warning("Echec courriel (service Cloudflare) a %s : %s", destinataire, sujet)
        return reussi, "service e-mail de Cloudflare" if reussi else "le service e-mail de Cloudflare a refusé l'envoi"
    url_ample, jeton_ample = os.environ.get("AMPLE_EMAIL_URL"), os.environ.get("AMPLE_EMAIL_TOKEN")
    if not boite and url_ample and jeton_ample:
        charge = json.dumps({"to": [destinataire], "subject": sujet, "text": corps,
                             "from": os.environ.get("AMPLE_EMAIL_FROM") or None,
                             "idempotency_key": "dk-" + hashlib.sha256((destinataire + sujet + corps).encode()).hexdigest()[:32]}).encode()
        req = Request(url_ample, data=charge, method="POST",
                      headers={"Authorization": "Bearer " + jeton_ample, "Content-Type": "application/json"})
        try:
            with urlopen(req, timeout=15) as rep:
                return 200 <= rep.status < 300, "service de l'hébergeur"
        except Exception as e:  # pragma: no cover - depend du reseau
            app.logger.warning("Echec courriel (service hebergeur) : %s", e)
            return False, "le service e-mail de l'hébergeur a refusé l'envoi"
    if not boite:
        app.logger.info("Courriel non envoye (aucune boite reglee) a %s : %s", destinataire, sujet)
        return False, "aucune boîte d'envoi n'est réglée"
    msg = EmailMessage()
    msg["From"] = boite["expediteur"]
    msg["To"] = destinataire
    msg["Subject"] = sujet
    msg.set_content(corps)
    try:
        with smtplib.SMTP(boite["hote"], int(boite["port"]), timeout=15) as serveur:
            serveur.starttls()
            serveur.login(boite["utilisateur"], boite["mdp"])
            serveur.send_message(msg)
        return True, "envoyé"
    except smtplib.SMTPAuthenticationError:
        app.logger.warning("Echec courriel : identification refusee par %s", boite["hote"])
        return False, "la boîte a refusé l'adresse ou le mot de passe d'application"
    except Exception as e:  # pragma: no cover - depend du reseau
        app.logger.warning("Echec courriel : %s", e)
        return False, "la boîte d'envoi n'a pas répondu (%s)" % type(e).__name__


def envoyer_courriel(destinataire, sujet, corps):
    """Envoi par la boite reglee dans Parametres, sinon par le service de l'hebergeur ; un echec ne bloque jamais la page."""
    try:
        return envoyer_courriel_detail(destinataire, sujet, corps)[0]
    except Exception as e:  # pragma: no cover
        app.logger.warning("Echec courriel : %s", e)
        return False


def langue_courante():
    langue = request.args.get("lang") or session.get("langue")
    if langue not in LANGUES:
        # Repli sur la langue du navigateur
        meilleure = request.accept_languages.best_match(list(LANGUES.keys()))
        langue = meilleure or LANGUE_DEFAUT
    return langue


@app.after_request
def entetes_cache(reponse):
    """Les pages HTML sont toujours revalidees : apres une mise a jour, le telephone voit la nouvelle version."""
    if reponse.mimetype == "text/html":
        reponse.headers.setdefault("Cache-Control", "no-cache")
    return reponse


@app.before_request
def rediriger_ancienne_adresse():
    """L'ancienne adresse *.ample.run renvoie vers le domaine officiel regle dans Parametres."""
    hote = (request.headers.get("X-Forwarded-Host") or request.host or "").split(",")[0].split(":")[0].strip().lower()
    if request.method != "GET" or not hote.endswith(".ample.run") or request.path.startswith("/taches/"):
        return None   # la tache planifiee de l'hebergeur passe par l'adresse interne
    try:
        p = Parametres.query.first()
        cible = urlparse((p.url_site or "").strip()) if p else None
    except Exception:
        return None
    if not cible or not cible.netloc or cible.netloc.lower().endswith(".ample.run"):
        return None
    return redirect(cible.scheme + "://" + cible.netloc + request.full_path.rstrip("?"), code=301)


@app.before_request
def preparer():
    g.langue = langue_courante()
    if request.endpoint and not request.endpoint.startswith("static"):
        echeances_si_besoin()
    if request.args.get("lang") in LANGUES:
        session["langue"] = request.args.get("lang")
    g.direction = LANGUES[g.langue]["direction"]
    g.moment, g.lever, g.coucher = soleil.moment_du_jour()
    session.pop("palette", None)
    g.parametres = parametres()
    # Deux sessions distinctes. « admin_id » : l'administrateur, pour les pages /admin. « utilisateur_id » : le
    # compte d'un proprietaire, pour le site. Un administrateur qui passe sur le site y est donc un visiteur
    # comme un autre (il reserve, il s'inscrit et propose une maison comme tout le monde) ; g.equipe sert
    # seulement a lui montrer le bouton de retour et les apercus des annonces pas encore en ligne.
    admin = db.session.get(Utilisateur, session["admin_id"]) if session.get("admin_id") else None
    compte = db.session.get(Utilisateur, session["utilisateur_id"]) if session.get("utilisateur_id") else None
    if compte and compte.role == "admin":  # session ouverte avant la separation
        session.pop("utilisateur_id", None)
        if not admin:
            session["admin_id"] = compte.id
            admin = compte
        compte = None
    if admin and (not admin.actif or admin.role != "admin"):
        session.pop("admin_id", None)
        admin = None
    if compte and not compte.actif:
        compte = None
    g.equipe = admin
    g.utilisateur = (admin or compte) if request.path.startswith("/admin") else compte
    # Jeton anti-CSRF pour tous les formulaires
    if "csrf" not in session:
        session["csrf"] = secrets.token_hex(16)
    if request.method == "POST" and not request.path.startswith("/api/"):
        if request.form.get("csrf") != session.get("csrf"):
            abort(400, "Formulaire expiré : rechargez la page et réessayez.")


CATEGORIES_EXPERIENCE = {
    "mer": ("Mer", "البحر", "Sea"),
    "patrimoine": ("Patrimoine", "التراث", "Heritage"),
    "table": ("À table", "المائدة", "Food"),
    "culture": ("Culture", "الثقافة", "Culture"),
}

# Photos des destinations et de Kélibia utilisées sur le site (Wikimedia Commons, licences libres : l'attribution est obligatoire).
# D'abord le bandeau d'accueil (Kélibia) et la photo de chaque ville (static/img/villes/<cle>.jpg), puis les autres photos de Kélibia.
PHOTOS_CREDITS = [
    {"auteur": "TarekRiahi", "licence": "CC BY-SA 4.0",
     "page": "https://commons.wikimedia.org/wiki/File:Kelibia_Fort_-_Kelibia,_Tunisia_-_sweeping_bay_and_white_town_from_the_rampart_walk.jpg"},
    {"auteur": "Noomen9", "licence": "CC BY-SA 4.0",
     "page": "https://commons.wikimedia.org/wiki/File:Plage_de_haouaria_2.jpg"},
    {"auteur": "Skander zarrad", "licence": "CC BY-SA 4.0",
     "page": "https://commons.wikimedia.org/wiki/File:Flamants_roses_en_groupe.jpg"},
    {"auteur": "Krabaa.anis", "licence": "CC BY-SA 4.0",
     "page": "https://commons.wikimedia.org/wiki/File:Plage_de_Nabeul.jpg"},
    {"auteur": "BishkekRocks", "licence": "Public domain",
     "page": "https://commons.wikimedia.org/wiki/File:Hammamet_Medina.JPG"},
    {"auteur": "Mariem dridi", "licence": "CC BY-SA 4.0",
     "page": "https://commons.wikimedia.org/wiki/File:Le_vieux_port_de_Bizerte_(_tunisie).jpg"},
    {"auteur": "IssamBarhoumi", "licence": "CC BY-SA 4.0",
     "page": "https://commons.wikimedia.org/wiki/File:Fort_de_l%27%C3%AEle_de_Tabarka_4.JPG"},
    {"auteur": "Habib M'henni", "licence": "CC BY 4.0",
     "page": "https://commons.wikimedia.org/wiki/File:Sidi_Bou_Said,_Tunisia,_19_March_2018_DSC_8004.jpg"},
    {"auteur": "Habib M'henni", "licence": "CC BY-SA 3.0",
     "page": "https://commons.wikimedia.org/wiki/File:Remparts_de_la_m%C3%A9dina_de_Sousse,_23_septembre_2013_(24).jpg"},
    {"auteur": "Mohamed Ezzi", "licence": "CC BY-SA 4.0",
     "page": "https://commons.wikimedia.org/wiki/File:Grand_Ribat_Monastir.JPG"},
    {"auteur": "Benoît Prieur", "licence": "CC0",
     "page": "https://commons.wikimedia.org/wiki/File:Camels_at_Djerba.jpg"},
    {"auteur": "Azza Bani", "licence": "CC0",
     "page": "https://commons.wikimedia.org/wiki/File:Marsa-plage.jpg"},
    {"auteur": "MenzM", "licence": "CC BY-SA 3.0",
     "page": "https://commons.wikimedia.org/wiki/File:Port_de_p%C3%AAche_Melitta_Kerkennah.jpg"},
    {"auteur": "YayaKaufen", "licence": "CC BY-SA 3.0",
     "page": "https://commons.wikimedia.org/wiki/File:Le_port_de_Aghir4.jpg"},
    {"auteur": "Tommy from Arad", "licence": "CC BY 2.0",
     "page": "https://commons.wikimedia.org/wiki/File:Chebicka_gorge_in_the_Atlas_Mountains.jpg"},
    {"auteur": "Eagleyes et Vikoula5", "licence": "CC BY-SA 3.0",
     "page": "https://commons.wikimedia.org/wiki/File:Le_chameau_et_la_grande_dune_Corp.jpg"},
    {"auteur": "Fatma mhd", "licence": "CC BY-SA 4.0",
     "page": "https://commons.wikimedia.org/wiki/File:Old_Harbor.jpg"},
    {"auteur": "Habib M'henni", "licence": "CC BY 3.0",
     "page": "https://commons.wikimedia.org/wiki/File:A%C3%AFn_Draham,_d%C3%A9cembre_2014_(02).jpg"},
    {"auteur": "Diego Delso", "licence": "CC BY-SA 4.0",
     "page": "https://commons.wikimedia.org/wiki/File:Anfiteatro,_El_Jem,_T%C3%BAnez,_2016-09-04,_DD_09.jpg"},
    {"auteur": "Wael Ghabara", "licence": "CC BY-SA 3.0",
     "page": "https://commons.wikimedia.org/wiki/File:Tunisia73.jpg"},
    {"auteur": "Jeanhousen", "licence": "CC BY-SA 4.0",
     "page": "https://commons.wikimedia.org/wiki/File:20231210_038_Kerkouane.jpg"},
    {"auteur": "Ahmed Boughedir", "licence": "CC BY-SA 4.0",
     "page": "https://commons.wikimedia.org/wiki/File:Aigrette_garzette_%C3%A0_Dar_Allouche.jpg"},
    {"auteur": "Ena Tounes", "licence": "CC BY 2.0",
     "page": "https://commons.wikimedia.org/wiki/File:Menzel_Temime_(5411108509).jpg"},
    {"auteur": "Saber Raïs", "licence": "CC BY-SA 4.0",
     "page": "https://commons.wikimedia.org/wiki/File:Beni_khiar_au_lever_du_soleil.jpg"},
    {"auteur": "ghidhaoui", "licence": "CC BY 3.0",
     "page": "https://commons.wikimedia.org/wiki/File:Soliman_plage_-_panoramio_-_ghidhaoui_(1).jpg"},
    {"auteur": "DrFO.Jr.Tn", "licence": "CC BY 3.0",
     "page": "https://commons.wikimedia.org/wiki/File:Korbous.jpg"},
    {"auteur": "T A", "licence": "CC BY-SA 2.0",
     "page": "https://commons.wikimedia.org/wiki/File:Minaret_et_patio_de_la_mosqu%C3%A9e_Zitouna_au_centre_de_la_M%C3%A9dina_de_Tunis.jpg"},
    {"auteur": "Citizen59", "licence": "CC BY-SA 3.0",
     "page": "https://commons.wikimedia.org/wiki/File:Hammam-lifCornicheVueSud.JPG"},
    {"auteur": "Citizen59", "licence": "CC BY-SA 3.0",
     "page": "https://commons.wikimedia.org/wiki/File:RafRafbeachAndCapFarina.JPG"},
    {"auteur": "Slim Alileche", "licence": "CC BY-SA 4.0",
     "page": "https://commons.wikimedia.org/wiki/File:Plage_de_Cap_Serrat.jpg"},
    {"auteur": "AlphaCentaurianZ", "licence": "CC0",
     "page": "https://commons.wikimedia.org/wiki/File:Zaghouan_City_Mountain.jpg"},
    {"auteur": "Alexandre Moreau", "licence": "CC BY-SA 2.0",
     "page": "https://commons.wikimedia.org/wiki/File:El_Kef_roman_baths,_mosque_and_casbah.jpg"},
    {"auteur": "Habib M'henni", "licence": "CC BY-SA 4.0",
     "page": "https://commons.wikimedia.org/wiki/File:Hergla,_Tunisia,_ZVE06923.jpg"},
    {"auteur": "Habib M'henni", "licence": "CC BY-SA 3.0",
     "page": "https://commons.wikimedia.org/wiki/File:Marina_du_port_El_Kantaoui,_Tunisie_2013.jpg"},
    {"auteur": "Krabaa.anis", "licence": "CC BY-SA 4.0",
     "page": "https://commons.wikimedia.org/wiki/File:Felouque_%C3%A0_Salakta.jpg"},
    {"auteur": "Z thomas", "licence": "CC BY-SA 4.0",
     "page": "https://commons.wikimedia.org/wiki/File:Gro%C3%9Fe_Moschee_Kairouan_20260719_1.jpg"},
    {"auteur": "Hamed Gamaoun", "licence": "CC BY-SA 4.0",
     "page": "https://commons.wikimedia.org/wiki/File:City_walls_of_Sfax.jpg"},
    {"auteur": "Jaume Ollé", "licence": "CC BY 2.5",
     "page": "https://commons.wikimedia.org/wiki/File:Parmerardegabes.jpg"},
    {"auteur": "Bernard Gagnon", "licence": "CC BY-SA 3.0",
     "page": "https://commons.wikimedia.org/wiki/File:Matmata_house.jpg"},
    {"auteur": "Ian Sewell", "licence": "CC BY 2.5",
     "page": "https://commons.wikimedia.org/wiki/File:Ksar_Ouled_Soltane_01.jpg"},
    {"auteur": "Bernard Gagnon", "licence": "CC BY-SA 3.0",
     "page": "https://commons.wikimedia.org/wiki/File:Sbeitla_05.jpg"},
    {"auteur": "Mehdi Bouafif", "licence": "CC BY-SA 3.0",
     "page": "https://commons.wikimedia.org/wiki/File:Florida_K%C3%A9libia_(142643817).jpeg"},
    {"auteur": "Haîkel bey", "licence": "CC BY-SA 4.0",
     "page": "https://commons.wikimedia.org/wiki/File:Fort_romain_de_kelibia.jpg"},
    {"auteur": "Romain Cloff", "licence": "CC BY 2.0",
     "page": "https://commons.wikimedia.org/wiki/File:Plage_sauvage_vers_Kelibia_6742412761.jpg"},
    {"auteur": "Sinda Ben Freadj", "licence": "CC BY-SA 4.0",
     "page": "https://commons.wikimedia.org/wiki/File:Sun_set_from_Klibia_fort_Nabeul.JPG"},
    {"auteur": "Noomen9", "licence": "CC BY-SA 4.0",
     "page": "https://commons.wikimedia.org/wiki/File:Vue_du_fort_sur_le_port_de_peche.JPG"},
    {"auteur": "Youssefbensaad", "licence": "CC BY-SA 4.0",
     "page": "https://commons.wikimedia.org/wiki/File:Fort_de_k%C3%A9libia_(_Nabeul_)_15.jpg"},
]


@app.template_filter("fiche_carte")
def fiche_carte(m):
    """Ce que la vraie carte a besoin de savoir d'une maison."""
    return {"lat": m.lat, "lng": m.lng, "titre": m.titre_l(g.langue), "accroche": m.accroche_l(g.langue),
            "prix": m.prix_public, "couchages": "%d %s" % (m.couchages, traduire("voyageurs", g.langue).lower()) if m.couchages else "",
            "plage": m.trajet_court("plage", g.langue) or "", "vedette": bool(m.vedette),
            "mois": traduire("par_mois", g.langue) if m.annuelle else "",
            "image": m.image_url(), "url": url_for("fiche", slug=m.slug)}


@app.template_filter("destination_carte")
def destination_carte(d):
    if not d:
        return None
    return {"lat": d.lat, "lng": d.lng, "zoom": d.zoom or 13,
            "repere": {"nom": d.repere_nom, "lat": d.repere_lat, "lng": d.repere_lng} if d.repere_lat and d.repere_lng else None}


@app.template_filter("quartier_carte")
def quartier_carte(q):
    return {"cle": q.cle, "nom": q.nom_l(g.langue), "lat": q.lat, "lng": q.lng, "url": url_for("maisons", quartier=q.cle)}


def prix(valeur):
    try:
        return "{:,}".format(int(valeur)).replace(",", "\u202f")
    except (TypeError, ValueError):
        return valeur


# Duree et prix d'une experience : saisis en francais (« demi-journée », « 8 DT »), traduits a l'affichage
META_EXPERIENCE = [
    (r"selon la bouteille", "حسب القارورة", "depends on the bottle"),
    (r"demi-journée", "نصف يوم", "half a day"),
    (r"journée", "يوم كامل", "full day"),
    (r"matinée", "صبيحة", "morning"),
    (r"soirée", "سهرة", "evening"),
    (r"gratuit", "مجاناً", "free"),
    (r"cours dès", "دروس ابتداءً من", "lessons from"),
    (r"à partir de|dès", "ابتداءً من", "from"),
    (r"par personne", "للشخص", "per person"),
    (r"(\d+)\s*h\s*(\d+)", r"\1 س و\2 دق", r"\1 h \2"),
    (r"(\d+)\s*h\b", r"\1 س", r"\1 h"),
    (r"(\d+)\s*min\b", r"\1 دق", r"\1 min"),
    (r"\b(DT|TND)\b", "د.ت", "TND"),
]


def meta_l(texte, langue=None):
    """« demi-journée », « 1 h 30 », « 8 DT »... dans la langue du visiteur."""
    langue = langue or getattr(g, "langue", "fr")
    texte = texte or ""
    if langue == "fr" or not texte:
        return texte
    rang = 1 if langue == "ar" else 2
    for regle in META_EXPERIENCE:
        texte = re.sub(regle[0], regle[rang], texte, flags=re.I)
    return texte


def taux_frais():
    """Frais de service du site, en % : ils s'ajoutent au prix du proprietaire pour donner le prix affiche au client."""
    p = getattr(g, "parametres", None)
    return p.commission if p is not None and p.commission is not None else 10


def prix_client(montant, pct=None):
    """Le prix que voit le client : celui du proprietaire plus les frais de service, arrondi au dinar.
    Le proprietaire touche ainsi exactement le prix qu'il a saisi."""
    pct = taux_frais() if pct is None else pct
    return (int(montant or 0) * (100 + pct) + 50) // 100


def part_hote_depuis(total, pct=None):
    """L'inverse : dans un total paye par le client, ce qui revient au proprietaire."""
    pct = taux_frais() if pct is None else pct
    return int(round(int(total or 0) * 100.0 / (100 + pct)))


def equipement(cle, langue=None):
    triplet = donnees.EQUIPEMENTS.get(cle)
    if not triplet:
        return cle
    return triplet[{"fr": 0, "ar": 1, "en": 2}[langue or g.langue]]


BTU_CLIM = [9000, 12000, 18000, 24000]


def saison_jours(langue=None):
    """Les 1er et 15 de chaque mois, pour choisir une saison : [("06-15", "15 juin"), ...]."""
    return [("%02d-%02d" % (mois, jour), date_l(date(2024, mois, jour), False, langue)) for mois in range(1, 13) for jour in (1, 15)]


def equipement_detail(m, cle, langue=None):
    """Le complement affiche apres le nom : « × 2 » pour les televiseurs, « 3 × 12 000 BTU » pour la climatisation."""
    d = m.details
    lg = langue or g.langue
    if cle == "tv" and d.get("tv"):
        return "× %d" % d["tv"]
    if cle == "clim" and (d.get("clim") or d.get("clim_btu")):
        parts = []
        if d.get("clim"):
            parts.append("%d %s" % (d["clim"], {"fr": "climatiseur" + ("s" if d["clim"] > 1 else ""), "ar": "مكيف", "en": "unit" + ("s" if d["clim"] > 1 else "")}[lg]))
        if d.get("clim_btu"):
            parts.append("{:,} BTU".format(d["clim_btu"]).replace(",", " "))
        return " · ".join(parts)
    return ""


def lire_mois_jour(valeur):
    """« 06-15 » ou « 2027-06-15 » -> « 06-15 » ; sinon vide."""
    v = (valeur or "").strip()
    if len(v) == 10:
        v = v[5:]
    try:
        date(2024, int(v[:2]), int(v[3:]))
        return v if len(v) == 5 and v[2] == "-" else ""
    except (ValueError, IndexError):
        return ""


def lire_periode(m, f):
    """Periode de location depuis le formulaire (hote ou admin)."""
    m.dispo_debut = lire_date(f.get("dispo_debut"))
    m.dispo_fin = lire_date(f.get("dispo_fin"))
    if m.dispo_debut and m.dispo_fin and m.dispo_fin <= m.dispo_debut:
        m.dispo_fin = None
    if f.get("toute_annee"):
        m.saison_debut = m.saison_fin = ""
    else:
        m.saison_debut, m.saison_fin = lire_mois_jour(f.get("saison_debut")), lire_mois_jour(f.get("saison_fin"))
        if not (m.saison_debut and m.saison_fin):
            m.saison_debut = m.saison_fin = ""


def lire_details_equipements(f):
    """Lit les precisions du formulaire (hote ou admin) : nombres bornes, BTU parmi les valeurs connues."""
    d = {}
    tv = entier(f.get("detail_tv"), 0)
    clim = entier(f.get("detail_clim"), 0)
    btu = entier(f.get("detail_clim_btu"), 0)
    if tv > 0:
        d["tv"] = min(tv, 20)
    if clim > 0:
        d["clim"] = min(clim, 30)
    if btu in BTU_CLIM:
        d["clim_btu"] = btu
    return d


def heure_tunis(dt):
    """Un instant UTC ecrit a l'heure de Tunis (UTC+1, sans heure d'ete) : « 25/12 à 15:04 »."""
    return (dt + timedelta(hours=1)).strftime("%d/%m à %H:%M")


def date_l(d, longue=False, langue=None):
    if not d:
        return ""
    mois = {
        "fr": ["janv.", "févr.", "mars", "avr.", "mai", "juin", "juil.", "août", "sept.", "oct.", "nov.", "déc."],
        "en": ["Jan", "Feb", "Mar", "Apr", "May", "Jun", "Jul", "Aug", "Sep", "Oct", "Nov", "Dec"],
        "ar": ["جانفي", "فيفري", "مارس", "أفريل", "ماي", "جوان", "جويلية", "أوت", "سبتمبر", "أكتوبر", "نوفمبر", "ديسمبر"],
    }[langue or g.langue]
    return "%d %s %d" % (d.day, mois[d.month - 1], d.year) if longue else "%d %s" % (d.day, mois[d.month - 1])


_VERSIONS_STATIQUES = {}


@app.url_defaults
def versionner_statique(endpoint, values):
    """Ajoute ?v=<date du fichier> aux fichiers statiques : apres une mise a jour, le telephone recharge
    la nouvelle feuille de style au lieu de garder l'ancienne en cache."""
    if endpoint == "static" and values.get("filename"):
        nom = values["filename"]
        v = _VERSIONS_STATIQUES.get(nom)
        if v is None:
            try:
                v = int(os.stat(os.path.join(app.static_folder, nom)).st_mtime)
            except OSError:
                v = 0
            _VERSIONS_STATIQUES[nom] = v
        if v:
            values.setdefault("v", v)


@app.context_processor
def injecter():
    def t(cle):
        return traduire(cle, g.langue)

    def jour_fr(d, court=False):
        noms = ["lundi", "mardi", "mercredi", "jeudi", "vendredi", "samedi", "dimanche"]
        n = noms[d.weekday()]
        return (n[:3] + ".") if court else n

    def heure_locale(dt):
        """Les dates sont stockees en UTC ; la Tunisie est a UTC+1 toute l'annee."""
        return dt + timedelta(hours=1) if dt else dt

    def type_l(cle):
        triplet = TYPES_LOGEMENT.get(cle)
        return triplet[{"fr": 0, "ar": 1, "en": 2}[g.langue]] if triplet else cle

    def categorie_l(cle):
        triplet = CATEGORIES_EXPERIENCE.get(cle)
        if not triplet:
            return cle
        return triplet[{"fr": 0, "ar": 1, "en": 2}[g.langue]]

    def url_langue(code):
        args = request.args.to_dict()
        args["lang"] = code
        return url_for(request.endpoint or "accueil", **{**(request.view_args or {}), **args})

    def wa_hote(r):
        """Lien WhatsApp vers le proprietaire avec le message Accepter / Refuser de cette demande."""
        numero = proprietaire_de(r.maison)["chiffres"]   # avec l'indicatif : un numero a 8 chiffres n'ouvre pas la bonne conversation
        return lien_whatsapp(numero, message_hote(r)) if numero else ""

    def lien_vitrine(d, carte):
        cible = (carte or {}).get("cible") or ""
        if cible == "passeport":
            return url_for("passeport_destination", cle=d.cle)
        if cible.startswith("ambiance:"):
            return url_for("maisons", destination=d.cle, ambiance=cible.split(":", 1)[1])
        if cible.startswith("quartier:"):
            return url_for("maisons", destination=d.cle, quartier=cible.split(":", 1)[1])
        return url_for("maisons", destination=d.cle)

    def vitrine_l(carte, champ):
        return (carte.get(champ + "_" + g.langue) or carte.get(champ, "")) if g.langue != "fr" else carte.get(champ, "")

    def par_region(liste):
        """Les destinations groupees par region, dans l'ordre d'affichage : [(nom de la region, [destinations])]."""
        groupes = []
        for d in liste:
            nom = d.region_l(g.langue)
            if groupes and groupes[-1][0] == nom:
                groupes[-1][1].append(d)
            else:
                groupes.append((nom, [d]))
        return groupes

    destinations = destinations_actives()
    return dict(jour_fr=jour_fr, heure_locale=heure_locale, today=date.today().isoformat(), wa_hote=wa_hote, proprietaire_de=proprietaire_de, whatsapp_auto_actif=whatsapp_auto_actif, formule=formule, racine_site=racine_site, lien_vitrine=lien_vitrine, vitrine_l=vitrine_l, destinations=destinations, par_region=par_region,
                plusieurs_destinations=len(destinations) > 1, destination_defaut=destinations[0] if destinations else destination_defaut(),
                t=t, prix=prix, meta_l=meta_l, prix_client=prix_client, taux_frais=taux_frais(), equipement=equipement, equipement_detail=equipement_detail, BTU_CLIM=BTU_CLIM, SAISON_JOURS=saison_jours(), type_l=type_l, categorie_l=categorie_l, url_langue=url_langue, date_l=date_l,
                CATEGORIES_EXPERIENCE=CATEGORIES_EXPERIENCE, PHOTOS_CREDITS=PHOTOS_CREDITS,
                langue=g.langue, direction=g.direction, LANGUES=LANGUES, moment=g.moment,
                lever=g.lever, coucher=g.coucher, parametres=g.parametres, utilisateur=g.utilisateur, equipe=g.equipe,
                csrf=session.get("csrf", ""), voit_contact_client=voit_contact_client, prenom_client=prenom_client, masquer_contacts=masquer_contacts,
                nom_public_hote=nom_public_hote, TYPES_A_ETAGE=TYPES_A_ETAGE,
                TYPES_ETAGE_OBLIGATOIRE=TYPES_ETAGE_OBLIGATOIRE, ETAGE_MAX=ETAGE_MAX, lien_acces_proprietaire=lien_acces_proprietaire, AMBIANCES=donnees.AMBIANCES, EQUIPEMENTS=donnees.EQUIPEMENTS, FILTRES_EQUIPEMENTS=donnees.FILTRES_EQUIPEMENTS, km_texte=km_texte, lien_whatsapp=lien_whatsapp, paiement_en_ligne_actif=paiement_en_ligne_actif, FOURNISSEURS_PAIEMENT=FOURNISSEURS_PAIEMENT, connexions_actives=connexions_actives, facebook_ouvert_a_tous=facebook_ouvert_a_tous,
                STATUTS=STATUTS, TYPES_LOGEMENT=TYPES_LOGEMENT, ETAPES_ANNONCE=ETAPES_ANNONCE, PROFILS_COLOC=PROFILS_COLOC,
                GROUPES_EQUIPEMENTS=donnees.GROUPES_EQUIPEMENTS, EQUIPEMENTS_ATTENDUS=donnees.EQUIPEMENTS_ATTENDUS, REGLES_MAISON=REGLES_MAISON, VERIFICATIONS=VERIFICATIONS,
                LANGUES_HOTE=LANGUES_HOTE, CRITERES_AVIS=CRITERES_AVIS, piece_l=piece_l, lits_l=lits_l,
                aujourd_hui=date.today())


def formule(chambres, langue=None, detail=False):
    """Le logement dit a la tunisienne : « S+2 » (un salon et 2 chambres), ou « Chambre séjour » quand
    une seule piece sert a vivre et a dormir. detail=True ajoute l'explication en toutes lettres."""
    langue = langue or getattr(g, "langue", "fr")
    n = max(0, int(chambres or 0))
    if n == 0:
        court = traduire("chambre_sejour", langue)
        return "%s · %s" % (court, traduire("chambre_sejour_d", langue)) if detail else court
    court = "S+%d" % n
    if langue == "en":   # la formule ne dit rien a un visiteur etranger : on l'ecrit aussi en clair
        court = "%d %s (S+%d)" % (n, traduire("chambres" if n > 1 else "chambre", langue), n)
    if not detail:
        return court
    cle = "formule_d_1" if n == 1 else ("formule_d_2" if n == 2 else "formule_d_n")
    texte = traduire(cle, langue)
    return "S+%d · %s" % (n, texte % n if "%d" in texte else texte)


def piece_l(piece, langue=None):
    """« Chambre 2 » / « Salon » -> libelle dans la langue courante."""
    langue = langue or g.langue
    texte = (piece or "").strip()
    m = re.match(r"^(chambre|bedroom|غرفة)\s*(\d+)?$", texte, re.I)
    if m:
        n = m.group(2)
        return (traduire("piece_chambre", langue) % int(n)) if n else traduire("chambre", langue).capitalize()
    if texte.lower() in ("chambre séjour", "chambre sejour"):
        return traduire("chambre_sejour", langue)
    if texte.lower() in ("salon", "living room", "الصالون", "sejour", "séjour"):
        return traduire("salon", langue)
    return texte


def lits_l(ligne, langue=None):
    """[piece, grands, simples, canapes] -> « 1 grand lit · 2 lits simples »."""
    langue = langue or g.langue
    morceaux = []
    for n, cle in zip(ligne[1:4], ("lit_grand", "lit_simple", "lit_canape")):
        if n:
            morceaux.append("%d %s" % (n, traduire(cle + ("s" if n > 1 else ""), langue)))
    return " · ".join(morceaux)


def reponse_distances(m, lg):
    """La reponse de la FAQ sur les distances, selon ce qui est connu."""
    morceaux = []
    for cible in ("plage", "centre", "port"):
        detail = m.trajet_detail(cible, lg)
        if detail:
            morceaux.append("%s : %s" % (traduire("lieu_" + cible, lg), detail))
    if not morceaux:
        return traduire("dist_inconnue", lg)
    phrase = " ; ".join(morceaux) + "."
    if m.distances_calculees:
        phrase += " " + traduire("dist_estimees" if m.distances_mode == "estime" else "dist_calculees", lg)
    return phrase


def points_forts(m):
    """Les 4 arguments mis en avant en haut de la fiche (comme les « highlights » des grands sites)."""
    lg = g.langue
    forts = [("maison", traduire("pf_entier", lg), "%s · %d %s · %d %s" % (
        m.formule_l(lg, True),
        m.nb_lits or m.couchages, traduire("lits" if (m.nb_lits or m.couchages) > 1 else "lit", lg),
        m.sdb, traduire("sdb", lg)))]
    if m.min_plage is not None and m.min_plage <= 15:
        forts.append(("plage", traduire("pf_plage", lg) % m.min_plage, traduire("pf_plage_d", lg)))
    equipements = m.liste_equipements
    for cle, detail in (("piscine", "pf_piscine_d"), ("vue_mer", "pf_vue_mer_d"), ("jardin", "pf_jardin_d"),
                        ("toit", "pf_toit_d"), ("terrasse", "pf_terrasse_d"), ("clim", "pf_clim_d")):
        if cle in equipements and len(forts) < 4:
            forts.append((cle, equipement(cle, lg), traduire(detail, lg)))
    if m.note_moyenne and len(forts) < 4:
        forts.append(("note", traduire("pf_note", lg) % (m.note_moyenne, m.nb_avis), ""))
    return forts[:4]


def faq_maison(m):
    """Questions-reponses construites a partir des donnees de la maison (affichage + JSON-LD FAQPage)."""
    lg, p = g.langue, g.parametres
    oui, non = traduire("faq_r_oui", lg), traduire("faq_r_non", lg)
    faq = [
        (traduire("faq_q_personnes", lg) % m.titre_l(lg), traduire("faq_r_personnes", lg) % (m.couchages, m.formule_l(lg, True), m.nb_lits or m.couchages)),
        (traduire("faq_q_plage", lg), reponse_distances(m, lg)),
        (traduire("faq_q_horaires", lg), traduire("faq_r_horaires", lg) % (m.heure_arrivee, m.heure_depart, m.sejour_min)),
        (traduire("faq_q_prix", lg), traduire("faq_r_prix", lg) % (prix(prix_client(m.prix_base)), prix(prix_client(m.prix_haute or m.prix_base)))),
        (traduire("faq_q_paiement", lg), traduire("faq_r_paiement", lg) % p.acompte_pct),
        (traduire("faq_q_annulation", lg), traduire("annulation_gratuite", lg) % p.annulation_jours + "."),
        (traduire("faq_q_animaux", lg), oui if m.regles["animaux"] else non),
        (traduire("faq_q_enfants", lg), oui if m.regles["enfants"] else non),
    ]
    return faq


# ---------------------------------------------------------------------------
# Donnees de demarrage
# ---------------------------------------------------------------------------

def migrer():
    """Ajoute les colonnes apparues apres la creation de la base (SQLite comme PostgreSQL)."""
    from sqlalchemy import inspect, text
    insp = inspect(db.engine)
    manquantes = {
        "utilisateur": {"telephone": "VARCHAR(30) DEFAULT ''", "facebook_id": "VARCHAR(40) DEFAULT ''", "google_id": "VARCHAR(40) DEFAULT ''",
                        "reinit_demandee_le": "TIMESTAMP"},
        "maison": {"etage": "INTEGER", "entree_independante": "BOOLEAN", "steg_independant": "BOOLEAN", "mois_avance": "INTEGER", "mois_caution": "INTEGER", "sonede_independant": "BOOLEAN", "type_logement": "VARCHAR(20) DEFAULT 'maison'", "statut": "VARCHAR(20) DEFAULT 'publiee'",
                   "note_admin": "TEXT DEFAULT ''", "ical_jeton": "VARCHAR(40) DEFAULT ''", "destination_id": "INTEGER",
                   "lits_json": "TEXT DEFAULT '[]'", "regles_json": "TEXT DEFAULT '{}'", "details_json": "TEXT DEFAULT '{}'",
                   "dispo_debut": "DATE", "dispo_fin": "DATE", "saison_debut": "VARCHAR(5) DEFAULT ''", "saison_fin": "VARCHAR(5) DEFAULT ''",
                   "mode_location": "VARCHAR(10) DEFAULT 'nuit'", "meuble": "BOOLEAN DEFAULT 1", "langues": "VARCHAR(80) DEFAULT ''",
                   "coloc_places": "INTEGER DEFAULT 1", "coloc_profil": "VARCHAR(10) DEFAULT 'mixte'", "coloc_charges": "BOOLEAN DEFAULT 1",
                   "verification_json": "TEXT DEFAULT '[]'", "distances_calculees": "BOOLEAN DEFAULT 0",
                   "reservation_instantanee": "BOOLEAN DEFAULT 1", "annulations_hote": "INTEGER DEFAULT 0",
                   "km_plage": "REAL", "km_port": "REAL", "km_centre": "REAL",
                   "kmv_plage": "REAL", "kmv_port": "REAL", "kmv_centre": "REAL",
                   "voit_plage": "INTEGER", "voit_port": "INTEGER", "voit_centre": "INTEGER",
                   "distances_mode": "VARCHAR(12) DEFAULT ''",
                   "video_url": "VARCHAR(400) DEFAULT ''", "video_fichier": "VARCHAR(200) DEFAULT ''"},
        "avis": {"note_proprete": "INTEGER", "note_emplacement": "INTEGER", "note_communication": "INTEGER",
                 "note_qualite_prix": "INTEGER", "verifie": "BOOLEAN DEFAULT 0", "reservation_id": "INTEGER"},
        "indisponibilite": {"source": "VARCHAR(40) DEFAULT ''"},
        "quartier": {"destination_id": "INTEGER"},
        "experience": {"destination_id": "INTEGER"},
        "parametres": {"rappel_hote_min": "INTEGER DEFAULT 5", "sous_titre": "VARCHAR(120) DEFAULT 'Maisons de vacances · Tunisie'", "sous_titre_ar": "VARCHAR(120) DEFAULT 'بيوت عطل · تونس'", "url_site": "VARCHAR(200) DEFAULT ''", "annulation_jours": "INTEGER DEFAULT 7", "delai_paiement_h": "INTEGER DEFAULT 48", "delai_reponse_h": "INTEGER DEFAULT 24", "delai_instantane_min": "INTEGER DEFAULT 10", "frais_annee_pct": "INTEGER DEFAULT 50",
                       "kapso_cle": "VARCHAR(200) DEFAULT ''", "kapso_numero_id": "VARCHAR(40) DEFAULT ''", "alerte_whatsapp": "VARCHAR(30) DEFAULT ''", "whatsapp_manuel": "BOOLEAN DEFAULT 0", "telegram_jeton": "VARCHAR(120) DEFAULT ''", "telegram_chat_id": "VARCHAR(40) DEFAULT ''",
                       "telegram_robot": "VARCHAR(80) DEFAULT ''", "telegram_contact": "VARCHAR(80) DEFAULT ''",
                       "facebook_app_id": "VARCHAR(60) DEFAULT ''", "facebook_app_secret": "VARCHAR(120) DEFAULT ''", "facebook_public": "BOOLEAN DEFAULT 1", "courriel_hote": "VARCHAR(120) DEFAULT ''", "courriel_port": "INTEGER DEFAULT 587",
                       "courriel_utilisateur": "VARCHAR(120) DEFAULT ''", "courriel_mot_de_passe": "VARCHAR(200) DEFAULT ''",
                       "google_client_id": "VARCHAR(200) DEFAULT ''", "google_client_secret": "VARCHAR(120) DEFAULT ''",
                       "paiement_fournisseur": "VARCHAR(20) DEFAULT ''", "paiement_cle": "VARCHAR(200) DEFAULT ''", "paiement_wallet": "VARCHAR(100) DEFAULT ''", "paiement_test": "BOOLEAN DEFAULT 1"},
        "reservation": {"rappel_hote_le": "TIMESTAMP", "piece_identite": "VARCHAR(30) DEFAULT ''", "encaisse_le": "TIMESTAMP", "annulee_le": "TIMESTAMP", "annulee_par": "VARCHAR(12) DEFAULT ''",
                        "rembourse_montant": "INTEGER", "rembourse_le": "TIMESTAMP", "rembourse_reference": "VARCHAR(120) DEFAULT ''", "rembourse_note": "TEXT DEFAULT ''",
                        "paiement_avant": "DATETIME", "paiement_en_ligne_ref": "VARCHAR(120) DEFAULT ''", "paiement_choix": "VARCHAR(10) DEFAULT 'acompte'", "mode_paiement": "VARCHAR(10) DEFAULT 'virement'",
                        "paiement_declare_le": "TIMESTAMP", "paiement_reference": "VARCHAR(120) DEFAULT ''",
                        "preuve": "VARCHAR(200) DEFAULT ''", "confirmee_le": "TIMESTAMP",
                        "commission_pct": "INTEGER", "part_hote": "INTEGER", "versement_montant": "INTEGER", "versement_le": "TIMESTAMP",
                        "versement_reference": "VARCHAR(120) DEFAULT ''", "versement_note": "TEXT DEFAULT ''"},
    }
    with db.engine.begin() as cnx:
        for table, colonnes in manquantes.items():
            if not insp.has_table(table):
                continue
            existantes = {c["name"] for c in insp.get_columns(table)}
            for nom, definition in colonnes.items():
                if nom not in existantes:
                    cnx.execute(text("ALTER TABLE %s ADD COLUMN %s %s" % (table, nom, definition)))
        if insp.has_table("maison"):  # l'ancienne ambiance « vue sur le Fort » (Kelibia) devient « vue sur la mer »
            cnx.execute(text("UPDATE maison SET ambiances = replace(ambiances, 'fort', 'vue_mer') WHERE ambiances LIKE '%fort%'"))


def migrer_email_facultatif():
    """Les premieres bases exigeaient un e-mail par compte ; on reconstruit la table pour l'accepter vide."""
    from sqlalchemy import inspect, text
    if db.engine.dialect.name != "sqlite":
        return
    colonnes = {c["name"]: c for c in inspect(db.engine).get_columns("utilisateur")}
    if colonnes.get("email", {}).get("nullable", True):
        return
    with db.engine.begin() as cx:
        cx.execute(text("CREATE TABLE utilisateur_nouveau (id INTEGER NOT NULL PRIMARY KEY, email VARCHAR(120), nom VARCHAR(120), "
                        "mot_de_passe VARCHAR(300) NOT NULL, role VARCHAR(20), telephone VARCHAR(30), actif BOOLEAN, cree_le DATETIME, UNIQUE (email))"))
        cx.execute(text("INSERT INTO utilisateur_nouveau (id, email, nom, mot_de_passe, role, telephone, actif, cree_le) "
                        "SELECT id, email, nom, mot_de_passe, role, telephone, actif, cree_le FROM utilisateur"))
        cx.execute(text("DROP TABLE utilisateur"))
        cx.execute(text("ALTER TABLE utilisateur_nouveau RENAME TO utilisateur"))


def initialiser():
    db.create_all()
    migrer()
    migrer_email_facultatif()
    for u in Utilisateur.query.filter(Utilisateur.telephone != "").all():
        propre = normaliser_telephone(u.telephone)
        if propre != u.telephone and not Utilisateur.query.filter(Utilisateur.telephone == propre, Utilisateur.id != u.id).first():
            u.telephone = propre
    db.session.commit()
    if not Utilisateur.query.first():
        db.session.add(Utilisateur(email=(os.environ.get("ADMIN_EMAIL") or "admin@ikrilidar.tn").strip().lower(),
                                   nom="Administrateur",
                                   mot_de_passe=generate_password_hash(os.environ.get("ADMIN_MOT_DE_PASSE") or "ChangeMoi123!")))
    presentes = {d.cle for d in Destination.query.all()}
    for d in donnees.DESTINATIONS:  # les villes manquantes s'ajoutent, les existantes ne sont pas touchees
        if d["cle"] in presentes:
            continue
        d = dict(d)
        d["vitrine_json"] = json.dumps(d.pop("vitrine", []), ensure_ascii=False)
        db.session.add(Destination(**d))
    db.session.flush()
    if not Quartier.query.first():
        for i, q in enumerate(donnees.QUARTIERS):
            db.session.add(Quartier(ordre=i, **q))
        db.session.flush()
    if not Experience.query.first():
        for i, e in enumerate(donnees.EXPERIENCES):
            e = dict(e)
            e["quartier_cle"] = e.pop("quartier")
            db.session.add(Experience(ordre=i, **e))
    else:
        # les experiences creees avant leur traduction recoivent le texte qui leur manque (si le francais n'a pas ete reecrit)
        for e in donnees.EXPERIENCES:
            for x in Experience.query.filter_by(cle=e["cle"]).all():
                for champ in ("texte_ar", "texte_en", "titre_ar", "titre_en"):
                    if e.get(champ) and not (getattr(x, champ) or "").strip() and x.texte == e["texte"]:
                        setattr(x, champ, e[champ])
    if not Maison.query.first():
        quartiers = {q.cle: q for q in Quartier.query.all()}
        for m in donnees.MAISONS:
            m = dict(m)
            quartier = quartiers.get(m.pop("quartier"))
            m["carnet_json"] = json.dumps(m.pop("carnet"), ensure_ascii=False)
            m["journee_json"] = json.dumps(m.pop("journee"), ensure_ascii=False)
            m["autour_json"] = json.dumps(m.pop("autour"), ensure_ascii=False)
            m["visitee_le"] = date.fromisoformat(m["visitee_le"])
            if "lits" not in m:  # un grand lit par chambre, un canape-lit au salon s'il reste des couchages
                lits = [["Chambre %d" % i, 1, 0, 0] for i in range(1, m.get("chambres", 1) + 1)]
                if m.get("couchages", 2) > 2 * m.get("chambres", 1):
                    lits.append(["Salon", 0, 0, 1])
                m["lits"] = lits
            m["lits_json"] = json.dumps(m.pop("lits"), ensure_ascii=False)
            m.setdefault("regles_json", json.dumps({"enfants": True, "bebe": "bebe" in m.get("equipements", ""),
                                                    "animaux": "animaux" in m.get("equipements", ""), "fumeurs": False, "fetes": False}))
            m.setdefault("langues", "fr,ar,en")
            m.setdefault("verification_json", json.dumps(VERIFICATIONS[:6]))
            db.session.add(Maison(quartier=quartier, **m))
        db.session.flush()
        maisons = {m.slug: m for m in Maison.query.all()}
        for slug, auteur, ville, periode, note, texte in donnees.AVIS:
            if slug in maisons:
                db.session.add(Avis(maison=maisons[slug], auteur=auteur, ville=ville, periode=periode,
                                    note=note, texte=texte, approuve=True))
        # Quelques reservations pour que le calendrier ne soit pas vide
        aujourd_hui = date.today()
        exemples = [
            ("dar-el-bahr", 12, 19, "confirmee", "Famille Trabelsi", "21698000001"),
            ("dar-el-bahr", 40, 47, "acompte", "Clara Rossi", "393400000001"),
            ("maison-du-phare", 5, 8, "acompte", "Ahmed Riahi", "21655000002"),
            ("dar-el-qods", 20, 27, "confirmee", "Sophie Durand", "33600000003"),
            ("villa-des-figuiers", 60, 67, "en_attente", "Houssem Tlili", "21622000004"),
            ("dar-el-borj", 9, 12, "confirmee", "Léa Peeters", "32470000005"),
            ("studio-horizon", 30, 60, "acompte", "Jonas Weber", "491700000006"),
        ]
        for slug, d1, d2, statut, nom, tel in exemples:
            m = maisons.get(slug)
            if not m:
                continue
            a, d = aujourd_hui + timedelta(days=d1), aujourd_hui + timedelta(days=d2)
            devis = m.devis(a, d)
            db.session.add(Reservation(numero=numero_demande(), maison=m, arrivee=a, depart=d, voyageurs=min(4, m.couchages),
                                       nom=nom, telephone=tel, email="", statut=statut,
                                       total=devis["total"], acompte=devis["acompte"], part_hote=devis["part_hote"]))
        # Et une indisponibilite proprietaire
        m = maisons.get("dar-zohra")
        if m:
            db.session.add(Indisponibilite(maison=m, debut=aujourd_hui + timedelta(days=15),
                                           fin=aujourd_hui + timedelta(days=22), motif="Zohra reçoit sa famille"))
    db.session.flush()
    rattacher_destinations()
    db.session.commit()
    reprendre_journal()


def reprendre_journal():
    """Reservations anterieures au journal (ou de demonstration) : on note ce que l'on sait, sans inventer l'auteur."""
    for r in Reservation.query.filter(~Reservation.evenements.any()).all():
        journaliser(r, "creation", "Réservation reçue (avant la mise en place du journal).", acteur="—", quand=r.cree_le)
        if r.paiement_declare_le:
            journaliser(r, "paiement_declare", "Le client a déclaré avoir payé%s." % (" (preuve jointe)" if r.preuve else ""), acteur="client", quand=r.paiement_declare_le)
        if r.statut != "en_attente":
            journaliser(r, "statut", "Statut constaté : %s (changement antérieur au journal, auteur non enregistré)." % traduire("statut_" + r.statut, "fr"),
                        acteur="—", quand=r.modifie_le)
        if r.statut in STATUTS_ANNULES and not r.annulee_le:
            r.annulee_le, r.annulee_par = r.modifie_le, "inconnu"
        if r.statut in ("acompte", "terminee") and not r.encaisse_le:
            r.encaisse_le = r.paiement_declare_le or r.modifie_le
    db.session.commit()


def rattacher_destinations():
    """Tout ce qui n'a pas de destination (donnees d'avant les destinations) va dans la premiere : Kelibia."""
    defaut = Destination.query.filter_by(active=True).order_by(Destination.ordre).first() or Destination.query.order_by(Destination.ordre).first()
    if not defaut:
        return
    for q in Quartier.query.filter(Quartier.destination_id.is_(None)).all():
        q.destination_id = defaut.id
    for e in Experience.query.filter(Experience.destination_id.is_(None)).all():
        q = Quartier.query.filter_by(cle=e.quartier_cle).first() if e.quartier_cle else None
        e.destination_id = q.destination_id if q and q.destination_id else defaut.id
    for m in Maison.query.filter(Maison.destination_id.is_(None)).all():
        m.destination_id = (m.quartier.destination_id if m.quartier and m.quartier.destination_id else defaut.id)


with app.app_context():
    initialiser()


# ---------------------------------------------------------------------------
# Recherche
# ---------------------------------------------------------------------------

def maisons_actives(mode="nuit"):
    """Les annonces publiees. Par defaut celles de vacances (par nuit) ; "annee" pour la location a l'annee ; None pour toutes."""
    requete = Maison.query.filter_by(actif=True)
    if mode == "nuit":
        requete = requete.filter(or_(Maison.mode_location.is_(None), Maison.mode_location.notin_(("annee", "coloc"))))
    elif mode in ("annee", "coloc"):
        requete = requete.filter(Maison.mode_location == mode)
    return requete


def maisons_a_montrer(destination=None):
    """Toutes les annonces en ligne, vacances, a l'annee et colocation confondues, pour la selection et la carte des
    pages d'accueil : une maison validee se voit partout. Celles deja louees a l'annee n'y figurent plus."""
    requete = maisons_actives(None)
    if destination is not None:
        requete = requete.filter(Maison.destination_id == destination.id)
    return [m for m in requete.all() if not (m.annuelle and m.louee)]


def destinations_actives():
    return Destination.query.filter_by(active=True).order_by(Destination.ordre).all()


def destination_defaut():
    return Destination.query.filter_by(active=True).order_by(Destination.ordre).first() or Destination.query.order_by(Destination.ordre).first()


def destination_ou_404(cle):
    d = Destination.query.filter_by(cle=cle).first()
    if not d or (not d.active and not (g.utilisateur or g.equipe)):
        abort(404)
    return d


SEUILS_DISTANCE = {"0.5": 0.5, "1": 1.0, "2": 2.0, "5": 5.0}   # km jusqu'a la plage ou au centre-ville


def distance_connue(m, cible):
    """Les kilometres jusqu'a la plage ou au centre (a pied, sinon en voiture), ou None si la maison n'est pas situee."""
    km = getattr(m, "km_" + cible)
    return km if km is not None else getattr(m, "kmv_" + cible)


def rechercher(args):
    """Filtre et trie les maisons selon la requete. Retourne (maisons, criteres)."""
    arrivee = lire_date(args.get("arrivee"))
    depart = lire_date(args.get("depart"))
    if arrivee and depart and depart <= arrivee:
        depart = arrivee + timedelta(days=1)
    voyageurs = entier(args.get("voyageurs"), 0)
    budget = entier(args.get("budget"), 0)
    ambiance = args.get("ambiance") if args.get("ambiance") in donnees.AMBIANCES else ""
    quartier = args.get("quartier", "")
    plage = args.get("plage") if args.get("plage") in SEUILS_DISTANCE else ""
    centre = args.get("centre") if args.get("centre") in SEUILS_DISTANCE else ""
    destination = args.get("destination", "")
    type_logement = args.get("type") if args.get("type") in TYPES_LOGEMENT else ""
    tri = args.get("tri", "pertinence")
    chambres = entier(args.get("chambres"), 0)
    equipements = [e for e in (args.getlist("equipement") if hasattr(args, "getlist") else []) if e in donnees.EQUIPEMENTS]
    instantane = bool(args.get("instantane"))
    mode = args.get("mode") if args.get("mode") in ("annee", "coloc") else "nuit"
    meuble = args.get("meuble") if args.get("meuble") in ("1", "0") else ""
    profil = args.get("profil") if args.get("profil") in PROFILS_COLOC else ""
    if mode in ("annee", "coloc"):
        arrivee = depart = None   # pas de sejour : on cherche un logement, pas des nuits

    requete = maisons_actives(mode)
    if mode == "coloc" and profil:
        requete = requete.filter(or_(Maison.coloc_profil == profil, Maison.coloc_profil == "mixte"))
    if mode in ("annee", "coloc") and meuble:
        requete = requete.filter(Maison.meuble.is_(meuble == "1"))
    if voyageurs:
        requete = requete.filter(Maison.couchages >= voyageurs)
    if destination:
        requete = requete.join(Destination, Maison.destination_id == Destination.id).filter(Destination.cle == destination)
    if quartier:
        requete = requete.join(Quartier).filter(Quartier.cle == quartier)
    if type_logement:
        requete = requete.filter(Maison.type_logement == type_logement)
    if chambres:
        requete = requete.filter(Maison.chambres >= chambres)
    maisons = requete.all()

    for cible, seuil in (("plage", plage), ("centre", centre)):
        if seuil:
            maisons = [m for m in maisons if distance_connue(m, cible) is not None and distance_connue(m, cible) <= SEUILS_DISTANCE[seuil]]
    if ambiance:
        maisons = [m for m in maisons if ambiance in m.liste_ambiances]
    if equipements:
        maisons = [m for m in maisons if set(equipements) <= set(m.liste_equipements)]
    if instantane:
        maisons = [m for m in maisons if m.reservation_instantanee]
    resultats = []
    for m in maisons:
        info = dict(maison=m, devis=None, prix_affiche=m.prix_public)
        if arrivee and depart:
            if not m.disponible(arrivee, depart):
                continue
            devis = m.devis(arrivee, depart)
            if devis is None or devis["nuits"] < m.sejour_min:
                continue
            info["devis"] = devis
            info["prix_affiche"] = devis["moyenne"]
        if budget and info["prix_affiche"] > budget:
            continue
        resultats.append(info)

    def cle_tri(info):
        m = info["maison"]
        if tri == "prix_asc":
            return info["prix_affiche"]
        if tri == "prix_desc":
            return -info["prix_affiche"]
        if tri in ("plage", "centre"):
            return distance_connue(m, tri) if distance_connue(m, tri) is not None else 999
        if tri == "note":
            return -(m.note_moyenne or 0), -(m.note_equipe or 0)
        if tri == "recent":
            return -(m.cree_le or datetime.min).timestamp()
        return (not m.vedette, -(m.note_equipe or 0))

    resultats.sort(key=cle_tri)
    criteres = dict(arrivee=arrivee, depart=depart, voyageurs=voyageurs, budget=budget, chambres=chambres, equipements=equipements, instantane=instantane,
                    ambiance=ambiance, quartier=quartier, plage=plage, centre=centre, destination=destination, tri=tri, type=type_logement, mode=mode, meuble=meuble, profil=profil)
    return resultats, criteres


# ---------------------------------------------------------------------------
# Pages publiques
# ---------------------------------------------------------------------------

@app.route("/")
def accueil():
    """L'accueil national : les destinations, puis une selection de maisons de toute la cote."""
    toutes = maisons_actives().all()
    # les coups de coeur d'abord, puis les maisons les plus recentes : une annonce qui vient d'etre publiee se voit tout de suite
    vedettes = sorted(maisons_a_montrer(), key=lambda m: (not m.vedette, -(m.cree_le or datetime.min).timestamp()))[:8]
    avis = (Avis.query.join(Maison).filter(Avis.approuve.is_(True), Maison.actif.is_(True))
            .order_by(Avis.note.desc(), Avis.cree_le.desc()).limit(6).all())
    compteurs = {a: sum(1 for m in toutes if a in m.liste_ambiances) for a in donnees.AMBIANCES}
    ouvertes = destinations_actives()
    vitrine = ouvertes[0] if ouvertes else None  # la destination dont la photo fait la banniere
    ouvertes = sorted(ouvertes, key=lambda d: (d.ordre, d.nb_maisons == 0))  # region par region, dans l'ordre de la cote
    return render_template("site/accueil.html", vedettes=vedettes, maisons=toutes, avis=avis, compteurs=compteurs,
                           ouvertes=ouvertes, vitrine=vitrine, prix_min=min([m.prix_public for m in toutes] or [0]))


@app.route("/<cle>")
def destination_page(cle):
    """La page d'une destination : la banniere, l'ete ici, ses maisons, sa carte, ses quartiers, son passeport."""
    d = destination_ou_404(cle)
    toutes = [m for m in maisons_actives().filter(Maison.destination_id == d.id).all()]
    sur_carte = maisons_a_montrer(d)
    vedettes = sorted(sur_carte, key=lambda m: (not m.vedette, -(m.cree_le or datetime.min).timestamp()))[:12]
    avis = (Avis.query.join(Maison).filter(Avis.approuve.is_(True), Maison.actif.is_(True), Maison.destination_id == d.id)
            .order_by(Avis.note.desc(), Avis.cree_le.desc()).limit(6).all())
    journee = max(toutes, key=lambda m: m.note_equipe or 0) if toutes else None
    compteurs = {a: sum(1 for m in toutes if a in m.liste_ambiances) for a in donnees.AMBIANCES}
    experiences = Experience.query.filter_by(actif=True, destination_id=d.id).order_by(Experience.ordre).limit(4).all()
    return render_template("site/destination.html", d=d, vedettes=vedettes, maisons=toutes, sur_carte=sur_carte, avis=avis, compteurs=compteurs,
                           adresses=adresses_par_categorie(d), CATEGORIES_ADRESSES=CATEGORIES_ADRESSES,
                           quartiers=d.quartiers, journee=journee, experiences=experiences,
                           prix_min=min([m.prix_public for m in toutes] or [0]))


@app.route("/maisons")
def maisons():
    resultats, criteres = rechercher(request.args)
    quartiers = Quartier.query.order_by(Quartier.ordre).all()
    d = Destination.query.filter_by(cle=criteres["destination"]).first() if criteres["destination"] else None
    if d:
        quartiers = [q for q in quartiers if q.destination_id == d.id]
    return render_template("site/maisons.html", resultats=resultats, criteres=criteres, quartiers=quartiers, d=d,
                           vue=request.args.get("vue", "liste"))


@app.route("/cote")
def cote():
    d = destination_defaut()
    return redirect(url_for("cote_destination", cle=d.cle)) if d else abort(404)


@app.route("/<cle>/cote")
def cote_destination(cle):
    d = destination_ou_404(cle)
    return render_template("site/cote.html", d=d, maisons=maisons_a_montrer(d),
                           quartiers=d.quartiers,
                           experiences=Experience.query.filter_by(actif=True, destination_id=d.id).order_by(Experience.ordre).all())


@app.route("/maison/<slug>")
def fiche(slug):
    m = Maison.query.filter_by(slug=slug).first_or_404()
    if not m.actif and not (g.utilisateur or g.equipe):
        abort(404)
    arrivee = lire_date(request.args.get("arrivee"))
    depart = lire_date(request.args.get("depart"))
    devis = None
    erreur = None
    if m.annuelle:
        arrivee = depart = None
    elif arrivee and depart and depart > arrivee:
        if not m.disponible(arrivee, depart):
            erreur = traduire("dates_indispo", g.langue)
        else:
            devis = m.devis(arrivee, depart, g.parametres.acompte_pct)
            if devis["nuits"] < m.sejour_min:
                erreur = traduire("sejour_trop_court", g.langue)
                devis = None
    voisines = [x for x in maisons_actives(m.mode_location or "nuit").filter(Maison.id != m.id, Maison.destination_id == m.destination_id).all()
                if x.quartier_id == m.quartier_id or set(x.liste_ambiances) & set(m.liste_ambiances)][:3]
    experiences = Experience.query.filter_by(actif=True, quartier_cle=m.quartier.cle if m.quartier else "").order_by(Experience.ordre).limit(3).all()
    texte_wa = "%s, %s « %s » (%s)." % (
        {"fr": "Bonjour", "ar": "مرحباً", "en": "Hello"}[g.langue],
        {"fr": "je suis intéressé(e) par la maison", "ar": "أنا مهتم بالبيت", "en": "I'm interested in the house"}[g.langue],
        m.titre_l(g.langue), racine_site() + url_for("fiche", slug=m.slug))
    if arrivee and depart:
        texte_wa += " %s %s -> %s." % ({"fr": "Dates :", "ar": "التواريخ:", "en": "Dates:"}[g.langue], jour_court(arrivee), jour_court(depart))
    return render_template("site/fiche.html", m=m, arrivee=arrivee, depart=depart, devis=devis, erreur=erreur, autour=adresses_autour(m), aujourd_hui=date.today(),
                           voisines=voisines, experiences=experiences, voyageurs=entier(request.args.get("voyageurs"), 2),
                           whatsapp=lien_whatsapp(g.parametres.whatsapp, texte_wa), points_forts=points_forts(m), faq=faq_maison(m))


@app.route("/illustration/<slug>.svg")
def illustration(slug):
    m = Maison.query.filter_by(slug=slug).first_or_404()
    svg = illustrations.scene(m.slug, m.palette, m.quartier.cle if m.quartier else "mansoura",
                              vue_fort="vue_fort" in m.liste_equipements, jardin="jardin" in m.liste_equipements)
    reponse = Response(svg, mimetype="image/svg+xml")
    reponse.headers["Cache-Control"] = "public, max-age=86400"
    return reponse


@app.route("/illustration/quartier/<cle>.svg")
def illustration_quartier(cle):
    q = Quartier.query.filter_by(cle=cle).first_or_404()
    svg = illustrations.scene("quartier-" + q.cle, {"port": "dore", "medina": "nuit", "hammam-jebli": "midi"}.get(q.cle, "matin"), q.cle, largeur=800, hauteur=420)
    reponse = Response(svg, mimetype="image/svg+xml")
    reponse.headers["Cache-Control"] = "public, max-age=86400"
    return reponse


@app.route("/reserver/<slug>", methods=["GET", "POST"])
def reserver(slug):
    m = Maison.query.filter_by(slug=slug, actif=True).first_or_404()
    source = request.form if request.method == "POST" else request.args
    arrivee = lire_date(source.get("arrivee"))
    depart = lire_date(source.get("depart"))
    voyageurs = entier(source.get("voyageurs"), 2)
    devis = None
    erreur = None
    if m.annuelle:
        # Location a l'annee : une date d'entree souhaitee, un an de location, des frais regles une fois
        depart = arrivee + timedelta(days=365) if arrivee else None
        if arrivee:
            if arrivee < date.today() or m.louee or not m.disponible(arrivee, depart):
                erreur = traduire("coloc_complete" if m.colocation else "annee_deja_louee", g.langue) if m.louee else traduire("dates_indispo", g.langue)
            else:
                devis = m.devis_annuel(arrivee)
    elif arrivee and depart and depart > arrivee:
        if request.method == "POST":
            synchroniser_si_besoin(m)
        if arrivee < date.today():
            erreur = traduire("dates_indispo", g.langue)
        elif not m.disponible(arrivee, depart):
            erreur = traduire("dates_indispo", g.langue)
        else:
            devis = m.devis(arrivee, depart, g.parametres.acompte_pct)
            if devis["nuits"] < m.sejour_min:
                erreur = traduire("sejour_trop_court", g.langue)
                devis = None
    if request.method == "POST":
        nom = (request.form.get("nom") or "").strip()
        telephone = (request.form.get("telephone") or "").strip()
        email = (request.form.get("email") or "").strip()
        piece = lire_piece_identite(request.form.get("piece_identite"))
        if not (nom and telephone and devis):
            erreur = erreur or traduire("champ_requis", g.langue)
        elif not piece:
            erreur = traduire("piece_invalide", g.langue)
        else:
            r = Reservation(numero=numero_demande(), maison=m, arrivee=arrivee, depart=depart,
                            voyageurs=max(1, min(voyageurs, m.couchages)), nom=nom, telephone=telephone, piece_identite=piece,
                            email=email, message=(request.form.get("message") or "").strip()[:2000],
                            langue=g.langue, total=devis["total"], acompte=devis["acompte"],
                            paiement_choix="acompte", mode_paiement="virement",   # le client choisit apres la confirmation, sur sa page de suivi
                            commission_pct=100 if m.annuelle else g.parametres.commission,
                            part_hote=None if m.annuelle else devis["part_hote"])
            db.session.add(r)
            journaliser(r, "creation", "Demande envoyée depuis le site : %s, %d voyageur(s), %d DT." % (
                "location à l'année" if m.annuelle else "%d nuit(s)" % r.nuits, r.voyageurs, r.total), acteur="client")
            db.session.commit()
            session.setdefault("mes_demandes", [])
            session["mes_demandes"] = (session["mes_demandes"] + [r.numero])[-10:]
            if m.reservation_instantanee and not m.annuelle and confirmer_demande(r, par="réservation instantanée", instantane=True)[0]:
                prevenir_hote(r)      # l'hote est informe d'une reservation ferme
                prevenir_client(r)    # le client recoit tout de suite les instructions de paiement
            else:
                prevenir_hote(r)
                planifier_rappel_hote(r)
                if r.email:
                    envoyer_courriel(r.email, "%s - %s" % (traduire("demande_envoyee", g.langue), r.numero),
                                     "%s %s.\n%s" % (traduire("demande_envoyee_texte", g.langue), r.numero, traduire("demande_suite", g.langue)))
            return redirect(url_for("confirmation", numero=r.numero))
    concurrence = bool(devis) and any(x.statut == "en_attente" and x.arrivee < depart and x.depart > arrivee for x in m.reservations)
    return render_template("site/reserver.html", m=m, arrivee=arrivee, depart=depart, voyageurs=voyageurs,
                           devis=devis, erreur=erreur, form=source, concurrence=concurrence)


@app.route("/demande/<numero>")
def confirmation(numero):
    r = Reservation.query.filter_by(numero=numero).first_or_404()
    if numero not in session.get("mes_demandes", []) and not (g.utilisateur or g.equipe):
        return redirect(url_for("suivi", numero=numero))
    texte = "%s %s. %s %s -> %s." % ({"fr": "Bonjour, ma demande", "ar": "مرحباً، طلبي", "en": "Hello, my request"}[g.langue],
                                      r.numero, r.maison.titre_l(g.langue), jour_court(r.arrivee), jour_court(r.depart))
    return render_template("site/confirmation.html", r=r, whatsapp=lien_whatsapp(g.parametres.whatsapp, texte))


def demande_du_client(numero):
    """La demande, si ce navigateur l'a creee ou retrouvee par le suivi (ou si l'on est connecte)."""
    r = Reservation.query.filter_by(numero=numero).first_or_404()
    if numero not in session.get("mes_demandes", []) and not (g.utilisateur or g.equipe):
        abort(403)
    return r


# ---------------------------------------------------------------------------
# Paiement par carte bancaire : Konnect (konnect.network) ou Paymee (paymee.tn), les passerelles
# tunisiennes. Le site cree une session de paiement, envoie le client sur la page securisee de la
# passerelle, puis celle-ci nous rappelle (webhook) et le client revient : la reservation passe
# « Paiement recu » sans intervention. Aucune donnee de carte ne transite par le site.
# ---------------------------------------------------------------------------
FOURNISSEURS_PAIEMENT = {
    "konnect": {"nom": "Konnect", "prod": "https://api.konnect.network/api/v2", "test": "https://api.preprod.konnect.network/api/v2",
                "inscription": "https://konnect.network", "moyens": "Visa, Mastercard, cartes bancaires tunisiennes, e-DINAR, Flouci/Konnect"},
    "paymee": {"nom": "Paymee", "prod": "https://app.paymee.tn/api/v2", "test": "https://sandbox.paymee.tn/api/v2",
               "inscription": "https://www.paymee.tn", "moyens": "Visa, Mastercard, cartes bancaires tunisiennes"},
}
NOMS_MODES_PAIEMENT = {"virement": "virement", "d17": "D17/Flouci", "carte": "carte bancaire"}


def paiement_en_ligne_actif(p=None):
    p = p or getattr(g, "parametres", None) or Parametres.query.first()
    return bool(p and p.paiement_fournisseur in FOURNISSEURS_PAIEMENT and p.paiement_cle)


def appel_api_paiement(url, entetes, corps=None, methode=None):
    """Un appel HTTP JSON vers la passerelle (isole pour les tests)."""
    donnees = json.dumps(corps).encode("utf-8") if corps is not None else None
    req = Request(url, data=donnees, method=methode or ("POST" if donnees else "GET"),
                  headers=dict({"Content-Type": "application/json", "Accept": "application/json"}, **entetes))
    with urlopen(req, timeout=25) as rep:
        return json.loads(rep.read().decode("utf-8") or "{}")


def creer_paiement_en_ligne(r):
    """Cree la session de paiement chez la passerelle et retourne (url_de_paiement, reference)."""
    p = g.parametres
    f = FOURNISSEURS_PAIEMENT[p.paiement_fournisseur]
    base = f["test"] if p.paiement_test else f["prod"]
    racine = racine_site()
    retour = racine + url_for("paiement_retour", numero=r.numero)
    prenom, _, nom = (r.nom or "Client").strip().partition(" ")
    if p.paiement_fournisseur == "konnect":
        rep = appel_api_paiement(base + "/payments/init-payment", {"x-api-key": p.paiement_cle}, {
            "receiverWalletId": p.paiement_wallet, "token": "TND", "amount": int(round(r.a_payer * 1000)), "type": "immediate",
            "description": "%s %s - %s" % (p.nom_site, r.numero, r.maison.titre), "lifespan": 30, "checkoutForm": False,
            "acceptedPaymentMethods": ["bank_card", "wallet", "e-DINAR"], "addPaymentFeesToAmount": False,
            "firstName": prenom[:50], "lastName": (nom or "-")[:50], "phoneNumber": r.telephone[:20], "email": r.email or "",
            "orderId": r.numero, "webhook": racine + url_for("paiement_webhook", fournisseur="konnect"), "silentWebhook": True,
            "successUrl": retour, "failUrl": retour + "?echec=1", "theme": "light"})
        return rep["payUrl"], rep["paymentRef"]
    rep = appel_api_paiement(base + "/payments/create", {"Authorization": "Token " + p.paiement_cle}, {
        "amount": float(r.a_payer), "note": "%s %s" % (p.nom_site, r.numero), "first_name": prenom[:50], "last_name": (nom or "-")[:50],
        "email": r.email or "client@%s" % (request.host.split(":")[0] if request else "ikrilidar.tn"), "phone": r.telephone[:20],
        "return_url": retour, "cancel_url": retour + "?echec=1", "webhook_url": racine + url_for("paiement_webhook", fournisseur="paymee"),
        "order_id": r.numero})
    if not rep.get("status"):
        raise RuntimeError(rep.get("message") or "Paymee : refus")
    return rep["data"]["payment_url"], rep["data"]["token"]


def verifier_paiement_en_ligne(r):
    """Demande a la passerelle si la session de paiement de r est reglee. Retourne True/False."""
    p = g.parametres
    f = FOURNISSEURS_PAIEMENT[p.paiement_fournisseur]
    base = f["test"] if p.paiement_test else f["prod"]
    if not r.paiement_en_ligne_ref:
        return False
    if p.paiement_fournisseur == "konnect":
        rep = appel_api_paiement(base + "/payments/" + r.paiement_en_ligne_ref, {"x-api-key": p.paiement_cle})
        return (rep.get("payment") or {}).get("status") == "completed"
    rep = appel_api_paiement(base + "/payments/" + r.paiement_en_ligne_ref + "/check", {"Authorization": "Token " + p.paiement_cle})
    return bool(rep.get("status")) and bool((rep.get("data") or {}).get("payment_status"))


def enregistrer_paiement_carte(r):
    """La passerelle confirme : paiement recu, sejour garanti, hote et client prevenus."""
    if r.statut in ("acompte", "terminee"):
        return
    maintenant = datetime.utcnow()
    poser_statut(r, "acompte")
    r.mode_paiement = "carte"
    r.paiement_declare_le = r.paiement_declare_le or maintenant
    r.paiement_reference = ("Carte %s" % r.paiement_en_ligne_ref)[:120]
    r.modifie_le = maintenant
    r.note_interne = ((r.note_interne or "") + "\nPaiement par carte confirmé par %s le %s (réf. %s)."
                      % (FOURNISSEURS_PAIEMENT.get(g.parametres.paiement_fournisseur, {}).get("nom", "la passerelle"), maintenant.strftime("%Y-%m-%d %H:%M"), r.paiement_en_ligne_ref)).strip()
    journaliser(r, "paiement", "Paiement par carte de %d DT confirmé par la passerelle (réf. %s). Séjour garanti." % (r.a_payer, r.paiement_en_ligne_ref), acteur="passerelle")
    db.session.commit()
    prevenir_client(r)
    alerter_equipe(r, "Paiement par carte reçu, réservation confirmée", manuel="confirmez au client, et envoyez au propriétaire les coordonnées du client.",
                   ecrire=("client", "proprietaire"))
    envoyer_courriel(g.parametres.notification_email or g.parametres.email, "Paiement carte reçu %s - %s" % (r.numero, r.maison.titre),
                     "%s a payé %d DT par carte bancaire pour %s (%s -> %s). Référence : %s. La réservation est passée en « Paiement reçu »."
                     % (r.nom, r.a_payer, r.maison.titre, jour_court(r.arrivee), jour_court(r.depart), r.paiement_en_ligne_ref))


@app.route("/demande/<numero>/payer-en-ligne", methods=["POST"])
def demande_payer_en_ligne(numero):
    r = demande_du_client(numero)
    if r.statut != "confirmee" or not paiement_en_ligne_actif():
        return redirect(url_for("confirmation", numero=r.numero))
    try:
        url_paiement, ref = creer_paiement_en_ligne(r)
    except Exception as e:
        app.logger.warning("Paiement en ligne impossible pour %s : %s", r.numero, e)
        flash(traduire("carte_indisponible", g.langue), "erreur")
        return redirect(url_for("confirmation", numero=r.numero))
    r.paiement_en_ligne_ref = ref[:120]
    r.mode_paiement = "carte"
    r.modifie_le = datetime.utcnow()
    db.session.commit()
    return redirect(url_paiement)


@app.route("/paiement/retour/<numero>")
def paiement_retour(numero):
    """Le client revient de la page de la passerelle : on verifie aupres d'elle, jamais sur la seule parole de l'URL."""
    r = Reservation.query.filter_by(numero=numero).first_or_404()
    session.setdefault("mes_demandes", [])
    if numero not in session["mes_demandes"]:
        session["mes_demandes"] = (session["mes_demandes"] + [numero])[-10:]
    if r.statut == "confirmee" and paiement_en_ligne_actif():
        try:
            if verifier_paiement_en_ligne(r):
                enregistrer_paiement_carte(r)
                flash(traduire("carte_reussie", g.langue), "ok")
            elif request.args.get("echec"):
                flash(traduire("carte_echec", g.langue), "erreur")
            else:
                flash(traduire("carte_en_cours", g.langue), "ok")
        except Exception as e:
            app.logger.warning("Verification paiement %s : %s", numero, e)
            flash(traduire("carte_en_cours", g.langue), "ok")
    return redirect(url_for("confirmation", numero=r.numero))


@app.route("/api/paiement/<fournisseur>", methods=["GET", "POST"])
def paiement_webhook(fournisseur):
    """Appele par la passerelle quand un paiement aboutit. On retrouve la reservation par la reference
    et l'on reverifie aupres de la passerelle avant d'y croire."""
    if fournisseur not in FOURNISSEURS_PAIEMENT or not paiement_en_ligne_actif():
        abort(404)
    corps = request.get_json(silent=True) or {}
    ref = request.args.get("payment_ref") or corps.get("token") or corps.get("payment_ref") or ""
    numero = corps.get("order_id") or ""
    r = (Reservation.query.filter_by(paiement_en_ligne_ref=ref).first() if ref else None) or (Reservation.query.filter_by(numero=numero).first() if numero else None)
    if not r:
        return jsonify(ok=False), 404
    try:
        if r.statut == "confirmee" and verifier_paiement_en_ligne(r):
            enregistrer_paiement_carte(r)
    except Exception as e:
        app.logger.warning("Webhook paiement %s : %s", fournisseur, e)
        return jsonify(ok=False), 502
    return jsonify(ok=True, statut=r.statut)


@app.route("/demande/<numero>/choix-paiement", methods=["POST"])
def demande_choix_paiement(numero):
    """Une fois la demande confirmee, le client choisit de regler l'acompte ou la totalite."""
    r = demande_du_client(numero)
    choix = "total" if request.form.get("paiement_choix") == "total" else "acompte"
    if r.statut == "confirmee" and not r.maison.annuelle and not r.paiement_declare_le and not r.paiement_echu and choix != (r.paiement_choix or "acompte"):
        r.paiement_choix = choix
        r.modifie_le = datetime.utcnow()
        journaliser(r, "choix_paiement", "Le client choisit de régler %s : %d DT." % ("la totalité" if choix == "total" else "l'acompte", r.a_payer), acteur="client")
        db.session.commit()
    return redirect(url_for("confirmation", numero=r.numero) + "#paiement")


@app.route("/demande/<numero>/paiement", methods=["POST"])
def demande_paiement(numero):
    """Le client dit qu'il a paye : reference et, s'il veut, la photo du recu."""
    r = demande_du_client(numero)
    if r.statut != "confirmee":
        return redirect(url_for("confirmation", numero=r.numero))
    r.paiement_reference = (request.form.get("reference") or "").strip()[:120]
    if request.form.get("mode") in ("virement", "d17"):
        r.mode_paiement = request.form.get("mode")
    fichier = request.files.get("preuve")
    if fichier and fichier.filename:
        ext = fichier.filename.rsplit(".", 1)[-1].lower() if "." in fichier.filename else ""
        if ext in EXTENSIONS_PHOTO | {"pdf"}:
            os.makedirs(app.config["DOSSIER_PREUVES"], exist_ok=True)
            nom = secure_filename("%s-%s.%s" % (r.numero, uuid.uuid4().hex[:8], ext))
            fichier.save(os.path.join(app.config["DOSSIER_PREUVES"], nom))
            persistance.garder(os.path.join(app.config["DOSSIER_PREUVES"], nom))
            r.preuve = nom
    r.paiement_declare_le = datetime.utcnow()
    r.modifie_le = datetime.utcnow()
    journaliser(r, "paiement_declare", "Le client déclare avoir payé %d DT par %s. Référence : %s. Preuve jointe : %s. À vérifier sur le compte, puis passer en « Acompte reçu »."
                % (r.a_payer, NOMS_MODES_PAIEMENT.get(r.mode_paiement, "virement"), r.paiement_reference or "—", "oui" if r.preuve else "non"), acteur="client")
    db.session.commit()
    alerter_equipe(r, "Le client déclare avoir payé", "à vérifier sur votre compte", "vérifiez votre compte, puis passez la réservation en « Acompte reçu » dans sa fiche.")
    envoyer_courriel(g.parametres.notification_email or g.parametres.email, "Paiement déclaré %s - %s" % (r.numero, r.maison.titre),
                     "%s dit avoir payé %d DT (%s) pour la demande %s.\nRéférence : %s\nPreuve jointe : %s\n\nÀ vérifier puis passer en « Acompte reçu » dans l'administration."
                     % (r.nom, r.a_payer, NOMS_MODES_PAIEMENT.get(r.mode_paiement, "virement"), r.numero, r.paiement_reference or "-", "oui" if r.preuve else "non"))
    flash(traduire("paiement_declare_merci", g.langue), "ok")
    return redirect(url_for("confirmation", numero=r.numero))


@app.route("/demande/<numero>/annuler", methods=["POST"])
def demande_annuler(numero):
    r = demande_du_client(numero)
    if r.statut in ("en_attente", "confirmee", "acompte"):
        avant = r.statut
        poser_statut(r, "annulee", par="client")
        detail = "Le client a annulé lui-même depuis le site (statut précédent : %s)." % traduire("statut_" + avant, "fr")
        if r.paye:
            detail += " Il avait %s %d DT : %s." % ("payé" if r.paiement_sur == "recu" else "déclaré avoir payé", r.paye,
                                                  "annulation dans le délai gratuit, à rembourser" if r.annulation_gratuite else "hors délai d'annulation gratuite, l'équipe décide du remboursement")
        journaliser(r, "annulation", detail, acteur="client")
        db.session.commit()
        alerter_equipe(r, "Le client a annulé sa demande", manuel="prévenez le propriétaire si vous lui aviez transmis la demande.", ecrire=("proprietaire",))
        envoyer_courriel(g.parametres.notification_email or g.parametres.email, "Annulation %s - %s" % (r.numero, r.maison.titre),
                         "%s a annulé sa demande %s (%s -> %s)." % (r.nom, r.numero, jour_court(r.arrivee), jour_court(r.depart)))
        flash(traduire("demande_annulee_ok", g.langue), "ok")
    return redirect(url_for("confirmation", numero=r.numero))


@app.route("/suivi", methods=["GET", "POST"])
def suivi():
    r = None
    erreur = None
    numero = (request.values.get("numero") or "").strip().upper()
    if request.method == "POST":
        telephone = re.sub(r"\D", "", request.form.get("telephone") or "")
        r = Reservation.query.filter_by(numero=numero).first()
        if not r or re.sub(r"\D", "", r.telephone)[-8:] != telephone[-8:] or len(telephone) < 8:
            r = None
            erreur = traduire("introuvable", g.langue)
        else:
            session["mes_demandes"] = (session.get("mes_demandes", []) + [r.numero])[-10:]
    texte = "%s %s." % ({"fr": "Bonjour, ma demande", "ar": "مرحباً، طلبي", "en": "Hello, my request"}[g.langue], numero) if r else ""
    return render_template("site/suivi.html", r=r, erreur=erreur, numero=numero, whatsapp=lien_whatsapp(g.parametres.whatsapp, texte))


# --- Synchronisation iCal avec les autres plateformes ----------------------------

def lire_ics(texte):
    """Les periodes (debut inclus, fin exclue, resume) d'un fichier iCal. Tolerant : Airbnb, Booking, Google."""
    lignes = []
    for brute in texte.replace("\r\n", "\n").replace("\r", "\n").split("\n"):
        if brute[:1] in (" ", "\t") and lignes:
            lignes[-1] += brute[1:]
        else:
            lignes.append(brute)
    periodes = []
    evenement = None
    for ligne in lignes:
        if ligne.startswith("BEGIN:VEVENT"):
            evenement = {}
        elif ligne.startswith("END:VEVENT") and evenement is not None:
            d, f = evenement.get("DTSTART"), evenement.get("DTEND")
            if d and evenement.get("STATUS", "").upper() != "CANCELLED":
                f = f or d + timedelta(days=1)
                if f <= d:
                    f = d + timedelta(days=1)
                periodes.append((d, f, evenement.get("SUMMARY", "")[:80]))
            evenement = None
        elif evenement is not None and ":" in ligne:
            cle, valeur = ligne.split(":", 1)
            nom = cle.split(";")[0].upper()
            if nom in ("DTSTART", "DTEND"):
                chiffres = re.sub(r"\D", "", valeur)[:8]
                try:
                    evenement[nom] = date(int(chiffres[:4]), int(chiffres[4:6]), int(chiffres[6:8]))
                except ValueError:
                    pass
            elif nom in ("SUMMARY", "STATUS"):
                evenement[nom] = valeur.strip()
    return periodes


def telecharger_ics(url):
    if not url.lower().startswith(("http://", "https://")):
        raise ValueError("Le lien doit commencer par http:// ou https://")
    req = Request(url, headers={"User-Agent": "Ikrilidar-iCal/1.0"})
    with urlopen(req, timeout=12) as rep:
        return rep.read(2_000_000).decode("utf-8", "replace")


def synchroniser_calendrier(ce):
    """Relit un calendrier externe et remplace les dates qu'il avait importees. Rend True si tout va bien."""
    source = "ical:%d" % ce.id
    try:
        texte = telecharger_ics(ce.url)
        if "BEGIN:VCALENDAR" not in texte:
            raise ValueError("Ce lien ne renvoie pas un calendrier iCal")
        periodes = lire_ics(texte)
    except Exception as e:  # reseau, format : on garde les anciennes dates et on note l'erreur
        ce.derniere_sync = datetime.utcnow()
        ce.dernier_resultat = ("Erreur : %s" % e)[:200]
        db.session.commit()
        return False
    limite = date.today() - timedelta(days=30)
    Indisponibilite.query.filter_by(maison_id=ce.maison_id, source=source).delete()
    n = 0
    for d, f, resume in periodes:
        if f < limite:
            continue
        db.session.add(Indisponibilite(maison_id=ce.maison_id, debut=d, fin=f, source=source,
                                       motif=(ce.nom + (" : " + resume if resume else ""))[:120]))
        n += 1
    ce.nb_periodes = n
    ce.derniere_sync = datetime.utcnow()
    ce.dernier_resultat = "OK, %d période(s)" % n
    db.session.commit()
    return True


def synchroniser_si_besoin(m, max_age_minutes=60):
    """Appelee avant d'afficher ou de verifier les disponibilites : les calendriers externes trop vieux sont relus."""
    for ce in m.calendriers_externes:
        if ce.actif and (not ce.derniere_sync or ce.derniere_sync < datetime.utcnow() - timedelta(minutes=max_age_minutes)):
            synchroniser_calendrier(ce)
            db.session.expire(m, ["indisponibilites"])


@app.route("/calendrier/<slug>/<jeton>.ics")
def ical_export(slug, jeton):
    """Le calendrier de la maison a importer dans Airbnb, Booking ou Google Agenda : dates prises, sans noms."""
    m = Maison.query.filter_by(slug=slug).first_or_404()
    if not m.ical_jeton or not hmac.compare_digest(m.ical_jeton, jeton):
        abort(404)
    lignes = ["BEGIN:VCALENDAR", "VERSION:2.0", "PRODID:-//Ikrilidar//Calendrier//FR", "CALSCALE:GREGORIAN",
              "X-WR-CALNAME:%s - %s" % (m.titre, g.parametres.nom_site)]
    maintenant = datetime.utcnow().strftime("%Y%m%dT%H%M%SZ")
    limite = date.today() - timedelta(days=30)
    for r in m.reservations:
        if r.statut in STATUTS_BLOQUANTS and r.depart >= limite:
            lignes += ["BEGIN:VEVENT", "UID:%s@ikrilidar" % r.numero, "DTSTAMP:" + maintenant,
                       "DTSTART;VALUE=DATE:" + r.arrivee.strftime("%Y%m%d"), "DTEND;VALUE=DATE:" + r.depart.strftime("%Y%m%d"),
                       "SUMMARY:Réservé (%s)" % g.parametres.nom_site, "END:VEVENT"]
    for i in m.indisponibilites:
        if not i.source and i.fin >= limite:  # on ne reexporte pas ce qui vient d'ailleurs, sinon les calendriers se font echo
            lignes += ["BEGIN:VEVENT", "UID:bloque-%d@ikrilidar" % i.id, "DTSTAMP:" + maintenant,
                       "DTSTART;VALUE=DATE:" + i.debut.strftime("%Y%m%d"), "DTEND;VALUE=DATE:" + i.fin.strftime("%Y%m%d"),
                       "SUMMARY:Indisponible", "END:VEVENT"]
    lignes.append("END:VCALENDAR")
    return Response("\r\n".join(lignes) + "\r\n", mimetype="text/calendar; charset=utf-8",
                    headers={"Content-Disposition": "inline; filename=%s.ics" % m.slug})


@app.route("/sante")
def sante():
    """Pour l'hebergeur : le site est-il pret a repondre ? (ne touche ni a la base ni a la session)"""
    return Response("ok", mimetype="text/plain")


@app.route("/taches/echeances")
def tache_echeances():
    """Demandes sans reponse et confirmations non payees : a appeler toutes les heures (cle = SECRET_KEY tronquee)."""
    jeton_hebergeur = os.environ.get("AMPLE_JOB_TOKEN") or ""
    par_hebergeur = bool(jeton_hebergeur) and hmac.compare_digest(request.headers.get("Ample-Job-Token") or "", jeton_hebergeur)
    if not par_hebergeur and not hmac.compare_digest(request.args.get("cle") or "", cle_tache()):
        abort(404)
    expirees, liberees = appliquer_echeances()
    return Response("expirees : %s\nliberees : %s" % (", ".join(r.numero for r in expirees) or "-", ", ".join(r.numero for r in liberees) or "-"),
                    mimetype="text/plain; charset=utf-8")


@app.route("/taches/synchroniser-ical")
def tache_synchroniser_ical():
    """A appeler toutes les heures par une tache planifiee (cle = SECRET_KEY tronquee), ou a la main."""
    cle = request.args.get("cle") or ""
    if not hmac.compare_digest(cle, cle_tache()):
        abort(404)
    resultats = []
    for ce in CalendrierExterne.query.filter_by(actif=True).all():
        resultats.append("%s / %s : %s" % (ce.maison.titre, ce.nom, "ok" if synchroniser_calendrier(ce) else ce.dernier_resultat))
    return Response("\n".join(resultats) or "Aucun calendrier externe.", mimetype="text/plain; charset=utf-8")


@app.route("/taches/essai-telegram")
def tache_essai_telegram():
    """Envoie l'alerte Telegram d'essai sans passer par l'administration (cle = SECRET_KEY tronquee) :
    sert a verifier, depuis l'hebergeur, que les alertes partent bien."""
    if not hmac.compare_digest(request.args.get("cle") or "", cle_tache()):
        abort(404)
    p = Parametres.query.first()
    essai_ok, detail = envoyer_telegram("\n".join([
        "🔔 Essai : vos alertes Telegram fonctionnent", "☁️ Message envoyé depuis le nouvel hébergement du site",
        "🕒 " + datetime.utcnow().strftime("%d/%m/%Y %H:%M") + " UTC"]),
        racine_site() + url_for("admin_reservations"), "Voir les réservations", p=p)
    return Response("envoye" if essai_ok else "non envoye : %s" % detail, status=200 if essai_ok else 502,
                    mimetype="text/plain; charset=utf-8")


def cle_tache():
    return hashlib.sha256(("tache:" + app.config["SECRET_KEY"]).encode()).hexdigest()[:32]


# --- L'hote accepte ou refuse une demande depuis son telephone, sans se connecter ----

def jeton_decision(r):
    message = "%d:%s:%s" % (r.id, r.numero, r.cree_le.isoformat() if r.cree_le else "")
    return hmac.new(app.config["SECRET_KEY"].encode(), message.encode(), hashlib.sha256).hexdigest()[:32]


def racine_site():
    """L'adresse publique du site, pour les liens envoyes par courriel, WhatsApp ou iCal.
    Derriere un proxy, l'adresse vue par Flask peut etre interne : on prefere
    l'adresse reglee dans Parametres, puis la variable SITE_URL, puis la requete."""
    try:
        p = Parametres.query.first()
        if p and p.url_site:
            return p.url_site.strip().rstrip("/")
    except Exception:
        pass
    return (os.environ.get("SITE_URL") or request.url_root).strip().rstrip("/")


def liens_decision(r):
    base = racine_site()
    return {d: base + url_for("hote_decision", numero=r.numero, jeton=jeton_decision(r), decision=d) for d in ("accepter", "refuser")}


def message_hote(r, lg="fr"):
    """Le texte envoye a l'hote (e-mail, WhatsApp) : la demande en bref et les deux liens,
    ou, en reservation instantanee, la reservation ferme et ce qu'il doit faire."""
    if r.maison.annuelle:
        return message_hote_annee(r, lg)
    if contact_client_visible(r):
        return traduire("hote_msg_payee", lg) % (r.maison.titre_l(lg), jour_court(r.arrivee), jour_court(r.depart), r.nuits, r.voyageurs, r.nom, r.telephone,
                                                 r.piece_identite or "—", max(0, r.du_proprietaire), r.solde_arrivee)
    if r.statut != "en_attente":
        visible = False
        return traduire("hote_msg_confirmee", lg) % (r.maison.titre_l(lg), jour_court(r.arrivee), jour_court(r.depart), r.nuits, r.voyageurs,
                                                     r.nom if visible else prenom_client(r),
                                                     r.telephone if visible else traduire("contact_apres_paiement", lg), r.part_proprietaire, racine_site() + url_for("admin_calendrier", maison_id=r.maison_id))
    liens = liens_decision(r)
    return traduire("hote_msg_demande", lg) % (r.maison.titre_l(lg), jour_court(r.arrivee), jour_court(r.depart), r.nuits, r.voyageurs,
                                               r.part_proprietaire, liens["accepter"], liens["refuser"])


def message_hote_annee(r, lg="fr"):
    """Location a l'annee : ni nuits ni part a verser. Le loyer se regle directement au proprietaire, qui ne doit rien au site."""
    i = ["fr", "ar", "en"].index(lg if lg in ("fr", "ar", "en") else "fr")
    titre, entree, loyer = r.maison.titre_l(lg), jour_court(r.arrivee), loyer_mensuel(r)
    demande = phrase_entree(r.maison, lg, "proprietaire")
    demande = "\n" + demande if demande else ""
    if contact_client_visible(r):
        return ("Paiement reçu : location confirmée pour %s\nEntrée souhaitée le %s, %d personne(s).\nClient : %s\nTéléphone : %s\nCarte d'identité : %s\nLoyer : %d DT / mois, réglé directement à vous.\n\nAppelez le client pour la visite et le contrat, et vérifiez sa pièce d'identité à la signature.",
                "تم الدفع: تأكّد كراء %s\nتاريخ الدخول المطلوب %s، %d شخص.\nالحريف: %s\nالهاتف: %s\nبطاقة التعريف: %s\nالكراء: %d د.ت في الشهر، يُدفع لكم مباشرة.\n\nاتصلوا بالحريف للمعاينة والعقد، وتثبّتوا من بطاقة تعريفه عند الإمضاء.",
                "Payment received: rental confirmed for %s\nMove-in wanted on %s, %d person(s).\nTenant: %s\nPhone: %s\nID card: %s\nRent: %d TND / month, paid directly to you.\n\nCall the tenant for the visit and the contract, and check their ID when signing.")[i] % (
                    titre, entree, r.voyageurs, r.nom, r.telephone, r.piece_identite or "—", loyer) + demande
    if r.statut != "en_attente":
        return ("Demande acceptée pour %s\nLocation à l'année, entrée souhaitée le %s, %d personne(s). Loyer : %d DT / mois, réglé directement à vous.\n\nLe client règle d'abord les frais de service au site. Vous recevrez ensuite son nom et son téléphone pour la visite et le contrat.",
                "تم قبول الطلب لـ %s\nكراء سنوي، تاريخ الدخول المطلوب %s، %d شخص. الكراء: %d د.ت في الشهر، يُدفع لكم مباشرة.\n\nيدفع الحريف أولاً معلوم الخدمة للموقع، ثم يصلكم اسمه وهاتفه للمعاينة والعقد.",
                "Request accepted for %s\nYearly rental, move-in wanted on %s, %d person(s). Rent: %d TND / month, paid directly to you.\n\nThe tenant first pays the service fee to the site. You then receive their name and phone for the visit and the contract.")[i] % (
                    titre, entree, r.voyageurs, loyer) + demande
    liens = liens_decision(r)
    return ("Nouvelle demande pour %s\nLocation à l'année, entrée souhaitée le %s, %d personne(s).\nLoyer : %d DT / mois, réglé directement à vous. Vous ne payez rien au site.%s\n\nAccepter : %s\n\nRefuser (maison déjà louée) : %s\n\nSans réponse de votre part, le client attend. Merci de répondre dans la journée.",
            "طلب جديد لـ %s\nكراء سنوي، تاريخ الدخول المطلوب %s، %d شخص.\nالكراء: %d د.ت في الشهر، يُدفع لكم مباشرة. لا تدفعون شيئاً للموقع.%s\n\nقبول: %s\n\nرفض (البيت مكرى): %s\n\nبدون ردكم يبقى الحريف في الانتظار. الرجاء الرد خلال اليوم.",
            "New request for %s\nYearly rental, move-in wanted on %s, %d person(s).\nRent: %d TND / month, paid directly to you. You pay nothing to the site.%s\n\nAccept: %s\n\nDecline (already rented): %s\n\nWithout your answer the tenant keeps waiting. Please reply within the day.")[i] % (
                titre, entree, r.voyageurs, loyer, demande, liens["accepter"], liens["refuser"])


def demandes_concurrentes(r):
    """Les autres demandes en attente sur la meme maison qui chevauchent ces dates."""
    return [x for x in r.maison.reservations
            if x.id != r.id and x.statut == "en_attente" and x.arrivee < r.depart and x.depart > r.arrivee]


def confirmer_demande(r, par="le propriétaire", instantane=False):
    """Passe une demande en « confirmee » si, et seulement si, les dates sont encore libres a cet instant
    (autre reservation confirmee, blocage de l'hote, calendrier Airbnb/Booking relu). Les autres demandes
    en attente sur les memes dates sont refusees et leurs clients prevenus. Retourne (ok, jours_en_conflit)."""
    synchroniser_si_besoin(r.maison)
    conflit = sorted(r.maison.jours_bloques(r.arrivee, r.depart))
    if conflit:
        return False, conflit
    poser_statut(r, "confirmee")
    r.confirmee_le = r.modifie_le = datetime.utcnow()
    journaliser(r, "confirmation", "Confirmée par %s. Les dates sont bloquées ; le client reçoit les instructions de paiement." % par,
                acteur="automatique" if instantane else ("propriétaire" if "propriétaire" in par else None))
    p = Parametres.query.first()
    if instantane:
        r.paiement_avant = r.confirmee_le + timedelta(minutes=(p.delai_instantane_min if p else 10) or 10)
    else:
        r.paiement_avant = r.confirmee_le + timedelta(hours=(p.delai_paiement_h if p else 48) or 48)
    # En colocation, les autres demandes restent valables tant qu'il reste une chambre
    ecartees = [] if (r.maison.colocation and r.maison.places_restantes > 0) else demandes_concurrentes(r)
    for x in ecartees:
        poser_statut(x, "refusee", par="auto")
        x.note_interne = ((x.note_interne or "") + "\nRefusée automatiquement le %s : les dates ont été confirmées pour la demande %s (%s)."
                          % (jour_court(date.today()), r.numero, par)).strip()
        journaliser(x, "refus", "Refusée automatiquement : les mêmes dates viennent d'être confirmées pour la demande %s (%s). Le client est prévenu." % (r.numero, par), acteur="automatique")
    db.session.commit()
    for x in ecartees:
        prevenir_client(x, motif="dates_prises")
    return True, []


def appliquer_echeances():
    """Les delais, comme sur les grandes plateformes : une demande sans reponse de l'hote expire,
    une confirmation sans paiement declare libere les dates. Retourne (expirees, liberees)."""
    maintenant = datetime.utcnow()
    p = Parametres.query.first()
    if p and getattr(g, "parametres", None) is None:   # appelee en tout debut de requete : les messages en ont besoin
        g.parametres = p
    limite_reponse = maintenant - timedelta(hours=(p.delai_reponse_h if p else 24) or 24)
    expirees = [r for r in Reservation.query.filter_by(statut="en_attente").all() if (r.cree_le or maintenant) < limite_reponse]
    for r in expirees:
        poser_statut(r, "expiree", par="auto")
        journaliser(r, "expiration", "Expirée automatiquement : le propriétaire n'a pas répondu dans le délai de %d h. Le client est prévenu." % ((p.delai_reponse_h if p else 24) or 24), acteur="automatique")
        r.note_interne = ((r.note_interne or "") + "\nExpirée le %s : pas de réponse du propriétaire dans le délai." % jour_court(date.today())).strip()
    liberees = [r for r in Reservation.query.filter_by(statut="confirmee").all()
                if not r.paiement_declare_le and r.limite_paiement((p.delai_paiement_h if p else 48) or 48) < maintenant and r.arrivee >= date.today()]
    for r in liberees:
        poser_statut(r, "annulee", par="auto")
        journaliser(r, "annulation", "Annulée automatiquement : aucun paiement déclaré avant la limite du %s. Dates libérées, client et équipe prévenus." % r.limite_paiement().strftime("%d/%m/%Y %H:%M"), acteur="automatique")
        r.note_interne = ((r.note_interne or "") + "\nAnnulée le %s : paiement non reçu dans le délai, dates libérées." % jour_court(date.today())).strip()
    # Le proprietaire n'a pas repondu au bout de quelques minutes : l'equipe est invitee a l'appeler, une seule fois
    minutes = p.rappel_hote_min if p and p.rappel_hote_min is not None else 5
    if minutes > 0:
        en_retard = [r for r in Reservation.query.filter_by(statut="en_attente").all()
                     if not r.rappel_hote_le and r not in expirees and (r.cree_le or maintenant) <= maintenant - timedelta(minutes=minutes)]
        for r in en_retard:
            r.rappel_hote_le = maintenant
        if en_retard:
            db.session.commit()
        for r in en_retard:
            hote = proprietaire_de(r.maison)
            attente = int((maintenant - (r.cree_le or maintenant)).total_seconds() // 60)
            depuis = "%d min" % attente if attente < 90 else "%d h" % round(attente / 60.0)
            appel = "appelez le propriétaire%s : %s" % (" " + hote["nom"] if hote["nom"] else "", "+" + hote["chiffres"] if hote["chiffres"] else "son numéro n'est pas renseigné")
            journaliser(r, "rappel", "Pas de réponse du propriétaire après %s : l'équipe est invitée à l'appeler." % depuis, acteur="automatique")
            db.session.commit()
            alerter_equipe(r, "Le propriétaire n'a pas encore répondu (%s)" % depuis, manuel="📞 " + appel, ecrire=("proprietaire",), toujours=("proprietaire",))
    if expirees or liberees:
        db.session.commit()
        for r in expirees:
            prevenir_client(r, motif="expiree")
            alerter_equipe(r, "Demande expirée : le propriétaire n'a pas répondu dans le délai", manuel="prévenez le client.", ecrire=("client",), motif="expiree")
        for r in liberees:
            prevenir_client(r, motif="delai_paiement")
            alerter_equipe(r, "Paiement non reçu dans le délai : réservation annulée, dates libérées", manuel="prévenez le client et le propriétaire.",
                           ecrire=("client", "proprietaire"), motif="delai_paiement")
            envoyer_courriel(g.parametres.notification_email or g.parametres.email if hasattr(g, "parametres") else (p.email if p else ""),
                             "Dates libérées %s - %s" % (r.numero, r.maison.titre),
                             "Le client n'a pas déclaré de paiement dans le délai : la réservation %s (%s -> %s) est annulée et les dates sont de nouveau libres."
                             % (r.numero, jour_court(r.arrivee), jour_court(r.depart)))
    return expirees, liberees


_derniere_echeance = {"quand": None}


def echeances_si_besoin():
    """Appelee a chaque visite : au plus une passe par minute, pour ne pas dependre d'une tache planifiee."""
    maintenant = datetime.utcnow()
    if _derniere_echeance["quand"] and _derniere_echeance["quand"] > maintenant - timedelta(minutes=1):
        return
    _derniere_echeance["quand"] = maintenant
    try:
        appliquer_echeances()
    except Exception:
        db.session.rollback()


def passe_echeances_hors_requete():
    """Une passe des echeances lancee par une minuterie, sans visiteur : meme travail que la tache planifiee."""
    with app.app_context():
        try:
            p = Parametres.query.first()
            adresse = (p.url_site if p and p.url_site else "") or os.environ.get("SITE_URL") or "https://ikrilidar.com"
        except Exception:
            adresse = "https://ikrilidar.com"
    with app.test_request_context("/", base_url=adresse):
        try:
            appliquer_echeances()
        except Exception:
            db.session.rollback()
            app.logger.exception("Echeances (minuterie) : erreur inattendue")
        finally:
            db.session.remove()


def planifier_rappel_hote(r):
    """Apres une demande, une minuterie relance les echeances juste apres le delai du rappel, pour que l'alerte
    « appelez le proprietaire » parte a l'heure meme si personne ne visite le site entre-temps."""
    try:
        minutes = g.parametres.rappel_hote_min if g.parametres.rappel_hote_min is not None else 5
        if r.statut == "en_attente" and minutes > 0:
            minuterie = threading.Timer(minutes * 60 + 5, passe_echeances_hors_requete)
            minuterie.daemon = True
            minuterie.start()
    except Exception:
        app.logger.exception("Minuterie du rappel au proprietaire non lancee pour %s", r.numero)


def prevenir_hote(r):
    """Nouvelle demande : l'administrateur et, s'il a un compte, le proprietaire recoivent les liens Accepter / Refuser."""
    m = r.maison
    texte = message_hote(r)
    entete = "Réservation confirmée (instantanée) %s" if r.statut != "en_attente" else "Nouvelle demande %s"
    corps = ((entete + "\nMaison : %s\nDu %s au %s (%d nuits), %d voyageurs\n%s, %s, %s\nTotal %d DT, acompte %d DT\n\n%s\n\n%s")
             % (r.numero, m.titre, jour_court(r.arrivee), jour_court(r.depart), r.nuits, r.voyageurs, r.nom, r.telephone, r.email, r.total, r.acompte,
                r.message, texte))
    sujet = ("Réservation confirmée %s - %s" if r.statut != "en_attente" else "Demande %s - %s") % (r.numero, m.titre)
    envoyer_courriel(g.parametres.notification_email or g.parametres.email, sujet,
                     corps + "\n\nSuivre cette demande dans l'administration : %s/admin/reservations/%d" % (racine_site(), r.id))
    if m.utilisateur_id and m.utilisateur and m.utilisateur.email and m.utilisateur.email != (g.parametres.notification_email or g.parametres.email):
        envoyer_courriel(m.utilisateur.email, "%s - %s" % (traduire("hote_msg_confirmee_sujet" if r.statut != "en_attente" else "hote_msg_sujet", "fr"), m.titre), texte)
    try:
        prevenir_hote_whatsapp(r)
    except Exception:   # un message qui ne part pas ne doit jamais faire echouer une reservation
        db.session.rollback()
        app.logger.exception("WhatsApp automatique : erreur inattendue pour %s", r.numero)
    if r.statut == "en_attente":
        alerter_equipe(r, "Nouvelle demande de réservation", "en attente de la réponse du propriétaire",
                       "envoyez la demande au propriétaire : il répond avec les liens Accepter / Refuser du message.", ecrire=("proprietaire",))
    else:
        alerter_equipe(r, "Nouvelle réservation confirmée tout de suite (réservation instantanée)",
                       manuel="envoyez au client les instructions de paiement et prévenez le propriétaire.", ecrire=("client", "proprietaire"))


def bloquer_depuis_lien(r, formulaire):
    """Le proprietaire a loue ces dates ailleurs : depuis le lien recu, sans se connecter, il les bloque dans
    son calendrier. Les dates de la demande sont proposees ; il peut les corriger. Retourne le blocage, ou None."""
    debut = lire_date(formulaire.get("bloquer_debut")) or r.arrivee
    fin = lire_date(formulaire.get("bloquer_fin")) or r.depart
    aujourdhui = date.today()
    debut = max(debut, aujourdhui)   # une demande dont l'entree est deja passee : on bloque a partir d'aujourd'hui
    if fin <= debut or (fin - debut).days > (400 if r.maison.annuelle else 92) or debut > aujourdhui + timedelta(days=550):
        return None
    blocage = Indisponibilite(maison=r.maison, debut=debut, fin=fin, motif=("Loué ailleurs (indiqué par le propriétaire, demande %s)" % r.numero)[:120])
    db.session.add(blocage)
    journaliser(r, "blocage", "Le propriétaire a bloqué son calendrier du %s au %s depuis le lien reçu : dates louées ailleurs." % (
        jour_court(debut), jour_court(fin)), acteur="propriétaire")
    return blocage


@app.route("/hote/demande/<numero>/<jeton>/<decision>", methods=["GET", "POST"])
def hote_decision(numero, jeton, decision):
    r = Reservation.query.filter_by(numero=numero).first_or_404()
    if decision not in ("accepter", "refuser") or not hmac.compare_digest(jeton, jeton_decision(r)):
        abort(404)
    conflit = []
    if request.method == "POST" and request.form.get("action") == "bloquer" and r.statut in ("refusee", "expiree"):
        # Apres coup : la demande est deja refusee ou expiree, le proprietaire met son calendrier a jour
        blocage = bloquer_depuis_lien(r, request.form)
        db.session.commit()
        if blocage:
            alerter_equipe(r, "Le propriétaire a bloqué son calendrier du %s au %s : loué ailleurs" % (jour_court(blocage.debut), jour_court(blocage.fin)))
        return render_template("site/hote_decision.html", r=r, decision="refuser", fait=False, conflit=[], blocage=blocage, blocage_erreur=blocage is None,
                               tardive=any(e.type == "reponse_tardive" for e in r.evenements))
    if request.method == "POST" and request.form.get("action") == "tardive" and r.statut == "expiree":
        # Le delai est passe, mais sa reponse compte : elle est notee et l'equipe decide de la suite avec le client
        if decision == "accepter":
            journaliser(r, "reponse_tardive", "Le propriétaire a répondu après le délai : il accepte la demande. À rouvrir si le client est toujours intéressé.", acteur="propriétaire")
            db.session.commit()
            suite = "si le client est toujours intéressé, ouvrez la fiche et passez la demande en « Confirmée »"
            alerter_equipe(r, "Le propriétaire ACCEPTE, mais après le délai (demande expirée)", suite, suite + ".")
        else:
            journaliser(r, "reponse_tardive", "Le propriétaire a répondu après le délai : il refuse la demande.", acteur="propriétaire")
            db.session.commit()
            alerter_equipe(r, "Le propriétaire REFUSE, après le délai (demande expirée)", manuel="prévenez le client si ce n'est pas déjà fait.",
                           ecrire=("client",), motif="refusee")
        return render_template("site/hote_decision.html", r=r, decision=decision, fait=False, tardive=True, conflit=[], blocage=None, blocage_erreur=False)
    if r.statut == "en_attente":
        occupes = r.maison.jours_bloques(r.arrivee, r.depart)
        conflit = sorted(occupes)
    if request.method == "POST" and r.statut == "en_attente":
        blocage, blocage_erreur = None, False
        if decision == "accepter":
            ok, conflit = confirmer_demande(r, par="le propriétaire via le lien")
            if not ok:
                return render_template("site/hote_decision.html", r=r, decision=decision, fait=False, conflit=conflit, bloque=True)
        else:
            poser_statut(r, "refusee", par="hote")
            r.note_interne = ((r.note_interne or "") + "\nRefusée par le propriétaire via le lien, le %s." % jour_court(date.today())).strip()
            journaliser(r, "refus", "Refusée par le propriétaire depuis le lien reçu. Le client est prévenu.", acteur="propriétaire")
            if request.form.get("bloquer"):
                blocage = bloquer_depuis_lien(r, request.form)
                blocage_erreur = blocage is None
            db.session.commit()
        prevenir_client(r)
        if r.statut == "confirmee":
            alerter_equipe(r, "Le propriétaire a accepté", "le client a reçu les instructions de paiement", "envoyez au client les instructions de paiement.", ecrire=("client",))
        else:
            alerter_equipe(r, "Le propriétaire a refusé la demande", "le client est prévenu", "prévenez le client.", ecrire=("client",))
        envoyer_courriel(g.parametres.notification_email or g.parametres.email, "%s %s - %s" % (traduire("statut_" + r.statut, "fr"), r.numero, r.maison.titre),
                         "Le propriétaire a répondu depuis le lien : %s.\n%s -> %s, %s." % (traduire("statut_" + r.statut, "fr"), jour_court(r.arrivee), jour_court(r.depart), r.nom))
        return render_template("site/hote_decision.html", r=r, decision=decision, fait=True, conflit=[],
                               blocage=blocage, blocage_erreur=blocage_erreur)
    return render_template("site/hote_decision.html", r=r, decision=decision, fait=False, conflit=conflit, bloque=False)


@app.route("/favoris")
def favoris():
    slugs = [s for s in (request.args.get("m") or "").split(",") if s]
    maisons_fav = Maison.query.filter(Maison.slug.in_(slugs), Maison.actif.is_(True)).all() if slugs else []
    maisons_fav.sort(key=lambda m: slugs.index(m.slug))
    return render_template("site/favoris.html", maisons=maisons_fav, charge=bool(request.args.get("m") is not None))


@app.route("/comparer")
def comparer():
    slugs = [s for s in (request.args.get("m") or "").split(",") if s][:3]
    maisons_cmp = Maison.query.filter(Maison.slug.in_(slugs), Maison.actif.is_(True)).all() if slugs else []
    maisons_cmp.sort(key=lambda m: slugs.index(m.slug))
    tous_equipements = sorted({e for m in maisons_cmp for e in m.liste_equipements})
    return render_template("site/comparer.html", maisons=maisons_cmp, tous_equipements=tous_equipements,
                           charge=bool(request.args.get("m") is not None))


@app.route("/passeport")
def passeport():
    d = destination_defaut()
    return redirect(url_for("passeport_destination", cle=d.cle, **request.args)) if d else abort(404)


@app.route("/<cle>/passeport")
def passeport_destination(cle):
    d = destination_ou_404(cle)
    experiences = Experience.query.filter_by(actif=True, destination_id=d.id).order_by(Experience.ordre).all()
    categorie = request.args.get("categorie", "")
    if categorie:
        experiences = [e for e in experiences if e.categorie == categorie]
    quartiers = {q.cle: q for q in d.quartiers}
    return render_template("site/passeport.html", d=d, experiences=experiences, categorie=categorie, quartiers=quartiers)


@app.route("/proprietaires", methods=["GET", "POST"])
def proprietaires():
    """La page des proprietaires : comment ca marche, puis la creation du compte, sur la meme page.
    L'ancien formulaire « proposez votre maison » (sans compte) n'existe plus : on y cree son compte."""
    if request.method == "POST":
        return redirect(url_for("proprietaires") + "#inscription")
    return render_template("site/proprietaires.html")



# ---------------------------------------------------------------------------
# Espace hote : le proprietaire cree lui-meme son annonce, etape par etape
# ---------------------------------------------------------------------------

def hote_requis(f):
    @wraps(f)
    def enveloppe(*args, **kwargs):
        if not g.utilisateur:
            return redirect(url_for("hote_connexion", suivant=request.path))
        return f(*args, **kwargs)
    return enveloppe


def annonce_de_l_hote(maison_id):
    m = db.session.get(Maison, maison_id) or abort(404)
    if g.utilisateur.role != "admin" and m.utilisateur_id != g.utilisateur.id:
        abort(403)
    return m


def distance_km(lat1, lng1, lat2, lng2):
    import math
    dp, dl = math.radians(lat2 - lat1), math.radians(lng2 - lng1)
    a_ = math.sin(dp / 2) ** 2 + math.cos(math.radians(lat1)) * math.cos(math.radians(lat2)) * math.sin(dl / 2) ** 2
    return 2 * 6371.0 * math.asin(math.sqrt(a_))


OVERPASS_URLS = ("https://overpass-api.de/api/interpreter", "https://overpass.kumi.systems/api/interpreter")
MARCHE_M_PAR_MIN = 80  # 4,8 km/h
DETOUR_RUES = 1.3  # a vol d'oiseau x 1,3 : les rues ne vont pas tout droit
VOITURE_KM_H = 30  # en ville et sur les petites routes, arrets compris
RAYONS_RECHERCHE_M = (5000, 15000, 40000)  # on cherche la mer de plus en plus loin jusqu'a la trouver


def minutes_voiture(km):
    return max(1, int(round(km * DETOUR_RUES / VOITURE_KM_H * 60)))


def km_texte(km, langue="fr"):
    """1,7 km en francais, 1.7 en anglais ; au-dela de 10 km, un entier."""
    if km >= 10:
        return "%d" % round(km)
    t = "%.1f" % km
    return t.replace(".", ",") if langue == "fr" else t


BUDGET_CARTES_S = 30  # une page ne fait pas attendre plus longtemps pour les distances : sinon, elles se calculent plus tard
_cartes = threading.local()


def delai_cartes(maximum=25):
    """Le temps qu'un appel aux serveurs de cartes peut encore prendre, dans la limite fixee pour la page en cours."""
    limite = getattr(_cartes, "limite", None)
    if limite is None:
        return maximum
    reste = limite - time.monotonic()
    if reste < 1:
        raise TimeoutError("cartes : temps limite atteint")
    return min(maximum, reste)


def cartes_a_bout():
    limite = getattr(_cartes, "limite", None)
    return limite is not None and limite - time.monotonic() < 1


def rivages_osm(lat, lng, rayon_m=5000):
    """Les points de plage, de cote et de port autour d'une position, d'apres OpenStreetMap.
    Retourne {"plage": [(lat, lng), ...], "port": [...]} ; leve une exception si aucun serveur ne repond."""
    requete = ("[out:json][timeout:25];("
               "way(around:%(r)d,%(lat).6f,%(lng).6f)[natural=beach];node(around:%(r)d,%(lat).6f,%(lng).6f)[natural=beach];"
               "way(around:%(r)d,%(lat).6f,%(lng).6f)[natural=coastline];"
               "nwr(around:%(p)d,%(lat).6f,%(lng).6f)[harbour=yes];nwr(around:%(p)d,%(lat).6f,%(lng).6f)[leisure=marina];"
               "nwr(around:%(p)d,%(lat).6f,%(lng).6f)[landuse=harbour];nwr(around:%(p)d,%(lat).6f,%(lng).6f)[\"seamark:type\"=harbour];"
               ");out geom;") % {"r": rayon_m, "p": rayon_m * 2, "lat": lat, "lng": lng}
    derniere = None
    donnees_ = None
    for tentative in range(3):  # le serveur public refuse parfois (429, 504) quand on le sollicite trop vite
        for url in OVERPASS_URLS:
            try:
                req = Request(url, data=("data=" + quote(requete)).encode(),
                              headers={"User-Agent": "IkrilidarBot/1.0 (https://ikrilidar.com; distances a pied)"})
                donnees_ = json.loads(urlopen(req, timeout=delai_cartes()).read())
                break
            except Exception as e:  # on essaie le serveur suivant
                derniere = e
        if donnees_ is not None or cartes_a_bout():
            break
        time.sleep(3 + 3 * tentative)
    if donnees_ is None:
        raise derniere or RuntimeError("overpass")
    points = {"plage": [], "port": []}
    for el in donnees_.get("elements", []):
        tags = el.get("tags", {})
        cat = "plage" if tags.get("natural") in ("beach", "coastline") else "port"
        if "geometry" in el:
            points[cat] += [(p["lat"], p["lon"]) for p in el["geometry"]]
        elif "lat" in el:
            points[cat].append((el["lat"], el["lon"]))
        elif "bounds" in el:
            b_ = el["bounds"]
            points[cat].append(((b_["minlat"] + b_["maxlat"]) / 2, (b_["minlon"] + b_["maxlon"]) / 2))
    return points


def minutes_a_pied(km):
    return max(1, int(round(km * 1000 * DETOUR_RUES / MARCHE_M_PAR_MIN)))


UA_ROUTAGE = {"User-Agent": "IkrilidarBot/1.0 (https://ikrilidar.com; itineraires)", "Content-Type": "application/json"}
OSRM_URL = "https://routing.openstreetmap.de/routed-%s/table/v1/driving/%s?sources=0&annotations=distance,duration"
VALHALLA_URL = "https://valhalla1.openstreetmap.de/sources_to_targets"


def itineraires(origine, cibles, mode):
    """Les itineraires reels, sur les routes et chemins d'OpenStreetMap, d'une origine vers plusieurs cibles.
    mode : "pied" ou "voiture". Retourne une liste de (km, minutes) ou None par cible ; leve si aucun serveur ne repond."""
    if not cibles:
        return []
    derniere = None
    try:  # OSRM d'abord (rapide), un seul appel pour toutes les cibles
        coords = ";".join("%.6f,%.6f" % (p[1], p[0]) for p in [origine] + list(cibles))
        url = OSRM_URL % ("foot" if mode == "pied" else "car", coords)
        d = json.loads(urlopen(Request(url, headers=UA_ROUTAGE), timeout=delai_cartes()).read())
        if d.get("code") == "Ok":
            res = []
            for m_, s_ in zip(d["distances"][0][1:], d["durations"][0][1:]):
                res.append(None if m_ is None or s_ is None else (round(m_ / 1000, 2), max(1, int(round(s_ / 60)))))
            return res
        derniere = RuntimeError(d.get("code"))
    except Exception as e:
        derniere = e
    try:  # Valhalla ensuite
        corps = json.dumps({"sources": [{"lat": origine[0], "lon": origine[1]}],
                            "targets": [{"lat": p[0], "lon": p[1]} for p in cibles],
                            "costing": "pedestrian" if mode == "pied" else "auto", "units": "kilometers"}).encode()
        d = json.loads(urlopen(Request(VALHALLA_URL, data=corps, headers=UA_ROUTAGE), timeout=delai_cartes()).read())
        res = []
        for t in d["sources_to_targets"][0]:
            res.append(None if t.get("time") is None else (round(t["distance"], 2), max(1, int(round(t["time"] / 60)))))
        return res
    except Exception as e:
        raise derniere or e


FILTRES_OSM = {  # categorie -> filtres Overpass (un element doit porter un nom)
    "restaurant": ['[amenity=restaurant]', '[amenity=fast_food]', '[amenity=food_court]'],
    "cafe": ['[amenity=cafe]', '[amenity=ice_cream]', '[shop=coffee]', '[shop=pastry]'],
    "loisir": ['[natural=beach]', '[leisure~"^(beach_resort|park|water_park|sports_centre|marina|golf_course|amusement_arcade)$"]',
               '[tourism~"^(aquarium|zoo|theme_park)$"]', '[amenity~"^(cinema|theatre)$"]', '[shop=scuba_diving]'],
    "shopping": ['[shop~"^(mall|supermarket|department_store|clothes|shoes|jewelry|gift|crafts|boutique|pottery|carpet|bakery|perfumery)$"]',
                 '[amenity=marketplace]'],
    "visite": ['[tourism~"^(attraction|museum|viewpoint|gallery)$"]', '[historic]', '[man_made=lighthouse]'],
}
TAGS_RICHESSE = ("website", "contact:website", "phone", "contact:phone", "opening_hours", "cuisine", "wikidata",
                 "wikipedia", "image", "stars", "name:ar", "name:en", "addr:street", "contact:facebook", "contact:instagram")


def lieux_osm(d, rayon_m=None):
    """Les lieux nommes d'OpenStreetMap autour d'une destination, classes par categorie.
    Retourne {categorie: [dict(osm_id, nom, nom_ar, nom_en, detail, lat, lng, telephone, site_web, score)]}."""
    import time
    rayon = rayon_m or min(max((d.rayon_km or 10), 4), 10) * 1000
    morceaux = []
    for cat, filtres in FILTRES_OSM.items():
        for f in filtres:
            morceaux.append('nwr(around:%d,%.6f,%.6f)%s[name];' % (rayon, d.lat, d.lng, f))
    requete = "[out:json][timeout:60];(" + "".join(morceaux) + ");out center tags 1500;"
    derniere, donnees_ = None, None
    for tentative in range(3):
        for url in OVERPASS_URLS:
            try:
                req = Request(url, data=("data=" + quote(requete)).encode(),
                              headers={"User-Agent": "IkrilidarBot/1.0 (https://ikrilidar.com; bonnes adresses)"})
                donnees_ = json.loads(urlopen(req, timeout=70).read())
                break
            except Exception as e:
                derniere = e
        if donnees_ is not None:
            break
        time.sleep(3 + 3 * tentative)
    if donnees_ is None:
        raise derniere or RuntimeError("overpass")
    resultat = {c: [] for c in CATEGORIES_ADRESSES}
    vus = set()
    for el in donnees_.get("elements", []):
        tags = el.get("tags", {})
        nom = (tags.get("name:fr") or tags.get("name") or "").strip()
        if not nom:
            continue
        lat, lng = el.get("lat"), el.get("lon")
        if lat is None and el.get("center"):
            lat, lng = el["center"]["lat"], el["center"]["lon"]
        if lat is None:
            continue
        cat = categorie_osm(tags)
        if not cat:
            continue
        cle = (cat, nom.lower())
        if cle in vus:
            continue
        vus.add(cle)
        detail = tags.get("cuisine") or tags.get("shop") or tags.get("historic") or tags.get("tourism") or tags.get("leisure") or tags.get("natural") or tags.get("amenity") or ""
        if detail in ("yes", "attraction"):
            detail = ""
        score = sum(1 for t_ in TAGS_RICHESSE if tags.get(t_))
        resultat[cat].append(dict(osm_id="%s/%s" % (el.get("type"), el.get("id")), nom=nom[:160],
                                  nom_ar=(tags.get("name:ar") or "")[:160], nom_en=(tags.get("name:en") or "")[:160],
                                  detail=detail[:160], lat=lat, lng=lng,
                                  telephone=(tags.get("phone") or tags.get("contact:phone") or "")[:40],
                                  site_web=(tags.get("website") or tags.get("contact:website") or tags.get("contact:facebook") or "")[:200],
                                  score=score, km=distance_km(d.lat, d.lng, lat, lng)))
    for cat in resultat:  # les fiches les plus riches d'abord, puis les plus proches du centre
        resultat[cat].sort(key=lambda x: (-x["score"], x["km"]))
    return resultat


def categorie_osm(tags):
    a, s_, t_, l_ = tags.get("amenity", ""), tags.get("shop", ""), tags.get("tourism", ""), tags.get("leisure", "")
    if a in ("restaurant", "fast_food", "food_court"):
        return "restaurant"
    if a in ("cafe", "ice_cream") or s_ in ("coffee", "pastry"):
        return "cafe"
    if tags.get("natural") == "beach" or l_ in ("beach_resort", "park", "water_park", "sports_centre", "marina", "golf_course", "amusement_arcade") \
            or t_ in ("aquarium", "zoo", "theme_park") or a in ("cinema", "theatre") or s_ == "scuba_diving":
        return "loisir"
    if s_ or a == "marketplace":
        return "shopping"
    if t_ in ("attraction", "museum", "viewpoint", "gallery") or tags.get("historic") or tags.get("man_made") == "lighthouse":
        return "visite"
    return ""


def importer_adresses(d, maximum=12):
    """Importe (ou rafraichit) les bonnes adresses d'une destination depuis OpenStreetMap.
    Les adresses deja presentes gardent les choix de l'equipe (masquee, nom corrige) ; retourne le nombre ajoute."""
    lieux = lieux_osm(d)
    existantes = {a.osm_id: a for a in d.adresses if a.osm_id}
    ajoutees = 0
    for cat, liste in lieux.items():
        for rang, x in enumerate(liste[:maximum]):
            a = existantes.get(x["osm_id"])
            if a is None:
                a = Adresse(destination_id=d.id, osm_id=x["osm_id"], categorie=cat, nom=x["nom"], nom_ar=x["nom_ar"], nom_en=x["nom_en"],
                            detail=x["detail"], source="osm")
                db.session.add(a)
                ajoutees += 1
            a.lat, a.lng, a.telephone, a.site_web, a.score, a.ordre = x["lat"], x["lng"], x["telephone"], x["site_web"], x["score"], rang
            if not a.nom_ar:
                a.nom_ar = x["nom_ar"]
            if not a.nom_en:
                a.nom_en = x["nom_en"]
            a.maj_le = datetime.utcnow()
    db.session.commit()
    return ajoutees


def adresses_par_categorie(d, maximum=8):
    """Les bonnes adresses visibles d'une destination, par categorie, avec la distance au centre."""
    resultat = []
    for cat in CATEGORIES_ADRESSES:
        liste = [a for a in d.adresses if a.actif and a.categorie == cat]
        liste.sort(key=lambda a: (a.source != "equipe", a.ordre, -(a.score or 0)))
        if liste:
            resultat.append((cat, [(a, distance_km(d.lat, d.lng, a.lat, a.lng) if a.lat is not None else None) for a in liste[:maximum]]))
    return resultat


def adresses_autour(m, rayon_km=3.0):
    """Les bonnes adresses les plus proches d'une maison : deux restaurants, deux cafes, puis une par autre categorie."""
    if m.destination is None or m.lat is None:
        return []
    quotas = {"restaurant": 2, "cafe": 2, "loisir": 1, "shopping": 1, "visite": 1}
    resultat = []
    for cat in CATEGORIES_ADRESSES:
        proches = sorted(((distance_km(m.lat, m.lng, a.lat, a.lng), a) for a in m.destination.adresses if a.actif and a.categorie == cat and a.lat is not None),
                         key=lambda x: x[0])
        for km, a in proches[:quotas[cat]]:
            if km <= rayon_km:
                resultat.append((cat, a, km, minutes_a_pied(km)))
    return resultat


def candidats_proches(points, lat, lng, n=8, ecart_km=0.3):
    """Les n points les plus proches a vol d'oiseau, en evitant ceux qui se touchent : ce sont les cibles du routage."""
    choisis = []
    for p in sorted(points, key=lambda p: distance_km(lat, lng, p[0], p[1])):
        if all(distance_km(p[0], p[1], q[0], q[1]) >= ecart_km for q in choisis):
            choisis.append(p)
        if len(choisis) >= n:
            break
    return choisis


def distances_depuis_position(lat, lng, zone):
    """Les minutes a pied vers la plage, le port et le centre, deduites de la position : l'hote ne les saisit pas.
    None quand il n'y a rien a moins d'une heure de marche, ou que les rivages n'ont pas pu etre consultes.
    Le tout en BUDGET_CARTES_S secondes au plus : au-dela, on rend ce qu'on a (ou rien) et la page continue."""
    _cartes.limite = time.monotonic() + BUDGET_CARTES_S
    try:
        return _distances_depuis_position(lat, lng, zone)
    finally:
        _cartes.limite = None


def _distances_depuis_position(lat, lng, zone):
    resultat = {"ok": False, "mode": ""}
    for cat in ("plage", "port", "centre"):
        resultat.update({cat: None, "km_" + cat: None, "kmv_" + cat: None, "voit_" + cat: None})
    cibles = {}
    if zone is not None and zone.lat is not None and zone.lng is not None:
        cibles["centre"] = [(zone.lat, zone.lng)]
    points = {"plage": [], "port": []}
    for rayon in RAYONS_RECHERCHE_M:  # la mer la plus proche, meme a 40 km : on elargit tant qu'on ne la trouve pas
        try:
            trouve = rivages_osm(lat, lng, rayon)
        except Exception:
            return resultat
        resultat["ok"] = True
        for cat in points:
            points[cat] = points[cat] or trouve.get(cat, [])
        if points["plage"]:
            break
    for cat in points:
        if points[cat]:
            cibles[cat] = candidats_proches(points[cat], lat, lng, n=8 if cat == "plage" else 4)
    # 1. les vrais itineraires, comme un GPS : a pied puis en voiture, vers chaque cible candidate
    ordre = [(cat, p) for cat in ("plage", "port", "centre") for p in cibles.get(cat, [])]
    try:
        pied = itineraires((lat, lng), [p for _, p in ordre], "pied")
        voiture = itineraires((lat, lng), [p for _, p in ordre], "voiture")
        # un itineraire bien plus court que la ligne droite n'en est pas un : le routeur a accroche le repere
        # a une route lointaine (maison posee dans l'eau ou en rase campagne). On ecarte ces reponses.
        for i, (_, p) in enumerate(ordre):
            air = distance_km(lat, lng, p[0], p[1])
            if pied[i] is not None and pied[i][0] < air - 0.25:
                pied[i] = None
            if voiture[i] is not None and voiture[i][0] < air - 0.25:
                voiture[i] = None
        resultat["mode"] = "itineraire"
        for cat in cibles:
            idx = [i for i, (c, _) in enumerate(ordre) if c == cat]
            # la cible retenue : la plus proche par la route a pied (sinon en voiture)
            avec_pied = [i for i in idx if pied[i] is not None]
            avec_voit = [i for i in idx if voiture[i] is not None]
            meilleur = min(avec_pied, key=lambda i: pied[i][0]) if avec_pied else (min(avec_voit, key=lambda i: voiture[i][1]) if avec_voit else None)
            if meilleur is None:  # aucun itineraire fiable vers cette cible : estimation a vol d'oiseau pour elle seule
                km = round(min(distance_km(lat, lng, p[0], p[1]) for p in cibles[cat]), 3)
                minutes = minutes_a_pied(km)
                resultat["km_" + cat], resultat[cat] = km, (minutes if minutes <= 60 else None)
                if km >= 0.4:
                    resultat["kmv_" + cat], resultat["voit_" + cat] = round(km * DETOUR_RUES, 2), minutes_voiture(km)
                continue
            if pied[meilleur] is not None:
                resultat["km_" + cat], resultat[cat] = pied[meilleur][0], (pied[meilleur][1] if pied[meilleur][1] <= 60 else None)
            if voiture[meilleur] is not None:
                resultat["kmv_" + cat], resultat["voit_" + cat] = voiture[meilleur]
            elif avec_voit:
                resultat["kmv_" + cat], resultat["voit_" + cat] = voiture[min(avec_voit, key=lambda i: voiture[i][1])]
        return resultat
    except Exception:
        pass
    # 2. a defaut de routage : estimation a vol d'oiseau, majoree pour les rues
    resultat["mode"] = "estime"
    for cat in cibles:
        km = round(min(distance_km(lat, lng, p[0], p[1]) for p in cibles[cat]), 3)
        minutes = minutes_a_pied(km)
        resultat["km_" + cat], resultat[cat] = km, (minutes if minutes <= 60 else None)
        if km >= 0.4:
            resultat["kmv_" + cat], resultat["voit_" + cat] = round(km * DETOUR_RUES, 2), minutes_voiture(km)
    return resultat


def appliquer_distances(m, zone):
    """Recalcule les minutes d'une maison depuis sa position ; retourne True si les rivages ont repondu."""
    if m.lat is None or m.lng is None:
        return False
    # Les serveurs de cartes peuvent mettre de longues secondes a repondre. On enregistre d'abord ce qui est en
    # attente : sinon la base resterait verrouillee tout ce temps et tout autre enregistrement echouerait.
    db.session.commit()
    r = distances_depuis_position(m.lat, m.lng, zone)
    if not r["ok"]:
        return False
    for cat in ("plage", "port", "centre"):
        setattr(m, "min_" + cat, r[cat])
        for prefixe in ("km_", "kmv_", "voit_"):
            setattr(m, prefixe + cat, r[prefixe + cat])
    m.distances_calculees, m.distances_mode = True, r["mode"]
    return True


def quartier_le_plus_proche(zone, lat, lng, max_km=4.0):
    """Le quartier de la destination le plus proche du point, s'il est a moins de max_km ; sinon None."""
    import math
    meilleur, distance_min = None, max_km
    for q in zone.quartiers:
        if q.lat is None or q.lng is None:
            continue
        dp, dl = math.radians(lat - q.lat), math.radians(lng - q.lng)
        a_ = math.sin(dp / 2) ** 2 + math.cos(math.radians(q.lat)) * math.cos(math.radians(lat)) * math.sin(dl / 2) ** 2
        d = 2 * 6371.0 * math.asin(math.sqrt(a_))
        if d < distance_min:
            meilleur, distance_min = q.id, d
    return meilleur


INDEPENDANCES = ("entree_independante", "steg_independant", "sonede_independant")


def lire_mois(valeur, maximum=12):
    """Nombre de mois d'avance ou de caution : vide = pas indique."""
    if not str(valeur or "").strip():
        return None
    return max(0, min(maximum, entier(valeur, 0)))


def phrase_entree(m, lg="fr", pour="client"):
    """Ce que le proprietaire demande a l'entree, dit en une phrase pour les messages. Vide s'il n'a rien indique."""
    e = m.entree_annee
    if not e:
        return ""
    i = ["fr", "ar", "en"].index(lg if lg in ("fr", "ar", "en") else "fr")
    avance = ("%d mois d'avance (%d DT)", "تسبقة %d شهر (%d د.ت)", "%d month(s) in advance (%d TND)")[i] % (e["mois_avance"], e["avance"])
    caution = (" et %d mois de caution (%d DT)", " وضمان %d شهر (%d د.ت)", " and a %d-month deposit (%d TND)")[i] % (e["mois_caution"], e["caution"]) if e["mois_caution"] else ""
    if pour == "proprietaire":
        return ("À l'entrée, vous demandez %s%s : le locataire vous les remet directement, à la signature.",
                "عند الدخول تطلبون %s%s: يسلّمها لكم الحريف مباشرة عند الإمضاء.",
                "At move-in you ask for %s%s: the tenant hands them to you directly when signing.")[i] % (avance, caution)
    return ("À l'entrée, le propriétaire demande %s%s, à lui remettre à la signature du contrat. Total à prévoir, frais de service compris : %d DT.",
            "عند الدخول يطلب المالك %s%s، تُسلَّم له عند إمضاء العقد. المجموع مع معلوم الخدمة: %d د.ت.",
            "At move-in the owner asks for %s%s, handed to them when signing the contract. Total to plan, service fee included: %d TND.")[i] % (avance, caution, e["total"])


def lire_oui_non(valeur):
    """« 1 » : oui, « 0 » : non, autre chose : pas indique."""
    return True if valeur == "1" else (False if valeur == "0" else None)


def manques_annonce(m):
    """Ce qui empeche encore d'envoyer l'annonce a la validation : liste de cles de traduction."""
    manques = []
    if not m.titre or m.titre == "Sans titre" or len(m.titre) < 4:
        manques.append("hote_manque_titre")
    if abs(m.lat - 36.848) < 1e-6 and abs(m.lng - 11.094) < 1e-6:
        manques.append("hote_manque_lieu")
    if len(m.photos) < 1:
        manques.append("hote_manque_photos")
    if len((m.description or "").strip()) < 40:
        manques.append("hote_manque_description")
    if (m.prix_base or 0) <= 0:
        manques.append("hote_manque_prix")
    if m.type_logement in TYPES_ETAGE_OBLIGATOIRE and m.etage is None:
        manques.append("hote_manque_etage")
    if m.mode_location == "annee" and any(getattr(m, champ) is None for champ in INDEPENDANCES):
        manques.append("hote_manque_independance")
    return manques


def etape_suivante_incomplete(m):
    """La premiere etape ou il manque quelque chose, pour le bouton « Continuer »."""
    manques = set(manques_annonce(m))
    ordre = [("type", {"hote_manque_titre", "hote_manque_lieu", "hote_manque_independance"}),
             ("equipements", {"hote_manque_etage"}),
             ("photos", {"hote_manque_photos"}), ("texte", {"hote_manque_description"}), ("prix", {"hote_manque_prix"})]
    for etape, cles in ordre:
        if manques & cles:
            return etape
    return "verif"


@app.route("/hote")
@hote_requis
def hote_espace():
    q = Maison.query if g.utilisateur.role == "admin" else Maison.query.filter_by(utilisateur_id=g.utilisateur.id)
    annonces = q.order_by(Maison.cree_le.desc()).all()
    ids = [m.id for m in annonces]
    demandes = (Reservation.query.filter(Reservation.maison_id.in_(ids), Reservation.statut == "en_attente").count()
                if ids else 0)
    arrivees = (Reservation.query.filter(Reservation.maison_id.in_(ids), Reservation.statut.in_(STATUTS_BLOQUANTS),
                                         Reservation.arrivee >= date.today()).order_by(Reservation.arrivee).limit(5).all()
                if ids else [])
    sejours = (Reservation.query.filter(Reservation.maison_id.in_(ids), Reservation.statut.in_(("acompte", "terminee")))
               .order_by(Reservation.arrivee.desc()).limit(12).all() if ids else [])
    argent = {"a_recevoir": sum(r.du_proprietaire for r in sejours if r.versement_etat == "a_verser"),
              "recu": sum(r.versement_montant or 0 for r in sejours if r.versement_le),
              "a_venir": sum(r.du_proprietaire for r in sejours if r.versement_etat == "a_venir")}
    return render_template("site/hote_espace.html", annonces=annonces, demandes=demandes, arrivees=arrivees, sejours=sejours, argent=argent,
                           manques_annonce=manques_annonce, etape_suivante_incomplete=etape_suivante_incomplete)


@app.route("/hote/inscription", methods=["GET", "POST"])
def hote_inscription():
    if g.utilisateur:
        return redirect(url_for("hote_espace"))
    if request.method == "GET":  # le formulaire est sur la page des proprietaires : une seule page, pas deux
        return redirect(url_for("proprietaires") + "#inscription")
    erreur = None
    form = request.form
    if request.method == "POST":
        nom = (form.get("nom") or "").strip()
        email = (form.get("email") or "").strip().lower()
        telephone = (form.get("telephone") or "").strip()
        mdp = form.get("mot_de_passe") or ""
        if not (nom and telephone and mdp):
            erreur = traduire("champ_requis", g.langue)
        elif not telephone_valide(telephone):
            erreur = traduire("hote_tel_invalide", g.langue)
        elif email and "@" not in email:
            erreur = traduire("hote_email_invalide", g.langue)
        elif len(mdp) < 8:
            erreur = traduire("hote_mdp_court", g.langue)
        elif email and Utilisateur.query.filter(func.lower(Utilisateur.email) == email).first():
            erreur = traduire("hote_email_pris", g.langue)
        elif Utilisateur.query.filter(Utilisateur.telephone == normaliser_telephone(telephone)).first():
            erreur = traduire("hote_tel_pris", g.langue)
        else:
            u = Utilisateur(email=email or None, nom=nom, telephone=normaliser_telephone(telephone), role="proprietaire",
                            mot_de_passe=generate_password_hash(mdp))
            db.session.add(u)
            db.session.commit()
            ouvrir_session_de(u)
            alerter_equipe_telegram("Nouveau propriétaire inscrit", [nom, telephone, email], racine_site() + url_for("admin_utilisateurs"), "Voir les comptes")
            envoyer_courriel(g.parametres.notification_email or g.parametres.email, "Nouveau propriétaire inscrit : " + nom,
                             "%s\n%s\n%s" % (nom, telephone, email))
            return redirect(url_for("hote_nouvelle_annonce"))
    return render_template("site/proprietaires.html", erreur=erreur, form=form)


@app.route("/hote/connexion", methods=["GET", "POST"])
def hote_connexion():
    if g.utilisateur:
        return redirect(url_for("hote_espace"))
    erreur = None
    if request.method == "POST":
        u = ouvrir_session(request.form)
        if u:
            suivant = request.args.get("suivant") or ""
            return redirect(suivant if suivant.startswith("/hote") and u.role != "admin" else accueil_de(u))
        erreur = traduire("hote_identifiants", g.langue)
    return render_template("site/hote_connexion.html", erreur=erreur)


@app.route("/hote/deconnexion", methods=["POST"])
def hote_deconnexion():
    session.pop("utilisateur_id", None)
    return redirect(url_for("accueil"))


# ---------------------------------------------------------------------------
# Connexion d'un clic (Facebook, Google) et mot de passe oublie
# ---------------------------------------------------------------------------

FOURNISSEURS_CONNEXION = {
    "facebook": {"nom": "Facebook", "colonne": "facebook_id", "id": "facebook_app_id", "secret": "facebook_app_secret",
                 "autoriser": "https://www.facebook.com/dialog/oauth",
                 "jeton": "https://graph.facebook.com/oauth/access_token",
                 "profil": "https://graph.facebook.com/me?fields=id,name,email", "portee": "public_profile,email"},
    "google": {"nom": "Google", "colonne": "google_id", "id": "google_client_id", "secret": "google_client_secret",
               "autoriser": "https://accounts.google.com/o/oauth2/v2/auth",
               "jeton": "https://oauth2.googleapis.com/token",
               "profil": "https://openidconnect.googleapis.com/v1/userinfo", "portee": "openid email profile"},
}
# Google refuse de s'ouvrir dans le navigateur integre de Facebook, Instagram ou TikTok (erreur « disallowed_useragent »)
NAVIGATEURS_INTEGRES = re.compile(r"FBAN|FBAV|FB_IAB|Instagram|musical_ly|TikTok|; wv\)", re.I)
REINIT_VALIDITE_H = 48


def connexions_reglees(p=None):
    """Les connexions d'un clic dont l'identifiant et le secret sont renseignes dans Parametres."""
    p = p or getattr(g, "parametres", None) or Parametres.query.first()
    return [c for c, f in FOURNISSEURS_CONNEXION.items() if p and getattr(p, f["id"], "") and getattr(p, f["secret"], "")]


def facebook_ouvert_a_tous(p=None):
    """Faux tant que l'application Facebook attend sa publication chez Meta : le bouton reste reserve a l'equipe."""
    p = p or getattr(g, "parametres", None) or Parametres.query.first()
    return bool(p) and p.facebook_public is not False


def connexions_actives():
    """Les boutons « Continuer avec ... » a montrer a ce visiteur."""
    actives = connexions_reglees()
    if "facebook" in actives and not facebook_ouvert_a_tous() and not getattr(g, "equipe", None):
        actives.remove("facebook")
    if "google" in actives and NAVIGATEURS_INTEGRES.search(request.headers.get("User-Agent", "")):
        actives.remove("google")
    return actives


def appel_connexion(url, donnees=None, jeton=None):
    """Un appel HTTP vers Facebook ou Google, reponse JSON (isole pour les tests)."""
    corps = urlencode(donnees).encode("utf-8") if donnees is not None else None
    entetes = {"Accept": "application/json"}
    if jeton:
        entetes["Authorization"] = "Bearer " + jeton
    with urlopen(Request(url, data=corps, headers=entetes), timeout=15) as rep:
        return json.loads(rep.read().decode("utf-8") or "{}")


def adresse_retour_connexion(fournisseur):
    """L'adresse ou Facebook ou Google renvoie le visiteur : elle doit etre declaree a l'identique chez eux."""
    return racine_site() + url_for("hote_auth_retour", fournisseur=fournisseur)


def ouvrir_session_de(u):
    """L'administrateur ouvre la session de l'administration ; tout autre compte, celle du site."""
    session["admin_id" if u.role == "admin" else "utilisateur_id"] = u.id
    session.permanent = True


@app.route("/hote/auth/<fournisseur>")
def hote_auth(fournisseur):
    """Depart : on envoie le visiteur chez Facebook ou Google, qui le renverra sur /retour."""
    if fournisseur not in connexions_reglees():
        abort(404)
    if g.utilisateur:
        return redirect(accueil_de(g.utilisateur))
    # La session doit vivre sur l'adresse officielle (sans www) : c'est la que le visiteur reviendra.
    officielle = urlparse(racine_site()).netloc.lower()
    if officielle and officielle != (request.host or "").lower() and not request.args.get("o"):
        return redirect(racine_site() + request.path + "?o=1")
    f = FOURNISSEURS_CONNEXION[fournisseur]
    etat = secrets.token_urlsafe(24)
    session["connexion_etat"] = {"f": fournisseur, "etat": etat}
    params = {"client_id": getattr(g.parametres, f["id"]), "redirect_uri": adresse_retour_connexion(fournisseur),
              "response_type": "code", "scope": f["portee"], "state": etat}
    if fournisseur == "google":
        params["prompt"] = "select_account"
    return redirect(f["autoriser"] + "?" + urlencode(params))


@app.route("/hote/auth/<fournisseur>/retour")
def hote_auth_retour(fournisseur):
    """Retour de Facebook ou Google : on echange le code contre le nom, l'e-mail et l'identifiant du compte."""
    if fournisseur not in connexions_reglees():
        abort(404)
    f = FOURNISSEURS_CONNEXION[fournisseur]
    attendu = session.pop("connexion_etat", None) or {}

    def echec(cle):
        flash(traduire(cle, g.langue), "erreur")
        return redirect(url_for("hote_connexion"))

    if request.args.get("error") or not request.args.get("code"):
        return echec("social_annule")
    if attendu.get("f") != fournisseur or not attendu.get("etat") \
            or not hmac.compare_digest(str(attendu["etat"]), request.args.get("state", "")):
        return echec("social_echec")
    p = g.parametres
    secret = getattr(p, f["secret"])
    try:
        rep = appel_connexion(f["jeton"], {"client_id": getattr(p, f["id"]), "client_secret": secret,
                                           "redirect_uri": adresse_retour_connexion(fournisseur),
                                           "code": request.args["code"], "grant_type": "authorization_code"})
        jeton = rep.get("access_token")
        if not jeton:
            raise ValueError("pas de jeton d'acces")
        url_profil = f["profil"]
        if fournisseur == "facebook":
            url_profil += "&appsecret_proof=" + hmac.new(secret.encode(), jeton.encode(), hashlib.sha256).hexdigest()
        profil = appel_connexion(url_profil, jeton=jeton)
    except Exception as e:  # reseau, code deja utilise, secret errone...
        app.logger.warning("Connexion %s : echec (%s)", fournisseur, e)
        return echec("social_echec")
    identifiant = str(profil.get("id") or profil.get("sub") or "")[:40]
    if not identifiant:
        return echec("social_echec")
    email = (profil.get("email") or "").strip().lower()[:120]
    if "@" not in email or (fournisseur == "google" and not profil.get("email_verified")):
        email = ""
    u = Utilisateur.query.filter(getattr(Utilisateur, f["colonne"]) == identifiant).first()
    if u:
        if not u.actif:
            return echec("social_inactif")
        ouvrir_session_de(u)
        return redirect(accueil_de(u))
    # Premiere fois : il reste a donner un numero WhatsApp, ou a relier un compte deja cree.
    session["profil_social"] = {"f": fournisseur, "id": identifiant, "nom": (profil.get("name") or "").strip()[:120], "email": email}
    return redirect(url_for("hote_auth_terminer"))


@app.route("/hote/auth/terminer", methods=["GET", "POST"])
def hote_auth_terminer():
    """Derniere etape apres Facebook ou Google : le numero WhatsApp (nouveau compte),
    ou le mot de passe d'un compte existant pour le relier (lui seul prouve que le compte est bien a cette personne)."""
    profil = session.get("profil_social") or {}
    if g.utilisateur:
        return redirect(accueil_de(g.utilisateur))
    if profil.get("f") not in FOURNISSEURS_CONNEXION or not profil.get("id"):
        return redirect(url_for("hote_connexion"))
    f = FOURNISSEURS_CONNEXION[profil["f"]]
    form = request.form if request.method == "POST" else {}
    erreur = None
    existant = trouver_utilisateur(profil["email"]) if profil.get("email") else None
    par_email = bool(existant)
    telephone = (form.get("telephone") or "").strip()
    if request.method == "POST":
        if not existant:
            if not telephone:
                erreur = traduire("champ_requis", g.langue)
            elif not telephone_valide(telephone):
                erreur = traduire("hote_tel_invalide", g.langue)
            else:
                existant = Utilisateur.query.filter(Utilisateur.telephone == normaliser_telephone(telephone)).first()
        if existant and not erreur:
            if existant.role != "proprietaire" or not existant.actif:
                erreur = traduire("social_compte_reserve", g.langue)
            elif form.get("mot_de_passe"):
                if existant.verifier(form.get("mot_de_passe")):
                    setattr(existant, f["colonne"], profil["id"])
                    existant.reinit_demandee_le = None
                    db.session.commit()
                    session.pop("profil_social", None)
                    ouvrir_session_de(existant)
                    return redirect(url_for("hote_espace"))
                erreur = traduire("mdp_incorrect", g.langue)
        elif not erreur:
            u = Utilisateur(email=profil.get("email") or None, nom=profil.get("nom") or "", role="proprietaire",
                            telephone=normaliser_telephone(telephone),
                            mot_de_passe=generate_password_hash(secrets.token_urlsafe(32)))  # personne ne le connait : la connexion passe par Facebook ou Google
            setattr(u, f["colonne"], profil["id"])
            db.session.add(u)
            db.session.commit()
            session.pop("profil_social", None)
            ouvrir_session_de(u)
            alerter_equipe_telegram("Nouveau propriétaire inscrit (avec %s)" % f["nom"], [u.nom, telephone, u.email or ""],
                                    racine_site() + url_for("admin_utilisateurs"), "Voir les comptes")
            envoyer_courriel(g.parametres.notification_email or g.parametres.email, "Nouveau propriétaire inscrit : " + u.libelle,
                             "%s\n%s\n%s\n(inscription avec %s)" % (u.nom, telephone, u.email or "", f["nom"]))
            return redirect(url_for("hote_nouvelle_annonce"))
    # Compte administrateur ou desactive : jamais relie a Facebook ou Google. On le dit clairement, sans demander de mot de passe.
    reserve = bool(existant and (existant.role != "proprietaire" or not existant.actif))
    return render_template("site/hote_auth_terminer.html", profil=profil, fournisseur=f["nom"], existant=existant,
                           par_email=par_email, form=form, erreur=erreur, reserve=reserve)


def serialiseur_reinit():
    from itsdangerous import URLSafeTimedSerializer
    return URLSafeTimedSerializer(app.config["SECRET_KEY"], salt="reinit-mot-de-passe")


def empreinte_mdp(u):
    """Change des que le mot de passe change : un lien de reinitialisation ne sert donc qu'une fois."""
    return hashlib.sha256((u.mot_de_passe or "").encode()).hexdigest()[:16]


def lien_reinit(u):
    return racine_site() + url_for("hote_mdp_nouveau", jeton=serialiseur_reinit().dumps([u.id, empreinte_mdp(u)]))


def utilisateur_du_jeton(jeton):
    try:
        uid, empreinte = serialiseur_reinit().loads(jeton, max_age=REINIT_VALIDITE_H * 3600)
    except Exception:
        return None
    u = db.session.get(Utilisateur, uid)
    if not u or not u.actif or not hmac.compare_digest(str(empreinte), empreinte_mdp(u)):
        return None
    return u


def message_reinit(u):
    """Le message que l'equipe envoie (WhatsApp ou e-mail) avec le lien, en francais et en arabe."""
    lien = lien_reinit(u)
    nom = g.parametres.nom_site
    return ("Bonjour %s, voici votre lien pour choisir un nouveau mot de passe %s (valable %d heures) :\n%s\n\n"
            "مرحبا، هذا رابطك لاختيار كلمة سر جديدة على %s (صالح %d ساعة) :\n%s"
            % (u.nom or "", nom, REINIT_VALIDITE_H, lien, nom, REINIT_VALIDITE_H, lien))


@app.route("/hote/mot-de-passe-oublie", methods=["GET", "POST"])
def hote_mdp_oublie():
    """Le visiteur donne son e-mail ou son numero. Le lien part par e-mail quand c'est possible ;
    dans tous les cas l'equipe est prevenue et peut l'envoyer par WhatsApp depuis Admin > Comptes.
    La reponse est la meme que le compte existe ou non."""
    if g.utilisateur:
        return redirect(accueil_de(g.utilisateur))
    erreur, envoye = None, False
    identifiant = (request.form.get("identifiant") or "").strip()[:120]
    if request.method == "POST":
        if not identifiant:
            erreur = traduire("champ_requis", g.langue)
        else:
            u = trouver_utilisateur(identifiant)
            maintenant = datetime.utcnow()
            recente = u and u.reinit_demandee_le and maintenant - u.reinit_demandee_le < timedelta(minutes=10)
            if u and u.actif and not recente:  # une demande toutes les dix minutes au plus par compte
                u.reinit_demandee_le = maintenant
                db.session.commit()
                if u.email:
                    envoyer_courriel(u.email, traduire("mdp_mail_sujet", g.langue) % g.parametres.nom_site,
                                     traduire("mdp_mail_corps", g.langue) % (REINIT_VALIDITE_H, lien_reinit(u)))
                alerter_equipe_telegram("Mot de passe oublié", ["%s (%s)" % (u.libelle, u.telephone or u.email or ""), "Envoyez-lui son lien depuis Comptes."],
                                        racine_site() + url_for("admin_utilisateurs"), "Voir les comptes")
                envoyer_courriel(g.parametres.notification_email or g.parametres.email, "Mot de passe oublié : " + u.libelle,
                                 "%s (%s) a oublié son mot de passe.\nEnvoyez-lui son lien depuis Comptes : %s"
                                 % (u.libelle, u.telephone or u.email or "", racine_site() + url_for("admin_utilisateurs")))
            envoye = True
    return render_template("site/hote_mdp_oublie.html", erreur=erreur, envoye=envoye, identifiant=identifiant)


@app.route("/hote/mot-de-passe/<jeton>", methods=["GET", "POST"])
def hote_mdp_nouveau(jeton):
    """La page du lien : choisir un nouveau mot de passe. Le lien vaut 48 heures et une seule fois."""
    u = utilisateur_du_jeton(jeton)
    erreur = None
    if u and request.method == "POST":
        nouveau = request.form.get("mot_de_passe") or ""
        if len(nouveau) < 8:
            erreur = traduire("hote_mdp_court", g.langue)
        elif nouveau != (request.form.get("confirmation") or ""):
            erreur = traduire("mdp_different", g.langue)
        else:
            u.mot_de_passe = generate_password_hash(nouveau)
            u.reinit_demandee_le = None
            db.session.commit()
            ouvrir_session_de(u)
            flash(traduire("mdp_change", g.langue), "ok")
            return redirect(accueil_de(u))
    reponse = app.make_response(render_template("site/hote_mdp_nouveau.html", compte=u, erreur=erreur, sans_mesure=True))
    reponse.headers["Referrer-Policy"] = "no-referrer"
    return reponse


@app.route("/hote/annonce/nouvelle", methods=["POST", "GET"])
@hote_requis
def hote_nouvelle_annonce():
    if request.method == "GET":
        # Un brouillon vide traine deja ? On y retourne plutot que d'en creer un autre.
        brouillon = (Maison.query.filter_by(utilisateur_id=g.utilisateur.id, statut="brouillon", titre="Sans titre")
                     .order_by(Maison.cree_le.desc()).first())
        if brouillon:
            return redirect(url_for("hote_etape", maison_id=brouillon.id, etape="type"))
    m = Maison(slug="annonce-" + uuid.uuid4().hex[:8], titre="Sans titre", statut="brouillon", actif=False,
               utilisateur_id=g.utilisateur.id, proprietaire=g.utilisateur.nom,
               proprietaire_whatsapp=g.utilisateur.telephone, prix_base=0, prix_haute=0,
               proprietaire_depuis=date.today().year, note_equipe=0, palette="matin")
    db.session.add(m)
    db.session.commit()
    return redirect(url_for("hote_etape", maison_id=m.id, etape="type"))


@app.route("/hote/annonce/<int:maison_id>/<etape>", methods=["GET", "POST"])
@hote_requis
def hote_etape(maison_id, etape):
    if etape == "lieu":  # ancienne etape, fondue dans la premiere
        return redirect(url_for("hote_etape", maison_id=maison_id, etape="type"))
    if etape not in ETAPES_ANNONCE:
        abort(404)
    m = annonce_de_l_hote(maison_id)
    quartiers = Quartier.query.order_by(Quartier.ordre).all()
    index = ETAPES_ANNONCE.index(etape)
    if request.method == "POST":
        f = request.form
        if etape == "type":
            if f.get("type_logement") in TYPES_LOGEMENT:
                m.type_logement = f.get("type_logement")
            if f.get("mode_location") in MODES_LOCATION:
                m.mode_location = f.get("mode_location")
            m.meuble = f.get("meuble") != "0" if m.annuelle else True
            if m.annuelle:
                for champ in INDEPENDANCES:
                    if champ in f:
                        setattr(m, champ, lire_oui_non(f.get(champ)))
            if m.colocation:
                m.coloc_places = max(1, min(20, entier(f.get("coloc_places"), 1)))
                m.coloc_profil = f.get("coloc_profil") if f.get("coloc_profil") in PROFILS_COLOC else "mixte"
                m.coloc_charges = f.get("coloc_charges") != "0"
            d = Destination.query.filter_by(cle=f.get("destination") or "", active=True).first()
            if d:
                m.destination_id = d.id
            if not m.destination_id and destination_defaut():
                m.destination_id = destination_defaut().id
            position_refusee = None
            if f.get("lat") and f.get("lng"):
                try:
                    lat, lng = float(f.get("lat")), float(f.get("lng"))
                    zone = db.session.get(Destination, m.destination_id) if m.destination_id else None
                    if zone and zone.contient(lat, lng):
                        deplacee = (m.lat, m.lng) != (lat, lng) or not m.distances_calculees
                        m.lat, m.lng = lat, lng
                        m.quartier_id = quartier_le_plus_proche(zone, lat, lng)
                        if deplacee:  # les minutes a pied se deduisent de la position : l'hote ne les declare pas
                            if appliquer_distances(m, zone):
                                flash(traduire("hote_distances_faites", g.langue) % (
                                    m.trajet_detail("plage", g.langue) or traduire("dist_loin", g.langue),
                                    m.trajet_detail("port", g.langue) or traduire("dist_loin", g.langue),
                                    m.trajet_detail("centre", g.langue) or traduire("dist_loin", g.langue)), "ok")
                            else:
                                flash(traduire("hote_distances_attente", g.langue), "info")
                    else:
                        position_refusee = traduire("hote_lieu_hors", g.langue) % (zone.nom_l(g.langue) if zone else "")
                except ValueError:
                    pass
            titre = (f.get("titre") or "").strip()[:160]
            if titre:
                m.titre = titre
                if m.slug.startswith("annonce-"):
                    base = slugifier(titre) or m.slug
                    m.slug = base if not Maison.query.filter(Maison.slug == base, Maison.id != m.id).first() else base + "-" + uuid.uuid4().hex[:4]
            m.titre_ar = (f.get("titre_ar") or "").strip()[:160]
            m.titre_en = (f.get("titre_en") or "").strip()[:160]
            if position_refusee:
                db.session.commit()
                flash(position_refusee, "erreur")
                return redirect(url_for("hote_etape", maison_id=m.id, etape="type"))
        elif etape == "capacite":
            m.chambres = max(0, min(20, entier(f.get("chambres"), 1)))
            m.couchages = max(1, min(40, entier(f.get("couchages"), 2)))
            m.sdb = max(0, min(10, entier(f.get("sdb"), 1)))
            m.surface = max(0, min(5000, entier(f.get("surface"), 0)))
            lits = []
            for i in range(0, 21):  # 0 = le salon, 1.. = les chambres
                if i > m.chambres:
                    break
                nombres = [max(0, min(10, entier(f.get("lit_%s_%d" % (genre, i)), 0))) for genre in ("grand", "simple", "canape")]
                if i == 0 and m.chambres:
                    nombres[0] = nombres[1] = 0   # le salon n'a pas de lits, seulement des canapes-lits
                if sum(nombres):   # sans chambre a part, la piece unique s'appelle « Chambre séjour » et a ses lits
                    lits.append([("Salon" if m.chambres else "Chambre séjour") if i == 0 else "Chambre %d" % i] + nombres)
            m.lits_json = json.dumps(lits, ensure_ascii=False)
            m.regles_json = json.dumps({k: bool(f.get("regle_" + k)) for k in REGLES_MAISON})
        elif etape == "equipements":
            m.equipements = ",".join(c for c in f.getlist("equipements") if c in donnees.EQUIPEMENTS)
            if "etage" in f:
                m.etage = lire_etage(f.get("etage"))
            m.details_json = json.dumps(lire_details_equipements(f))
            m.ambiances = ",".join(c for c in f.getlist("ambiances") if c in donnees.AMBIANCES)
        elif etape == "photos":
            nb = refusees = 0
            for fichier in request.files.getlist("photos"):
                if not fichier or not fichier.filename:
                    continue
                if len(m.photos) + nb >= 30:
                    break
                if enregistrer_photo(m, fichier):
                    nb += 1
                else:
                    refusees += 1
            if nb:
                flash(traduire("hote_photos_ajoutees", g.langue) % nb, "ok")
            if refusees:   # avant, une photo refusee disparaissait sans un mot
                flash(traduire("hote_photos_refusees", g.langue) % refusees, "erreur")
            resultats = [lire_lien_video(m, f.get("video_url")), enregistrer_video(m, request.files.get("video"))]
            erreurs = [r for r in resultats if isinstance(r, str)]
            if erreurs:
                flash(" ".join(erreurs), "erreur")
            elif True in resultats:
                flash(traduire("hote_video_ajoutee", g.langue), "ok")
            db.session.commit()
            if f.get("suite") != "1":
                return redirect(url_for("hote_etape", maison_id=m.id, etape="photos"))
        elif etape == "texte":
            m.accroche = (f.get("accroche") or "").strip()[:300]
            m.description = (f.get("description") or "").strip()[:6000]
            m.accroche_ar = (f.get("accroche_ar") or "").strip()[:300]
            m.description_ar = (f.get("description_ar") or "").strip()[:6000]
            m.accroche_en = (f.get("accroche_en") or "").strip()[:300]
            m.description_en = (f.get("description_en") or "").strip()[:6000]
        elif etape == "prix" and m.annuelle:
            # Location a l'annee : le loyer mensuel suffit ; il sert aussi de prix de reference pour le tri et le budget
            m.prix_mois = max(0, min(1000000, entier(f.get("prix_mois"), 0)))
            m.prix_base = m.prix_haute = m.prix_mois
            m.mois_avance = lire_mois(f.get("mois_avance"))
            m.mois_caution = lire_mois(f.get("mois_caution"), 6) or 0
            m.sejour_min = 1
            m.reservation_instantanee = False
            m.proprietaire_whatsapp = (f.get("proprietaire_whatsapp") or "").strip()[:30]
            m.delai_reponse = (f.get("delai_reponse") or "quelques heures").strip()[:30]
            m.dispo_debut = lire_date(f.get("dispo_debut"))
            m.langues = ",".join(c for c in f.getlist("langues") if c in LANGUES_HOTE)
        elif etape == "prix":
            m.prix_base = max(0, min(100000, entier(f.get("prix_base"), 0)))
            m.prix_haute = max(0, min(100000, entier(f.get("prix_haute"), 0))) or m.prix_base
            m.prix_mois = max(0, min(1000000, entier(f.get("prix_mois"), 0)))
            m.sejour_min = max(1, min(60, entier(f.get("sejour_min"), 2)))
            for champ in ("heure_arrivee", "heure_depart"):
                v = (f.get(champ) or "").strip()
                if re.match(r"^\d{2}:\d{2}$", v):
                    setattr(m, champ, v)
            m.proprietaire_whatsapp = (f.get("proprietaire_whatsapp") or "").strip()[:30]
            m.delai_reponse = (f.get("delai_reponse") or "quelques heures").strip()[:30]
            lire_periode(m, f)
            m.langues = ",".join(c for c in f.getlist("langues") if c in LANGUES_HOTE)
            if (m.annulations_hote or 0) < 2:
                m.reservation_instantanee = bool(f.get("reservation_instantanee"))
        elif etape == "verif":
            if manques_annonce(m):
                flash(traduire("hote_incomplet", g.langue), "erreur")
                return redirect(url_for("hote_etape", maison_id=m.id, etape="verif"))
            m.statut = "en_validation"
            m.actif = False
            db.session.commit()
            alerter_equipe_telegram("Annonce à valider", [m.titre, "%s, tél. %s" % (g.utilisateur.nom, g.utilisateur.telephone)],
                                    racine_site() + url_for("admin_maison_form", maison_id=m.id), "Ouvrir l'annonce")
            envoyer_courriel(g.parametres.notification_email or g.parametres.email,
                             "Annonce à valider : " + m.titre,
                             "%s (%s)\n%s\n%s" % (m.titre, g.utilisateur.nom, g.utilisateur.telephone,
                                                  racine_site() + url_for("admin_maison_form", maison_id=m.id)))
            flash(traduire("hote_envoyee", g.langue), "ok")
            return redirect(url_for("hote_espace"))
        # Une annonce deja publiee que l'on modifie repasse par la validation
        if m.statut in ("publiee", "refusee") and etape != "photos":
            m.statut = "en_validation"
            m.actif = False
        db.session.commit()
        suivante = ETAPES_ANNONCE[min(index + 1, len(ETAPES_ANNONCE) - 1)]
        if f.get("rester") == "1":
            suivante = etape
        return redirect(url_for("hote_etape", maison_id=m.id, etape=suivante))
    lits_par_piece = {}
    for l in m.lits:
        chiffres = re.sub(r"\D", "", l[0])
        lits_par_piece[int(chiffres) if chiffres else 0] = l
    return render_template("site/hote_etape.html", m=m, etape=etape, index=index, quartiers=quartiers, lits_par_piece=lits_par_piece,
                           manques=manques_annonce(m), precedente=ETAPES_ANNONCE[index - 1] if index else None)


@app.route("/hote/annonce/<int:maison_id>/photo", methods=["POST"])
@hote_requis
def hote_photo_ajouter(maison_id):
    """Une photo a la fois, deja allegee par le telephone : l'envoi reste leger et chaque refus est explique."""
    m = annonce_de_l_hote(maison_id)
    if len(m.photos) >= 30:
        return jsonify(ok=False, erreur="plein"), 400
    if not enregistrer_photo(m, request.files.get("photo")):
        return jsonify(ok=False, erreur="format"), 400
    db.session.commit()
    return jsonify(ok=True, nb=len(m.photos))


@app.route("/hote/annonce/<int:maison_id>/photo/<int:photo_id>/supprimer", methods=["POST"])
@hote_requis
def hote_photo_supprimer(maison_id, photo_id):
    m = annonce_de_l_hote(maison_id)
    p = db.session.get(Photo, photo_id)
    if p and p.maison_id == m.id:
        persistance.effacer(os.path.join(app.config["DOSSIER_PHOTOS"], p.fichier))
        db.session.delete(p)
        db.session.commit()
        for i, autre in enumerate(sorted(m.photos, key=lambda x: x.ordre)):
            autre.ordre = i
        db.session.commit()
    return redirect(url_for("hote_etape", maison_id=m.id, etape="photos"))


@app.route("/hote/annonce/<int:maison_id>/video/supprimer", methods=["POST"])
@hote_requis
def hote_video_supprimer(maison_id):
    m = annonce_de_l_hote(maison_id)
    supprimer_video(m)
    db.session.commit()
    return redirect(url_for("hote_etape", maison_id=m.id, etape="photos"))


@app.route("/hote/annonce/<int:maison_id>/photo/<int:photo_id>/couverture", methods=["POST"])
@hote_requis
def hote_photo_couverture(maison_id, photo_id):
    m = annonce_de_l_hote(maison_id)
    photos = sorted(m.photos, key=lambda x: x.ordre)
    choisie = next((p for p in photos if p.id == photo_id), None)
    if choisie:
        photos.remove(choisie)
        for i, p in enumerate([choisie] + photos):
            p.ordre = i
        db.session.commit()
    return redirect(url_for("hote_etape", maison_id=m.id, etape="photos"))


@app.route("/hote/annonce/<int:maison_id>/retirer", methods=["POST"])
@hote_requis
def hote_retirer(maison_id):
    """L'hote met son annonce en pause (ou la remet en ligne si elle est validee)."""
    m = annonce_de_l_hote(maison_id)
    if m.statut == "publiee":
        m.actif = not m.actif
        db.session.commit()
    return redirect(url_for("hote_espace"))


@app.route("/hote/annonce/<int:maison_id>/supprimer", methods=["POST"])
@hote_requis
def hote_supprimer(maison_id):
    m = annonce_de_l_hote(maison_id)
    if m.statut in ("brouillon", "refusee") and not m.reservations:
        for p in m.photos:
            persistance.effacer(os.path.join(app.config["DOSSIER_PHOTOS"], p.fichier))
        db.session.delete(m)
        db.session.commit()
    return redirect(url_for("hote_espace"))


@app.route("/a-propos")
def a_propos():
    return render_template("site/a_propos.html")


@app.route("/confidentialite")
def confidentialite():
    """Ce que le site garde, pourquoi, et comment faire supprimer ses donnees (page demandee par Facebook et Google pour la connexion d'un clic)."""
    return render_template("site/confidentialite.html")


@app.route("/credits-photos")
def credits_photos():
    """Les auteurs des photos de destinations (Wikimedia Commons) : la licence impose de les nommer, on le fait ici plutot qu'en bas de chaque page."""
    return render_template("site/credits.html")


@app.route("/manifest.webmanifest")
def manifest_app():
    """L'application installable (PWA) : l'icone sur l'ecran du telephone ouvre le site en plein ecran."""
    p = g.parametres
    nom = p.nom_site or "Ikrilidar"
    corps = dict(name=nom, short_name=nom[:12], description=traduire("slogan", g.langue), lang=g.langue, dir=g.direction,
                 start_url="/?source=app", scope="/", display="standalone", orientation="portrait",
                 background_color="#f6f1e7", theme_color="#1f6f9e",
                 icons=[dict(src=url_for("static", filename="img/app/icone-192.png"), sizes="192x192", type="image/png"),
                        dict(src=url_for("static", filename="img/app/icone-512.png"), sizes="512x512", type="image/png"),
                        dict(src=url_for("static", filename="img/app/icone-maskable-512.png"), sizes="512x512", type="image/png", purpose="maskable")],
                 shortcuts=[dict(name=traduire("nav_maisons", g.langue), url=url_for("maisons")),
                            dict(name=traduire("suivi_titre", g.langue), url=url_for("suivi"))])
    reponse = Response(json.dumps(corps, ensure_ascii=False), mimetype="application/manifest+json")
    reponse.headers["Cache-Control"] = "public, max-age=3600"
    return reponse


@app.route("/admin/manifest.webmanifest")
def manifest_admin():
    """L'administration installable a part : son icone ouvre directement le tableau de bord."""
    nom = (g.parametres.nom_site or "Ikrilidar")
    corps = dict(name=nom + " Admin", short_name="Admin", description="Administration de " + nom, lang="fr", dir="ltr",
                 start_url=url_for("admin_tableau"), scope="/", display="standalone", orientation="portrait",
                 background_color="#17344d", theme_color="#17344d", id="/admin",
                 icons=[dict(src=url_for("static", filename="img/app/admin-192.png"), sizes="192x192", type="image/png"),
                        dict(src=url_for("static", filename="img/app/admin-512.png"), sizes="512x512", type="image/png", purpose="any maskable")],
                 shortcuts=[dict(name="Réservations", url=url_for("admin_reservations")), dict(name="Maisons", url=url_for("admin_maisons")),
                            dict(name="Voir le site", url="/")])
    reponse = Response(json.dumps(corps, ensure_ascii=False), mimetype="application/manifest+json")
    reponse.headers["Cache-Control"] = "public, max-age=3600"
    return reponse


@app.route("/sw.js")
def service_worker():
    """Le service worker doit etre servi a la racine pour couvrir tout le site."""
    reponse = send_from_directory(os.path.join(app.static_folder, "js"), "sw.js", mimetype="application/javascript")
    reponse.headers["Cache-Control"] = "no-cache"
    reponse.headers["Service-Worker-Allowed"] = "/"
    return reponse


@app.route("/hors-ligne")
def hors_ligne():
    return render_template("site/hors_ligne.html")


@app.route("/favicon.ico")
def favicon():
    # Google et les navigateurs demandent cette adresse d'office : sans elle, le site sort avec une icone vide dans les resultats.
    return send_from_directory(os.path.join(app.static_folder, "img"), "favicon.ico", mimetype="image/x-icon", max_age=86400)


@app.route("/robots.txt")
def robots():
    return Response("User-agent: *\nDisallow: /admin\nSitemap: %s/sitemap.xml\n" % racine_site(), mimetype="text/plain")


@app.route("/sitemap.xml")
def sitemap():
    racine = racine_site()
    urls = [racine + url_for(e) for e in ("accueil", "maisons", "proprietaires", "a_propos", "confidentialite")]
    for d in destinations_actives():
        urls += [racine + url_for("destination_page", cle=d.cle), racine + url_for("cote_destination", cle=d.cle),
                 racine + url_for("passeport_destination", cle=d.cle)]
    urls += [racine + url_for("fiche", slug=m.slug) for m in maisons_actives(None).all()]
    corps = '<?xml version="1.0" encoding="UTF-8"?>\n<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">\n'
    corps += "".join("<url><loc>%s</loc></url>\n" % u for u in urls) + "</urlset>"
    return Response(corps, mimetype="application/xml")


# ---------------------------------------------------------------------------
# API JSON (cote dessinee, calendrier, favoris)
# ---------------------------------------------------------------------------

def coordonnees_depuis_texte(texte):
    """Retrouve (lat, lng) dans un lien Google Maps (long ou court deja resolu), Apple Plans, OpenStreetMap, ou des coordonnees collees."""
    t = (texte or "").strip()
    if not t:
        return None
    motifs = [r"!3d(-?\d{1,2}\.\d+)!4d(-?\d{1,3}\.\d+)",
              r"[?&](?:q|query|ll|destination|center|sll|daddr|saddr)=(?:loc:)?(-?\d{1,2}\.\d+)(?:,|%2C)(-?\d{1,3}\.\d+)",
              r"[?&]mlat=(-?\d{1,2}\.\d+)&mlon=(-?\d{1,3}\.\d+)",
              r"@(-?\d{1,2}\.\d+),(-?\d{1,3}\.\d+)",
              r"^(-?\d{1,2}\.\d+)\s*[,; ]\s*(-?\d{1,3}\.\d+)$"]
    for motif in motifs:
        r = re.search(motif, t)
        if r:
            lat, lng = float(r.group(1)), float(r.group(2))
            if -90 <= lat <= 90 and -180 <= lng <= 180 and (lat, lng) != (0.0, 0.0):
                return lat, lng
    return None


def resoudre_lien_court(url):
    """Suit la redirection d'un lien court Google Maps (maps.app.goo.gl, goo.gl) jusqu'au lien complet."""
    import urllib.parse
    import urllib.request
    hote = urllib.parse.urlparse(url).netloc.lower()
    if hote not in ("maps.app.goo.gl", "goo.gl", "g.co", "maps.google.com", "www.google.com", "google.com", "google.tn", "www.google.tn"):
        return url
    try:
        req = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0"})
        with urllib.request.urlopen(req, timeout=8) as reponse:
            final = reponse.geturl()
            if coordonnees_depuis_texte(final):
                return final
            # Certains liens n'ont les coordonnees que dans la page
            page = reponse.read(400000).decode("utf-8", "ignore")
            r = re.search(r"\[(-?\d{1,3}\.\d+),(-?\d{1,2}\.\d+)\]", page)  # [lng, lat] dans les donnees de la page
            return "@%s,%s" % (r.group(2), r.group(1)) if r else final
    except Exception:
        return url


@app.route("/hote/api/position", methods=["POST"])
def hote_api_position():
    """Le proprietaire colle un lien Google Maps : on lui rend la position pour poser le repere.
    Sert aussi a la fiche de l'administration, d'ou l'acces de l'equipe."""
    if not (g.utilisateur or g.equipe):
        return jsonify(ok=False, message=traduire("hote_lieu_lien_erreur", g.langue)), 401
    texte = (request.form.get("lien") or "").strip()[:2000]
    coords = coordonnees_depuis_texte(texte)
    if not coords and texte.lower().startswith("http"):
        coords = coordonnees_depuis_texte(resoudre_lien_court(texte))
    if not coords:
        return jsonify(ok=False, message=traduire("hote_lieu_lien_erreur", g.langue)), 400
    return jsonify(ok=True, lat=round(coords[0], 6), lng=round(coords[1], 6))


@app.route("/api/maisons")
def api_maisons():
    liste = []
    for m in maisons_actives(None).all():
        liste.append(dict(slug=m.slug, titre=m.titre_l(g.langue), accroche=m.accroche_l(g.langue),
                          x=m.cote_x, y=m.cote_y, prix=m.prix_public, couchages=m.couchages, chambres=m.chambres,
                          min_plage=m.min_plage, quartier=m.quartier.cle if m.quartier else "",
                          image=m.image_url(), url=url_for("fiche", slug=m.slug), note=m.note_moyenne,
                          ambiances=m.liste_ambiances, vedette=m.vedette))
    return jsonify(liste)


@app.route("/api/maison/<slug>/calendrier")
def api_calendrier(slug):
    m = Maison.query.filter_by(slug=slug).first_or_404()
    synchroniser_si_besoin(m)
    debut = lire_date(request.args.get("debut")) or date.today().replace(day=1)
    nb_mois = min(entier(request.args.get("mois"), 3), 12)
    fin = debut
    for _ in range(nb_mois):
        fin = (fin.replace(day=28) + timedelta(days=4)).replace(day=1)
    bloques = m.jours_bloques(debut, fin)
    jours = []
    j = debut
    while j < fin:
        ph = m.prix_du_jour(j)
        # p : ce que paie le client ; ph : ce que recoit le proprietaire (pour son propre calendrier)
        jours.append(dict(d=j.isoformat(), p=ph if m.annuelle else prix_client(ph), ph=ph, b=j in bloques or j < date.today(),
                          h=ph != m.prix_base))
        j += timedelta(days=1)
    return jsonify(dict(jours=jours, sejour_min=m.sejour_min, acompte_pct=g.parametres.acompte_pct,
                        prix_mois=m.prix_mois if m.annuelle else prix_client(m.prix_mois)))


@app.route("/api/maison/<slug>/devis")
def api_devis(slug):
    m = Maison.query.filter_by(slug=slug).first_or_404()
    arrivee = lire_date(request.args.get("arrivee"))
    depart = lire_date(request.args.get("depart"))
    if m.annuelle and arrivee:
        d = m.devis_annuel(arrivee)
        d.pop("detail")
        return jsonify(d)
    if not (arrivee and depart and depart > arrivee):
        return jsonify(dict(erreur="dates")), 400
    if not m.disponible(arrivee, depart):
        return jsonify(dict(erreur=traduire("dates_indispo", g.langue))), 409
    devis = m.devis(arrivee, depart, g.parametres.acompte_pct)
    if devis["nuits"] < m.sejour_min:
        return jsonify(dict(erreur=traduire("sejour_trop_court", g.langue))), 409
    devis.pop("detail")
    devis.pop("part_hote", None)
    return jsonify(devis)


# ---------------------------------------------------------------------------
# Administration
# ---------------------------------------------------------------------------

def connexion_requise(f):
    @wraps(f)
    def enveloppe(*args, **kwargs):
        if not g.utilisateur:
            return redirect(url_for("admin_connexion", suivant=request.path))
        return f(*args, **kwargs)
    return enveloppe


def admin_requis(f):
    @wraps(f)
    def enveloppe(*args, **kwargs):
        if not g.utilisateur or g.utilisateur.role != "admin":
            abort(403)
        return f(*args, **kwargs)
    return enveloppe


def maisons_visibles():
    """L'administrateur voit tout ; un proprietaire ne voit que ses maisons."""
    q = Maison.query
    if g.utilisateur.role != "admin":
        q = q.filter_by(utilisateur_id=g.utilisateur.id)
    return q.order_by(Maison.vedette.desc(), Maison.titre)


def maison_visible_ou_404(maison_id):
    m = db.session.get(Maison, maison_id) or abort(404)
    if g.utilisateur.role != "admin" and m.utilisateur_id != g.utilisateur.id:
        abort(403)
    return m


def reservations_visibles():
    q = Reservation.query.join(Maison)
    if g.utilisateur.role != "admin":
        q = q.filter(Maison.utilisateur_id == g.utilisateur.id)
    return q


def ouvrir_session(form):
    """Verifie identifiant (e-mail ou telephone) + mot de passe ; ouvre la session et rend l'utilisateur, ou None."""
    u = trouver_utilisateur(form.get("identifiant") or form.get("email"))
    if u and u.actif and u.verifier(form.get("mot_de_passe")):
        ouvrir_session_de(u)
        if u.reinit_demandee_le:  # il s'est souvenu de son mot de passe : plus besoin de lien
            u.reinit_demandee_le = None
            db.session.commit()
        return u
    return None


def accueil_de(u):
    return url_for("hote_espace") if u.role == "proprietaire" else url_for("admin_tableau")


@app.route("/admin/connexion", methods=["GET", "POST"])
def admin_connexion():
    if g.utilisateur:
        return redirect(accueil_de(g.utilisateur))
    erreur = None
    if request.method == "POST":
        u = ouvrir_session(request.form)
        if u:
            suivant = request.args.get("suivant") or ""
            return redirect(suivant if suivant.startswith("/admin" if u.role == "admin" else ("/admin", "/hote")) else accueil_de(u))
        erreur = "Identifiants incorrects."
    return render_template("admin/connexion.html", erreur=erreur)


@app.route("/admin/deconnexion", methods=["POST"])
def admin_deconnexion():
    session.pop("admin_id", None)
    session.pop("utilisateur_id", None)
    return redirect(url_for("accueil"))


@app.route("/admin")
@connexion_requise
def admin_tableau():
    aujourd_hui = date.today()
    maisons = maisons_visibles().all()
    ids = [m.id for m in maisons]
    en_attente = reservations_visibles().filter(Reservation.statut == "en_attente").order_by(Reservation.cree_le.desc()).all()
    arrivees = (reservations_visibles().filter(Reservation.statut.in_(STATUTS_BLOQUANTS),
                                               Reservation.arrivee >= aujourd_hui,
                                               Reservation.arrivee <= aujourd_hui + timedelta(days=14))
                .order_by(Reservation.arrivee).all())
    # Occupation des 30 prochains jours et chiffre d'affaires confirme du mois
    fin = aujourd_hui + timedelta(days=30)
    nuits_possibles = max(1, 30 * len(maisons))
    nuits_prises = sum(len(m.jours_bloques(aujourd_hui, fin)) for m in maisons)
    debut_mois = aujourd_hui.replace(day=1)
    ca_mois = (db.session.query(func.coalesce(func.sum(Reservation.total), 0))
               .filter(Reservation.maison_id.in_(ids) if ids else False, Reservation.statut.in_(STATUTS_BLOQUANTS),
                       Reservation.arrivee >= debut_mois, Reservation.arrivee < (debut_mois.replace(day=28) + timedelta(days=4)).replace(day=1))
               .scalar()) if ids else 0
    avis_attente = Avis.query.filter_by(approuve=False).count() if g.utilisateur.role == "admin" else 0
    demandes_proprio = DemandeProprietaire.query.filter_by(traite=False).count() if g.utilisateur.role == "admin" else 0
    # Les maisons : celles que les clients voient, et celles qui ne sont pas (encore) publiees
    en_ligne = sum(1 for m in maisons if m.statut == "publiee" and m.actif)
    masquees = sum(1 for m in maisons if m.statut == "publiee" and not m.actif)
    non_publiees = [m for m in maisons if m.statut != "publiee"]
    annonces_attente = sum(1 for m in non_publiees if m.statut == "en_validation")
    mdp_oublies = Utilisateur.query.filter(Utilisateur.reinit_demandee_le.isnot(None)).count() if g.utilisateur.role == "admin" else 0
    a_verser = sum(r.du_proprietaire for r in reservations_visibles().filter(Reservation.statut.in_(("acompte", "terminee")), Reservation.versement_le.is_(None)).all()
                   if r.versement_etat == "a_verser")
    a_verifier = reservations_visibles().filter(Reservation.statut == "confirmee", Reservation.paiement_declare_le.isnot(None)).count()
    a_rembourser = [r for r in reservations_visibles().filter(Reservation.statut.in_(STATUTS_ANNULES), Reservation.rembourse_le.is_(None),
                                                               or_(Reservation.paiement_declare_le.isnot(None), Reservation.encaisse_le.isnot(None))).all() if r.a_rembourser]
    return render_template("admin/tableau.html", maisons=maisons, en_attente=en_attente, arrivees=arrivees, a_verser=a_verser,
                           a_verifier=a_verifier, a_rembourser=a_rembourser,
                           occupation=int(round(100.0 * nuits_prises / nuits_possibles)), ca_mois=ca_mois,
                           avis_attente=avis_attente, demandes_proprio=demandes_proprio, annonces_attente=annonces_attente, mdp_oublies=mdp_oublies,
                           en_ligne=en_ligne, masquees=masquees, non_publiees=len(non_publiees))


# --- Maisons ---------------------------------------------------------------

@app.route("/admin/maisons")
@connexion_requise
def admin_maisons():
    return render_template("admin/maisons.html", maisons=maisons_visibles().all())


def lignes_vers_json(texte, nb_colonnes):
    """« Titre | texte » par ligne -> liste JSON de listes."""
    lignes = []
    for ligne in (texte or "").splitlines():
        if not ligne.strip():
            continue
        parties = [p.strip() for p in ligne.split("|")]
        while len(parties) < nb_colonnes:
            parties.append("")
        lignes.append(parties[:nb_colonnes])
    return json.dumps(lignes, ensure_ascii=False)


def json_vers_lignes(texte):
    try:
        return "\n".join(" | ".join(str(c) for c in ligne) for ligne in json.loads(texte or "[]"))
    except ValueError:
        return ""


@app.route("/admin/maisons/nouvelle", methods=["GET", "POST"])
@app.route("/admin/maisons/<int:maison_id>", methods=["GET", "POST"])
@connexion_requise
def admin_maison_form(maison_id=None):
    m = maison_visible_ou_404(maison_id) if maison_id else None
    quartiers = Quartier.query.order_by(Quartier.ordre).all()
    utilisateurs = Utilisateur.query.order_by(Utilisateur.nom).all() if g.utilisateur.role == "admin" else []
    if request.method == "POST":
        f = request.form
        if m is None:
            m = Maison(slug=slugifier(f.get("slug") or f.get("titre")), titre=f.get("titre", "").strip() or "Sans titre")
            if g.utilisateur.role != "admin":
                m.utilisateur_id = g.utilisateur.id
            db.session.add(m)
        else:
            nouveau_slug = slugifier(f.get("slug") or m.slug)
            if nouveau_slug != m.slug and not Maison.query.filter_by(slug=nouveau_slug).first():
                m.slug = nouveau_slug
        for champ in ("titre", "titre_ar", "titre_en", "accroche", "accroche_ar", "accroche_en", "description",
                      "description_ar", "description_en", "heure_arrivee", "heure_depart", "palette", "proprietaire",
                      "proprietaire_whatsapp", "delai_reponse"):
            setattr(m, champ, (f.get(champ) or "").strip())
        for champ in ("cote_x", "cote_y", "chambres", "couchages", "sdb", "surface",
                      "prix_base", "prix_haute", "prix_mois", "sejour_min", "proprietaire_depuis"):
            setattr(m, champ, entier(f.get(champ), 0))
        if "etage" in f:
            m.etage = lire_etage(f.get("etage"))
        for champ in ("min_plage", "min_port", "min_centre"):  # vide : inconnu (ou a recalculer)
            setattr(m, champ, entier(f.get(champ), 0) if (f.get(champ) or "").strip() else None)
        try:
            m.lat = float(f.get("lat") or 36.848)
            m.lng = float(f.get("lng") or 11.094)
            m.note_equipe = float((f.get("note_equipe") or "0").replace(",", "."))
        except ValueError:
            pass
        if f.get("recalculer_distances"):
            appliquer_distances(m, m.destination)
        if "quartier_id" in f:   # le formulaire ne le demande plus : on garde celui que la position a donne
            m.quartier_id = entier(f.get("quartier_id"), None) or None
        if f.get("type_logement") in TYPES_LOGEMENT:
            m.type_logement = f.get("type_logement")
        m.destination_id = entier(f.get("destination_id"), None) or None
        if m.quartier_id and not m.destination_id:
            q = db.session.get(Quartier, m.quartier_id)
            m.destination_id = q.destination_id if q else None
        if not m.destination_id and destination_defaut():
            m.destination_id = destination_defaut().id
        if g.utilisateur.role == "admin":
            if f.get("utilisateur_id") == "nouveau":
                erreur_proprio = attribuer_proprietaire(m, m.proprietaire, m.proprietaire_whatsapp)
                if erreur_proprio:
                    flash(erreur_proprio, "erreur")
            else:
                m.utilisateur_id = entier(f.get("utilisateur_id"), None) or None
        m.equipements = ",".join(f.getlist("equipements"))
        m.ambiances = ",".join(f.getlist("ambiances"))
        m.carnet_json = lignes_vers_json(f.get("carnet"), 2)
        m.journee_json = lignes_vers_json(f.get("journee"), 2)
        m.autour_json = lignes_vers_json(f.get("autour"), 3)
        m.lits_json = lignes_vers_json(f.get("lits"), 4)
        m.details_json = json.dumps(lire_details_equipements(f))
        lire_periode(m, f)
        if f.get("mode_location") in MODES_LOCATION:
            m.mode_location = f.get("mode_location")
        m.meuble = f.get("meuble") != "0"
        for champ in INDEPENDANCES:
            if champ in f:
                setattr(m, champ, lire_oui_non(f.get(champ)))
        if "mois_avance" in f:
            m.mois_avance = lire_mois(f.get("mois_avance"))
            m.mois_caution = lire_mois(f.get("mois_caution"), 6)
        m.coloc_places = max(1, min(20, entier(f.get("coloc_places"), m.coloc_places or 1)))
        m.coloc_profil = f.get("coloc_profil") if f.get("coloc_profil") in PROFILS_COLOC else (m.coloc_profil or "mixte")
        m.coloc_charges = f.get("coloc_charges") != "0"
        if m.annuelle and m.prix_mois:
            m.prix_base = m.prix_haute = m.prix_mois
        m.regles_json = json.dumps({k: bool(f.get("regle_" + k)) for k in REGLES_MAISON})
        m.langues = ",".join(c for c in f.getlist("langues") if c in LANGUES_HOTE)
        m.visitee_le = lire_date(f.get("visitee_le"))
        if g.utilisateur.role == "admin":
            m.verification_json = json.dumps([v for v in f.getlist("verifications") if v in VERIFICATIONS])
        m.vedette = bool(f.get("vedette")) if g.utilisateur.role == "admin" else m.vedette
        if g.utilisateur.role == "admin" or (m.annulations_hote or 0) < 2:
            m.reservation_instantanee = bool(f.get("reservation_instantanee"))
        if g.utilisateur.role == "admin":
            m.actif = bool(f.get("actif"))
            if m.actif:
                m.statut = "publiee"
        elif m.statut == "publiee":
            m.actif = bool(f.get("actif"))
        if m.palette not in illustrations.PALETTES:
            m.palette = "matin"
        db.session.commit()
        # Photos et video envoyees avec le formulaire
        for fichier in request.files.getlist("photos"):
            enregistrer_photo(m, fichier)
        erreurs = [r for r in (lire_lien_video(m, f.get("video_url")), enregistrer_video(m, request.files.get("video"))) if isinstance(r, str)]
        if erreurs:
            flash(" ".join(erreurs), "erreur")
        db.session.commit()
        flash("Maison enregistrée.", "ok")
        return redirect(url_for("admin_maison_form", maison_id=m.id))
    return render_template("admin/maison_form.html", m=m, quartiers=quartiers, utilisateurs=utilisateurs, destinations_toutes=Destination.query.order_by(Destination.ordre).all(),
                           json_vers_lignes=json_vers_lignes, palettes=list(illustrations.PALETTES.keys()))


def enregistrer_photo(m, fichier):
    if not fichier or not fichier.filename:
        return None
    ext = fichier.filename.rsplit(".", 1)[-1].lower() if "." in fichier.filename else ""
    if ext not in EXTENSIONS_PHOTO:
        return None
    nom = "%s-%s.%s" % (m.slug, uuid.uuid4().hex[:10], ext)
    fichier.save(os.path.join(app.config["DOSSIER_PHOTOS"], secure_filename(nom)))
    persistance.garder(os.path.join(app.config["DOSSIER_PHOTOS"], secure_filename(nom)))
    p = Photo(maison=m, fichier=nom, ordre=len(m.photos))
    db.session.add(p)
    return p


def supprimer_video(m):
    """Retire la video de la maison : le fichier envoye est efface (stockage objet ou disque), un lien est simplement oublie."""
    if m.video_fichier:
        if m.video_fichier.startswith("videos/"):
            stockage.supprimer(m.video_fichier)
        else:
            persistance.effacer(os.path.join(app.config["DOSSIER_PHOTOS"], m.video_fichier))
    m.video_fichier = ""
    m.video_url = ""


def enregistrer_video(m, fichier):
    """Garde la video envoyee par l'hote ; renvoie None si rien n'a ete envoye, ou un message d'erreur, ou True."""
    if not fichier or not fichier.filename:
        return None
    ext = fichier.filename.rsplit(".", 1)[-1].lower() if "." in fichier.filename else ""
    if ext not in videos.EXTENSIONS_VIDEO:
        return traduire("hote_video_format", g.langue)
    nom = secure_filename("%s-%s.%s" % (m.slug, uuid.uuid4().hex[:10], ext))
    chemin = os.path.join(app.config["DOSSIER_PHOTOS"], nom)
    fichier.save(chemin)
    if os.path.getsize(chemin) > TAILLE_MAX_VIDEO:
        os.remove(chemin)
        return traduire("hote_video_trop_lourde", g.langue)
    supprimer_video(m)
    if stockage.actif():
        cle = "videos/" + nom
        try:
            url = stockage.deposer(cle, chemin, videos.TYPES_MIME.get(ext, "video/mp4"))
        except Exception as e:  # l'espace de stockage ne repond pas : on garde la video sur le disque
            app.logger.warning("stockage video indisponible : %s", e)
            url, cle = url_for("static", filename="img/maisons/" + nom), nom
        else:
            os.remove(chemin)
        m.video_fichier, m.video_url = cle, url
    else:
        m.video_fichier, m.video_url = nom, url_for("static", filename="img/maisons/" + nom)
    return True


def lire_lien_video(m, lien):
    """Le lien colle par l'hote (YouTube, Facebook, TikTok, Instagram, Vimeo...) ; renvoie un message d'erreur ou None."""
    lien = (lien or "").strip()[:400]
    if not lien:
        return None
    if lien == m.video_url:
        return None
    if not videos.analyser(lien):
        return traduire("hote_video_lien_invalide", g.langue)
    supprimer_video(m)
    m.video_url = lien
    return True


@app.route("/admin/maisons/<int:maison_id>/photos/<int:photo_id>/supprimer", methods=["POST"])
@connexion_requise
def admin_photo_supprimer(maison_id, photo_id):
    m = maison_visible_ou_404(maison_id)
    p = db.session.get(Photo, photo_id)
    if p and p.maison_id == m.id:
        persistance.effacer(os.path.join(app.config["DOSSIER_PHOTOS"], p.fichier))
        db.session.delete(p)
        db.session.commit()
    return redirect(url_for("admin_maison_form", maison_id=m.id))


@app.route("/admin/maisons/<int:maison_id>/video/supprimer", methods=["POST"])
@connexion_requise
def admin_video_supprimer(maison_id):
    m = maison_visible_ou_404(maison_id)
    supprimer_video(m)
    db.session.commit()
    return redirect(url_for("admin_maison_form", maison_id=m.id))


@app.route("/admin/maisons/<int:maison_id>/photos/ordre", methods=["POST"])
@connexion_requise
def admin_photos_ordre(maison_id):
    m = maison_visible_ou_404(maison_id)
    ordre = [entier(x) for x in (request.form.get("ordre") or "").split(",") if x]
    for i, pid in enumerate(ordre):
        p = db.session.get(Photo, pid)
        if p and p.maison_id == m.id:
            p.ordre = i
            if request.form.get("legende_%d" % pid) is not None:
                p.legende = request.form.get("legende_%d" % pid, "").strip()[:200]
    db.session.commit()
    flash("Ordre des photos enregistré.", "ok")
    return redirect(url_for("admin_maison_form", maison_id=m.id))


@app.route("/admin/maisons/<int:maison_id>/supprimer", methods=["POST"])
@connexion_requise
@admin_requis
def admin_maison_supprimer(maison_id):
    m = maison_visible_ou_404(maison_id)
    for p in m.photos:
        persistance.effacer(os.path.join(app.config["DOSSIER_PHOTOS"], p.fichier))
    supprimer_video(m)
    db.session.delete(m)
    db.session.commit()
    flash("Maison supprimée.", "ok")
    return redirect(url_for("admin_maisons"))


# --- Calendrier, tarifs, indisponibilites -----------------------------------

@app.route("/admin/maisons/<int:maison_id>/calendrier", methods=["GET", "POST"])
@connexion_requise
def admin_calendrier(maison_id):
    m = maison_visible_ou_404(maison_id)
    if request.method == "POST":
        action = request.form.get("action")
        debut, fin = lire_date(request.form.get("debut")), lire_date(request.form.get("fin"))
        if action == "tarif" and debut and fin and fin >= debut:
            db.session.add(Tarif(maison=m, debut=debut, fin=fin, prix=entier(request.form.get("prix"), m.prix_base),
                                 libelle=(request.form.get("libelle") or "").strip()))
            flash("Tarif ajouté.", "ok")
        elif action == "bloquer" and debut and fin and fin > debut:
            db.session.add(Indisponibilite(maison=m, debut=debut, fin=fin, motif=(request.form.get("motif") or "").strip()))
            flash("Dates bloquées.", "ok")
        elif action == "supprimer_tarif":
            t = db.session.get(Tarif, entier(request.form.get("id")))
            if t and t.maison_id == m.id:
                db.session.delete(t)
        elif action == "supprimer_blocage":
            i = db.session.get(Indisponibilite, entier(request.form.get("id")))
            if i and i.maison_id == m.id:
                db.session.delete(i)
        elif action == "ical_ajouter":
            url = (request.form.get("url") or "").strip()
            if url.lower().startswith(("http://", "https://")) and len(url) <= 600:
                ce = CalendrierExterne(maison=m, nom=(request.form.get("nom") or "Autre agence").strip()[:60] or "Autre agence", url=url)
                db.session.add(ce)
                db.session.commit()
                if synchroniser_calendrier(ce):
                    flash("Calendrier ajouté et synchronisé : %s." % ce.dernier_resultat, "ok")
                else:
                    flash("Calendrier ajouté mais impossible à lire pour l'instant. %s" % ce.dernier_resultat, "erreur")
            else:
                flash("Collez le lien iCal complet (il commence par https://).", "erreur")
        elif action == "ical_sync":
            ce = db.session.get(CalendrierExterne, entier(request.form.get("id")))
            if ce and ce.maison_id == m.id:
                flash(("Synchronisé : %s" if synchroniser_calendrier(ce) else "%s") % ce.dernier_resultat, "ok")
        elif action == "ical_supprimer":
            ce = db.session.get(CalendrierExterne, entier(request.form.get("id")))
            if ce and ce.maison_id == m.id:
                Indisponibilite.query.filter_by(maison_id=m.id, source="ical:%d" % ce.id).delete()
                db.session.delete(ce)
                flash("Calendrier retiré, ses dates sont libérées.", "ok")
        db.session.commit()
        return redirect(url_for("admin_calendrier", maison_id=m.id))
    reservations = sorted([r for r in m.reservations if r.statut in STATUTS_BLOQUANTS + ("en_attente",) and r.depart >= date.today()],
                          key=lambda r: r.arrivee)
    lien_export = racine_site() + url_for("ical_export", slug=m.slug, jeton=m.jeton_ical())
    return render_template("admin/calendrier.html", m=m, reservations=reservations, lien_export=lien_export,
                           externes=sorted(m.calendriers_externes, key=lambda c: c.id), aujourd_hui=date.today(),
                           tarifs=sorted(m.tarifs, key=lambda t: t.debut), blocages=sorted(m.indisponibilites, key=lambda i: i.debut))


# --- Reservations ------------------------------------------------------------

@app.route("/admin/reservations")
@connexion_requise
def admin_reservations():
    statut = request.args.get("statut", "")
    q = reservations_visibles()
    if statut in STATUTS:
        q = q.filter(Reservation.statut == statut)
    recherche = (request.args.get("q") or "").strip()
    if recherche:
        motif = "%" + recherche + "%"
        q = q.filter(or_(Reservation.nom.ilike(motif), Reservation.telephone.ilike(motif), Reservation.numero.ilike(motif)))
    filtre = request.args.get("filtre", "")
    if filtre == "a_verifier":
        q = q.filter(Reservation.statut == "confirmee", Reservation.paiement_declare_le.isnot(None))
    elif filtre == "a_rembourser":
        q = q.filter(Reservation.statut.in_(STATUTS_ANNULES), Reservation.rembourse_le.is_(None),
                     or_(Reservation.paiement_declare_le.isnot(None), Reservation.encaisse_le.isnot(None)))
    reservations = q.order_by(Reservation.cree_le.desc()).limit(300).all()
    if filtre == "a_rembourser":
        reservations = [r for r in reservations if r.a_rembourser]
    compteurs = {s: reservations_visibles().filter(Reservation.statut == s).count() for s in STATUTS}
    compteurs["a_verifier"] = reservations_visibles().filter(Reservation.statut == "confirmee", Reservation.paiement_declare_le.isnot(None)).count()
    compteurs["a_rembourser"] = len([r for r in reservations_visibles().filter(Reservation.statut.in_(STATUTS_ANNULES), Reservation.rembourse_le.is_(None),
                                                                           or_(Reservation.paiement_declare_le.isnot(None), Reservation.encaisse_le.isnot(None))).all() if r.a_rembourser])
    return render_template("admin/reservations.html", reservations=reservations, statut=statut, filtre=filtre, compteurs=compteurs, recherche=recherche)


def prevenir_client(r, motif=""):
    """Un message WhatsApp et, s'il a laisse une adresse, un e-mail au client a chaque etape, avec le lien de suivi."""
    try:
        prevenir_client_whatsapp(r, motif)
    except Exception:   # un message qui ne part pas ne doit jamais bloquer une reponse ou un paiement
        db.session.rollback()
        app.logger.exception("WhatsApp automatique au client : erreur inattendue pour %s", r.numero)
    if r.statut == "acompte" and not motif and not any(e.type == "whatsapp" and "coordonnées du client transmises." in (e.detail or "") for e in r.evenements):
        try:
            prevenir_hote_whatsapp(r)
        except Exception:
            db.session.rollback()
            app.logger.exception("WhatsApp automatique au proprietaire (paiement recu) : erreur inattendue pour %s", r.numero)
    if not r.email:
        return
    lg = r.langue if r.langue in LANGUES else "fr"
    lien = racine_site() + url_for("suivi", numero=r.numero)
    sujet = "%s %s - %s" % (traduire("statut_" + r.statut, lg), r.numero, r.maison.titre_l(lg))
    lignes = [traduire("mail_bonjour", lg) % r.nom, "", "%s : %s" % (r.maison.titre_l(lg), traduire("statut_" + r.statut, lg)),
              "%s -> %s" % (jour_court(r.arrivee), jour_court(r.depart))]
    if motif:
        lignes += ["", traduire("mail_" + motif, lg), traduire("mail_autres_maisons", lg) + " " + racine_site() + url_for("maisons", destination=r.maison.destination.cle if r.maison.destination else None, arrivee=r.arrivee.isoformat(), depart=r.depart.isoformat())]
    if r.statut == "confirmee":
        lignes += ["", traduire("mail_payer_avant", lg) % (r.a_payer, heure_tunis(r.limite_paiement()))]
        if g.parametres.rib:
            lignes.append("RIB : " + g.parametres.rib)
        if g.parametres.d17:
            lignes.append("D17 / Flouci : " + g.parametres.d17)
        lignes.append(traduire("mail_reference", lg) % r.numero)
    elif r.statut == "acompte":
        lignes += ["", traduire("mail_recu", lg) % r.solde_arrivee]
    lignes += ["", traduire("mail_suivi", lg) + " " + lien]
    envoyer_courriel(r.email, sujet, "\n".join(lignes))


@app.route("/admin/reservations/<int:reservation_id>/preuve")
@connexion_requise
def admin_preuve(reservation_id):
    r = db.session.get(Reservation, reservation_id) or abort(404)
    maison_visible_ou_404(r.maison_id)
    if not r.preuve:
        abort(404)
    persistance.rapatrier(os.path.join(app.config["DOSSIER_PREUVES"], r.preuve))
    return send_from_directory(app.config["DOSSIER_PREUVES"], r.preuve)


@app.route("/admin/reservations/<int:reservation_id>", methods=["GET", "POST"])
@connexion_requise
def admin_reservation(reservation_id):
    r = db.session.get(Reservation, reservation_id) or abort(404)
    maison_visible_ou_404(r.maison_id)
    if request.method == "POST":
        action = request.form.get("action")
        if action == "annulee_hote" and r.statut in STATUTS_BLOQUANTS + ("en_attente",):
            m_ = r.maison
            m_.annulations_hote = (m_.annulations_hote or 0) + 1
            avant = r.statut
            poser_statut(r, "annulee", par="hote")
            r.note_interne = ((r.note_interne or "") + "\nAnnulée par le propriétaire le %s (annulation n°%d de ce propriétaire)." % (jour_court(date.today()), m_.annulations_hote)).strip()
            retire = False
            if m_.annulations_hote >= 2 and m_.reservation_instantanee:
                m_.reservation_instantanee = False
                retire = True
            journaliser(r, "annulation", "Annulée au nom du propriétaire (statut précédent : %s ; annulation n°%d de ce propriétaire%s).%s"
                        % (traduire("statut_" + avant, "fr"), m_.annulations_hote, ", réservation instantanée retirée" if retire else "",
                           " Le client avait payé %d DT : à lui rembourser intégralement." % r.paye if r.paye else ""))
            db.session.commit()
            prevenir_client(r, motif="annulee_hote")
            flash("Réservation annulée par le propriétaire, le client est prévenu." + (" C'est sa 2e annulation : la réservation instantanée lui est retirée, ses prochaines demandes passeront par acceptation." if retire else ""), "ok")
        elif action in STATUTS:
            if action == "confirmee" and r.statut == "en_attente":
                ok, conflit = confirmer_demande(r, par="l'équipe")
                if ok:
                    prevenir_client(r)
                    flash("Demande confirmée. Le client reçoit les instructions de paiement.", "ok")
                else:
                    flash("Impossible : ces dates sont déjà prises (%s). Refusez la demande ou libérez les dates d'abord." % ", ".join(d.strftime("%d/%m") for d in conflit[:6]), "erreur")
            elif action in STATUTS_BLOQUANTS and r.statut not in STATUTS_BLOQUANTS and not r.maison.disponible(r.arrivee, r.depart):
                flash("Impossible : ces dates sont déjà prises par une autre réservation.", "erreur")
            else:
                ancien = r.statut
                poser_statut(r, action, par="equipe")
                if action == "confirmee" and not r.confirmee_le:
                    r.confirmee_le = datetime.utcnow()
                suite = ""
                if action in STATUTS_ANNULES and r.paye:
                    suite = " Le client avait %s %d DT : remboursement à traiter." % ("payé" if r.paiement_sur == "recu" else "déclaré avoir payé", r.paye)
                elif action == "acompte":
                    suite = " Paiement de %d DT constaté." % r.a_payer
                journaliser(r, "statut", "Statut « %s » → « %s ».%s" % (traduire("statut_" + ancien, "fr"), traduire("statut_" + action, "fr"), suite))
                db.session.commit()
                prevenir_client(r)
                flash("Statut mis à jour : %s." % traduire("statut_" + action, "fr"), "ok")
        elif action == "note":
            if (request.form.get("note_interne") or "").strip() != (r.note_interne or "").strip():
                journaliser(r, "note", "Note interne modifiée.")
            r.note_interne = (request.form.get("note_interne") or "").strip()
            flash("Note enregistrée.", "ok")
        elif action == "remboursement" and g.utilisateur.role == "admin":
            montant = entier(request.form.get("montant"), -1)
            if montant < 0 or montant > max(r.paye, r.a_payer):
                flash("Montant invalide : indiquez ce qui a été rendu au client (0 si l'acompte est conservé).", "erreur")
            else:
                quand = lire_date(request.form.get("date")) or date.today()
                r.rembourse_montant = montant
                r.rembourse_le = datetime.combine(quand, datetime.min.time())
                r.rembourse_reference = (request.form.get("reference") or "").strip()[:120]
                r.rembourse_note = (request.form.get("note") or "").strip()[:2000]
                r.modifie_le = datetime.utcnow()
                journaliser(r, "remboursement", ("Remboursement de %d DT au client le %s%s." % (montant, quand.strftime("%d/%m/%Y"), " (réf. " + r.rembourse_reference + ")" if r.rembourse_reference else "")
                                                  if montant else "Aucun remboursement : l'acompte est conservé (%s)." % (r.rembourse_note or "décision de l'équipe")))
                flash("Remboursement enregistré." if montant else "Noté : acompte conservé.", "ok")
        elif action == "remboursement_annuler" and g.utilisateur.role == "admin":
            r.rembourse_montant, r.rembourse_le, r.rembourse_reference = None, None, ""
            journaliser(r, "remboursement", "Remboursement annulé : la réservation repasse dans « à rembourser ».")
            flash("Remboursement annulé.", "ok")
        db.session.commit()
        return redirect(url_for("admin_reservation", reservation_id=r.id))
    texte = message_client(r)
    hote_wa = ""
    if r.statut in ("en_attente", "confirmee", "acompte"):   # la demande, puis la confirmation, puis les coordonnees du client
        hote_wa = lien_whatsapp(proprietaire_de(r.maison)["chiffres"] or g.parametres.whatsapp, message_hote(r))
    return render_template("admin/reservation.html", r=r, hote_wa=hote_wa, liens_hote=liens_decision(r) if r.statut == "en_attente" else None,
                           whatsapp=lien_whatsapp(r.telephone, texte), historique_wa=lien_whatsapp(r.telephone, texte_historique(r, r.langue)))


@app.route("/admin/reservations/nouvelle", methods=["GET", "POST"])
@connexion_requise
def admin_reservation_nouvelle():
    """Saisie d'une reservation prise par telephone ou au comptoir."""
    maisons = maisons_visibles().all()
    erreur = None
    if request.method == "POST":
        m = maison_visible_ou_404(entier(request.form.get("maison_id")))
        arrivee, depart = lire_date(request.form.get("arrivee")), lire_date(request.form.get("depart"))
        nom, tel = (request.form.get("nom") or "").strip(), (request.form.get("telephone") or "").strip()
        if not (arrivee and depart and depart > arrivee and nom and tel):
            erreur = "Dates, nom et téléphone sont obligatoires."
        elif not m.disponible(arrivee, depart):
            erreur = "Ces dates sont déjà prises."
        else:
            devis = m.devis(arrivee, depart, g.parametres.acompte_pct)
            total = entier(request.form.get("total"), devis["total"]) or devis["total"]
            # total saisi a la main : c'est ce que paie le client, la part du proprietaire s'en deduit
            part_hote = devis["part_hote"] if total == devis["total"] else part_hote_depuis(total)
            r = Reservation(numero=numero_demande(), maison=m, arrivee=arrivee, depart=depart, nom=nom, telephone=tel,
                            piece_identite=lire_piece_identite(request.form.get("piece_identite")),
                            email=(request.form.get("email") or "").strip(), voyageurs=entier(request.form.get("voyageurs"), 2),
                            statut=request.form.get("statut") if request.form.get("statut") in STATUTS else "confirmee",
                            total=total, acompte=int(round(total * g.parametres.acompte_pct / 100.0)), commission_pct=g.parametres.commission,
                            part_hote=part_hote,
                            note_interne=(request.form.get("note_interne") or "").strip(), langue="fr")
            db.session.add(r)
            if r.statut in ("acompte", "terminee"):
                r.encaisse_le = datetime.utcnow()
            journaliser(r, "creation", "Saisie à la main par l'équipe, statut « %s » (réservation reçue par téléphone, WhatsApp ou sur place)." % traduire("statut_" + r.statut, "fr"))
            db.session.commit()
            flash("Réservation créée.", "ok")
            return redirect(url_for("admin_reservation", reservation_id=r.id))
    return render_template("admin/reservation_nouvelle.html", maisons=maisons, erreur=erreur)


# --- Avis ----------------------------------------------------------------------

@app.route("/admin/avis", methods=["GET", "POST"])
@connexion_requise
@admin_requis
def admin_avis():
    if request.method == "POST":
        action = request.form.get("action")
        if action == "ajouter":
            m = db.session.get(Maison, entier(request.form.get("maison_id")))
            if m and request.form.get("auteur"):
                db.session.add(Avis(maison=m, auteur=request.form.get("auteur").strip(), ville=(request.form.get("ville") or "").strip(),
                                    periode=(request.form.get("periode") or "").strip(), note=max(1, min(10, entier(request.form.get("note"), 8))),
                                    texte=(request.form.get("texte") or "").strip(), approuve=True, verifie=bool(request.form.get("verifie"))))
        else:
            a = db.session.get(Avis, entier(request.form.get("id")))
            if a:
                if action == "approuver":
                    a.approuve = True
                elif action == "masquer":
                    a.approuve = False
                elif action == "supprimer":
                    db.session.delete(a)
        db.session.commit()
        return redirect(url_for("admin_avis"))
    avis = Avis.query.order_by(Avis.approuve, Avis.cree_le.desc()).all()
    return render_template("admin/avis.html", avis=avis, maisons=Maison.query.order_by(Maison.titre).all())


@app.route("/maison/<slug>/avis", methods=["POST"])
def deposer_avis(slug):
    """Un voyageur laisse un avis ; il est publie apres relecture."""
    m = Maison.query.filter_by(slug=slug, actif=True).first_or_404()
    auteur = (request.form.get("auteur") or "").strip()
    texte = (request.form.get("texte") or "").strip()
    if auteur and texte:
        # Un numero de demande qui correspond a un sejour deja effectue dans cette maison => « sejour verifie »
        sejour = None
        numero = (request.form.get("numero") or "").strip().upper()
        if numero:
            r = Reservation.query.filter_by(numero=numero, maison_id=m.id).first()
            if r and r.statut in ("confirmee", "acompte", "terminee") and r.depart <= date.today() and not Avis.query.filter_by(reservation_id=r.id).first():
                sejour = r
        a = Avis(maison_id=m.id, auteur=auteur[:120], ville=(request.form.get("ville") or "").strip()[:120],
                 periode=sejour.depart.strftime("%Y-%m") if sejour else date.today().strftime("%Y-%m"),
                 note=max(1, min(10, entier(request.form.get("note"), 8))), texte=texte[:2000], approuve=False,
                 verifie=sejour is not None, reservation_id=sejour.id if sejour else None)
        for c in CRITERES_AVIS:
            n = entier(request.form.get("note_" + c), 0)
            if 1 <= n <= 10:
                setattr(a, "note_" + c, n)
        db.session.add(a)
        db.session.commit()
        flash({"fr": "Merci ! Votre avis sera publié après relecture.", "ar": "شكراً! سيُنشر تقييمك بعد المراجعة.",
               "en": "Thank you! Your review will appear after moderation."}[g.langue], "ok")
    return redirect(url_for("fiche", slug=m.slug) + "#avis")


# --- Experiences et quartiers ------------------------------------------------

@app.route("/admin/adresses", methods=["GET", "POST"])
@connexion_requise
@admin_requis
def admin_adresses():
    """Les bonnes adresses d'une ville : import OpenStreetMap, tri par l'equipe, ajout a la main."""
    destinations_toutes = Destination.query.order_by(Destination.ordre).all()
    cle = request.values.get("destination") or (destinations_toutes[0].cle if destinations_toutes else "")
    d = Destination.query.filter_by(cle=cle).first() or abort(404)
    if request.method == "POST":
        f = request.form
        action = f.get("action")
        if action == "importer":
            try:
                n = importer_adresses(d)
                flash("%d adresse(s) ajoutée(s) depuis OpenStreetMap pour %s." % (n, d.nom), "ok")
            except Exception:
                flash("OpenStreetMap n'a pas répondu, réessayez dans une minute.", "erreur")
        elif action in ("masquer", "afficher", "supprimer", "monter"):
            a = db.session.get(Adresse, entier(f.get("id")))
            if a and a.destination_id == d.id:
                if action == "supprimer":
                    db.session.delete(a)
                elif action == "monter":
                    a.ordre, a.source = -1, "equipe"
                else:
                    a.actif = action == "afficher"
                db.session.commit()
        elif action == "ajouter":
            coords = coordonnees_depuis_texte((f.get("lien") or "").strip()[:2000])
            if not coords and f.get("lien", "").lower().startswith("http"):
                coords = coordonnees_depuis_texte(resoudre_lien_court(f.get("lien").strip()))
            nom = (f.get("nom") or "").strip()[:160]
            if nom and coords:
                db.session.add(Adresse(destination_id=d.id, categorie=f.get("categorie") if f.get("categorie") in CATEGORIES_ADRESSES else "restaurant",
                                       nom=nom, nom_ar=(f.get("nom_ar") or "").strip()[:160], nom_en=(f.get("nom_en") or "").strip()[:160],
                                       detail=(f.get("detail") or "").strip()[:160], lat=coords[0], lng=coords[1],
                                       telephone=(f.get("telephone") or "").strip()[:40], site_web=(f.get("site_web") or "").strip()[:200],
                                       source="equipe", ordre=-1))
                db.session.commit()
                flash("Adresse ajoutée.", "ok")
            else:
                flash("Il faut un nom et un lien Google Maps (ou des coordonnées) pour situer l'adresse.", "erreur")
        return redirect(url_for("admin_adresses", destination=d.cle))
    par_cat = {c: sorted([a for a in d.adresses if a.categorie == c], key=lambda a: (a.source != "equipe", a.ordre, -(a.score or 0))) for c in CATEGORIES_ADRESSES}
    return render_template("admin/adresses.html", d=d, destinations_toutes=destinations_toutes, par_cat=par_cat, CATEGORIES_ADRESSES=CATEGORIES_ADRESSES)


@app.route("/admin/experiences", methods=["GET", "POST"])
@connexion_requise
@admin_requis
def admin_experiences():
    if request.method == "POST":
        f = request.form
        e = db.session.get(Experience, entier(f.get("id"))) if f.get("id") else None
        if f.get("action") == "supprimer" and e:
            db.session.delete(e)
        else:
            if e is None:
                e = Experience(cle=slugifier(f.get("cle") or f.get("titre")))
                db.session.add(e)
            for champ in ("titre", "titre_ar", "titre_en", "categorie", "duree", "prix", "texte", "texte_ar", "texte_en", "quartier_cle"):
                setattr(e, champ, (f.get(champ) or "").strip())
            e.ordre = entier(f.get("ordre"), 0)
            e.actif = bool(f.get("actif"))
            e.destination_id = entier(f.get("destination_id"), None) or None
            if e.quartier_cle and not e.destination_id:
                q = Quartier.query.filter_by(cle=e.quartier_cle).first()
                e.destination_id = q.destination_id if q else None
            if not e.destination_id and destination_defaut():
                e.destination_id = destination_defaut().id
            try:
                e.lat, e.lng = float(f.get("lat") or (e.destination.lat if e.destination else 36.8)), float(f.get("lng") or (e.destination.lng if e.destination else 10.2))
            except ValueError:
                pass
        db.session.commit()
        return redirect(url_for("admin_experiences"))
    return render_template("admin/experiences.html", experiences=Experience.query.order_by(Experience.ordre).all(),
                           quartiers=Quartier.query.order_by(Quartier.ordre).all(), destinations_toutes=Destination.query.order_by(Destination.ordre).all(),
                           edition=db.session.get(Experience, entier(request.args.get("id"))) if request.args.get("id") else None)


@app.route("/admin/destinations", methods=["GET", "POST"])
@connexion_requise
@admin_requis
def admin_destinations():
    if request.method == "POST":
        f = request.form
        d = db.session.get(Destination, entier(f.get("id"))) if f.get("id") else None
        if f.get("action") == "supprimer" and d:
            if d.maisons or d.quartiers:
                flash("Cette destination a encore des maisons ou des quartiers : déplacez-les d'abord.", "erreur")
            else:
                Experience.query.filter_by(destination_id=d.id).update({"destination_id": None})
                db.session.delete(d)
                db.session.commit()
                flash("Destination supprimée.", "ok")
            return redirect(url_for("admin_destinations"))
        if d is None:
            cle = slugifier(f.get("cle") or f.get("nom") or "")
            if not cle or Destination.query.filter_by(cle=cle).first():
                flash("Il faut un nom, et il doit être nouveau.", "erreur")
                return redirect(url_for("admin_destinations"))
            d = Destination(cle=cle, nom=(f.get("nom") or "Destination").strip())
            db.session.add(d)
        for champ in ("nom", "nom_ar", "nom_en", "region", "region_ar", "region_en", "accroche", "accroche_ar", "accroche_en",
                      "texte", "texte_ar", "texte_en", "legende", "legende_ar", "legende_en", "repere_nom"):
            setattr(d, champ, (f.get(champ) or "").strip())
        d.nom = d.nom or "Destination"
        for champ in ("zoom", "rayon_km", "ordre"):
            setattr(d, champ, entier(f.get(champ), getattr(d, champ) or 0))
        d.zoom = max(9, min(17, d.zoom or 13))
        d.rayon_km = max(3, min(80, d.rayon_km or 15))
        try:
            d.lat, d.lng = float(f.get("lat") or d.lat), float(f.get("lng") or d.lng)
            d.repere_lat = float(f.get("repere_lat")) if f.get("repere_lat") else None
            d.repere_lng = float(f.get("repere_lng")) if f.get("repere_lng") else None
        except ValueError:
            flash("Latitude ou longitude illisible.", "erreur")
        d.active = bool(f.get("active"))
        d.bientot = bool(f.get("bientot"))
        for champ in ("photo", "photo_soir", "photo_nuit"):
            fichier = request.files.get(champ)
            if fichier and fichier.filename:
                ext = os.path.splitext(fichier.filename)[1].lower()
                if ext in (".jpg", ".jpeg", ".png", ".webp"):
                    dossier = os.path.join(app.static_folder, "img", "destinations")
                    os.makedirs(dossier, exist_ok=True)
                    nom = "%s-%s-%s%s" % (d.cle, champ, uuid.uuid4().hex[:6], ext)
                    fichier.save(os.path.join(dossier, nom))
                    persistance.garder(os.path.join(dossier, nom))
                    setattr(d, champ, nom)
            elif f.get(champ + "_chemin") is not None:
                setattr(d, champ, (f.get(champ + "_chemin") or "").strip()[:200])
        if "v1_titre" in f:  # le formulaire complet ; un envoi partiel ne vide pas la vitrine
            vitrine = []
            for i in range(1, 4):
                carte = {k: (f.get("v%d_%s" % (i, k)) or "").strip() for k in ("titre", "titre_ar", "titre_en", "texte", "texte_ar", "texte_en", "lien", "lien_ar", "lien_en", "photo", "cible")}
                if carte["titre"]:
                    vitrine.append(carte)
            d.vitrine_json = json.dumps(vitrine, ensure_ascii=False)
        db.session.commit()
        flash("Destination enregistrée.", "ok")
        return redirect(url_for("admin_destinations", id=d.id))
    toutes = Destination.query.order_by(Destination.ordre).all()
    edition = db.session.get(Destination, entier(request.args.get("id"))) if request.args.get("id") else None
    return render_template("admin/destinations.html", destinations_toutes=toutes, edition=edition,
                           cibles=["", "passeport"] + ["ambiance:" + a for a in donnees.AMBIANCES] + ["quartier:" + q.cle for q in (edition.quartiers if edition else [])])


@app.route("/admin/quartiers", methods=["GET", "POST"])
@connexion_requise
@admin_requis
def admin_quartiers():
    if request.method == "POST":
        f = request.form
        q = db.session.get(Quartier, entier(f.get("id"))) if f.get("id") else None
        if q is None:
            q = Quartier(cle=slugifier(f.get("cle") or f.get("nom")), nom=(f.get("nom") or "Quartier").strip())
            db.session.add(q)
        for champ in ("nom", "nom_ar", "nom_en", "description"):
            setattr(q, champ, (f.get(champ) or "").strip())
        q.cote_x, q.cote_y, q.ordre = entier(f.get("cote_x"), 500), entier(f.get("cote_y"), 300), entier(f.get("ordre"), 0)
        q.destination_id = entier(f.get("destination_id"), None) or (destination_defaut().id if destination_defaut() else None)
        try:
            q.lat, q.lng = float(f.get("lat") or (q.destination.lat if q.destination else 36.8)), float(f.get("lng") or (q.destination.lng if q.destination else 10.2))
        except ValueError:
            pass
        db.session.commit()
        return redirect(url_for("admin_quartiers"))
    return render_template("admin/quartiers.html", quartiers=Quartier.query.order_by(Quartier.ordre).all(),
                           destinations_toutes=Destination.query.order_by(Destination.ordre).all(), maisons=Maison.query.all())


# --- Demandes de proprietaires, utilisateurs, parametres --------------------

@app.route("/admin/proprietaires", methods=["GET", "POST"])
@connexion_requise
@admin_requis
def admin_demandes_proprio():
    if request.method == "POST":
        d = db.session.get(DemandeProprietaire, entier(request.form.get("id")))
        if d:
            d.traite = request.form.get("action") == "traiter"
            db.session.commit()
        return redirect(url_for("admin_demandes_proprio"))
    return render_template("admin/demandes_proprio.html",
                           demandes=DemandeProprietaire.query.order_by(DemandeProprietaire.traite, DemandeProprietaire.cree_le.desc()).all())


@app.route("/admin/annonces", methods=["GET", "POST"])
@connexion_requise
@admin_requis
def admin_annonces():
    """Les annonces envoyees par les hotes : on publie, ou on refuse avec un mot d'explication."""
    if request.method == "POST":
        m = db.session.get(Maison, entier(request.form.get("id")))
        action = request.form.get("action")
        if m and action in ("publier", "refuser"):
            m.note_admin = (request.form.get("note_admin") or "").strip()[:2000]
            if action == "publier":
                m.statut, m.actif = "publiee", True
                if not m.visitee_le:
                    m.visitee_le = date.today()
            else:
                m.statut, m.actif = "refusee", False
            db.session.commit()
            if m.utilisateur and m.utilisateur.email:
                if action == "publier":
                    envoyer_courriel(m.utilisateur.email, "Votre annonce est en ligne : " + m.titre,
                                     "Bonne nouvelle, votre maison est publiée :\n%s\n\n%s" % (
                                         racine_site() + url_for("fiche", slug=m.slug), m.note_admin))
                else:
                    envoyer_courriel(m.utilisateur.email, "Votre annonce demande quelques retouches : " + m.titre,
                                     "%s\n\nModifiez-la ici : %s" % (m.note_admin, racine_site() + url_for("hote_espace")))
        return redirect(url_for("admin_annonces"))
    annonces = Maison.query.filter(Maison.statut != "publiee").order_by(
        (Maison.statut == "en_validation").desc(), Maison.cree_le.desc()).all()
    return render_template("admin/annonces.html", annonces=annonces, manques_annonce=manques_annonce)


@app.route("/admin/utilisateurs", methods=["GET", "POST"])
@connexion_requise
@admin_requis
def admin_utilisateurs():
    erreur = None
    if request.method == "POST":
        f = request.form
        # Chaque ligne envoie « modifier » par defaut ; un bouton (lien, suppression) ajoute sa propre action : c'est la derniere qui compte.
        action = (f.getlist("action") or [""])[-1]
        u = db.session.get(Utilisateur, entier(f.get("id"))) if f.get("id") else None
        if action == "lien_reinit" and u:
            # Un lien a usage unique que l'equipe envoie elle-meme (WhatsApp, e-mail) a qui a oublie son mot de passe
            return render_template("admin/utilisateurs.html", utilisateurs=liste_comptes(), erreur=None,
                                   reinit=u, reinit_lien=lien_reinit(u), reinit_message=message_reinit(u))
        if action == "supprimer" and u and u.id != g.utilisateur.id:
            for m in u.maisons:
                m.utilisateur_id = None
            db.session.delete(u)
        elif action in ("creer", "modifier"):
            email = (f.get("email") or "").strip().lower()
            telephone = normaliser_telephone(f.get("telephone"))
            if not email and not telephone:
                erreur = "Indiquez un e-mail ou un numéro de téléphone."
            elif email and "@" not in email:
                erreur = "Cet e-mail ne semble pas valide."
            elif telephone and not telephone_valide(telephone):
                erreur = "Ce numéro de téléphone ne semble pas valide."
            else:
                autre_id = u.id if u else -1
                if email and Utilisateur.query.filter(func.lower(Utilisateur.email) == email, Utilisateur.id != autre_id).first():
                    erreur = "Cet e-mail existe déjà."
                elif telephone and Utilisateur.query.filter(Utilisateur.telephone == telephone, Utilisateur.id != autre_id).first():
                    erreur = "Ce numéro est déjà utilisé par un autre compte."
                elif u is None:
                    if len(f.get("mot_de_passe") or "") < 8:
                        erreur = "Mot de passe : 8 caractères minimum."
                    else:
                        u = Utilisateur(email=email or None, mot_de_passe=generate_password_hash(f.get("mot_de_passe")))
                        db.session.add(u)
                if u and not erreur:
                    u.email, u.telephone, u.nom = (email or None), telephone, (f.get("nom") or "").strip()
                    u.role = "proprietaire" if f.get("role") == "proprietaire" else "admin"
                    u.actif = bool(f.get("actif")) or u.id == g.utilisateur.id
                    if f.get("mot_de_passe") and len(f.get("mot_de_passe")) >= 8:
                        u.mot_de_passe = generate_password_hash(f.get("mot_de_passe"))
                        u.reinit_demandee_le = None
        if not erreur:
            db.session.commit()
            return redirect(url_for("admin_utilisateurs"))
    return render_template("admin/utilisateurs.html", utilisateurs=liste_comptes(), erreur=erreur)


def liste_comptes():
    """Les comptes, ceux qui attendent un lien « mot de passe oublie » en premier."""
    comptes = Utilisateur.query.order_by(Utilisateur.role, Utilisateur.nom).all()
    return sorted(comptes, key=lambda u: 0 if u.reinit_demandee_le else 1)


@app.route("/admin/parametres", methods=["GET", "POST"])
@connexion_requise
def admin_parametres():
    p = g.parametres
    erreur = None
    if request.method == "POST":
        if request.form.get("action") == "mot_de_passe":
            u = g.utilisateur
            if not u.verifier(request.form.get("actuel")):
                erreur = "Mot de passe actuel incorrect."
            elif len(request.form.get("nouveau") or "") < 8:
                erreur = "Le nouveau mot de passe doit faire 8 caractères au moins."
            elif request.form.get("nouveau") != request.form.get("confirmation"):
                erreur = "Les deux saisies ne correspondent pas."
            else:
                u.mot_de_passe = generate_password_hash(request.form.get("nouveau"))
                db.session.commit()
                flash("Mot de passe modifié.", "ok")
                return redirect(url_for("admin_parametres"))
        elif request.form.get("action") == "relier_telegram" and g.utilisateur.role == "admin":
            relie, detail = relier_telegram(p)
            if relie:
                envoyer_telegram("✅ %s est relié à ce Telegram. Vous recevrez ici chaque demande de réservation et chaque étape de son suivi."
                                 % p.nom_site, racine_site() + url_for("admin_reservations"), "Voir les réservations", p=p)
                flash("Telegram est relié%s. Un message de bienvenue vient de partir." % (" à " + detail if detail else ""), "ok")
            else:
                flash("Telegram n'est pas encore relié : %s." % detail, "erreur")
            return redirect(url_for("admin_parametres") + "#telegram")
        elif request.form.get("action") == "essai_telegram" and g.utilisateur.role == "admin":
            essai_ok, detail = envoyer_telegram("\n".join([
                "🔔 Essai : vos alertes Telegram fonctionnent", "🧾 Demande DK-ESSAI", "🏠 Maison d'essai",
                "📅 Du %s au %s" % (jour_court(date.today() + timedelta(days=30)), jour_court(date.today() + timedelta(days=33))),
                "👤 Client : Client d'essai, tél. +216 00 000 000", "💰 À régler par le client : 100 DT"]),
                racine_site() + url_for("admin_reservations"), "Voir les réservations", p=p)
            flash("Alerte d'essai envoyée sur Telegram." if essai_ok else "L'alerte d'essai n'est pas partie : %s." % detail, "ok" if essai_ok else "erreur")
            return redirect(url_for("admin_parametres") + "#telegram")
        elif request.form.get("action") == "essai_alerte" and g.utilisateur.role == "admin":
            if not alerte_equipe_reglee(p):
                flash("Indiquez d'abord un numéro d'alerte différent du numéro WhatsApp du site, puis enregistrez.", "erreur")
            else:
                essai_ok, detail = envoyer_modele_whatsapp(p.alerte_whatsapp, MODELE_WA_ALERTE_EQUIPE, [
                    ("evenement", "Essai : vos alertes WhatsApp fonctionnent"), ("numero", "DK-ESSAI"), ("maison", "Maison d'essai"),
                    ("arrivee", jour_court(date.today() + timedelta(days=30))), ("depart", jour_court(date.today() + timedelta(days=33))),
                    ("client", "Client d'essai"), ("telephone", "+216 00 000 000"), ("montant", 100)], boutons=["reservations"], p=p)
                if essai_ok:
                    flash("Alerte d'essai envoyée. Elle arrive sur WhatsApp en quelques secondes.", "ok")
                else:
                    flash("L'alerte d'essai n'est pas partie : %s" % detail, "erreur")
            return redirect(url_for("admin_parametres") + "#whatsapp-auto")
        elif request.form.get("action") == "essai_whatsapp" and g.utilisateur.role == "admin":
            # Un message d'essai, avec des valeurs d'exemple, pour verifier la cle et le modele
            essai_ok, detail = envoyer_modele_whatsapp(request.form.get("numero") or "", MODELE_WA_CONFIRMEE, [
                ("maison", "Maison d'essai"), ("arrivee", jour_court(date.today() + timedelta(days=30))),
                ("depart", jour_court(date.today() + timedelta(days=33))), ("nuits", 3), ("voyageurs", 4),
                ("part", 600), ("client", "Client d'essai"), ("telephone", p.telephone or "+216 00 000 000")], p=p)
            if essai_ok:
                flash("Message d'essai envoyé. Il arrive sur WhatsApp en quelques secondes.", "ok")
            else:
                flash("Le message d'essai n'est pas parti : %s" % detail, "erreur")
            return redirect(url_for("admin_parametres") + "#whatsapp-auto")
        elif request.form.get("action") == "essai_courriel" and g.utilisateur.role == "admin":
            vers = p.notification_email or p.email
            essai_ok, detail = envoyer_courriel_detail(vers, "Essai : les e-mails de %s fonctionnent" % (p.nom_site or "Ikrilidar"),
                                                       "Ceci est un e-mail d'essai envoyé depuis les réglages du site.\n"
                                                       "Vous recevrez ici chaque nouvelle demande de réservation, avec le lien pour la suivre.", p=p)
            if essai_ok:
                flash("E-mail d'essai envoyé à %s. Regardez aussi dans les courriers indésirables." % vers, "ok")
            else:
                flash("L'e-mail d'essai n'est pas parti : %s." % detail, "erreur")
            return redirect(url_for("admin_parametres") + "#courriel")
        elif g.utilisateur.role == "admin":
            for champ in ("nom_site", "sous_titre", "sous_titre_ar", "url_site", "whatsapp", "telephone", "email", "adresse", "instagram", "facebook", "rib", "d17",
                          "notification_email", "google_analytics_id", "pixel_meta_id", "paiement_cle", "paiement_wallet",
                          "facebook_app_id", "google_client_id", "kapso_numero_id", "alerte_whatsapp"):
                setattr(p, champ, (request.form.get(champ) or "").strip())
            for champ in ("facebook_app_secret", "google_client_secret", "kapso_cle"):  # jamais reaffiches : une case vide garde le secret en place
                if (request.form.get(champ) or "").strip():
                    setattr(p, champ, request.form.get(champ).strip())
            # On retrouve le jeton meme si tout le message de BotFather a ete colle
            colle = (request.form.get("telegram_jeton") or "").strip()
            trouve = re.search(r"\d{5,15}:[A-Za-z0-9_-]{20,80}", colle)
            jeton_telegram = trouve.group(0) if trouve else re.sub(r"\s+", "", colle)
            suite_telegram = ""
            if jeton_telegram and jeton_telegram != p.telegram_jeton:   # un autre robot : la conversation est a relier de nouveau
                ok_robot, robot = appel_telegram("getMe", jeton=jeton_telegram)
                if ok_robot:   # un jeton que Telegram ne reconnait pas n'est pas garde
                    p.telegram_jeton, p.telegram_chat_id, p.telegram_contact = jeton_telegram, "", ""
                    p.telegram_robot = (robot or {}).get("username") or ""
                    suite_telegram = "Jeton Telegram enregistré. Dernière étape : dans Telegram, envoyez le code %s à %s, puis appuyez ici sur « Relier mon Telegram »." % (
                        code_liaison_telegram(jeton_telegram), "@" + p.telegram_robot if p.telegram_robot else "votre robot")
                else:
                    suite_telegram = "erreur"
                    flash("Telegram : %s. Le jeton n'a pas été enregistré : recopiez-le depuis BotFather." % robot, "erreur")
            if request.form.get("telegram_oublier"):
                p.telegram_jeton, p.telegram_chat_id, p.telegram_robot, p.telegram_contact = "", "", "", ""
            p.paiement_fournisseur = request.form.get("paiement_fournisseur") if request.form.get("paiement_fournisseur") in FOURNISSEURS_PAIEMENT else ""
            p.paiement_test = bool(request.form.get("paiement_test"))
            p.facebook_public = bool(request.form.get("facebook_public"))
            p.whatsapp_manuel = bool(request.form.get("whatsapp_manuel"))
            p.courriel_utilisateur = (request.form.get("courriel_utilisateur") or "").strip()
            p.courriel_hote = (request.form.get("courriel_hote") or "").strip() or "smtp.gmail.com"
            p.courriel_port = max(1, min(65535, entier(request.form.get("courriel_port"), 587)))
            if (request.form.get("courriel_mot_de_passe") or "").strip():   # Google l'affiche par groupes de 4 lettres : on retire les espaces
                p.courriel_mot_de_passe = re.sub(r"\s+", "", request.form.get("courriel_mot_de_passe"))
            p.commission = max(0, min(100, entier(request.form.get("commission"), 10)))
            p.acompte_pct = max(0, min(100, entier(request.form.get("acompte_pct"), 30)))
            p.annulation_jours = max(0, min(90, entier(request.form.get("annulation_jours"), 7)))
            p.delai_paiement_h = max(1, min(240, entier(request.form.get("delai_paiement_h"), 48)))
            p.delai_reponse_h = max(1, min(168, entier(request.form.get("delai_reponse_h"), 24)))
            p.rappel_hote_min = max(0, min(720, entier(request.form.get("rappel_hote_min"), 5)))
            p.delai_instantane_min = max(5, min(1440, entier(request.form.get("delai_instantane_min"), 10)))
            p.frais_annee_pct = max(0, min(200, entier(request.form.get("frais_annee_pct"), 50)))
            db.session.commit()
            if suite_telegram:   # on reste sur la partie Telegram, ou se trouve la suite
                if suite_telegram != "erreur":
                    flash(suite_telegram, "ok")
                return redirect(url_for("admin_parametres") + "#telegram")
            flash("Paramètres enregistrés.", "ok")
            return redirect(url_for("admin_parametres"))
    return render_template("admin/parametres.html", p=p, erreur=erreur, racine=racine_site(), FOURNISSEURS_CONNEXION=FOURNISSEURS_CONNEXION,
                           courriel_actif=courriel_actif(p), alerte_reglee=alerte_equipe_reglee(p), telegram_regle=telegram_regle(p),
                           code_telegram=code_liaison_telegram(p.telegram_jeton) if p.telegram_jeton else "", whatsapp_auto=whatsapp_auto_actif(p), modeles_wa=(MODELE_WA_ANNEE_DEMANDE, MODELE_WA_ANNEE_CONFIRMEE, MODELE_WA_ANNEE_PAIEMENT_HOTE, MODELE_WA_ANNEE_CLIENT_ACCEPTEE, MODELE_WA_ANNEE_CLIENT_PAIEMENT, MODELE_WA_DEMANDE, MODELE_WA_CONFIRMEE, MODELE_WA_PAIEMENT_HOTE, MODELE_WA_CLIENT_ACCEPTEE, MODELE_WA_CLIENT_PAIEMENT, MODELE_WA_CLIENT_NON_RETENUE, MODELE_WA_ALERTE_EQUIPE))


def cle_proprietaire(m):
    """Un proprietaire = un compte hote s'il y en a un, sinon le nom saisi sur la maison."""
    if m.utilisateur_id:
        return "u%d" % m.utilisateur_id
    return "n:" + (m.proprietaire or "?")


def nom_proprietaire(m):
    if m.utilisateur_id and m.utilisateur:
        return m.utilisateur.libelle
    return m.proprietaire or "Propriétaire non renseigné"


@app.route("/admin/versements")
@connexion_requise
def admin_versements():
    """Ce que la plateforme doit reverser aux proprietaires, sejour par sejour, et par proprietaire."""
    vue = request.args.get("vue", "a_verser")
    if vue not in ("a_verser", "verse", "a_venir", "proprietaires"):
        vue = "a_verser"
    toutes = (reservations_visibles().filter(Reservation.statut.in_(("confirmee", "acompte", "terminee")))
              .order_by(Reservation.arrivee.desc()).all())
    par_etat = {"a_verser": [], "verse": [], "a_venir": []}
    for r in toutes:
        e = r.versement_etat
        if e in par_etat:
            par_etat[e].append(r)
    par_etat["a_verser"].sort(key=lambda r: r.arrivee)
    par_etat["a_venir"].sort(key=lambda r: r.arrivee)
    par_etat["verse"].sort(key=lambda r: r.versement_le, reverse=True)
    debut_mois = date.today().replace(day=1)
    totaux = {
        "a_verser": sum(r.du_proprietaire for r in par_etat["a_verser"]),
        "verse_mois": sum(r.versement_montant or 0 for r in par_etat["verse"] if r.versement_le and r.versement_le.date() >= debut_mois),
        "commission_mois": sum(r.commission_montant for r in toutes if r.encaisse and r.arrivee >= debut_mois),
        "a_venir": sum(r.du_proprietaire for r in par_etat["a_venir"] if r.encaisse),
    }
    groupes = {}
    for r in par_etat["a_verser"]:
        cle = cle_proprietaire(r.maison)
        grp = groupes.setdefault(cle, {"cle": cle, "nom": nom_proprietaire(r.maison), "whatsapp": r.maison.proprietaire_whatsapp,
                                       "telephone": r.maison.utilisateur.telephone if r.maison.utilisateur_id and r.maison.utilisateur else "",
                                       "lignes": [], "total": 0})
        grp["lignes"].append(r)
        grp["total"] += r.du_proprietaire
    groupes = sorted(groupes.values(), key=lambda x: -x["total"])
    return render_template("admin/versements.html", vue=vue, lignes=par_etat.get(vue, []), compteurs={k: len(v) for k, v in par_etat.items()},
                           totaux=totaux, groupes=groupes, aujourd_hui=date.today())


@app.route("/admin/versements/<int:reservation_id>", methods=["POST"])
@admin_requis
def admin_versement(reservation_id):
    r = db.session.get(Reservation, reservation_id) or abort(404)
    action = request.form.get("action")
    if action == "annuler":
        r.versement_montant = None
        r.versement_le = None
        r.versement_reference = ""
        journaliser(r, "versement", "Versement au propriétaire annulé : le séjour repasse dans « à verser ».")
        flash("Versement annulé, le séjour repasse dans « à verser ».", "ok")
    else:
        if r.commission_pct is None:
            r.commission_pct = g.parametres.commission
        r.versement_montant = entier(request.form.get("montant"), r.du_proprietaire)
        quand = lire_date(request.form.get("date")) or date.today()
        r.versement_le = datetime.combine(quand, datetime.min.time())
        r.versement_reference = (request.form.get("reference") or "").strip()[:120]
        r.versement_note = (request.form.get("note") or "").strip()[:2000]
        journaliser(r, "versement", "Versement de %d DT au propriétaire le %s%s." % (r.versement_montant or 0, quand.strftime("%d/%m/%Y"), " (réf. " + r.versement_reference + ")" if r.versement_reference else ""))
        flash("Versement enregistré pour %s." % r.numero, "ok")
    r.modifie_le = datetime.utcnow()
    db.session.commit()
    return redirect(request.form.get("retour") or url_for("admin_versements"))


@app.route("/admin/versements/proprietaire", methods=["POST"])
@admin_requis
def admin_versement_groupe():
    """Un seul virement pour tous les sejours a verser d'un proprietaire."""
    cle = request.form.get("cle") or ""
    reference = (request.form.get("reference") or "").strip()[:120]
    quand = lire_date(request.form.get("date")) or date.today()
    n = 0
    for r in Reservation.query.filter(Reservation.statut.in_(("acompte", "terminee")), Reservation.versement_le.is_(None)).all():
        if cle_proprietaire(r.maison) == cle and r.versement_etat == "a_verser":
            if r.commission_pct is None:
                r.commission_pct = g.parametres.commission
            r.versement_montant = r.du_proprietaire
            r.versement_le = datetime.combine(quand, datetime.min.time())
            r.versement_reference = reference
            r.modifie_le = datetime.utcnow()
            journaliser(r, "versement", "Versement groupé de %d DT au propriétaire le %s%s." % (r.versement_montant or 0, quand.strftime("%d/%m/%Y"), " (réf. " + reference + ")" if reference else ""))
            n += 1
    db.session.commit()
    flash("%d séjour(s) marqué(s) versés." % n, "ok")
    return redirect(url_for("admin_versements", vue="verse"))


@app.route("/admin/versements/releve.csv")
@connexion_requise
def admin_versements_csv():
    import csv
    import io
    tampon = io.StringIO()
    w = csv.writer(tampon, delimiter=";")
    w.writerow(["Numéro", "Maison", "Propriétaire", "Arrivée", "Départ", "Total DT", "Encaissé DT", "Commission %", "Commission DT",
                "Dû au propriétaire DT", "Versé DT", "Versé le", "Référence"])
    for r in reservations_visibles().filter(Reservation.statut.in_(("acompte", "terminee"))).order_by(Reservation.arrivee).all():
        w.writerow([r.numero, r.maison.titre, nom_proprietaire(r.maison), r.arrivee, r.depart, r.total, r.encaisse, r.taux_commission,
                    r.commission_montant, r.du_proprietaire, r.versement_montant or "", r.versement_le.date() if r.versement_le else "",
                    r.versement_reference])
    return Response("\ufeff" + tampon.getvalue(), mimetype="text/csv; charset=utf-8",
                    headers={"Content-Disposition": "attachment; filename=versements.csv"})


@app.route("/admin/export/reservations.csv")
@connexion_requise
def admin_export_csv():
    import csv
    import io
    tampon = io.StringIO()
    w = csv.writer(tampon, delimiter=";")
    w.writerow(["Numéro", "Maison", "Arrivée", "Départ", "Nuits", "Voyageurs", "Nom", "Téléphone", "Pièce d'identité", "E-mail", "Total DT", "Acompte DT", "Statut", "Créée le"])
    for r in reservations_visibles().order_by(Reservation.arrivee.desc()).all():
        visible = voit_contact_client(r)
        w.writerow([r.numero, r.maison.titre, r.arrivee, r.depart, r.nuits, r.voyageurs, r.nom if visible else prenom_client(r),
                    r.telephone if visible else "", (r.piece_identite or "") if visible else "", r.email if visible else "",
                    r.total, r.acompte, r.statut, r.cree_le.strftime("%Y-%m-%d %H:%M")])
    return Response("\ufeff" + tampon.getvalue(), mimetype="text/csv",
                    headers={"Content-Disposition": "attachment; filename=reservations.csv"})


@app.errorhandler(413)
def trop_lourd(e):
    """Envoi trop lourd (photos ou video) : un message clair plutot qu'une page d'erreur technique."""
    message = traduire("envoi_trop_lourd", getattr(g, "langue", None) or LANGUE_DEFAUT)
    if request.path.endswith("/photo"):
        return jsonify(ok=False, erreur="lourd", message=message), 413
    return Response("<!doctype html><meta charset='utf-8'><meta name='viewport' content='width=device-width, initial-scale=1'>"
                    "<body style='font-family: system-ui, sans-serif; padding: 24px; line-height: 1.5'><p>%s</p>"
                    "<p><a href='javascript:history.back()'>←</a></p>" % message, status=413, mimetype="text/html")


@app.errorhandler(404)
def page_introuvable(_):
    return render_template("site/erreur.html", code=404), 404


@app.errorhandler(403)
def interdit(_):
    return render_template("site/erreur.html", code=403), 403


@app.errorhandler(500)
def erreur_interne(_):
    """Un souci de notre cote : on annule ce qui etait en cours et on le dit clairement, avec un moyen de reessayer."""
    try:
        db.session.rollback()
        return render_template("site/erreur.html", code=500), 500
    except Exception:
        db.session.rollback()
        return ("<!doctype html><meta charset=utf-8><meta name=viewport content='width=device-width,initial-scale=1'>"
                "<body style='font-family:system-ui;padding:32px;text-align:center'><h1>Ikrilidar</h1>"
                "<p>Un petit souci de notre côté. Revenez en arrière et réessayez dans un instant.</p>"
                "<p dir=rtl>حدث خلل بسيط. ارجع وحاول مرة أخرى بعد لحظة.</p></body>"), 500


@app.errorhandler(400)
def mauvaise_requete(e):
    return render_template("site/erreur.html", code=400, detail=getattr(e, "description", "")), 400


if __name__ == "__main__":
    port = int(os.environ.get("PORT", "5000"))
    app.run(host="127.0.0.1", port=port, debug=not EN_PRODUCTION)
