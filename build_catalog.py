# build_catalog.py
"""
בונה את cocktails.json, הקטלוג שהאפליקציה טוענת, מכמה מקורות:
  1. iba_cocktails_flavors_en.csv  - המתכונים הרשמיים של IBA (גוברים בכפילות)
  2. kaggle_cocktails.csv          - https://www.kaggle.com/datasets/aadyasingh55/cocktails (Apache 2.0)
  3. kaggle_cocktails_photos.csv   - עוד משקאות עם תמונות ברורות, שנבחרו ידנית מתוך
                                     https://www.kaggle.com/datasets/filipkin/cocktails-and-ingredients-dataset (MIT)
  4. home_recipes.json             - מתכונים ביתיים שלנו, לשילובי טעם שלא היה להם משקה מתאים

קובצי המקור לא משתנים. תיקונים למתכון מסוים רשומים ב-catalog_fixes.json, וכללים שחלים על כולם
(קישוט פרי, איחוד שורות כפולות, מספר מנות) נמצאים בפונקציה tidy.
תמונות של מאגרי Kaggle נשמרות מקומית ב-cocktail_images, כדי שהאפליקציה לא תהיה תלויה באתר חיצוני.
הרצה:  python build_catalog.py     (דורש pillow, רק לבנייה)
"""
import ast
import csv
import io
import json
import re
import time
import unicodedata
import urllib.request
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import flavor_engine as fe

ROOT = Path(__file__).parent
IMAGES = ROOT / "cocktail_images"

# אותו משקה בשם מעט שונה בשני המאגרים
SAME_DRINK = {
    "thelastword": "lastword", "darkandstormy": "darknstormy", "ramosginfizz": "ramosfizz",
    "tuxedococktail": "tuxedo", "pornstarmartini": "pornstarmartini", "vodkaandtonic": "vodkatonic",
    "longislandtea": "longislandicedtea", "cubalibra": "cubalibre",
    "corpsereviver": "corpsereviver2", "martinez2": "martinez", "martini": "drymartini",
    "lemondrop": "lemondropmartini", "aperolspritz": "spritz",
}


def slug(name):
    ascii_name = unicodedata.normalize("NFKD", name.lower()).encode("ascii", "ignore").decode()
    return re.sub(r"[^a-z0-9]", "", ascii_name)


# ---------- IBA: שורת טקסט אחת -> רשימת מרכיבים ----------
_AMOUNT = (
    r"(?:\d+(?:\.\d+)?\s*ml\b(?: of)?"
    r"|(?:Few|A|\d+(?:/\d+)?)\s*(?:dash(?:es)?|drops?|splash|pinch)\b(?: of)?"
    r"|(?:Splash|Dash)\b(?: of)?"
    r"|\d+(?:/\d+)?\s*(?:Bar Spoons?|Tablespoons?|Teaspoons?|tsp)\b(?: of)?"
    r"|\d+(?:(?:/|-| to )\d+)?\s*pcs?\b"
    r"|2-3 quarter size sliced|2 thin Slices|1/2(?=\s+(?:Orange|Lemon) Wheel)"
    r"|(?:Fill up|Top up|Top)(?: with)?\b"
    r"|(?:90|30)(?= Fresh)|5/6(?= Mint)|4(?= fresh Mint)"
    r"|1(?= (?:Lime cut|strong|Raw|Sugar cube)))"
)
_SPLIT = re.compile(rf"(?<![\d/.\-])(?<!\d )(?<!\bA )(?<!Few )(?<! to )(?={_AMOUNT})", re.I)


def parse_iba(blob):
    text = re.sub(r"\s+", " ", unicodedata.normalize("NFC", blob).replace("\xa0", " ")).strip()
    text = text.replace("Elizabeth15", "Elizabeth 15")
    # פריטים בלי כמות שנדבקו לסוף המרכיב הקודם
    text = re.sub(r"(Sugar|Extract) Soda Water$", r"\1, Soda Water", text)
    text = text.replace("Sauce Tabasco", "Sauce, Tabasco")
    items = []
    for chunk in text.split(", "):
        for piece in _SPLIT.split(chunk):
            piece = piece.strip(" ,")
            if not piece:
                continue
            match = re.match(rf"({_AMOUNT})\s*(.*)", piece, re.I)
            measure, name = (match.group(1), match.group(2)) if match else ("", piece)
            if measure in ("90", "30"):  # במקור נשמטה היחידה
                measure += " ml"
            items.append({"measure": measure.strip(), "name": name.strip(" *")})
    return items


