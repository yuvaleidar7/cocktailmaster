# flavor_engine.py
"""
מנוע הטעמים: הופך רשימת מרכיבים וכמויות לפרופיל טעם של 0-10 בחמישה צירים.

הרעיון: לכל מרכיב יש תרומה למיליליטר (סוכר, חומציות, מרירות, אלכוהול, חריפות).
מחברים את התרומות, מחלקים בנפח המשקה, וממירים את הריכוז לסולם 0-10.
לכן יותר לימון = יותר חמוץ, יותר אנגוסטורה = יותר מר, יותר סירופ = יותר מתוק,
ויותר אלכוהול = חזק יותר. להוספת מרכיב חדש מספיק להוסיף שורה אחת ל-_TABLE.
"""
import math
import re
import unicodedata
from dataclasses import dataclass

AXES = ("sweet", "sour", "bitter", "strong", "spicy")
AXIS_LABELS = {"sweet": "Sweet", "sour": "Sour", "bitter": "Bitter", "strong": "Strong", "spicy": "Spicy"}

SPIRIT, LIQUEUR, SWEET, JUICE, EXTRA = (
    "Base spirits", "Liqueurs & wine", "Syrups & sweeteners", "Juices & mixers", "Bitters, herbs & extras")

# כמה כל קבוצה שוקלת באחוז ההתאמה (אותה היררכיה כמו ב-logic._WEIGHT_CATEGORIES)
CATEGORY_WEIGHT = {SPIRIT: 5, LIQUEUR: 4, SWEET: 3, JUICE: 2, EXTRA: 1}


@dataclass(frozen=True)
class Ingredient:
    key: str            # השם שהמשתמש בוחר
    category: str
    sugar: float = 0    # גרם סוכר למ"ל
    acid: float = 0     # גרם חומצה למ"ל
    bitter: float = 0   # עוצמת מרירות למ"ל (קמפרי = 25)
    abv: float = 0      # שיעור אלכוהול 0-1
    spice: float = 0    # עוצמת חריפות למ"ל (ג'ינג'ר ביר = 3)
    piece_ml: float = 0 # נפח של יחידה אחת ("1 lime" = מיץ של לימון אחד)
    show: str = ""      # השם במתכון, כשהוא מדויק יותר מהשם הכללי
    staple: bool = False  # מים, קרח וקישוט: לא נספרים כמרכיב חסר


