/* Le JavaScript du site public. Sans dependance. */
(function () {
  "use strict";
  var langue = document.body.dataset.langue || "fr";
  var T = {
    fr: { nuits: "nuits", nuit: "nuit", tnd: "DT", acompte: "Acompte", solde: "Solde à l'arrivée", moy: "moy.", compare: "maison(s) à comparer", max: "3 maisons maximum", jours: ["L", "M", "M", "J", "V", "S", "D"], remise: "Tarif au mois" },
    en: { nuits: "nights", nuit: "night", tnd: "TND", acompte: "Deposit", solde: "Balance on arrival", moy: "avg.", compare: "house(s) to compare", max: "3 houses maximum", jours: ["M", "T", "W", "T", "F", "S", "S"], remise: "Monthly rate" },
    ar: { nuits: "ليالٍ", nuit: "ليلة", tnd: "د.ت", acompte: "التسبقة", solde: "الباقي عند الوصول", moy: "معدل", compare: "بيت/بيوت للمقارنة", max: "3 بيوت كحد أقصى", jours: ["ن", "ث", "ر", "خ", "ج", "س", "ح"], remise: "السعر الشهري" }
  }[langue] || {};
  var MOMENTS = {
    fr: { aube: "Aube sur la côte", matin: "Matin sur la côte", midi: "Plein soleil", dore: "Heure dorée", nuit: "Nuit sur la côte" },
    en: { aube: "Dawn over the coast", matin: "Morning on the coast", midi: "High noon", dore: "Golden hour", nuit: "Night over the coast" },
    ar: { aube: "الفجر على الساحل", matin: "الصباح على الساحل", midi: "الظهيرة", dore: "الساعة الذهبية", nuit: "الليل على الساحل" }
  }[langue];
  function prix(n) { return String(Math.round(n)).replace(/\B(?=(\d{3})+(?!\d))/g, "\u202f"); }
  function $(s, r) { return (r || document).querySelector(s); }
  function $$(s, r) { return Array.prototype.slice.call((r || document).querySelectorAll(s)); }

  /* --- Horloge solaire : l'heure de Tunisie, la palette qui suit -------- */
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

  /* --- Calendrier de disponibilites et devis (facon grande plateforme) ----- */
  var TC = {
    fr: { fois: "× %d nuits", total: "Total", min: "Séjour minimum : %d nuits", apres: "À régler après confirmation", ajouter: "Ajouter une date", nuits: "nuits" },
    en: { fois: "× %d nights", total: "Total", min: "Minimum stay: %d nights", apres: "Due after confirmation", ajouter: "Add date", nuits: "nights" },
    ar: { fois: "× %d ليالٍ", total: "المجموع", min: "الحد الأدنى للإقامة: %d ليالٍ", apres: "يُدفع بعد التأكيد", ajouter: "أضف تاريخاً", nuits: "ليالٍ" }
  }[langue] || {};
  var fArr = $("#f-arrivee"), fDep = $("#f-depart");
  var formDevis = $("#form-devis") || $("#form-reservation");
  var moisNoms = { fr: ["janvier", "février", "mars", "avril", "mai", "juin", "juillet", "août", "septembre", "octobre", "novembre", "décembre"],
                   en: ["January", "February", "March", "April", "May", "June", "July", "August", "September", "October", "November", "December"],
                   ar: ["جانفي", "فيفري", "مارس", "أفريل", "ماي", "جوان", "جويلية", "أوت", "سبتمبر", "أكتوبر", "نوفمبر", "ديسمبر"] }[langue];
  var moisCourts = { fr: ["janv.", "févr.", "mars", "avr.", "mai", "juin", "juil.", "août", "sept.", "oct.", "nov.", "déc."],
                     en: ["Jan", "Feb", "Mar", "Apr", "May", "Jun", "Jul", "Aug", "Sep", "Oct", "Nov", "Dec"], ar: null }[langue] || moisNoms;
  var calendriers = $$(".calendrier[data-url]");
  var jours = [], parMois = {}, clesMois = [], sejourMin = parseInt((document.querySelector("[data-sejour-min]") || {}).dataset ? document.querySelector("[data-sejour-min]").dataset.sejourMin : "1", 10) || 1;
  var survol = null;
  function fmt(iso) { if (!iso) return ""; var d = new Date(iso + "T00:00:00"); return d.getDate() + " " + moisCourts[d.getMonth()] + (langue === "en" ? "" : "") + " " + d.getFullYear(); }
  function premierBloqueApres(a) { for (var i = 0; i < jours.length; i++) if (jours[i].d > a && jours[i].b) return jours[i].d; return "9999-12-31"; }
  function rendreUn(cal) {
    if (!jours.length) return;
    var nb = parseInt(cal.dataset.mois || "2", 10), depart = parseInt(cal.dataset.depart || "0", 10);
    depart = Math.max(0, Math.min(depart, clesMois.length - nb));
    cal.dataset.depart = depart;
    var a = fArr && fArr.value, d = fDep && fDep.value;
    var finProv = d || (a && survol && survol > a ? survol : null);
    var limite = a && !d ? premierBloqueApres(a) : null;
    cal.innerHTML = "";
    var nav = document.createElement("div"); nav.className = "cal-nav";
    nav.innerHTML = "<button type='button' class='cal-prec' aria-label='←' " + (depart === 0 ? "disabled" : "") + ">‹</button><button type='button' class='cal-suiv' aria-label='→' " + (depart + nb >= clesMois.length ? "disabled" : "") + ">›</button>";
    cal.appendChild(nav);
    var corps = document.createElement("div"); corps.className = "cal-mois"; cal.appendChild(corps);
    clesMois.slice(depart, depart + nb).forEach(function (k) {
      var liste = parMois[k], premier = new Date(liste[0].d + "T00:00:00");
      var bloc = document.createElement("div"); bloc.className = "mois";
      bloc.innerHTML = "<h4>" + moisNoms[premier.getMonth()] + " " + premier.getFullYear() + "</h4><div class='jours'>" + T.jours.map(function (x) { return "<span class='ent'>" + x + "</span>"; }).join("") + "</div>";
      var grille = $(".jours", bloc);
      var decal = (premier.getDay() + 6) % 7;
      for (var i = 0; i < decal; i++) { var v = document.createElement("span"); v.className = "jour vide"; grille.appendChild(v); }
      liste.forEach(function (j) {
        var el = document.createElement("button"); el.type = "button";
        var interdit = j.b || (limite && (j.d < a || j.d > limite));
        // La nuit de depart peut tomber sur un jour bloque (on part le matin) : on l'autorise si c'est le premier bloque
        if (limite && j.d === limite && j.d > a) interdit = false;
        el.className = "jour" + (interdit ? " bloque" : "") + (j.h && !j.b ? " haute" : "");
        if (a && j.d === a) el.classList.add("choisi", "debut");
        if (finProv && j.d === finProv) el.classList.add("choisi", "fin");
        if (a && finProv && j.d > a && j.d < finProv) el.classList.add("entre");
        el.dataset.d = j.d; el.innerHTML = (j.b ? "<s>" : "<span>") + parseInt(j.d.slice(8), 10) + (j.b ? "</s>" : "</span>") + (j.b ? "" : "<small>" + j.p + "</small>");
        if (interdit) el.disabled = true;
        grille.appendChild(el);
      });
      corps.appendChild(bloc);
    });
  }
  function rendreCalendrier() { calendriers.forEach(rendreUn); majAffichage(); }
  function majAffichage() {
    var a = fArr && fArr.value, d = fDep && fDep.value;
    var affA = $("#aff-arrivee"), affD = $("#aff-depart");
    if (affA) affA.textContent = a ? fmt(a) : affA.dataset.vide;
    if (affD) affD.textContent = d ? fmt(d) : affD.dataset.vide;
    var barre = $("#barre-dates");
    if (barre && a && d) barre.textContent = fmt(a) + " → " + fmt(d);
  }
  if (calendriers.length) {
    fetch(calendriers[0].dataset.url + "?mois=12").then(function (r) { return r.json(); }).then(function (data) {
      jours = data.jours; sejourMin = data.sejour_min || sejourMin;
      jours.forEach(function (j) { var k = j.d.slice(0, 7); (parMois[k] = parMois[k] || []).push(j); });
      clesMois = Object.keys(parMois).sort();
      // On ouvre sur le mois de l'arrivee choisie, s'il y en a une
      if (fArr && fArr.value) { var idx = clesMois.indexOf(fArr.value.slice(0, 7)); if (idx > 0) calendriers.forEach(function (c) { c.dataset.depart = idx; }); }
      rendreCalendrier();
    }).catch(function () {});
    calendriers.forEach(function (cal) {
      cal.addEventListener("click", function (e) {
        var nav = e.target.closest(".cal-prec, .cal-suiv");
        if (nav) { cal.dataset.depart = parseInt(cal.dataset.depart || "0", 10) + (nav.classList.contains("cal-prec") ? -1 : 1); rendreUn(cal); return; }
        var j = e.target.closest(".jour"); if (!j || j.disabled || !j.dataset.d || !fArr) return;
        var a = fArr.value, d = fDep.value;
        if (!a || (a && d) || j.dataset.d <= a) { fArr.value = j.dataset.d; fDep.value = ""; if (fDep.type === "date") fDep.min = jourPlus(j.dataset.d, sejourMin); }
        else { fDep.value = j.dataset.d; }
        survol = null;
        rendreCalendrier(); demanderDevis();
        if (fArr.value && fDep.value && cal.id === "calendrier-encart") { setTimeout(fermerPopover, 350); }
      });
      cal.addEventListener("mouseover", function (e) {
        var j = e.target.closest(".jour"); if (!j || !j.dataset.d || !fArr || !fArr.value || fDep.value) return;
        if (survol !== j.dataset.d) { survol = j.dataset.d; rendreUn(cal); }
      });
      cal.addEventListener("mouseleave", function () { if (survol) { survol = null; rendreUn(cal); } });
    });
    $$("[data-effacer]").forEach(function (b) { b.addEventListener("click", function () { if (fArr) { fArr.value = ""; fDep.value = ""; } rendreCalendrier(); demanderDevis(); }); });
  }
  /* Le petit calendrier qui s'ouvre sous les dates de l'encart */
  var popover = $("#cal-popover");
  var lienCal = $("#ouvrir-calendrier");
  function ouvrirPopover() { if (!popover) return; popover.hidden = false; if (lienCal) lienCal.setAttribute("aria-expanded", "true"); }
  function fermerPopover() { if (!popover) return; popover.hidden = true; if (lienCal) lienCal.setAttribute("aria-expanded", "false"); }
  /* Les cases Arrivee / Depart sont de vrais champs de date : le telephone ouvre et referme lui-meme son selecteur */
  function jourPlus(iso, n) { var d = new Date(iso + "T12:00:00"); d.setDate(d.getDate() + n); return d.toISOString().slice(0, 10); }
  var sejourMin = parseInt((formDevis && formDevis.dataset.min) || "1", 10) || 1;
  if (fArr && fArr.type === "date") {
    fArr.addEventListener("change", function () {
      if (fArr.value) { fDep.min = jourPlus(fArr.value, sejourMin); if (fDep.value && fDep.value < fDep.min) fDep.value = ""; }
      rendreCalendrier(); demanderDevis();
    });
    fDep.addEventListener("change", function () { if (fArr.value && fDep.value && fDep.value <= fArr.value) { fDep.value = ""; } rendreCalendrier(); demanderDevis(); });
    if (fArr.value) fDep.min = jourPlus(fArr.value, sejourMin);
  }
  /* Le grand calendrier avec les prix : un appui sur le lien l'ouvre, un deuxieme le referme */
  if (lienCal) lienCal.addEventListener("click", function () { if (popover.hidden) ouvrirPopover(); else fermerPopover(); });
  $$("#cal-fermer, #cal-fermer-haut").forEach(function (b) { b.addEventListener("click", fermerPopover); });
  /* Un appui en dehors du calendrier le referme aussi */
  document.addEventListener("click", function (e) {
    if (!popover || popover.hidden) return;
    if (popover.contains(e.target) || e.target.closest("#ouvrir-calendrier")) return;
    fermerPopover();
  }, true); /* phase de capture : le calendrier se redessine au clic et le jour touche disparait du document */
  document.addEventListener("keydown", function (e) { if (e.key === "Escape") fermerPopover(); });
  var formEncart = $("#form-devis");
  if (formEncart) formEncart.addEventListener("submit", function (e) {
    if (!(fArr.value && fDep.value)) { e.preventDefault(); (fArr.value ? fDep : fArr).focus(); $("#dates-boite").classList.add("secoue"); setTimeout(function () { $("#dates-boite").classList.remove("secoue"); }, 500); }
  });
  /* Compteur de voyageurs */
  $$(".compteur-mini").forEach(function (c) {
    var input = $("input", c);
    $("[data-moins]", c).addEventListener("click", function () { input.stepDown(); input.dispatchEvent(new Event("change", { bubbles: true })); });
    $("[data-plus]", c).addEventListener("click", function () { input.stepUp(); input.dispatchEvent(new Event("change", { bubbles: true })); });
  });
  /* Le devis, recalcule a chaque changement de dates */
  function demanderDevis() {
    if (!formDevis || !fArr || !fDep) return;
    var boite = $("#devis"), err = $("#devis-erreur");
    if (!(fArr.value && fDep.value && fDep.value > fArr.value)) { if (boite) boite.hidden = true; if (err) err.hidden = true; return; }
    fetch(formDevis.dataset.url + "?arrivee=" + fArr.value + "&depart=" + fDep.value).then(function (r) { return r.json().then(function (j) { return { ok: r.ok, j: j }; }); }).then(function (res) {
      if (!res.ok) { if (boite) boite.hidden = true; if (err) { err.textContent = res.j.erreur; err.hidden = false; } return; }
      if (err) err.hidden = true;
      var dv = res.j;
      if (boite) {
        boite.innerHTML = "<p><span>" + prix(dv.moyenne) + " " + T.tnd + " " + TC.fois.replace("%d", dv.nuits) + "</span><b>" + prix(dv.total + (dv.remise_mois || 0)) + " " + T.tnd + "</b></p>" +
          (dv.remise_mois ? "<p class='devis-remise'><span>" + T.remise + "</span><b>− " + prix(dv.remise_mois) + " " + T.tnd + "</b></p>" : "") +
          "<p class='devis-total'><span>" + TC.total + "</span><b>" + prix(dv.total) + " " + T.tnd + "</b></p>" +
          "<p class='devis-acompte'><span>" + T.acompte + "</span><b>" + prix(dv.acompte) + " " + T.tnd + "</b></p><p class='devis-solde'><span>" + T.solde + "</span><b>" + prix(dv.solde) + " " + T.tnd + "</b></p>";
        boite.hidden = false;
      }
      var bp = $("#barre-prix"); if (bp) bp.textContent = prix(dv.total) + " " + T.tnd;
    }).catch(function () {});
  }
  if (fArr && fDep) {
    fArr.addEventListener("change", function () { if (fDep.value && fDep.value <= fArr.value) fDep.value = ""; fDep.min = fArr.value; rendreCalendrier(); demanderDevis(); });
    fDep.addEventListener("change", function () { rendreCalendrier(); demanderDevis(); });
    if (fArr.value && fDep.value && !$("#devis p")) demanderDevis();
  }
  /* Page de confirmation : le recap suit le choix acompte / totalite */
  $$("input[name=paiement_choix]").forEach(function (r) {
    r.addEventListener("change", function () {
      var ap = $("#recap-a-payer"), so = $("#recap-solde"); if (!ap) return;
      ap.textContent = ap.dataset[r.value] + " " + T.tnd; so.textContent = so.dataset[r.value] + " " + T.tnd;
    });
  });
})();

