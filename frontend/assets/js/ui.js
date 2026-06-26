export function formaterNombre(valeur, decimales = 0) {
  if (valeur === null || valeur === undefined || valeur === "") return "—";
  return Number(valeur).toLocaleString("fr-FR", { minimumFractionDigits: decimales, maximumFractionDigits: decimales });
}

export function formaterPourcentage(valeur, decimales = 1) {
  if (valeur === null || valeur === undefined || valeur === "") return "—";
  return `${(Number(valeur) * 100).toLocaleString("fr-FR", { minimumFractionDigits: decimales, maximumFractionDigits: decimales })} %`;
}

export function formaterDate(valeur) {
  if (!valeur) return "—";
  const date = new Date(valeur);
  if (Number.isNaN(date.getTime())) return valeur;
  return date.toLocaleDateString("fr-FR");
}

export function formaterDateHeure(valeur) {
  if (!valeur) return "—";
  const date = new Date(valeur);
  if (Number.isNaN(date.getTime())) return valeur;
  return date.toLocaleString("fr-FR");
}

const CLASSES_NIVEAU = {
  CRITIQUE: "badge badge-critique",
  ELEVE: "badge badge-eleve",
  MOYEN: "badge badge-moyen",
  FAIBLE: "badge badge-faible",
};

export const LIBELLES_NIVEAU = {
  CRITIQUE: "Critique",
  ELEVE: "Élevé",
  MOYEN: "Moyen",
  FAIBLE: "Faible",
};

export function badgeNiveau(niveau, libelle) {
  const classe = CLASSES_NIVEAU[niveau] || "badge";
  return `<span class="${classe}">${libelle || niveau || "—"}</span>`;
}

export function el(html) {
  const modele = document.createElement("template");
  modele.innerHTML = html.trim();
  return modele.content.firstElementChild;
}

export function afficherChargement(conteneur, message = "Chargement…") {
  conteneur.innerHTML = `<p class="etat-info">${message}</p>`;
}

export function afficherErreur(conteneur, erreur) {
  conteneur.innerHTML = `<p class="etat-erreur">${erreur?.message || erreur}</p>`;
}

let identifiantToastTimeout;
export function notifier(message, type = "info") {
  let zone = document.getElementById("zone-toast");
  if (!zone) {
    zone = document.createElement("div");
    zone.id = "zone-toast";
    document.body.appendChild(zone);
  }
  zone.className = `toast-${type}`;
  zone.textContent = message;
  requestAnimationFrame(() => zone.classList.add("toast-visible"));
  clearTimeout(identifiantToastTimeout);
  identifiantToastTimeout = setTimeout(() => zone.classList.remove("toast-visible"), 4000);
}

/**
 * Construit un <table> à partir d'une définition de colonnes ({titre, cle?, rendu?(ligne)}) et
 * d'un tableau de lignes. Réutilisé par toutes les vues listant des données paginées (alertes,
 * stock, scoring, prévisions, imports, mouvements) pour ne pas dupliquer le balisage HTML.
 */
export function construireTable(colonnes, lignes) {
  if (!lignes.length) return `<p class="etat-info">Aucune donnée pour ce périmètre / ces filtres.</p>`;
  const entetes = colonnes.map((c) => `<th>${c.titre}</th>`).join("");
  const corps = lignes
    .map((ligne) => {
      const cellules = colonnes.map((c) => `<td>${c.rendu ? c.rendu(ligne) : ligne[c.cle] ?? "—"}</td>`).join("");
      return `<tr>${cellules}</tr>`;
    })
    .join("");
  return `<div class="tableau-conteneur"><table class="tableau-donnees"><thead><tr>${entetes}</tr></thead><tbody>${corps}</tbody></table></div>`;
}

/** Barre Précédent/Suivant pour une réponse paginée au format `StandardResultsSetPagination`. */
export function construirePagination(donnees, onChange) {
  const conteneur = document.createElement("div");
  conteneur.className = "pagination";
  if (!donnees || donnees.total_pages <= 1) return conteneur;

  conteneur.innerHTML = `
    <button class="bouton-pagination bouton-secondaire" data-action="prev" ${!donnees.previous ? "disabled" : ""}>&larr; Précédent</button>
    <span class="pagination-info">Page ${donnees.current_page} / ${donnees.total_pages} (${donnees.count} résultats)</span>
    <button class="bouton-pagination bouton-secondaire" data-action="next" ${!donnees.next ? "disabled" : ""}>Suivant &rarr;</button>
  `;
  conteneur.querySelector('[data-action="prev"]')?.addEventListener("click", () => onChange(donnees.current_page - 1));
  conteneur.querySelector('[data-action="next"]')?.addEventListener("click", () => onChange(donnees.current_page + 1));
  return conteneur;
}

/** Modale minimale (confirmation / petit formulaire). `contenuHtml` doit inclure ses propres champs. */
export function ouvrirModale({ titre, contenuHtml, onMonte }) {
  const fond = el(`
    <div class="fond-modale">
      <div class="modale">
        <div class="modale-entete">
          <h2>${titre}</h2>
          <button class="modale-fermer" type="button" aria-label="Fermer">&times;</button>
        </div>
        <div class="modale-corps">${contenuHtml}</div>
      </div>
    </div>
  `);
  const fermer = () => fond.remove();
  fond.querySelector(".modale-fermer").addEventListener("click", fermer);
  fond.addEventListener("click", (evenement) => {
    if (evenement.target === fond) fermer();
  });
  document.body.appendChild(fond);
  if (onMonte) onMonte(fond.querySelector(".modale-corps"), fermer);
  return fermer;
}
