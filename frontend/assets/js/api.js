import { API_BASE_URL } from "./config.js";
import { enregistrerTokens, obtenirAccessToken, obtenirRefreshToken, viderSession } from "./state.js";

export class ApiError extends Error {
  constructor(message, status, details) {
    super(message);
    this.name = "ApiError";
    this.status = status;
    this.details = details;
  }
}

async function rafraichirToken() {
  const refresh = obtenirRefreshToken();
  if (!refresh) return false;
  try {
    const reponse = await fetch(`${API_BASE_URL}/auth/token/refresh/`, {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ refresh }),
    });
    if (!reponse.ok) return false;
    const donnees = await reponse.json();
    enregistrerTokens(donnees.access, donnees.refresh || refresh);
    return true;
  } catch {
    return false;
  }
}

/**
 * Requête générique vers l'API. Sur 401, tente un unique rafraîchissement de l'access token
 * avant de rejouer la requête ; si le rafraîchissement échoue aussi, la session est purgée et
 * un événement global est émis pour que le routeur renvoie l'utilisateur vers /login.
 */
export async function requeteApi(chemin, options = {}) {
  const { method = "GET", corps, params, estFormData = false, tenterRafraichissement = true } = options;

  const url = new URL(`${API_BASE_URL}${chemin}`);
  if (params) {
    Object.entries(params).forEach(([cle, valeur]) => {
      if (valeur !== undefined && valeur !== null && valeur !== "") url.searchParams.set(cle, valeur);
    });
  }

  const entetes = {};
  const accessToken = obtenirAccessToken();
  if (accessToken) entetes.Authorization = `Bearer ${accessToken}`;
  if (!estFormData && corps !== undefined) entetes["Content-Type"] = "application/json";

  let reponse;
  try {
    reponse = await fetch(url, {
      method,
      headers: entetes,
      body: corps === undefined ? undefined : estFormData ? corps : JSON.stringify(corps),
    });
  } catch {
    throw new ApiError("Impossible de contacter le serveur. Vérifiez votre connexion.", 0, null);
  }

  if (reponse.status === 401 && tenterRafraichissement) {
    const ok = await rafraichirToken();
    if (ok) {
      return requeteApi(chemin, { ...options, tenterRafraichissement: false });
    }
    viderSession();
    document.dispatchEvent(new CustomEvent("sodeci:session-expiree"));
    throw new ApiError("Session expirée, veuillez vous reconnecter.", 401, null);
  }

  if (reponse.status === 204) return null;

  const texte = await reponse.text();
  const donnees = texte ? JSON.parse(texte) : null;

  if (!reponse.ok) {
    const message = donnees?.erreur?.message || `Erreur ${reponse.status}.`;
    throw new ApiError(message, reponse.status, donnees);
  }
  return donnees;
}
