# test_planner.py
"""דירוג הנדירות, נתוני הקנייה ולוגיקת התכנון (planner.js)."""
import json
import shutil
import subprocess
from collections import Counter

import pytest
from fastapi.testclient import TestClient

import app as app_module
import catalog
import flavor_engine as fe
import popularity
import shopping

RAW = json.loads((catalog.ROOT / "cocktails.json").read_text(encoding="utf-8"))
RECIPES = {drink["name"]: drink for drink in RAW}


def short(name, measure):
    line = shopping.shop_line(name, measure)
    return line["name"], line["unit"], line["amount"]


# ---------- נדירות ----------
COUNTS = Counter(key for drink in catalog.COCKTAILS for key in drink["_needed"])


def tier(name):
    drink = next(d for d in catalog.COCKTAILS if d["name"] == name)
    return popularity.tier(name, drink["_needed"], COUNTS, len(catalog.COCKTAILS), fe.SPECIAL)


@pytest.mark.parametrize("name, expected", [
    ("Negroni", "Classic"), ("Paloma", "Popular"),
    ("Last Word", "Popular"),       # יש בו ליקר צמחים נדיר, אבל הרשימה קודמת
    ("Chartreuse Swizzle", "Rare Gem"), ("Gin Lemon", "Uncommon"),
])
def test_tiers(name, expected):
    assert tier(name) == expected


def test_curated_names_exist_and_do_not_overlap():
    assert popularity.CLASSICS | popularity.WELL_KNOWN <= RECIPES.keys()
    assert not popularity.CLASSICS & popularity.WELL_KNOWN


def test_every_tier_has_a_reasonable_share():
    tiers = Counter(tier(name) for name in RECIPES)
    assert set(tiers) == {"Classic", "Popular", "Uncommon", "Rare Gem"}
    assert min(tiers.values()) >= 40


# ---------- כמויות ----------
@pytest.mark.parametrize("measure, ml", [
    ("1 1/2 oz", 45), ("1½ oz", 45), ("4.5 cl", 45), ("45 ml", 45), ("45ml", 45), ("1 L", 1000), ("1-2 oz", 45), ("2 tbsp", 30),
])
def test_volumes_become_ml(measure, ml):
    assert short("Gin", measure) == ("Gin", "ml", ml)


@pytest.mark.parametrize("name, measure, expected", [
    ("Angostura bitters", "2 dashes", ("Bitters", "dash", 2)),
    ("Mint leaves", "6-8 pcs", ("Mint", "leaf", 7)),
    ("Mint sprigs", "4", ("Mint", "sprig", 4)),
    ("Egg white", "1", ("Egg", "white", 1)),
    ("Egg white", "30ml", ("Egg", "white", 1)),
    ("Lemon", "1 slice for garnish", ("Lemon", "slice", 1)),
    ("Lemon peel", "1 twist of", ("Lemon", "peel", 1)),
    ("Lime", "Juice of 1/2", ("Lime", "ml", 14)),
    ("Orange", "1, in wedges", ("Orange", "ml", 80)),
    ("Sugar", "1 tsp", ("Sugar", "g", 4.25)),
    ("Strawberries", "1/2 lb frozen", ("Strawberries", "g", 225)),
    ("Coffee", "6 oz hot", ("Coffee", "ml", 180)),
    ("Midori", "1 oz", ("Melon liqueur", "ml", 30)),
    ("Salt", "for the rim", ("Salt", "as_needed", 0)),
    ("Ice", "cubes", ("Ice", "as_needed", 0)),
])
def test_other_units(name, measure, expected):
    assert short(name, measure) == expected


@pytest.mark.parametrize("name, measure", [
    ("Gin", "a generous glug"), ("Coca-Cola", "slice"), ("Unobtainium", "some"), ("Unobtainium", ""),
])
def test_unclear_lines_are_kept_with_their_text(name, measure):
    line = shopping.shop_line(name, measure)
    assert (line["unit"], line["text"]) == ("unknown", measure)


def test_unknown_ingredient_with_a_clear_volume_is_counted():
    assert short("Unobtainium", "2 oz") == ("Unobtainium", "ml", 60)


def test_guessed_amounts_are_marked():
    assert shopping.shop_line("Soda water", "Top up with")["approx"]
    assert shopping.shop_line("Vodka", "")["approx"]
    assert not shopping.shop_line("Vodka", "45 ml")["approx"]


