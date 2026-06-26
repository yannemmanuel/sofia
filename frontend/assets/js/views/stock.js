import { requeteApi } from "../api.js";
import { afficherChargement, afficherErreur, badgeNiveau, construirePagination, construireTable, formaterDate, formaterNombre } from "../ui.js";

const COLONNES = [
  { titre: "Article", rendu: (l) => `${l.article_code} — ${l.article_designation}` },
  { titre: "Magasin", rendu: (l) => `${l.magasin_code} — ${l.magasin_nom}` },
  { titre: "Qté théorique", rendu: (l) => formaterNombre(l.quantite_theorique, 2) },
  { titre: "Valeur", rendu: (l) => formaterNombre(l.valeur_theorique, 2) },
  { titre: "Couverture (j)", rendu: (l) => (l.couverture_jours === null ? "—" : formaterNombre(l.couverture_jours, 1)) },
  { titre: "Dernière entrée", rendu: (l) => formaterDate(l.derniere_entree_le) },
  { titre: "Dernière sortie", rendu: (l) => formaterDate(l.derniere_sortie_le) },
  { titre: "Stock négatif", rendu: (l) => (l.est_stock_negatif ? badgeNiveau("CRITIQUE", "Oui") : "Non") },
];

let filtres = { search: "", magasin: "", negatif: "", couverture_jours_max: "" };
let page = 1;

export async function afficherStock(conteneur) {
  filtres = { search: "", magasin: "", negatif: "", couverture_jours_max: "" };
  page = 1;

  conteneur.innerHTML = `
    <h1>Stock théorique</h1>
    <p class="sous-titre">Vue centralisée du stock reconstitué à partir des mouvements importés (lecture seule).</p>
    <div class="carte">
      <div class="barre-filtres">
        <label>Recherche <input type="text" id="filtre-recherche" placeholder="Article, magasin…" /></label>
        <label>Magasin <select id="filtre-magasin"><option value="">Tous</option></select></label>
        <label>Stock négatif
          <select id="filtre-negatif">
            <option value="">Tous</option>
            <option value="true">Oui</option>
            <option value="false">Non</option>
          </select>
        </label>
        <label>Couverture ≤ (jours) <input type="number" id="filtre-couverture-max" min="0" /></label>
        <button type="button" id="bouton-filtrer" class="bouton-secondaire">Filtrer</button>
      </div>
      <div id="zone-tableau"></div>
      <div id="zone-pagination"></div>
    </div>
  `;

  chargerMagasins(conteneur);
  conteneur.querySelector("#bouton-filtrer").addEventListener("click", () => {
    filtres = {
      search: conteneur.querySelector("#filtre-recherche").value,
      magasin: conteneur.querySelector("#filtre-magasin").value,
      negatif: conteneur.querySelector("#filtre-negatif").value,
      couverture_jours_max: conteneur.querySelector("#filtre-couverture-max").value,
    };
    page = 1;
    chargerListe(conteneur);
  });

  await chargerListe(conteneur);
}

async function chargerMagasins(conteneur) {
  try {
    const donnees = await requeteApi("/references/magasins/", { params: { page_size: 200 } });
    const select = conteneur.querySelector("#filtre-magasin");
    (donnees.results || donnees).forEach((m) => {
      const option = document.createElement("option");
      option.value = m.id;
      option.textContent = `${m.code} — ${m.nom}`;
      select.appendChild(option);
    });
  } catch {
    // Filtre magasin simplement indisponible si la liste ne charge pas.
  }
}

async function chargerListe(conteneur) {
  const zoneTableau = conteneur.querySelector("#zone-tableau");
  const zonePagination = conteneur.querySelector("#zone-pagination");
  afficherChargement(zoneTableau);
  zonePagination.innerHTML = "";

  try {
    const donnees = await requeteApi("/stock/theorique/", { params: { ...filtres, page } });
    zoneTableau.innerHTML = construireTable(COLONNES, donnees.results);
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