# (ביטוי, שם, קבוצה, תכונות). ההתאמה הראשונה קובעת, לכן הספציפי קודם לכללי.
_TABLE = [
    # --- קישוטים ודברים שיש בכל בית ---
    (r"\b(peel|twist|wheel|spiral|zest)\b", "Citrus Peel", EXTRA, dict(staple=True)),
    (r"^ice$|^ice cubes?$|caramel coloring", "Ice", EXTRA, dict(staple=True)),
    (r"marshmallow", "Marshmallow", EXTRA, dict(staple=True)),
    (r"soda water|club soda|carbonated water|sparkling water", "Soda Water", JUICE, {}),
    (r"orange flower water", "Orange Flower Water", EXTRA, {}),
    (r"rose water", "Orange Flower Water", EXTRA, dict(show="Rose Water")),
    (r"star anise", "Warm Spices", EXTRA, dict(spice=10, piece_ml=1)),
    (r"red bell pepper", "Fresh Fruit", JUICE, dict(sugar=.04, piece_ml=10, show="Red Bell Pepper")),
    (r"bell pepper", "Fresh Fruit", JUICE, dict(sugar=.03, piece_ml=10, show="Green Bell Pepper")),
    *[(rf"{fruit} (?:jam|marmalade)", "Fruit Syrup", SWEET, dict(sugar=.6, acid=.006, show=f"{fruit.title()} {kind}"))
      for fruit, kind in (("raspberry", "Jam"), ("strawberry", "Jam"), ("apricot", "Jam"), ("fig", "Jam"), ("orange", "Marmalade"))],
    (r"tonic", "Tonic Water", JUICE, dict(sugar=.09, acid=.003, bitter=2.5)),
    (r"coconut milk", "Coconut Cream", SWEET, dict(sugar=.05)),
    (r"^water$|plain water|^wormwood water", "Water", EXTRA, dict(staple=True)),

    # --- ביטרס ---
    (r"orange bitters", "Bitters", EXTRA, dict(bitter=70, abv=.35, show="Orange Bitters (or any bitters)")),
    (r"peychaud", "Bitters", EXTRA, dict(bitter=70, abv=.35, show="Peychaud's Bitters (or any bitters)")),
    (r"peach bitters", "Bitters", EXTRA, dict(bitter=60, abv=.35, show="Peach Bitters (or any bitters)")),
    (r"bitter lemon|russchian", "Tonic Water", JUICE, dict(sugar=.1, acid=.006, bitter=2.5, show="Bitter Lemon Soda")),
    (r"campari", "Campari / Aperol", LIQUEUR, dict(sugar=.24, bitter=25, abv=.25, show="Campari")),
    (r"angostura|bitters", "Bitters", EXTRA, dict(sugar=.04, bitter=90, abv=.45, spice=8)),
    (r"wormwood", "Wormwood", EXTRA, dict(bitter=50, piece_ml=2)),

    # --- ליקרים (לפני ג'ין, רום וברנדי, כי השמות חופפים) ---
    (r"aperol", "Campari / Aperol", LIQUEUR, dict(sugar=.25, bitter=10, abv=.11, show="Aperol")),
    (r"gentian liqueur|suze", "Bitter Herbal Liqueur", LIQUEUR, dict(sugar=.18, bitter=20, abv=.2, show="Gentian Liqueur")),
    (r"cynar", "Bitter Herbal Liqueur", LIQUEUR, dict(sugar=.2, bitter=20, abv=.165)),
    (r"fernet", "Bitter Herbal Liqueur", LIQUEUR, dict(sugar=.08, bitter=45, abv=.39)),
    (r"amaro|j[äa]germeister", "Bitter Herbal Liqueur", LIQUEUR, dict(sugar=.2, bitter=13, abv=.33)),
    (r"sloe gin", "Berry Liqueur", LIQUEUR, dict(sugar=.2, acid=.005, abv=.27, show="Sloe Gin (or berry liqueur)")),
    (r"coffee liqueur|kahl[uú]a|kaluha|tia maria|coffee brandy", "Coffee Liqueur", LIQUEUR, dict(sugar=.45, bitter=5, abv=.2)),
    (r"advocaat", "Cream Liqueur", LIQUEUR, dict(sugar=.3, abv=.17, show="Egg Liqueur (Advocaat)")),
    (r"bailey'?s|irish cream|erin cream", "Cream Liqueur", LIQUEUR, dict(sugar=.2, abv=.17)),
    (r"chocolate liqueur|cacao|godiva", "Chocolate Liqueur", LIQUEUR, dict(sugar=.4, bitter=1, abv=.24)),
    (r"apricot (?:brandy|liqueur)", "Peach Liqueur", LIQUEUR, dict(sugar=.28, abv=.24, show="Apricot Liqueur (or peach liqueur)")),
    (r"blackberry brandy|cr[eè]me de m[uû]re", "Berry Liqueur", LIQUEUR, dict(sugar=.33, abv=.2)),
    (r"peach (brandy|schnapps|liqueur)|peachtree", "Peach Liqueur", LIQUEUR, dict(sugar=.27, abv=.2)),
    (r"cherry (brandy|heering|liqueur|sangue)|maraschino (liqueur|luxardo|cherry liqueur)", "Cherry Liqueur", LIQUEUR,
     dict(sugar=.33, abv=.3)),
    (r"cassis|kurant liqueur", "Berry Liqueur", LIQUEUR, dict(sugar=.4, acid=.005, abv=.18)),
    (r"chambord|raspberry liqueur", "Berry Liqueur", LIQUEUR, dict(sugar=.38, acid=.003, abv=.165)),
    (r"blue cura[cç]ao", "Orange Liqueur", LIQUEUR, dict(sugar=.25, abv=.25, show="Blue Curaçao (or orange liqueur)")),
    (r"triple sec|cointreau|grand marnier|cura[cç]ao|orange liqueur", "Orange Liqueur", LIQUEUR, dict(sugar=.25, abv=.38)),
    (r"amaretto|disaronno", "Almond Liqueur", LIQUEUR, dict(sugar=.36, abv=.26)),
    (r"frangelico", "Almond Liqueur", LIQUEUR, dict(sugar=.3, abv=.2, show="Hazelnut Liqueur (or almond liqueur)")),
    (r"menthe|mint liqueur|(pepper|spear)mint schnapps", "Mint Liqueur", LIQUEUR, dict(sugar=.38, abv=.22)),
    (r"violette", "Floral Liqueur", LIQUEUR, dict(sugar=.25, abv=.2, show="Violet Liqueur")),
    (r"honey liqueur", "Herbal Liqueur", LIQUEUR, dict(sugar=.35, abv=.35, show="Honey Liqueur")),
    (r"strega", "Herbal Liqueur", LIQUEUR, dict(sugar=.3, bitter=2, abv=.4)),
    (r"chartreuse", "Herbal Liqueur", LIQUEUR, dict(sugar=.25, bitter=3, abv=.5)),
    (r"b[eé]n[eé]dictine", "Herbal Liqueur", LIQUEUR, dict(sugar=.25, bitter=2, abv=.4)),
    (r"drambuie", "Herbal Liqueur", LIQUEUR, dict(sugar=.3, abv=.4)),
    (r"falernum", "Spiced Syrup", LIQUEUR, dict(sugar=.4, abv=.11, spice=1, show="Spiced Lime Syrup")),
    (r"allspice saint|allspice dram", "Spiced Syrup", LIQUEUR, dict(sugar=.25, abv=.22, spice=8, show="Allspice Liqueur")),
    *[(rx, "Anise Liqueur", LIQUEUR, dict(sugar=.02, bitter=4, abv=.55, show=show))
      for rx, show in ((r"absinthe", "Absinthe (or pastis)"), (r"pernod|ricard|pastis", "Pastis (or absinthe)"), (r"ouzo", "Ouzo (or pastis)"))],
    (r"sambuc+a|anis|galliano", "Anise Liqueur", LIQUEUR, dict(sugar=.33, abv=.4)),
    (r"midori|melon liqueur", "Fruit Liqueur", LIQUEUR, dict(sugar=.4, abv=.2, show="Melon Liqueur")),
    (r"banan[ea] liqueur|creme de banan|pisang", "Fruit Liqueur", LIQUEUR, dict(sugar=.4, abv=.2, show="Banana Liqueur")),
    (r"malibu|coconut (liqueur|rum)", "Coconut Liqueur", LIQUEUR, dict(sugar=.2, abv=.21)),
    (r"passoa|passion fruit liqueur", "Fruit Liqueur", LIQUEUR, dict(sugar=.25, acid=.005, abv=.17, show="Passion Fruit Liqueur")),
    (r"st\.? germain|elderflower liqueur", "Floral Liqueur", LIQUEUR, dict(sugar=.18, abv=.2, show="Elderflower Liqueur")),
    (r"southern comfort|yukon jack", "Whiskey", SPIRIT, dict(sugar=.1, abv=.35)),
    (r"goldschlager|hot damn|firewater", "Cinnamon Liqueur", LIQUEUR, dict(sugar=.25, abv=.35, spice=5)),
    (r"butterscotch", "Fruit Liqueur", LIQUEUR, dict(sugar=.35, abv=.15, show="Butterscotch Liqueur")),
    (r"strawberry (schnapps|liqueur)", "Berry Liqueur", LIQUEUR, dict(sugar=.27, abv=.2, show="Strawberry Liqueur")),
    (r"blueberry (schnapps|liqueur)", "Berry Liqueur", LIQUEUR, dict(sugar=.27, abv=.2, show="Blueberry Liqueur")),
    (r"apple schnapps|apfelkorn", "Fruit Liqueur", LIQUEUR, dict(sugar=.27, abv=.2, show="Apple Liqueur")),
    (r"kiwi liqueur", "Fruit Liqueur", LIQUEUR, dict(sugar=.27, abv=.2, show="Kiwi Liqueur")),
    (r"ginger liqueur", "Fruit Liqueur", LIQUEUR, dict(sugar=.27, abv=.28, spice=6, show="Ginger Liqueur")),
    (r"pimm'?s", "Fruit Liqueur", LIQUEUR, dict(sugar=.12, bitter=2, abv=.25, show="Pimm's No. 1")),
    *[(rf"{taste} liqueur", "Fruit Liqueur", LIQUEUR, dict(sugar=.27, abv=.25, show=f"{taste.title()} Liqueur"))
      for taste in ("pear", "vanilla", "cranberry", "quince", "lychee")],
    (r"licor 43", "Fruit Liqueur", LIQUEUR, dict(sugar=.32, abv=.31, show="Spanish Vanilla Liqueur")),
    (r"hazelnut liqueur", "Almond Liqueur", LIQUEUR, dict(sugar=.3, abv=.2, show="Hazelnut Liqueur (or almond liqueur)")),
    (r"walnut liqueur", "Almond Liqueur", LIQUEUR, dict(sugar=.25, bitter=4, abv=.3, show="Walnut Liqueur (or almond liqueur)")),
    (r"schnapps", "Fruit Liqueur", LIQUEUR, dict(sugar=.27, abv=.2)),

    # --- יין, ורמוט ובירה ---
    (r"bianco vermouth", "Sweet Vermouth", LIQUEUR, dict(sugar=.15, acid=.004, bitter=2, abv=.16, show="Sweet White Vermouth (Bianco)")),
    (r"dry vermouth", "Dry Vermouth", LIQUEUR, dict(sugar=.03, acid=.005, bitter=2.5, abv=.18)),
    (r"vermouth|dubonnet", "Sweet Vermouth", LIQUEUR, dict(sugar=.16, acid=.004, bitter=4, abv=.165)),
    (r"lillet", "Dry Vermouth", LIQUEUR, dict(sugar=.09, acid=.005, bitter=3, abv=.17, show="Lillet (or dry vermouth)")),
    (r"champagne|prosecco|cava|sparkling wine", "Sparkling Wine", LIQUEUR, dict(sugar=.01, acid=.006, abv=.12)),
    (r"\bport\b", "Dessert Wine", LIQUEUR, dict(sugar=.1, acid=.004, bitter=.5, abv=.2, show="Port Wine")),
    (r"sweet sherry", "Dessert Wine", LIQUEUR, dict(sugar=.2, acid=.004, bitter=.5, abv=.18, show="Sweet Sherry")),
    (r"madeira", "Dessert Wine", LIQUEUR, dict(sugar=.05, acid=.006, bitter=.5, abv=.19, show="Madeira")),
    (r"sherry|palo cortado", "Dessert Wine", LIQUEUR, dict(sugar=.02, acid=.004, bitter=.5, abv=.17, show="Sherry")),
    (r"muscat", "Dessert Wine", LIQUEUR, dict(sugar=.12, acid=.004, abv=.17, show="Sweet Muscat Wine")),
    (r"ginger wine", "Ginger Wine", LIQUEUR, dict(sugar=.15, acid=.003, abv=.13, spice=5)),
    (r"^ros[eé]$", "White Wine", LIQUEUR, dict(sugar=.01, acid=.006, abv=.12, show="Rosé Wine")),
    (r"white wine", "White Wine", LIQUEUR, dict(sugar=.005, acid=.006, abv=.12)),
    (r"\bwine\b", "Red Wine", LIQUEUR, dict(sugar=.004, acid=.006, bitter=1, abv=.13)),
    (r"ginger beer", "Ginger Ale / Ginger Beer", JUICE, dict(sugar=.09, acid=.003, spice=3, show="Ginger Beer")),
    (r"root beer|sarsaparilla", "Cola", JUICE, dict(sugar=.11, show="Root Beer or Cola")),
    (r"guinness|stout", "Beer", LIQUEUR, dict(sugar=.01, bitter=2.5, abv=.045, piece_ml=330)),
    (r"\bbeer\b|lager|corona|zima", "Beer", LIQUEUR, dict(sugar=.01, bitter=1.2, abv=.05, piece_ml=330)),
    (r"\bcider\b", "Beer", LIQUEUR, dict(sugar=.05, acid=.005, abv=.05, piece_ml=330, show="Cider")),

    # --- משקאות בסיס ---
    # משקה בן 75%-95% אלכוהול מוצג ומחושב כמשקה רגיל, כי זה מה שיש בבית וזה גם הבטוח
    (r"aquavit", "Vodka", SPIRIT, dict(abv=.42, show="Aquavit (or vodka)")),
    (r"everclear|grain alcohol", "Vodka", SPIRIT, dict(abv=.4)),
    (r"lagavulin|islay|smoked whisk", "Whiskey", SPIRIT, dict(abv=.43, show="Smoky Whiskey (or any whiskey)")),
    (r"whisk|bourbon|scotch|jack daniel|maker'?s mark|the irishman|wild turkey|crown royal|jim beam", "Whiskey", SPIRIT, dict(abv=.42)),
    (r"peppar", "Vodka", SPIRIT, dict(abv=.4, spice=2, show="Pepper Vodka (or plain)")),
    (r"citron|lemon vodka|vodka citron", "Vodka", SPIRIT, dict(abv=.4, show="Lemon Vodka (or plain)")),
    (r"absolut kurant", "Vodka", SPIRIT, dict(abv=.4, show="Blackcurrant Vodka (or plain)")),
    *[(rf"{taste} vodka|vodka {taste}", "Vodka", SPIRIT, dict(abv=.4, show=f"{taste.title()} Vodka (or plain)"))
      for taste in ("raspberry", "cranberry", "peach", "vanilla", "lime")],
    (r"vodka|absolut|smirnoff|finlandia", "Vodka", SPIRIT, dict(abv=.4)),
    (r"mezcal", "Tequila", SPIRIT, dict(abv=.42, show="Mezcal or Tequila")),
    (r"tequila", "Tequila", SPIRIT, dict(abv=.4)),
    (r"cacha[cç]a", "White Rum", SPIRIT, dict(abv=.4, show="Cachaça or White Rum")),
    (r"grappa", "Brandy", SPIRIT, dict(abv=.4, show="Grappa or Brandy")),
    (r"pisco", "Brandy", SPIRIT, dict(abv=.4, show="Pisco or Brandy")),
    (r"calvados|applejack|apple brandy", "Brandy", SPIRIT, dict(abv=.4, show="Apple Brandy (or brandy)")),
    *[(rf"{fruit} brandy", "Brandy", SPIRIT, dict(abv=.4, show=f"{fruit.title()} Brandy (or brandy)")) for fruit in ("pear", "plum", "raspberry")],
    (r"kirsch", "Brandy", SPIRIT, dict(abv=.4, show="Kirsch (or brandy)")),
    (r"cognac", "Brandy", SPIRIT, dict(abv=.4)),
    (r"brandy", "Brandy", SPIRIT, dict(abv=.4)),
    (r"151", "Dark Rum", SPIRIT, dict(abv=.4)),
    (r"bacardi limon", "White Rum", SPIRIT, dict(abv=.4, show="Lemon Rum (or white rum)")),
    (r"(white|light|cuban|overproof|agricole|profundo|limon|molasses).*(rh?um|ron|limon)|bacardi|aguardiente|profundo|agricole",
     "White Rum", SPIRIT, dict(abv=.4)),
    (r"blackstrap", "Dark Rum", SPIRIT, dict(abv=.4, show="Blackstrap Rum (or dark rum)")),
    (r"(dark|gold|aged|a[nñ]ejo|spiced|blackstrap|jamaican|amber|goslings).*(rh?um|ron)|smoky havana|captain morgan", "Dark Rum", SPIRIT, dict(abv=.4)),
    (r"\brh?um\b|\bron\b", "Rum", SPIRIT, dict(abv=.4)),
    (r"genever", "Gin", SPIRIT, dict(abv=.42, show="Genever (or gin)")),
    (r"\bgin\b|bombay sapphire", "Gin", SPIRIT, dict(abv=.42)),

    # --- סירופים וממתיקים ---
    (r"\b(?:water)?melon juice", "Fresh Fruit", JUICE, dict(sugar=.08, acid=.002)),
    (r"honey", "Honey", SWEET, dict(sugar=.8)),
    (r"agave", "Honey", SWEET, dict(sugar=.9, show="Agave or Honey")),
    (r"maple", "Honey", SWEET, dict(sugar=.85, show="Maple Syrup or Honey")),
    (r"pomegranate molasses", "Fruit Syrup", SWEET, dict(sugar=.6, acid=.06, show="Pomegranate Molasses")),
    (r"grenadine", "Fruit Syrup", SWEET, dict(sugar=.68, acid=.002, show="Grenadine")),
    (r"orgeat|almond flavou?ring", "Almond Syrup", SWEET, dict(sugar=.65)),
    (r"passion fruit syrup", "Fruit Syrup", SWEET, dict(sugar=.6, acid=.008, show="Passion Fruit Syrup")),
    (r"donn", "Fruit Syrup", SWEET, dict(sugar=.4, acid=.012, spice=1, show="Grapefruit Cinnamon Syrup")),
    (r"passion fruit", "Passion Fruit", JUICE, dict(sugar=.12, acid=.018)),
    (r"daiquiri mix", "Lemon Juice", JUICE, dict(sugar=.2, acid=.015, show="Daiquiri Mix (lime and sugar)")),
    (r"sour mix|sweet (and|&) sour", "Lemon Juice", JUICE, dict(sugar=.2, acid=.022, show="Lemon Juice with Sugar")),
    (r"pina colada mix", "Coconut Cream", SWEET, dict(sugar=.2, acid=.003, show="Piña Colada Mix (coconut and pineapple)")),
    (r"(cream of )?coconut", "Coconut Cream", SWEET, dict(sugar=.45)),
    (r"ginger syrup", "Fresh Ginger", EXTRA, dict(sugar=.6, spice=8, show="Ginger Syrup")),
    (r"chocolate syrup", "Chocolate", SWEET, dict(sugar=.55, bitter=1)),
    (r"chocolate sauce", "Chocolate", SWEET, dict(sugar=.55, bitter=1)),
    (r"elderflower cordial", "Fruit Syrup", SWEET, dict(sugar=.45, acid=.01, show="Elderflower Cordial")),
    (r"blackcurrant cordial", "Fruit Syrup", SWEET, dict(sugar=.45, acid=.01, show="Blackcurrant Cordial")),
    (r"lime juice cordial|lime cordial|sweetened lime juice", "Fruit Syrup", SWEET, dict(sugar=.45, acid=.02, show="Lime Cordial")),
    (r"chamomile cordial", "Fruit Syrup", SWEET, dict(sugar=.45, acid=.005, show="Chamomile Cordial")),
    (r"cordial", "Fruit Syrup", SWEET, dict(sugar=.45, acid=.01)),
    # משקאות קלים לשתייה, לא סירופ מרוכז
    (r"limeade", "Lemonade", JUICE, dict(sugar=.1, acid=.007, show="Limeade")),
    (r"kool-aid", "Lemonade", JUICE, dict(sugar=.1, acid=.004, show="Sweet Fruit Drink")),
    (r"fruit punch", "Lemonade", JUICE, dict(sugar=.11, acid=.005, show="Fruit Punch")),
    # סירופ בטעם: ההתאמה היא לסירופ סוכר, אבל המתכון מציג את הטעם
    *[(rf"{taste} s[yi]rup", "Sugar / Sugar Syrup", SWEET, dict(sugar=.62, show=f"{taste.title()} Syrup"))
      for taste in ("raspberry", "pineapple", "rosemary", "mint", "vanilla", "cranberry", "lemongrass", "clove", "cardamom",
                    "kumquat", "grapefruit", "lemon", "sour cherry")],
    (r"rose syrup|s[yi]rup of roses", "Sugar / Sugar Syrup", SWEET, dict(sugar=.62, show="Rose Syrup")),
    (r"sugar ?cane juice", "Sugar / Sugar Syrup", SWEET, dict(sugar=.15, show="Sugar Cane Juice")),
    (r"syrup|sirup", "Sugar / Sugar Syrup", SWEET, dict(sugar=.62, show="Sugar Syrup")),
    (r"jello", "Jelly Powder", SWEET, dict(sugar=.9)),
    (r"sugar", "Sugar / Sugar Syrup", SWEET, dict(sugar=.85, piece_ml=5, show="Sugar")),
    (r"condensed milk", "Milk", JUICE, dict(sugar=.7, show="Condensed Milk")),
    (r"chocolate ice-?cream", "Ice Cream", SWEET, dict(sugar=.2, piece_ml=60, show="Chocolate Ice Cream")),
    (r"chocolate milk", "Milk", JUICE, dict(sugar=.1, piece_ml=100, show="Chocolate Milk")),
    (r"^hot chocolate$", "Chocolate", SWEET, dict(sugar=.12, bitter=1, show="Hot Chocolate")),
    (r"oreo", "Chocolate", SWEET, dict(sugar=.4, bitter=2, piece_ml=20, show="Chocolate Cookie")),
    (r"hot chocolate|cocoa|chocolate", "Chocolate", SWEET, dict(sugar=.4, bitter=2, piece_ml=20)),
    (r"sherbet", "Ice Cream", SWEET, dict(sugar=.25, acid=.003, piece_ml=60, show="Sherbet")),
    (r"pineapple ice-?cream", "Ice Cream", SWEET, dict(sugar=.2, piece_ml=60, show="Pineapple Ice Cream")),
    (r"ice-?cream", "Ice Cream", SWEET, dict(sugar=.2, piece_ml=60)),
    (r"vanilla", "Vanilla", EXTRA, dict(piece_ml=2)),

    # --- מיצים, פירות ומשקאות קלים ---
    (r"grapefruit soda", "Lemon-Lime Soda", JUICE, dict(sugar=.1, acid=.003, bitter=.5, show="Grapefruit Soda")),
    (r"orange soda", "Lemon-Lime Soda", JUICE, dict(sugar=.11, acid=.003, show="Orange Soda")),
    (r"grape soda", "Lemon-Lime Soda", JUICE, dict(sugar=.11, acid=.003, show="Grape Soda")),
    (r"lemon-lime|sprite|7-up|surge|mountain dew|fresca|carbonated soft",
     "Lemon-Lime Soda", JUICE, dict(sugar=.1, acid=.003)),
    (r"lemonade", "Lemonade", JUICE, dict(sugar=.1, acid=.007)),
    (r"\blemons?\b", "Lemon Juice", JUICE, dict(sugar=.016, acid=.06, piece_ml=45)),
    (r"\blimes?\b", "Lime Juice", JUICE, dict(sugar=.016, acid=.06, piece_ml=28)),
    (r"grapefruit", "Grapefruit Juice", JUICE, dict(sugar=.09, acid=.02, bitter=2, piece_ml=150)),
    (r"orange", "Orange Juice", JUICE, dict(sugar=.09, acid=.008, piece_ml=80)),
    (r"pineapple", "Pineapple Juice", JUICE, dict(sugar=.12, acid=.008, piece_ml=20)),
    (r"cranberry", "Cranberry Juice", JUICE, dict(sugar=.12, acid=.012, bitter=.5)),
    (r"clamato", "Tomato Juice", JUICE, dict(sugar=.04, acid=.004, show="Tomato and Clam Juice (or tomato juice)")),
    (r"tomato", "Tomato Juice", JUICE, dict(sugar=.025, acid=.004)),
    (r"apple", "Apple Juice", JUICE, dict(sugar=.11, acid=.005, piece_ml=100)),
    (r"pomegranate|cherry juice", "Pomegranate or Cherry Juice", JUICE, dict(sugar=.13, acid=.012)),
    (r"grape juice", "Grape Juice", JUICE, dict(sugar=.16, acid=.005)),
    (r"peach|apricot nectar", "Peach Puree", JUICE, dict(sugar=.12, acid=.005)),
    (r"cherr(y|ies)", "Cherry", EXTRA, dict(staple=True)),
    # נפח של פרי אחד שונה מאוד מפרי לפרי
    (r"mango|papaya|cantaloupe", "Fresh Fruit", JUICE, dict(sugar=.12, acid=.004, piece_ml=200)),
    (r"banana", "Fresh Fruit", JUICE, dict(sugar=.15, acid=.003, piece_ml=100)),
    (r"(?:rhubarb|pumpkin|prickly pear|tamarind) puree", "Fresh Fruit", JUICE, dict(sugar=.05, acid=.01)),
    (r"grapes", "Fresh Fruit", JUICE, dict(sugar=.15, acid=.004, piece_ml=5)),
    (r"\bfigs?\b", "Fresh Fruit", JUICE, dict(sugar=.15, acid=.004, piece_ml=30)),
    (r"blueberr(?:y|ies)", "Fresh Fruit", JUICE, dict(sugar=.07, acid=.009, piece_ml=1)),
    (r"berries|berry", "Fresh Fruit", JUICE, dict(sugar=.07, acid=.009, piece_ml=12)),
    (r"kiwi|fruit", "Fresh Fruit", JUICE, dict(sugar=.1, acid=.008, piece_ml=60)),
    (r"ginger ale", "Ginger Ale / Ginger Beer", JUICE, dict(sugar=.09, acid=.002, spice=1, show="Ginger Ale")),
    (r"^ginger$", "Fresh Ginger", EXTRA, dict(spice=45, piece_ml=3, show="Ginger")),
    (r"ginger|gengibre", "Fresh Ginger", EXTRA, dict(spice=45, piece_ml=3)),
    (r"cola|\bcoke\b|dr\.? pepper", "Cola", JUICE, dict(sugar=.107, acid=.0015, bitter=.4)),
    (r"espresso", "Coffee", JUICE, dict(bitter=9, piece_ml=30, show="Espresso")),
    (r"coffee", "Coffee", JUICE, dict(bitter=4, piece_ml=150)),
    (r"thai tea", "Tea", JUICE, dict(bitter=1.5, piece_ml=200, show="Thai Tea Powder")),
    (r"\btea\b", "Tea", JUICE, dict(bitter=1.5, piece_ml=200)),
    (r"whipped cream", "Cream", JUICE, dict(sugar=.08, piece_ml=20, show="Whipped Cream")),
    (r"half-and-half|cream", "Cream", JUICE, dict(sugar=.03, piece_ml=30)),
    (r"milk", "Milk", JUICE, dict(sugar=.05, piece_ml=100)),
    (r"yoghurt", "Yoghurt", JUICE, dict(sugar=.045, acid=.009, piece_ml=100)),

    # --- תבלינים ותוספות ---
    (r"tabasco|hot sauce", "Hot Sauce / Chili", EXTRA, dict(acid=.02, spice=170, piece_ml=1, show="Hot Sauce")),
    (r"chil[li]+|cayenne", "Hot Sauce / Chili", EXTRA, dict(spice=170, piece_ml=1, show="Chili Pepper")),
    (r"celery salt|salt", "Salt", EXTRA, dict(staple=True, show="Salt")),
    (r"pepper", "Black Pepper", EXTRA, dict(staple=True, spice=70, piece_ml=.5)),
    (r"worcester|soy sauce", "Worcestershire or Soy Sauce", EXTRA, dict(acid=.01, spice=10)),
    (r"cinnamon|clove|nutmeg|cardamom|allspice|cumin|coriander|asafoetida", "Warm Spices", EXTRA, dict(spice=35, piece_ml=1)),
    (r"egg white", "Egg", EXTRA, dict(piece_ml=30, show="Egg White")),
    (r"egg yolk", "Egg", EXTRA, dict(piece_ml=18, show="Egg Yolk")),
    (r"\beggs?\b", "Egg", EXTRA, dict(piece_ml=50)),
    (r"mint", "Mint", EXTRA, {}),
    (r"basil", "Fresh Herbs", EXTRA, dict(show="Basil")),
    (r"rosemary|thyme|lavender|sage|shiso|oregano|\brose\b", "Fresh Herbs", EXTRA, {}),
    (r"olive brine", "Olive", EXTRA, dict(show="Olive Brine")),
    (r"olive", "Olive", EXTRA, dict(piece_ml=0)),
    (r"cucumber", "Cucumber", EXTRA, dict(piece_ml=10)),
    (r"butter", "Butter", EXTRA, dict(piece_ml=15)),
]
_COMPILED = [(re.compile(rx, re.I), Ingredient(key, cat, **props)) for rx, key, cat, props in _TABLE]