def load_iba():
    with open(ROOT / "iba_cocktails_flavors_en.csv", encoding="utf-8-sig") as f:
        for row in csv.DictReader(f):
            yield {
                "name": row["Cocktail Name"], "source": "IBA", "glass": "",
                "ingredients": parse_iba(row["Ingredients"]),
                "preparation": row["Preparation"].strip(),
                "image": re.split(r"[\\/]", row["Image_Path"])[-1],
            }


# ---------- Kaggle ----------
def load_kaggle(filename):
    with open(ROOT / filename, encoding="utf-8-sig") as f:
        for row in csv.DictReader(f):
            names = ast.literal_eval(row["ingredients"])
            measures = ast.literal_eval(row["ingredientMeasures"])
            items = [
                {"measure": "" if m in (None, "None") else re.sub(r"\s+", " ", m).strip(" ,"), "name": n.strip()}
                for n, m in zip(names, measures) if n and n.strip()
            ]
            yield {
                "name": row["name"], "source": "TheCocktailDB", "glass": row["glassType"].capitalize(),
                "ingredients": items,
                "preparation": re.sub(r"\s+", " ", row["instructions"]).strip(),
                "image": f"db_{slug(row['name'])}.webp", "image_url": row["drinkThumbnail"],
            }


# תמונות שבהן הכוס קטנה או מוקפת בבקבוקים: (מרכז אופקי, מרכז אנכי, גודל החיתוך) כחלק מהתמונה
ZOOM = {
    "bahamamama": (0.24, 0.76, 0.48),
    "cornnoil": (0.4, 0.76, 0.48),
    "empelloncocinasfatwashedmezcal": (0.5, 0.68, 0.5),
    "oatmealcookie": (0.5, 0.66, 0.42),
    "havanacocktail": (0.47, 0.64, 0.6),
    "orangeoasis": (0.63, 0.52, 0.55),
    "snowday": (0.5, 0.7, 0.55),
    "boxcar": (0.55, 0.62, 0.62),
    "boomerang": (0.45, 0.52, 0.8),
    "frenchnegroni": (0.4, 0.6, 0.78),
    "ginsour": (0.5, 0.5, 0.62),
    "flaminglamborghini": (0.5, 0.52, 0.66),
    "highlandflingcocktail": (0.45, 0.58, 0.72),
    "quarterdeckcocktail": (0.7, 0.5, 0.66),
    "imperialcocktail": (0.35, 0.6, 0.72),
    "vodkarussian": (0.6, 0.55, 0.75),
    "tequilasurprise": (0.62, 0.65, 0.55),
    "thephilosopher": (0.34, 0.6, 0.8),
    "zimablaster": (0.62, 0.58, 0.68),
    "allegheny": (0.73, 0.55, 0.56),
    "afternoon": (0.55, 0.68, 0.64),
    "yellowbird": (0.55, 0.45, 0.85),
    "kiwimartini": (0.58, 0.7, 0.6),
    "screwdriver": (0.5, 0.48, 0.8),
    "sharkattack": (0.42, 0.56, 0.82),
    "whiskymac": (0.5, 0.52, 0.75),
    "bumblebee": (0.55, 0.68, 0.68),
    "bubblegum": (0.5, 0.55, 0.75),
    "creamsoda": (0.52, 0.6, 0.75),
    "happyskipper": (0.52, 0.6, 0.75),
    "rosemaryblue": (0.5, 0.48, 0.88),
    "funkandsoul": (0.38, 0.66, 0.72),
    "longvodka": (0.47, 0.52, 0.85),
    "thegalah": (0.45, 0.52, 0.8),
    "kamikaze": (0.5, 0.55, 0.82),
    "koolfirstaid": (0.7, 0.68, 0.66),
    "zorbatini": (0.45, 0.54, 0.8),
    "waikikibeachcomber": (0.5, 0.56, 0.78),
    "mangomojito": (0.45, 0.64, 0.7),
    "zimadorizinger": (0.62, 0.66, 0.68),
    "peguclub": (0.5, 0.5, 0.78),
    "quickfk": (0.52, 0.52, 0.88),
}


