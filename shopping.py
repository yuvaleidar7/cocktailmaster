# shopping.py
"""
הופך כל שורה במתכון לכמות שאפשר לחבר עם שורות ממתכונים אחרים, בשביל רשימת הקניות.

לכל שורה: name (מה קונים), bar (אילו מצרכים בבר נחשבים כאילו כבר יש), kind (איך מעגלים, ראו planner.js),
unit ו-amount, approx (הכמות היא הערכה), text (הכמות כפי שנכתבה במתכון) ו-piece_ml (כמה מ"ל יוצא מיחידה אחת).
hint: תחליף שכתוב בשם ("or plain"), ו-optional: אפשר לוותר. whole: כמה יחידות שלמות לקחת, כשלא מודדים.
נפחים תמיד במ"ל. מה שסופרים נשאר ביחידה שלו. שורה שלא הובנה מקבלת unit "unknown" ולא נעלמת.
"""
import re

import flavor_engine as fe

_CITRUS = {"Lemon Juice": "Lemon", "Lime Juice": "Lime", "Orange Juice": "Orange", "Grapefruit Juice": "Grapefruit"}
_WINES = {"Sparkling Wine", "Red Wine", "White Wine", "Dessert Wine", "Ginger Wine"}
_KINDS = {
    "Beer": "beer", "Bitters": "bitters", "Egg": "egg", "Mint": "herb", "Fresh Herbs": "herb", "Wormwood": "herb",
    "Ice": "ice", "Water": "staple", "Salt": "staple", "Black Pepper": "staple", "Cream": "cream",
    "Ice Cream": "tub", "Coffee": "pack", "Tea": "pack", "Jelly Powder": "pack", "Warm Spices": "spice", "Butter": "pack",
    "Fresh Fruit": "fruit", "Passion Fruit": "fruit", "Cucumber": "fruit", "Fresh Ginger": "root",
    "Olive": "jar", "Cherry": "jar", "Vanilla": "sauce", "Hot Sauce / Chili": "sauce",
    "Worcestershire or Soy Sauce": "sauce", "Orange Flower Water": "sauce",
}
_BY_CATEGORY = {fe.SPIRIT: "spirit", fe.LIQUEUR: "liqueur", fe.SWEET: "syrup", fe.JUICE: "mixer", fe.EXTRA: "pack"}
_SAME_NAME = {
    "whipping cream": "Heavy cream", "ginger": "Fresh ginger", "cinnamon stick": "Cinnamon sticks",
    "olive": "Olives", "pineapple chunks": "Pineapple", "egg white": "Egg", "egg yolk": "Egg",
}

# יחידות שסופרים, לפי הסדר: "1 twist of lemon peel" הוא קליפה ולא חתיכה
_COUNT_UNITS = [
    (r"dash", "dash"), (r"drops?\b", "drop"), (r"pinch", "pinch"), (r"lea(?:f|ves)\b", "leaf"), (r"sprig", "sprig"),
    (r"slice", "slice"), (r"wedge", "wedge"), (r"twist|strip|peel", "peel"), (r"sticks?\b", "stick"),
    (r"pods?\b", "pod"), (r"chunk", "chunk"), (r"packages?\b", "package"),
]
_SOLID_UNITS = {"slice", "wedge", "peel", "stick", "pod", "chunk"}
_SOLID_KINDS = {"citrus", "fruit", "berry", "root", "pack", "spice", "herb", "jar"}
_AS_NEEDED = re.compile(r"garnish|\brim\b|to taste|if needed|\bover\b|\badd\b|a few|a little|coarse|crushed|ground|cubes|optional", re.I)
_DESCRIBES = re.compile(r"^(?:fresh|strong|cold|black|chilled|hot|boiling|float|turkish|fill|top|up|it|with|to|of|a|"
                        r"splash|bacardi|apple|mikey|large|bottle|glass|full|\s)+$", re.I)


def _quantity(low):
    """המספר שבתחילת הכמות. טווח ("5-6") הוא הממוצע, "few" הוא 3, ובלי מספר זו יחידה אחת"""
    match = fe._QTY.search(low)
    if match:
        amount = fe._number(match.group(1))
        if match.group(2):
            amount = (amount + fe._number(match.group(2))) / 2
        return amount
    if "few" in low:
        return 3.0
    return 1.0


def _fruit_of(name, ingredient):
    """"Lemon", "Lemon juice" ו-"Lemon peel" נקנים כולם כלימון. תערובת מוכנה או משקה לא."""
    if ingredient.key in _CITRUS and not ingredient.show:
        return ingredient.key
    if ingredient.key == "Citrus Peel":
        for key, fruit in _CITRUS.items():
            if re.search(rf"\b{fruit}", name, re.I):
                return key
    return None