# מתכון שמבקש "Rum" סתם מתאים לכל רום, ולכן "Rum" לא מופיע בתפריט הבחירה
_ACCEPTS = {"Rum": {"White Rum", "Dark Rum"}}

# דברים שלרוב האנשים אין בבית: לא מופיעים בתפריט, והמתכונים שלהם יורדים בדירוג
SPECIAL = {
    "Bitter Herbal Liqueur", "Herbal Liqueur", "Floral Liqueur", "Spiced Syrup", "Cinnamon Liqueur",
    "Dessert Wine", "Ginger Wine", "Wormwood", "Orange Flower Water",
}


# הגרסה היומיומית: במה מחליפים כל מצרך נדיר.
# (שם, יחס לכמות המקורית) או (שם, כמות קבועה בטקסט). לא זהה בטעם, אבל באותו כיוון.
EVERYDAY = {
    "Bitter Herbal Liqueur": [("Campari", 1)],
    "Herbal Liqueur": [("Honey", .5), ("Mint", "4 leaves")],
    "Floral Liqueur": [("Sugar syrup", .6), ("Lemon peel", "1 strip")],
    "Spiced Syrup": [("Sugar syrup", 1), ("Cinnamon", "1 pinch")],
    "Cinnamon Liqueur": [("Vodka", .7), ("Sugar syrup", .3), ("Cinnamon", "1 pinch")],
    "Dessert Wine": [("Red wine", .9), ("Sugar syrup", .1)],
    "Ginger Wine": [("White wine", .8), ("Sugar syrup", .2), ("Ginger", "2 slices")],
    "Wormwood": [("Bitters", "1 dash")],
    "Orange Flower Water": [("Orange peel", "1 strip")],
}
# מצרך ששונה מהותית משאר הקבוצה שלו, לפי השם המוצג
_EVERYDAY_BY_NAME = {"Sherry": [("White wine", 1)], "Sweet Muscat Wine": [("White wine", .9), ("Sugar syrup", .1)]}

