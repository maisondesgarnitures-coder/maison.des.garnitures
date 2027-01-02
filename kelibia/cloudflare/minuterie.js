// Minuterie d'Ikrilidar, installee sur Cloudflare (Worker « ikrilidar-minuterie », declenche chaque minute).
// Elle demande au site de verifier ses delais : rappel « appelez le proprietaire », demandes expirees,
// paiements en retard. La cle CLE_TACHE est un secret du Worker : elle n'est pas dans ce depot.
export default {
  async scheduled(evenement, env, ctx) {
    ctx.waitUntil(verifier(env));
  },
};

async function verifier(env) {
  try {
    const reponse = await fetch("https://ikrilidar.com/taches/echeances?cle=" + env.CLE_TACHE, {
      headers: { "User-Agent": "ikrilidar-minuterie" },
      signal: AbortSignal.timeout(25000),
    });
    console.log("echeances", reponse.status);
  } catch (erreur) {
    console.log("echeances ERREUR", String(erreur));
  }
}
