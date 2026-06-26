import { requeteApi } from "../api.js";
import { afficherChargement, afficherErreur, badgeNiveau, construirePagination, construireTable, LIBELLES_NIVEAU } from "../ui.js";

const COLONNES = [
  { titre: "Article", rendu: (l) => `${l.article_code} — ${l.article_designation}` },
  { titre: "Magasin", rendu: (l) => `${l.magasin_code} — ${l.magasin_nom}` },
  { titre: "Rupture", rendu: (l) => `${l.score_rupture} ${badgeNiveau(l.niveau_rupture, LIBELLES_NIVEAU[l.niveau_rupture])}` },
  { titre: "Dormance", rendu: (l) => `${l.score_dormance} ${badgeNiveau(l.niveau_dormance, LIBELLES_NIVEAU[l.niveau_dormance])}` },
  { titre: "Priorité appro.", rendu: (l) => `${l.score_priorite} ${badgeNiveau(l.niveau_priorite, LIBELLES_NIVEAU[l.niveau_priorite])}` },
];

let filtres = { search: "", magasin: "", niveau_priorite: "" };
let page = 1;

export async function afficherScoring(conteneur) {
  filtres = { search: "", magasin: "", niveau_priorite: "" };
  page = 1;

  conteneur.innerHTML = `
    <h1>Scoring</h1>
    <p class="sous-titre">Scoring intelligent : risque de rupture, dormance et priorité de réapprovisionnement.</p>
    <div class="carte">
      <div class="barre-filtres">
        <label>Recherche <input type="text" id="filtre-recherche" placeholder="Article, magasin…" /></label>
        <label>Magasin <select id="filtre-magasin"><option value="">Tous</option></select></label>
        <label>Niveau de priorité
          <select id="filtre-niveau-priorite">
            <option value="">Tous</option>
            ${Object.entries(LIBELLES_NIVEAU).map(([v, l]) => `<option value="${v}">${l}</option>`).join("")}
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
      niveau_priorite: conteneur.querySelector("#filtre-niveau-priorite").value,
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
    const donnees = await requeteApi("/scoring/scores/", { params: { ...filtres, page } });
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
