# -*- coding: utf-8 -*-
"""Lecture d'une video de maison : fichier envoye par l'hote, ou lien YouTube, Vimeo, Facebook, TikTok, Instagram."""
import re
from urllib.parse import parse_qs, quote, urlparse

EXTENSIONS_VIDEO = {"mp4", "m4v", "mov", "webm"}
TYPES_MIME = {"mp4": "video/mp4", "m4v": "video/mp4", "mov": "video/quicktime", "webm": "video/webm"}
HOTES_CONNUS = ("youtube", "youtu.be", "vimeo", "facebook", "fb.watch", "tiktok", "instagram")


def analyser(url):
    """-> (type, source) : ("youtube", id), ("vimeo", id), ("facebook", url), ("tiktok", id), ("instagram", id), ("lien", url)."""
    url = (url or "").strip()
    if not url:
        return None
    try:
        u = urlparse(url)
    except ValueError:
        return None
    if u.scheme not in ("http", "https") or not u.netloc:
        return None
    hote = u.netloc.lower().split(":")[0]
    for prefixe in ("www.", "m.", "mobile.", "web."):
        if hote.startswith(prefixe):
            hote = hote[len(prefixe):]
    chemin = u.path
    if hote in ("youtube.com", "youtube-nocookie.com", "music.youtube.com"):
        if chemin == "/watch":
            v = parse_qs(u.query).get("v", [""])[0]
        else:
            m = re.match(r"^/(?:shorts|embed|live|v)/([A-Za-z0-9_-]{6,})", chemin)
            v = m.group(1) if m else ""
        if re.fullmatch(r"[A-Za-z0-9_-]{6,20}", v or ""):
            return ("youtube", v)
    if hote == "youtu.be":
        v = chemin.strip("/").split("/")[0]
        if re.fullmatch(r"[A-Za-z0-9_-]{6,20}", v):
            return ("youtube", v)
    if hote in ("vimeo.com", "player.vimeo.com"):
        m = re.search(r"/(\d{5,})", chemin)
        if m:
            return ("vimeo", m.group(1))
    if hote in ("facebook.com", "fb.watch", "fb.com") and ("video" in chemin or "watch" in chemin or "reel" in chemin or hote == "fb.watch"):
        return ("facebook", url)
    if hote == "tiktok.com":
        m = re.search(r"/video/(\d{6,})", chemin)
        if m:
            return ("tiktok", m.group(1))
    if hote == "instagram.com":
        m = re.match(r"^/(?:reel|reels|p|tv)/([A-Za-z0-9_-]{5,})", chemin)
        if m:
            return ("instagram", m.group(1))
    return ("lien", url)


def lecture(url, fichier=""):
    """Ce que la fiche doit afficher : {"type": ..., "src": ...}. type "fichier" pour une video envoyee."""
    if fichier and url:
        ext = fichier.rsplit(".", 1)[-1].lower()
        return {"type": "fichier", "src": url, "mime": TYPES_MIME.get(ext, "video/mp4")}
    a = analyser(url)
    if not a:
        return None
    genre, source = a
    if genre == "youtube":
        return {"type": "cadre", "src": "https://www.youtube-nocookie.com/embed/%s?rel=0" % source, "nom": "YouTube", "lien": url}
    if genre == "vimeo":
        return {"type": "cadre", "src": "https://player.vimeo.com/video/%s" % source, "nom": "Vimeo", "lien": url}
    if genre == "facebook":
        return {"type": "cadre", "src": "https://www.facebook.com/plugins/video.php?href=%s&show_text=false" % quote(source, safe=""), "nom": "Facebook", "lien": url}
    if genre == "tiktok":
        return {"type": "cadre", "src": "https://www.tiktok.com/embed/v2/%s" % source, "nom": "TikTok", "lien": url, "vertical": True}
    if genre == "instagram":
        return {"type": "cadre", "src": "https://www.instagram.com/reel/%s/embed/" % source, "nom": "Instagram", "lien": url, "vertical": True}
    return {"type": "lien", "src": url, "lien": url}
