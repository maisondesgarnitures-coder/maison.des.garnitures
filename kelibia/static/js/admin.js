/* Administration : reordonner les photos, placer une maison sur la cote, afficher le calendrier. */
(function () {
  "use strict";
  // Photos : glisser-deposer
  var zone = document.getElementById("photos-admin"), ordre = document.getElementById("ordre-photos");
  if (zone && ordre) {
    var glisse = null;
    zone.addEventListener("dragstart", function (e) { glisse = e.target.closest("figure"); if (glisse) glisse.classList.add("glisse"); });
    zone.addEventListener("dragend", function () { if (glisse) glisse.classList.remove("glisse"); glisse = null; });
    zone.addEventListener("dragover", function (e) {
      e.preventDefault(); var cible = e.target.closest("figure"); if (!cible || cible === glisse) return;
      var r = cible.getBoundingClientRect(); zone.insertBefore(glisse, (e.clientX - r.left) > r.width / 2 ? cible.nextSibling : cible);
      ordre.value = Array.prototype.map.call(zone.querySelectorAll("figure"), function (f) { return f.dataset.id; }).join(",");
    });
  }
  // Cote : clic pour fixer X et Y
  var rep = document.getElementById("cote-reperage");
  if (rep) {
    var svg = rep.querySelector("svg"), point = document.getElementById("repere");
    svg.addEventListener("click", function (e) {
      var r = svg.getBoundingClientRect(); var x = Math.round((e.clientX - r.left) / r.width * 1000), y = Math.round((e.clientY - r.top) / r.height * 700);
      point.setAttribute("cx", x); point.setAttribute("cy", y);
      document.querySelector("[name=cote_x]").value = x; document.querySelector("[name=cote_y]").value = y;
    });
  }
  // Calendrier en lecture
  var cal = document.getElementById("calendrier");
  if (cal) {
    var mois = ["janvier", "février", "mars", "avril", "mai", "juin", "juillet", "août", "septembre", "octobre", "novembre", "décembre"];
    fetch(cal.dataset.url + "?mois=" + (cal.dataset.mois || 6)).then(function (r) { return r.json(); }).then(function (data) {
      var parMois = {};
      data.jours.forEach(function (j) { var k = j.d.slice(0, 7); (parMois[k] = parMois[k] || []).push(j); });
      Object.keys(parMois).sort().forEach(function (k) {
        var liste = parMois[k], premier = new Date(liste[0].d + "T00:00:00");
        var bloc = document.createElement("div"); bloc.className = "mois";
        bloc.innerHTML = "<h4>" + mois[premier.getMonth()] + " " + premier.getFullYear() + "</h4><div class='jours'>" + ["L", "M", "M", "J", "V", "S", "D"].map(function (x) { return "<span class='ent'>" + x + "</span>"; }).join("") + "</div>";
        var grille = bloc.querySelector(".jours"), decal = (premier.getDay() + 6) % 7;
        for (var i = 0; i < decal; i++) { var v = document.createElement("span"); v.className = "jour vide"; grille.appendChild(v); }
        liste.forEach(function (j) { var el = document.createElement("span"); el.className = "jour" + (j.b ? " bloque" : "") + (j.h && !j.b ? " haute" : ""); el.title = j.d; el.innerHTML = parseInt(j.d.slice(8), 10) + "<small>" + (j.ph != null ? j.ph : j.p) + "</small>"; grille.appendChild(el); });
        cal.appendChild(bloc);
      });
    });
  }
})();

