/* Vraie carte des maisons (Leaflet, fond OpenStreetMap ou satellite Esri). */
(function () {
  "use strict";
  if (typeof L === "undefined") return;
  var FONDS = {
    plan: { url: "https://{s}.tile.openstreetmap.org/{z}/{x}/{y}.png", options: { maxZoom: 19, attribution: "&copy; <a href=\"https://www.openstreetmap.org/copyright\">OpenStreetMap</a>" } },
    satellite: { url: "https://server.arcgisonline.com/ArcGIS/rest/services/World_Imagery/MapServer/tile/{z}/{y}/{x}", options: { maxZoom: 18, attribution: "Esri, Maxar, Earthstar Geographics" } }
  };
  function echapper(s) { return String(s == null ? "" : s).replace(/[&<>"']/g, function (c) { return { "&": "&amp;", "<": "&lt;", ">": "&gt;", "\"": "&quot;", "'": "&#39;" }[c]; }); }

  document.querySelectorAll(".carte-reelle").forEach(function (boite) {
    var fond = boite.querySelector(".carte-fond");
    var brut = boite.querySelector(".carte-donnees");
    if (!fond || !brut) return;
    var d; try { d = JSON.parse(brut.textContent); } catch (e) { return; }
    var maisons = d.maisons || [];
    var rtl = boite.dataset.rtl === "1";
    var carte = L.map(fond, { scrollWheelZoom: false, zoomControl: false, attributionControl: true });
    L.control.zoom({ position: rtl ? "topright" : "topleft" }).addTo(carte);
    var couches = {};
    Object.keys(FONDS).forEach(function (k) { couches[k] = L.tileLayer(FONDS[k].url, FONDS[k].options); });
    couches.plan.addTo(carte);
    // Le monument de la destination (le Fort a Kelibia...) : repere fixe
    var dest = d.destination || null;
    if (dest && dest.repere && dest.repere.lat) {
      L.marker([dest.repere.lat, dest.repere.lng], { icon: L.divIcon({ className: "pin-fort", html: "<span>&#9820;</span>", iconSize: [28, 28], iconAnchor: [14, 14] }), interactive: false, keyboard: false, title: dest.repere.nom || "" }).addTo(carte);
    }
    var groupe = L.featureGroup();
    var survol = !!(window.matchMedia && window.matchMedia("(hover: hover) and (pointer: fine)").matches);
    maisons.forEach(function (m) {
      if (!m.lat || !m.lng) return;
      var icone = L.divIcon({ className: "pin-prix" + (m.vedette ? " vedette" : ""), html: "<b>" + echapper(m.prix) + "</b><small>" + echapper(d.tnd) + (m.mois ? " " + echapper(m.mois) : "") + "</small>", iconSize: null, iconAnchor: [0, 0] });
      var marqueur = L.marker([m.lat, m.lng], { icon: icone, title: m.titre, alt: m.titre });
      var dir = "https://www.google.com/maps/dir/?api=1&destination=" + m.lat + "," + m.lng;
      marqueur.bindPopup(
        "<div class=\"popup-maison\">" +
        (m.image ? "<a href=\"" + echapper(m.url) + "\"><img src=\"" + echapper(m.image) + "\" alt=\"\" loading=\"lazy\"></a>" : "") +
        "<b>" + echapper(m.titre) + "</b>" +
        "<p>" + echapper(m.accroche) + "</p>" +
        "<small>" + echapper(m.prix) + " " + echapper(d.tnd) + (m.mois ? " " + echapper(m.mois) : " / " + echapper(d.nuit)) + (m.couchages ? " · " + echapper(m.couchages) : "") + "</small>" + (m.plage ? "<small class=\"popup-plage\">" + echapper(m.plage) + "</small>" : "") +
        "<span class=\"popup-liens\"><a class=\"bouton bouton-plein bouton-petit\" href=\"" + echapper(m.url) + "\">" + echapper(d.voir) + "</a>" +
        "<a class=\"lien-maps\" href=\"" + dir + "\" target=\"_blank\" rel=\"noopener\">" + echapper(d.itineraire) + " ↗</a></span></div>",
        { maxWidth: 280, minWidth: 220, className: "popup-dar" });
      if (survol) {  // a la souris : la fiche s'ouvre au passage, et un clic sur l'etiquette la garde ouverte (il ne la referme pas)
        marqueur.on("mouseover", function () { if (!marqueur.isPopupOpen()) marqueur.openPopup(); });
        marqueur.on("click", function () { setTimeout(function () { if (!marqueur.isPopupOpen()) marqueur.openPopup(); }, 0); });
      }
      groupe.addLayer(marqueur);
    });
    groupe.addTo(carte);
    // Cadrage : on serre sur le gros des maisons (les 10 % les plus eloignees de chaque cote ne comptent pas),
    // pour que les etiquettes ne se chevauchent pas a cause d'une maison isolee.
    function centrale(valeurs) { var v = valeurs.slice().sort(function (a, b) { return a - b; }); var n = v.length, k = Math.floor(n * 0.1); return [v[k], v[n - 1 - k]]; }
    var petit = fond.clientWidth < 640;
    if (maisons.length === 1) carte.setView([maisons[0].lat, maisons[0].lng], 15);
    else if (maisons.length) {
      var la = centrale(maisons.map(function (m) { return m.lat; })), lo = centrale(maisons.map(function (m) { return m.lng; }));
      carte.fitBounds(L.latLngBounds([la[0], lo[0]], [la[1], lo[1]]).pad(0.08), { maxZoom: petit ? 14 : 15, paddingTopLeft: [24, 70], paddingBottomRight: [24, petit ? 110 : 40] });
    }
    else if (dest) carte.setView([dest.lat, dest.lng], dest.zoom || 13);
    else carte.setView([36.8, 10.2], 7);
    // Au depart la carte ne montre que les prix : la fiche d'une maison s'ouvre quand on touche son etiquette
    // (ou, a la souris, quand on passe dessus).
    // Bascule plan / satellite
    boite.querySelectorAll(".carte-bascule button").forEach(function (b) {
      b.addEventListener("click", function () {
        boite.querySelectorAll(".carte-bascule button").forEach(function (x) { x.classList.remove("actif"); });
        b.classList.add("actif");
        Object.keys(couches).forEach(function (k) { if (carte.hasLayer(couches[k])) carte.removeLayer(couches[k]); });
        couches[b.dataset.fond].addTo(carte);
      });
    });
    // Le zoom a la molette seulement une fois la carte cliquee (sinon la page ne defile plus)
    fond.addEventListener("click", function () { carte.scrollWheelZoom.enable(); });
    fond.addEventListener("mouseleave", function () { carte.scrollWheelZoom.disable(); });
  });
})();
