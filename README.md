# Welcome Box — The Airbnb Host's Welcome Basket

Airbnb hosts usually put together the same welcome basket for every guest, regardless of arrival time, country of origin, or allergies. **Welcome Box** builds a personalised breakfast basket of 6 to 8 products instead:

- **Familiar**: sold both in France and in the guests' home country
- **High quality**: good Nutri-Score, minimally processed
- **Safe**: allergies and dietary needs respected, for the whole group or just one person
- With a **printable shopping list**, a **welcome card** in the guests' language, and an **AI assistant** that fills in the booking from a single sentence and adjusts the basket on demand

**The app’s website:** [welcomebox.streamlit.app](https://welcomebox.streamlit.app/)

Data sourced from [Open Food Facts](https://world.openfoodfacts.org/).

*Contains data from Open Food Facts, available under the Open Database License (ODbL).*

---

## Repository Structure

```
open_fact_food_project/
├── data/
│   ├── extracts/               12 Open Food Facts extracts (breakfast categories)
│   └── clean/                  cleaned data (products sold in France / elsewhere) + cleaning log
├── notebooks/
│   ├── 01_eda_overview.ipynb   data exploration
│   └── 02_nettoyage.ipynb      19 cleaning rules
├── app/                        Streamlit app for hosts (see app/README.md)
│   ├── streamlit_app.py
│   ├── welcome_box/            core logic: basket, scoring, allergies, card, AI assistant…
│   ├── ui/, views/             interface layer
│   ├── scripts/evaluate.py     proof: 20 fictitious bookings audited
│   └── tests/                  51 tests
└── chatbot/                    original AI assistant prototype (now integrated in app/)
```

## Data Pipeline

| Step | Location | Output |
|---|---|---|
| 1. Extraction | `data/extracts/` | 12 categories, 429,493 rows, 56 columns |
| 2. Exploration | `notebooks/01_eda_overview.ipynb` | shape, quality, and coverage |
| 3. Cleaning | `notebooks/02_nettoyage.ipynb` | 19 rules: duplicates, Nutri-Score, impossible values, allergens, alcohol, diets, formats… |
| 4. Clean data | `data/clean/` | 284,839 products (30 columns): 103,914 sold in France, 180,925 abroad |
| 5. App | `app/` | uses 22 of the 30 columns |

---

## How the Application Works

### Step 1 — The host describes the booking

The host fills in a form or pastes a free-text sentence (e.g. *"Rossi family, 2 adults and 2 children from Italy, arriving Friday at 3 pm, the little one is allergic to nuts"*): the AI assistant fills the form automatically. Information collected:

| Field | Examples |
|---|---|
| Country of origin | Germany, Italy, United Kingdom… (9 countries) |
| Group composition | adults, children (with ages), athletes |
| Arrival time | determines the moment: morning / daytime / evening |
| Allergies | Milk, Gluten, Egg, Tree nuts, Peanut, Soy, Sesame |
| Diet | None / Vegetarian / Vegan — for the whole group or one person |

### Step 2 — The app composes the basket

The basket is built around **priority slots** (6 to 8 products):

| Priority | Slot | Contents | Condition |
|---|---|---|---|
| 1 | Bread | Sliced bread, baguette, wholemeal loaf… | Always |
| 2 | Cereals | Muesli, rolled oats… | Always |
| 3 | Jam or honey | Jam, honey, marmalade | Always |
| 4 | Fruit juice | Orange, apple, multifruit juice | Always |
| 5 | Yoghurt | Yoghurt, skyr, fromage blanc | Always |
| 6 | Milk | Semi-skimmed, whole, lactose-free | Always |
| 7 | Fruit compote | Apple compote | If children |
| 8 | Protein snack | Skyr, Greek yoghurt (≥ 7 g protein, ≤ 10 g sugar) | If athletes |
| 9 | French speciality | Madeleine, calisson, Breton galette… | If room |
| 10 | Treat | Brioche, biscuit | If room |

Each slot is filled by the **best available product**, ranked by:

```
score = 0.45 × familiarity + 0.40 × nutrition + 0.15 × popularity
```

- **Familiarity** (45%): product is sold in the guests' country (1) or not (0)
- **Nutrition** (40%): based on Nutri-Score — A = 1.0, B = 0.8, C = 0.5, D = 0.2, E = 0.0
- **Popularity** (15%): number of scans in Open Food Facts (normalised)

### Step 3 — Hard safety constraints

Before scoring, every product passes a strict filter:

- Nutri-Score A–E required (except artisanal products)
- No alcohol
- Allergen **absent** from both the product label **and** its category (double check)
- Diet status confirmed (vegetarian or vegan as declared on the label)
- Product name readable (Latin alphabet)
- No two products of the same format in the basket

### Step 4 — The host adjusts with the assistant

The **round button at the bottom right** opens the assistant. It understands free-form sentences:

- *"They're arriving at midnight after all"* → recalculates the arrival moment
- *"Replace the juice with another one"* → picks the next best product for that slot
- *"One adult is vegetarian"* → refilters the basket
- *"Why did you pick this muesli?"* → explains the choice without inventing any figures

The model **proposes** changes as JSON; the app **validates** each value (allowed countries, known allergens, bounded numbers) before recomposing the basket.

### Step 5 — The host prints

- **Shopping list** (PDF) sorted by aisle, with checkboxes
- **Welcome card** (PDF A5) in the guests' language (FR, EN, DE, ES, IT, NL), to leave on the table

---

## Running the App

**Linux / macOS:**

```bash
python -m venv app/.venv
app/.venv/bin/pip install -r app/requirements.txt
app/.venv/bin/streamlit run app/streamlit_app.py
```

**Windows (PowerShell):**

```powershell
python -m venv app\.venv
app\.venv\Scripts\python -m pip install -r app\requirements.txt
app\.venv\Scripts\streamlit run app\streamlit_app.py
```

Then open **http://localhost:8501**.

**AI assistant (optional):** copy `app/.env.example` to `app/.env` and add a `GROQ_API_KEY` (or `MISTRAL_API_KEY`, `OPENAI_API_KEY`). Without a key, the assistant falls back to keyword mode automatically. The `.env` file is git-ignored — never commit a key.

## Tests & Evaluation

```bash
# Unit tests (51 tests)
app/.venv/bin/python -m pytest app/tests -q

# Proof: 20 fictitious bookings audited
app/.venv/bin/python app/scripts/evaluate.py
```

Current result: **20 out of 20** baskets pass all constraints, and **92%** of "familiar" products are genuinely sold in both countries.

## Going Further

- [app/README.md](app/README.md): basket composition logic, the 22 columns used, AI assistant details, known limitations
- [notebooks/02_nettoyage.ipynb](notebooks/02_nettoyage.ipynb): each cleaning rule with figures
