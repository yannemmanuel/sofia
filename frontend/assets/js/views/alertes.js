import { requeteApi } from "../api.js";
import {
  afficherChargement,
  afficherErreur,
  badgeNiveau,
  construirePagination,
  construireTable,
  formaterDateHeure,
  LIBELLES_NIVEAU,
  notifier,
  ouvrirModale,
} from "../ui.js";
import { obtenirUtilisateur } from "../state.js";

const LIBELLES_TYPE = {
  RUPTURE: "Rupture",
  STOCK_NEGATIF: "Stock négatif",
  DORMANCE: "Dormance",
  BESOIN_PREVISIONNEL: "Besoin prévisionnel",
  QUALITE_IMPORT: "Qualité import",
};
const LIBELLES_STATUT = { NOUVELLE: "Nouvelle", EN_COURS: "En cours", RESOLUE: "Résolue", IGNOREE: "Ignorée" };

let filtres = { type_alerte: "", niveau: "", statut: "", ouvertes: "true" };
let page = 1;

export async function afficherAlertes(conteneur) {
  filtres = { type_alerte: "", niveau: "", statut: "", ouvertes: "true" };
  page = 1;

  conteneur.innerHTML = `
    <h1>Alertes</h1>
    <p class="sous-titre">Détection automatique multiniveaux (rupture, stock négatif, dormance, besoin prévisionnel, qualité d'import).</p>
    <div id="compteurs-alertes"></div>
    <div class="carte">
      <div class="barre-filtres">
        <label>Type
          <select id="filtre-type">
            <option value="">Tous</option>
            ${Object.entries(LIBELLES_TYPE).map(([v, l]) => `<option value="${v}">${l}</option>`).join("")}
          </select>
        </label>
        <label>Niveau
          <select id="filtre-niveau">
            <option value="">Tous</option>
            ${Object.entries(LIBELLES_NIVEAU).map(([v, l]) => `<option value="${v}">${l}</option>`).join("")}
          </select>
        </label>
        <label>Statut
          <select id="filtre-statut">
            <option value="">Tous</option>
            ${Object.entries(LIBELLES_STATUT).map(([v, l]) => `<option value="${v}">${l}</option>`).join("")}
          </select>
        </label>
        <label>Ouvertes uniquement
          <select id="filtre-ouvertes">
            <option value="true" selected>Oui</option>
            <option value="">Non (toutes)</option>
          </select>
        </label>
        <button type="button" id="bouton-filtrer" class="bouton-secondaire">Filtrer</button>
      </div>
      <div id="zone-tableau"></div>
      <div id="zone-pagination"></div>
    </div>
  `;

  chargerCompteurs(conteneur);

  conteneur.querySelector("#bouton-filtrer").addEventListener("click", () => {
    filtres = {
      type_alerte: conteneur.querySelector("#filtre-type").value,
      niveau: conteneur.querySelector("#filtre-niveau").value,
      statut: conteneur.querySelector("#filtre-statut").value,
      ouvertes: conteneur.querySelector("#filtre-ouvertes").value,
    };
    page = 1;
    chargerListe(conteneur);
  });

  await chargerListe(conteneur);
}

async function chargerCompteurs(conteneur) {
  const zone = conteneur.querySelector("#compteurs-alertes");
  try {
    const compteurs = await requeteApi("/alerts/alertes/compteurs/");
    zone.innerHTML = `
      <div class="grille-badges">
        ${["CRITIQUE", "ELEVE", "MOYEN", "FAIBLE"]
          .map((n) => `<div class="badge-compteur">${badgeNiveau(n, LIBELLES_NIVEAU[n])}<span>${compteurs[n] ?? 0}</span></div>`)
          .join("")}
      </div>
    `;
  } catch {
    zone.innerHTML = "";
  }
}

async function chargerListe(conteneur) {
  const zoneTableau = conteneur.querySelector("#zone-tableau");
  const zonePagination = conteneur.querySelector("#zone-pagination");
  afficherChargement(zoneTableau);
  zonePagination.innerHTML = "";

  try {
    const donnees = await requeteApi("/alerts/alertes/", { params: { ...filtres, page } });
    zoneTableau.innerHTML = construireTable(colonnes(), donnees.results);
    attacherActionsTraitement(zoneTableau, conteneur);
    zonePagination.appendChild(
      construirePagination(donnees, (p) => {
        page = p;
        chargerListe(conteneur);
      })
    );
  } catch (erreur) {
    afficherErreur(zoneTableau, erreur);
  }
}

function colonnes() {
  const utilisateur = obtenirUtilisateur();
  const peutTraiter = utilisateur && ["RESPONSABLE", "DIRECTION"].includes(utilisateur.role);
  const colonnesBase = [
    { titre: "Niveau", rendu: (l) => badgeNiveau(l.niveau, LIBELLES_NIVEAU[l.niveau]) },
    { titre: "Type", rendu: (l) => LIBELLES_TYPE[l.type_alerte] || l.type_alerte },
    { titre: "Titre", cle: "titre" },
    { titre: "Magasin", rendu: (l) => l.magasin_code || "—" },
    { titre: "Article", rendu: (l) => l.article_code || "—" },
    { titre: "Statut", rendu: (l) => LIBELLES_STATUT[l.statut] || l.statut },
    { titre: "Créée le", rendu: (l) => formaterDateHeure(l.cree_le) },
  ];
  if (peutTraiter) {
    colonnesBase.push({
      titre: "",
      rendu: (l) =>
        ["RESOLUE", "IGNOREE"].includes(l.statut)
          ? "—"
          : `<button type="button" class="bouton-secondaire bouton-traiter" data-id="${l.id}">Traiter</button>`,
    });
  }
  return colonnesBase;
}

function attacherActionsTraitement(zoneTableau, conteneur) {
  zoneTableau.querySelectorAll(".bouton-traiter").forEach((bouton) => {
    bouton.addEventListener("click", () => ouvrirModaleTraitement(bouton.dataset.id, conteneur));
  });
}

function ouvrirModaleTraitement(idAlerte, conteneur) {
  ouvrirModale({
    titre: "Traiter l'alerte",
    contenuHtml: `
      <form id="formulaire-traitement">
        <label>Statut
          <select name="statut" required>
            <option value="EN_COURS">En cours</option>
            <option value="RESOLUE">Résolue</option>
            <option value="IGNOREE">Ignorée</option>
          </select>
        </label>
        <label>Commentaire
          <textarea name="commentaire_traitement" rows="3"></textarea>
        </label>
        <p class="message-erreur" hidden></p>
        <div class="modale-actions">
          <button type="submit">Enregistrer</button>
        </div>
      </form>
    `,
    onMonte: (corpsModale, fermer) => {
      const formulaire = corpsModale.querySelector("form");
      formulaire.addEventListener("submit", async (evenement) => {
        evenement.preventDefault();
        const zoneErreur = formulaire.querySelector(".message-erreur");
        try {
          await requeteApi(`/alerts/alertes/${idAlerte}/traiter/`, {
            method: "POST",
            corps: {
              statut: formulaire.statut.value,
              commentaire_traitement: formulaire.commentaire_traitement.value,
            },
          });
          notifier("Alerte mise à jour.", "succes");
          fermer();
          chargerCompteurs(conteneur);
          chargerListe(conteneur);
        } catch (erreur) {
          zoneErreur.textContent = erreur?.message || "Échec de la mise à jour.";
          zoneErreur.hidden = false;
        }
      });
    },
  });
}
