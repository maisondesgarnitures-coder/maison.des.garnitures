// Ikrilidar sur Cloudflare : ce Worker recoit toutes les visites de ikrilidar.com.
//
//  - Le site lui-meme (Python, inchange) tourne dans un conteneur Cloudflare, pilote par l'objet durable « Site ».
//  - Le disque d'un conteneur est efface a chaque redemarrage : la base et les fichiers envoyes (photos, videos,
//    recus) sont gardes dans l'espace R2 « FICHIERS ». Le conteneur y accede par la « Passerelle », une adresse
//    interne que seul lui peut joindre : aucun mot de passe n'est necessaire.
//  - Photos et videos sont servies directement depuis R2, sans reveiller le conteneur.
//  - Chaque minute, la minuterie demande au site de verifier ses delais (rappels, demandes expirees).
//
// Aucun secret dans ce fichier : la cle de session est tiree au hasard au premier demarrage et gardee par
// l'objet durable ; personne ne la voit.
import { DurableObject, WorkerEntrypoint } from "cloudflare:workers";

const PORT = 3000;
// Adresse reservee aux exemples (RFC 5737), jamais attribuee sur Internet : les appels du conteneur vers elle
// sont detournes vers la classe Passerelle ci-dessous, sans passer par le reseau public.
const HOTE_PASSERELLE = "203.0.113.10";
const DOMAINE = "ikrilidar.com";
const REPOS_MAX_MS = 30 * 60 * 1000;      // sans visite ni minuterie pendant 30 min, le conteneur s'endort
const ATTENTE_DEMARRAGE_MS = 75 * 1000;
const CLE_BASE = "base/courante.db";
const ENTETE_SQLITE = "SQLite format 3\u0000";
// adresse publique -> dossier dans R2
const DOSSIERS_PUBLICS = [
  ["/static/img/maisons/", "photos/"],
  ["/static/img/destinations/", "destinations/"],
  ["/media/videos/", "videos/"],
];
const PREFIXES_OBJETS = ["photos/", "destinations/", "videos/", "preuves/"];

export default {
  async fetch(request, env, ctx) {
    const url = new URL(request.url);
    if (url.hostname === "www." + DOMAINE) {
      return Response.redirect("https://" + DOMAINE + url.pathname + url.search, 301);
    }
    if (request.method === "GET" || request.method === "HEAD") {
      for (const [chemin, prefixe] of DOSSIERS_PUBLICS) {
        if (url.pathname.startsWith(chemin)) {
          const reponse = await servirFichier(request, env, ctx, prefixe + decoder(url.pathname.slice(chemin.length)));
          if (reponse) return reponse;
        }
      }
    }
    if (url.pathname.startsWith("/_migration/")) return migration(request, env, url);
    if (url.pathname.startsWith("/_outils/")) return outils(request, env, url);
    return site(env).fetch(request);
  },

  async scheduled(evenement, env, ctx) {
    ctx.waitUntil(site(env).minute());
    if (new Date(evenement.scheduledTime).getUTCMinutes() === 0) ctx.waitUntil(historiser(env));
  },
};

function site(env) {
  return env.SITE.get(env.SITE.idFromName("principal"));
}

function decoder(texte) {
  try { return decodeURIComponent(texte); } catch { return texte; }
}

function cleValide(cle, prefixes) {
  return !cle.includes("..") && !cle.includes("//") && prefixes.some((p) => cle.startsWith(p) && cle.length > p.length);
}

// --- Photos et videos, servies depuis R2 ---------------------------------------------------------------

