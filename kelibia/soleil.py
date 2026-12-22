# -*- coding: utf-8 -*-
"""
Heure solaire de Kelibia.

Le site change de palette avec le soleil : aube, matin, plein jour, heure
doree, nuit. Pour cela il faut les heures de lever et de coucher du jour, que
l'on calcule ici avec l'algorithme de la NOAA (precision d'une minute, ce qui
suffit largement pour choisir une couleur).
"""

import math
from datetime import datetime, date, timedelta, timezone

try:
    from zoneinfo import ZoneInfo
    FUSEAU = ZoneInfo("Africa/Tunis")
except Exception:  # Windows sans tzdata : la Tunisie est a UTC+1 toute l'annee
    FUSEAU = timezone(timedelta(hours=1))

LATITUDE = 36.848
LONGITUDE = 11.094

MOMENTS = ("aube", "matin", "midi", "dore", "nuit")


def maintenant():
    return datetime.now(FUSEAU)


def _jour_julien(d):
    a = (14 - d.month) // 12
    y = d.year + 4800 - a
    m = d.month + 12 * a - 3
    return d.day + (153 * m + 2) // 5 + 365 * y + y // 4 - y // 100 + y // 400 - 32045


def lever_coucher(jour=None):
    """(lever, coucher) en heure locale pour un jour donne, a Kelibia."""
    jour = jour or maintenant().date()
    jj = _jour_julien(jour)  # jour julien a midi, comme le veut la formule NOAA
    n = jj - 2451545.0 + 0.0008
    j_etoile = n - LONGITUDE / 360.0
    m = math.radians((357.5291 + 0.98560028 * j_etoile) % 360)
    c = 1.9148 * math.sin(m) + 0.02 * math.sin(2 * m) + 0.0003 * math.sin(3 * m)
    lam = math.radians((math.degrees(m) + c + 180 + 102.9372) % 360)
    transit = 2451545.0 + j_etoile + 0.0053 * math.sin(m) - 0.0069 * math.sin(2 * lam)
    decl = math.asin(math.sin(lam) * math.sin(math.radians(23.44)))
    cos_omega = ((math.sin(math.radians(-0.83)) - math.sin(math.radians(LATITUDE)) * math.sin(decl))
                 / (math.cos(math.radians(LATITUDE)) * math.cos(decl)))
    cos_omega = max(-1.0, min(1.0, cos_omega))
    omega = math.degrees(math.acos(cos_omega))
    lever_jj = transit - omega / 360.0
    coucher_jj = transit + omega / 360.0

    def vers_local(jj_):
        secondes = (jj_ - 2440587.5) * 86400.0
        return datetime.fromtimestamp(secondes, tz=timezone.utc).astimezone(FUSEAU)

    return vers_local(lever_jj), vers_local(coucher_jj)


def moment_du_jour(instant=None):
    """Retourne (moment, lever, coucher). Les bornes sont volontairement larges
    pour que l'aube et l'heure doree durent assez longtemps pour etre vues."""
    instant = instant or maintenant()
    lever, coucher = lever_coucher(instant.date())
    if instant < lever - timedelta(minutes=50) or instant > coucher + timedelta(minutes=40):
        moment = "nuit"
    elif instant < lever + timedelta(minutes=70):
        moment = "aube"
    elif instant < lever + timedelta(hours=4, minutes=30):
        moment = "matin"
    elif instant < coucher - timedelta(hours=1, minutes=40):
        moment = "midi"
    else:
        moment = "dore"
    return moment, lever, coucher
