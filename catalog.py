# catalog.py
"""טוען את הקטלוג הממוזג (IBA + Kaggle) ומדרג קוקטיילים לפי מה שיש בבר ולפי הטעם הרצוי."""
import json
from collections import Counter
from pathlib import Path

import flavor_engine as fe
import popularity
import shopping
import substitutions

ROOT = Path(__file__).parent


# נמעכים לתוך המשקה גם כשהם רשומים כפרוסות או עלים, ולכן הם לא קישוט
_MUDDLED = {"Mint", "Fresh Herbs", "Fresh Ginger", "Hot Sauce / Chili", "Fresh Fruit", "Cucumber"}


def _is_decoration(measure, ingredient, ml):
    """פרוסת לימון על שפת הכוס: אפשר להכין את המשקה גם בלעדיה, אז היא לא נחשבת חסרה"""
    measure = measure.lower()
    return not ml and ("garnish" in measure
                       or "slice" in measure and ingredient.key not in _MUDDLED)


def _prepare(drink):
    """מחשב פעם אחת לכל מתכון את פרופיל הטעם ואת רשימת המרכיבים הדרושים"""
    parts, pours, needed, items = [], [], {}, []
    for item in drink["ingredients"]:
        ingredient, key, swap = fe.identify(item["name"]), None, None
        optional = "optional" in f"{item['name']} {item['measure']}".lower()
        name = fe.display_name(item["name"], ingredient)
        if ingredient:
            ml = fe.measure_to_ml(item["measure"], ingredient, item["name"])
            swap = substitutions.swap_name(item["name"], ingredient, item["measure"], ml)
            parts.append((ingredient, ml))
            instant = "instant" in item["measure"].lower()
            pours.append((ingredient, ml / 6 if instant else ml, instant))  # measure_to_ml מגדיל אבקה מרוכזת בשביל הטעם
            if instant and ingredient.key == "Coffee":
                name = "Instant Coffee"
            if not (ingredient.staple or optional or _is_decoration(item["measure"], ingredient, ml)):
                needed[ingredient.key] = ingredient
                key = ingredient.key
        if optional and "optional" not in name.lower():
            name += " (optional)"
        items.append({"measure": fe.recipe_amount(item["measure"], ingredient, item["name"]), "name": name, "key": key, "swap": swap})
    plan = shopping.plan_data(drink)
    for item, line in zip(items, plan["items"], strict=True):
        item["shop"] = line  # הכמות לרשימת הקניות ולחישוב לפי מספר מנות
        if line["unit"] in ("as_needed", "unknown"):
            line["text"] = item["measure"]  # אותו נוסח בכל מספר מנות
        if item["key"] is None and line["bar"] and line["kind"] not in ("staple", "ice"):
            line["optional"] = True  # קישוט: לא נספר כמצרך חסר, אז גם ברשימת הקניות הוא רשות
    profile, _ = fe.flavor_profile(parts)
    abv = fe.served_abv(pours, drink["preparation"], plan["yield_unit"] == "batch")
    steps, notes = fe.split_notes(fe.preparation_steps(fe.text_to_ml(fe.plain_text(drink["preparation"]))))
    # לפי המצרכים ולא לפי האחוז: גם כפית רום במשקה גדול היא אלכוהול, ולכן הדירוג שלה הוא לפחות 1
    alcohol_free = not any(ingredient.abv for ingredient, _ in parts)
    flavor = {axis: fe.rating(value) for axis, value in profile.items()}
    if not alcohol_free:
        flavor["strong"] = max(1, flavor["strong"])
    return {
        **drink, "ingredients": items, "preparation": steps, "notes": notes,
        "rare": sorted(needed.keys() & fe.SPECIAL),
        "yield": plan["yield"], "yield_unit": plan["yield_unit"],
        "flavor": flavor, "_taste": profile,
        "abv": abv, "alcohol_free": alcohol_free,
        "tags": fe.flavor_tags(profile), "family": substitutions.drink_family(needed, profile, abv), "_needed": needed,
        "_spirits": {key for key, ing in needed.items() if ing.category == fe.SPIRIT},
    }


def _with_versions(drink):
    """מתכון עם מצרך נדיר מקבל גם גרסה יומיומית, עם טעם שמחושב מחדש"""
    prepared = _prepare(drink)
    everyday = fe.everyday_version(drink["ingredients"], drink["preparation"])
    if everyday:
        prepared["_everyday"] = _prepare({**drink, "ingredients": everyday[0], "preparation": everyday[1]})
    return prepared


