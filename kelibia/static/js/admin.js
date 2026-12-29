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