def zoom_to_glass(picture, name):
    if slug(name) not in ZOOM:
        return picture
    x, y, size = ZOOM[slug(name)]
    side = round(size * min(picture.size))
    left = min(max(round(x * picture.width - side / 2), 0), picture.width - side)
    top = min(max(round(y * picture.height - side / 2), 0), picture.height - side)
    return picture.crop((left, top, left + side, top + side))


def fetch_image(drink):
    from PIL import Image
    target = IMAGES / drink["image"]
    if target.exists():
        return None
    for attempt in range(3):
        try:
            with urllib.request.urlopen(drink["image_url"], timeout=30) as response:
                picture = Image.open(io.BytesIO(response.read())).convert("RGB")
            zoom_to_glass(picture, drink["name"]).save(target, "WEBP", quality=82)
            return None
        except Exception as error:
            problem = f"{drink['name']}: {error}"
            time.sleep(1 + attempt)
    return problem


# משקאות שלא נכנסים לקטלוג, ולמה. לתמונות אין תחליף מתאים.
DROPPED = {
    "limonacorona": "photo does not show the drink",
    "addison": "photo is unclear",
    "redsnapper": "photo is unclear",
    "thriller": "photo is unclear",
    "zambeer": "photo is unclear",
    "zinger": "photo is unclear",
    "royalbitch": "photo is unclear",
    "bumblebee": "photo is unclear",
    "bigred": "photo is unclear",
    "herbalflame": "photo is unclear",
    "empelloncocinasfatwashedmezcal": "photo is unclear",
    "brigadier": "photo is unclear",
    "jamaicakiss": "photo is unclear",
    "pyschvitaminlight": "photo is unclear",
    "killthecoldsmoothie": "photo is unclear",
    "portandstarboard": "photo is unclear",
    "koolaidslammer": "photo is unclear",
    "flaminglamborghini": "drinking from a burning glass is unsafe, and the photo is poor",
}


def load_home():
    for drink in json.loads((ROOT / "home_recipes.json").read_text(encoding="utf-8")):
        yield {"source": "Home bar", **drink}


# ---------- תיקונים ----------
def add_note(drink, note):
    text = drink["preparation"].rstrip()
    end = "" if re.search(r"[.!?)]$", text) else "."
    drink["preparation"] = f"{text}{end} {'' if 'NOTE:' in text else 'NOTE: '}{note}"


def apply_fixes(catalog):
    """
    מחיל את catalog_fixes.json. תיקון שלא מוצא את המשקה או את המצרך שלו עוצר את הבנייה,
    כדי ששינוי במקור לא יבטל תיקון בשקט.
    """
    fixes = json.loads((ROOT / "catalog_fixes.json").read_text(encoding="utf-8"))
    by_name, problems = {d["name"]: d for d in catalog}, []
    for drink in catalog:  # שגיאות כתיב קודם, כדי שהתיקונים הפרטניים יכתבו מעליהן
        for wrong, right in fixes["text"].items():
            drink["preparation"] = re.sub(wrong, right, drink["preparation"])
        for item in drink["ingredients"]:
            for wrong, right in fixes["measures"].items():
                item["measure"] = re.sub(r"\s+", " ", re.sub(wrong, right, item["measure"])).strip()
    for name, fix in fixes["drinks"].items():
        if name not in by_name:
            problems.append(f"no such drink: {name}")
            continue
        problems += [f"{name}: {problem}" for problem in _fix_drink(by_name[name], fix)]
    if problems:
        raise ValueError("catalog_fixes.json:\n  " + "\n  ".join(problems))


_FIX_FIELDS = {"why", "name", "glass", "ingredients", "measures", "names", "add", "remove", "replace", "preparation", "note"}


def _fix_drink(drink, fix):
    """מתקן מתכון אחד. מחזיר רשימת בעיות (ריקה כשהכול נמצא)."""
    problems = [f"unknown field {field}" for field in fix.keys() - _FIX_FIELDS]
    if "ingredients" in fix:  # רשימה חדשה במקום זו שבמקור
        drink["ingredients"] = [{"measure": m, "name": n} for n, m in fix["ingredients"].items()]
    rows = drink["ingredients"]
    for ingredient in {*fix.get("measures", ()), *fix.get("names", ()), *fix.get("remove", ())}:
        found = sum(i["name"] == ingredient for i in rows)
        if found != 1:
            problems.append(f"{found} ingredients named {ingredient!r}, expected 1; has {[i['name'] for i in rows]}")
    drink["ingredients"] = [
        {"measure": fix.get("measures", {}).get(i["name"], i["measure"]), "name": fix.get("names", {}).get(i["name"], i["name"])}
        for i in rows if i["name"] not in fix.get("remove", ())]
    drink["ingredients"] += [{"measure": m, "name": n} for n, m in fix.get("add", {}).items()]
    drink.update({field: fix[field] for field in ("name", "glass", "preparation") if field in fix})
    for old, new in fix.get("replace", {}).items():
        if old not in drink["preparation"]:
            problems.append(f"text not found: {old!r} in {drink['preparation']!r}")
        drink["preparation"] = drink["preparation"].replace(old, new)
    if "note" in fix:
        add_note(drink, fix["note"])
    return problems


