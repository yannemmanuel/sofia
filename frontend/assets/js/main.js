import { afficherLogin } from "./views/auth.js";
import { afficherDashboard } from "./views/dashboard.js";
import { afficherClassement } from "./views/classement.js";
import { afficherTendances } from "./views/tendances.js";
import { afficherAlertes } from "./views/alertes.js";
import { afficherImports } from "./views/imports.js";
import { afficherStock } from "./views/stock.js";
import { afficherScoring } from "./views/scoring.js";
import { afficherForecasting } from "./views/forecasting.js";
import { construireNavigation, definirRoutes, gererChangementRoute, initialiserRouteur } from "./router.js";

definirRoutes({
  "/login": { afficher: afficherLogin, protegee: false },
  "/dashboard": { afficher: afficherDashboard, protegee: true },
  "/classement": { afficher: afficherClassement, protegee: true, roles: ["RESPONSABLE", "DIRECTION"] },
  "/tendances": { afficher: afficherTendances, protegee: true },
  "/alertes": { afficher: afficherAlertes, protegee: true },
  "/imports": { afficher: afficherImports, protegee: true },
  "/stock": { afficher: afficherStock, protegee: true },
  "/scoring": { afficher: afficherScoring, protegee: true },
  "/forecasting": { afficher: afficherForecasting, protegee: true },
});

document.addEventListener("DOMContentLoaded", () => {
  initialiserRouteur({
    principal: document.getElementById("contenu-principal"),
    nav: document.getElementById("navigation-principale"),
  });
  construireNavigation();
  gererChangementRoute();
});
