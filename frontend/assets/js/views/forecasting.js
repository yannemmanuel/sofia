import { requeteApi } from "../api.js";
import { afficherChargement, afficherErreur, construirePagination, construireTable, formaterNombre } from "../ui.js";

const LIBELLES_METHODE = { MOYENNE_MOBILE: "Moyenne mobile", HOLT: "Lissage exponentiel (Holt)" };

const COLONNES = [
  { titre: "Article", rendu: (l) => `${l.article_code} — ${l.article_designation}` },
  { titre: "Magasin", rendu: (l) => `${l.magasin_code} — ${l.magasin_nom}` },
  { titre: "Méthode", rendu: (l) => LIBELLES_METHODE[l.methode] || l.methode },
  { titre: "Horizon (j)", cle: "horizon_jours" },
  { titre: "Conso. prévue totale", rendu: (l) => formaterNombre(l.consommation_prevue_totale, 2) },
  { titre: "Conso. prévue / jour", rendu: (l) => formaterNombre(l.consommation_prevue_journaliere, 2) },
  {
    titre: "Stock projeté fin horizon",
    rendu: (l) => (l.stock_projete_fin_horizon === null ? "—" : formaterNombre(l.stock_projete_fin_horizon, 2)),
  },
  { titre: "Besoin complémentaire", rendu: (l) => formaterNombre(l.besoin_complementaire, 2) },
];

let filtres = { search: "", magasin: "", avec_besoin: "true" };
let page = 1;

export async function afficherForecasting(conteneur) {
  filtres = { search: "", magasin: "", avec_besoin: "true" };
  page = 1;

  conteneur.innerHTML = `
    <h1>Prévisions</h1>
    <p class="sous-titre">Prévision des consommations et besoins futurs par couple article/magasin.</p>
    <div class="carte">
      <div class="barre-filtres">
        <label>Recherche <input type="text" id="filtre-recherche" placeholder="Article, magasin…" /></label>
        <label>Magasin <select id="filtre-magasin"><option value="">Tous</option></select></label>
        <label>Besoin non couvert
          <select id="filtre-avec-besoin">
            <option value="true" selected>Oui</option>
            <option value="">Tous</option>
          </select>
        </label>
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
      avec_besoin: conteneur.querySelector("#filtre-avec-besoin").value,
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
    const donnees = await requeteApi("/forecasting/previsions/", { params: { ...filtres, page } });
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
