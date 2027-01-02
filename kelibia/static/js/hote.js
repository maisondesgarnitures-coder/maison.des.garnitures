/* L'espace hote (assistant d'annonce et simulateur de revenus). */
(function () {
  "use strict";
  function $(s, r) { return (r || document).querySelector(s); }
  function $$(s, r) { return Array.prototype.slice.call((r || document).querySelectorAll(s)); }
  function prix(n) { return String(Math.round(n)).replace(/\B(?=(\d{3})+(?!\d))/g, "\u202f"); }

  /* --- Etape Prix : sous chaque prix saisi, ce que verra le voyageur (frais de service ajoutes) --- */
  var boitePrix = $("#prix-hote");
  if (boitePrix) {
    var frais = parseInt(boitePrix.dataset.frais || "10", 10), gabarit = boitePrix.dataset.texte || "%s", unite = boitePrix.dataset.unite || "";
    $$(".prix-champ", boitePrix).forEach(function (champ) {
      var saisie = $("input", champ), note = $(".prix-affiche", champ);
      if (!saisie || !note) return;
      function maj() {
        var v = parseInt(saisie.value, 10);
        note.hidden = !(v > 0);
        if (v > 0) note.textContent = gabarit.replace("%s", prix(Math.floor((v * (100 + frais) + 50) / 100)) + " " + unite);
      }
      saisie.addEventListener("input", maj); maj();
    });
  }

  /* --- Simulateur de revenus (page Proprietaires) ----------------------- */
  var sim = $("#simulateur");
  if (sim) {
    var nuits = $("#sim-nuits-input"), tarif = $("#sim-prix-input");
    function calcul() {
      $("#sim-nuits").textContent = nuits.value;
      $("#sim-prix").textContent = tarif.value;
      $("#sim-total").textContent = prix(nuits.value * tarif.value);
    }
    nuits.addEventListener("input", calcul); tarif.addEventListener("input", calcul); calcul();
  }

  /* --- Etape « type » : les quartiers suivent la destination choisie ------- */
  var choixDest = $("#choix-destination");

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
    var form = $("#form-etape"), etat = $("#lieu-etat"), google = $("#lieu-google"), lienGoogle = $("#lieu-google-lien"), apercu = $("#lieu-google-apercu"), minuterie;
    function dire(message, classe) { if (etat) { etat.textContent = message; etat.className = "lieu-etat " + (classe || ""); } }
    function poser(ll) {
      var la = ll.lat.toFixed(6), lo = ll.lng.toFixed(6);
      $("#lat").value = la; $("#lng").value = lo;
      dire(etat ? etat.dataset.ok : "", "ok");
      if (lienGoogle) lienGoogle.href = "https://www.google.com/maps/search/?api=1&query=" + la + "," + lo;
      if (google) google.hidden = false;
      // L'apercu Google Maps suit le repere (un peu apres, pour ne pas recharger a chaque pixel)
      if (apercu) { clearTimeout(minuterie); minuterie = setTimeout(function () { apercu.src = "https://www.google.com/maps?q=" + la + "," + lo + "&z=18&t=k&hl=" + (document.documentElement.lang || "fr") + "&output=embed"; }, 600); }
    }
    function placer(la, lo, zoom) { var ll = L.latLng(la, lo); repere.setLatLng(ll); carte.setView(ll, zoom || 18); poser(ll); }
    repere.on("dragend", function () { poser(repere.getLatLng()); });
    carte.on("click", function (e) { repere.setLatLng(e.latlng); poser(e.latlng); });
    if (!defaut) poser(repere.getLatLng());
    else { $("#lat").value = ""; $("#lng").value = ""; }
    // Tant que le repere n'est pas pose, la carte suit la ville choisie
    var selectDest = $("#select-destination");
    if (selectDest) selectDest.addEventListener("change", function () {
      if ($("#lat").value) return;
      var o = selectDest.options[selectDest.selectedIndex]; if (!o) return;
      var la = parseFloat(o.dataset.lat), lo = parseFloat(o.dataset.lng), z = parseInt(o.dataset.zoom || "13", 10);
      if (!isNaN(la) && !isNaN(lo)) { carte.setView([la, lo], z); repere.setLatLng([la, lo]); }
    });

    // 1. Un lien Google Maps colle : le serveur en extrait la position
    var champLien = $("#lieu-lien"), boutonLien = $("#lieu-lien-ok");
    function depuisLien() {
      var v = (champLien.value || "").trim();
      if (!v) { champLien.focus(); return; }
      boutonLien.disabled = true; dire("…");
      var corps = new URLSearchParams(); corps.append("csrf", $("input[name=csrf]", form).value); corps.append("lien", v);
      fetch(lieu.dataset.urlPosition, { method: "POST", body: corps, credentials: "same-origin" })
        .then(function (r) { return r.json(); })
        .then(function (d) { boutonLien.disabled = false; if (d.ok) { placer(d.lat, d.lng, 18); champLien.value = ""; } else { dire(d.message || lieu.dataset.msgLien, "erreur"); } })
        .catch(function () { boutonLien.disabled = false; dire(lieu.dataset.msgLien, "erreur"); });
    }
    if (boutonLien) {
      boutonLien.addEventListener("click", depuisLien);
      champLien.addEventListener("keydown", function (e) { if (e.key === "Enter") { e.preventDefault(); depuisLien(); } });
      champLien.addEventListener("paste", function () { setTimeout(depuisLien, 50); });
    }

    // 2. Le proprietaire est dans la maison : la position du telephone
    var boutonPosition = $("#lieu-ma-position"), cercle;
    if (boutonPosition) boutonPosition.addEventListener("click", function () {
      if (!navigator.geolocation) { dire(lieu.dataset.msgPosition, "erreur"); return; }
      boutonPosition.disabled = true; dire("…");
      navigator.geolocation.getCurrentPosition(function (p) {
        boutonPosition.disabled = false;
        placer(p.coords.latitude, p.coords.longitude, 18);
        if (cercle) carte.removeLayer(cercle);
        if (p.coords.accuracy) cercle = L.circle([p.coords.latitude, p.coords.longitude], { radius: p.coords.accuracy, color: "#2a9db5", weight: 1, fillOpacity: .08 }).addTo(carte);
      }, function () { boutonPosition.disabled = false; dire(lieu.dataset.msgPosition, "erreur"); }, { enableHighAccuracy: true, timeout: 15000, maximumAge: 0 });
    });

    // Le formulaire refuse de partir tant que le repere n'a pas ete pose
    form.addEventListener("submit", function (e) {
      if (!$("#lat").value) { e.preventDefault(); dire(lieu.dataset.msgLien ? etat.textContent : "", "erreur"); repere.getElement().animate([{ transform: "translateY(0)" }, { transform: "translateY(-14px)" }, { transform: "translateY(0)" }], 400); }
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
  var tableLits = $("#lits-hote"), champChambres = $("[name=chambres]");
  if (tableLits && champChambres) {
    function majLits() {
      var n = parseInt(champChambres.value, 10) || 0;
      $$(".lit-ligne[data-n]", tableLits).forEach(function (tr) {
        var i = parseInt(tr.getAttribute("data-n"), 10);
        if (i > 0) tr.hidden = i > n;
      });
      // sans chambre a part (chambre sejour), la piece unique porte les lits
      tableLits.classList.toggle("est-sejour", n === 0);
    }
    champChambres.addEventListener("change", majLits);
    champChambres.addEventListener("input", majLits);
  }

  /* --- Etape « photos » : chaque photo est allegee sur le telephone (1920 px, JPEG), puis envoyee
         une par une, tout de suite. Une photo de 8 Mo part en moins de 500 Ko : l'envoi passe meme avec
         une connexion faible, et chaque refus est explique. Sans ce script, le formulaire classique reste. */
  var depot = $("#depot"), entree = $("#photos-input");
  if (depot && entree) {
    var bouton = $("#bouton-envoyer-photos"), apercu = $("#depot-apercu"), etat = $("#depot-etat"), barre = $("#depot-barre"), messageDepot = $("#depot-message");
    var enCours = false, moderne = !!(window.FormData && window.fetch && document.createElement("canvas").toBlob && depot.dataset.url);
    var garde = null;
    try { garde = sessionStorage.getItem("photos-message"); sessionStorage.removeItem("photos-message"); } catch (e) {}
    if (garde && messageDepot) { messageDepot.textContent = garde; messageDepot.hidden = false; }

    function montrer() {   /* repli sans envoi automatique : apercu, puis bouton « Envoyer ces photos » */
      apercu.innerHTML = "";
      Array.prototype.slice.call(entree.files, 0, 12).forEach(function (f) {
        var img = document.createElement("img"); img.src = URL.createObjectURL(f); apercu.appendChild(img);
      });
      bouton.hidden = !entree.files.length;
      if (entree.files.length) bouton.textContent = bouton.textContent.replace(/\(\d+\)\s*$/, "") + " (" + entree.files.length + ")";
    }
    function alleger(fichier) {   /* -> Promise<Blob JPEG>, rejetee si le navigateur ne sait pas lire l'image */
      return new Promise(function (ok, rate) {
        var adresse = URL.createObjectURL(fichier), img = new Image();
        img.onload = function () {
          var l = img.naturalWidth, h = img.naturalHeight, r = Math.min(1, 1920 / Math.max(l, h));
          if (!l || !h) { URL.revokeObjectURL(adresse); return rate(); }
          var toile = document.createElement("canvas"); toile.width = Math.round(l * r); toile.height = Math.round(h * r);
          var ctx = toile.getContext("2d"); ctx.fillStyle = "#fff"; ctx.fillRect(0, 0, toile.width, toile.height);
          ctx.drawImage(img, 0, 0, toile.width, toile.height);
          URL.revokeObjectURL(adresse);
          toile.toBlob(function (b) { b ? ok(b) : rate(); }, "image/jpeg", 0.82);
        };
        img.onerror = function () { URL.revokeObjectURL(adresse); rate(); };
        img.src = adresse;
      });
    }
    function poster(blob, nom) {   /* -> Promise<"ok" | "format" | "plein" | "reseau"> */
      var corps = new FormData(); corps.append("csrf", depot.dataset.csrf); corps.append("photo", blob, nom);
      return fetch(depot.dataset.url, { method: "POST", body: corps, credentials: "same-origin" }).then(function (rep) {
        return rep.json().then(function (d) { return d.ok ? "ok" : (d.erreur === "plein" ? "plein" : "format"); }, function () { return "reseau"; });
      }, function () { return "reseau"; });
    }
    function envoyerTout(fichiers) {
      if (enCours || !fichiers.length) return;
      enCours = true; depot.classList.add("envoi"); bouton.hidden = true;
      if (messageDepot) messageDepot.hidden = true;
      etat.hidden = false; barre.hidden = false;
      var total = fichiers.length, reussies = 0, format = 0, reseau = 0, plein = false, i = 0;
      function suivant() {
        if (i >= total || plein) return fin();
        var f = fichiers[i++];
        etat.textContent = depot.dataset.tEnvoi.replace("%1", i).replace("%2", total);
        barre.firstElementChild.style.width = Math.round((i - 1) / total * 100) + "%";
        alleger(f).then(function (blob) { return poster(blob, "photo-" + i + ".jpg"); }, function () {
          /* image illisible par ce navigateur : on tente l'original s'il est dans un format accepte et pas trop lourd */
          return /\.(jpe?g|png|webp)$/i.test(f.name) && f.size < 12 * 1048576 ? poster(f, f.name) : "format";
        }).then(function (issue) {
          if (issue === "ok") {
            reussies++;
            var img = document.createElement("img"); img.src = URL.createObjectURL(f); apercu.appendChild(img);
          } else if (issue === "plein") plein = true;
          else if (issue === "reseau") reseau++;
          else format++;
          suivant();
        });
      }
      function fin() {
        barre.firstElementChild.style.width = "100%";
        var textes = [];
        if (format) textes.push(depot.dataset.tFormat.replace("%d", format));
        if (reseau) textes.push(depot.dataset.tReseau.replace("%d", reseau));
        if (plein) textes.push(depot.dataset.tPlein);
        entree.value = "";   /* deja envoyees : le bouton « Continuer » ne doit pas les renvoyer */
        if (reussies) {
          try { if (textes.length) sessionStorage.setItem("photos-message", textes.join(" ")); } catch (e) {}
          location.reload();
        } else {
          enCours = false; depot.classList.remove("envoi"); etat.hidden = true; barre.hidden = true;
          if (messageDepot) { messageDepot.textContent = textes.join(" "); messageDepot.hidden = !textes.length; }
        }
      }
      suivant();
    }
    function choisies(fichiers) {
      fichiers = Array.prototype.slice.call(fichiers || []);
      if (moderne) envoyerTout(fichiers); else montrer();
    }
    entree.addEventListener("change", function () { choisies(entree.files); });
    ["dragenter", "dragover"].forEach(function (ev) { depot.addEventListener(ev, function (e) { e.preventDefault(); depot.classList.add("survol"); }); });
    ["dragleave", "drop"].forEach(function (ev) { depot.addEventListener(ev, function (e) { e.preventDefault(); depot.classList.remove("survol"); }); });
    depot.addEventListener("drop", function (e) {
      if (!e.dataTransfer || !e.dataTransfer.files.length) return;
      if (moderne) envoyerTout(Array.prototype.slice.call(e.dataTransfer.files)); else { entree.files = e.dataTransfer.files; montrer(); }
    });
  }

  /* --- Etape « photos » : la video (fichier ou lien) --------------------- */
  var videoEntree = $("#video-input"), videoLien = $("#video-lien"), videoBouton = $("#bouton-envoyer-video"), videoNom = $("#video-nom");
  if (videoEntree && videoBouton) {
    function majVideo() {
      var f = videoEntree.files[0];
      if (f && f.size > 100 * 1048576) { videoEntree.value = ""; f = null; if (videoNom) { videoNom.hidden = false; videoNom.textContent = "⚠ 100 Mo maximum"; } }
      else if (videoNom) { videoNom.hidden = !f; videoNom.textContent = f ? f.name + " · " + Math.round(f.size / 1048576) + " Mo" : ""; }
      videoBouton.hidden = !(f || (videoLien && videoLien.value.trim() && videoLien.value.trim() !== videoLien.defaultValue));
    }
    videoEntree.addEventListener("change", majVideo);
    if (videoLien) videoLien.addEventListener("input", majVideo);
  }

  /* --- Etape « texte » : compteur de caracteres -------------------------- */
  $$("[data-compteur]").forEach(function (champ) {
    var c = document.createElement("small"); c.className = "compteur-car"; champ.parentNode.appendChild(c);
    function maj() { c.textContent = champ.value.length + " / " + champ.getAttribute("maxlength"); }
    champ.addEventListener("input", maj); maj();
  });
})();