async function servirFichier(request, env, ctx, cle) {
  if (!cleValide(cle, PREFIXES_OBJETS.slice(0, 3))) return null;
  const partiel = request.headers.has("range");
  const cache = caches.default;
  if (!partiel && request.method === "GET") {
    const garde = await cache.match(request);
    if (garde) return garde;
  }
  const objet = await env.FICHIERS.get(cle, { range: request.headers, onlyIf: request.headers });
  if (!objet) return null;   // pas dans R2 : le site repondra (fichier livre avec le code, ou 404)
  const entetes = new Headers();
  objet.writeHttpMetadata(entetes);
  entetes.set("ETag", objet.httpEtag);
  entetes.set("Accept-Ranges", "bytes");
  entetes.set("Cache-Control", "public, max-age=31536000, immutable");   // chaque fichier a un nom unique
  if (!("body" in objet) || !objet.body) return new Response(null, { status: 304, headers: entetes });
  if (partiel && objet.range) {
    const debut = objet.range.offset ?? (objet.range.suffix !== undefined ? objet.size - objet.range.suffix : 0);
    const longueur = objet.range.length ?? objet.size - debut;
    entetes.set("Content-Range", "bytes " + debut + "-" + (debut + longueur - 1) + "/" + objet.size);
    entetes.set("Content-Length", String(longueur));
    return new Response(request.method === "HEAD" ? null : objet.body, { status: 206, headers: entetes });
  }
  entetes.set("Content-Length", String(objet.size));
  if (request.method === "HEAD") return new Response(null, { headers: entetes });
  const reponse = new Response(objet.body, { headers: entetes });
  if (objet.size < 20 * 1024 * 1024) ctx.waitUntil(cache.put(request, reponse.clone()));
  return reponse;
}

// --- La passerelle : ce que le conteneur peut demander -------------------------------------------------

export class Passerelle extends WorkerEntrypoint {
  async fetch(request) {
    const url = new URL(request.url);
    const env = this.env;
    try {
      if (url.pathname === "/base") {
        if (request.method === "GET") return lireBase(env);
        if (request.method === "PUT") return ecrireBase(env, request, request.headers.get("X-Generation-Precedente"));
      }
      if (url.pathname.startsWith("/objets/")) return objets(env, request, decoder(url.pathname.slice("/objets/".length)));
      if (url.pathname === "/courriel" && request.method === "POST") return courriel(env, await request.json());
      if (url.pathname === "/sante") return new Response("ok");
      return new Response("inconnu", { status: 404 });
    } catch (erreur) {
      console.error("passerelle", request.method, url.pathname, String(erreur));
      return new Response("erreur de la passerelle : " + String(erreur), { status: 500 });
    }
  }
}

async function lireBase(env) {
  const objet = await env.FICHIERS.get(CLE_BASE);
  if (!objet) return new Response("aucune base", { status: 404 });
  return new Response(objet.body, { headers: {
    "Content-Type": "application/octet-stream",
    "Content-Length": String(objet.size),
    "X-Generation": objet.customMetadata?.generation || "0",
  } });
}

// precedente : la version que l'expediteur croit remplacer ; null pour imposer (migration, restauration).
async function ecrireBase(env, request, precedente) {
  const contenu = await request.arrayBuffer();
  const debut = new TextDecoder("latin1").decode(contenu.slice(0, 16));
  if (contenu.byteLength < 4096 || debut !== ENTETE_SQLITE) {
    return new Response("ce n'est pas une base SQLite", { status: 400 });
  }
  const actuelle = await env.FICHIERS.head(CLE_BASE);
  const generation = Number(actuelle?.customMetadata?.generation || 0);
  if (precedente !== null && actuelle && Number(precedente) !== generation) {
    return new Response("version depassee", { status: 409, headers: { "X-Generation": String(generation) } });
  }
  const nouvelle = generation + 1;
  await env.FICHIERS.put(CLE_BASE, contenu, {
    httpMetadata: { contentType: "application/octet-stream" },
    customMetadata: { generation: String(nouvelle), date: new Date().toISOString() },
  });
  return new Response("ok", { headers: { "X-Generation": String(nouvelle) } });
}

async function objets(env, request, cle) {
  if (!cleValide(cle, PREFIXES_OBJETS)) return new Response("cle refusee", { status: 400 });
  if (request.method === "PUT") {
    await env.FICHIERS.put(cle, request.body, {
      httpMetadata: { contentType: request.headers.get("Content-Type") || "application/octet-stream" },
    });
    return new Response("ok");
  }
  if (request.method === "DELETE") {
    await env.FICHIERS.delete(cle);
    return new Response("ok");
  }
  if (request.method === "GET") {
    const objet = await env.FICHIERS.get(cle);
    if (!objet) return new Response("absent", { status: 404 });
    const entetes = new Headers();
    objet.writeHttpMetadata(entetes);
    entetes.set("Content-Length", String(objet.size));
    return new Response(objet.body, { headers: entetes });
  }
  return new Response("methode refusee", { status: 405 });
}