# איך המצרך הנדיר נקרא בהוראות ההכנה אחרי plain_text
_RARE_WORDS = {
    "Bitter Herbal Liqueur": r"bitter herbal liqueur|gentian liqueur|amaro\b(?: \w+ino\b)?|j[äa]germeister",
    "Herbal Liqueur": r"(?<!bitter )herbal liqueur",
    "Floral Liqueur": r"floral liqueur|violet liqueur|elderflower liqueur|st\.? germain",
    "Spiced Syrup": r"spiced (?:lime )?syrup|allspice (?:dram|liqueur)",
    "Cinnamon Liqueur": r"cinnamon (?:liqueur|schnapps)|goldschlager|firewater",
    "Dessert Wine": r"dessert wine|(?:ruby |tawny )?\bport\b(?: wine)?|(?:sweet )?muscat(?:el)?(?: wine)?|(?:\w+illado )?sherry|palo cortado",
    "Ginger Wine": r"(?:green )?ginger wine", "Wormwood": r"wormwood",
    "Orange Flower Water": r"orange flower water|rose water",
}


def _add_everyday_steps(text, added, items):
    """מוסיף להוראות שלב לכל תחליף שהן לא מזכירות, או שצריך הכנה (דבש לא נמס במשקה קר)"""
    first, last = [], []
    names = {name.lower() for name in added}
    shaken = re.search(r"shak|blend", text, re.I)
    # "נערו הכול עם קרח" כולל גם את התחליף. כך גם הוראות שלא מזכירות אף מצרך בשמו.
    named = {display_name(i["name"], identify(i["name"])).split(" (")[0].lower() for i in items}
    generic = re.search(r"ingredients|everything|mix it all", text, re.I) or not any(n in text.lower() for n in named)
    # מה שכבר כתוב בהוראות לא צריך שלב נוסף
    steps = re.split(r"\bNOTE\b", text, flags=re.I)[0]
    left = {n for n in names if not re.search(rf"\b{re.escape(n)}\b", steps, re.I)}
    if "mint" in left:
        first.append("Muddle the mint leaves with the honey" + ("." if shaken else " and 1 tsp of warm water."))
    elif "honey" in names and not shaken:
        first.append("Stir the honey with 1 tsp of warm water until it dissolves.")
    if "cinnamon" in left:
        first.append("Stir the cinnamon into the sugar syrup.")
    if "ginger" in left:
        first.append("Muddle the ginger with the sugar syrup.")
    last += [f"Garnish with the {peel}." for peel in ("lemon peel", "orange peel") if peel in left]
    pour = sorted(left - {"mint", "cinnamon", "ginger", "lemon peel", "orange peel"})
    if pour and not generic:
        last.insert(0, f"Add the {' and the '.join(pour)}, and stir.")
    body, note, rest = re.match(r"(.*?)(\s*\b(?i:NOTE)\b.*|$)(.*)", text, re.S).groups()
    if last and not re.search(r"[.!?)]\s*$", body):
        body = body.rstrip() + "."
    return " ".join([*first, body.strip(), *last]) + note + rest


