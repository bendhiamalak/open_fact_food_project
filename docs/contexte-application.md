# Welcome Box : contexte de l'application

![Maquette Welcome Box, moment « Soir »](maquette/capture-soir.png)

## Welcome Box en bref

### Le problème

Les hôtes Airbnb préparent souvent un panier d'accueil « au hasard ». C'est toujours le même, quelle que soit l'heure d'arrivée, d'où viennent les voyageurs ou leurs allergies.

### L'appli

L'hôte saisit la réservation (pays d'origine, adultes et enfants, allergies, régime, heure d'arrivée). Welcome Box lui donne la liste de courses à faire, en 6 à 8 produits :

- **adaptée au moment d'arrivée** : petit-déjeuner le matin, déjeuner froid le midi, dîner à réchauffer et petit-déjeuner du lendemain le soir ;
- **familière** : des produits vendus à la fois en France et dans le pays des voyageurs ;
- **équilibrée et sûre** : bon Nutri-Score, et aucun produit dangereux pour un allergique ;
- **avec une carte d'accueil imprimable** dans la langue des voyageurs ;
- **avec un chatbot** pour ajuster le panier (« ils arrivent finalement à minuit »). Il reformule les résultats sans jamais inventer de chiffre.

### La valeur ajoutée

Aucune colonne d'Open Food Facts ne donne ce score. Il combine :

| Dimension    | Colonnes Open Food Facts                          |
|--------------|---------------------------------------------------|
| Familiarité  | `countries_tags`, `scans_n`                       |
| Nutrition    | Nutri-Score, sucre, sel                           |
| Sécurité     | `allergens_tags`, `ingredients_analysis_tags`     |

Ce score est appliqué sous contraintes de moment et de nombre de produits.

### La preuve

Sur 20 réservations fictives : combien de paniers respectent toutes les contraintes, et combien de produits sont réellement vendus dans les deux pays ?

## Personas

### 1. Thomas, 34 ans, l'hôte occasionnel *(persona retenu pour le pitch)*

- **Qui** : kinésithérapeute à Lyon, il loue un T2 en plus de son travail, environ 8 séjours par mois.
- **Le problème** : il a 15 minutes à 19 h dans la supérette, la veille de chaque arrivée.
- **La décision** : quels 6 à 8 produits acheter ce soir, selon l'heure d'arrivée des voyageurs.
- **La victoire** : sa liste est prête avant d'entrer dans le magasin, et un avis parle de l'accueil.
- **Atout** : très simple à raconter, c'est celui de la maquette actuelle.

### 2. Sandrine, 52 ans, la maison d'hôtes à la campagne *(en réserve)*

- **Qui** : elle tient 4 chambres dans la Drôme, à 25 minutes du premier supermarché, et fait ses courses une fois par semaine.
- **Le problème** : chaque lundi, elle achète pour tous les clients de la semaine (Néerlandais, Belges, Allemands), avec des arrivées à des heures différentes et sans pouvoir y retourner.
- **La décision** : une seule liste de courses pour la semaine, qui couvre tous les séjours et toutes les allergies.
- **La victoire** : aucun client sans option adaptée, et moins de produits jetés.
- **Atout** : la logique est plus riche (plusieurs réservations à la fois, et les quantités à calculer avec `quantity`).

### 3. Karim, 28 ans, employé d'une conciergerie

- **Qui** : il gère 15 appartements Airbnb à Paris pour des propriétaires absents.
- **Le problème** : il prépare jusqu'à 5 paniers par jour pour des voyageurs du monde entier, et le propriétaire lui impose un budget.
- **La décision** : chaque matin à 9 h, la composition de chaque panier du jour, plus une liste de courses groupée.
- **La victoire** : tous les paniers prêts avant 11 h, et zéro plainte d'allergie.
- **Atout** : un cas professionnel crédible, avec un vrai gain de temps à montrer.

### Recommandation

Garder **Thomas** pour le pitch : il est le plus clair en 2 minutes et colle déjà à la maquette. Garder **Sandrine** en réserve : si le jury trouve l'idée trop simple, la version « une liste pour toute la semaine » montre que la logique peut aller plus loin.

## Maquette

Le dossier [`maquette/`](maquette/) contient l'export HTML de la maquette (valeurs d'exemple, pas du code de production) :

| Fichier | Rôle |
|---------|------|
| [`Main.dc.html`](maquette/Main.dc.html) | La page de la maquette : sélecteur Matin / Midi / Soir, indicateurs, liste de courses, carte d'accueil, assistant |
| [`capture-soir.png`](maquette/capture-soir.png) | Capture d'écran du moment « Soir » |
| `support.js`, `vendor/` | Ce qu'il faut pour afficher la page dans un navigateur ; ne fait pas partie du design |
| [`README.md`](maquette/README.md) | Notes d'origine de l'export |

**Pour l'ouvrir** : double-cliquer sur `maquette/Main.dc.html`, ou lancer un serveur local depuis le dossier `docs/maquette` :

```bash
python -m http.server --bind localhost
```

puis ouvrir http://localhost:8000/Main.dc.html.

*Contains data from Open Food Facts, available under the Open Database License.*
