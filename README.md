# Welcome Box — le panier d'accueil des hôtes Airbnb

Les hôtes Airbnb préparent souvent un panier d'accueil « au hasard », toujours le même, quelle que soit l'heure
d'arrivée, l'origine des voyageurs ou leurs allergies. **Welcome Box** compose à la place un panier petit-déjeuner
de 6 à 8 produits :

- **familiers** : vendus à la fois en France et dans le pays des voyageurs ;
- **de bonne qualité** : Nutri-Score, produits peu transformés ;
- **sûrs** : allergies et régimes respectés, pour tout le groupe ou une seule personne ;
- avec une **liste de courses** à imprimer, une **carte de bienvenue** dans la langue des voyageurs,
  et un **assistant IA** qui remplit la réservation à partir d'une phrase et ajuste le panier.

Les données viennent d'[Open Food Facts](https://world.openfoodfacts.org/).

*Contains data from Open Food Facts, available under the Open Database License (ODbL).*

---

## Organisation du dépôt

```
open_fact_food_project/
├── docs/                       le projet et la maquette
│   ├── contexte-application.md   problème, idée, personas
│   └── maquette/                 maquette HTML d'origine + capture
├── data/
│   ├── extracts/               12 extraits Open Food Facts (catégories du petit-déjeuner)
│   └── clean/                  données nettoyées (produits vendus en France / ailleurs) + journal
├── notebooks/
│   ├── 01_eda_overview.ipynb   exploration des données
│   └── 02_nettoyage.ipynb      les 19 règles de nettoyage
├── app/                        l'application Streamlit des hôtes (voir app/README.md)
│   ├── streamlit_app.py
│   ├── welcome_box/            logique : panier, score, allergies, carte, assistant IA…
│   ├── ui/, views/             interface
│   ├── scripts/evaluate.py     la preuve : 20 réservations fictives auditées
│   └── tests/                  51 tests
└── chatbot/                    prototype d'assistant IA d'origine (intégré depuis dans app/)
```

## Le chemin des données

| Étape | Où | Résultat |
|---|---|---|
| 1. Extraction | `data/extracts/` | 12 catégories, 429 493 lignes, 56 colonnes |
| 2. Exploration | `notebooks/01_eda_overview.ipynb` | forme, qualité et couverture des données |
| 3. Nettoyage | `notebooks/02_nettoyage.ipynb` | 19 règles : doublons, Nutri-Score, valeurs impossibles, allergènes, alcool, régimes, formats… |
| 4. Données propres | `data/clean/` | 284 839 produits (30 colonnes) : 103 914 vendus en France, 180 925 ailleurs |
| 5. Application | `app/` | n'utilise que 22 des 30 colonnes |

## Comment fonctionne l'application

### Étape 1 — L'hôte décrit sa réservation

L'hôte remplit un formulaire ou colle une phrase libre (ex. : *« Famille Rossi, 2 adultes et 2 enfants
d'Italie, arrivée vendredi 15 h, le petit est allergique aux noix »*) : l'assistant IA remplit le formulaire
automatiquement. Les informations collectées :

| Champ | Exemples |
|---|---|
| Pays d'origine | Allemagne, Italie, Royaume-Uni… (9 pays) |
| Composition | adultes, enfants (avec âges), sportifs |
| Heure d'arrivée | détermine le moment : matin / journée / soir |
| Allergies | Lait, Gluten, Œuf, Fruits à coque, Arachide, Soja, Sésame |
| Régime | Aucun / Végétarien / Végane — pour tout le groupe ou une personne |

### Étape 2 — L'application compose le panier

Le panier est structuré en **emplacements prioritaires** (6 à 8 produits) :