def everyday_version(items, preparation):
    """
    items: [{"name", "measure"}] מהמקור. מחזיר (items, preparation) בלי מצרכים נדירים, או None אם אין כאלה.
    מצרך שכבר קיים במתכון לא נרשם פעמיים, אלא הכמות שלו גדלה.
    """
    found = [identify(i["name"]) for i in items]
    if not any(g and g.key in SPECIAL for g in found):
        return None

    def alcohol(rows):
        known = [(identify(r["name"]), r) for r in rows]
        return sum(g.abv * measure_to_ml(r["measure"], g, r["name"]) for g, r in known if g)

    result = [dict(i) for i, g in zip(items, found) if not (g and g.key in SPECIAL)]
    added, words, skipped = [], [], []

    def add(name, amount):
        """amount: כמות בטקסט, או מיליליטרים"""
        same = [i for i in result if identify(i["name"]).key == identify(name).key]
        if isinstance(amount, str):
            if not same:
                result.append({"name": name, "measure": amount})
                added.append(name)
            return
        twin = next((i for i in same if measure_to_ml(i["measure"], identify(i["name"]), i["name"]) > 0), None)
        if twin:
            twin["measure"] = _format_ml(amount + measure_to_ml(twin["measure"], identify(twin["name"]), twin["name"]))
        elif amount:
            result.append({"name": name, "measure": _format_ml(amount)})
            added.append(name)

    removed = 0
    for item, ingredient in zip(items, found):
        if ingredient is None or ingredient.key not in SPECIAL:
            continue
        if "optional" in f"{item['name']} {item['measure']}".lower():  # רשות: מוותרים עליו, ולא מחליפים אותו במצרך חובה
            skipped.append(_RARE_WORDS[ingredient.key])
            continue
        ml = measure_to_ml(item["measure"], ingredient, item["name"])
        removed += ml
        substitutes = _EVERYDAY_BY_NAME.get(ingredient.show, EVERYDAY[ingredient.key])
        poured = [n for n, amount in substitutes if not isinstance(amount, str)] or [substitutes[0][0]]
        words.append((_RARE_WORDS[ingredient.key], poured))
        for name, amount in substitutes:
            add(name, amount if isinstance(amount, str) else ml * amount)
    # הליקר הנדיר היה רוב האלכוהול במשקה: וודקה מחזירה אותו, אחרת נשארים מי סוכר
    if alcohol(result) < alcohol(items) / 2:
        add("Vodka", removed * .7)
        words[0][1].insert(0, "Vodka")

    text = plain_text(preparation)
    for pattern in skipped:
        text = re.sub(rf"[^.]*(?:{pattern})[^.]*\.\s*", "", text, flags=re.I).strip()
    for pattern, poured in words:
        names = [n.lower() for n in poured]
        new = [n for n in names if not re.search(rf"\b{re.escape(n)}\b", text, re.I)]
        text = re.sub(pattern, " and ".join(new or names[:1]), text, count=1, flags=re.I)
        text = re.sub(pattern, names[0], text, flags=re.I)
    if len(result) > 2:
        text = re.sub(r"\bboth (?:of the )?ingredients\b", "all the ingredients", text, flags=re.I)
    text = re.sub(r"Crush the bitters and add to ice", "Add the bitters to the ice", text)
    # הסירופ נכנס לשייקר עם השאר: הוא לא נמזג בסוף עם היין, ולא שוטפים בו את הכוס
    text = re.sub(r"(except the red wine) and sugar syrup", r"\1", text)
    text = re.sub(r"Rinse a chilled glass with the sugar syrup and pour out the excess\.\s*", "", text)
    return result, _add_everyday_steps(_collapse_repeats(text), added, result)


