# -*- coding: utf-8 -*-
"""
Illustrations generees pour les maisons sans photo.

Tant qu'un proprietaire n'a pas envoye ses photos, la maison est representee
par une petite scene dessinee en SVG : ciel, mer, maison blanche aux volets
bleus, et selon le quartier le Fort, des barques, des palmiers ou des figuiers
de Barbarie. La scene est deterministe (meme maison, meme dessin) et coloree
selon la palette choisie pour la maison : aube, matin, midi, doree, nuit.
"""

import hashlib
import random

PALETTES = {
    "aube":  dict(ciel=("#f7d9c4", "#c9d6e8"), soleil="#ffb27a", mer=("#8fb3cf", "#4f7fa6"), sable="#f1e3c8", ombre="#6d7f93"),
    "matin": dict(ciel=("#dff0fb", "#8ec5ea"), soleil="#fff2b3", mer=("#67b3d6", "#1f6f9e"), sable="#f4e8cf", ombre="#56738a"),
    "midi":  dict(ciel=("#bfe3f7", "#4aa3d8"), soleil="#fff7cf", mer=("#2e9ad0", "#0d5f93"), sable="#f6eacb", ombre="#3f5f78"),
    "dore":  dict(ciel=("#ffd7a3", "#e0806a"), soleil="#ffb347", mer=("#c98a6a", "#4e5f86"), sable="#ecd3ae", ombre="#6c4a4a"),
    "nuit":  dict(ciel=("#1a2440", "#0b1226"), soleil="#f3eccd", mer=("#1d3350", "#0a1626"), sable="#8c8a7d", ombre="#0f1a2b"),
}


def _rng(cle):
    graine = int(hashlib.md5(cle.encode("utf-8")).hexdigest()[:8], 16)
    return random.Random(graine)