// Fiche d'une maison : deplacer le repere sur la carte pour changer sa position
(function () {
  var boite = document.getElementById("position-carte"); if (!boite) return;
  function lancer() {
    if (!window.L) return;
    var champLat = document.getElementById("position-lat"), champLng = document.getElementById("position-lng");
    var etat = document.getElementById("position-etat"), lienGoogle = document.getElementById("position-google");
    var recalcul = document.getElementById("recalculer-distances"), section = document.getElementById("section-position");
    var lat = parseFloat(champLat.value) || 36.848, lng = parseFloat(champLng.value) || 11.094;
    var carte = L.map(boite.querySelector(".position-carte-fond"), { zoomControl: true, scrollWheelZoom: false }).setView([lat, lng], 17);
    var fonds = {
      plan: L.tileLayer("https://{s}.tile.openstreetmap.org/{z}/{x}/{y}.png", { maxZoom: 19, attribution: "© OpenStreetMap" }),
      satellite: L.tileLayer("https://server.arcgisonline.com/ArcGIS/rest/services/World_Imagery/MapServer/tile/{z}/{y}/{x}", { maxZoom: 19, attribution: "Esri" })
    };
    fonds.satellite.addTo(carte);
    var boutons = Array.prototype.slice.call(boite.querySelectorAll(".carte-bascule button"));
    boutons.forEach(function (b) {
      b.addEventListener("click", function () {
        boutons.forEach(function (x) { x.classList.remove("actif"); });
        b.classList.add("actif");
        Object.keys(fonds).forEach(function (k) { carte.removeLayer(fonds[k]); });
        fonds[b.dataset.fond].addTo(carte);
      });
    });
    var repere = L.marker([lat, lng], { draggable: true, icon: L.divIcon({ className: "pin-maison", iconSize: [34, 44], iconAnchor: [17, 44] }) }).addTo(carte);
    function dire(message, classe) { etat.textContent = message; etat.className = "position-etat " + (classe || ""); }
    // le repere a bouge : les champs suivent, et les distances (plage, port, centre) seront recalculees a l'enregistrement
    function poser(ll) {
      var la = ll.lat.toFixed(6), lo = ll.lng.toFixed(6);
      champLat.value = la; champLng.value = lo;
      lienGoogle.href = "https://www.google.com/maps/search/?api=1&query=" + la + "," + lo;
      if (recalcul) recalcul.checked = true;
      dire("Nouvelle position : " + la + ", " + lo + ". Cliquez sur « Enregistrer » en bas de la page pour la garder.", "ok");
    }
    function placer(la, lo, zoom) { var ll = L.latLng(la, lo); repere.setLatLng(ll); carte.setView(ll, zoom || 18); poser(ll); }
    repere.on("dragend", function () { poser(repere.getLatLng()); });
    carte.on("click", function (e) { repere.setLatLng(e.latlng); poser(e.latlng); });
    carte.on("focus", function () { carte.scrollWheelZoom.enable(); });
    carte.on("blur", function () { carte.scrollWheelZoom.disable(); });
    function depuisChamps() {
      var la = parseFloat(String(champLat.value).replace(",", ".")), lo = parseFloat(String(champLng.value).replace(",", "."));
      if (!isNaN(la) && !isNaN(lo) && Math.abs(la) <= 90 && Math.abs(lo) <= 180) placer(la, lo, carte.getZoom());
    }
    champLat.addEventListener("change", depuisChamps); champLng.addEventListener("change", depuisChamps);
    var champLien = document.getElementById("position-lien"), boutonLien = document.getElementById("position-lien-bouton");
    function depuisLien() {
      var texte = champLien.value.trim(); if (!texte) return;
      var corps = new FormData(); corps.append("lien", texte); corps.append("csrf", boite.dataset.csrf);
      boutonLien.disabled = true; dire("Recherche de la position…", "");
      fetch(boite.dataset.urlPosition, { method: "POST", body: corps, credentials: "same-origin" })
        .then(function (r) { return r.json(); })
        .then(function (d) { boutonLien.disabled = false; if (d.ok) { placer(d.lat, d.lng, 18); champLien.value = ""; } else { dire(d.message || "Ce lien ne donne pas de position. Ouvrez la maison dans Google Maps, touchez « Partager » et collez le lien.", "erreur"); } })
        .catch(function () { boutonLien.disabled = false; dire("La position n'a pas pu être lue. Vérifiez la connexion puis réessayez.", "erreur"); });
    }
    boutonLien.addEventListener("click", depuisLien);
    champLien.addEventListener("keydown", function (e) { if (e.key === "Enter") { e.preventDefault(); depuisLien(); } });
    // la carte se redessine quand on rouvre la section
    if (section) section.addEventListener("toggle", function () { if (section.open) setTimeout(function () { carte.invalidateSize(); }, 50); });
    setTimeout(function () { carte.invalidateSize(); }, 200);
  }
  if (document.readyState === "complete") lancer(); else window.addEventListener("load", lancer);
})();

