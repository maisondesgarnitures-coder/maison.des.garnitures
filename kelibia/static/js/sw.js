/* Ikrilidar : service worker de l'application installable.
   Pages : reseau d'abord, copie en cache en secours, page « hors ligne » sinon.
   Fichiers statiques : cache d'abord. Jamais de cache pour l'admin, l'espace hote, les demandes et l'API. */
var VERSION = "ikrilidar-v15";
var HORS_LIGNE = "/hors-ligne";
var PRECACHE = [HORS_LIGNE, "/static/css/dar.css", "/static/css/polices.css", "/static/js/dar.js", "/static/img/favicon.svg", "/static/img/app/icone-192.png"];

self.addEventListener("install", function (e) {
  e.waitUntil(caches.open(VERSION).then(function (c) { return c.addAll(PRECACHE); }).then(function () { return self.skipWaiting(); }));
});
self.addEventListener("activate", function (e) {
  e.waitUntil(caches.keys().then(function (cles) {
    return Promise.all(cles.filter(function (k) { return k !== VERSION; }).map(function (k) { return caches.delete(k); }));
  }).then(function () { return self.clients.claim(); }));
});
function prive(url) {
  return /^\/(admin|hote|demande|api|compte|connexion|deconnexion|taches|paiement|reserver|sw\.js)/.test(url.pathname) || url.search.indexOf("lang=") >= 0 && false;
}
self.addEventListener("fetch", function (e) {
  var req = e.request;
  if (req.method !== "GET") return;
  var url = new URL(req.url);
  if (url.origin !== location.origin) return;
  if (prive(url)) return;   // toujours le reseau, jamais de copie
  if (url.pathname.indexOf("/static/") === 0) {
    // cache d'abord, mais on va chercher la version fraiche en arriere-plan (les URL portent ?v=date du fichier)
    e.respondWith(caches.match(req).then(function (r) {
      var frais = fetch(req).then(function (rep) {
        if (rep.ok) { var copie = rep.clone(); caches.open(VERSION).then(function (c) { c.put(req, copie); }); }
        return rep;
      }).catch(function () { return r; });
      return r || frais;
    }));
    return;
  }
  if (req.mode === "navigate" || (req.headers.get("accept") || "").indexOf("text/html") >= 0) {
    e.respondWith(fetch(req, { cache: "no-cache" }).then(function (rep) {
      if (rep.ok) { var copie = rep.clone(); caches.open(VERSION).then(function (c) { c.put(req, copie); }); }
      return rep;
    }).catch(function () {
      return caches.match(req).then(function (r) { return r || caches.match(HORS_LIGNE); });
    }));
  }
});