_FRUITS = r"lemon|lime|orange|pineapple|apple"
_AS_GARNISH = re.compile(r"garnish|decorat|wedge|twist|wheel|slice|on the rim", re.I)
_USED = re.compile(r"muddle|squeez|juice of|blend|press|crush|cut |shake (?!all)", re.I)
_BATCH_ML = 600    # מעל זה המתכון הוא קנקן ולא כוס
_SERVING_ML = 200


def garnish_measure(item, preparation):
    """'1 Orange' כשההוראות משתמשות בו רק לקישוט הוא פרוסה, ולא מיץ של תפוז שלם"""
    fruit = re.search(rf"^(?:fresh )?({_FRUITS})s?$", item["name"], re.I)
    if not fruit or not re.fullmatch(r"[\d/]+", item["measure"]):
        return item["measure"]
    # "מיץ לימון" ו"סודה לימון" הם מצרכים אחרים
    mention = re.compile(rf"\b{fruit.group(1)}s?\b(?! (?:juice|soda|vodka|liqueur|bitters|ginger))", re.I)
    used = [s for s in re.split(r"(?<=[.!?])\s+", preparation) if mention.search(s)]
    if not used or not all(_AS_GARNISH.search(s) and not _USED.search(s) for s in used):
        return item["measure"]
    return f"1 {'wedge' if any(re.search('wedge', s, re.I) for s in used) else 'slice'} for garnish"


def merge_rows(items):
    """שני מותגים שמוצגים באותו שם כללי הופכים לשורה אחת עם הכמות הכוללת"""
    merged, by_name = [], {}
    for item in items:
        ingredient = fe.identify(item["name"])
        if ingredient is None:
            raise ValueError(f"unknown ingredient: {item['name']}")
        shown = fe.display_name(item["name"], ingredient)
        ml = fe.measure_to_ml(item["measure"], ingredient, item["name"])
        twin = by_name.get(shown.lower())
        if twin and ml and ingredient.category in (fe.SPIRIT, fe.LIQUEUR, fe.SWEET, fe.JUICE):
            before = fe.measure_to_ml(twin["measure"], ingredient, twin["name"])
            twin["measure"] = f"{round(before + ml, 1):g} ml"
            continue
        merged.append(item)
        if ml:
            by_name[shown.lower()] = item
    return merged


def tidy(drink):
    """כללים שחלים על כל המתכונים, אחרי התיקונים הפרטניים"""
    for item in drink["ingredients"]:
        if re.search("mint", item["name"], re.I):  # "5/6 עלים" הוא טווח ולא שבר
            item["measure"] = re.sub(r"^(\d)/(\d)\b", r"\1-\2", item["measure"])
        item["measure"] = garnish_measure(item, drink["preparation"])
        # פרי בלי כמות הוא קישוט, וכך גם זית
        if re.fullmatch(rf"(?:{_FRUITS})s?", item["name"], re.I) and item["measure"].lower() in ("", "wedge", "chopped"):
            item["measure"] = f"{item['measure']} for garnish".strip()
        if item["name"].lower() == "olive":
            item["measure"] = "1 for garnish"
    drink["ingredients"] = merge_rows(drink["ingredients"])
    total = sum(fe.measure_to_ml(i["measure"], fe.identify(i["name"]), i["name"]) for i in drink["ingredients"])
    if total > _BATCH_ML and not re.search(r"\bserv(?:es|ings)\b|\bmakes\b", drink["preparation"], re.I):
        add_note(drink, f"Makes about {round(total / _SERVING_ML)} servings.")


