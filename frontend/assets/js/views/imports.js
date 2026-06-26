import { requeteApi } from "../api.js";
import {
  afficherChargement,
  afficherErreur,
  badgeNiveau,
  construirePagination,
  construireTable,
  formaterDate,
  formaterDateHeure,
  formaterNombre,
  formaterPourcentage,
  notifier,
  ouvrirModale,
} from "../ui.js";

const LIBELLES_STATUT_IMPORT = { EN_ATTENTE: "En attente", EN_COURS: "En cours", REUSSI: "Réussi", PARTIEL: "Partiel", ECHEC: "Échec" };
const NIVEAU_PAR_STATUT_IMPORT = { REUSSI: "FAIBLE", PARTIEL: "MOYEN", ECHEC: "CRITIQUE", EN_COURS: "MOYEN", EN_ATTENTE: "MOYEN" };
const LIBELLES_TYPE_MOUVEMENT = {
  ENTREE: "Entrée",
  SORTIE: "Sortie",
  TRANSFERT_ENTRANT: "Transfert entrant",
  TRANSFERT_SORTANT: "Transfert sortant",
  AJUSTEMENT_POSITIF: "Ajustement +",
  AJUSTEMENT_NEGATIF: "Ajustement -",
};

const COLONNES_LOTS = [
  { titre: "#", cle: "id" },
  { titre: "Fichier", cle: "nom_fichier_original" },
  { titre: "Statut", rendu: (l) => badgeNiveau(NIVEAU_PAR_STATUT_IMPORT[l.statut], LIBELLES_STATUT_IMPORT[l.statut]) },
  { titre: "Déposé par", rendu: (l) => l.utilisateur_nom || "—" },
  { titre: "Déposé le", rendu: (l) => formaterDateHeure(l.cree_le) },
  { titre: "Lignes importées", rendu: (l) => `${formaterNombre(l.nb_lignes_importees)} / ${formaterNombre(l.nb_lignes_total)}` },
  { titre: "Taux de rejet", rendu: (l) => formaterPourcentage(l.taux_rejet) },
  {
    titre: "",
    rendu: (l) =>
      l.nb_lignes_rejetees > 0
        ? `<button type="button" class="bouton-secondaire bouton-voir-rejets" data-id="${l.id}">Lignes rejetées</button>`
        : "—",
  },
];

const COLONNES_MOUVEMENTS = [
  { titre: "Date", rendu: (l) => formaterDate(l.date_mouvement) },
  { titre: "Article", rendu: (l) => `${l.article_code} — ${l.article_designation}` },
  { titre: "Magasin", cle: "magasin_code" },
  { titre: "Type", rendu: (l) => LIBELLES_TYPE_MOUVEMENT[l.type_mouvement] || l.type_mouvement },
  { titre: "Quantité", rendu: (l) => formaterNombre(l.quantite, 2) },
  { titre: "Valeur", rendu: (l) => (l.valeur_mouvement === null ? "—" : formaterNombre(l.valeur_mouvement, 2)) },
  { titre: "Fournisseur", rendu: (l) => l.fournisseur_nom || "—" },
  { titre: "Pièce", rendu: (l) => l.reference_piece || "—" },
];

let pageLots = 1;
let pageMouvements = 1;
let filtresMouvements = { date_debut: "", date_fin: "", type_mouvement: "" };

export async function afficherImports(conteneur) {
  pageLots = 1;
  pageMouvements = 1;
  filtresMouvements = { date_debut: "", date_fin: "", type_mouvement: "" };

  conteneur.innerHTML = `
    <h1>Imports</h1>
    <p class="sous-titre">Dépôt de fichiers Excel/CSV de mouvements de stock issus de JADE et vue centralisée des mouvements importés.</p>

    <section class="carte">
      <h2>Importer un fichier de mouvements</h2>
      <form id="formulaire-import" class="barre-filtres">
        <label>Magasin cible (optionnel)
          <select name="magasin_cible"><option value="">—</option></select>
        </label>
        <label>Fichier (.xlsx, .xls, .csv)
          <input type="file" name="fichier" accept=".xlsx,.xls,.csv" required />
        </label>
        <button type="submit">Importer</button>
      </form>
      <p class="message-erreur" id="erreur-import" hidden></p>
    </section>

    <section class="carte">
      <h2>Historique des imports</h2>
      <div id="zone-tableau-lots"></div>
      <div id="zone-pagination-lots"></div>
    </section>

    <section class="carte">
      <h2>Mouvements de stock importés</h2>
      <div class="barre-filtres">
        <label>Depuis <input type="date" id="filtre-date-debut" /></label>
        <label>Jusqu'au <input type="date" id="filtre-date-fin" /></label>
        <label>Type
          <select id="filtre-type-mouvement">
            <option value="">Tous</option>
            ${Object.entries(LIBELLES_TYPE_MOUVEMENT).map(([v, l]) => `<option value="${v}">${l}</option>`).join("")}
          </select>
        </label>
        <button type="button" id="bouton-filtrer-mouvements" class="bouton-secondaire">Filtrer</button>
      </div>
      <div id="zone-tableau-mouvements"></div>
      <div id="zone-pagination-mouvements"></div>
    </section>
  `;

  chargerMagasins(conteneur);
  attacherFormulaireImport(conteneur);

  conteneur.querySelector("#bouton-filtrer-mouvements").addEventListener("click", () => {
    filtresMouvements = {
      date_debut: conteneur.querySelector("#filtre-date-debut").value,
      date_fin: conteneur.querySelector("#filtre-date-fin").value,
      type_mouvement: conteneur.querySelector("#filtre-type-mouvement").value,
    };
    pageMouvements = 1;
    chargerMouvements(conteneur);
  });

  await Promise.all([chargerLots(conteneur), chargerMouvements(conteneur)]);
}