| Priorité | Emplacement | Contenu | Condition |
|---|---|---|---|
| 1 | Pain | Pain de mie, baguette, pain complet… | Toujours |
| 2 | Céréales | Muesli, flocons d'avoine… | Toujours |
| 3 | Confiture ou miel | Confiture, miel, marmelade | Toujours |
| 4 | Jus de fruits | Jus d'orange, de pomme, multifruits | Toujours |
| 5 | Yaourt | Yaourt, skyr, fromage blanc | Toujours |
| 6 | Lait | Lait demi-écrémé, entier, sans lactose | Toujours |
| 7 | Compote | Compote de pommes | Si enfants |
| 8 | Protéines | Skyr, yaourt grec (≥ 7 g protéines, ≤ 10 g sucres) | Si sportifs |
| 9 | Spécialité française | Madeleine, calisson, galette bretonne… | Si place |
| 10 | Douceur | Brioche, biscuit | Si place |

Chaque emplacement est rempli par le **meilleur produit disponible**, selon cette formule de score :

```
score = 0,45 × familiarité + 0,40 × nutrition + 0,15 × popularité
```

- **Familiarité** (45 %) : le produit est vendu dans le pays des voyageurs (1) ou non (0)
- **Nutrition** (40 %) : basée sur le Nutri-Score — A = 1,0, B = 0,8, C = 0,5, D = 0,2, E = 0,0
- **Popularité** (15 %) : nombre de scans dans Open Food Facts (normalisé)

### Étape 3 — Contraintes de sécurité (non négociables)

Avant le score, chaque produit passe un filtre strict :

- Nutri-Score A à E obligatoire (sauf produits artisanaux)
- Pas d'alcool
- Allergène **absent** de la fiche produit **et** de sa catégorie (double vérification)
- Régime confirmé (végétarien ou végane selon le statut de la fiche)
- Nom du produit lisible (alphabet latin)
- Pas deux fois le même format de produit dans le panier

### Étape 4 — L'hôte ajuste avec l'assistant

Le **bouton rond en bas à droite** ouvre l'assistant. Il comprend des phrases libres :

- *« Ils arrivent finalement à minuit »* → recalcule le moment d'arrivée
- *« Remplace le jus par un autre »* → propose le produit suivant dans la liste
- *« Un adulte est végétarien »* → refiltre le panier
- *« Pourquoi ce muesli ? »* → explique le choix sans inventer de chiffres

Le modèle **propose** des changements en JSON ; l'application **valide** chaque valeur (pays autorisés,
allergies connues, nombres bornés) avant de recomposer le panier.

### Étape 5 — L'hôte imprime

- **Liste de courses** (PDF) rangée par rayon, avec cases à cocher
- **Carte de bienvenue** (PDF A5) dans la langue des voyageurs (FR, EN, DE, ES, IT, NL), à poser sur la table

---

## Lancer l'application

**Linux / macOS :**

```bash
python -m venv app/.venv
app/.venv/bin/pip install -r app/requirements.txt
app/.venv/bin/streamlit run app/streamlit_app.py
```

**Windows (PowerShell) :**

```powershell
python -m venv app\.venv
app\.venv\Scripts\python -m pip install -r app\requirements.txt
app\.venv\Scripts\streamlit run app\streamlit_app.py
```

Puis ouvrir **http://localhost:8501**.

**Assistant IA (facultatif)** : copier `app/.env.example` en `app/.env` et y mettre une clé `GROQ_API_KEY`
(ou `MISTRAL_API_KEY`, `OPENAI_API_KEY`). Sans clé, l'assistant fonctionne en mode simple, par mots-clés.
Le fichier `.env` est ignoré par git : ne jamais commiter de clé.

## Vérifier

```powershell
app\.venv\Scripts\python -m pytest app\tests -q          # 51 tests
app\.venv\Scripts\python app\scripts\evaluate.py         # 20 réservations fictives : 20 paniers conformes
```

## Pour aller plus loin

- [docs/contexte-application.md](docs/contexte-application.md) : le problème, l'idée et les personas
- [app/README.md](app/README.md) : comment le panier est composé, les 22 colonnes utilisées, l'assistant IA, les limites
- [notebooks/02_nettoyage.ipynb](notebooks/02_nettoyage.ipynb) : chaque règle de nettoyage, avec ses chiffres
