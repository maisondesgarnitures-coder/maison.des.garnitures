/* L'espace hote (assistant d'annonce et simulateur de revenus). */
(function () {
  "use strict";
  function $(s, r) { return (r || document).querySelector(s); }
  function $$(s, r) { return Array.prototype.slice.call((r || document).querySelectorAll(s)); }
  function prix(n) { return String(Math.round(n)).replace(/\B(?=(\d{3})+(?!\d))/g, "\u202f"); }

  /* --- Simulateur de revenus (page Proprietaires) ----------------------- */
  var sim = $("#simulateur");
  if (sim) {
    var commission = parseInt(sim.dataset.commission || "12", 10) / 100;
    var nuits = $("#sim-nuits-input"), tarif = $("#sim-prix-input");
    function calcul() {
      $("#sim-nuits").textContent = nuits.value;
      $("#sim-prix").textContent = tarif.value;
      $("#sim-total").textContent = prix(nuits.value * tarif.value * (1 - commission));
    }
    nuits.addEventListener("input", calcul); tarif.addEventListener("input", calcul); calcul();
  }

  /* --- Etape « type » : les quartiers suivent la destination choisie ------- */
  var choixDest = $("#choix-destination"), choixQ = $("#choix-quartier");
  if (choixDest && choixQ) {
    function filtrerQuartiers() {
      var coche = $("input:checked", choixDest); var cle = coche ? coche.value : "";
      $$("label", choixQ).forEach(function (l) {
        var visible = !cle || l.dataset.destination === cle;
        l.hidden = !visible;
        var r = $("input", l); if (!visible && r.checked) r.checked = false;
      });
    }
    $$("input", choixDest).forEach(function (r) { r.addEventListener("change", filtrerQuartiers); });
    filtrerQuartiers();
  }

  /* --- Etape « lieu » : poser le repere sur la maison -------------------- */
  var lieu = $("#choix-lieu");
  if (lieu && window.L) {
    var defaut = lieu.dataset.defaut === "1";
    var lat = parseFloat(defaut ? lieu.dataset.quartierLat : lieu.dataset.lat);
    var lng = parseFloat(defaut ? lieu.dataset.quartierLng : lieu.dataset.lng);
    var carte = L.map($(".choix-lieu-carte", lieu), { zoomControl: true }).setView([lat, lng], defaut ? parseInt(lieu.dataset.zoom || "15", 10) : 17);
    var fonds = {
      plan: L.tileLayer("https://{s}.tile.openstreetmap.org/{z}/{x}/{y}.png", { maxZoom: 19, attribution: "© OpenStreetMap" }),
      satellite: L.tileLayer("https://server.arcgisonline.com/ArcGIS/rest/services/World_Imagery/MapServer/tile/{z}/{y}/{x}", { maxZoom: 19, attribution: "Esri" })
    };
    fonds.plan.addTo(carte);
    $$(".carte-bascule button", lieu).forEach(function (b) {
      b.addEventListener("click", function () {
        $$(".carte-bascule button", lieu).forEach(function (x) { x.classList.remove("actif"); });
        b.classList.add("actif");
        Object.keys(fonds).forEach(function (k) { carte.removeLayer(fonds[k]); });
        fonds[b.dataset.fond].addTo(carte);
      });
    });
    var repere = L.marker([lat, lng], { draggable: true, icon: L.divIcon({ className: "pin-maison", iconSize: [34, 44], iconAnchor: [17, 44] }) }).addTo(carte);
    function poser(ll) { $("#lat").value = ll.lat.toFixed(6); $("#lng").value = ll.lng.toFixed(6); }
    repere.on("dragend", function () { poser(repere.getLatLng()); });
    carte.on("click", function (e) { repere.setLatLng(e.latlng); poser(e.latlng); });
    if (!defaut) poser(repere.getLatLng());
    else { $("#lat").value = ""; $("#lng").value = ""; }
    // Le formulaire refuse de partir tant que le repere n'a pas ete pose
    var form = $("#form-etape");
    form.addEventListener("submit", function (e) {
      if (!$("#lat").value) { e.preventDefault(); repere.getElement().animate([{ transform: "translateY(0)" }, { transform: "translateY(-14px)" }, { transform: "translateY(0)" }], 400); }
    });
  }

  /* --- Etape « capacite » : les compteurs + / - -------------------------- */
  $$(".compteur").forEach(function (c) {
    var input = $("input", c);
    var moins = $("[data-moins]", c), plus = $("[data-plus]", c);
    if (moins) moins.addEventListener("click", function () { input.stepDown(); input.dispatchEvent(new Event("change")); });
    if (plus) plus.addEventListener("click", function () { input.stepUp(); input.dispatchEvent(new Event("change")); });
  });
  // Les lignes « Chambre n » du tableau des lits suivent le nombre de chambres
  var tableLits = $("#lits-hote"), champChambres = $("input[name=chambres]");
  if (tableLits && champChambres) {
    function majLits() {
      var n = parseInt(champChambres.value, 10) || 0;
      $$(".lit-ligne[data-n]", tableLits).forEach(function (tr) {
        var i = parseInt(tr.getAttribute("data-n"), 10);
        if (i > 0) tr.hidden = i > n;
      });
    }
    champChambres.addEventListener("change", majLits);
    champChambres.addEventListener("input", majLits);
  }

  /* --- Etape « photos » : apercu avant envoi, glisser-deposer ------------ */
  var depot = $("#depot"), entree = $("#photos-input");
  if (depot && entree) {
    var bouton = $("#bouton-envoyer-photos"), apercu = $("#depot-apercu");
    function montrer() {
      apercu.innerHTML = "";
      Array.prototype.slice.call(entree.files, 0, 12).forEach(function (f) {
        var img = document.createElement("img"); img.src = URL.createObjectURL(f); apercu.appendChild(img);
      });
      bouton.hidden = !entree.files.length;
      if (entree.files.length) bouton.textContent = bouton.textContent.replace(/\(\d+\)\s*$/, "") + " (" + entree.files.length + ")";
    }
    entree.addEventListener("change", montrer);
    ["dragenter", "dragover"].forEach(function (ev) { depot.addEventListener(ev, function (e) { e.preventDefault(); depot.classList.add("survol"); }); });
    ["dragleave", "drop"].forEach(function (ev) { depot.addEventListener(ev, function (e) { e.preventDefault(); depot.classList.remove("survol"); }); });
    depot.addEventListener("drop", function (e) { if (e.dataTransfer && e.dataTransfer.files.length) { entree.files = e.dataTransfer.files; montrer(); } });
  }

  /* --- Etape « texte » : compteur de caracteres -------------------------- */
  $$("[data-compteur]").forEach(function (champ) {
    var c = document.createElement("small"); c.className = "compteur-car"; champ.parentNode.appendChild(c);
    function maj() { c.textContent = champ.value.length + " / " + champ.getAttribute("maxlength"); }
    champ.addEventListener("input", maj); maj();
  });
})();