async function courriel(env, message) {
  if (!env.COURRIEL) return new Response("service e-mail non branche", { status: 501 });
  await env.COURRIEL.send({
    from: { email: env.EXPEDITEUR || "contact@" + DOMAINE, name: "Ikrilidar" },
    to: String(message.a || ""),
    subject: String(message.sujet || ""),
    text: String(message.texte || ""),
  });
  return new Response("ok");
}

// Une copie de la base par heure ou elle a change, gardee 30 jours : de quoi revenir en arriere.
async function historiser(env) {
  const actuelle = await env.FICHIERS.get(CLE_BASE);
  if (!actuelle) return;
  const generation = actuelle.customMetadata?.generation || "0";
  const liste = await env.FICHIERS.list({ prefix: "base/historique/", include: ["customMetadata"] });
  const copies = liste.objects.sort((a, b) => a.key.localeCompare(b.key));
  const derniere = copies[copies.length - 1];
  if (!derniere || derniere.customMetadata?.generation !== generation) {
    const nom = "base/historique/" + new Date().toISOString().slice(0, 13).replace("T", "-") + "h.db";
    await env.FICHIERS.put(nom, await actuelle.arrayBuffer(), { customMetadata: { generation } });
  }
  const limite = Date.now() - 30 * 24 * 3600 * 1000;
  const perimees = copies.slice(0, Math.max(0, copies.length - 48)).filter((o) => o.uploaded.getTime() < limite);
  if (perimees.length) await env.FICHIERS.delete(perimees.map((o) => o.key));
}

// --- Transfert des donnees depuis l'ancien hebergeur ---------------------------------------------------
// Ouvert seulement tant que le secret CLE_MIGRATION existe sur le Worker ; on le retire une fois le transfert fait.

async function migration(request, env, url) {
  const cle = env.CLE_MIGRATION || "";
  if (cle.length < 32 || request.headers.get("X-Cle-Migration") !== cle) return new Response("introuvable", { status: 404 });
  const chemin = url.pathname.slice("/_migration".length);
  if (chemin === "/base" && request.method === "PUT") {
    const reponse = await ecrireBase(env, request, null);
    if (reponse.ok) await site(env).redemarrer();   // le site repart sur la base recue
    return reponse;
  }
  if (chemin.startsWith("/objets/") && request.method === "PUT") return objets(env, request, decoder(chemin.slice("/objets/".length)));
  if (chemin === "/etat") {
    const liste = await env.FICHIERS.list({ limit: 1000 });
    const compte = {};
    for (const o of liste.objects) { const d = o.key.split("/")[0]; compte[d] = (compte[d] || 0) + 1; }
    const base = await env.FICHIERS.head(CLE_BASE);
    return Response.json({ compte, tronque: liste.truncated, base: base ? { taille: base.size, ...base.customMetadata } : null });
  }
  // La cle de session de l'ancien hebergeur, envoyee par lui : personne n'est deconnecte par le demenagement.
  if (chemin === "/cle-session" && request.method === "PUT") {
    const cleSession = (await request.text()).trim();
    if (cleSession.length < 32) return new Response("cle trop courte", { status: 400 });
    await site(env).definirCleSession(cleSession);
    return new Response("ok");
  }
  // Le signal du basculement : l'ancien hebergeur le guette pour fermer l'ancien site et envoyer la copie finale.
  if (chemin === "/bascule") {
    if (request.method === "PUT") { await env.FICHIERS.put("migration/bascule", "oui"); return new Response("ok"); }
    if (request.method === "DELETE") { await env.FICHIERS.delete("migration/bascule"); return new Response("ok"); }
    return (await env.FICHIERS.head("migration/bascule")) ? new Response("oui") : new Response("non", { status: 404 });
  }
  if (chemin === "/journal") {
    if (request.method === "PUT") { await env.FICHIERS.put("migration/journal.txt", await request.text()); return new Response("ok"); }
    const journal = await env.FICHIERS.get("migration/journal.txt");
    return new Response(journal ? journal.body : "", { headers: { "Content-Type": "text/plain; charset=utf-8" } });
  }
  if (chemin === "/redemarrer" && request.method === "POST") {
    await site(env).redemarrer();
    return new Response("ok");
  }
  return new Response("introuvable", { status: 404 });
}