def test_kinds_of_liqueur_are_not_merged_but_the_bar_still_matches():
    banana, melon = shopping.shop_line("Creme de banane", "1 oz"), shopping.shop_line("Midori", "1 oz")
    assert banana["name"] != melon["name"]
    assert banana["bar"] == melon["bar"] == ["Fruit Liqueur"]
    assert {"White Rum", "Dark Rum"} <= set(shopping.shop_line("Rum", "1 oz")["bar"])


def test_every_recipe_line_reaches_the_shopping_data():
    unclear = 0
    for drink in RAW:
        data = shopping.plan_data(drink)
        assert len(data["items"]) == len(drink["ingredients"]), drink["name"]
        for line in data["items"]:
            assert line["name"] and line["kind"], drink["name"]
            if line["unit"] == "unknown":
                unclear += 1
            elif line["unit"] != "as_needed":
                assert line["amount"] > 0, (drink["name"], line)
    assert unclear <= 5


@pytest.mark.parametrize("name, expected", [
    ("Negroni", (1, "serving")), ("Cranberry Punch", (21, "serving")), ("Jello shots", (30, "serving")),
    ("Irish Cream", (1, "batch")), ("Tia-Maria", (1, "batch")),
])
def test_recipe_yield(name, expected):
    assert shopping.recipe_yield(RECIPES[name]["preparation"]) == expected


# ---------- חיבור לחיפוש ול-API ----------
client = TestClient(app_module.app)
BAR = ["Gin", "Lemon Juice", "Sugar / Sugar Syrup", "Soda Water", "Bitters"]


def api(**body):
    response = client.post("/api/search", json={"limit": 60, **body})
    assert response.status_code == 200, response.text
    return response.json()


def test_defaults_are_plan_mode_and_any_familiarity():
    picks = {"ingredients": BAR, "flavors": {"sour": 7}}
    assert api(**picks) == api(**picks, mode="plan", familiarity="any")


@pytest.mark.parametrize("flavors", [{}, {"sour": 7}, {"strong": 0}])
def test_own_mode_never_needs_shopping(flavors):
    found = api(ingredients=BAR, flavors=flavors, mode="own")
    assert found["total"] == found["ready"]
    for drink in found["results"]:
        assert drink["ready"] and not drink["missing"]
        assert all(version["ready"] for version in drink["versions"].values())


def test_own_mode_finds_the_same_ready_drinks_as_plan_mode():
    own = {d["name"] for d in api(ingredients=BAR, mode="own")["results"]}
    assert own == {d["name"] for d in api(ingredients=BAR)["results"] if d["ready"]}
    assert "Gin Fizz" in own and "Negroni" not in own


def test_own_mode_explains_an_empty_result():
    assert "Tick what you have" in api(mode="own", flavors={"sour": 7})["notice"]
    nothing = api(ingredients=["Jelly Powder"], mode="own")
    assert nothing["total"] == 0 and "All that fit" in nothing["notice"]


@pytest.mark.parametrize("familiarity, tiers", [("known", {"Classic", "Popular"}), ("rare", {"Uncommon", "Rare Gem"})])
def test_familiarity_filter(familiarity, tiers):
    found = api(ingredients=["Gin"], familiarity=familiarity)
    assert found["total"] >= 5
    assert {d["popularity"] for d in found["results"]} <= tiers


def test_every_result_carries_what_the_page_needs():
    for drink in catalog.search(limit=1000)["results"]:
        for recipe in (drink, *drink["versions"].values()):
            assert recipe["popularity"] == drink["popularity"] and recipe["yield"] >= 1
            assert recipe["yield_unit"] in ("serving", "batch")
            assert all(item["shop"]["name"] for item in recipe["ingredients"])


def test_invalid_filters_are_refused():
    assert client.post("/api/search", json={"mode": "other"}).status_code == 422
    assert client.post("/api/search", json={"familiarity": "other"}).status_code == 422


def test_the_bartender_sees_the_same_filters(monkeypatch):
    seen = []

    def note(results, *_):
        seen.extend(results)
        yield "ok"
    monkeypatch.setattr(app_module.logic, "stream_bartender_note", note)
    body = {"ingredients": BAR, "mode": "own", "familiarity": "known"}
    assert client.post("/chat", json=body).status_code == 200
    assert [d["name"] for d in seen] == [d["name"] for d in api(**body)["results"]][:4]


def test_planner_script_is_served():
    response = client.get("/planner.js")
    assert response.status_code == 200 and "javascript" in response.headers["content-type"]