def _maison(x, y, l, h, r, palette, porte="#2b6ea3", nuit=False):
    """Une maison blanche cubique, un toit-terrasse, une porte et des fenetres."""
    fen = "#ffe9a8" if nuit else "#9fc7e6"
    parties = [
        '<rect x="%d" y="%d" width="%d" height="%d" fill="#fbfaf5"/>' % (x, y, l, h),
        '<rect x="%d" y="%d" width="%d" height="%d" fill="%s" opacity="0.18"/>' % (x + l - int(l * 0.22), y, int(l * 0.22), h, palette["ombre"]),
        '<rect x="%d" y="%d" width="%d" height="%d" fill="#f3f1e8"/>' % (x - 3, y - 4, l + 6, 5),
    ]
    # porte
    pl = max(10, int(l * 0.18))
    px = x + int(l * 0.12) + r.randint(0, max(1, int(l * 0.1)))
    parties.append('<rect x="%d" y="%d" width="%d" height="%d" rx="%d" fill="%s"/>' % (px, y + h - int(h * 0.55), pl, int(h * 0.55), pl // 2, porte))
    # fenetres
    nb = 1 + (l > 70) + (l > 120)
    for i in range(nb):
        fx = x + int(l * 0.45) + i * int(l * 0.26)
        if fx + 14 > x + l - 6:
            break
        parties.append('<rect x="%d" y="%d" width="14" height="18" fill="%s"/>' % (fx, y + int(h * 0.25), fen))
        parties.append('<rect x="%d" y="%d" width="4" height="18" fill="%s"/>' % (fx - 5, y + int(h * 0.25), porte))
        parties.append('<rect x="%d" y="%d" width="4" height="18" fill="%s"/>' % (fx + 15, y + int(h * 0.25), porte))
    # dome ou coupole parfois
    if r.random() < 0.35:
        cx = x + int(l * 0.7)
        parties.append('<path d="M%d %d a%d %d 0 0 1 %d 0 z" fill="#fbfaf5"/>' % (cx - 18, y - 2, 18, 18, 36))
    # bougainvillier
    if r.random() < 0.6:
        bx = x + l - 8
        for _ in range(7):
            parties.append('<circle cx="%d" cy="%d" r="%d" fill="#c2457a" opacity="0.85"/>' % (bx + r.randint(-14, 10), y + r.randint(8, h - 10), r.randint(5, 9)))
    return "\n".join(parties)


def _palmier(x, y, h, r):
    parties = ['<path d="M%d %d q 6 -%d 4 -%d" stroke="#6b5a3e" stroke-width="5" fill="none" stroke-linecap="round"/>' % (x, y, h // 2, h)]
    for angle in (-70, -40, -10, 20, 50, 80):
        dx = int(38 * __import__("math").cos(__import__("math").radians(angle)))
        dy = int(26 * __import__("math").sin(__import__("math").radians(angle)))
        parties.append('<path d="M%d %d q %d %d %d %d" stroke="#2f7a4f" stroke-width="7" fill="none" stroke-linecap="round"/>' % (x + 4, y - h, dx // 2, dy - 18, dx, dy))
    return "\n".join(parties)


def _figuier(x, y, r):
    parties = []
    for i in range(r.randint(3, 5)):
        ex = x + r.randint(-20, 20)
        ey = y - i * 14
        parties.append('<ellipse cx="%d" cy="%d" rx="14" ry="10" fill="#5e9a5a" transform="rotate(%d %d %d)"/>' % (ex, ey, r.randint(-30, 30), ex, ey))
        if r.random() < 0.5:
            parties.append('<circle cx="%d" cy="%d" r="4" fill="#d9603b"/>' % (ex + 6, ey - 8))
    return "\n".join(parties)


def _fort(x, y, palette):
    """Silhouette du Borj de Kelibia sur sa colline."""
    c = palette["ombre"]
    return (
        '<path d="M%d %d q 60 -70 150 -60 q 90 10 130 60 z" fill="%s" opacity="0.55"/>' % (x - 20, y, c)
        + '<rect x="%d" y="%d" width="120" height="34" fill="%s"/>' % (x + 60, y - 78, c)
        + '<rect x="%d" y="%d" width="22" height="50" fill="%s"/>' % (x + 56, y - 94, c)
        + '<rect x="%d" y="%d" width="22" height="50" fill="%s"/>' % (x + 162, y - 94, c)
        + "".join('<rect x="%d" y="%d" width="8" height="8" fill="%s"/>' % (x + 64 + i * 16, y - 86, c) for i in range(7))
        + '<rect x="%d" y="%d" width="10" height="28" fill="%s"/>' % (x + 116, y - 106, c)
        + '<circle cx="%d" cy="%d" r="5" fill="%s"/>' % (x + 121, y - 108, palette["soleil"])
    )


def _barque(x, y, r):
    couleur = r.choice(["#2b6ea3", "#d9603b", "#f2c94c", "#fbfaf5"])
    return ('<path d="M%d %d l 44 0 l -6 12 l -32 0 z" fill="%s"/>' % (x, y, couleur)
            + '<rect x="%d" y="%d" width="3" height="26" fill="#6b5a3e"/>' % (x + 20, y - 26))


def scene(cle, palette="matin", quartier="mansoura", vue_fort=False, jardin=False, largeur=800, hauteur=560):
    """Le SVG complet d'une scene pour la cle donnee."""
    p = PALETTES.get(palette, PALETTES["matin"])
    r = _rng(cle)
    nuit = palette == "nuit"
    horizon = int(hauteur * 0.52)
    sable_y = int(hauteur * 0.74)
    parts = ['<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 %d %d" width="%d" height="%d" role="img">' % (largeur, hauteur, largeur, hauteur)]
    parts.append('<defs><linearGradient id="ciel" x1="0" y1="0" x2="0" y2="1"><stop offset="0" stop-color="%s"/><stop offset="1" stop-color="%s"/></linearGradient>'
                 '<linearGradient id="mer" x1="0" y1="0" x2="0" y2="1"><stop offset="0" stop-color="%s"/><stop offset="1" stop-color="%s"/></linearGradient></defs>'
                 % (p["ciel"][0], p["ciel"][1], p["mer"][0], p["mer"][1]))
    parts.append('<rect width="%d" height="%d" fill="url(#ciel)"/>' % (largeur, hauteur))
    # soleil / lune
    sx = r.randint(int(largeur * 0.55), int(largeur * 0.85))
    sy = r.randint(60, horizon - 90) if palette in ("matin", "midi") else horizon - r.randint(20, 60)
    if nuit:
        parts.append('<circle cx="%d" cy="%d" r="26" fill="%s"/><circle cx="%d" cy="%d" r="24" fill="%s"/>' % (sx, sy - 120, p["soleil"], sx + 14, sy - 128, p["ciel"][0]))
        for _ in range(40):
            parts.append('<circle cx="%d" cy="%d" r="%.1f" fill="#fff" opacity="%.2f"/>' % (r.randint(0, largeur), r.randint(0, horizon - 30), r.random() * 1.4 + 0.3, r.random() * 0.7 + 0.3))
    else:
        parts.append('<circle cx="%d" cy="%d" r="34" fill="%s" opacity="0.95"/>' % (sx, sy, p["soleil"]))
    # mer
    parts.append('<rect x="0" y="%d" width="%d" height="%d" fill="url(#mer)"/>' % (horizon, largeur, sable_y - horizon + 20))
    if not nuit:
        parts.append('<rect x="%d" y="%d" width="40" height="%d" fill="%s" opacity="0.35"/>' % (sx - 20, horizon, sable_y - horizon, p["soleil"]))
    for i in range(9):
        wy = horizon + 10 + i * ((sable_y - horizon) // 9)
        wx = r.randint(0, largeur // 2)
        parts.append('<path d="M%d %d q 14 -4 28 0 t 28 0 t 28 0" stroke="#ffffff" stroke-width="2" fill="none" opacity="0.5"/>' % (wx, wy))
    # fort a l'horizon
    if vue_fort or quartier == "port":
        parts.append(_fort(int(largeur * 0.08), horizon + 2, p))
    # barques au port
    if quartier == "port":
        for i in range(3):
            parts.append(_barque(int(largeur * 0.5) + i * 70 + r.randint(-10, 10), horizon + 40 + i * 22, r))
    # sable / sol
    sol = p["sable"] if quartier not in ("medina",) else "#e9dcc5"
    parts.append('<path d="M0 %d q %d -18 %d 0 t %d 0 L %d %d L 0 %d z" fill="%s"/>' % (sable_y, largeur // 4, largeur // 2, largeur // 2, largeur, hauteur, hauteur, sol))
    # maisons
    nb = 2 if quartier in ("medina", "port") else 1
    x = int(largeur * 0.12) if nb == 1 else int(largeur * 0.06)
    base = sable_y + 8
    for i in range(nb):
        l = r.randint(170, 260) if nb == 1 else r.randint(120, 190)
        h = r.randint(110, 150)
        porte = r.choice(["#2b6ea3", "#1f5a8a", "#2f7a4f", "#d9603b"]) if quartier == "medina" else "#2b6ea3"
        parts.append(_maison(x, base - h, l, h, r, p, porte=porte, nuit=nuit))
        x += l + r.randint(30, 60)
    # vegetation
    if quartier == "hammam-jebli":
        for i in range(3):
            parts.append(_figuier(largeur - 90 - i * 70, base + 10, r))
    elif jardin or quartier in ("petit-paris", "mansoura", "dar-allouche"):
        parts.append(_palmier(largeur - 110, base + 16, r.randint(120, 170), r))
        if r.random() < 0.6:
            parts.append(_palmier(largeur - 170, base + 16, r.randint(90, 130), r))
    # grain de papier
    parts.append('<rect width="%d" height="%d" fill="#000" opacity="0.02"/>' % (largeur, hauteur))
    parts.append("</svg>")
    return "\n".join(parts)