// Administration installable : meme service worker que le site, bandeau « Installer »
(function () {
  if ("serviceWorker" in navigator && location.protocol === "https:") navigator.serviceWorker.register("/sw.js").catch(function () {});
  var bandeau = document.getElementById("admin-installer"); if (!bandeau) return;
  var deja = window.matchMedia("(display-mode: standalone)").matches || navigator.standalone === true;
  var refuse = parseInt(localStorage.getItem("admin-installer-refuse") || "0", 10);
  if (deja || (refuse && Date.now() - refuse < 14 * 86400000)) return;
  var bouton = bandeau.querySelector("[data-installer]"), fermer = bandeau.querySelector("[data-installer-fermer]");
  var invite = null, ios = /iPhone|iPad|iPod/.test(navigator.userAgent);
  window.addEventListener("beforeinstallprompt", function (e) { e.preventDefault(); invite = e; bandeau.hidden = false; });
  if (ios && /Safari/.test(navigator.userAgent) && !/CriOS|FxiOS/.test(navigator.userAgent)) {
    bandeau.querySelector(".admin-installer-ios").hidden = false; bandeau.querySelector(".admin-installer-android").hidden = true; bouton.hidden = true; bandeau.hidden = false;
  }
  bouton.addEventListener("click", function () { if (!invite) return; invite.prompt(); invite.userChoice.then(function () { bandeau.hidden = true; }); });
  fermer.addEventListener("click", function () { bandeau.hidden = true; localStorage.setItem("admin-installer-refuse", String(Date.now())); });
})();


// Menu de l'administration sur telephone : tiroir ouvert par le bouton du haut ou l'onglet « Menu »
(function () {
  var nav = document.getElementById("admin-nav"), voile = document.getElementById("admin-voile"), bouton = document.getElementById("admin-menu-bouton");
  if (!nav || !voile || !bouton) return;
  function ouvrir(etat) {
    document.body.classList.toggle("menu-ouvert", etat); voile.hidden = !etat; bouton.setAttribute("aria-expanded", etat ? "true" : "false");
    if (etat) { var actif = nav.querySelector('a[aria-current="page"]'); if (actif) actif.scrollIntoView({ block: "center" }); }
  }
  bouton.addEventListener("click", function () { ouvrir(!document.body.classList.contains("menu-ouvert")); });
  document.querySelectorAll("[data-ouvrir-menu]").forEach(function (b) { b.addEventListener("click", function () { ouvrir(true); }); });
  voile.addEventListener("click", function () { ouvrir(false); });
  document.addEventListener("keydown", function (e) { if (e.key === "Escape") ouvrir(false); });
  nav.querySelectorAll("a").forEach(function (a) { a.addEventListener("click", function () { ouvrir(false); }); });
})();

// Tableaux en cartes sur telephone : chaque cellule recoit le libelle de sa colonne (data-l)
(function () {
  document.querySelectorAll("table").forEach(function (table) {
    if (table.closest("#calendrier") || table.classList.contains("brut")) return;
    var tetes = table.tHead ? Array.prototype.map.call(table.tHead.rows[0].cells, function (th) { return th.textContent.trim(); }) : [];
    if (!tetes.length) return;
    table.classList.add("cartes");
    Array.prototype.forEach.call(table.tBodies, function (corps) {
      Array.prototype.forEach.call(corps.rows, function (tr) {
        Array.prototype.forEach.call(tr.cells, function (td, i) {
          td.setAttribute("data-l", tetes[i] || "");
          if (!td.textContent.trim() && !td.querySelector("img,svg,input,button,a")) { td.classList.add("vide-mobile"); return; }
          if (td.querySelector("input:not([type=hidden]):not([type=checkbox]),select,textarea")) td.classList.add("saisie");
          else if (td.textContent.trim().length > 60) td.classList.add("bloc");
          var v = document.createElement("span"); v.className = "v";
          while (td.firstChild) v.appendChild(td.firstChild);
          td.appendChild(v);
        });
      });
    });
  });
})();