// Compte a rebours du paiement (reservation instantanee) : mm:ss, puis le texte « delai depasse »
(function () {
  var el = document.querySelector("[data-compte-a-rebours]"); if (!el) return;
  var fin = new Date(el.dataset.compteARebours).getTime(), aff = el.querySelector(".compte-a-rebours");
  function deux(n) { return (n < 10 ? "0" : "") + n; }
  function tic() {
    var reste = Math.floor((fin - Date.now()) / 1000);
    if (reste <= 0) { el.textContent = el.dataset.expire; el.classList.add("paiement-echu"); clearInterval(h); setTimeout(function () { location.reload(); }, 4000); return; }
    var hh = Math.floor(reste / 3600), mm = Math.floor((reste % 3600) / 60), ss = reste % 60;
    aff.textContent = (hh ? hh + " h " : "") + deux(mm) + ":" + deux(ss);
    if (reste < 120) el.classList.add("paiement-urgent");
  }
  tic(); var h = setInterval(tic, 1000);
})();

// Etape equipements de l'hote : les precisions (nombre de TV, de climatiseurs) suivent la case
(function () {
  var cases = document.querySelectorAll("input[data-precision]"); if (!cases.length) return;
  cases.forEach(function (c) {
    var bloc = document.getElementById(c.dataset.precision); if (!bloc) return;
    c.addEventListener("change", function () { bloc.hidden = !c.checked; });
  });
})();