// --- Outils d'entretien ----------------------------------------------------------------------------------
// Fermes tant que le secret CLE_OUTILS n'existe pas sur le Worker ; on le pose le temps d'une intervention.

async function outils(request, env, url) {
  const cle = env.CLE_OUTILS || "";
  if (cle.length < 32 || request.headers.get("X-Cle-Outils") !== cle) return new Response("introuvable", { status: 404 });
  const nom = url.pathname.slice("/_outils/".length);
  if (request.method === "POST" && nom === "redemarrer") {
    await site(env).arreter();
    return new Response("arret demande");
  }
  if (request.method === "POST" && /^[a-z-]{3,40}$/.test(nom)) return site(env).tache(nom);
  return new Response("introuvable", { status: 404 });
}

// --- L'objet durable qui tient le conteneur ------------------------------------------------------------

export class Site extends DurableObject {
  constructor(ctx, env) {
    super(ctx, env);
    this.pret = false;
    this.enCours = null;
    if (ctx.container?.running) {
      // Le Worker vient d'etre mis a jour alors que le conteneur tournait : on se rebranche dessus.
      ctx.blockConcurrencyWhile(async () => {
        try {
          await this.brancher();
          this.surveiller();
        } catch (erreur) {
          console.error("rebranchement", String(erreur));
        }
      });
    }
  }

  async brancher() {
    const conteneur = this.ctx.container;
    await conteneur.interceptOutboundHttp(HOTE_PASSERELLE, this.ctx.exports.Passerelle);
    await conteneur.setInactivityTimeout(REPOS_MAX_MS);
  }

  surveiller() {
    this.ctx.waitUntil(
      this.ctx.container.monitor()
        .then(() => console.log("conteneur arrete"))
        .catch((erreur) => console.error("conteneur arrete sur erreur", String(erreur)))
        .finally(() => { this.pret = false; }),
    );
  }

  async cleSession() {
    let cle = await this.ctx.storage.get("cle_session");
    if (!cle) {
      const octets = crypto.getRandomValues(new Uint8Array(32));
      cle = [...octets].map((o) => o.toString(16).padStart(2, "0")).join("");
      await this.ctx.storage.put("cle_session", cle);
    }
    return cle;
  }

  // Met le conteneur en route si besoin et attend que le site reponde.
  async assurer() {
    if (this.ctx.container.running && this.pret) return;
    if (!this.enCours) this.enCours = this.demarrer().finally(() => { this.enCours = null; });
    await this.enCours;
  }

  async demarrer() {
    const conteneur = this.ctx.container;
    if (!conteneur.running) {
      this.pret = false;
      const env = {
        MODE: "production",
        PORT: String(PORT),
        THREADS: "8",
        SECRET_KEY: await this.cleSession(),
        SITE_URL: this.env.SITE_URL || "https://" + DOMAINE,
        PASSERELLE_URL: "http://" + HOTE_PASSERELLE,
        PYTHONUNBUFFERED: "1",
      };
      if (this.env.COURRIEL) env.COURRIEL_PASSERELLE = "1";
      await conteneur.interceptOutboundHttp(HOTE_PASSERELLE, this.ctx.exports.Passerelle);
      conteneur.start({ env, enableInternet: true });
      this.surveiller();
      await conteneur.setInactivityTimeout(REPOS_MAX_MS);
      console.log("conteneur demarre");
    }
    const debut = Date.now();
    while (Date.now() - debut < ATTENTE_DEMARRAGE_MS) {
      if (!conteneur.running) throw new Error("le conteneur s'est arrete pendant le demarrage");
      try {
        const reponse = await conteneur.getTcpPort(PORT).fetch("http://site/sante", { signal: AbortSignal.timeout(4000) });
        if (reponse.ok) {
          this.pret = true;
          console.log("site pret en " + (Date.now() - debut) + " ms");
          return;
        }
      } catch {
        // pas encore a l'ecoute
      }
      await new Promise((suite) => setTimeout(suite, 500));
    }
    throw new Error("le site ne repond pas");
  }

