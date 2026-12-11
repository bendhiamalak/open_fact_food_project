import os
import pandas as pd
from functools import lru_cache

DATA_DIR = os.path.join(os.path.dirname(__file__), "..", "data", "extracts")

CATEGORIES_BY_MOMENT = {
    "matin": ["breads", "breakfast_cereals", "milks", "fruit_juices", "yogurts", "sweet_spreads"],
    "midi":  ["yogurts", "fruit_juices", "dairy_desserts", "biscuits", "desserts"],
    "soir":  ["breads", "breakfast_cereals", "milks", "yogurts", "sweet_spreads", "chocolates", "biscuits"],
    "nuit":  ["chocolates", "biscuits", "fruit_juices", "sweet_spreads", "yogurts"],
}

COUNTRY_TO_TAG = {
    "allemagne": "en:germany",
    "austria": "en:austria",
    "autriche": "en:austria",
    "belgique": "en:belgium",
    "belgium": "en:belgium",
    "canada": "en:canada",
    "chine": "en:china",
    "china": "en:china",
    "danemark": "en:denmark",
    "denmark": "en:denmark",
    "espagne": "en:spain",
    "spain": "en:spain",
    "france": "en:france",
    "germany": "en:germany",
    "india": "en:india",
    "inde": "en:india",
    "ireland": "en:ireland",
    "irlande": "en:ireland",
    "italy": "en:italy",
    "italie": "en:italy",
    "japan": "en:japan",
    "japon": "en:japan",
    "luxembourg": "en:luxembourg",
    "maroc": "en:morocco",
    "morocco": "en:morocco",
    "netherlands": "en:netherlands",
    "pays-bas": "en:netherlands",
    "poland": "en:poland",
    "pologne": "en:poland",
    "portugal": "en:portugal",
    "royaume-uni": "en:united-kingdom",
    "russia": "en:russia",
    "russie": "en:russia",
    "suisse": "en:switzerland",
    "sweden": "en:sweden",
    "suède": "en:sweden",
    "switzerland": "en:switzerland",
    "tunisie": "en:tunisia",
    "tunisia": "en:tunisia",
    "turkey": "en:turkey",
    "turquie": "en:turkey",
    "uk": "en:united-kingdom",
    "united kingdom": "en:united-kingdom",
    "united states": "en:united-states",
    "usa": "en:united-states",
    "états-unis": "en:united-states",
}

ALLERGEN_TO_TAG = {
    "gluten": "en:gluten",
    "lait": "en:milk",
    "oeufs": "en:eggs",
    "noix": "en:nuts",
    "arachides": "en:peanuts",
    "soja": "en:soybeans",
    "poisson": "en:fish",
    "crustacés": "en:crustaceans",
    "sésame": "en:sesame-seeds",
}

NUTRISCORE_RANK = {"a": 1, "b": 2, "c": 3, "d": 4, "e": 5}


@lru_cache(maxsize=12)
def _load_category(category: str) -> pd.DataFrame:
    path = os.path.join(DATA_DIR, f"{category}.csv")
    if not os.path.exists(path):
        return pd.DataFrame()
    return pd.read_csv(path, low_memory=False)


def generate_basket(country: str, adults: int, children: int,
                    allergies: list, diet: str, arrival_time: str, n: int = 7) -> list[dict]:
    country_tag = COUNTRY_TO_TAG.get(country.lower().strip())
    allergen_tags = [ALLERGEN_TO_TAG[a] for a in allergies if a in ALLERGEN_TO_TAG]
    categories = CATEGORIES_BY_MOMENT.get(arrival_time, CATEGORIES_BY_MOMENT["soir"])

    frames = []
    for cat in categories:
        df = _load_category(cat)
        if df.empty:
            continue
        df = df.copy()
        df["_category"] = cat
        frames.append(df)

    if not frames:
        return []

    all_products = pd.concat(frames, ignore_index=True)
    all_products = all_products[
        all_products["countries_tags"].fillna("").str.contains("en:france", na=False)
    ]

    if country_tag and country_tag != "en:france":
        filtered = all_products[
            all_products["countries_tags"].fillna("").str.contains(country_tag, na=False)
        ]
        if not filtered.empty:
            all_products = filtered

    for tag in allergen_tags:
        all_products = all_products[
            ~all_products["allergens_tags"].fillna("").str.contains(tag, na=False)
        ]

    if diet == "vegan":
        all_products = all_products[
            all_products["ingredients_analysis_tags"].fillna("").str.contains("en:vegan", na=False)
        ]
    elif diet == "vegetarian":
        all_products = all_products[
            all_products["ingredients_analysis_tags"].fillna("").str.contains("en:vegetarian", na=False)
        ]

    if all_products.empty:
        return []

    all_products = all_products.copy()
    all_products["_ns_rank"] = all_products["nutriscore_grade"].fillna("z").str.lower().map(
        lambda x: NUTRISCORE_RANK.get(x, 6)
    )
    all_products["scans_n"] = pd.to_numeric(all_products["scans_n"], errors="coerce").fillna(0)
    all_products = all_products.sort_values(["_ns_rank", "scans_n"], ascending=[True, False])

    selected = []
    cat_counts: dict[str, int] = {}
    seen_codes: set = set()

    for _, row in all_products.iterrows():
        cat = row["_category"]
        code = row.get("code")
        if code in seen_codes:
            continue
        if cat_counts.get(cat, 0) < 2:
            selected.append(row)
            cat_counts[cat] = cat_counts.get(cat, 0) + 1
            seen_codes.add(code)
        if len(selected) >= n:
            break

    if len(selected) < n:
        for _, row in all_products.iterrows():
            if row.get("code") not in seen_codes:
                selected.append(row)
                seen_codes.add(row.get("code"))
            if len(selected) >= n:
                break

    result = []
    for row in selected[:n]:
        d = row.to_dict()
        result.append({
            "code": d.get("code", ""),
            "product_name": str(d.get("product_name", "")).strip(),
            "brands": str(d.get("brands", "")).strip(),
            "category": d.get("_category", ""),
            "nutriscore_grade": str(d.get("nutriscore_grade", "?")).lower(),
            "scans_n": int(d.get("scans_n", 0)),
            "countries_tags": str(d.get("countries_tags", "")),
            "allergens_tags": str(d.get("allergens_tags", "")),
            "energy-kcal_100g": _safe_float(d.get("energy-kcal_100g")),
            "fat_100g": _safe_float(d.get("fat_100g")),
            "sugars_100g": _safe_float(d.get("sugars_100g")),
            "proteins_100g": _safe_float(d.get("proteins_100g")),
            "salt_100g": _safe_float(d.get("salt_100g")),
        })
    return result


def _safe_float(value) -> float | None:
    try:
        v = float(value)
        return round(v, 1) if not pd.isna(v) else None
    except (TypeError, ValueError):
        return None