// Periode de location : les champs de saison suivent le choix « toute l'annee » / « une saison »
(function () {
  var radios = document.querySelectorAll("input[data-saison]"), bloc = document.getElementById("saison-champs"); if (!radios.length || !bloc) return;
  radios.forEach(function (r) { r.addEventListener("change", function () { bloc.hidden = !document.querySelector("input[data-saison='on']").checked; }); });
})();

// Etape type de l'hote : la question « meuble ? » n'apparait que pour une location a l'annee
(function () {
  var radios = document.querySelectorAll("input[data-mode]"), bloc = document.getElementById("bloc-meuble"), blocColoc = document.getElementById("bloc-coloc"); if (!radios.length || !bloc) return;
  function majBlocs() {
    var coloc = document.querySelector("input[data-mode='coloc']"), annee = document.querySelector("input[data-mode='annee']");
    var estColoc = !!(coloc && coloc.checked);
    bloc.hidden = !(estColoc || (annee && annee.checked));
    // entree et compteurs : la reponse est demandee pour une location a l'annee seulement
    var requis = !!(annee && annee.checked), vus = {};
    bloc.querySelectorAll("input[data-requis-annee]").forEach(function (i) { i.required = requis && !vus[i.name]; vus[i.name] = true; });
    if (blocColoc) blocColoc.hidden = !estColoc;
  }
  radios.forEach(function (r) { r.addEventListener("change", majBlocs); });
})();