COCKTAILS = [_with_versions(d) for d in json.loads((ROOT / "cocktails.json").read_text(encoding="utf-8"))]


def _add_popularity(drinks):
    """הדירוג תלוי בשכיחות המצרכים בכל הקטלוג, ולכן הוא מחושב אחרי שכל המשקאות נטענו"""
    counts = Counter(key for drink in drinks for key in drink["_needed"])
    for drink in drinks:
        drink["popularity"] = popularity.tier(drink["name"], drink["_needed"], counts, len(drinks), fe.SPECIAL)
        if "_everyday" in drink:
            drink["_everyday"]["popularity"] = drink["popularity"]


_add_popularity(COCKTAILS)

_BY_NAME = {drink["name"]: drink for drink in COCKTAILS}


def recipe(name, version="original"):
    """מתכון אחד לפי שם וגרסה, או None כשאין כזה"""
    drink = _BY_NAME.get(name)
    if drink and version == "everyday":
        return drink.get("_everyday")
    return drink

# הערך הגבוה ביותר שקיים בכל ציר: אין טעם "להעניש" על משקה חמוץ ממה שיש בקטלוג
_MAX = {axis: max(d["_taste"][axis] for d in COCKTAILS) for axis in fe.AXES}


# שמות שאנשים מחפשים ולא מופיעים במתכונים: מותגים, סוגים ומילים נרדפות
SEARCH_WORDS = {
    "Vodka": "absolut, smirnoff, grey goose, finlandia, stolichnaya, stoli, belvedere, ketel one, wyborowa, van gogh",
    "Gin": "gordons, bombay sapphire, tanqueray, beefeater, hendricks, london dry, roku",
    "Whiskey": "whisky, bourbon, scotch, rye, jack daniels, jim beam, jameson, johnnie walker, makers mark, ballantines, chivas, "
               "bushmills, glenfiddich, wild turkey, southern comfort",
    "White Rum": "bacardi, havana club, light rum, silver rum, cachaca",
    "Dark Rum": "captain morgan, kraken, spiced rum, gold rum, aged rum, black rum, appleton, zacapa, diplomatico",
    "Brandy": "cognac, hennessy, remy martin, courvoisier, martell, armagnac, pisco, calvados, kirsch, stock 84",
    "Tequila": "jose cuervo, patron, don julio, mezcal, sierra, olmeca",
    "Orange Liqueur": "triple sec, cointreau, grand marnier, curacao",
    "Almond Liqueur": "amaretto, disaronno, frangelico, hazelnut liqueur",
    "Coffee Liqueur": "kahlua, tia maria",
    "Cream Liqueur": "baileys, irish cream, sheridans, amarula",
    "Anise Liqueur": "arak, ouzo, pernod, ricard, pastis, absinthe, sambuca, galliano",
    "Mint Liqueur": "creme de menthe", "Coconut Liqueur": "malibu", "Peach Liqueur": "peachtree, archers",
    "Fruit Liqueur": "midori, passoa, limoncello, banana liqueur, melon liqueur",
    "Berry Liqueur": "chambord, cassis, sloe gin", "Cherry Liqueur": "maraschino, luxardo, heering",
    "Sweet Vermouth": "martini rosso, cinzano rosso, red vermouth, carpano",
    "Dry Vermouth": "martini extra dry, white vermouth, noilly prat, lillet",
    "Sparkling Wine": "prosecco, champagne, cava", "Red Wine": "merlot, cabernet", "White Wine": "chardonnay, rose wine",
    "Beer": "lager, stout, guinness, corona, heineken, goldstar, cider",
    "Sugar / Sugar Syrup": "simple syrup, brown sugar, gomme, sweetener", "Fruit Syrup": "grenadine",
    "Almond Syrup": "orgeat", "Honey": "honey syrup, agave", "Yoghurt": "yogurt", "Fresh Fruit": "strawberry, blueberry, blackberry", "Coconut Cream": "coconut milk",
    "Soda Water": "sparkling water, club soda, seltzer", "Tonic Water": "schweppes", "Cola": "coke, coca cola, pepsi, diet coke",
    "Lemon-Lime Soda": "sprite, 7up, seven up", "Coffee": "espresso, nespresso", "Milk": "oat milk, soy milk, almond milk",
    "Bitters": "angostura, peychauds", "Fresh Herbs": "basil, rosemary, thyme, sage", "Hot Sauce / Chili": "tabasco, jalapeno, sriracha, chilli",
    "Egg": "egg white, eggs", "Warm Spices": "cinnamon, nutmeg, cloves, cardamom",
}

