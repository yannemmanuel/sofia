import { requeteApi } from "../api.js";
import { afficherChargement, afficherErreur, construireTable, formaterDate, formaterNombre, formaterPourcentage } from "../ui.js";

const COLONNES = [
  { titre: "Magasin", rendu: (l) => `${l.magasin_code} — ${l.magasin_nom}` },
  { titre: "Région", cle: "region" },
  { titre: "Valeur stock", rendu: (l) => formaterNombre(l.valeur_totale_stock) },
  { titre: "Couverture moy.", rendu: (l) => `${formaterNombre(l.couverture_moyenne_jours, 1)} j` },
  { titre: "Taux rupture", rendu: (l) => formaterPourcentage(l.taux_rupture) },
  { titre: "Taux dormance", rendu: (l) => formaterPourcentage(l.taux_dormance) },
  { titre: "Alertes ouvertes", cle: "nb_alertes_ouvertes" },
  { titre: "Données au", rendu: (l) => formaterDate(l.date_snapshot) },
];

export async function afficherClassement(conteneur) {
  conteneur.innerHTML = `
    <h1>Classement des magasins</h1>
    <p class="sous-titre">Classés par niveau de risque décroissant (taux de rupture puis taux de dormance).</p>
    <div class="carte" id="zone-classement"></div>
  `;
  const zone = conteneur.querySelector("#zone-classement");
  afficherChargement(zone);

  try {
    const lignes = await requeteApi("/dashboards/classement-magasins/");
    zone.innerHTML = construireTable(COLONNES, lignes);
  } catch (erreur) {
    afficherErreur(zone, erreur);
  }
}