// Application installable : enregistrement du service worker et bandeau « Installer l'application »
(function () {
  if ("serviceWorker" in navigator && location.protocol === "https:") {
    navigator.serviceWorker.register("/sw.js").catch(function () {});
  }
  var bandeau = document.getElementById("bandeau-installer"); if (!bandeau) return;
  var deja = window.matchMedia("(display-mode: standalone)").matches || navigator.standalone === true;
  var refuse = localStorage.getItem("installer-refuse"); if (refuse && Date.now() - parseInt(refuse, 10) < 14 * 86400000) refuse = true; else refuse = false;
  if (deja || refuse) return;
  var bouton = bandeau.querySelector("[data-installer]"), fermer = bandeau.querySelector("[data-installer-fermer]"), aideIos = bandeau.querySelector(".installer-ios");
  var invite = null, ios = /iPhone|iPad|iPod/.test(navigator.userAgent) && !window.MSStream;
  function montrer() { if (sessionStorage.getItem("installer-vu")) return; sessionStorage.setItem("installer-vu", "1"); bandeau.hidden = false; }
  window.addEventListener("beforeinstallprompt", function (e) { e.preventDefault(); invite = e; montrer(); });
  if (ios && /Safari/.test(navigator.userAgent) && !/CriOS|FxiOS/.test(navigator.userAgent)) { aideIos.hidden = false; bouton.hidden = true; setTimeout(montrer, 2500); }
  bouton.addEventListener("click", function () {
    if (!invite) return; invite.prompt();
    invite.userChoice.then(function () { bandeau.hidden = true; invite = null; });
  });
  fermer.addEventListener("click", function () { bandeau.hidden = true; localStorage.setItem("installer-refuse", String(Date.now())); });
  window.addEventListener("appinstalled", function () { bandeau.hidden = true; });
})();