RARE_WORDS = {
    "Herbal Liqueur": "chartreuse, green chartreuse, yellow chartreuse, benedictine, drambuie, strega", "Bitter Herbal Liqueur": "fernet, fernet branca, cynar, amaro, jagermeister, averna",
    "Floral Liqueur": "st germain, elderflower liqueur, violette", "Dessert Wine": "sherry, port, muscat, fino, amontillado",
    "Cinnamon Liqueur": "goldschlager, fireball", "Spiced Syrup": "falernum, allspice dram",
}


def ingredient_menu():
    """
    המרכיבים לבחירה, לפי קבוצה, מהנפוץ לנדיר, בלי מה שאין לרוב האנשים בבית.
    aliases: שמות מותגים, כדי שחיפוש "cointreau" ימצא את "Orange Liqueur".
    """
    counts, categories, aliases = Counter(), {}, {key: set(words.split(", ")) for key, words in SEARCH_WORDS.items()}
    for drink in json.loads((ROOT / "cocktails.json").read_text(encoding="utf-8")):
        for item in drink["ingredients"]:
            aliases.setdefault(fe.identify(item["name"]).key, set()).add(item["name"].lower())
    categories.update({ingredient.key: ingredient.category for _, ingredient in fe._COMPILED})
    for drink in COCKTAILS:
        needed = drink["_needed"].keys() | drink.get("_everyday", {"_needed": {}})["_needed"].keys()
        for generic, kinds in fe._ACCEPTS.items():  # "Rum" סתם נספר לרום לבן וגם לכהה
            if generic in needed:
                needed |= kinds
        counts.update(needed - fe.SPECIAL - fe._ACCEPTS.keys())
    return [
        {"category": category,
         "items": [{"name": k, "count": n, "aliases": sorted(aliases.get(k, ()))} for k, n in counts.most_common() if categories[k] == category]}
        for category in fe.CATEGORY_WEIGHT
    ]


def rare_ingredients():
    """מה שאין לרוב האנשים: לא מוצג בתפריט, אבל מי שיש לו שרטרז או שרי מוצא אותם בחיפוש"""
    names = {}
    for drink in COCKTAILS:
        for item in drink["ingredients"]:
            if item["key"] in fe.SPECIAL:
                names.setdefault(item["key"], set()).add(item["name"].lower())
    categories = {ingredient.key: ingredient.category for _, ingredient in fe._COMPILED}
    return [{"name": key, "category": categories[key], "aliases": sorted(names[key] | set(RARE_WORDS.get(key, "").split(", ")) - {""})} for key in sorted(names)]


def _match(drink, owned):
    """אחוז ההתאמה: משקל המרכיבים שיש למשתמש מתוך משקל כל מה שהמתכון דורש"""
    have = total = 0
    missing = []
    for key, ingredient in drink["_needed"].items():
        weight = fe.CATEGORY_WEIGHT[ingredient.category]
        total += weight
        if fe.has_ingredient(key, owned):
            have += weight
        else:
            missing.append(key)
    return round(100 * have / total) if total else 0, missing


# כמה שוקלים המצרכים בציון הסופי, לפי הדגש שהמשתמש בחר (השאר הוא הטעם)
FOCUS = {"balanced": 0.5, "ingredients": 0.8, "taste": 0.2}
MAX_TO_ADD = 3  # לא מציעים משקה שדורש להוסיף יותר מזה, אלא אם אין מספיק אחרים
PAGE = 5
RARE_PENALTY = 12  # נקודות שיורדות על כל מצרך שאין לרוב האנשים בבית


def _ease(match, missing):
    """0-100: כמה קל להכין עם מה שיש. כל מרכיב שצריך להוסיף מוריד הרבה."""
    return 0.8 * max(0, 100 - 22 * len(missing)) + 0.2 * match


def _limit_additions(found):
    """מסנן משקאות שדורשים הרבה תוספות, ומרחיב את הגבול רק כשיש פחות מחמישה"""
    for limit in range(MAX_TO_ADD, 20):
        kept = [d for d in found if len(d["missing"]) <= limit]
        if len(kept) >= min(PAGE, len(found)):
            return kept
    return found


