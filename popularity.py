# popularity.py
"""
כמה כל קוקטייל מוכר: Classic, Popular, Uncommon או Rare Gem.

אין במאגר נתון של פופולריות, ולכן הדירוג נקבע לפי כללים קבועים. הראשון שמתאים קובע:
1. Classic:  השם ברשימת הקלאסיקות.
2. Popular:  השם ברשימת המוכרים.
3. Rare Gem: יש בו מצרך שאין לרוב האנשים בבית, או מצרך שמופיע ב-RARE_SHARE מהמשקאות או פחות.
4. Uncommon: כל השאר.

רק הרשימות קובעות שמשקה מוכר. מצרכים נפוצים לא מעידים על כך (כל אחד יכול לערבב וודקה ולימון),
ולכן שכיחות המצרכים רק מפרידה בין Uncommon ל-Rare Gem. גם מקור IBA לא מספיק, כי יש שם משקאות נידחים.
"""

CLASSIC, POPULAR, UNCOMMON, RARE_GEM = "Classic", "Popular", "Uncommon", "Rare Gem"
RARE_SHARE = 0.02

CLASSICS = frozenset({
    "Alexander", "Americano", "Bellini", "Black Russian", "Bloody Mary", "Caipirinha", "Cosmopolitan", "Cuba Libre",
    "Daiquiri", "Dry Martini", "Espresso Martini", "French 75", "Gimlet", "Gin Fizz", "Gin Tonic", "Irish Coffee",
    "Kir", "Long Island Iced Tea", "Mai-Tai", "Manhattan", "Margarita", "Mimosa", "Mint Julep", "Mojito",
    "Moscow Mule", "Negroni", "Old Fashioned", "Pina Colada", "Pisco Sour", "Sangria", "Sazerac", "Screwdriver",
    "Sex on the Beach", "Sidecar", "Singapore Sling", "Spritz", "Tequila Sunrise", "Tom Collins", "Vodka Martini",
    "Whiskey Sour", "White Lady", "White Russian",
})
WELL_KNOWN = frozenset({
    "Alabama Slammer", "Amaretto Sour", "Aviation", "B-52", "Baby Guinness", "Bee’s Knees", "Boulevardier", "Bramble",
    "Champagne Cocktail", "Clover Club", "Corpse Reviver #2", "Dark ‘N’ Stormy", "Dirty Martini", "French Martini",
    "Garibaldi", "Gin Rickey", "Godfather", "Grasshopper", "Greyhound", "Harvey Wallbanger", "Hemingway Special",
    "Hot Toddy", "John Collins", "Jungle Bird", "Kamikaze", "Kir Royale", "Last Word", "Lemon Drop Martini",
    "Michelada", "Mudslinger", "Mulled Wine", "New York Sour", "Paloma", "Paper Plane", "Penicillin",
    "Porn Star Martini", "Radler", "Rum Punch", "Rusty Nail", "Salty Dog", "Sea Breeze", "Stinger",
    "Strawberry Daiquiri", "Tequila Slammer", "Tommy’s Margarita", "Vesper", "Vieux Carré", "Vodka Tonic", "Zombie",
})


def tier(name, needed, counts, total, special=frozenset()):
    """
    needed: המצרכים שהמשקה דורש. counts: בכמה משקאות מופיע כל מצרך, מתוך total.
    special: מצרכים שאין לרוב האנשים בבית (flavor_engine.SPECIAL).
    """
    if name in CLASSICS:
        return CLASSIC
    if name in WELL_KNOWN:
        return POPULAR
    if set(needed) & set(special):
        return RARE_GEM
    if any(counts[key] <= total * RARE_SHARE for key in needed):
        return RARE_GEM
    return UNCOMMON