async function chargerMagasins(conteneur) {
  try {
    const donnees = await requeteApi("/references/magasins/", { params: { page_size: 200 } });
    const select = conteneur.querySelector('select[name="magasin_cible"]');
    (donnees.results || donnees).forEach((magasin) => {
      const option = document.createElement("option");
      option.value = magasin.id;
      option.textContent = `${magasin.code} — ${magasin.nom}`;
      select.appendChild(option);
    });
  } catch {
    // Le formulaire reste utilisable sans la liste des magasins : champ optionnel.
  }
}

function attacherFormulaireImport(conteneur) {
  const formulaire = conteneur.querySelector("#formulaire-import");
  const zoneErreur = conteneur.querySelector("#erreur-import");

  formulaire.addEventListener("submit", async (evenement) => {
    evenement.preventDefault();
    zoneErreur.hidden = true;
    const fichier = formulaire.fichier.files[0];
    if (!fichier) return;

    const corps = new FormData();
    corps.append("type_import", "MOUVEMENTS_STOCK");
    corps.append("fichier", fichier);
    if (formulaire.magasin_cible.value) corps.append("magasin_cible", formulaire.magasin_cible.value);

    const bouton = formulaire.querySelector("button[type=submit]");
    bouton.disabled = true;
    bouton.textContent = "Import en cours…";
    try {
      const lot = await requeteApi("/imports/lots/", { method: "POST", corps, estFormData: true });
      notifier(
        `Import #${lot.id} : ${lot.nb_lignes_importees}/${lot.nb_lignes_total} ligne(s) importée(s).`,
        lot.statut === "ECHEC" ? "erreur" : "succes"
      );
      formulaire.reset();
      pageLots = 1;
      await Promise.all([chargerLots(conteneur), chargerMouvements(conteneur)]);
    } catch (erreur) {
      zoneErreur.textContent = erreur?.message || "Échec de l'import.";
      zoneErreur.hidden = false;
    } finally {
      bouton.disabled = false;
      bouton.textContent = "Importer";
    }
  });
}

async function chargerLots(conteneur) {
  const zoneTableau = conteneur.querySelector("#zone-tableau-lots");
  const zonePagination = conteneur.querySelector("#zone-pagination-lots");
  afficherChargement(zoneTableau);
  zonePagination.innerHTML = "";

  try {
    const donnees = await requeteApi("/imports/lots/", { params: { page: pageLots } });
    zoneTableau.innerHTML = construireTable(COLONNES_LOTS, donnees.results);
    attacherActionsLots(zoneTableau);
    zonePagination.appendChild(
      construirePagination(donnees, (page) => {
        pageLots = page;
        chargerLots(conteneur);
      })
    );
  } catch (erreur) {
    afficherErreur(zoneTableau, erreur);
  }
}

function attacherActionsLots(zoneTableau) {
  zoneTableau.querySelectorAll(".bouton-voir-rejets").forEach((bouton) => {
    bouton.addEventListener("click", () => ouvrirModaleLignesRejetees(bouton.dataset.id));
  });
}

function ouvrirModaleLignesRejetees(idLot) {
  ouvrirModale({
    titre: `Lignes rejetées — import #${idLot}`,
    contenuHtml: `<div id="contenu-rejets" class="etat-info">Chargement…</div>`,
    onMonte: async (corpsModale) => {
      const zone = corpsModale.querySelector("#contenu-rejets");
      try {
        const donnees = await requeteApi(`/imports/lots/${idLot}/lignes-rejetees/`);
        zone.outerHTML = construireTable(
          [
            { titre: "Ligne", cle: "numero_ligne" },
            { titre: "Erreur", cle: "message_erreur" },
            { titre: "Données brutes", rendu: (l) => `<code>${JSON.stringify(l.donnees_brutes)}</code>` },
          ],
          donnees.results
        );
      } catch (erreur) {
        zone.outerHTML = `<p class="etat-erreur">${erreur?.message || erreur}</p>`;
      }
    },
  });
}

async function chargerMouvements(conteneur) {
  const zoneTableau = conteneur.querySelector("#zone-tableau-mouvements");
  const zonePagination = conteneur.querySelector("#zone-pagination-mouvements");
  afficherChargement(zoneTableau);
  zonePagination.innerHTML = "";

  try {
    const donnees = await requeteApi("/imports/mouvements/", { params: { ...filtresMouvements, page: pageMouvements } });
    zoneTableau.innerHTML = construireTable(COLONNES_MOUVEMENTS, donnees.results);
    zonePagination.appendChild(
      construirePagination(donnees, (page) => {
        pageMouvements = page;
        chargerMouvements(conteneur);
      })
    );
  } catch (erreur) {
    afficherErreur(zoneTableau, erreur);
  }
}
