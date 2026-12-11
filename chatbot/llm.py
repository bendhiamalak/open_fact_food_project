import os
import json
from dotenv import load_dotenv
from openai import OpenAI

load_dotenv(os.path.join(os.path.dirname(__file__), ".env"))

_client: OpenAI | None = None
MODEL    = "gpt-4o-mini"
PROVIDER = "aucun"


def _get_client() -> OpenAI:
    global _client, MODEL, PROVIDER
    if _client is not None:
        return _client

    groq_key    = os.getenv("GROQ_API_KEY")
    mistral_key = os.getenv("MISTRAL_API_KEY")
    openai_key  = os.getenv("OPENAI_API_KEY")

    if groq_key:
        _client  = OpenAI(api_key=groq_key, base_url="https://api.groq.com/openai/v1")
        MODEL    = "openai/gpt-oss-120b"
        PROVIDER = "Groq (gpt-oss-120b)"
    elif mistral_key:
        _client  = OpenAI(api_key=mistral_key, base_url="https://api.mistral.ai/v1")
        MODEL    = "mistral-small-latest"
        PROVIDER = "Mistral (mistral-small)"
    elif openai_key:
        _client  = OpenAI(api_key=openai_key)
        MODEL    = "gpt-4o-mini"
        PROVIDER = "OpenAI (gpt-4o-mini)"
    else:
        raise ValueError("Aucune clé API trouvée. Ajoute GROQ_API_KEY ou MISTRAL_API_KEY dans chatbot/.env")

    return _client

SYSTEM_TEMPLATE = """Tu es l'assistant Welcome Box. Tu aides un hôte Airbnb à composer et ajuster son panier d'accueil.

Réservation en cours :
- Pays d'origine des voyageurs : {country}
- Personnes : {adults} adulte(s), {children} enfant(s)
- Allergies / régime : {allergies_str}
- Heure d'arrivée : {arrival_time}

Panier actuel ({n_products} produits) :
{basket_lines}

Règles STRICTES :
1. Ne jamais inventer de chiffres nutritionnels. Si tu cites des valeurs (calories, sucres…), utilise UNIQUEMENT les données du panier ci-dessus.
2. Si l'utilisateur demande un ajustement (heure, allergie, pays, nombre de personnes, régime), réponds avec action "update".
3. Si l'utilisateur pose une question sur un produit ou le panier, réponds avec action "answer".
4. Réponds TOUJOURS en JSON valide, sans texte avant ou après.
5. Réponds en français.

Format de réponse pour un ajustement :
{{"action": "update", "updates": {{"arrival_time": "matin|midi|soir|nuit", "country": "...", "adults": N, "children": N, "allergies": [...], "diet": "none|vegetarian|vegan"}}, "message": "Explication en français de ce qui a changé."}}

Format de réponse pour une question :
{{"action": "answer", "message": "Réponse en français."}}

Dans "updates", inclure UNIQUEMENT les champs qui changent.
Les valeurs possibles pour "allergies" : gluten, lait, oeufs, noix, arachides, soja, poisson, crustacés, sésame."""


def get_provider() -> str:
    _get_client()   # force l'initialisation pour lire MODEL/PROVIDER
    return PROVIDER


def chat_response(
    user_message: str,
    messages_history: list[dict],
    basket: list[dict],
    reservation: dict,
) -> tuple[str, dict | None]:
    basket_lines = "\n".join(
        "- {name} ({brand}) — Nutri-Score {ns}{kcal}".format(
            name=p["product_name"],
            brand=p.get("brands", ""),
            ns=p.get("nutriscore_grade", "?").upper(),
            kcal=f", {p['energy-kcal_100g']} kcal/100g" if p.get("energy-kcal_100g") else "",
        )
        for p in basket
    ) if basket else "(panier vide)"

    allergies_str = ", ".join(reservation.get("allergies", [])) or "aucune"

    system = SYSTEM_TEMPLATE.format(
        country=reservation.get("country", "?"),
        adults=reservation.get("adults", 2),
        children=reservation.get("children", 0),
        allergies_str=f"{allergies_str} — régime : {reservation.get('diet', 'none')}",
        arrival_time=reservation.get("arrival_time", "soir"),
        n_products=len(basket),
        basket_lines=basket_lines,
    )

    messages = [{"role": "system", "content": system}]
    for msg in messages_history:
        messages.append({"role": msg["role"], "content": msg["content"]})
    messages.append({"role": "user", "content": user_message})

    response = _get_client().chat.completions.create(
        model=MODEL,
        messages=messages,
        response_format={"type": "json_object"},
        temperature=0.3,
        max_tokens=600,
    )

    try:
        raw = response.choices[0].message.content
        # extraire le JSON même si le modèle ajoute du texte autour
        start, end = raw.find("{"), raw.rfind("}") + 1
        result = json.loads(raw[start:end] if start != -1 else raw)
    except (json.JSONDecodeError, IndexError, ValueError):
        return "Désolé, je n'ai pas pu traiter votre demande.", None

    action = result.get("action", "answer")
    message = result.get("message", "")
    updates = result.get("updates") if action == "update" else None

    return message, updates