def display_name(original, ingredient):
    """שם כללי במקום מותג. פירות, ביצים ותבלינים נשארים כפי שנכתבו."""
    if ingredient is None:
        return original
    if ingredient.show:
        return ingredient.show
    keep = ingredient.staple or ingredient.key in (
        "Fresh Fruit", "Warm Spices", "Fresh Herbs", "Chocolate", "Cream", "Mint", "Lemon Juice", "Lime Juice",
        "Orange Juice", "Pineapple Juice", "Apple Juice", "Pomegranate or Cherry Juice", "Peach Puree",
        "Worcestershire or Soy Sauce")
    if keep:
        clean = re.sub(r"\b(freshly squeezed|fresh squeezed|fresh)\b\s*", "", original, flags=re.I).strip()
        return clean[:1].upper() + clean[1:]
    return ingredient.key


_BRANDS = re.compile(
    r"\b(cointreau|triple sec|grand marnier|(?:blue |orange )?cura[cç]ao|kahl[uú]a|tia maria|bailey'?s|chambord|galliano|irish cream|raspberry liqueur|"
    r"sambuc+a|midori|firewater|goldschl[aä]e?ger|bombay sapphire|captain morgan'?s|disaronno|the irishman|advocaat|pisang ambon|finlandia|everclear|(?:peppermint|butterscotch|peach|strawberry|blueberry|apple) schnapps|(?:cherry|apricot|blackberry) brandy|kaluha|maker'?s mark|smirnoff|southern comfort|yukon jack|apfelkorn|passoa|peychaud(?:'|’)?s|mountain dew|sweet (?:and|&) sour|sour mix|malibu|frangelico|amaretto|(?:cherry )?heering|cr[eè]me de \w+|chartreuse|b[eé]n[eé]dictine|drambuie|"
    r"pernod|absinthe|ricard|ouzo|pastis|guinness|fresca|oreo|lillet|bacardi|coca-cola|coke|sprite|7-up|jack daniels|wild turkey|crown royal|jim beam|"
    r"scotch|bourbon|rye|cognac|cacha[cç]a|orgeat|absolut|dr\.? pepper|godiva|angostura|fernet|cynar|"
    r"falernum|hot damn|prosecco|champagne|surge|kool-aid|zima|bailey|triple-sec)\b"
    r"(?:\s+(?:irish cream|raspberry liqueur|liqueur|liquou?r|cream|citron|kurant|peppar|mandrin|100|mix|gin|branca|rum|vodka|whisk(?:e)?y|bitters|brandy|syrup|limon|wine|blanc))?"
    r"(?!\s+(?:glass|flute|coupe|saucer))", re.I)


def plain_text(text):
    """מחליף שמות מותגים בהוראות ההכנה בשם הכללי, כדי שיתאימו לרשימת המרכיבים"""
    def swap(match):
        ingredient = identify(match.group(0))
        if ingredient is None:
            return match.group(0)
        return re.sub(r"\s*\(.*?\)", "", display_name(match.group(0), ingredient).split(" or ")[0]).lower().replace("peychaud", "Peychaud")
    return _collapse_repeats(_BRANDS.sub(swap, unicodedata.normalize("NFC", text)))


def _collapse_repeats(text):
    """'orange liqueur, orange liqueur' ו-'vodka (vodka)' נוצרים כששני מותגים מקבלים אותו שם כללי"""
    return _REPEATS.sub(r"\1", text)


_REPEATS = re.compile(
    r"\b((?:[a-zç]+(?: [a-zç]+)? )?(?:liqueur|syrup)|vodka|whiskey|gin|bitters|cola|white rum|dark rum|brandy|lemon-lime soda|sparkling wine|honey|campari|red wine|white wine)"
    r"(?:(?:\s*,\s*(?:and\s+|or\s+)?|\s+or\s+|\s+and\s+(?:the\s+)?|\s*\((?:or\s+)?|\s+)\1\b\)?)+", re.I)


def identify(name):
    """מזהה מרכיב לפי שמו החופשי. מחזיר None אם הוא לא מוכר."""
    name = unicodedata.normalize("NFC", name)
    for rx, ingredient in _COMPILED:
        if rx.search(name):
            return ingredient
    return None


def has_ingredient(needed_key, owned_keys):
    return needed_key in owned_keys or bool(_ACCEPTS.get(needed_key, set()) & owned_keys)


# ====================================================================
# המרת כמויות חופשיות למיליליטרים
# ====================================================================
_NUM = r"(?:\d+\s+\d+/\d+|\d+/\d+|\d*\.\d+|\d+)"
_QTY = re.compile(rf"({_NUM})(?:\s*(?:-|to|or)\s*({_NUM}))?")
_UNITS = [
    (r"ml\b", 1), (r"c[lL]\b", 10), (r"dl\b", 100), (r"(fl )?oz\b", 30),
    (r"bar spoons?|tea ?spoons?|tsp", 5), (r"table ?spoons?|tbl?sp", 15),
    (r"dash(es)?\b", .9), (r"drops?\b", .05), (r"pinch(es)?\b", .3), (r"splash(es)?\b", 15),
    (r"shots?\b", 40), (r"jiggers?\b|measures?\b", 45), (r"parts?\b", 30),
    (r"cups?\b", 240), (r"pints?\b", 473), (r"qt\b", 946), (r"gal\b", 3785), (r"(?<![a-z])l\b", 1000),
    (r"small bottle", 330), (r"fifth|bottles?\b", 750), (r"cans?\b", 330), (r"glass", 200),
    (r"scoops?\b", 60), (r"gr\b", 1), (r"lb\b", 450), (r"packages?\b", 40),
]
_UNITS = [(re.compile(rx, re.I), ml) for rx, ml in _UNITS]


def _number(text):
    total = 0.0
    for part in text.split():
        top, _, bottom = part.partition("/")
        total += float(top) / float(bottom or 1)
    return total


def _ascii_fractions(text):
    """'3½' -> '3 1/2'"""
    for sign, plain in {"½": "1/2", "¼": "1/4", "¾": "3/4", "⅓": "1/3", "⅔": "2/3"}.items():
        text = re.sub(rf"\s*{sign}", f" {plain}", text)
    return re.sub(r"\s+", " ", text).strip()