def shop_name(name, ingredient):
    """השם ברשימת הקניות: מדויק יותר מהשם בבר ("Banana liqueur" ולא "Fruit Liqueur"), ואחיד בין מתכונים"""
    if ingredient is None:
        clean = name.strip()
        return clean[:1].upper() + clean[1:]
    fruit = _fruit_of(name, ingredient)
    if fruit:
        return _CITRUS[fruit]
    if ingredient.key in ("Mint", "Ice", "Water"):
        return ingredient.key
    if ingredient.key == "Cherry":
        return "Cocktail cherries"
    shown = re.sub(r"\s*\(.*?\)", "", fe.display_name(name, ingredient)).strip().lower()
    if shown in _SAME_NAME:
        return _SAME_NAME[shown]
    return shown[:1].upper() + shown[1:]


def _kind(name, ingredient):
    if ingredient is None:
        return "other"
    if _fruit_of(name, ingredient):
        return "citrus"
    if ingredient.key in _WINES:
        return "wine"
    if ingredient.show == "Chili Pepper":
        return "fruit"
    if ingredient.key in ("Fresh Fruit", "Passion Fruit") and re.search(r"juice|puree|nectar", name, re.I):
        return "mixer"
    if re.search(r"berries|berry|grapes", name, re.I) and ingredient.key == "Fresh Fruit":
        return "berry"
    if ingredient.key in ("Pineapple Juice", "Apple Juice") and not re.search(r"juice|tea", name, re.I):
        return "fruit"
    if ingredient.show == "Sugar":
        return "pack"
    if ingredient.key == "Chocolate" and not re.search(r"syrup|sauce", name, re.I):
        return "pack"
    return _KINDS.get(ingredient.key, _BY_CATEGORY[ingredient.category])


def _amount(name, measure, ingredient, kind):
    """(יחידה, כמות, האם זו הערכה)"""
    text = fe._ascii_fractions(measure or "").strip(" ,")
    low = text.lower()
    has_number = bool(fe._QTY.search(low))

    if ingredient is None:
        # מצרך לא מוכר: מאמינים רק לנפח שנכתב במפורש
        for rx, ml in fe._UNITS[:4]:
            if has_number and rx.search(low):
                return "ml", _quantity(low) * ml, False
        return "unknown", 0, True
    if ingredient.key == "Ice":
        return "as_needed", 0, True

    # אותו כלל כמו ב-flavor_engine: סירופ שוקולד ומיץ אבטיח הם נוזלים
    solid = ingredient.key in ("Chocolate", "Fresh Fruit") and not re.search(r"syrup|juice", name, re.I) or "instant" in low
    weight = re.search(rf"({fe._NUM})\s*(gr|lb|oz)\b", low)
    if weight and (weight.group(2) != "oz" or solid):
        return "g", fe._number(weight.group(1)) * {"gr": 1, "lb": 450, "oz": 28}[weight.group(2)], False

    volume = fe._VOLUME.search(low) or re.search(r"\d(?:ml|cl|oz)\b", low)
    if not volume:
        if re.search(r"\bin wedges", low):  # "1, in wedges" הוא פרי שלם
            return "ml", _quantity(low) * ingredient.piece_ml, True
        for rx, unit in _COUNT_UNITS:
            if re.search(rx, low):
                # "slice" של קולה או "pods" של שמנת: אין יחידה כזאת, אז לא מנחשים
                if unit in _SOLID_UNITS and kind not in _SOLID_KINDS:
                    return "unknown", 0, True
                return unit, _quantity(low), not has_number
        if ingredient.key in ("Mint", "Fresh Herbs", "Wormwood") and has_number:
            if re.search(r"lea(?:f|ves)", name, re.I):
                return "leaf", _quantity(low), False
            return "sprig", _quantity(low), False
        if ingredient.key == "Citrus Peel":
            return "peel", _quantity(low), not has_number
        if ingredient.key == "Pineapple Juice" and kind == "fruit" and has_number:
            return "chunk", _quantity(low), True
        if "juice of" not in low and has_number and (
                kind in ("egg", "fruit", "berry", "root", "jar", "pack", "spice", "staple")
                and ingredient.show != "Sugar" and ingredient.key not in ("Coffee", "Tea", "Water")
                or "garnish" in low and kind == "citrus"):
            return "piece", _quantity(low), False
        if not has_number and _AS_NEEDED.search(low):
            return "as_needed", 0, True
        if low and not has_number and not _DESCRIBES.match(low) and not re.search(r"splash|top|fill|juice of", low):
            return "unknown", 0, True
        if not low and ingredient.key not in ("Coffee", "Tea") and (
                ingredient.staple or ingredient.category == fe.EXTRA or kind == "pack"):
            return "as_needed", 0, True

    ml = fe.measure_to_ml(text, ingredient, name)
    if ingredient.staple and ingredient.key != "Water":  # הפונקציה מחזירה 0 למלח ולפלפל, גם כשכתובה כפית
        ml = 0.0
        for rx, size in fe._UNITS:
            if rx.search(low):
                ml = _quantity(low) * size
                break
    if "instant" in low:
        ml /= 6  # measure_to_ml מגדיל אבקה מרוכזת לצורך הטעם, אבל קונים את האבקה עצמה
    if not ml:
        if not low:
            return "as_needed", 0, True
        return "unknown", 0, True
    approx = fe.recipe_amount(measure, ingredient, name).startswith("about")
    if kind == "egg":
        return "piece", ml / ingredient.piece_ml, approx
    if ingredient.show == "Sugar":
        return "g", ml * ingredient.sugar, approx  # .85 גרם במ"ל
    if ingredient.key in ("Warm Spices", "Salt", "Black Pepper") or "instant" in low:
        return "tsp", ml / 5, approx
    return "ml", ml, approx