/* Champ telephone : l'indicatif +216 s'efface si la personne tape un numero etranger (+ ou 00). */
document.querySelectorAll("[data-tel]").forEach(function (bloc) {
  var champ = bloc.querySelector("input"); if (!champ) return;
  function maj() { var v = champ.value.trim(); bloc.classList.toggle("tel-etranger", /^(\+|00)/.test(v) && !/^(\+216|00216)/.test(v)); }
  champ.addEventListener("input", maj); maj();
});

// Le film de l'accueil : pas de lecture si le visiteur economise ses donnees ou refuse les animations,
// et en pause des qu'il sort de l'ecran (batterie).
(function () {
  var v = document.querySelector(".hero-video"); if (!v) return;
  var c = navigator.connection || {};
  var sobre = c.saveData || /(^|-)2g$/.test(c.effectiveType || "") || (window.matchMedia && window.matchMedia("(prefers-reduced-motion: reduce)").matches);
  if (sobre) { v.removeAttribute("autoplay"); v.preload = "none"; try { v.pause(); } catch (e) {} return; }
  function lire() { var p = v.play(); if (p && p.catch) p.catch(function () {}); }
  if ("IntersectionObserver" in window) {
    new IntersectionObserver(function (es) { es.forEach(function (e) { if (e.isIntersecting) lire(); else v.pause(); }); }, { threshold: 0.05 }).observe(v);
  }
  document.addEventListener("visibilitychange", function () { if (document.hidden) v.pause(); else lire(); });
})();