def measure_to_ml(measure, ingredient, name=""):
    """'1 1/2 oz' -> 45, 'Juice of 1/2' (לימון) -> 22.5, 'Top up with' -> 90"""
    text = _ascii_fractions(measure or "")
    low = text.lower()
    if ingredient.staple and ingredient.key not in ("Water", "Black Pepper"):  # מים כן מדללים
        return 0.0
    is_fruit = ingredient.key in ("Lemon Juice", "Lime Juice", "Orange Juice", "Grapefruit Juice")
    if "glass" not in low and re.search(r"top|fill", low):
        if ingredient.category == EXTRA:
            return 0.0  # אגוז מוסקט "מלמעלה" הוא קישוט
        return 15.0 if ingredient.key in ("Lemon Juice", "Lime Juice") else 90.0  # לימון סחוט מוסיפים מעט
    match = _QTY.search(low)
    amount = 1.0
    if match:
        amount = _number(match.group(1))
        if match.group(2):
            amount = (amount + _number(match.group(2))) / 2
    elif "few" in low:
        amount = 3.0

    if "juice of" in low and "wedge" not in low:
        return amount * ingredient.piece_ml
    if re.search(r"twist|garnish|rim|strip|sprig|lea(f|ves)", low):
        return 0.0
    if is_fruit and re.search(r"wedge|slice|squeeze", low):
        return 0.0 if "slice" in low or not match and "wedge" in low else amount * 5.0
    if re.search(r"wedge|slice", low) and ingredient.key in ("Pineapple Juice", "Apple Juice"):
        return 0.0
    if ingredient.key in ("Beer",) and "bottle" in low:
        return amount * ingredient.piece_ml
    if ingredient.key == "Coffee" and "instant" in low:
        amount *= 6  # אבקה מרוכזת, לא קפה מוכן
    for rx, ml in _UNITS:
        if rx.search(low):
            return amount * ml
    if not match and not re.search(r"few|fresh|strong|whole", low):
        # אין כמות: קישוט כשמדובר בפרי, כמות סמלית בתבלין, השלמה במשקה קל
        if is_fruit:
            if ingredient.sugar > .1:  # תערובת חמוצה-מתוקה היא חלק מהמשקה ולא קישוט
                return 45.0
            if "juice" not in name.lower():
                return 0.0
            return 15.0 if ingredient.key in ("Lemon Juice", "Lime Juice") else 90.0
        if ingredient.category == SPIRIT:
            return 40.0
        if ingredient.category == SWEET:
            return ingredient.piece_ml or 15.0
        if ingredient.category == JUICE:
            return ingredient.piece_ml or 60.0
        if ingredient.category == LIQUEUR:
            return ingredient.piece_ml or 30.0
        return min(ingredient.piece_ml, 2.0)
    # "1/2" ליד קפה או מיץ הוא חלק יחסי מהמשקה, כמו אצל שאר המרכיבים באותו מתכון
    if re.fullmatch(r"\d+/\d+", text) and (ingredient.key in ("Coffee", "Beer") or "juice" in name.lower()):
        return amount * 30.0
    if ingredient.piece_ml:
        return amount * ingredient.piece_ml
    if ingredient.category == EXTRA:
        return 0.0
    # מספר ללא יחידה: "90 Pineapple Juice" הוא מ"ל, "1/3" הוא חלק יחסי
    return amount if amount >= 10 else amount * 30.0


# דברים שסופרים ולא מוזגים: נשארים ביחידות שלהם גם כשיש הערכת נפח
_COUNTED = {"Egg", "Warm Spices", "Fresh Ginger", "Mint", "Fresh Herbs", "Olive", "Cucumber", "Fresh Fruit", "Butter",
            "Wormwood", "Chocolate", "Jelly Powder", "Hot Sauce / Chili", "Vanilla"}
_EXACT = re.compile(r"\d\s*(?:ml|c[lL]|dl|oz|l|L|qt|gal|pint)\b|\d\s*(?:cups?|fifth)\b")
_VOLUME = re.compile(r"\b(?:ml|cl|dl|oz|l|qt|gal|pints?|cups?|shots?|jiggers?|measures?|parts?|fifth|bottles?|cans?|tsp|tea ?spoons?|tbl?sp|table ?spoons?)\b", re.I)


def _format_ml(ml):
    return f"{round(ml) if ml >= 10 else round(ml, 1):g} ml"


def _tidy_amount(text):
    """"1 twist of" -> "1 twist", "Garnish with" -> "for garnish": הכמות עומדת לבד, בלי המצרך אחריה"""
    text = re.sub(r"\s+(?:of|with)$", "", text)
    low = text.lower()
    if low in ("coarse", "ground"):
        return "to taste"
    if low == "garnish":
        return "for garnish"
    return re.sub(r"^few\b", "a few", low) if text[:1].isalpha() else text


def recipe_amount(measure, ingredient, name=""):
    """הכמות כפי שמוצגת במתכון, אחרי ניקוי של שאריות משפט"""
    return _tidy_amount(_recipe_amount(measure, ingredient, name))


def _recipe_amount(measure, ingredient, name):
    """הכמות כפי שמוצגת במתכון: במ"ל לכל מה שמוזגים. '1 1/2 oz' -> '45 ml', '2 dashes' -> '2 ml (2 dashes)'"""
    text = _ascii_fractions(measure or "").strip(" ,")
    low = text.lower()
    if ingredient is None or ingredient.staple and ingredient.key != "Water":
        if ingredient and ingredient.key == "Ice":
            return "as needed" if low in ("", "cubes", "add", "over", "to taste", "fill", "fill with") else text
        return text or ("for garnish" if ingredient and ingredient.key in ("Citrus Peel", "Cherry") else "to taste")
    ml = measure_to_ml(text, ingredient, name)
    if "instant" in low:
        ml /= 6  # החישוב לטעם מגדיל אבקה מרוכזת, אבל במתכון מופיעה האבקה עצמה
    weight = re.search(rf"({_NUM})\s*(gr|lb|oz)\b", low)
    solid = ingredient.key in ("Chocolate", "Fresh Fruit") and not re.search(r"syrup|juice", name.lower())
    if weight and (weight.group(2) != "oz" or solid):
        return f"{round(_number(weight.group(1)) * {'gr': 1, 'lb': 450, 'oz': 28}[weight.group(2)])} g"
    if ingredient.key in _COUNTED and not _VOLUME.search(low):
        return text or "to taste"
    if low == "to taste":
        return text
    if not ml or re.search(r"\bwedges?\b", low):
        return text or ("as needed" if ingredient.key == "Water" else "for garnish")
    if _EXACT.search(text) or re.search(r"\b(shots?|jiggers?|measures?|parts?)\b", low):
        return _format_ml(ml)
    if not text or not re.search(r"\d", text) and not re.search(r"dash|splash|top|fill|pinch|few", low):
        return f"about {_format_ml(ml)}"
    note = {"top": "top up", "top up with": "top up", "top with": "top up", "fill with": "top up", "fill up with": "top up"}.get(low, text)
    if re.fullmatch(r"[\d\s./-]+", text):  # מספר בלי יחידה: פרי שלם, או חלק יחסי
        whole = re.search(r"lemon|lime|orange|grapefruit|pineapple|apple", name.lower())
        if whole and "juice" not in name.lower():
            return f"about {_format_ml(ml)} ({text} whole)"
        return _format_ml(ml)
    if note == "top up" and ingredient.key in ("Lemon Juice", "Lime Juice"):
        note = "a splash"
    note = re.sub(r"\s+of$", "", note).lower()
    spoon = re.search(r"spoon|tsp|tbl?sp", low)
    return f"{'' if spoon else 'about '}{_format_ml(ml)} ({note})"


def text_to_ml(text):
    """ממיר כמויות באונקיות ובס"ל/סנטיליטר בתוך הוראות ההכנה למ"ל"""
    # כוס מידה אמריקאית. "כוס קרח" נשארת, כי קרח לא מודדים במ"ל
    text = re.sub(rf"({_NUM})[\s-]*cups?\b(?!\s+(?:of\s+)?(?:crushed\s+)?ice)",
                  lambda m: _format_ml(_number(m.group(1)) * 240), _ascii_fractions(text), flags=re.I)

    def swap(match):
        unit = {"c": 10, "o": 30, "s": 40, "j": 45}[match.group(2)[0].lower()]
        return _format_ml(_number(match.group(1)) * unit)
    return re.sub(rf"({_NUM})[\s-]*(?:fl\.? )?(oz|ounces?|cl|shots?(?! glass)|jiggers?)\b\.?", swap, text, flags=re.I)


