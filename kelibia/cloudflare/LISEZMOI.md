# Ikrilidar sur Cloudflare

Le site (Python, inchangé) tourne dans un conteneur Cloudflare. Comme le disque d'un conteneur est effacé à
chaque redémarrage, la base et les fichiers envoyés sont gardés dans un espace R2 ; c'est `persistance.py`
qui s'en occupe, par une « passerelle » tenue par le Worker.

| Fichier | Rôle |
|---|---|
| `worker.js` | Reçoit les visites, sert photos et vidéos depuis R2, tient le conteneur, minuterie chaque minute |
| `Dockerfile` | Fabrique l'image du site |
| `requirements.txt` | Bibliothèques Python de l'image |
| `demenagement.py` | Copie unique des données de l'ancien hébergeur vers Cloudflare (à lancer une fois sur l'ancien serveur) |
| `minuterie.js` | Ancienne minuterie (du temps de l'ancien hébergeur), remplacée par `worker.js` |

## Fabriquer l'image

Depuis le dossier `kelibia` :

```
pip download -r cloudflare/requirements.txt -d cloudflare/roues \
    --platform manylinux2014_x86_64 --python-version 3.12 --implementation cp --only-binary=:all:
docker build -f cloudflare/Dockerfile -t ikrilidar .
```

## Ce que le Worker attend

- un espace R2 lié sous le nom `FICHIERS` ;
- la classe d'objet durable `Site` (liée sous le nom `SITE`), déclarée comme conteneur ;
- un déclencheur chaque minute ;
- en option : un service d'envoi d'e-mails lié sous le nom `COURRIEL`.

Aucun mot de passe n'est à fournir : la clé de session est tirée au hasard au premier démarrage et reste
dans Cloudflare. Les identifiants du compte ne sont pas dans ce dépôt.

## Dans l'espace R2

- `base/courante.db` : la base ; `base/historique/` : une copie par heure de changement, gardée 30 jours ;
- `photos/`, `destinations/`, `videos/` : fichiers publics ; `preuves/` : reçus de paiement, privés.
