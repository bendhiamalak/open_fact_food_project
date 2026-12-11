# Welcome Box — l'appli de l'hôte

Appli Streamlit destinée aux **propriétaires Airbnb**. L'hôte décrit ses voyageurs (pays d'origine,
adultes et enfants, allergies, régime, heure d'arrivée) ; l'appli prépare le **panier petit-déjeuner** :

- 6 à 8 produits **qu'ils connaissent** (vendus en France et dans leur pays), de **bonne qualité nutritionnelle**,
  **sûrs** pour les allergies, avec la **photo** de chaque produit ;
- une **liste de courses** à imprimer, rangée par rayon, avec des cases à cocher ;
- une **carte de bienvenue** dans la langue des voyageurs, à imprimer ;
- un **assistant**, ouvert par le bouton rond en bas à droite, pour ajuster le panier (« ils arrivent finalement
  à minuit », « remplace le jus », « un adulte est végétarien »…).

L'appli s'appuie sur les données Open Food Facts nettoyées par `notebooks/02_nettoyage.ipynb`
(`data/clean/products_france.csv.gz`). Elle n'affiche ni les données ni les règles de nettoyage : c'est un outil
pour l'hôte, pas pour l'analyste.

## Lancer l'appli

Depuis la racine du dépôt (Windows, PowerShell) :

```powershell
python -m venv app\.venv
app\.venv\Scripts\python -m pip install -r app\requirements.txt
app\.venv\Scripts\streamlit run app\streamlit_app.py
```

Puis ouvrir http://localhost:8501.

## L'assistant IA (repris de la branche `chatbot`)

L'assistant s'ouvre avec le **bouton rond en bas à droite**. Il comprend des phrases libres grâce à un modèle de langage
(Groq, sinon Mistral, sinon OpenAI) et peut :

- **remplir la réservation** à partir d'une description (« Famille Rossi, 2 adultes et 2 enfants de 4 et 7 ans,
  d'Italie, vendredi vers 15 h, le petit est allergique aux noix ») : dans la discussion, ou avec la case
  **« En une phrase »** de la fenêtre « Modifier la réservation » ;
- changer l'heure, une allergie ou un régime (avec « qui »), remplacer ou retirer un produit, répondre à une question.

Le modèle **propose**, l'appli **valide** (pays, allergies et régimes permis, nombres bornés) avant de recomposer le
panier ; le résumé « Ce qui change » sous sa réponse est calculé par l'appli, pas par le modèle.

**Clé API** : créer `app/.env` (ignoré par git) avec une ligne `GROQ_API_KEY=...` (ou `MISTRAL_API_KEY`, `OPENAI_API_KEY`).
Sans clé ou sans réseau, l'assistant passe automatiquement en **mode simple** (mots-clés), et le badge du panneau
l'indique. Les tests n'appellent jamais le modèle : ils utilisent un faux client.

## Déployer sur Streamlit Community Cloud

1. Sur https://share.streamlit.io, se connecter avec GitHub, puis **Create app → Deploy a public app from GitHub**.
2. Dépôt `bendhiamalak/open_fact_food_project`, branche `main`, fichier principal **`app/streamlit_app.py`**.
3. **Advanced settings** : Python **3.12** ; dans **Secrets**, coller (format TOML, avec les guillemets) :
   `GROQ_API_KEY = "votre-clé"`
4. **Deploy**. Les dépendances viennent de `app/requirements.txt`, les polices des PDF de `app/packages.txt`.

Chaque `git push` sur `main` redéploie l'appli. Sans secret, l'assistant fonctionne en mode simple.

## Pour l'équipe

```powershell
app\.venv\Scripts\python -m pytest app\tests -q          # 35 tests
app\.venv\Scripts\python app\scripts\evaluate.py         # la preuve : 20 réservations auditées
```

