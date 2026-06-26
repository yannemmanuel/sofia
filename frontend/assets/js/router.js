import { afficherErreur } from "./ui.js";
import { estConnecte, obtenirUtilisateur, viderSession } from "./state.js";

const LIENS_NAV = [
  { chemin: "/dashboard", libelle: "Tableau de bord" },
  { chemin: "/classement", libelle: "Classement magasins", roles: ["RESPONSABLE", "DIRECTION"] },
  { chemin: "/tendances", libelle: "Tendances" },
  { chemin: "/alertes", libelle: "Alertes" },
  { chemin: "/imports", libelle: "Imports" },
  { chemin: "/stock", libelle: "Stock théorique" },
  { chemin: "/scoring", libelle: "Scoring" },
  { chemin: "/forecasting", libelle: "Prévisions" },
];

const routes = {};
let conteneurPrincipal;
let conteneurNav;
let jetonRouteActuelle = 0;

// Permet à une vue dont la requête initiale résout après un changement de route entre-temps
// de détecter qu'elle est obsolète et d'éviter d'écraser le contenu de la nouvelle route.
export function estJetonRouteObsolete(jeton) {
  return jeton !== jetonRouteActuelle;
}

export function definirRoutes(definitions) {
  Object.assign(routes, definitions);
}

export function initialiserRouteur({ principal, nav }) {
  conteneurPrincipal = principal;
  conteneurNav = nav;
  window.addEventListener("hashchange", gererChangementRoute);
  document.addEventListener("sodeci:session-expiree", () => {
    construireNavigation();
    naviguerVers("/login");
  });
}

export function naviguerVers(chemin) {
  if (window.location.hash === `#${chemin}`) {
    gererChangementRoute();
  } else {
    window.location.hash = `#${chemin}`;
  }
}

function cheminActuel() {
  return window.location.hash.replace(/^#/, "") || "/dashboard";
}

export async function gererChangementRoute() {
  const chemin = cheminActuel();
  const route = routes[chemin];

  if (!route) {
    conteneurPrincipal.innerHTML = `<p class="etat-erreur">Page introuvable.</p>`;
    return;
  }
  if (route.protegee && !estConnecte()) {
    naviguerVers("/login");
    return;
  }
  if (chemin === "/login" && estConnecte()) {
    naviguerVers("/dashboard");
    return;
  }
  if (route.roles && !route.roles.includes(obtenirUtilisateur()?.role)) {
    conteneurPrincipal.innerHTML = `<p class="etat-erreur">Cette section est réservée à un autre profil.</p>`;
    return;
  }

  marquerLienActif(chemin);
  conteneurPrincipal.innerHTML = "";
  try {
    await route.afficher(conteneurPrincipal);
  } catch (erreur) {
    afficherErreur(conteneurPrincipal, erreur);
  }
}

function marquerLienActif(chemin) {
  conteneurNav.querySelectorAll("a").forEach((lien) => {
    lien.classList.toggle("actif", lien.getAttribute("href") === `#${chemin}`);
  });
}

export function construireNavigation() {
  conteneurNav.innerHTML = "";
  if (!estConnecte()) return;

  const utilisateur = obtenirUtilisateur();
  LIENS_NAV.forEach(({ chemin, libelle, roles }) => {
    if (roles && !roles.includes(utilisateur.role)) return;
    const lien = document.createElement("a");
    lien.href = `#${chemin}`;
    lien.textContent = libelle;
    conteneurNav.appendChild(lien);
  });

  const boutonDeconnexion = document.createElement("button");
  boutonDeconnexion.type = "button";
  boutonDeconnexion.className = "bouton-deconnexion";
  boutonDeconnexion.textContent = `${utilisateur.first_name || utilisateur.username} · Déconnexion`;
  boutonDeconnexion.addEventListener("click", () => {
    viderSession();
    construireNavigation();
    naviguerVers("/login");
  });
  conteneurNav.appendChild(boutonDeconnexion);
}
