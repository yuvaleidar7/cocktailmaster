// planner.js
// התכנון ורשימת הקניות: חישובים בלבד, בלי גישה לדף, ולכן אפשר לבדוק אותם גם ב-Node (test_planner.js).
//
// משקה בתכנון: { name, version, servings, yield, yield_unit, items }
//   servings = כמה מנות רוצים. yield = כמה מנות יוצאות מהמתכון כפי שנכתב. items = שורות מ-shopping.py.
'use strict';

const Planner = (() => {
    // ---------- הגדרות: גדלים ואריזות. כאן משנים כשבחנות יש גדלים אחרים ----------
    const BOTTLE_SIZES = {
        spirit: [700, 1000, 1500],
        liqueur: [700, 1000],
        wine: [750, 1500],
        syrup: [700, 1000],
        mixer: [1000, 1500],
        beer: [330],
        bitters: [200],
        sauce: [150],
        cream: [250, 500],
        other: [700, 750, 1000, 1500],
    };
    // כמה מכיל כל מה שלא נמכר בבקבוק
    const PACKS = {
        pack: { one: 'pack', many: 'packs', package: 1, g: 500, tsp: 40, piece: 20, stick: 10, pod: 30, ml: 2000 },
        spice: { one: 'pack', many: 'packs', g: 50, piece: 200, stick: 10, pod: 30, tsp: 15, ml: 75 },
        berry: { one: 'pack', many: 'packs', g: 250, ml: 400, piece: 20, slice: 60 },
        herb: { one: 'bunch', many: 'bunches', sprig: 10, leaf: 40 },
        jar: { one: 'jar', many: 'jars', piece: 30, ml: 200, slice: 30 },
        root: { one: 'piece', many: 'pieces', piece: 1, slice: 20, chunk: 5, ml: 60 },
        tub: { one: 'tub', many: 'tubs', ml: 500 },
    };
    const SMALL_ML = { dash: 0.9, drop: 0.05, pinch: 0.3 };  // כמו ב-flavor_engine.py
    const PER_FRUIT = { slice: 8, wedge: 8, chunk: 40 };
    const PEELS_PER_FRUIT = 4;
    const PINEAPPLE_ML = 800;  // ב-flavor_engine היחידה של אננס היא קובייה אחת ולא פרי שלם
    const MAX_SERVINGS = 99;  // ברירת המחדל היא תמיד מנה אחת, והמשתמש יכול לבחור 2-99
    const PLAN_VERSION = 1;
    const PLAIN_COUNT = new Set(['piece', 'yolk', 'white']);  // "2" ולא "2 yolks": במתכון המילה כבר בשם
    const PLURALS = { dash: 'dashes', pinch: 'pinches', leaf: 'leaves' };

    // ---------- מספרים וטקסט ----------
    const isObject = value => typeof value === 'object' && value !== null && !Array.isArray(value);
    const roundUp = value => Math.ceil(value - 1e-6);  // בלי זה 0.1 + 0.2 היה מוסיף בקבוק מיותר

    function number(value) {
        let digits = 2;
        if (value >= 10) digits = 0;
        else if (value >= 1) digits = 1;
        return value.toLocaleString('en-US', { maximumFractionDigits: digits });
    }

    function formatMl(ml) {
        const text = `${number(ml)} ml`;
        if (Math.round(ml) >= 1000) {
            return `${text} (${(ml / 1000).toLocaleString('en-US', { maximumFractionDigits: 2 })} L)`;
        }
        return text;
    }

    function formatAmount(unit, amount) {
        if (unit === 'ml') return formatMl(amount);
        if (unit === 'g') return `${number(amount)} g`;
        if (unit === 'tsp') return `${number(amount)} tsp`;
        if (PLAIN_COUNT.has(unit)) return number(amount);
        if (amount <= 1) return `${number(amount)} ${unit}`;
        return `${number(amount)} ${PLURALS[unit] || `${unit}s`}`;
    }

    function clampServings(value) {
        const whole = Math.round(Number(value));
        if (!Number.isFinite(whole) || whole < 1) return 1;
        return Math.min(whole, MAX_SERVINGS);
    }

    // ---------- מתכון לפי מספר מנות ----------
    // פי כמה להכפיל את המתכון. ליקר ביתי נספר לפי הכנות שלמות, ולכן yield שלו הוא 1
    function scaleFactor(recipe, servings) {
        return clampServings(servings) / recipe.yield;
    }

    // "1 cup crushed" פי 3 -> "3 cups crushed". טקסט בלי מספר בתחילתו לא משתנה
    function scaleText(text, factor) {
        if (Math.abs(factor - 1) < 1e-9) return text;
        const value = part => {
            const [top, bottom = 1] = part.split('/');
            return top / bottom * factor;
        };
        let count = 0;
        const scaled = text.replace(/^(about )?(\d+(?:\.\d+|\/\d+)?)(?:-(\d+))?(?![\d.])/, (_, about = '', from, to) => {
            count = value(to || from);
            const range = to ? `${fraction(value(from))}-${fraction(count)}` : fraction(count);
            return about + range;
        });
        if (count > 1) return scaled.replace(/\b(cup|cube)\b/, '$1s').replace(/\bglass\b/, 'glasses');
        return scaled;
    }

    // שורות באותו סדר כמו במתכון. מה שאין לו מספר נשאר בנוסח המקורי
    function scaleRecipe(recipe, servings) {
        const factor = scaleFactor(recipe, servings);
        return recipe.items.map(item => {
            const line = { name: item.name, amount: item.amount * factor, unit: item.unit, approx: item.approx };
            if (item.unit === 'as_needed' || item.unit === 'unknown') {
                line.amount = 0;
                line.text = scaleText(item.text || 'as needed', factor);
            } else {
                line.text = formatAmount(item.unit, line.amount);
                if (item.approx) line.text = `about ${line.text}`;
            }
            return line;
        });
    }

    // ---------- יחידות תצוגה: מ"ל, אונקיות או יחסים ----------
    const UNITS = ['ml', 'oz', 'parts'];
    const OZ_ML = 30;  // כמו ב-flavor_engine.py
    const TSP_ML = 5;
    const FRACTIONS = [[0, ''], [1 / 4, '¼'], [1 / 3, '⅓'], [1 / 2, '½'], [2 / 3, '⅔'], [3 / 4, '¾'], [1, '']];
    const STEP_ML = 5;         // כל כמות במ"ל מוצגת בכפולות של 5
    const GOOD_ERROR = 0.04;   // סטייה כזאת ביחס בין מצרכים לא מורגשת
    const MAX_RESIZE = 0.2;    // עד כמה מותר להגדיל או להקטין את כל המשקה כדי שהיחס יישמר
    const MIN_PART_ML = 10;    // פחות מזה (כפית, דאש) לא קובע את גודל החלק
    const MAX_PARTS = 12;      // מצרך שקטן יותר מ-1/12 מהגדול ביותר נשאר במ"ל

    // 1.52 -> "1½". מעל 10 מעגלים למספר שלם
    function fraction(value) {
        if (value >= 10) return number(Math.round(value));
        const whole = Math.floor(value + 1e-9), rest = value - whole;
        let best = FRACTIONS[0];
        for (const option of FRACTIONS) {
            if (Math.abs(option[0] - rest) < Math.abs(best[0] - rest)) best = option;
        }
        if (best[0] === 1) return String(whole + 1);
        if (!whole) return best[1] || '0';
        return `${whole}${best[1]}`;
    }

    // לפי מה שכתוב ולא לפי המספר המדויק: 1.05 מוצג כ-"1", ולכן "1 part"
    const isPlural = text => !/^(?:0|1|[⅛¼⅓½⅔¾])$/.test(text);

    function formatOz(ml) {
        if (ml >= OZ_ML / 4 - 0.01) return `${fraction(ml / OZ_ML)} oz`;
        return formatSpoon(ml);
    }

    function formatSpoon(ml) {
        if (ml >= TSP_ML * 0.19) return `${fraction(Math.max(ml / TSP_ML, 0.25))} tsp`;
        if (ml >= TSP_ML / 10) return '⅛ tsp';
        return 'a dash';
    }

    function formatParts(ml, partMl) {
        const text = fraction(ml / partMl);
        return `${text} ${isPlural(text) ? 'parts' : 'part'}`;
    }

    // "½" ולא "0.5". כמות זעירה ממתכון של קנקן היא קמצוץ
    function formatCount(unit, amount) {
        if (unit === 'g') return formatAmount(unit, amount);
        if (unit === 'tsp') {
            if (amount < 0.1) return 'a pinch';
            if (amount < 0.19) return '⅛ tsp';
            return `${fraction(Math.max(amount, 0.25))} tsp`;
        }
        // פחות מרבע חבילה או קליפה: אומרים שזה פחות, ולא מעגלים כלפי מעלה
        const text = amount < 0.2 ? 'less than ¼' : fraction(Math.max(amount, 0.25));
        if (PLAIN_COUNT.has(unit)) return text;
        if (!isPlural(text) || amount < 0.2) return `${text} ${unit}`;
        return `${text} ${PLURALS[unit] || `${unit}s`}`;
    }

    // חלק אחד = המצרך הנוזלי הקטן ביותר. "השלמה" משוערת קובעת רק כשאין כמות מדויקת
    function partSize(pours) {
        if (pours.filter(pour => pour.ml >= MIN_PART_ML).length < 2) return 0;  // אין יחס כשיש רק נוזל אחד
        const largest = Math.max(0, ...pours.map(pour => pour.ml));
        const big = pours.filter(pour => pour.ml >= MIN_PART_ML && pour.ml * MAX_PARTS >= largest);
        const exact = big.filter(pour => !pour.approx);
        if (exact.length) return Math.min(...exact.map(pour => pour.ml));
        if (big.length) return Math.min(...big.map(pour => pour.ml));
        return 0;
    }

    const pourMl = item => {
        if (item.volume_ml) return item.volume_ml;
        if (item.unit === 'ml') return item.amount;
        return 0;
    };

    const roundMl = ml => Math.round(ml / STEP_ML) * STEP_ML;

    /*
     * 45 ו-22.5 הם יחס של 2:1, אבל עיגול של כל אחד לבד נותן 45 ו-25. לכן כשהעיגול פוגע ביחס
     * משנים מעט את כל המשקה יחד: 40 ו-20. מחזיר פי כמה להכפיל את הנוזלים לפני העיגול.
     */
    function resizeForRounding(volumes) {
        const pours = volumes.filter(ml => ml >= MIN_PART_ML);
        // כמה היחס בין שני מצרכים כלשהם עלול להשתנות: 0 = היחס נשמר בדיוק
        const error = scale => {
            const changes = pours.map(ml => roundMl(ml * scale) / ml);
            return Math.max(...changes) / Math.min(...changes) - 1;
        };
        if (pours.length < 2) return 1;
        // רוב הכמויות כבר עגולות: משאירים את המשקה כמו במקור, ורק הכמות החריגה מתעגלת
        const clean = pours.filter(ml => Math.abs(ml - roundMl(ml)) < 0.01).length;
        if (clean * 2 > pours.length) return 1;
        if (error(1) <= GOOD_ERROR) return 1;
        // בכמות גדולה 5 מ"ל זניחים, ולכן מותר פחות שינוי. אחרת 4 ו-5 מנות היו מקבלות אותן כמויות
        const maxResize = MAX_RESIZE * Math.min(1, 60 / Math.max(...pours));
        let best = 1, bestCost = error(1);
        for (const ml of pours) {
            const from = Math.ceil(ml * (1 - maxResize) / STEP_ML), to = Math.floor(ml * (1 + maxResize) / STEP_ML);
            for (let steps = from; steps <= to; steps += 1) {
                const scale = steps * STEP_ML / ml;
                const cost = error(scale) + Math.abs(scale - 1) / 4;  // עדיף שינוי קטן
                if (cost < bestCost - 1e-9) {
                    best = scale;
                    bestCost = cost;
                }
            }
        }
        return best;
    }

    // פחות מ-10 מ"ל: 5 מ"ל, או כפיות כשעיגול ל-5 היה משנה את הטעם (7.5 מ"ל הם 1½ כפיות)
    function formatPour(ml) {
        if (ml >= MIN_PART_ML) return formatMl(roundMl(ml));
        if (Math.abs(ml - STEP_ML) <= STEP_ML / 10) return formatMl(STEP_ML);
        return formatSpoon(ml);
    }

    /*
     * המתכון כפי שמציגים אותו, למספר מנות וליחידה שנבחרו.
     * lines: טקסט לכל מצרך, באותו סדר כמו במתכון. part: כמה מ"ל הוא חלק אחד, למספר המנות שנבחר (0 = אין).
     * ליקר ביתי מוצג תמיד כהכנה שלמה, כי אין לו מספר מנות.
     */
    // פרי שלם וקוביות סוכר סופרים: "Lime: 1" ולא "about 28 ml"
    function countWhole(item, amount) {
        const text = amount < 0.2 ? 'less than ¼' : fraction(amount);
        if (item.kind === 'citrus') return text;
        return `${text} ${isPlural(text) ? 'cubes' : 'cube'}`;
    }

    function recipeAmounts(recipe, servings, unit) {
        let count = servings;
        if (recipe.yield_unit === 'batch') count = 1;
        const factor = scaleFactor(recipe, count);
        let base = 0;
        if (unit === 'parts') {
            base = partSize(recipe.items.filter(item => !item.whole).map(item => ({ ml: pourMl(item), approx: item.approx })));
        }
        const exact = recipe.items.filter(item => !item.approx && !item.whole).map(item => pourMl(item) * factor);
        const resize = resizeForRounding(exact);
        const lines = scaleRecipe(recipe, count).map((line, index) => {
            const item = recipe.items[index], ml = pourMl(item);
            if (item.whole) return countWhole(item, item.whole * factor);
            const plain = /^(about )?([\d.]+) ml$/.exec(item.text);  // כמות משוערת שאין לה מספר במתכון, כמו סוכר בלאסי
            if (!ml && !line.amount && plain) return (plain[1] || '') + (unit === 'oz' ? formatOz : formatPour)(plain[2] * factor);
            if (!ml && !line.amount) return line.text;
            let text;
            if (ml * factor >= MIN_PART_ML) text = formatPour(ml * factor * resize);
            else if (ml) text = formatPour(ml * factor);
            else text = formatCount(line.unit, line.amount);
            if (ml && unit === 'oz') text = formatOz(ml * factor);
            else if (base && ml >= MIN_PART_ML && ml >= base / 4) text = formatParts(ml, base);
            if (item.approx && !text.startsWith('less than')) text = `about ${text}`;
            return text;
        });
        const size = base * factor * resize;
        return { lines, part: size >= MIN_PART_ML ? roundMl(size) : Math.round(size * 2) / 2 };
    }

    // ---------- חיבור כל המשקאות ----------
    function aggregate(plan) {
        const byName = new Map();
        for (const drink of plan) {
            const factor = scaleFactor(drink, drink.servings);
            for (const item of drink.items) {
                const key = item.name.toLowerCase();
                if (!byName.has(key)) {
                    byName.set(key, { name: item.name, kind: item.kind, bar: item.bar, piece_ml: item.piece_ml,
                        amounts: {}, approx: false, asNeeded: false, optional: true, hint: '', check: [], drinks: [] });
                }
                const total = byName.get(key);
                if (!total.drinks.includes(drink.name)) total.drinks.push(drink.name);
                total.optional = total.optional && Boolean(item.optional);  // מספיק משקה אחד שצריך את זה
                total.hint = total.hint || item.hint || '';
                if (item.unit === 'unknown') {
                    total.check.push({ drink: drink.name, text: item.text });
                } else if (item.unit === 'as_needed') {
                    total.asNeeded = true;
                } else {
                    total.amounts[item.unit] = (total.amounts[item.unit] || 0) + item.amount * factor;
                    total.approx = total.approx || item.approx;
                }
            }
        }
        return [...byName.values()].sort((a, b) => a.name.localeCompare(b.name, 'en'));
    }

    // overrides: { שם: true/false }, מה שהמשתמש סימן בתכנון. גובר על הבר, ולא משנה אותו
    function isOwned(item, bar, overrides) {
        if (Object.hasOwn(overrides, item.name)) return overrides[item.name];
        if (item.kind === 'staple' || item.kind === 'ice') return true;  // מים, מלח, פלפל וקרח: מניחים שיש בכל בית
        return item.bar.some(name => bar.has(name));
    }

    function split(items, bar, overrides = {}) {
        const need = [], have = [];
        for (const item of items) {
            if (isOwned(item, bar, overrides)) have.push(item);
            else need.push(item);
        }
        return { need, have };
    }

    // ---------- כמות מדויקת ----------
    function formatExact(item) {
        const parts = Object.entries(item.amounts).map(([unit, amount]) => {
            if (unit === 'yolk' || unit === 'white') {
                const count = formatCount(unit, amount);
                return `${count} ${unit}${amount >= 0.2 && isPlural(count) ? 's' : ''}`;
            }
            if (unit !== 'ml') return formatCount(unit, amount);
            const ml = formatMl(roundUp(amount / STEP_ML) * STEP_ML);  // בקנייה מעגלים למעלה, שלא יחסר
            if (item.kind === 'citrus') return `${ml} juice`;
            return ml;
        });
        if (!parts.length) {
            if (item.asNeeded) return 'as needed';
            return 'check the amount';
        }
        let text = parts.join(' + ');
        if (item.approx && !text.startsWith('less than')) text = `about ${text}`;
        return text;
    }

    // ---------- עיגול למה שקונים ----------
    // הכי פחות בקבוקים, ואז הכי פחות שארית. מחזיר גדלים מהקטן לגדול: 2200 -> [700, 1500]
    function pickBottles(ml, sizes) {
        const needed = Math.max(1, Math.round(ml));
        const largest = Math.max(...sizes);
        const count = Math.ceil(needed / largest);
        const smaller = sizes.filter(size => size !== largest);
        let best = [], bestSaved = 0;
        // מתחילים מהבקבוק הגדול ומחליפים חלק מהם בקטנים, כל עוד עדיין יש מספיק
        const replace = (from, chosen, saved) => {
            if (saved > bestSaved) {
                best = [...chosen];
                bestSaved = saved;
            }
            if (chosen.length === count) return;
            for (let i = from; i < smaller.length; i += 1) {
                const total = saved + largest - smaller[i];
                if (count * largest - total >= needed) replace(i, [...chosen, smaller[i]], total);
            }
        };
        replace(0, [], 0);
        return [...best, ...Array(count - best.length).fill(largest)].sort((a, b) => a - b);
    }

    function sizeName(ml) {
        if (ml >= 1000) return `${ml / 1000} L`;
        return `${ml} ml`;
    }

    function formatBottles(bottles) {
        const counts = new Map();
        for (const size of bottles) counts.set(size, (counts.get(size) || 0) + 1);
        const parts = [...counts].map(([size, count]) => `${count} × ${sizeName(size)}`);
        if (bottles.length === 1) return `${parts[0]} bottle`;
        return `${parts.join(' + ')} bottles`;
    }

    function wholeFruit(amounts, item) {
        let size = item.piece_ml || 100;
        if (item.name === 'Pineapple') size = PINEAPPLE_ML;
        let fruit = amounts.piece || 0;
        fruit += ((amounts.ml || 0) + (amounts.g || 0)) / size;
        for (const [unit, small] of Object.entries(SMALL_ML)) fruit += (amounts[unit] || 0) * small / size;
        for (const [unit, count] of Object.entries(PER_FRUIT)) fruit += (amounts[unit] || 0) / count;
        // הקליפה באה מאותו פרי שסוחטים
        return Math.max(1, roundUp(fruit), roundUp((amounts.peel || 0) / PEELS_PER_FRUIT));
    }

    function packs(amounts, pack) {
        let count = 0;
        for (const [unit, amount] of Object.entries(amounts)) {
            if (pack[unit]) count += amount / pack[unit];
        }
        const whole = Math.max(1, roundUp(count));
        if (whole === 1) return `1 ${pack.one}`;
        return `${whole} ${pack.many}`;
    }

    function formatRounded(item) {
        const { amounts, kind } = item;
        if (!Object.keys(amounts).length && !item.asNeeded) return 'check the amount';
        if (kind === 'staple') return formatExact(item);
        if (kind === 'ice') return '1 bag';
        if (kind === 'citrus' || kind === 'fruit') return String(wholeFruit(amounts, item));
        if (kind === 'egg') return String(Math.max(1, roundUp((amounts.piece || 0) + Math.max(amounts.yolk || 0, amounts.white || 0))));
        if (PACKS[kind]) return packs(amounts, PACKS[kind]);
        let ml = (amounts.ml || 0) + (amounts.g || 0);  // מחית פרי נשקלת, וגרם אחד הוא בערך מ"ל
        for (const [unit, small] of Object.entries(SMALL_ML)) ml += (amounts[unit] || 0) * small;
        ml += (amounts.tsp || 0) * 5;
        return formatBottles(pickBottles(ml, BOTTLE_SIZES[kind] || BOTTLE_SIZES.other));
    }

    function formatItem(item, mode) {
        if (mode === 'rounded') return formatRounded(item);
        return formatExact(item);
    }

    // ---------- סיכום וטקסט להעתקה ----------
    function totalServings(plan) {
        return plan.reduce((sum, drink) => {
            if (drink.yield_unit === 'batch') return sum;  // בקבוק ליקר הוא לא מנה
            return sum + drink.servings;
        }, 0);
    }

    // "2 servings and 1 batch"
    function totalLabel(plan) {
        const servings = totalServings(plan);
        const batches = plan.reduce((sum, drink) => (drink.yield_unit === 'batch' ? sum + drink.servings : sum), 0);
        const parts = [];
        if (servings) parts.push(`${servings} serving${servings === 1 ? '' : 's'}`);
        if (batches) parts.push(`${batches} batch${batches === 1 ? '' : 'es'}`);
        return parts.join(' and ');
    }

    // "optional, or plain": מה שכדאי לדעת לפני שקונים
    function itemNote(item) {
        return [item.optional && 'optional', item.hint].filter(Boolean).join(', ');
    }

    const itemName = item => {
        const note = itemNote(item);
        return note ? `${item.name} (${note})` : item.name;
    };

    function drinkName(drink) {
        if (drink.version === 'everyday') return `${drink.name} (everyday version)`;
        return drink.name;
    }

    function drinkLine(drink) {
        const name = drinkName(drink);
        if (drink.yield_unit === 'batch') {
            if (drink.servings === 1) return `1 batch of ${name}`;
            return `${drink.servings} batches of ${name}`;
        }
        return `${drink.servings} × ${name}`;
    }

    // טקסט נקי ל-WhatsApp ולפתקים: בלי Markdown ובלי טבלאות
    function buildText(plan, bar, overrides = {}, mode = 'exact') {
        const items = aggregate(plan), { need, have } = split(items, bar, overrides);
        const lines = ['Cocktail shopping list', '', `Cocktails (${totalLabel(plan)}):`];
        for (const drink of plan) lines.push(`- ${drinkLine(drink)}`);
        lines.push('', 'Need to buy:');
        for (const item of need) lines.push(`- ${itemName(item)}: ${formatItem(item, mode)}`);
        if (!need.length) lines.push('- Nothing, you have it all');
        if (have.length) {
            lines.push('', 'Already have:');
            for (const item of have) lines.push(`- ${itemName(item)}: ${formatExact(item)}`);
        }
        const unclear = items.filter(item => item.check.length);
        if (unclear.length) {
            lines.push('', 'Check the amount:');
            for (const item of unclear) {
                for (const { drink, text } of item.check) lines.push(`- ${item.name}: "${text}" (${drink})`);
            }
        }
        return lines.join('\n');
    }

    // ---------- שמירה ----------
    function cleanItem(item) {
        if (!isObject(item) || typeof item.name !== 'string' || !item.name) return null;
        if (typeof item.unit !== 'string' || typeof item.kind !== 'string') return null;
        if (!Number.isFinite(item.amount) || item.amount < 0 || !Array.isArray(item.bar)) return null;
        let pieceMl = 0, volumeMl = 0, whole = 0, text = '', hint = '';
        if (Number.isFinite(item.whole) && item.whole > 0) whole = item.whole;
        if (typeof item.hint === 'string') hint = item.hint;
        if (Number.isFinite(item.volume_ml) && item.volume_ml > 0) volumeMl = item.volume_ml;
        if (Number.isFinite(item.piece_ml) && item.piece_ml > 0) pieceMl = item.piece_ml;
        if (typeof item.text === 'string') text = item.text;
        return { name: item.name, unit: item.unit, kind: item.kind, amount: item.amount, piece_ml: pieceMl, volume_ml: volumeMl, whole, text, hint, optional: Boolean(item.optional),
            approx: Boolean(item.approx), bar: item.bar.filter(name => typeof name === 'string') };
    }

    // מחזיר null כשחסר משהו: עדיף משקה אחד פחות מרשימת קניות חסרה
    function cleanDrink(drink) {
        if (!isObject(drink) || typeof drink.name !== 'string' || !drink.name || !Array.isArray(drink.items)) return null;
        if (!Number.isInteger(drink.yield) || drink.yield < 1) return null;
        const items = drink.items.map(cleanItem);
        if (!items.length || items.includes(null)) return null;
        let version = 'original', yieldUnit = 'serving';
        if (drink.version === 'everyday') version = 'everyday';
        if (drink.yield_unit === 'batch') yieldUnit = 'batch';
        return { name: drink.name, version, servings: clampServings(drink.servings), yield: drink.yield,
            yield_unit: yieldUnit, items };
    }

    function serialize(plan, overrides = {}) {
        return JSON.stringify({ v: PLAN_VERSION, plan, overrides });
    }

    // נתונים פגומים או מגרסה אחרת לא מפילים את הדף
    function parse(json) {
        const empty = { plan: [], overrides: {} };
        let saved;
        try {
            saved = JSON.parse(json);
        } catch {
            return empty;
        }
        if (!isObject(saved) || saved.v !== PLAN_VERSION || !Array.isArray(saved.plan)) return empty;
        const overrides = {};
        if (isObject(saved.overrides)) {
            for (const [name, owned] of Object.entries(saved.overrides)) {
                if (typeof owned === 'boolean') overrides[name] = owned;
            }
        }
        return { plan: saved.plan.map(cleanDrink).filter(Boolean), overrides };
    }

    return { BOTTLE_SIZES, PACKS, MAX_SERVINGS, UNITS, clampServings, scaleRecipe, recipeAmounts, formatMl, roundMl, aggregate, isOwned, split, itemNote, totalLabel, formatExact, formatRounded,
        formatItem, pickBottles, formatBottles, totalServings, drinkName, drinkLine, buildText, serialize, parse };
})();

if (typeof module !== 'undefined') module.exports = Planner;