def find_glass(picture):
    """
    מאתר את הכוס בתמונת IBA (רקע כהה, אורות בר מטושטשים למעלה): האזורים המוארים
    שמתחילים בחלק התחתון של התמונה. מחזיר (שמאל, מעלה, ימין, מטה) כשברים 0-1.
    """
    width, height = 180, 270
    small = picture.convert("RGB").resize((width, height))
    pixels = small.load()
    lit = {(x, y) for x in range(width) for y in range(int(height * .12), int(height * .95)) if max(pixels[x, y]) > 52}
    glass, seen = set(), set()
    for start in [p for p in lit if .32 < p[1] / height < .93 and .2 < p[0] / width < .8]:
        if start in seen:
            continue
        region, stack = set(), [start]
        seen.add(start)
        while stack:
            x, y = stack.pop()
            region.add((x, y))
            for dx in range(-3, 4):  # מגשר על פערים כהים בתוך זכוכית שקופה
                for dy in range(-3, 4):
                    near = (x + dx, y + dy)
                    if near in lit and near not in seen:
                        seen.add(near)
                        stack.append(near)
        if len(region) >= 12:  # רגל שקופה מפרידה בין גוף הכוס לבסיס: אוספים את כל החלקים
            glass |= region
    xs, ys = [p[0] for p in glass], [p[1] for p in glass]
    return min(xs) / width, min(ys) / height, (max(xs) + 1) / width, (max(ys) + 1) / height


def square_iba_image(drink):
    """שומר גרסה ריבועית שבה הכוס שלמה וממלאת את המסגרת. תמונת המקור לא משתנה."""
    from PIL import Image
    source = IMAGES / drink["image"]
    drink["image"] = f"sq_{source.stem}.webp"
    if (IMAGES / drink["image"]).exists():
        return
    picture = Image.open(source).convert("RGB")
    left, top, right, bottom = find_glass(picture)
    w, h = picture.size
    side = round(max((right - left) * w, (bottom - top) * h) * 1.16)
    x0 = round((left + right) / 2 * w - side / 2)
    y0 = round((top + bottom) / 2 * h - side / 2)
    if side <= w:
        x0 = min(max(x0, 0), w - side)
    y0 = min(max(y0, 0), h - side)
    frame = picture.crop((max(x0, 0), y0, min(x0 + side, w), y0 + side))
    square = Image.new("RGB", (side, side))
    offset = max(-x0, 0)
    # כוס גבוהה מרוחב התמונה: ממשיכים את הרקע הכהה לצדדים
    if offset:
        square.paste(frame.crop((0, 0, 1, side)).resize((offset, side)), (0, 0))
    gap = side - offset - frame.width
    if gap > 0:
        square.paste(frame.crop((frame.width - 1, 0, frame.width, side)).resize((gap, side)), (offset + frame.width, 0))
    square.paste(frame, (offset, 0))
    square.resize((640, 640), Image.LANCZOS).save(IMAGES / drink["image"], "WEBP", quality=82)


def build():
    catalog, by_slug = [], {}
    for drink in [*load_iba(), *load_kaggle("kaggle_cocktails.csv"), *load_kaggle("kaggle_cocktails_photos.csv"), *load_home()]:
        key = SAME_DRINK.get(slug(drink["name"]), slug(drink["name"]))
        if key in DROPPED:
            continue
        if key in by_slug:
            # הכוס רשומה רק במאגר השני, אז משלימים ממנו את מתכון ה-IBA
            by_slug[key]["glass"] = by_slug[key]["glass"] or drink["glass"]
            continue
        by_slug[key] = drink
        catalog.append(drink)

    apply_fixes(catalog)
    for drink in catalog:
        tidy(drink)

    with ThreadPoolExecutor(4) as pool:
        problems = [p for p in pool.map(fetch_image, [d for d in catalog if "image_url" in d]) if p]
    for problem in problems:
        print("Image failed -", problem)

    for drink in catalog:
        if drink["source"] == "IBA":
            square_iba_image(drink)
        drink.pop("image_url", None)
        if not (IMAGES / drink["image"]).exists():
            print("No image on disk -", drink["name"])
    lines = ",\n".join(json.dumps(d, ensure_ascii=False) for d in catalog)
    (ROOT / "cocktails.json").write_text(f"[\n{lines}\n]\n", encoding="utf-8")
    print(f"Saved {len(catalog)} cocktails to cocktails.json")


if __name__ == "__main__":
    build()