// Un formulaire ne part qu'une fois : un double appui (ou un appui d'impatience pendant un enregistrement un peu long)
// ne lance pas un second enregistrement en parallele du premier.
document.addEventListener("submit", function (e) {
  var f = e.target; if (!f || !f.getAttribute || (f.getAttribute("method") || "").toLowerCase() !== "post") return;
  if (f.dataset.envoi === "1") { e.preventDefault(); return; }
  setTimeout(function () {
    if (e.defaultPrevented) return;
    f.dataset.envoi = "1"; f.classList.add("envoi-en-cours");
    setTimeout(function () { delete f.dataset.envoi; f.classList.remove("envoi-en-cours"); }, 60000);
  }, 0);
});
window.addEventListener("pageshow", function () {
  document.querySelectorAll("form.envoi-en-cours").forEach(function (f) { delete f.dataset.envoi; f.classList.remove("envoi-en-cours"); });
});

// Toutes les photos d'une maison : la grille n'en montre que cinq, la visionneuse les montre toutes.
(function () {
  var v = document.getElementById("visionneuse");
  if (!v || !v.showModal) return;
  var images = v.querySelectorAll("img");
  function ouvrir(i) {
    v.showModal();
    var img = images[i] || images[0];
    v.scrollTop = 0;
    if (i > 0 && img) {
      img.scrollIntoView();
      if (!img.complete) img.addEventListener("load", function () { img.scrollIntoView(); }, { once: true });
    }
  }
  document.querySelectorAll(".galerie-multi .galerie-item").forEach(function (a, i) {
    a.addEventListener("click", function (e) { e.preventDefault(); ouvrir(i); });
  });
  var bouton = document.querySelector(".galerie-tout");
  if (bouton) { bouton.hidden = false; bouton.addEventListener("click", function () { ouvrir(0); }); }
  v.querySelector(".visionneuse-fermer").addEventListener("click", function () { v.close(); });
})();