  async fetch(request) {
    try {
      await this.assurer();
    } catch (erreur) {
      console.error("demarrage", String(erreur));
      return pageAttente();
    }
    const url = new URL(request.url);
    const entetes = new Headers(request.headers);
    entetes.set("X-Forwarded-For", request.headers.get("CF-Connecting-IP") || "");
    entetes.set("X-Forwarded-Proto", "https");
    entetes.set("X-Forwarded-Host", url.host);
    url.protocol = "http:";   // a l'interieur, le conteneur parle en clair ; le public reste en https
    const interne = new Request(url, { method: request.method, headers: entetes, body: request.body, redirect: "manual" });
    try {
      return await this.ctx.container.getTcpPort(PORT).fetch(interne);
    } catch (erreur) {
      console.error("relais", url.pathname, String(erreur));
      this.pret = false;
      return pageAttente();
    }
  }

  async cleTache() {
    const empreinte = await crypto.subtle.digest("SHA-256", new TextEncoder().encode("tache:" + (await this.cleSession())));
    return [...new Uint8Array(empreinte)].map((o) => o.toString(16).padStart(2, "0")).join("").slice(0, 32);
  }

  // Lance une tache du site (/taches/<nom>) depuis Cloudflare, avec la cle que seul l'objet durable connait.
  async tache(nom) {
    await this.assurer();
    const reponse = await this.ctx.container.getTcpPort(PORT).fetch("http://" + DOMAINE + "/taches/" + nom + "?cle=" + (await this.cleTache()), {
      headers: { "X-Forwarded-Proto": "https", "X-Forwarded-Host": DOMAINE },
      signal: AbortSignal.timeout(25000),
    });
    return new Response(await reponse.text(), { status: reponse.status, headers: { "Content-Type": "text/plain; charset=utf-8" } });
  }

  // Appelee chaque minute par la minuterie : garde le site eveille et lui fait verifier ses delais.
  async minute() {
    try {
      await this.assurer();
      const reponse = await this.ctx.container.getTcpPort(PORT).fetch("http://" + DOMAINE + "/taches/echeances?cle=" + (await this.cleTache()), {
        headers: { "X-Forwarded-Proto": "https", "X-Forwarded-Host": DOMAINE },
        signal: AbortSignal.timeout(25000),
      });
      if (!reponse.ok) console.log("echeances", reponse.status);
    } catch (erreur) {
      console.error("minute", String(erreur));
    }
  }

  // Arret en douceur : le site envoie sa base une derniere fois puis s'arrete ; la visite suivante le relance
  // (sur la nouvelle image s'il y en a une).
  async arreter() {
    this.pret = false;
    if (this.ctx.container.running) this.ctx.container.signal(15);
  }

  async definirCleSession(cle) {
    await this.ctx.storage.put("cle_session", cle);
    await this.redemarrer();
  }

  // Arrete le conteneur sans lui laisser le temps de renvoyer sa base : il repartira sur celle gardee dans R2.
  async redemarrer() {
    this.pret = false;
    if (this.ctx.container.running) await this.ctx.container.destroy();
  }
}

function pageAttente() {
  const page = "<!doctype html><html lang=fr><meta charset=utf-8><meta name=viewport content='width=device-width,initial-scale=1'>" +
    "<meta http-equiv=refresh content=6><title>Ikrilidar</title>" +
    "<body style='font-family:system-ui;padding:48px 24px;text-align:center;color:#1d3b53'><h1>Ikrilidar</h1>" +
    "<p>Le site se remet en route. Cette page se recharge toute seule dans quelques secondes.</p>" +
    "<p dir=rtl>الموقع يعيد التشغيل. ستُحدَّث هذه الصفحة تلقائيًا بعد لحظات.</p></body></html>";
  return new Response(page, { status: 503, headers: { "Content-Type": "text/html; charset=utf-8", "Retry-After": "6", "Cache-Control": "no-store" } });
}
