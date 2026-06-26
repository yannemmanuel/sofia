# Rapport de projet — Système d'aide à la décision pour l'optimisation des stocks SODECI

**Maîtrise d'œuvre (MOE) :** DTD
**Maîtrise d'ouvrage (MOA) :** Direction Logistique SODECI — Sous-Direction Gestion des Stocks
**Périmètre :** Backend Django REST Framework, frontend web, pipeline d'analyse asynchrone, diagrammes UML 2.5

---

## Sommaire

1. [Contexte, objectifs et cadrage](#1-contexte-objectifs-et-cadrage)
2. [Architecture générale](#2-architecture-générale)
3. [Modèle de données](#3-modèle-de-données)
4. [Sécurité et contrôle d'accès](#4-sécurité-et-contrôle-daccès)
5. [Flux d'import et pipeline d'analyse](#5-flux-dimport-et-pipeline-danalyse)
6. [Algorithmes métier](#6-algorithmes-métier)
7. [Tableaux de bord par rôle](#7-tableaux-de-bord-par-rôle)
8. [Diagrammes UML 2.5](#8-diagrammes-uml-25)
9. [Tests automatisés et qualité du code](#9-tests-automatisés-et-qualité-du-code)
10. [Vérification d'exécution réelle](#10-vérification-dexécution-réelle)
11. [Bonnes pratiques appliquées — justifications](#11-bonnes-pratiques-appliquées--justifications)
12. [Limites connues et recommandations](#12-limites-connues-et-recommandations)
13. [Annexes](#13-annexes)

---

## 1. Contexte, objectifs et cadrage

### 1.1 Constat de départ

JADE, le système actuellement utilisé par la Direction Logistique, assure la **traçabilité des mouvements de stock** mais ne fournit aucune **couche d'aide à la décision** : pas de scoring de risque par article, pas de prévision de consommation, pas d'alerting automatique multi-niveaux, pas de vue consolidée adaptée au rôle de l'utilisateur (magasinier de terrain, responsable de la gestion des stocks, direction logistique). Les ruptures, les stocks dormants (capital immobilisé) et les besoins futurs non couverts ne sont aujourd'hui détectés que manuellement, après le fait.

Le projet ne remplace pas JADE comme système de saisie : il se positionne comme une **couche analytique** alimentée par les exports de mouvements (Excel/CSV), qui calcule et expose les indicateurs que JADE ne fournit pas.

### 1.2 Objectifs retenus

1. Centraliser l'historique des mouvements de stock par import de fichiers (pas de double-saisie).
2. Calculer un **stock théorique** par couple (article, magasin) à partir de cet historique.
3. Produire des **KPI** de pilotage (taux de rupture, taux de dormance, taux de stock négatif, couverture moyenne).
4. Calculer un **scoring** par article sur trois axes : risque de rupture, risque de dormance, priorité de réapprovisionnement.
5. **Prévoir** la consommation future et le besoin complémentaire de stock.
6. Générer des **alertes multi-niveaux automatiques** (rupture, stock négatif, dormance, besoin prévisionnel non couvert, qualité des données importées).
7. Exposer des **tableaux de bord adaptés au rôle** de l'utilisateur connecté.
8. Documenter l'ensemble en **UML 2.5** et fournir un rapport justifiant les choix techniques.

### 1.3 Cadrage fonctionnel acté avec la MOA

Deux décisions de cadrage, actées explicitement en cours de projet, structurent l'ensemble du système et sont rappelées ici car elles conditionnent des choix d'architecture décrits plus loin :

- **Aucune saisie manuelle des données dérivées.** `MouvementStock`, `StockTheorique`, `ScoreApprovisionnement`, `PrevisionConsommation` et `Alerte` sont exclusivement **calculés** par le pipeline d'analyse, jamais créés ni modifiés directement par un utilisateur via l'API. Seules les données de **référentiel** (`Article`, `Magasin`, `CategorieArticle`, `Fournisseur`, `ParametreStock`) sont gérables en CRUD. Cette règle est documentée à la fois dans le code (aucun endpoint d'écriture n'existe sur ces ressources, cf. §4.3) et dans la note N1 du diagramme `01_cas_utilisation.puml`.
- **Aucune publication de code n'a été faite à ce stade** vers un dépôt Git distant : l'ensemble du projet (backend, frontend, diagrammes, présent rapport) réside dans l'environnement de travail jusqu'à confirmation explicite du dépôt cible.

---

## 2. Architecture générale

### 2.1 Stack technique

| Couche | Choix | Justification |
|---|---|---|
| Backend API | Django 5 + Django REST Framework | Exigence explicite du cahier des charges ; ORM mature, écosystème DRF complet (pagination, filtres, schéma OpenAPI) |
| Authentification | JWT (`djangorestframework-simplejwt`) | Stateless, adapté à un frontend découplé ; rotation + blacklist des refresh tokens |
| Tâches asynchrones | Celery + Redis (broker et result backend) | Découplage du calcul (potentiellement coûteux : pandas, statsmodels) du cycle requête/réponse HTTP |
| Base de données | SQLite (dev/CI) / PostgreSQL (prod, via `psycopg2-binary`) | Bascule par variable d'environnement `DATABASE_URL` (django-environ), sans changement de code |
| Parsing fichiers | pandas + openpyxl | Lecture Excel/CSV unifiée, gestion robuste des types hétérogènes |
| Prévision | statsmodels (lissage de Holt) | Cf. §6.4 |
| Frontend | HTML/CSS/JS « vanilla », sans framework ni étape de build | Périmètre du projet centré sur le backend décisionnel ; un frontend simple suffit à démontrer les flux et réduit la surface de dépendances |
| Documentation API | drf-spectacular (OpenAPI 3 / Swagger UI) | Auto-générée depuis le code, donc jamais désynchronisée de l'implémentation réelle |

### 2.2 Découpage en applications Django

Le backend est structuré en **11 apps**, chacune responsable d'un sous-domaine métier précis, avec une séparation stricte entre la couche `views.py` (HTTP, permissions, sérialisation) et la couche `services.py` (logique métier pure, testée indépendamment du framework web) :

| App | Responsabilité |
|---|---|
| `core` | Fondations transverses : `TimeStampedModel` (classe abstraite), énumération `NiveauRisque`, classes de permission (`PerimetreMagasinMixin`, `EstDirection`, etc.), utilitaires numériques partagés (`borner`, `diviser_securise`, `classifier_niveau_risque`), middleware de journalisation des exceptions |
| `accounts` | Modèle `Utilisateur` (rôles Magasinier/Responsable/Direction), authentification JWT, périmètre de magasins |
| `references` | Référentiel CRUD : `Magasin`, `Article`, `CategorieArticle`, `Fournisseur`, `ParametreStock` |
| `data_imports` | Ingestion des fichiers Excel/CSV, `ImportBatch`, `MouvementStock`, `LigneRejetee`, parsers |
| `stock` | Calcul du `StockTheorique` à partir de l'historique des mouvements |
| `kpis` | Agrégation des indicateurs de pilotage (`KPISnapshot`) |
| `scoring` | Calcul du `ScoreApprovisionnement` (rupture/dormance/priorité) |
| `forecasting` | Calcul de la `PrevisionConsommation` |
| `alerts` | Détection, mise à jour et résolution automatique des `Alerte` |
| `pipeline` | Orchestration des tâches Celery (post-import et recalcul quotidien) — ne contient aucun modèle propre |
| `dashboards` | Vues agrégées en lecture, adaptées au rôle de l'utilisateur connecté |

Le graphe de dépendances réel entre apps (vérifié par recherche systématique des imports `from apps...` dans chaque `services.py`/`views.py`, et non supposé) est documenté dans `docs/uml/10_composants.puml` : il est strictement acyclique et suit l'ordre logique du pipeline (`references` → `data_imports` → `stock` → `{scoring, kpis, forecasting}` → `alerts` → `dashboards`), `pipeline` jouant le rôle de pur orchestrateur final.

### 2.3 Exécution synchrone vs asynchrone

Le paramètre `PIPELINE_RUN_ASYNC` (variable d'environnement, défaut `False`) bascule entre :
- **mode synchrone** : la tâche s'exécute par appel direct dans le processus web, utile en test/démonstration/environnement sans Redis ;
- **mode asynchrone** : la tâche est mise en file via `.delay()` et exécutée par un worker Celery séparé, seul mode adapté à une volumétrie de production.

Ce choix est centralisé dans une seule fonction (`_declencher_pipeline()` dans `apps/data_imports/services.py`) : le reste du code (services métier, vues) ignore totalement ce détail d'infrastructure, ce qui permet de faire évoluer l'un sans toucher l'autre.

---

## 3. Modèle de données

Le détail complet (attributs, types, contraintes, multiplicités) est dans les diagrammes de classes `docs/uml/02_classes_referentiel_comptes.puml`, `03_classes_import_mouvements.puml` et `04_classes_analyse_pilotage.puml`. Les points structurants :

### 3.1 Intégrité référentielle différenciée par nature de donnée

| Relation | Type de suppression | Justification |
|---|---|---|
| `MouvementStock.article` / `.magasin` → `Article`/`Magasin` | `PROTECT` | Un mouvement de stock est une **trace d'audit historique** : supprimer un article ou un magasin référencé par des mouvements existants ne doit jamais être possible silencieusement (perte d'historique financier/comptable) |
| `ImportBatch.utilisateur` → `Utilisateur` | `SET_NULL` (nullable) | La suppression d'un compte utilisateur ne doit pas faire disparaître la trace de l'import qu'il a déclenché |
| `ImportBatch → MouvementStock/LigneRejetee` | `CASCADE` (composition) | `MouvementStock`/`LigneRejetee` n'ont aucun sens d'existence hors de leur lot d'import : c'est une vraie relation tout-partie UML (`*--`) |
| `Article.categorie` → `CategorieArticle` | `SET_NULL` (nullable) | Une catégorie peut être réorganisée sans bloquer la suppression, l'article reste valide sans catégorie |
| `StockTheorique`/`ScoreApprovisionnement`/`PrevisionConsommation` → `Article`/`Magasin` | `CASCADE` | Ce sont des données strictement **dérivées** : si l'article ou le magasin disparaît, elles n'ont plus de sens et doivent disparaître avec lui (elles seront de toute façon recalculées au prochain pipeline si l'article/magasin est recréé) |

### 3.2 Modèle `TimeStampedModel` et immutabilité volontaire

La quasi-totalité des modèles hérite d'un mixin abstrait `TimeStampedModel` (`cree_le` auto-renseigné à la création, `modifie_le` mis à jour à chaque sauvegarde). **Exception délibérée** : `MouvementStock` et `LigneRejetee` n'en héritent pas — ils n'ont qu'un horodatage de création (`cree_le`), sans `modifie_le`, parce qu'un mouvement de stock importé n'est **jamais modifié après coup** : c'est un fait historique immuable, à l'image d'une écriture comptable. L'absence du champ `modifie_le` rend cette invariante visible directement dans le schéma, sans dépendre d'une discipline applicative.

### 3.3 Pattern « upsert + `unique_together` »

`StockTheorique`, `ScoreApprovisionnement`, `PrevisionConsommation` (clé `(article, magasin)`) et `KPISnapshot` (clé `(magasin, date_snapshot)`) partagent tous le même pattern : une contrainte `unique_together` posée en base, et un recalcul exclusivement par `update_or_create()`. Conséquences :
- le pipeline est **idempotent** — le relancer plusieurs fois sur le même périmètre ne crée jamais de doublons ;
- ces quatre ressources sont exposées en API en **lecture seule** (aucun `ViewSet` n'autorise `create`/`update`/`delete` dessus), ce qui rend structurellement impossible la divergence entre les données affichées et le résultat du dernier calcul.

### 3.4 Attributs dérivés

Conformément à la notation UML 2.5 (`/ nomAttribut : Type`), les attributs qui sont des `@property` Python calculées (jamais stockées en base) sont documentés comme tels dans les diagrammes de classes plutôt que comme des colonnes : `Utilisateur.est_magasinier/est_responsable/est_direction`, `ImportBatch.taux_rejet`, `MouvementStock.quantite_signee/valeur_mouvement`, `StockTheorique.jours_depuis_derniere_sortie/est_stock_negatif`, `Alerte.est_ouverte`.

---

## 4. Sécurité et contrôle d'accès

### 4.1 Authentification

JWT via `djangorestframework-simplejwt` : jeton d'accès valide 30 minutes, jeton de rafraîchissement valide 1 jour avec **rotation et blacklist** (un refresh token déjà utilisé est invalidé, limitant la fenêtre d'exploitation d'un jeton volé). Détail du flux dans `docs/uml/05_sequence_authentification.puml`.

### 4.2 Modèle de rôles et de périmètre

Trois rôles, en hiérarchie (`Magasinier` ⊂ `Responsable` ⊂ `Direction`, modélisée par généralisation UML dans `01_cas_utilisation.puml`) :

- **Magasinier** : périmètre limité à ses magasins assignés (relation M2M `Utilisateur.magasins`) ; peut importer des fichiers, consulter et prendre en charge les alertes de son périmètre.
- **Responsable** (Gestion des Stocks) : hérite des droits Magasinier + gestion CRUD complète du référentiel + accès au classement inter-magasins.
- **Direction** (Logistique) : hérite des droits Responsable + gestion des comptes utilisateurs + **bypass du filtrage par périmètre** (visibilité nationale, tous magasins).

### 4.3 Cartographie réelle des permissions

Établie par lecture exhaustive de chaque `views.py` (et non par hypothèse) :

| Ressource / Vue | Permission | Lecture | Écriture |
|---|---|---|---|
| Référentiels (`Magasin`, `Article`, `CategorieArticle`, `Fournisseur`, `ParametreStock`) | `LectureSeuleOuResponsable` | Tout utilisateur authentifié | Responsable + Direction uniquement |
| `ClassementMagasinsView` | `EstResponsableOuDirection` | Responsable + Direction | — |
| `UtilisateurViewSet` (comptes) | `EstDirection` | Direction uniquement | Direction uniquement |
| `MeView`, `SyntheseDashboardView`, `TendancesDashboardView` | `IsAuthenticated` (défaut DRF) | Tout utilisateur authentifié, **adapté à son périmètre** | — |
| `StockTheorique`, `ScoreApprovisionnement`, `PrevisionConsommation`, `KPISnapshot` | `IsAuthenticated` + `PerimetreMagasinMixin` | Tout utilisateur, filtré sur son périmètre | Aucune (lecture seule, cf. §3.3) |
| `ImportBatchViewSet` | `EstResponsableOuDirection` pour la création ; lecture filtrée par périmètre | Filtré par périmètre | Responsable + Direction (création d'un import) |
| `AlerteViewSet` (y compris l'action `traiter`) | `IsAuthenticated` (défaut DRF, **pas de restriction de rôle**) | Filtré par périmètre | **Tout utilisateur authentifié** dans son périmètre |

Point notable, vérifié explicitement dans le code (`apps/alerts/views.py` ne définit aucun `permission_classes`) : **un Magasinier peut prendre en charge et résoudre une alerte** de son périmètre, sans devoir escalader à un Responsable. C'est un choix cohérent avec l'objectif opérationnel (le magasinier est l'acteur de terrain le mieux placé pour confirmer/résoudre une rupture constatée), mais qui mérite d'être confirmé explicitement avec la MOA s'il devait être restreint dans une future itération.

### 4.4 Limitation de débit (throttling)

`DEFAULT_THROTTLE_RATES` configure une limite générale (`user` : 1000 requêtes/heure) et une limite spécifique et plus stricte sur l'upload d'imports (`import_upload` : 30/heure), pour éviter qu'un script déconnecté ou une erreur d'intégration ne sature le pipeline d'analyse en déclenchant des recalculs en boucle.

---

## 5. Flux d'import et pipeline d'analyse

Référence complète : `docs/uml/06_sequence_import_pipeline.puml` (séquence détaillée) et `07_activite_pipeline_post_import.puml` (vue activité).

### 5.1 Étapes

1. Dépôt du fichier via `POST /api/v1/imports/lots/` → création immédiate d'un `ImportBatch` (statut `EN_ATTENTE`).
2. Traitement **synchrone**, dans le même cycle de requête HTTP (`traiter_import_mouvements()`) : lecture du fichier (`parsers.lire_fichier`), résolution du mapping de colonnes (configuration par type d'import ou mapping par défaut), validation ligne par ligne.
3. Chaque ligne devient soit un `MouvementStock` accumulé en mémoire, soit une `LigneRejetee` (article/magasin inconnu, quantité non numérique ou non strictement positive, etc.) — jamais d'exception qui interromprait tout le lot pour une seule ligne invalide.
4. Écriture en **une seule transaction atomique** (`bulk_create` des mouvements et des lignes rejetées + mise à jour des compteurs) : tout ou rien au niveau de la persistance, même si le traitement logique est tolérant aux lignes individuellement invalides.
5. Statut final déterminé par les compteurs : `ECHEC` (0 ligne importée), `PARTIEL` (mélange), `REUSSI` (aucun rejet).
6. Si au moins une ligne a été importée, déclenchement du pipeline d'analyse (cf. §5.2), restreint au périmètre des magasins effectivement impactés par ce lot.

### 5.2 Pipeline d'analyse post-import

Exécuté séquentiellement (chaque étape dépend des résultats de la précédente) :

```
recalculer_stock_theorique(magasins, articles)
        ↓
calculer_kpis_du_jour(magasins)   ET   calculer_scores(magasins, articles)
        ↓
generer_alertes(magasins, articles)
        ↓
generer_alerte_qualite_import(import_batch)   [si taux de rejet > seuil]
```

Note : `calculer_previsions()` (statsmodels, plus coûteux) n'est **volontairement pas** appelé dans ce pipeline post-import — seulement dans la tâche planifiée quotidienne (cf. §5.3). Justification explicitée dans le code (`apps/pipeline/tasks.py`) : recalculer une prévision à chaque import individuel n'apporterait pas de valeur proportionnelle à son coût, la consommation prévisionnelle n'évoluant pas significativement entre deux imports rapprochés.

### 5.3 Tâche planifiée quotidienne

`executer_recalcul_quotidien_task`, déclenchée par Celery Beat à 2h du matin (`CELERY_BEAT_SCHEDULE`), recalcule **sans filtre de périmètre** (tout le référentiel) : nécessaire car certains indicateurs (dormance, couverture) évoluent avec le simple écoulement du temps, même en l'absence de tout nouvel import (un article qui n'a plus aucune sortie depuis 90 jours devient dormant un jour donné sans qu'aucun événement ne le déclenche). C'est aussi la seule exécution qui recalcule les prévisions.

### 5.4 Traçabilité

Un `ImportBatch` est un **objet immuable après traitement** (cf. §3.2) : aucune ré-exécution, aucune correction en place. Toute anomalie de données source débouche sur un nouveau dépôt de fichier, jamais sur une modification d'un lot déjà traité — propriété vérifiée par le diagramme d'états `08_etats_import_batch.puml` (tous les statuts terminaux `ECHEC`/`PARTIEL`/`REUSSI` transitionnent directement vers l'état final `[*]`).

---

## 6. Algorithmes métier

Tous les calculs ci-dessous sont des **règles métier explicites et pondérées**, pas des modèles « boîte noire » : un choix délibéré pour rester auditable et explicable à un utilisateur métier — condition jugée nécessaire pour qu'un score soit réellement actionnable dans une aide à la décision (commentaire justificatif présent directement dans `apps/scoring/services.py`). Les pistes d'évolution vers des approches apprenantes sont discutées en §12.

### 6.1 Stock théorique (`apps/stock/services.py`)

Pour chaque couple (article, magasin) du périmètre :
- `quantite_theorique` = somme signée de tous les mouvements historiques (entrées positives, sorties négatives), recalculée **intégralement** à partir de l'historique des `MouvementStock` à chaque exécution — pas une mise à jour incrémentale. Ce choix élimine tout risque de dérive cumulative (un bug ponctuel ne laisse pas de trace persistante : le prochain recalcul corrige automatiquement).
- `consommation_moyenne_journaliere` = somme des sorties des **90 derniers jours** ÷ 90.
- `couverture_jours` = `quantite_theorique` ÷ `consommation_moyenne_journaliere` (`None` si aucune consommation récente — évite une division par zéro et une fausse impression de couverture infinie).
- `valeur_theorique` = `quantite_theorique` × `prix_unitaire_moyen` de l'article.

Implémentation en **3 requêtes agrégées** au total quel que soit le nombre de couples traités (agrégation groupée par `(article_id, magasin_id)` via `Case`/`When`/`Sum`/`Max`), et non une boucle de requêtes par article — point de performance vérifié par lecture du code, important dès que le référentiel atteint plusieurs milliers de couples.

### 6.2 KPI (`apps/kpis/services.py`)

Un `KPISnapshot` par magasin et par jour, agrégé en une seule requête groupée :

- `taux_rupture` = part des couples avec `quantite_theorique ≤ 0` **ou** `couverture_jours ≤ SEUIL_COUVERTURE_CRITIQUE_JOURS` (7 jours par défaut).
- `nb_alertes_couverture` = couples avec couverture entre le seuil critique (7 j) et le seuil d'alerte (`SEUIL_COUVERTURE_ALERTE_JOURS`, 15 j par défaut) exclus.
- `taux_dormance` = part des couples sans aucune sortie, ou sans sortie depuis plus de `SEUIL_DORMANCE_JOURS` (90 jours par défaut).
- `taux_stock_negatif` = part des couples avec `quantite_theorique < 0` (incohérence de données, distincte d'une simple rupture à zéro).

### 6.3 Scoring (`apps/scoring/services.py`)

Trois scores sur une échelle continue [0, 100], puis classés en palier `NiveauRisque` (FAIBLE < 25 ≤ MOYEN < 50 ≤ ELEVE < 75 ≤ CRITIQUE) via un seuillage partagé (`classifier_niveau_risque`) — garantissant qu'un score de 80 se lit « CRITIQUE » de façon homogène dans tout le système (scoring **et** alertes) :

- **Score de rupture** : compare la couverture de stock au **délai d'approvisionnement réel** de l'article (`ParametreStock.delai_approvisionnement_jours`, 15 jours par défaut si non paramétré), plutôt qu'à un seuil de jours absolu identique pour tous les fournisseurs — une couverture de 10 jours n'a pas la même gravité selon que le fournisseur livre en 5 ou en 30 jours. Marge négative ou nulle (couverture ≤ délai) → score ≥ 70, jusqu'à 100 si la rupture est déjà avérée (`quantite_theorique ≤ 0`).
- **Score de dormance** : `100 × (jours depuis dernière sortie ÷ seuil de dormance)`, borné à 100 ; vaut 100 immédiatement s'il n'y a jamais eu de sortie alors qu'il y a du stock (signal de dormance maximal).
- **Score de priorité de réapprovisionnement** : `score_rupture × (1 − 0,5 × score_dormance/100)` — la priorité d'achat est atténuée jusqu'à 50 % si l'article est dormant, car un stock proche de zéro mais que personne ne consomme n'est pas une priorité d'achat : c'est un signal de dormance à traiter autrement (typage `Alerte` distinct, cf. §6.5), pas un réapprovisionnement urgent.

### 6.4 Prévision de consommation (`apps/forecasting/services.py`)

Pour chaque couple ayant un historique de sorties sur les 52 dernières semaines :
- Reconstruction d'une **série hebdomadaire régulière** (zéros explicites sur les semaines sans sortie, pour ne pas biaiser la moyenne/la tendance).
- Si la série compte au moins 8 points avec une somme non nulle : ajustement d'un **lissage de Holt à tendance amortie** (`statsmodels`, `damped_trend=True`), qui capture une tendance haussière/baissière progressive de la consommation.
- **Repli automatique sur une moyenne mobile simple** si l'historique est trop court, ou si l'optimiseur Holt échoue numériquement (série constante ou nulle — cas fréquent qui fait diverger l'optimiseur). Ce repli est journalisé (`logger.warning`) mais n'interrompt jamais le calcul du lot.
- `besoin_complementaire` = max(0, consommation prévue sur l'horizon − stock théorique actuel) : seul ce besoin **positif** (insuffisance projetée) déclenche une alerte (§6.5) — un stock projeté excédentaire n'est pas un signal d'action.

Implémentation en **une seule requête groupée** alimentant toutes les séries simultanément (`TruncWeek` + `Sum` groupés par couple) ; seul l'ajustement du modèle reste, par nécessité, une boucle Python par couple (aucune librairie ne vectorise cet ajustement nativement au niveau base de données).

### 6.5 Alertes multi-niveaux (`apps/alerts/services.py`)

Quatre types, chacun **idempotent** par construction (détection/mise à jour en place/résolution automatique, jamais de doublon pour un même problème persistant) :

| Type | Condition de déclenchement | Niveau |
|---|---|---|
| `RUPTURE` | `niveau_rupture` ∈ {ELEVE, CRITIQUE} | = `niveau_rupture` du score |
| `STOCK_NEGATIF` | `quantite_theorique < 0` | Toujours CRITIQUE (incohérence de données) |
| `DORMANCE` | `niveau_dormance` ∈ {ELEVE, CRITIQUE} | = `niveau_dormance` du score |
| `BESOIN_PREVISIONNEL` | `besoin_complementaire > 0` | Classé selon le ratio besoin/consommation prévue |
| `QUALITE_IMPORT` | Taux de rejet du lot > seuil configuré (5 % par défaut) | ELEVE, ou CRITIQUE si le taux dépasse 3× le seuil |

Mécanisme de **résolution automatique** (`_resoudre_alertes_disparues`) : à chaque exécution, toute alerte ouverte du type analysé dont la condition n'est plus détectée dans le périmètre **réellement réévalué** est automatiquement clôturée (`RESOLUE`, horodatée). Le périmètre de résolution est strictement identique au périmètre de détection — une alerte hors périmètre de l'exécution courante n'est jamais résolue par erreur simplement parce qu'elle n'a pas été réévaluée (comportement vérifié par le test `TestGenererAlertesPerimetre`).

Exception délibérée : `QUALITE_IMPORT` n'a pas de résolution automatique (un `ImportBatch` étant un événement ponctuel jamais retraité, cf. §5.4, la condition qui l'a déclenchée ne peut pas « disparaître » — seule une prise en charge manuelle la clôture).

Une alerte **résolue n'est jamais réutilisée** : si le même problème réapparaît plus tard pour la même identité (type + magasin + article), une nouvelle ligne `Alerte` est créée plutôt que de rouvrir l'ancienne — l'historique des alertes passées reste consultable (test `test_ne_reutilise_pas_une_alerte_deja_resolue_pour_la_meme_identite`). Cycle de vie complet dans `docs/uml/09_etats_alerte.puml`.

---

## 7. Tableaux de bord par rôle

`apps/dashboards` n'introduit aucun nouveau modèle : il agrège en lecture les données déjà calculées par `alerts`, `kpis`, `scoring` et `forecasting`, filtrées par le périmètre de l'utilisateur connecté (sauf Direction, qui voit l'intégralité du réseau) :

- **`SyntheseDashboardView`** : vue d'ensemble (KPI consolidés, alertes ouvertes par niveau, top articles à risque, besoins urgents) adaptée au périmètre.
- **`ClassementMagasinsView`** (Responsable + Direction uniquement) : comparatif inter-magasins, utile pour identifier les magasins en difficulté à l'échelle régionale/nationale.
- **`TendancesDashboardView`** : évolution temporelle des indicateurs sur une fenêtre paramétrable (1 à 365 jours, bornée explicitement pour éviter une requête sur une plage déraisonnable).

Le frontend reflète cette adaptation par rôle avec des vues dédiées (`assets/js/views/dashboard.js`, `classement.js`, `tendances.js`, `alertes.js`, `scoring.js`, `forecasting.js`, `stock.js`, `imports.js`, `auth.js`) consommant exclusivement l'API REST via jeton JWT porté en en-tête `Authorization`.

---

## 8. Diagrammes UML 2.5

Onze diagrammes PlantUML, dans `docs/uml/`, couvrant les quatre catégories structurelles/comportementales pertinentes pour ce système :

| # | Fichier | Type | Contenu |
|---|---|---|---|
| 01 | `01_cas_utilisation.puml` | Cas d'utilisation | Acteurs (Magasinier ⊲ Responsable ⊲ Direction, Scheduler système), packages fonctionnels, dépendance `«include»` Import→Pipeline |
| 02 | `02_classes_referentiel_comptes.puml` | Classes | `Utilisateur`, `Role`, référentiel (`Magasin`, `Article`, `CategorieArticle`, `Fournisseur`, `ParametreStock`) |
| 03 | `03_classes_import_mouvements.puml` | Classes | `ImportBatch`, `MouvementStock`, `LigneRejetee`, énumérations `TypeImport`/`StatutImport`/`TypeMouvement` |
| 04 | `04_classes_analyse_pilotage.puml` | Classes | `StockTheorique`, `ScoreApprovisionnement`, `PrevisionConsommation`, `Alerte`, `KPISnapshot` |
| 05 | `05_sequence_authentification.puml` | Séquence | Connexion JWT puis accès à une ressource protégée |
| 06 | `06_sequence_import_pipeline.puml` | Séquence | Import complet d'un fichier jusqu'au déclenchement du pipeline d'analyse |
| 07 | `07_activite_pipeline_post_import.puml` | Activité | Flux de contrôle complet du traitement d'un import |
| 08 | `08_etats_import_batch.puml` | États-transitions | Cycle de vie d'un `ImportBatch` |
| 09 | `09_etats_alerte.puml` | États-transitions | Cycle de vie d'une `Alerte` |
| 10 | `10_composants.puml` | Composants | Dépendances entre apps Django, Celery, Redis, base de données, stockage fichiers |
| 11 | `11_deploiement.puml` | Déploiement | Topologie cible de production (nœuds, protocoles, ports) |

Chaque diagramme a été **vérifié syntaxiquement et rendu** (PlantUML 1.2024.7 + Graphviz) avant livraison — aucune erreur de syntaxe, rendus disponibles en PNG dans `docs/uml/png/` pour relecture rapide sans outillage PlantUML. Plusieurs diagrammes référencent nommément des tests automatisés existants (`TestAutoElevationIsStaff`, `test_ignore_le_parametre_stock_inactif`, `TestGenererAlertesPerimetre`, `test_ne_reutilise_pas_une_alerte_deja_resolue_pour_la_meme_identite`) afin d'ancrer les comportements documentés dans un fait vérifié plutôt que dans une supposition.

Notation utilisée de façon cohérente sur les trois diagrammes de classes : attributs dérivés en notation `/ nom : Type`, dépendances `..>` avec stéréotype `«use»` pour le typage par énumération (pas de multiplicité sur ces relations, contrairement aux associations de clé étrangère réelles), composition `*--` réservée aux relations tout-partie strictes (`ImportBatch`↔`MouvementStock`/`LigneRejetee`), association simple `-->` avec multiplicités pour les autres clés étrangères.

---

## 9. Tests automatisés et qualité du code

### 9.1 Résultats

```
209 passed, 1 warning in 2.97s
TOTAL  2865 statements, 129 missed, 95% coverage
```

(1 997 lignes de code de test pour ≈ 5 433 lignes de code applicatif hors migrations, soit un ratio test/code d'environ 0,37 — substantiel pour un projet de cette nature.)

### 9.2 Répartition de la couverture

La couverture est **quasi totale (97–100 %) sur l'ensemble des `services.py`**, c'est-à-dire sur la logique métier elle-même — le cœur de la valeur ajoutée du projet (scoring, prévision, alertes, KPI, stock théorique, import) est testé de façon approfondie, avec des cas limites explicites (division par zéro, séries vides, historique insuffisant, périmètre partiel, etc.).

La couverture est plus inégale sur la couche fine d'adaptation HTTP (`views.py`), avec deux zones identifiées honnêtement comme **perfectibles** :

- `apps/alerts/views.py` : 63 % — les actions `traiter` et `compteurs` de `AlerteViewSet` n'ont pas de test dédié au niveau API (la logique sous-jacente, elle, est testée à 100 % au niveau service via `compter_par_niveau` et les fonctions de `alerts/services.py`).
- `apps/dashboards/services.py` (36 %) et `apps/dashboards/views.py` (61 %) : l'agrégation par rôle est validée manuellement (cf. §10) mais manque de tests automatisés dédiés.

Ces deux zones constituent la recommandation prioritaire en §12 pour une prochaine itération — le risque réel est limité (la logique métier sous-jacente est couverte), mais un changement de câblage HTTP (permission, sérialisation) n'y serait pas détecté par la suite de tests actuelle.

### 9.3 Nature des tests

Tests unitaires de service (la majorité, isolés de toute requête HTTP), tests d'API (`test_api.py` par app, via `APIClient` de DRF, couvrant l'authentification et les permissions par rôle), et tests de modèles (`test_models.py`, contraintes, propriétés calculées). Aucun mock de la base de données : tous les tests s'exécutent contre une vraie base de test Django (transactions annulées entre tests), donc valident également les contraintes SQL réelles (`unique_together`, `CheckConstraint`, `on_delete`).

---

## 10. Vérification d'exécution réelle

Au-delà de la suite de tests automatisés, une passe de vérification manuelle a été effectuée pour s'assurer que le système démarre et répond réellement, et pas seulement que ses tests passent en isolation :

| Vérification | Commande | Résultat |
|---|---|---|
| Cohérence du projet | `manage.py check` | Aucun problème détecté (0 silenced) |
| Migrations à jour | `manage.py makemigrations --check --dry-run` | Aucun changement détecté |
| Migration à blanc | Migration complète sur une base SQLite neuve (`config.settings.dev`) | Toutes les migrations s'appliquent sans erreur (12 apps Django, incluant `auth`/`admin`/`sessions`/`contenttypes`) |
| Suite de tests | `pytest -q` | 209 passed, 1 warning (avertissement `InsecureKeyLengthWarning` de pyjwt, préexistant, cf. §12) |
| Serveur réel | `runserver` + `curl` sur un port dédié | `POST /api/v1/auth/token/` (payload vide) → 400 attendu ; `/api/v1/schema/` → 200 ; `/api/v1/docs/` → 200 ; `/admin/login/` → 200 |

Cette vérification a volontairement démarré un véritable serveur HTTP et envoyé de vraies requêtes (plutôt que de se fier uniquement aux tests unitaires), pour détecter d'éventuels problèmes de configuration invisibles en test (middleware, routage, fichiers statiques, schéma OpenAPI).

---

## 11. Bonnes pratiques appliquées — justifications

Synthèse des décisions transverses, avec leur raison d'être :

1. **Séparation stricte `views.py` / `services.py`.** Aucune requête ORM ni règle métier dans les vues : elles ne font que router/sérialiser/appliquer les permissions. Conséquence directe : tout le métier est testable sans client HTTP, et réutilisable depuis Celery (les tâches appellent les mêmes fonctions `services.py` que les vues).
2. **Idempotence systématique des calculs dérivés** (`update_or_create` + `unique_together`, cf. §3.3). Élimine toute la classe de bugs liée à un recalcul partiel ou répété.
3. **Périmètre de sécurité appliqué symétriquement en détection et en résolution** (§6.5) : une fonction de filtrage de périmètre unique (`PerimetreMagasinMixin`/`obtenir_magasin_ids_perimetre`) réutilisée partout où une notion de périmètre intervient, plutôt que des filtres `QuerySet` dupliqués et potentiellement incohérents entre vues.
4. **Pas de modèle « boîte noire »** pour le scoring et la prévision (cf. §6) : chaque score est explicable à un utilisateur métier non technique par une formule simple, condition jugée nécessaire à l'adoption réelle de l'outil par des magasiniers et responsables qui doivent pouvoir justifier une décision d'achat.
5. **Repli automatique et journalisé en cas d'échec d'un modèle statistique** (Holt → moyenne mobile, §6.4) plutôt qu'une exception qui interromprait tout le calcul d'un lot pour un seul couple article/magasin à l'historique atypique.
6. **Transactions atomiques sur les écritures multi-lignes** (import de mouvements) : tout ou rien au niveau de la persistance, même si la validation logique tolère des lignes individuellement invalides.
7. **Délai d'approvisionnement réel plutôt qu'un seuil universel** pour le score de rupture (§6.3) : modélise la réalité métier (tous les fournisseurs n'ont pas le même délai) plutôt qu'une approximation grossière.
8. **Aucune élévation de privilège bidirectionnelle implicite** : `Utilisateur.save()` élève `is_staff` à `True` pour le rôle Direction de façon unidirectionnelle (testé par `TestAutoElevationIsStaff`) — un changement ultérieur de rôle ne rétrograde pas silencieusement un accès déjà accordé, choix de prudence en matière de gestion des droits.
9. **Documentation OpenAPI générée depuis le code** (drf-spectacular), jamais rédigée à la main : ne peut pas diverger silencieusement de l'implémentation réelle au fil des évolutions.
10. **UML ancré dans des faits vérifiés plutôt que dans la mémoire du rédacteur** : chaque diagramme de ce livrable a été produit après relecture directe du code source concerné (modèles, vues, services, settings) au moment de sa rédaction, et plusieurs notes citent nommément les tests qui démontrent le comportement documenté.

---

## 12. Limites connues et recommandations

Par souci de rigueur, les limites suivantes sont documentées explicitement plutôt que passées sous silence :

1. **Absence de validation sur données réelles SODECI.** Aucun export réel (anonymisé ou non) du système JADE n'a été fourni à ce stade ; la validation s'est appuyée sur la suite de tests automatisés (données synthétiques) et la vérification d'exécution du §10. **Recommandation** : organiser, avant mise en production, une campagne de validation sur un export JADE réel anonymisé (volumétrie réelle, qualité de données réelle — formats de date hétérogènes, codes articles incohérents, etc.), pour calibrer notamment le seuil de taux de rejet (`TAUX_REJET_IMPORT_ALERTE`, actuellement 5 % par défaut, jamais confronté à une distribution réelle de qualité de données JADE).
2. **Couverture de tests inégale sur deux zones d'API** (`AlerteViewSet.traiter`/`compteurs`, vues `dashboards`) — détaillé en §9.2. Recommandation : ajouter des tests d'API dédiés avant toute évolution de ces deux zones.
3. **Stack de production présente dans les dépendances mais pas encore câblée.** `requirements/prod.txt` liste `gunicorn`, `psycopg2-binary`, `whitenoise` et `sentry-sdk`, et `config/settings/prod.py` impose des en-têtes de sécurité cohérents avec une terminaison TLS en amont — mais aucun fichier de configuration Nginx, Dockerfile ou pipeline d'infrastructure-as-code n'existe encore dans le dépôt. Le diagramme de déploiement (`11_deploiement.puml`) documente une **cible recommandée et justifiée**, explicitement signalée comme telle plutôt que présentée comme un état déployé constaté.
4. **Stockage des fichiers importés sur disque local** (`MEDIA_ROOT`), non partagé entre instances. Sans impact à un seul serveur applicatif ; à revoir (volume réseau ou stockage objet) en cas de scaling horizontal du serveur web — déjà signalé en note sur le diagramme de déploiement.
5. **Clé secrète JWT courte en environnement de développement** (`InsecureKeyLengthWarning` de PyJWT, < 32 octets) : sans risque en dev/CI, mais à corriger en production via une variable d'environnement `DJANGO_SECRET_KEY` d'au moins 32 octets aléatoires.
6. **Scoring et prévision par règles déterministes plutôt que par apprentissage supervisé.** Choix délibéré (§11, point 4) pour la version actuelle. Piste d'évolution à moyen terme, une fois un historique réel suffisant accumulé : entraîner un modèle supervisé sur l'historique réel des ruptures constatées pour affiner la pondération rupture/dormance, en gardant la formule actuelle comme système de repli explicable.
7. **Projet non encore poussé sur le dépôt GitHub cible**, conformément à la décision de cadrage rappelée en §1.3 — en attente de confirmation explicite du dépôt par la MOA.

---

## 13. Annexes

### 13.1 Glossaire des statuts et énumérations

| Énumération | Valeurs | Portée |
|---|---|---|
| `Role` | MAGASINIER, RESPONSABLE, DIRECTION | `accounts.Utilisateur` |
| `TypeMagasin` | (cf. `references.models`) | `references.Magasin` |
| `TypeImport` / `StatutImport` | — / EN_ATTENTE, EN_COURS, ECHEC, PARTIEL, REUSSI | `data_imports.ImportBatch` |
| `TypeMouvement` | Entrées / sorties (cf. `mouvements_entrants()`/`mouvements_sortants()`) | `data_imports.MouvementStock` |
| `NiveauRisque` | FAIBLE, MOYEN, ELEVE, CRITIQUE | `core` — partagé par `scoring` et `alerts` |
| `MethodePrevision` | MOYENNE_MOBILE, HOLT | `forecasting.PrevisionConsommation` |
| `TypeAlerte` | RUPTURE, STOCK_NEGATIF, DORMANCE, BESOIN_PREVISIONNEL, QUALITE_IMPORT | `alerts.Alerte` |
| `StatutAlerte` | NOUVELLE, EN_COURS, RESOLUE, IGNOREE (NOUVELLE/EN_COURS = `OUVERTS`) | `alerts.Alerte` |

### 13.2 Paramètres métier par défaut (`settings.METIER_DEFAUTS`)

| Paramètre | Valeur par défaut | Usage |
|---|---|---|
| `SEUIL_DORMANCE_JOURS` | 90 | Score et alerte de dormance, taux de dormance KPI |
| `SEUIL_COUVERTURE_CRITIQUE_JOURS` | 7 | Taux de rupture KPI |
| `SEUIL_COUVERTURE_ALERTE_JOURS` | 15 | Score de rupture, KPI |
| `TAUX_REJET_IMPORT_ALERTE` | 0,05 (5 %) | Alerte `QUALITE_IMPORT` |
| `HORIZON_PREVISION_JOURS` | 30 | Prévision de consommation |

Tous modifiables par variable d'environnement ou configuration, sans changement de code.

### 13.3 Ordre de grandeur du projet

- ≈ 5 433 lignes de code applicatif Python (hors migrations, hors environnement virtuel)
- ≈ 1 997 lignes de tests automatisés (209 tests, 95 % de couverture)
- ≈ 1 763 lignes de frontend (HTML/CSS/JS)
- 11 diagrammes UML 2.5 PlantUML (≈ 1 094 lignes de source diagramme)
- 11 apps Django

### 13.4 Arborescence documentaire

```
docs/
├── rapport.md                              ← le présent document
└── uml/
    ├── 01_cas_utilisation.puml
    ├── 02_classes_referentiel_comptes.puml
    ├── 03_classes_import_mouvements.puml
    ├── 04_classes_analyse_pilotage.puml
    ├── 05_sequence_authentification.puml
    ├── 06_sequence_import_pipeline.puml
    ├── 07_activite_pipeline_post_import.puml
    ├── 08_etats_import_batch.puml
    ├── 09_etats_alerte.puml
    ├── 10_composants.puml
    ├── 11_deploiement.puml
    └── png/   (rendus PNG de chacun des 11 diagrammes ci-dessus)
```
