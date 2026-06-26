import { requeteApi } from "../api.js";
import { dessinerGraphiqueLigne } from "../charts.js";
import { afficherChargement, afficherErreur, formaterPourcentage } from "../ui.js";

const OPTIONS_JOURS = [7, 30, 90, 180];
const PANNEAUX = [
  { id: "graphique-couverture", titre: "Couverture moyenne (jours)" },
  { id: "graphique-taux", titre: "Taux de rupture / dormance" },
  { id: "graphique-comptes", titre: "Ruptures / dormants (nombre)" },
  { id: "graphique-valeur", titre: "Valeur totale du stock (FCFA)" },
];

export async function afficherTendances(conteneur) {
  conteneur.innerHTML = `
    <h1>Tendances</h1>
    <p class="sous-titre">Évolution quotidienne des indicateurs de stock sur votre périmètre.</p>
    <div class="carte">
      <label for="selecteur-jours">Période</label>
      <select id="selecteur-jours">
        ${OPTIONS_JOURS.map((j) => `<option value="${j}" ${j === 30 ? "selected" : ""}>${j} derniers jours</option>`).join("")}
      </select>
    </div>
    <div class="grille-deux-colonnes">
      ${PANNEAUX.map((p) => `<div class="carte"><h2>${p.titre}</h2><div id="${p.id}"></div></div>`).join("")}
    </div>
  `;

  const selecteur = conteneur.querySelector("#selecteur-jours");
  selecteur.addEventListener("change", () => chargerEtDessiner(conteneur, Number(selecteur.value)));
  await chargerEtDessiner(conteneur, 30);
}

async function chargerEtDessiner(conteneur, jours) {
  const zones = Object.fromEntries(PANNEAUX.map((p) => [p.id, conteneur.querySelector(`#${p.id}`)]));
  Object.values(zones).forEach((zone) => afficherChargement(zone));

  try {
    const points = await requeteApi("/dashboards/tendances/", { params: { jours } });
    const labels = points.map((p) => formaterLabelCourt(p.date_snapshot));
    const serie = (cle, nom, couleur) => ({
      nom,
      couleur,
      points: points.map((p, i) => ({ x: i, label: labels[i], y: Number(p[cle] ?? 0) })),
    });

    dessinerGraphiqueLigne(zones["graphique-couverture"], [serie("couverture_moyenne_jours", "Couverture (j)", "#2563eb")]);
    dessinerGraphiqueLigne(
      zones["graphique-taux"],
      [serie("taux_rupture", "Taux de rupture", "#dc2626"), serie("taux_dormance", "Taux de dormance", "#d97706")],
      { formatY: (v) => formaterPourcentage(v) }
    );
    dessinerGraphiqueLigne(zones["graphique-comptes"], [
      serie("nb_ruptures", "Ruptures", "#dc2626"),
      serie("nb_dormants", "Dormants", "#d97706"),
    ]);
    dessinerGraphiqueLigne(zones["graphique-valeur"], [serie("valeur_totale_stock", "Valeur stock", "#16a34a")]);
  } catch (erreur) {
    Object.values(zones).forEach((zone) => afficherErreur(zone, erreur));
  }
}

function formaterLabelCourt(valeurISO) {
  const date = new Date(valeurISO);
  if (Number.isNaN(date.getTime())) return valeurISO;
  return date.toLocaleDateString("fr-FR", { day: "2-digit", month: "2-digit" });
}