`evaluate.py` compose les paniers de réservations fictives et revérifie chaque produit à partir des données
(allergies, régime, alcool, format, doublons). Résultat actuel : **20 paniers sur 20** respectent toutes les
contraintes, et **92 %** des produits « familiers » sont réellement vendus dans les deux pays (voyageurs
étrangers seulement : pour des voyageurs français, tout est vendu en France, ce qui fausserait l'indicateur).

**Voyageurs français** : ils sont proposés en premier dans la liste. Tous les produits leur sont familiers,
donc le classement se fait sur la nutrition et la popularité, et la « spécialité française » devient
une « douceur artisanale ».

## Organisation

```
app/
├── streamlit_app.py        point d'entrée
├── views/composer.py       la page de l'hôte
├── ui/                     état de session, composants HTML, style
├── welcome_box/            logique métier, sans Streamlit (testable seule)
│   ├── config.py           tous les choix métier : pays, allergènes, poids du score, emplacements
│   ├── data.py             chargement des 22 colonnes utiles et des « viviers » par emplacement
│   ├── models.py           Booking (réservation), Basket, BasketItem
│   ├── scoring.py          contraintes dures + score (familiarité × nutrition × popularité)
│   ├── basket.py           composition du panier, alternatives, retraits
│   ├── card.py             carte de bienvenue en 6 langues + PDF
│   ├── shopping.py         liste de courses par rayon (texte et PDF)
│   ├── images.py           photos des produits (API Open Food Facts, par code-barres)
│   ├── tags.py             étiquettes produit (Sans gluten, Végane, Peu sucré, Peu transformé, Artisanal)
│   ├── pdf.py              outils PDF communs
│   ├── assistant.py        assistant : comprend des demandes simples, ne cite que des chiffres calculés
│   └── evaluation.py       réservations fictives et audit indépendant de chaque panier
├── scripts/evaluate.py     la preuve, en ligne de commande
├── tests/
└── .streamlit/config.toml  thème (couleur #0F5F58 de la maquette)
```

## Les 22 colonnes utilisées par l'appli

| Usage | Colonnes |
|---|---|
| Afficher et identifier le produit | `code`, `product_name`, `brands`, `quantity`, `product_group` |
| Choisir le rayon | `categories_tags`, `categories_files` |
| Familiarité et popularité | `countries_tags`, `n_countries`, `scans_n` |
| Nutrition | `nutriscore_grade`, `nova_group`, `nutrition_suspect`, `is_artisanal` |
| Profil sportif, étiquette « Peu sucré » | `proteins_100g`, `sugars_100g` |
| Sécurité, régime, format | `allergens_tags`, `allergen_status`, `alcohol_level`, `vegan_status`, `vegetarian_status`, `format_vrac` |

Les 8 autres colonnes du fichier nettoyé (autres nutriments, `nutriscore_score`) servent à l'étude de
similarité, pas à l'appli.

## Comment le panier est composé

1. **Emplacements**, par ordre de priorité (on garde les 8 premiers) : pain, céréales, confiture ou miel, jus,
   yaourt, lait ; compote s'il y a des enfants ; un produit **riche en protéines** s'il y a des adultes sportifs
   (au moins 7 g de protéines et au plus 10 g de sucres pour 100 g : skyr, yaourt grec, flocons d'avoine) ;
   une spécialité française ; une douceur.
2. **Contraintes dures** : Nutri-Score A à E (sauf artisanal) ; pas de format trop grand ni de données
   douteuses ; jamais d'alcool ; allergène absent **et** statut allergènes connu **et** catégorie sans risque
   évident ; régime confirmé ; nom lisible ; jamais deux formats du même produit.
3. **Score** : `0,45 × familiarité + 0,40 × nutrition + 0,15 × popularité`. Pour la spécialité française,
   on cherche au contraire un produit **pas** vendu chez les voyageurs, de préférence artisanal.
4. **Chaque allergie a son « qui »** : tout le monde, les enfants, ou un adulte.
   - *Tout le monde* : aucun produit du panier ne contient l'allergène.
   - *Les enfants* ou *un adulte* : on cherche d'abord un produit qui convient à tous ; sinon, un produit qui
     contient l'allergène est accepté **seulement si d'autres voyageurs peuvent le manger**. Il est marqué
     « Contient : gluten » (ou « Pour les adultes » si c'est l'allergie des enfants), et la carte de bienvenue
     dit à qui l'éviter.
   - Un produit dont l'emballage n'indique pas les allergènes est traité comme s'il les contenait tous
     (« Allergènes non vérifiés ») ; il n'entre jamais dans le panier s'il y a une allergie commune à tous.
   - Exception : un produit **à ingrédient unique** (lait nature, jus 100 %) a ses allergènes déduits de sa catégorie.
5. **Les régimes fonctionnent pareil** : végétarien ou végane pour tout le monde, les enfants ou un adulte. Pour
   une partie du groupe, un produit qui ne respecte pas le régime reste possible pour les autres, marqué
   « Pas végétarien », et la carte de bienvenue le signale.

## Limites connues

- Le panier couvre le **petit-déjeuner** ; le moment d'arrivée change l'objectif et la carte, pas les produits.
- **Pas de boisson végétale** dans nos extraits : l'appli le signale et conseille d'en prévoir une.
- Les photos viennent de l'API Open Food Facts : sans connexion, une illustration les remplace.
- L'assistant comprend des demandes simples par mots-clés ; il ne génère pas de texte libre.

*Photos et informations produits : Open Food Facts, sous licence Open Database License (ODbL).*