def preparation_steps(text):
    """מפצל את הוראות ההכנה לשלבים קצרים"""
    text = re.sub(r"\boz\.", "oz", re.sub(r"\s+", " ", text)).strip()
    # גם "מזגו 2) נערו 3) סננו" ו-"סננו. 2. הגישו" הם שלבים נפרדים
    text = re.sub(r"\s+\d\s?(?:\)|[.-](?=\s+[A-Z]))\s*(?=[A-Z])", " \n", text)
    parts = re.split(r"\s*\n|(?<=[.!?])\s+(?=[A-Z(])|(?<=[a-z][.!])(?=[A-Z])", text)
    steps = []
    for part in (re.sub(r"^\s*(?:\d+\s*[).:-]\s*|step \d+:?\s*)", "", p, flags=re.I).strip() for p in parts):
        if re.search(r"[A-Za-z]{2}", part):
            steps.append(part[:1].upper() + part[1:])
    return steps


_NOTE = re.compile(r"^(notes?\b|makes \d|makes about|serves \d|serves two|\([^)]*\)[.!]?$|do not\b|don'?t\b|never\b|if |optional|tip:|for an? |also known|\*)", re.I)


def split_notes(steps):
    """
    מפריד הוראות מיוחדות (הערות, "אל תוסיפו קרח", "אם רוצים...") משלבי ההכנה.
    כל מה שאחרי NOTE שייך להערה.
    """
    main, notes, in_note = [], [], False
    for step in steps:
        in_note = in_note or bool(re.match(r"notes?\b", step, re.I))
        if in_note or _NOTE.match(step):
            clean = re.sub(r"^notes?\s*[:\-]?\s*|^\*\s*", "", step, flags=re.I)
            if clean:
                notes.append(clean[:1].upper() + clean[1:])
        else:
            main.append(step)
    return (main, notes) if main else (steps, [])


# ====================================================================
# פרופיל הטעם
# ====================================================================
_DILUTION = 1.2  # קרח נמס בזמן ניעור או בחישה
_CREAMY = {"Cream", "Milk", "Cream Liqueur", "Ice Cream"}


def _curve(amount):
    """עקומה עולה תמיד שמתמתנת לקראת 10, כמו תפיסת טעם"""
    return 10 * (1 - math.exp(-amount))


def flavor_profile(parts):
    """
    parts: רשימת (Ingredient, ml).
    מחזיר ({ציר: 0-10}, אחוז אלכוהול משוער בכוס).

    הקבועים כוונו מול דירוג עיוור של כל הקטלוג. המכנים מבטאים מיסוך בין טעמים:
    סוכר מרכך חמיצות, מרירות ואלכוהול, וחומצה ושמנת מרככות גם הן.
    """
    volume = sum(ml for _, ml in parts) * _DILUTION
    if volume <= 0:
        return {axis: 0.0 for axis in AXES}, 0.0

    def per_100(attribute):
        return 100 * sum(getattr(ing, attribute) * ml for ing, ml in parts) / volume

    sugar, acid, abv = per_100("sugar"), per_100("acid"), per_100("abv")
    bitter, spice = per_100("bitter") / 100, per_100("spice") / 100
    creamy = 100 * sum(ml for ing, ml in parts if ing.key in _CREAMY) / volume
    profile = {
        "sweet": _curve((sugar + 0.03 * min(abv, 20)) / (11.2 * (1 + 0.15 * acid))),
        "sour": _curve(acid / (1.26 * (1 + 0.0105 * sugar))),
        "bitter": _curve((bitter + 0.02 * abv) / (5.6 * (1 + 0.02 * sugar))),
        "strong": _curve(abv / 19.9 / (1 + 0.0075 * sugar + 0.0053 * creamy)),
        "spicy": _curve(math.sqrt(spice / 4.1)),
    }
    return {axis: round(value, 1) for axis, value in profile.items()}, round(abv, 1)


_COOLED = re.compile(r"\bice[ds]?\b|shak|stir|blend|frozen|on the rocks|chill", re.I)


_NO_ICE = re.compile(r"\b(?:no|without)(?: any)? ice\b|do not stir", re.I)
_HOT = re.compile(r"\b(?:hot|warm)\b(?: \w+)? (?:coffee|tea|chocolate)|hot espresso|pre-?heated|heatproof|low heat", re.I)  # במשקה חם "stir" ו-"chilled cream" הם לא קרח
_ICED = re.compile(r"\bice[ds]?\b|shak|blend|frozen|on the rocks", re.I)
_DISSOLVED = 0.6  # סוכר ואבקה מוסיפים לנוזל רק חלק מהנפח שלהם


def served_abv(pours, preparation, batch):
    """
    אחוז האלכוהול בכוס. pours: [(Ingredient, מ"ל, האם אבקה)].
    ב-flavor_profile יש תמיד מים מקרח שנמס, אבל שוט או ליקר ביתי נמזגים בלי קרח. הטעם נשאר לפי ההנחה ההיא, כי עליה כוונו הקבועים.
    """
    volume = sum(ml * _DISSOLVED if powder or ing.show == "Sugar" else ml for ing, ml, powder in pours)
    text = re.sub(r"For the cold version[^.]*\.?", "", _NO_ICE.sub("", preparation), flags=re.I)
    hot = _HOT.search(text) or any(ing.key in ("Coffee", "Tea") for ing, _, _ in pours)
    cooled = (_ICED if hot else _COOLED).search(text)
    if not batch and (any(ing.key == "Ice" for ing, _, _ in pours) or cooled):
        volume = sum(ml for _, ml, _ in pours) * _DILUTION
    return round(100 * sum(ing.abv * ml for ing, ml, _ in pours) / volume, 1) if volume else 0.0


def flavor_tags(profile):
    """תוויות קצרות לכרטיס, מהטעם הדומיננטי ומטה"""
    limits = {"sweet": 4.5, "sour": 3.8, "bitter": 3.5, "strong": 6.5, "spicy": 3}
    tags = sorted((a for a in AXES if profile[a] >= limits[a]), key=lambda a: -profile[a])
    return [AXIS_LABELS[a] for a in tags[:3]] or ["Mild"]


def rating(value):
    """הציון שמוצג למשתמש: מספר שלם 1-10, כש-1 הוא "כמעט ולא מורגש\""""
    return max(1, min(10, round(value)))


_UNCHOSEN_WEIGHT = 0.5  # פחות מהמשקל הקטן ביותר של טעם שנבחר (1)
_UNCHOSEN_LIMIT = 5     # טעם שלא נבחר מפריע רק כשהוא חזק מזה


def flavor_fit(profile, targets):
    """
    0-100: מדד ההתאמה בין המשקה לטעמים שהמשתמש ביקש.
    המשקל של טעם שנבחר הוא הדירוג שלו, ולכן דירוגים שווים שוקלים שווה. גם דירוג נמוך ("לא מתוק")
    הוא בקשה, ולכן המשקל הוא לפחות 5. חוזק 0 ("ללא אלכוהול") הוא סינון בחיפוש, לא טעם.
    טעם שלא נבחר שוקל מעט, ומוריד ציון רק כשהוא משתלט על המשקה.
    """
    if not targets:
        return None
    total = weights = 0
    for axis in AXES:
        value = max(1, profile[axis])
        if axis in targets:
            if axis == "strong" and targets[axis] == 0:
                continue
            weight, gap = max(5, targets[axis]), value - max(1, targets[axis])
        else:
            weight, gap = _UNCHOSEN_WEIGHT, max(0, value - _UNCHOSEN_LIMIT)
        total += weight * gap ** 2
        weights += weight
    return round(100 * max(0.0, 1 - math.sqrt(total / weights) / 7))