def line_text(measure):
    return (measure or "").lower()


def _whole(name, measure, kind, unit):
    """כמה פירות שלמים (או קוביות סוכר) לקחת, כשהמתכון סופר ולא מודד. 0 = מודדים. הקנייה עדיין לפי unit ו-amount."""
    low = fe._ascii_fractions(measure or "").strip(" ,").lower()
    counted = re.fullmatch(rf"({fe._NUM})(?:,? in wedges)?", low)
    if not counted:
        return 0
    if re.search(r"sugar cube", name, re.I) or kind == "citrus" and unit == "ml" and "juice" not in name.lower():
        return round(fe._number(counted[1]), 2)
    return 0


def shop_line(name, measure):
    """שורה אחת במתכון, מוכנה לחיבור"""
    ingredient = fe.identify(name)
    kind = _kind(name, ingredient)
    unit, amount, approx = _amount(name, measure, ingredient, kind)
    name_to_buy = shop_name(name, ingredient)
    if ingredient and ingredient.key == "Warm Spices":
        if name_to_buy == "Cinnamon" and unit == "stick":
            name_to_buy = "Cinnamon sticks"
        elif name_to_buy == "Cinnamon sticks" and unit == "piece":
            unit = "stick"
        elif name_to_buy == "Cardamom" and unit == "piece":
            unit = "pod"
    if kind == "egg" and unit == "piece":
        # חלמון וחלבון נספרים בנפרד, כי שניהם באים מאותה ביצה
        part = re.search(r"yolk|white", name, re.I)
        if part:
            unit = part[0].lower()
    hint = re.search(r"\((or .*?)\)", fe.display_name(name, ingredient)) if ingredient else None
    bar, piece_ml = [], 0
    if ingredient:
        key = _fruit_of(name, ingredient) or ingredient.key
        bar = sorted({key} | fe._ACCEPTS.get(key, set()))
        piece_ml = ingredient.piece_ml
        if ingredient.key == "Citrus Peel" and kind == "citrus":
            piece_ml = fe.identify(name_to_buy).piece_ml
    volume_ml = 0  # סוכר קונים בגרמים, אבל במתכון מודדים אותו בכפית
    if unit == "g" and ingredient.show == "Sugar" and not re.search(r"\bgr\b|\blb\b", line_text(measure)):
        volume_ml = round(amount / ingredient.sugar, 2)
    return {"name": name_to_buy, "bar": bar, "kind": kind, "unit": unit,
            "amount": round(amount, 2), "approx": approx, "text": (measure or "").strip(), "piece_ml": piece_ml,
            "volume_ml": volume_ml, "whole": _whole(name, measure, kind, unit), "hint": hint[1] if hint else "",
            "optional": "optional" in f"{name} {measure or ''}".lower()}


_MAKES = re.compile(r"\b(?:makes|serves)\s+(?:about\s+)?(\d+)\s*(?:small\s+)?(?:servings?|shots?|people|drinks?|\b(?=[.,]|$))", re.I)
_LIQUEUR_BATCH = re.compile(r"\bmakes\b[^.]*\bof liqueur\b", re.I)


def recipe_yield(preparation):
    """(כמה מנות יוצאות, "serving" או "batch"). ליקר ביתי נספר לפי הכנה שלמה, כי אין לו מספר מנות."""
    if _LIQUEUR_BATCH.search(preparation):
        return 1, "batch"
    match = _MAKES.search(preparation)
    if match and int(match.group(1)) > 0:
        return int(match.group(1)), "serving"
    return 1, "serving"


def plan_data(drink):
    """כל מה שהתכנון צריך לדעת על מתכון, לפי הנתונים המקוריים ב-cocktails.json"""
    servings, unit = recipe_yield(drink["preparation"])
    return {"yield": servings, "yield_unit": unit,
            "items": [shop_line(item["name"], item["measure"]) for item in drink["ingredients"]]}
