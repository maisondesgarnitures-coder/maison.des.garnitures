# Image du site Ikrilidar pour les conteneurs Cloudflare.
# A construire depuis le dossier kelibia :  docker build -f cloudflare/Dockerfile -t ikrilidar .
# Les bibliotheques Python sont installees depuis cloudflare/roues/ (telechargees avant, voir cloudflare/LISEZMOI.md),
# pour que la construction n'ait besoin d'aucun acces reseau.
FROM python:3.12-slim

ENV PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1 MODE=production PORT=3000
WORKDIR /srv/app

COPY cloudflare/requirements.txt /tmp/requirements.txt
COPY cloudflare/roues /tmp/roues
RUN pip install --no-cache-dir --no-index --find-links=/tmp/roues -r /tmp/requirements.txt && rm -rf /tmp/roues /tmp/requirements.txt

RUN useradd --system --home /srv/app site && chown site /srv/app
USER site
COPY --chown=site . /srv/app
RUN mkdir -p /srv/app/preuves /srv/app/static/img/maisons

EXPOSE 3000
CMD ["python", "servir.py"]