# מצרכים שיש בהם אלכוהול. לא שימושיים למי שביקש משקה בלי אלכוהול
_ALCOHOLIC = {ingredient.key for _, ingredient in fe._COMPILED if ingredient.abv}
_KNOWN = {ingredient.key for _, ingredient in fe._COMPILED}


def known_ingredients(names):
    """רק השמות שקיימים בתפריט, בלי כל טקסט אחר שנשלח לשרת"""
    return sorted(set(names) & _KNOWN)


def _names(keys):
    keys = sorted(keys)
    return keys[0] if len(keys) == 1 else f"{', '.join(keys[:-1])} and {keys[-1]}"


def _notice(ignored, owned, using, filled, left_out=0):
    """משפט אחד או שניים שמסבירים למשתמש למה מופיעים משקאות שלא לפי כל מה שסימן"""
    parts = []
    if ignored:
        parts.append(f"Alcohol-free drinks can't include {_names(ignored)}, so we left that out.")
    if filled:
        who = _names(owned) if len(owned) == 1 else "your ingredients"
        parts.append(f"No cocktail here fits {who}, so these are the closest ideas." if not using else
                     f"{'Only' if not left_out else 'The first'} {using} {'here ' if not left_out else ''}"
                     f"{'uses' if using == 1 else 'use'} {who}. After that come the closest ideas.")
    if left_out:
        parts.append(f"We left out {left_out}{' more' if filled and using else ''} that {'needs' if left_out == 1 else 'need'} "
                     "many more ingredients. Tick more to see them.")
    return " ".join(parts)


_FAME_ORDER = {popularity.CLASSIC: 0, popularity.POPULAR: 1}
FAMILIARITY = {
    "any": {popularity.CLASSIC, popularity.POPULAR, popularity.UNCOMMON, popularity.RARE_GEM},
    "known": {popularity.CLASSIC, popularity.POPULAR},
    "rare": {popularity.UNCOMMON, popularity.RARE_GEM},
}


def _own_notice(owned, total, hidden):
    """במצב "מה שיש לי" לא משלימים לחמישה, אז מסבירים למה יש מעט"""
    if not owned:
        return "Tick what you have at home to see what you can make."
    if not total and hidden:
        return f"You can make {hidden} with what you ticked, but {'it is' if hidden == 1 else 'they are'} not in the group you chose."
    if not total:
        return "Nothing here can be made with only what you ticked. Tick more, or switch to “All that fit”."
    return ""


# סידור התוצאות לפי בקשת המשתמש. מספר המצרכים הוא מה שכתוב בכרטיס, ובשוויון נשמר סדר ההתאמה
SORTS = {
    "match": None,
    "fewest": lambda d: len(d["ingredients"]),
    "most": lambda d: -len(d["ingredients"]),
    "closest": lambda d: -(d["fit"] or 0),
    "farthest": lambda d: d["fit"] or 0,
}


