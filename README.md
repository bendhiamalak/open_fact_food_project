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

## Lancer l'application

Depuis la racine du dépôt (Windows, PowerShell) :

```powershell
python -m venv app\.venv
app\.venv\Scripts\python -m pip install -r app\requirements.txt
app\.venv\Scripts\streamlit run app\streamlit_app.py
```

Puis ouvrir http://localhost:8501.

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
