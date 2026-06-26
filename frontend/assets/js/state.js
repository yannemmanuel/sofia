import { CLES_STOCKAGE } from "./config.js";

export function enregistrerTokens(access, refresh) {
  localStorage.setItem(CLES_STOCKAGE.ACCES, access);
  if (refresh) localStorage.setItem(CLES_STOCKAGE.RAFRAICHISSEMENT, refresh);
}

export function obtenirAccessToken() {
  return localStorage.getItem(CLES_STOCKAGE.ACCES);
}

export function obtenirRefreshToken() {
  return localStorage.getItem(CLES_STOCKAGE.RAFRAICHISSEMENT);
}

export function enregistrerUtilisateur(utilisateur) {
  localStorage.setItem(CLES_STOCKAGE.UTILISATEUR, JSON.stringify(utilisateur));
}

export function obtenirUtilisateur() {
  const brut = localStorage.getItem(CLES_STOCKAGE.UTILISATEUR);
  return brut ? JSON.parse(brut) : null;
}

export function estConnecte() {
  return Boolean(obtenirAccessToken() && obtenirUtilisateur());
}

export function viderSession() {
  Object.values(CLES_STOCKAGE).forEach((cle) => localStorage.removeItem(cle));
}
