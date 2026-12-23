# Dar Tounes — maisons de vacances en Tunisie

Site complet de location de maisons de vacances en Tunisie, ouvert ville par ville (Kélibia d'abord) :
vitrine trilingue (français, arabe, anglais), réservation à la tunisienne, et
une administration pour gérer maisons, calendriers, tarifs, demandes et avis.

Tout tient dans ce dossier. Aucun service externe n'est nécessaire pour démarrer.

## Démarrer

Il faut Python 3 (https://www.python.org/downloads/, cocher « Add Python to
PATH » pendant l'installation). Ensuite :

Windows : double-cliquer sur `Lancer Dar Tounes.bat`. Une fenêtre noire
reste ouverte (c'est le serveur, ne pas la fermer) et le navigateur s'ouvre
sur le site.

Pour regarder le site depuis un téléphone connecté au même Wi-Fi que le PC :
double-cliquer sur `Ouvrir aussi sur telephone.bat`, puis taper sur le
téléphone l'adresse affichée dans la fenêtre noire (par exemple
http://192.168.1.20:8000). Le site ne fonctionne sur le téléphone que tant
que le PC le fait tourner ; pour un site accessible partout, il faut
l'héberger en ligne (voir Déploiement).

Sinon :

```
pip install -r requirements.txt
python lancer.py
```

Le site s'ouvre sur http://127.0.0.1:8000 et l'administration sur
http://127.0.0.1:8000/admin.

Compte créé au premier lancement :

| Identifiant | Mot de passe |
|---|---|
| admin@dartounes.tn | ChangeMoi123! |

Changez ce mot de passe tout de suite dans Administration → Paramètres.

Les 12 maisons, les avis et les réservations présents au premier lancement
sont des données de démonstration. Modifiez-les ou supprimez-les dans
l'administration, puis ajoutez vos vraies maisons et vos photos.

## Ce qui rend le site différent

- **Le site vit à l'heure de Kélibia.** Les couleurs changent avec le soleil :
  aube, matin, midi, heure dorée, nuit. Les heures de lever et de coucher sont
  calculées pour Kélibia (`soleil.py`) et affichées dans le bandeau d'horizon.
- **Chercher par envie, pas par filtre.** Six ambiances (les pieds dans l'eau,
  vue sur le Fort, calme en famille, entre amis, long séjour, maison
  d'autrefois) remplacent la liste de cases à cocher.
- **La côte, maison par maison.** Une carte dessinée de la côte de Kélibia,
  de Dar Allouche à Hammam Jebli, avec chaque maison posée là où elle est.
- **Illustrations générées.** Tant qu'une maison n'a pas de photo, le site
  dessine une scène (Fort, barques, palmiers, figuiers de Barbarie) propre à
  son quartier. Les photos remplacent l'illustration dès qu'elles sont ajoutées.
- **Visitée par notre équipe.** Chaque maison porte la date de sa dernière
  visite et une note interne. Rien n'est publié sans avoir été vu.
- **Le prix, c'est le prix.** Ménage, draps et taxe de séjour compris. Haute
  saison (juillet-août), tarifs spéciaux et tarif au mois sont gérés par maison.
- **Réserver comme en Tunisie.** Une demande, une confirmation du propriétaire
  en moins de 24 h, un acompte de 30 % par virement, D17 ou Flouci, le reste à
  l'arrivée. WhatsApp pré-rempli dans la langue du client. Suivi par numéro de
  demande et téléphone.
- **Le carnet du propriétaire** (où acheter le pain, quel pêcheur appeler) et
  **une journée dans la maison** (ce qui se passe à 06:50, 11:00, 19:30).
- **Passeport de chaque destination** : les expériences autour des maisons (montée au Fort,
  criée du port, Kerkouane, FIFAK, muscat sec).
- **Favoris et comparateur** sans compte, conservés dans le navigateur.
- **Trilingue avec arabe de droite à gauche**, polices embarquées, aucun appel
  réseau externe.

## Administration

- Tableau de bord : demandes en attente, arrivées des 14 prochains jours,
  taux d'occupation, avis à relire.
- Maisons : fiche complète, photos (glisser pour réordonner), position sur la
  côte (cliquer sur la carte), carnet, journée, autour de la maison.
- Calendrier par maison : tarifs spéciaux, dates bloquées, aperçu six mois.
- Réservations : changement de statut avec contrôle de disponibilité, note
  interne, lien WhatsApp pré-rempli, saisie manuelle, export CSV.
- Avis à relire avant publication, expériences du Passeport, quartiers,
  candidatures de propriétaires, comptes (admin ou propriétaire, qui ne voit
  que ses maisons), paramètres du site (WhatsApp, RIB, D17, commission,
  acompte, Google Analytics, pixel Meta).

## Configuration

Copiez `.env.exemple` en `.env` pour personnaliser :

- `PORT` : port d'écoute (8000 par défaut).
- `MODE=production` : désactive le débogage.
- `DATABASE_URL` : PostgreSQL (`postgresql://...`) à la place de SQLite.
- `SMTP_HOTE`, `SMTP_PORT`, `SMTP_UTILISATEUR`, `SMTP_MOT_DE_PASSE`,
  `SMTP_EXPEDITEUR` : envoi des courriels de notification.
- `URL_PUBLIQUE` : adresse du site pour le sitemap et les liens partagés.

La clé de session est générée dans `.cle_secrete` au premier lancement.

## Déploiement

Le `Procfile` convient à Railway, Render ou Heroku (`web: python servir.py`).
Sur un VPS, lancez `python servir.py` derrière Nginx. Les photos sont
enregistrées dans `static/img/maisons/` : conservez ce dossier lors des
mises à jour.

## Structure

```
app.py            application Flask, modèles, routes site et admin
donnees.py        quartiers, ambiances, équipements, maisons et avis de démo
traductions.py    textes FR / AR / EN
soleil.py         lever et coucher du soleil à Kélibia
illustrations.py  scènes SVG générées par maison
templates/site    pages publiques
templates/admin   administration
static/css        dar.css (site), admin.css, polices.css
static/js         dar.js (horloge solaire, côte, calendrier, favoris), admin.js
static/fonts      Fraunces, Inter, Tajawal
```