# ---------- planner.js ----------
needs_node = pytest.mark.skipif(shutil.which("node") is None, reason="Node.js is not installed")


def run_node(*args, **options):
    return subprocess.run(["node", *args], cwd=catalog.ROOT, capture_output=True, text=True, encoding="utf-8",
                          timeout=60, **options)


@needs_node
def test_planner_js():
    result = run_node("--test", "test_planner.js")
    assert result.returncode == 0, result.stdout + result.stderr


@needs_node
def test_the_whole_catalog_works_in_planner_js():
    """כל המתכונים האמיתיים עוברים שמירה, חיבור, עיגול והעתקה בלי ערכים שבורים"""
    plan = [{"name": d["name"], "version": "original", "servings": 3, **shopping.plan_data(d)} for d in RAW]
    script = """
        const P = require('./planner.js');
        const saved = JSON.parse(require('fs').readFileSync(0, 'utf8'));
        const { plan } = P.parse(P.serialize(saved));
        const text = P.buildText(plan, new Set(), {}, 'rounded') + P.buildText(plan, new Set(), {}, 'exact');
        const scaled = plan.flatMap(d => P.scaleRecipe(d, 8)).map(l => l.text).join();
        console.log(JSON.stringify({ kept: plan.length, bad: /NaN|undefined|Infinity|null/.test(text + scaled) }));
    """
    result = run_node("-e", script, input=json.dumps(plan))
    assert result.returncode == 0, result.stderr
    assert json.loads(result.stdout) == {"kept": len(RAW), "bad": False}


def test_ticking_another_bottle_never_hides_a_drink_you_can_make():
    bar = [*BAR, "Vodka", "Coffee Liqueur"]
    before = {d["name"] for d in api(ingredients=bar, mode="own", limit=60)["results"]}
    after = api(ingredients=[*bar, "Tequila"], mode="own", limit=60)["results"]
    assert before <= {d["name"] for d in after}


def test_empty_own_list_says_when_the_group_is_the_reason():
    bar = ["Vodka", "Coffee Liqueur", "Milk"]
    empty = [f for f in ("known", "rare") if not api(ingredients=bar, mode="own", familiarity=f)["total"]]
    assert empty and all("You can make" in api(ingredients=bar, mode="own", familiarity=f)["notice"] for f in empty)


@pytest.mark.parametrize("word, name", [("bacardi", "White Rum"), ("jameson", "Whiskey"), ("arak", "Anise Liqueur"), ("sprite", "Lemon-Lime Soda")])
def test_brands_lead_to_the_ingredient(word, name):
    items = [i for c in catalog.ingredient_menu() for i in c["items"]]
    assert name in [i["name"] for i in items if word in i["aliases"]]
    assert set(catalog.SEARCH_WORDS) <= {i["name"] for i in items}


def test_marshmallows_are_not_ice_and_optional_is_kept():
    assert shopping.shop_line("Marshmallows", "a few")["name"] == "Marshmallows"
    assert shopping.shop_line("Egg white (optional)", "1")["optional"]


def test_ready_everyday_version_with_the_ticked_spirit_comes_first():
    """הגרסה שמוצגת קובעת אם יש בה את האלכוהול שנבחר, ולא המתכון המקורי"""
    for drink in catalog.COCKTAILS:
        everyday = drink.get("_everyday")
        if not everyday or everyday["_spirits"] == drink["_spirits"] or not everyday["_spirits"]:
            continue
        found = catalog.search(ingredients=sorted(everyday["_needed"]), limit=500)["results"]
        place = next(i for i, d in enumerate(found) if d["name"] == drink["name"])
        assert all(d["ready"] for d in found[:place]), drink["name"]


def test_own_mode_does_not_credit_every_drink_to_the_spirit():
    assert catalog.search(ingredients=["Gin", "Lemon Juice", "Sugar / Sugar Syrup"], mode="own")["spirits"] == []


def test_undiluted_and_hot_drinks_are_not_watered_down():
    drinks = {d["name"]: d for d in catalog.COCKTAILS}
    assert drinks["Whisky Mac"]["abv"] > 28
    assert drinks["Gin Fizz"]["abv"] < 20


@pytest.mark.parametrize("name", ["Watermelon juice", "Chocolate syrup"])
def test_liquids_are_never_weighed(name):
    line = shopping.shop_line(name, "1 oz")
    assert (line["unit"], line["amount"]) == ("ml", 30)
