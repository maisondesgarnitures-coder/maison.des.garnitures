/* Dar Kelibia : le JavaScript du site public. Sans dependance. */
(function () {
  "use strict";
  var langue = document.body.dataset.langue || "fr";
  var T = {
    fr: { nuits: "nuits", nuit: "nuit", tnd: "DT", acompte: "Acompte", solde: "Solde à l'arrivée", moy: "moy.", compare: "maison(s) à comparer", max: "3 maisons maximum", jours: ["L", "M", "M", "J", "V", "S", "D"], remise: "Tarif au mois" },
    en: { nuits: "nights", nuit: "night", tnd: "TND", acompte: "Deposit", solde: "Balance on arrival", moy: "avg.", compare: "house(s) to compare", max: "3 houses maximum", jours: ["M", "T", "W", "T", "F", "S", "S"], remise: "Monthly rate" },
    ar: { nuits: "ليالٍ", nuit: "ليلة", tnd: "د.ت", acompte: "التسبقة", solde: "الباقي عند الوصول", moy: "معدل", compare: "بيت/بيوت للمقارنة", max: "3 بيوت كحد أقصى", jours: ["ن", "ث", "ر", "خ", "ج", "س", "ح"], remise: "السعر الشهري" }
  }[langue] || {};
  var MOMENTS = {
    fr: { aube: "Aube sur Kélibia", matin: "Matin à Kélibia", midi: "Plein soleil à Kélibia", dore: "Heure dorée à Kélibia", nuit: "Nuit sur Kélibia" },
    en: { aube: "Dawn over Kelibia", matin: "Morning in Kelibia", midi: "High noon in Kelibia", dore: "Golden hour in Kelibia", nuit: "Night over Kelibia" },
    ar: { aube: "الفجر في قليبية", matin: "الصباح في قليبية", midi: "الظهيرة في قليبية", dore: "الساعة الذهبية في قليبية", nuit: "الليل في قليبية" }
  }[langue];
  function prix(n) { return String(Math.round(n)).replace(/\B(?=(\d{3})+(?!\d))/g, "\u202f"); }
  function $(s, r) { return (r || document).querySelector(s); }
  function $$(s, r) { return Array.prototype.slice.call((r || document).querySelectorAll(s)); }

  /* --- Horloge solaire : l'heure de Kelibia, la palette qui suit -------- */
  function minutes(hm) { var p = hm.split(":"); return parseInt(p[0], 10) * 60 + parseInt(p[1], 10); }
  function heureKelibia() {
    try {
      var f = new Intl.DateTimeFormat("fr-FR", { timeZone: "Africa/Tunis", hour: "2-digit", minute: "2-digit", hour12: false });
      return f.format(new Date()).replace("h", ":");
    } catch (e) { var d = new Date(); return ("0" + d.getHours()).slice(-2) + ":" + ("0" + d.getMinutes()).slice(-2); }
  }
  function majHorloge() {
    var lever = minutes(document.body.dataset.lever), coucher = minutes(document.body.dataset.coucher);
    var h = heureKelibia(), m = minutes(h);
    var moment;
    if (m < lever - 50 || m > coucher + 40) moment = "nuit";
    else if (m < lever + 70) moment = "aube";
    else if (m < lever + 270) moment = "matin";
    else if (m < coucher - 100) moment = "midi";
    else moment = "dore";
    var html = document.documentElement;
    if (!html.classList.contains("moment-" + moment)) {
      html.className = html.className.replace(/moment-\w+/g, "").trim() + " moment-" + moment;
      var nom = $("#moment-nom"); if (nom && MOMENTS) nom.textContent = MOMENTS[moment];
    }
    var heure = $("#moment-heure"); if (heure) heure.textContent = h;
    var astre = $("#astre");
    if (astre) {
      var t = (m - lever) / Math.max(1, coucher - lever);
      if (moment === "nuit") { var n = ((m - coucher + 1440) % 1440) / Math.max(1, (lever + 1440 - coucher) % 1440 || 1); t = n; }
      t = Math.max(0, Math.min(1, t));
      astre.setAttribute("cx", 120 + t * 960);
      astre.setAttribute("cy", 74 - Math.sin(t * Math.PI) * 58);
    }
  }
  majHorloge(); setInterval(majHorloge, 60000);

  /* --- Navigation mobile --------------------------------------------------- */
  var bouton = $("#nav-bouton"), menu = $("#menu");
  if (bouton && menu) bouton.addEventListener("click", function () {
    var ouvert = menu.classList.toggle("ouvert"); bouton.setAttribute("aria-expanded", ouvert ? "true" : "false");
  });

  /* --- Favoris (localStorage, sans compte) -------------------------------- */
  function lire(cle) { try { return JSON.parse(localStorage.getItem(cle) || "[]"); } catch (e) { return []; } }
  function ecrire(cle, v) { try { localStorage.setItem(cle, JSON.stringify(v)); } catch (e) {} }
  function majFavoris() {
    var fav = lire("dk_favoris");
    $$(".coeur").forEach(function (c) {
      var actif = fav.indexOf(c.dataset.slug) !== -1;
      c.setAttribute("aria-pressed", actif ? "true" : "false");
      c.firstChild.nodeValue = actif ? "♥ " : "♡ ";
    });
    $$(".compteur-favoris").forEach(function (b) { b.textContent = fav.length; b.hidden = fav.length === 0; });
    $$(".nav-favoris").forEach(function (a) { a.href = a.href.split("?")[0] + "?m=" + fav.join(","); });
  }
  document.addEventListener("click", function (e) {
    var c = e.target.closest(".coeur"); if (!c) return;
    var fav = lire("dk_favoris"), i = fav.indexOf(c.dataset.slug);
    if (i === -1) fav.push(c.dataset.slug); else fav.splice(i, 1);
    ecrire("dk_favoris", fav); majFavoris();
  });
  majFavoris();
  var pageFav = $("[data-page-favoris]");
  if (pageFav && pageFav.dataset.pageFavoris === "") { location.replace(location.pathname + "?m=" + lire("dk_favoris").join(",")); }

  /* --- Comparateur (jusqu'a 3 maisons) ------------------------------------ */
  var barre = $("#barre-comparer");
  function majComparer() {
    var cmp = lire("dk_comparer");
    $$(".comparer-ajout").forEach(function (b) { b.classList.toggle("actif", cmp.indexOf(b.dataset.slug) !== -1); });
    if (barre) {
      barre.hidden = cmp.length === 0;
      $(".barre-comparer-texte", barre).textContent = cmp.length + " " + T.compare;
      $("#lien-comparer").href = $("#lien-comparer").href.split("?")[0] + "?m=" + cmp.join(",");
    }
  }
  document.addEventListener("click", function (e) {
    var b = e.target.closest(".comparer-ajout, .comparer-retrait"); if (!b) return;
    var cmp = lire("dk_comparer"), i = cmp.indexOf(b.dataset.slug);
    if (i !== -1) cmp.splice(i, 1); else if (cmp.length >= 3) { alert(T.max); return; } else cmp.push(b.dataset.slug);
    ecrire("dk_comparer", cmp); majComparer();
    if (b.classList.contains("comparer-retrait")) location.replace(location.pathname + "?m=" + cmp.join(","));
  });
  var vider = $("#vider-comparer"); if (vider) vider.addEventListener("click", function () { ecrire("dk_comparer", []); majComparer(); });
  majComparer();
  var pageCmp = $("[data-page-comparer]");
  if (pageCmp && pageCmp.dataset.pageComparer === "") { location.replace(location.pathname + "?m=" + lire("dk_comparer").join(",")); }

  /* --- Partager ------------------------------------------------------------ */
  $$(".partager").forEach(function (b) {
    b.addEventListener("click", function () {
      var data = { title: b.dataset.titre, url: location.href };
      if (navigator.share) { navigator.share(data).catch(function () {}); return; }
      if (navigator.clipboard) navigator.clipboard.writeText(location.href).then(function () { var t = b.textContent; b.textContent = "✓ " + b.dataset.copie; setTimeout(function () { b.textContent = t; }, 1800); });
    });
  });

  /* --- La cote : survol des maisons ---------------------------------------- */
  $$(".cote").forEach(function (cote) {
    var info = $(".cote-info", cote); if (!info) return;
    var img = $("img", info), b = $("b", info), p = $("p", info), s = $("small", info), lien = $("a", info);
    var cache;
    function montrer(pin, e) {
      $$(".cote-pin.actif", cote).forEach(function (x) { x.classList.remove("actif"); }); pin.classList.add("actif");
      img.src = pin.dataset.image; b.textContent = pin.dataset.titre; p.textContent = pin.dataset.accroche;
      s.textContent = pin.dataset.prix + " " + T.tnd + " / " + T.nuit + " · " + pin.dataset.couchages + " · ≈ " + pin.dataset.plage + " min";
      lien.href = pin.getAttribute("href"); info.hidden = false;
      var r = cote.getBoundingClientRect(), pr = pin.getBoundingClientRect();
      var x = pr.left - r.left + pr.width / 2 + 16, y = pr.top - r.top - 20;
      if (x + 300 > r.width) x = pr.left - r.left - 306; if (y + 130 > r.height) y = r.height - 134; if (y < 4) y = 4;
      info.style.left = Math.max(4, x) + "px"; info.style.top = y + "px";
      clearTimeout(cache);
    }
    $$(".cote-pin", cote).forEach(function (pin) {
      pin.addEventListener("mouseenter", function (e) { montrer(pin, e); });
      pin.addEventListener("focus", function (e) { montrer(pin, e); });
      pin.addEventListener("mouseleave", function () { cache = setTimeout(function () { info.hidden = true; pin.classList.remove("actif"); }, 400); });
    });
    info.addEventListener("mouseenter", function () { clearTimeout(cache); });
    info.addEventListener("mouseleave", function () { info.hidden = true; });
  });

  /* --- Calendrier de disponibilites et devis ------------------------------ */
  var cal = $("#calendrier");
  var fArr = $("#f-arrivee"), fDep = $("#f-depart");
  var formDevis = $("#form-devis") || $("#form-reservation");
  var moisNoms = { fr: ["janvier", "février", "mars", "avril", "mai", "juin", "juillet", "août", "septembre", "octobre", "novembre", "décembre"],
                   en: ["January", "February", "March", "April", "May", "June", "July", "August", "September", "October", "November", "December"],
                   ar: ["جانفي", "فيفري", "مارس", "أفريل", "ماي", "جوان", "جويلية", "أوت", "سبتمبر", "أكتوبر", "نوفمبر", "ديسمبر"] }[langue];
  var jours = [];
  function rendreCalendrier() {
    if (!cal || !jours.length) return;
    var a = fArr && fArr.value, d = fDep && fDep.value;
    cal.innerHTML = "";
    var parMois = {};
    jours.forEach(function (j) { var k = j.d.slice(0, 7); (parMois[k] = parMois[k] || []).push(j); });
    Object.keys(parMois).sort().forEach(function (k) {
      var liste = parMois[k], premier = new Date(liste[0].d + "T00:00:00");
      var bloc = document.createElement("div"); bloc.className = "mois";
      bloc.innerHTML = "<h4>" + moisNoms[premier.getMonth()] + " " + premier.getFullYear() + "</h4><div class='jours'>" + T.jours.map(function (x) { return "<span class='ent'>" + x + "</span>"; }).join("") + "</div>";
      var grille = $(".jours", bloc);
      var decal = (premier.getDay() + 6) % 7;
      for (var i = 0; i < decal; i++) { var v = document.createElement("span"); v.className = "jour vide"; grille.appendChild(v); }
      liste.forEach(function (j) {
        var el = document.createElement("button"); el.type = "button"; el.className = "jour" + (j.b ? " bloque" : "") + (j.h && !j.b ? " haute" : "");
        if (a && j.d === a) el.classList.add("choisi"); if (d && j.d === d) el.classList.add("choisi");
        if (a && d && j.d > a && j.d < d) el.classList.add("entre");
        el.dataset.d = j.d; el.innerHTML = parseInt(j.d.slice(8), 10) + "<small>" + j.p + "</small>";
        if (j.b) el.disabled = true;
        grille.appendChild(el);
      });
      cal.appendChild(bloc);
    });
  }
  if (cal) {
    var nbMois = cal.dataset.mois || 3;
    fetch(cal.dataset.url + "?mois=" + nbMois).then(function (r) { return r.json(); }).then(function (data) { jours = data.jours; rendreCalendrier(); }).catch(function () {});
    cal.addEventListener("click", function (e) {
      var j = e.target.closest(".jour"); if (!j || j.disabled || !j.dataset.d || !fArr) return;
      var a = fArr.value, d = fDep.value;
      if (!a || (a && d) || j.dataset.d <= a) { fArr.value = j.dataset.d; fDep.value = ""; }
      else {
        // Refuse un intervalle qui enjambe une nuit bloquee
        var bloque = jours.some(function (x) { return x.b && x.d >= a && x.d < j.dataset.d; });
        if (bloque) { fArr.value = j.dataset.d; fDep.value = ""; } else fDep.value = j.dataset.d;
      }
      rendreCalendrier(); demanderDevis();
    });
  }
  function demanderDevis() {
    if (!formDevis || !fArr || !fDep) return;
    var boite = $("#devis"), err = $("#devis-erreur");
    if (!(fArr.value && fDep.value && fDep.value > fArr.value)) { if (boite) boite.hidden = true; if (err) err.hidden = true; return; }
    fetch(formDevis.dataset.url + "?arrivee=" + fArr.value + "&depart=" + fDep.value).then(function (r) { return r.json().then(function (j) { return { ok: r.ok, j: j }; }); }).then(function (res) {
      if (!res.ok) { if (boite) boite.hidden = true; if (err) { err.textContent = res.j.erreur; err.hidden = false; } return; }
      if (err) err.hidden = true;
      var dv = res.j;
      if (boite) {
        boite.innerHTML = "<p><span>" + dv.nuits + " " + T.nuits + " · " + T.moy + " " + prix(dv.moyenne) + " " + T.tnd + "</span><b>" + prix(dv.total) + " " + T.tnd + "</b></p>" +
          (dv.remise_mois ? "<p class='devis-remise'><span>" + T.remise + "</span><b>− " + prix(dv.remise_mois) + " " + T.tnd + "</b></p>" : "") +
          "<p class='devis-acompte'><span>" + T.acompte + "</span><b>" + prix(dv.acompte) + " " + T.tnd + "</b></p><p class='devis-solde'><span>" + T.solde + "</span><b>" + prix(dv.solde) + " " + T.tnd + "</b></p>";
        boite.hidden = false;
      }
    }).catch(function () {});
  }
  if (fArr && fDep) {
    fArr.addEventListener("change", function () { if (fDep.value && fDep.value <= fArr.value) fDep.value = ""; fDep.min = fArr.value; rendreCalendrier(); demanderDevis(); });
    fDep.addEventListener("change", function () { rendreCalendrier(); demanderDevis(); });
    if (fArr.value && fDep.value && !$("#devis p")) demanderDevis();
  }
})();
