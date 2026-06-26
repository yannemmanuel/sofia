import { requeteApi } from "../api.js";
import {
  afficherChargement,
  badgeNiveau,
  construireTable,
  formaterDate,
  formaterNombre,
  formaterPourcentage,
  LIBELLES_NIVEAU,
} from "../ui.js";

const COLONNES_TOP_RISQUES = [
  { titre: "Article", rendu: (l) => `${l.article_code} — ${l.article_designation}` },
  { titre: "Magasin", rendu: (l) => `${l.magasin_code} — ${l.magasin_nom}` },
  { titre: "Rupture", rendu: (l) => `${l.score_rupture} ${badgeNiveau(l.niveau_rupture, LIBELLES_NIVEAU[l.niveau_rupture])}` },
  { titre: "Dormance", rendu: (l) => `${l.score_dormance} ${badgeNiveau(l.niveau_dormance, LIBELLES_NIVEAU[l.niveau_dormance])}` },
  { titre: "Priorité appro.", rendu: (l) => `${l.score_priorite} ${badgeNiveau(l.niveau_priorite, LIBELLES_NIVEAU[l.niveau_priorite])}` },
];

const COLONNES_BESOINS_URGENTS = [
  { titre: "Article", rendu: (l) => `${l.article_code} — ${l.article_designation}` },
  { titre: "Magasin", rendu: (l) => `${l.magasin_code} — ${l.magasin_nom}` },
  { titre: "Horizon (j)", cle: "horizon_jours" },
  { titre: "Conso. prévue", rendu: (l) => formaterNombre(l.consommation_prevue_totale, 2) },
  {
    titre: "Stock projeté fin horizon",
    rendu: (l) => (l.stock_projete_fin_horizon === null ? "—" : formaterNombre(l.stock_projete_fin_horizon, 2)),
  },
  { titre: "Besoin complémentaire", rendu: (l) => formaterNombre(l.besoin_complementaire, 2) },
];

export async function afficherDashboard(conteneur) {
  afficherChargement(conteneur);
  const donnees = await requeteApi("/dashboards/synthese/");
  conteneur.innerHTML = "";

  const entete = document.createElement("div");
  entete.innerHTML = `<h1>Tableau de bord</h1><p class="sous-titre">${libellePerimetre(donnees.profil)}</p>`;
  conteneur.appendChild(entete);

  conteneur.appendChild(construireCartesKpi(donnees.kpis || {}));
  conteneur.appendChild(construireBadgesAlertes(donnees.alertes || {}));

  const sectionTopRisques = document.createElement("section");
  sectionTopRisques.className = "carte";
  sectionTopRisques.innerHTML = "<h2>Top 10 — Priorité de réapprovisionnement</h2>";
  sectionTopRisques.insertAdjacentHTML("beforeend", construireTable(COLONNES_TOP_RISQUES, donnees.top_risques || []));
  conteneur.appendChild(sectionTopRisques);

  const sectionBesoins = document.createElement("section");
  sectionBesoins.className = "carte";
  sectionBesoins.innerHTML = "<h2>Top 10 — Besoins futurs non couverts</h2>";
  sectionBesoins.insertAdjacentHTML("beforeend", construireTable(COLONNES_BESOINS_URGENTS, donnees.besoins_urgents || []));
  conteneur.appendChild(sectionBesoins);
}

function libellePerimetre(profil) {
  if (!profil) return "";
  if (profil.role === "DIRECTION") return "Vision nationale — tous magasins.";
  if (profil.nb_magasins_perimetre === 1) return "Périmètre : 1 magasin.";
  if (typeof profil.nb_magasins_perimetre === "number") return `Périmètre : ${profil.nb_magasins_perimetre} magasin(s).`;
  return "";
}

function construireCartesKpi(kpis) {
  const conteneur = document.createElement("div");
  const grille = document.createElement("div");
  grille.className = "grille-cartes";
  const cartes = [
    { titre: "Valeur du stock (FCFA)", valeur: formaterNombre(kpis.valeur_totale_stock) },
    { titre: "Couples article/magasin suivis", valeur: formaterNombre(kpis.nb_couples_suivis) },
    { titre: "Couverture moyenne (j)", valeur: formaterNombre(kpis.couverture_moyenne_jours, 1) },
    { titre: "Taux de rupture", valeur: formaterPourcentage(kpis.taux_rupture) },
    { titre: "Taux de dormance", valeur: formaterPourcentage(kpis.taux_dormance) },
    { titre: "Stocks négatifs", valeur: formaterNombre(kpis.nb_stocks_negatifs) },
  ];
  grille.innerHTML = cartes
    .map((c) => `<div class="carte carte-kpi"><span class="kpi-titre">${c.titre}</span><span class="kpi-valeur">${c.valeur}</span></div>`)
    .join("");
  conteneur.appendChild(grille);

  if (kpis.date_snapshot) {
    const horodatage = document.createElement("p");
    horodatage.className = "sous-titre";
    horodatage.textContent = `Données au ${formaterDate(kpis.date_snapshot)}.`;
    conteneur.appendChild(horodatage);
  }
  return conteneur;
}

function construireBadgesAlertes(alertes) {
  const section = document.createElement("section");
  section.className = "carte";
  const niveaux = ["CRITIQUE", "ELEVE", "MOYEN", "FAIBLE"];
  section.innerHTML = `
    <h2>Alertes ouvertes (${formaterNombre(alertes.total || 0)})</h2>
    <div class="grille-badges">
      ${niveaux
        .map((n) => `<div class="badge-compteur">${badgeNiveau(n, LIBELLES_NIVEAU[n])}<span>${formaterNombre(alertes[n] || 0)}</span></div>`)
        .join("")}
    </div>
  `;
  return section;
}
