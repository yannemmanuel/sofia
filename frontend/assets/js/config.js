// URL de base de l'API : surchageable sans build via window.SODECI_API_BASE_URL (cf. index.html).
export const API_BASE_URL = window.SODECI_API_BASE_URL || "http://127.0.0.1:8000/api/v1";

export const CLES_STOCKAGE = {
  ACCES: "sodeci_access_token",
  RAFRAICHISSEMENT: "sodeci_refresh_token",
  UTILISATEUR: "sodeci_utilisateur",
};

// Au-delà de ce seuil de jours sans sortie, un article est jugé "dormant" (cf. METIER_DEFAUTS
// côté backend) : dupliqué ici uniquement à titre d'indication d'affichage, la valeur qui fait
// foi reste celle utilisée par le calcul de scoring côté serveur.
export const INTERVALLE_ACTUALISATION_MS = 60_000;