def search(ingredients=(), flavors=None, offset=0, limit=PAGE, focus="balanced", mode="plan", familiarity="any", sort="match"):
    """
    ingredients: שמות מרכיבים מהתפריט. flavors: {ציר: 0-10}, רק הטעמים שהמשתמש קבע (strong: 0 = בלי אלכוהול).
    focus: "balanced" (חצי-חצי), "ingredients" או "taste". משפיע רק כשנבחרו גם מצרכים וגם טעמים.
    mode: "plan" מציע גם משקאות שחסר להם משהו. "own" מחזיר רק מה שאפשר להכין עכשיו, גם אם זה פחות מחמישה.
    familiarity: "any", "known" (מוכרים) או "rare" (פחות מוכרים), לפי popularity.py.
    sort: מפתח מ-SORTS. משנה רק את הסדר, לא אילו משקאות מופיעים. ה-"extra" תמיד נשארים אחרונים.
    מצרך נדיר לא פוסל משקה אלא מוריד לו ציון, ולמשקה כזה יש גם גרסה יומיומית ב-"versions".
    מחזיר {"total", "ready", "notice", "spirits", "results"}, מהמתאים ביותר ומטה.
    כל בחירה מחזירה לפחות חמישה משקאות: כשאין מספיק, מוסיפים בסוף את הקרובים ביותר ("extra").
    """
    targets = flavors or {}
    dry = targets.get("strong") == 0
    known = set(ingredients) & _KNOWN
    if ingredients and not known:
        return {"total": 0, "ready": 0, "spirits": [], "notice": "", "results": []}
    ignored = known & _ALCOHOLIC if dry else set()
    owned = known - ignored
    spirits = {i.key for _, i in fe._COMPILED if i.category == fe.SPIRIT} & owned
    reachable = {axis: min(value, _MAX[axis]) for axis, value in targets.items()}

    def fits(drink):
        """סינון קשיח: משקה הבסיס שנבחר, ובקשה מפורשת למשקה בלי אלכוהול"""
        if dry and not drink["alcohol_free"]:
            return False
        # "מה שאפשר להכין עכשיו" מראה כל מה שאפשר: סימון של עוד בקבוק לא יכול להסתיר משקאות
        return mode == "own" or not spirits or any(fe.has_ingredient(s, spirits) for s in drink["_spirits"])

    def rate(drink):
        """מדרג גרסה אחת של משקה"""
        match, missing = _match(drink, owned)
        fit = fe.flavor_fit(drink["_taste"], reachable)
        if owned and targets:
            score = FOCUS[focus] * _ease(match, missing) + (1 - FOCUS[focus]) * fit
        else:
            score = _ease(match, missing) if owned else (fit or 0)
        score = max(0, score - RARE_PENALTY * len(set(drink["rare"]) - owned))
        return {
            **{k: v for k, v in drink.items() if not k.startswith("_")},
            "match": match if owned else None, "fit": fit,
            "missing": missing if owned else [], "needed_count": len(drink["_needed"]),
            "ready": bool(owned) and not missing, "extra": bool(owned) and match == 0,
            "score": round(score), "_exact": score,
        }

    found, hidden = [], 0  # hidden: אפשר להכין, אבל לא בקבוצת "מפורסם או נדיר" שנבחרה
    for drink in COCKTAILS:
        recipes = {"original": drink}
        if "_everyday" in drink:
            recipes["everyday"] = drink["_everyday"]
        versions = {name: rate(recipe) for name, recipe in recipes.items() if fits(recipe)}
        if mode == "own":
            versions = {name: version for name, version in versions.items() if version["ready"]}
        if not versions:
            continue
        if drink["popularity"] not in FAMILIARITY[familiarity]:
            hidden += 1
            continue
        # הגרסה שמתאימה יותר קובעת את הדירוג ומוצגת ראשונה, והשנייה זמינה בלחיצה
        shown = max(versions, key=lambda name: (not versions[name]["extra"], versions[name]["_exact"]))
        found.append({**versions[shown], "version": shown, "versions": versions if "_everyday" in drink else {},
                      "original_rare": drink["rare"],
                      "_chosen": any(fe.has_ingredient(s, spirits) for s in recipes[shown]["_spirits"])})

    # שוט של משקה אחד הוא לא קוקטייל, אז הוא תמיד אחרי האחרים.
    # בשוויון: טעם קרוב יותר, פחות תוספות, משקה מוכר יותר, ואז מתכון פשוט יותר
    # ובמצב "מה שיש לי" קודם מה שמכיל את סוג האלכוהול שנבחר
    found.sort(key=lambda d: (not d["_chosen"], d["needed_count"] < 2, -d["_exact"], -(d["fit"] or 0), len(d["missing"]),
                              _FAME_ORDER.get(d["popularity"], 2), d["needed_count"], d["source"] != "IBA", d["name"]))
    using, extra = [d for d in found if not d["extra"]], [d for d in found if d["extra"]]
    left_out = 0
    if owned:
        fitting, using = len(using), _limit_additions(using)
        left_out = fitting - len(using)
    if not dry:  # משקאות בלי אלכוהול יש מעט, אז שם מציעים את כולם
        extra = extra[:max(0, PAGE - len(using))]
    if SORTS[sort]:
        using.sort(key=SORTS[sort])
        extra.sort(key=SORTS[sort])
    found = using + extra
    for drink in found:
        for version in (drink, *drink["versions"].values()):
            version.pop("_exact", None)
        del drink["_chosen"]
    notice = _notice(ignored, owned, len(using), bool(extra), left_out)
    if mode == "own":
        notice = " ".join(filter(None, [notice, _own_notice(owned, len(found), hidden)]))
    return {
        "total": len(found), "ready": sum(d["ready"] for d in found), "spirits": [] if mode == "own" else sorted(spirits),  # במצב הזה מופיע כל מה שאפשר להכין, גם בלי האלכוהול שנבחר
        "notice": notice, "results": found[offset:offset + limit],
    }
