// Mini-graphique de tendance en SVG pur, sans dépendance externe (cohérent avec la consigne
// d'un frontend "simple" sans bibliothèque tierce ni étape de build).
const LARGEUR = 720;
const HAUTEUR = 260;
const MARGE = { haut: 16, bas: 28, gauche: 56, droite: 16 };
const PALETTE = ["#2563eb", "#dc2626", "#16a34a", "#d97706"];

/**
 * @param {HTMLElement} conteneur
 * @param {{nom: string, couleur: string, points: {x: any, label: string, y: number}[]}[]} series
 * @param {{formatY: (v: number) => string}} options
 */
export function dessinerGraphiqueLigne(conteneur, series, options = {}) {
  conteneur.innerHTML = "";
  const seriesAvecPoints = series.filter((s) => s.points.length > 0);
  if (!seriesAvecPoints.length) {
    conteneur.innerHTML = `<p class="etat-info">Pas assez de données pour tracer un graphique.</p>`;
    return;
  }

  const largeurTrace = LARGEUR - MARGE.gauche - MARGE.droite;
  const hauteurTrace = HAUTEUR - MARGE.haut - MARGE.bas;
  const nbPoints = Math.max(...seriesAvecPoints.map((s) => s.points.length));

  const toutesValeursY = seriesAvecPoints.flatMap((s) => s.points.map((p) => p.y));
  const minY = Math.min(0, ...toutesValeursY);
  const maxY = Math.max(...toutesValeursY, minY + 1);

  const xPourIndex = (i) => MARGE.gauche + (nbPoints <= 1 ? largeurTrace / 2 : (i / (nbPoints - 1)) * largeurTrace);
  const yPourValeur = (v) => MARGE.haut + hauteurTrace - ((v - minY) / (maxY - minY)) * hauteurTrace;

  const morceaux = [];

  morceaux.push(
    `<line x1="${MARGE.gauche}" y1="${MARGE.haut}" x2="${MARGE.gauche}" y2="${MARGE.haut + hauteurTrace}" class="axe" />`,
    `<line x1="${MARGE.gauche}" y1="${MARGE.haut + hauteurTrace}" x2="${MARGE.gauche + largeurTrace}" y2="${MARGE.haut + hauteurTrace}" class="axe" />`
  );

  [0, 0.5, 1].forEach((fraction) => {
    const valeur = minY + fraction * (maxY - minY);
    const y = yPourValeur(valeur);
    const texte = options.formatY ? options.formatY(valeur) : Math.round(valeur).toLocaleString("fr-FR");
    morceaux.push(
      `<line x1="${MARGE.gauche}" y1="${y}" x2="${MARGE.gauche + largeurTrace}" y2="${y}" class="grille" />`,
      `<text x="${MARGE.gauche - 8}" y="${y + 4}" class="etiquette-y" text-anchor="end">${texte}</text>`
    );
  });

  seriesAvecPoints.forEach((serie, indexSerie) => {
    const couleur = serie.couleur || PALETTE[indexSerie % PALETTE.length];
    const chemin = serie.points.map((p, i) => `${i === 0 ? "M" : "L"}${xPourIndex(i).toFixed(1)},${yPourValeur(p.y).toFixed(1)}`).join(" ");
    morceaux.push(`<path d="${chemin}" class="ligne-serie" stroke="${couleur}" fill="none" />`);
  });

  const pointsReference = seriesAvecPoints[0].points;
  const indicesEtiquettesX = [...new Set([0, Math.floor((pointsReference.length - 1) / 2), pointsReference.length - 1])];
  indicesEtiquettesX.forEach((i) => {
    morceaux.push(
      `<text x="${xPourIndex(i).toFixed(1)}" y="${HAUTEUR - 6}" class="etiquette-x" text-anchor="middle">${pointsReference[i].label}</text>`
    );
  });

  const svg = document.createElementNS("http://www.w3.org/2000/svg", "svg");
  svg.setAttribute("viewBox", `0 0 ${LARGEUR} ${HAUTEUR}`);
  svg.setAttribute("class", "graphique-svg");
  svg.innerHTML = morceaux.join("");
  conteneur.appendChild(svg);

  const legende = document.createElement("div");
  legende.className = "legende-graphique";
  legende.innerHTML = seriesAvecPoints
    .map((s, i) => `<span class="legende-item"><span class="legende-puce" style="background:${s.couleur || PALETTE[i % PALETTE.length]}"></span>${s.nom}</span>`)
    .join("");
  conteneur.appendChild(legende);
}
