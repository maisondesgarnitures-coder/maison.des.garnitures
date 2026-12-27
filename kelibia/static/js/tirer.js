/* Tirer la page vers le bas pour l'actualiser, dans l'application installee (iPhone et Android
   n'offrent pas ce geste en mode plein ecran). Dans le navigateur, le geste natif existe deja. */
(function () {
  "use strict";
  var installee = window.matchMedia("(display-mode: standalone)").matches || navigator.standalone === true;
  if (!installee || !("ontouchstart" in window)) return;
  var T = { fr: ["Tirez pour actualiser", "Relâchez pour actualiser", "Actualisation…"],
            ar: ["اسحب للتحديث", "أفلت للتحديث", "جارٍ التحديث…"],
            en: ["Pull to refresh", "Release to refresh", "Refreshing…"] };
  var lg = (document.documentElement.lang || "fr").slice(0, 2); var t = T[lg] || T.fr;
  var bloc = document.createElement("div"); bloc.className = "tirer"; bloc.setAttribute("aria-hidden", "true");
  bloc.innerHTML = '<span class="tirer-rond"><svg viewBox="0 0 24 24" width="18" height="18" fill="none" stroke="currentColor" stroke-width="2.2" stroke-linecap="round" stroke-linejoin="round"><path d="M12 5v14M5 12l7 7 7-7"/></svg></span><span class="tirer-texte">' + t[0] + "</span>";
  document.body.appendChild(bloc);
  var texte = bloc.querySelector(".tirer-texte"), SEUIL = 110, depart = null, dy = 0, actif = false, enCours = false;
  function scrollHaut() { return (window.scrollY || document.documentElement.scrollTop || 0) <= 0; }
  document.addEventListener("touchstart", function (e) {
    if (enCours || e.touches.length !== 1 || !scrollHaut()) { depart = null; return; }
    var cible = e.target; while (cible && cible !== document.body) { if (cible.scrollTop > 0) { depart = null; return; } cible = cible.parentNode; }
    depart = e.touches[0].clientY; dy = 0; actif = false;
  }, { passive: true });
  document.addEventListener("touchmove", function (e) {
    if (depart === null || enCours) return;
    dy = e.touches[0].clientY - depart;
    if (dy < 12 || !scrollHaut()) { if (actif) { actif = false; bloc.classList.remove("visible", "pret"); } return; }
    actif = true; var h = Math.min(dy * 0.5, 90);
    bloc.style.transform = "translate(-50%, " + (h - 70) + "px)"; bloc.classList.add("visible");
    var pret = dy > SEUIL; bloc.classList.toggle("pret", pret); texte.textContent = pret ? t[1] : t[0];
  }, { passive: true });
  function fin() {
    if (depart === null) return;
    if (actif && dy > SEUIL && !enCours) {
      enCours = true; bloc.classList.add("charge"); texte.textContent = t[2]; bloc.style.transform = "translate(-50%, 16px)";
      setTimeout(function () { location.reload(); }, 150);
    } else { bloc.classList.remove("visible", "pret"); bloc.style.transform = ""; }
    depart = null; actif = false;
  }
  document.addEventListener("touchend", fin, { passive: true });
  document.addEventListener("touchcancel", fin, { passive: true });
})();
