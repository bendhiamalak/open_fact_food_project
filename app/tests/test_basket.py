"""Le panier respecte les contraintes, sur un catalogue synthétique plein de pièges."""

from welcome_box.basket import compose_basket, plan_slots
from welcome_box.models import Booking


def codes(basket):
    return {i.code for i in basket.items}


def test_plan_has_6_to_8_slots():
    assert 6 <= len(plan_slots(Booking(children=0))) <= 8
    assert "fruit" in plan_slots(Booking(children=1))
    assert "douceur" in plan_slots(Booking(children=0))


def test_never_alcohol_nor_bulk_nor_unknown_allergens(mini_catalog):
    df, pools = mini_catalog
    basket = compose_basket(df, pools, Booking(allergies=("Gluten",), allergy_scope="tous", children=0))
    assert "12" not in codes(basket)       # baba au rhum
    assert "13" not in codes(basket)       # format vrac
    assert "14" not in codes(basket)       # statut allergènes inconnu alors qu'une allergie est déclarée


def test_milk_allergy_for_everyone_excludes_undeclared_dairy(mini_catalog):
    df, pools = mini_catalog
    basket = compose_basket(df, pools, Booking(allergies=("Lait",), allergy_scope="tous"))
    assert {"5", "6", "8", "10"}.isdisjoint(codes(basket))   # 6 : laitier dont la fiche oublie le lait
    assert basket.item("laitier").code == "7"                # le dessert soja prend la place
    assert any(g.slot == "lait" for g in basket.gaps)        # pas de boisson végétale : signalé, pas inventé
    assert basket.n_safe == basket.size


def test_milk_allergy_only_for_children_keeps_milk_for_adults(mini_catalog):
    df, pools = mini_catalog
    basket = compose_basket(df, pools, Booking(allergies=("Lait",), allergy_scope="enfants", adults=2, children=1))
    milk = basket.item("lait")
    assert milk is not None and milk.who == "Adultes" and not milk.safe_for_allergies
    assert all(i.safe_for_allergies for i in basket.items if i.who != "Adultes")


def test_one_adult_allergic_to_gluten(mini_catalog):
    """L'enfant ne boit pas de lait, un adulte ne mange pas de gluten : chacun a sa propre règle."""
    from welcome_box.card import build_card

    df, pools = mini_catalog
    b = Booking(adults=2, children=1, allergies=("Lait", "Gluten"),
                allergy_scopes=(("Lait", "enfants"), ("Gluten", "adulte")))
    assert b.shared_allergies == () and b.partial_allergies == ("Lait", "Gluten")
    basket = compose_basket(df, pools, b)
    bread = basket.item("pain")                     # le seul pain contient du gluten : gardé, mais signalé
    assert bread is not None and bread.not_for == ("Gluten",) and bread.who == "Tous"
    milk = basket.item("lait")                      # le lait : pas pour l'enfant
    assert milk.who == "Adultes" and "Lait" in milk.not_for
    assert all("Lait" not in i.not_for for i in basket.items if i.who in ("Tous", "Enfants"))
    card = build_card(basket)
    assert "Bei Allergie (Gluten)" in card.body and "Für die Kinder (Milch)" in card.body


def test_one_vegan_adult(mini_catalog):
    """Un seul adulte est végane : un produit qui ne l'est pas reste possible pour les autres, bien signalé."""
    from welcome_box.card import build_card

    df, pools = mini_catalog
    b = Booking(adults=2, children=0, allergies=(), partial_diets=(("Végane", "adulte"),))
    assert b.shared_diet == "Aucun" and b.diet_needs == (("Végane", "adulte"),)
    basket = compose_basket(df, pools, b)
    assert basket.item("laitier").code == "7"                 # le dessert soja convient à tout le monde
    milk = basket.item("lait")                               # pas de lait végane : gardé pour les autres
    assert milk.diet_not_for == ("Végane",) and milk.who == "Tous"
    body = build_card(basket).body
    assert "Nicht vegan:" in body and "Milch" in body.split("Nicht vegan:")[1]


def test_scope_falls_back_to_everyone_when_it_makes_no_sense():
    assert Booking(adults=1, children=0, allergies=("Gluten",), allergy_scope="adulte").scope("Gluten") == "tous"
    assert Booking(adults=2, children=0, allergies=("Lait",), allergy_scope="enfants").scope("Lait") == "tous"


def test_vegan_diet(mini_catalog):
    df, pools = mini_catalog
    basket = compose_basket(df, pools, Booking(diet="Végane", allergies=(), children=0))
    statuses = df.set_index("code").loc[list(codes(basket)), "vegan_status"]
    assert (statuses == "oui").all()


def test_vegetarian_accepts_unknown_only_for_naturally_vegetarian(mini_catalog):
    df, pools = mini_catalog
    basket = compose_basket(df, pools, Booking(diet="Végétarien", allergies=(), children=0))
    assert basket.item("pain").code == "1"     # statut « inconnu », mais le pain est végétarien par nature
    assert basket.item("lait").code == "8"


def test_local_speciality_is_not_sold_in_traveller_country(mini_catalog):
    df, pools = mini_catalog
    basket = compose_basket(df, pools, Booking(allergies=(), children=0))
    speciality = basket.item("specialite")
    assert speciality.code == "11" and not speciality.familiar


def test_athlete_gets_a_high_protein_product(mini_catalog):
    df, pools = mini_catalog
    basket = compose_basket(df, pools, Booking(adults=2, children=0, athletes=1, allergies=()))
    item = basket.item("sport")
    assert item is not None and item.who == "Sportif"
    assert item.code == "15" and item.proteins >= 7            # le skyr, pas le yaourt sucré
    assert 6 <= basket.size <= 8
    assert basket.item("douceur") is None                    # la douceur laisse sa place


def test_no_athlete_no_protein_slot(mini_catalog):
    df, pools = mini_catalog
    assert compose_basket(df, pools, Booking(athletes=0)).item("sport") is None


def test_french_travellers(mini_catalog):
    from welcome_box.card import build_card

    df, pools = mini_catalog
    basket = compose_basket(df, pools, Booking(country="France", allergies=(), children=0))
    assert basket.size >= 6
    assert all(i.familiar for i in basket.items)               # tout est vendu en France
    card = build_card(basket)
    assert card.language == "fr" and "douceur artisanale" in card.body


def test_swap_and_remove(mini_catalog):
    df, pools = mini_catalog
    b = Booking(allergies=(), children=0)
    assert compose_basket(df, pools, b, removed={"jus"}).item("jus") is None
    base = compose_basket(df, pools, b)
    swapped = compose_basket(df, pools, b, swaps={"laitier": 1})
    assert len(base.alternatives["laitier"]) >= 2
    assert swapped.item("laitier").code != base.item("laitier").code


def test_real_data_20_bookings_all_respect_constraints(real_catalog):
    from welcome_box.evaluation import evaluate, make_bookings

    df, pools = real_catalog
    res = evaluate(df, pools, make_bookings(20, seed=42))
    assert res["Tout respecté"].all()
    assert res["_familiar"].sum() / res["_familiar_total"].sum() > 0.8
