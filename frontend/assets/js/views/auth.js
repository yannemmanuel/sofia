import { requeteApi } from "../api.js";
import { construireNavigation, naviguerVers } from "../router.js";
import { enregistrerTokens, enregistrerUtilisateur } from "../state.js";
import { el } from "../ui.js";

export async function afficherLogin(conteneur) {
  conteneur.appendChild(
    el(`
      <div class="conteneur-login">
        <form class="carte formulaire-login">
          <h1>Connexion</h1>
          <p class="sous-titre">Système d'aide à la décision · Optimisation des stocks SODECI</p>
          <label for="champ-username">Identifiant
            <input id="champ-username" name="username" type="text" autocomplete="username" required />
          </label>
          <label for="champ-password">Mot de passe
            <input id="champ-password" name="password" type="password" autocomplete="current-password" required />
          </label>
          <p class="message-erreur" hidden></p>
          <button type="submit">Se connecter</button>
        </form>
      </div>
    `)
  );

  const formulaire = conteneur.querySelector("form");
  const zoneErreur = formulaire.querySelector(".message-erreur");

  formulaire.addEventListener("submit", async (evenement) => {
    evenement.preventDefault();
    zoneErreur.hidden = true;
    const bouton = formulaire.querySelector("button[type=submit]");
    bouton.disabled = true;
    bouton.textContent = "Connexion…";

    try {
      const tokens = await requeteApi("/auth/token/", {
        method: "POST",
        corps: { username: formulaire.username.value.trim(), password: formulaire.password.value },
      });
      enregistrerTokens(tokens.access, tokens.refresh);

      const utilisateur = await requeteApi("/comptes/me/");
      enregistrerUtilisateur(utilisateur);

      construireNavigation();
      naviguerVers("/dashboard");
    } catch (erreur) {
      zoneErreur.textContent = erreur?.message || "Identifiants invalides.";
      zoneErreur.hidden = false;
    } finally {
      bouton.disabled = false;
      bouton.textContent = "Se connecter";
    }
  });
}
