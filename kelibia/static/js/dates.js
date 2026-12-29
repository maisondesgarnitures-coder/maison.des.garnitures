/* Les champs de date affichent toujours jj/mm/aaaa, quelle que soit la langue du navigateur.
   Le champ reste le champ de date du navigateur (calendrier, dates minimales, validation) : seul
   son texte est remplace. Sur iPhone, Safari et Firefox, l'affichage du navigateur est conserve. */
(function () {
  var ua = navigator.userAgent || '';
  if (!/Chrom(e|ium)\//.test(ua) || /iPhone|iPad|iPod/.test(ua) || !Object.getOwnPropertyDescriptor) return;
  var natif = Object.getOwnPropertyDescriptor(HTMLInputElement.prototype, 'value');
  if (!natif || !natif.get || !natif.set) return;
  var langue = (document.documentElement.lang || 'fr').slice(0, 2);
  var vide = { fr: 'jj/mm/aaaa', ar: 'يوم/شهر/سنة', en: 'dd/mm/yyyy' }[langue] || 'jj/mm/aaaa';
  var champs = [];

  function jma(valeur) {
    var m = /^(\d{4})-(\d{2})-(\d{2})$/.exec(valeur || '');
    return m ? m[3] + '/' + m[2] + '/' + m[1] : '';
  }
  function afficher(champ) {
    var texte = jma(natif.get.call(champ));
    champ.setAttribute('data-jma', texte || vide);
    champ.classList.toggle('jma-vide', !texte);
  }
  function habiller(champ) {
    if (champ.classList.contains('jma')) return;
    champ.classList.add('jma');
    champs.push(champ);
    try {   // une date posee par un autre script (date de depart apres l'arrivee...) met aussi l'affichage a jour
      Object.defineProperty(champ, 'value', {
        configurable: true,
        get: function () { return natif.get.call(this); },
        set: function (v) { natif.set.call(this, v); afficher(this); }
      });
    } catch (e) {}
    champ.addEventListener('input', function () { afficher(champ); });
    champ.addEventListener('change', function () { afficher(champ); });
    if (champ.form) champ.form.addEventListener('reset', function () { setTimeout(function () { afficher(champ); }, 0); });
    afficher(champ);
  }
  function tout(racine) {
    Array.prototype.forEach.call((racine || document).querySelectorAll('input[type="date"]'), habiller);
  }
  if (document.readyState === 'loading') document.addEventListener('DOMContentLoaded', function () { tout(); });
  else tout();
  window.addEventListener('pageshow', function () { champs.forEach(afficher); });
  if (window.MutationObserver) {
    new MutationObserver(function (changements) {
      changements.forEach(function (c) {
        Array.prototype.forEach.call(c.addedNodes, function (n) {
          if (n.nodeType !== 1) return;
          if (n.matches && n.matches('input[type="date"]')) habiller(n);
          else if (n.querySelectorAll) tout(n);
        });
      });
    }).observe(document.documentElement, { childList: true, subtree: true });
  }
})();
