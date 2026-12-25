// test_planner.js
// הרצה: node --test test_planner.js (רץ גם מתוך pytest, דרך test_planner.py)
'use strict';
const test = require('node:test');
const assert = require('node:assert/strict');
const Planner = require('./planner.js');

const line = (name, kind, unit, amount, more = {}) =>
    ({ name, kind, unit, amount, bar: [name], approx: false, text: '', piece_ml: 0, volume_ml: 0, whole: 0, hint: '', optional: false, ...more });
const drink = (name, servings, items, more = {}) =>
    ({ name, version: 'original', servings, yield: 1, yield_unit: 'serving', items, ...more });
const lemon = (unit, amount) => line('Lemon', 'citrus', unit, amount, { bar: ['Lemon Juice'], piece_ml: 45 });

const PARTY = [
    drink('Dry Martini', 3, [line('Gin', 'spirit', 'ml', 60), line('Dry vermouth', 'liqueur', 'ml', 10)]),
    drink('Spritz', 4, [line('Sparkling wine', 'wine', 'ml', 90), line('Aperol', 'liqueur', 'ml', 60, { bar: ['Campari / Aperol'] }),
        line('Soda water', 'mixer', 'ml', 15, { approx: true })]),
    drink('Cosmopolitan', 5, [line('Lemon vodka', 'spirit', 'ml', 40, { bar: ['Vodka'] }), line('Gin', 'spirit', 'ml', 10), lemon('ml', 15)]),
];
const find = (items, name) => items.find(item => item.name === name);

test('adds up several cocktails with different serving counts', () => {
    const items = Planner.aggregate(PARTY);
    assert.equal(find(items, 'Gin').amounts.ml, 3 * 60 + 5 * 10);
    assert.equal(find(items, 'Aperol').amounts.ml, 240);
    assert.equal(find(items, 'Lemon vodka').amounts.ml, 200);
    assert.deepEqual(find(items, 'Gin').drinks, ['Dry Martini', 'Cosmopolitan']);
    assert.equal(Planner.totalServings(PARTY), 12);
});

test('a guessed amount makes the whole total approximate', () => {
    assert.equal(Planner.formatExact(find(Planner.aggregate(PARTY), 'Soda water')), 'about 60 ml');
});

test('volumes and counted units stay apart in the same item', () => {
    const plan = [drink('A', 2, [line('Bitters', 'bitters', 'dash', 2)]), drink('B', 1, [line('Bitters', 'bitters', 'ml', 45)])];
    const [bitters] = Planner.aggregate(plan);
    assert.deepEqual(bitters.amounts, { dash: 4, ml: 45 });
    assert.equal(Planner.formatExact(bitters), '4 dashes + 45 ml');
    assert.equal(Planner.formatRounded(bitters), '1 × 200 ml bottle');
});

test('a line that was not understood is shown and not dropped', () => {
    const plan = [drink('A', 1, [line('Gin', 'spirit', 'unknown', 0, { text: 'a generous glug' })]),
        drink('B', 2, [line('Gin', 'spirit', 'ml', 50)])];
    const [gin] = Planner.aggregate(plan);
    assert.equal(gin.amounts.ml, 100);
    assert.deepEqual(gin.check, [{ drink: 'A', text: 'a generous glug' }]);
    assert.match(Planner.buildText(plan, new Set()), /Check the amount:\n- Gin: "a generous glug" \(A\)/);
    assert.equal(Planner.formatRounded(Planner.aggregate(plan.slice(0, 1))[0]), 'check the amount');
});

test('exact amount and rounded bottles', () => {
    const [gin] = Planner.aggregate([drink('A', 20, [line('Gin', 'spirit', 'ml', 60)])]);
    assert.equal(Planner.formatItem(gin, 'exact'), '1,200 ml (1.2 L)');
    assert.equal(Planner.formatItem(gin, 'rounded'), '1 × 1.5 L bottle');
});

test('fewest bottles first, then the least left over', () => {
    const spirit = Planner.BOTTLE_SIZES.spirit;
    assert.deepEqual(Planner.pickBottles(1, spirit), [700]);
    assert.deepEqual(Planner.pickBottles(700, spirit), [700]);
    assert.deepEqual(Planner.pickBottles(701, spirit), [1000]);
    assert.deepEqual(Planner.pickBottles(1500, spirit), [1500]);
    assert.deepEqual(Planner.pickBottles(2200, spirit), [700, 1500]);
    assert.deepEqual(Planner.pickBottles(1600, spirit), [700, 1000]);
    assert.equal(Planner.formatBottles(Planner.pickBottles(990, [330])), '3 × 330 ml bottles');
});

test('bottle choice matches a brute force search', () => {
    const sizes = [700, 1000, 1500];
    for (let ml = 50; ml <= 6000; ml += 50) {
        let best = null;
        for (let a = 0; a <= 9; a += 1) for (let b = 0; b <= 6; b += 1) for (let c = 0; c <= 4; c += 1) {
            const total = 700 * a + 1000 * b + 1500 * c, count = a + b + c;
            if (total < ml) continue;
            if (!best || count < best.count || count === best.count && total < best.total) best = { count, total };
        }
        const picked = Planner.pickBottles(ml, sizes);
        assert.deepEqual({ count: picked.length, total: picked.reduce((x, y) => x + y) }, best, `${ml} ml`);
    }
});

test('fruit, eggs, herbs and ice are not sold in bottles', () => {
    const rounded = item => Planner.formatRounded(Planner.aggregate([drink('A', 1, [item])])[0]);
    assert.equal(rounded(lemon('ml', 100)), '3');
    assert.equal(rounded(lemon('peel', 5)), '2');
    assert.equal(rounded(line('Egg', 'egg', 'piece', 2.5)), '3');
    assert.equal(rounded(line('Mint', 'herb', 'leaf', 41)), '2 bunches');
    assert.equal(rounded(line('Ice', 'ice', 'as_needed', 0)), '1 bag');
});

test('peel comes from the fruit that is already squeezed', () => {
    const [item] = Planner.aggregate([drink('A', 1, [lemon('ml', 90), lemon('peel', 2)])]);
    assert.equal(Planner.formatRounded(item), '2');
    assert.equal(Planner.formatExact(item), '90 ml juice + 2 peels');
});

test('a recipe is scaled to the number of servings', () => {
    const recipe = drink('Sour', 1, [line('Gin', 'spirit', 'ml', 45), line('Bitters', 'bitters', 'dash', 1),
        line('Soda water', 'mixer', 'ml', 90, { approx: true }), line('Salt', 'staple', 'as_needed', 0, { text: 'for the rim' })]);
    assert.deepEqual(Planner.scaleRecipe(recipe, 8).map(l => l.text), ['360 ml', '8 dashes', 'about 720 ml', 'for the rim']);
    assert.deepEqual(Planner.scaleRecipe(recipe, 1).map(l => l.text), ['45 ml', '1 dash', 'about 90 ml', 'for the rim']);
});

const amounts = (items, servings, unit, more) => Planner.recipeAmounts(drink('X', 1, items, more), servings, unit);

test('amounts in ounces use bar fractions and small ones use teaspoons', () => {
    const pours = [60, 45, 22.5, 20, 7.5, 5, 2.5, 0.2].map(ml => line('Gin', 'spirit', 'ml', ml));
    assert.deepEqual(amounts(pours, 1, 'oz').lines, ['2 oz', '1½ oz', '¾ oz', '⅔ oz', '¼ oz', '1 tsp', '½ tsp', 'a dash']);
    assert.deepEqual(amounts(pours.slice(0, 2), 6, 'oz').lines, ['12 oz', '9 oz']);
});

test('ratios stay the same for any number of servings, and the size of a part grows', () => {
    const negroni = ['Gin', 'Campari', 'Sweet vermouth'].map(name => line(name, 'spirit', 'ml', 30));
    assert.deepEqual(amounts(negroni, 1, 'parts'), { lines: ['1 part', '1 part', '1 part'], part: 30 });
    assert.deepEqual(amounts(negroni, 6, 'parts'), { lines: ['1 part', '1 part', '1 part'], part: 180 });
    const sour = [50, 25, 20].map(ml => line('Gin', 'spirit', 'ml', ml));
    assert.deepEqual(amounts(sour, 1, 'parts').lines, ['2½ parts', '1¼ parts', '1 part']);
});

test('in ratios, dashes, spoons and fruit keep their own units and are scaled', () => {
    const items = [line('Whiskey', 'spirit', 'ml', 45), line('Bitters', 'bitters', 'dash', 2), line('Sugar', 'pack', 'g', 4.25, { volume_ml: 5 }),
        line('Egg', 'egg', 'piece', 1), line('Soda water', 'mixer', 'ml', 15, { approx: true })];
    assert.deepEqual(amounts(items, 2, 'parts').lines, ['1 part', '4 dashes', '10 ml', '2', 'about ⅓ part']);
});

test('a small share of a pitcher is readable', () => {
    const items = [line('Egg', 'egg', 'piece', 6), line('Salt', 'staple', 'tsp', 0.25), line('Cinnamon sticks', 'pack', 'stick', 1)];
    assert.deepEqual(amounts(items, 1, 'ml', { yield: 8 }).lines, ['¾', 'a pinch', 'less than ¼ stick']);
    assert.deepEqual(amounts(items, 12, 'ml', { yield: 8 }).lines, ['9', '⅓ tsp', '1½ sticks']);
});

test('millilitres are always multiples of 5', () => {
    const items = [33, 47, 12].map(ml => line('Gin', 'spirit', 'ml', ml));
    for (const servings of [1, 2, 3, 7, 50, 99]) {
        for (const text of amounts(items, servings, 'ml').lines) {
            assert.equal(Number(text.match(/^[\d,]+/)[0].replaceAll(',', '')) % 5, 0, text);
        }
    }
});

test('rounding keeps the ratio between ingredients', () => {
    const pour = list => amounts(list.map(ml => line('Gin', 'spirit', 'ml', ml)), 1, 'ml').lines;
    assert.deepEqual(pour([45, 22.5]), ['40 ml', '20 ml']);
    assert.deepEqual(pour([40, 15, 15]), ['40 ml', '15 ml', '15 ml']);
});

test('a small pour is shown in spoons when 5 ml would change the taste', () => {
    const pours = [5, 7.5, 2.5, 0.3].map(ml => line('Gin', 'spirit', 'ml', ml));
    assert.deepEqual(amounts(pours, 1, 'ml').lines, ['5 ml', '1½ tsp', '½ tsp', 'a dash']);
});

test('the shopping list rounds up, so nothing runs out', () => {
    assert.equal(Planner.formatExact(Planner.aggregate([drink('A', 1, [line('Gin', 'spirit', 'ml', 61)])])[0]), '65 ml');
});

test('a drink with one liquid has no ratio', () => {
    const items = [line('Whiskey', 'spirit', 'ml', 45), line('Bitters', 'bitters', 'dash', 3)];
    assert.deepEqual(amounts(items, 2, 'parts'), { lines: ['90 ml', '6 dashes'], part: 0 });
});

test('sugar is measured by volume in the recipe and by weight in the shop', () => {
    const sugar = line('Sugar', 'pack', 'g', 8.5, { volume_ml: 10 });
    assert.deepEqual(amounts([sugar], 3, 'ml').lines, ['30 ml']);
    assert.equal(Planner.formatExact(Planner.aggregate([drink('X', 3, [sugar])])[0]), '26 g');
});

test('homemade liqueur is always shown as one whole batch', () => {
    assert.deepEqual(amounts([line('Vodka', 'spirit', 'ml', 750)], 8, 'ml', { yield_unit: 'batch' }).lines, ['750 ml']);
});

test('a pitcher recipe is divided by the servings it makes', () => {
    const punch = drink('Punch', 7, [line('Red wine', 'wine', 'ml', 1400)], { yield: 14 });
    assert.equal(Planner.scaleRecipe(punch, 7)[0].amount, 700);
    assert.equal(Planner.scaleRecipe(punch, 28)[0].amount, 2800);
    assert.equal(Planner.aggregate([punch])[0].amounts.ml, 700);
});

test('homemade liqueur counts as batches and not as servings', () => {
    const plan = [...PARTY, drink('Irish Cream', 2, [line('Whiskey', 'spirit', 'ml', 400)], { yield_unit: 'batch' })];
    assert.equal(Planner.totalServings(plan), 12);
    assert.match(Planner.buildText(plan, new Set()), /- 2 batches of Irish Cream/);
});

test('serving counts stay sane', () => {
    assert.deepEqual([0, -3, 'x', '4', 2.4, 1e9, NaN].map(Planner.clampServings), [1, 1, 1, 4, 2, 99, 1]);
});

test('have and need follow the bar, and a tick in the plan wins', () => {
    const items = Planner.aggregate(PARTY), bar = new Set(['Gin', 'Lemon Juice']);
    const names = list => list.map(item => item.name);
    assert.deepEqual(names(Planner.split(items, bar).have), ['Gin', 'Lemon']);
    const changed = Planner.split(items, bar, { Gin: false, Aperol: true });
    assert.deepEqual(names(changed.have), ['Aperol', 'Lemon']);
    assert.ok(names(changed.need).includes('Gin'));
    assert.deepEqual([...bar], ['Gin', 'Lemon Juice']);
});

test('the copied text is plain and complete', () => {
    const text = Planner.buildText(PARTY, new Set(['Gin']), {}, 'rounded');
    assert.match(text, /Cocktails \(12 servings\):\n- 3 × Dry Martini\n- 4 × Spritz\n- 5 × Cosmopolitan/);
    assert.match(text, /Need to buy:[^]*- Lemon vodka: 1 × 700 ml bottle/);
    assert.match(text, /Already have:\n- Gin: 230 ml/);
    assert.doesNotMatch(text, /[*#|<>]/);
});

test('a saved plan survives a reload, and damaged data does not break the page', () => {
    const saved = Planner.serialize(PARTY, { Gin: true });
    assert.deepEqual(Planner.parse(saved), { plan: PARTY, overrides: { Gin: true } });
    for (const bad of [null, '', '{', '[]', '5', 'null', '{"v":0,"plan":[]}', '{"v":1,"plan":{}}']) {
        assert.deepEqual(Planner.parse(bad), { plan: [], overrides: {} });
    }
    const mixed = JSON.stringify({ v: 1, plan: [null, { name: 'X' }, { ...PARTY[0], yield: 0 }, { ...PARTY[1], servings: -5 }],
        overrides: { Gin: 'yes' } });
    const { plan, overrides } = Planner.parse(mixed);
    assert.deepEqual(plan.map(d => [d.name, d.servings]), [['Spritz', 1]]);
    assert.deepEqual(overrides, {});
});

test('yolks and whites come from the same eggs', () => {
    const [egg] = Planner.aggregate([drink('Flip', 1, [line('Egg', 'egg', 'yolk', 6), line('Egg', 'egg', 'white', 6)])]);
    assert.equal(Planner.formatRounded(egg), '6');
    assert.equal(Planner.formatExact(egg), '6 yolks + 6 whites');
});

test('ice counts as something you have, like the note on the page says', () => {
    const items = Planner.aggregate([drink('A', 1, [line('Ice', 'ice', 'as_needed', 0)])]);
    assert.equal(Planner.split(items, new Set()).need.length, 0);
});

test('totals name batches, and one serving is singular', () => {
    const one = drink('A', 1, [line('Gin', 'spirit', 'ml', 50)]);
    const batch = { ...drink('B', 2, [line('Vodka', 'spirit', 'ml', 50)]), yield_unit: 'batch' };
    assert.equal(Planner.totalLabel([one]), '1 serving');
    assert.equal(Planner.totalLabel([one, batch]), '1 serving and 2 batches');
    assert.equal(Planner.totalLabel([batch]), '2 batches');
});

test('optional and "or plain" reach the list, unless another drink needs the item', () => {
    const vodka = line('Vanilla vodka', 'spirit', 'ml', 50, { hint: 'or plain', optional: true });
    assert.match(Planner.buildText([drink('A', 1, [vodka])], new Set()), /Vanilla vodka \(optional, or plain\)/);
    const both = Planner.aggregate([drink('A', 1, [vodka]), drink('B', 1, [{ ...vodka, optional: false }])]);
    assert.equal(Planner.itemNote(both[0]), 'or plain');
});

test('exact amounts are never tiny decimals', () => {
    const [salt] = Planner.aggregate([drink('A', 1, [line('Salt', 'staple', 'tsp', 0.03)])]);
    assert.equal(Planner.formatExact(salt), 'a pinch');
});

test('a recipe that is already round keeps its original amounts', () => {
    const bramble = [50, 25, 12.5, 15].map((ml, i) => line(`P${i}`, 'spirit', 'ml', ml));
    const at = servings => Planner.recipeAmounts({ yield: 1, yield_unit: 'serving', items: bramble }, servings, 'ml').lines;
    assert.deepEqual(at(1), ['50 ml', '25 ml', '15 ml', '15 ml']);
    assert.deepEqual(at(2), ['100 ml', '50 ml', '25 ml', '30 ml']);
});

test('one more serving always means more to pour', () => {
    const items = [45, 22.5, 2.5].map((ml, i) => line(`P${i}`, 'spirit', 'ml', ml));
    const rum = servings => parseFloat(Planner.recipeAmounts({ yield: 1, yield_unit: 'serving', items }, servings, 'ml').lines[0]);
    for (let servings = 1; servings < 20; servings += 1) assert.ok(rum(servings + 1) > rum(servings), `${servings} servings`);
});

test('whole fruit, sugar cubes and ice are counted, and scale with the servings', () => {
    const items = [line('Lime', 'citrus', 'ml', 28, { whole: 1, approx: true }), line('Sugar', 'pack', 'g', 4, { whole: 1 }),
        line('Ice', 'ice', 'as_needed', 0, { text: '1 cup crushed' }), line('Ice', 'ice', 'as_needed', 0, { text: '4-5' })];
    const at = (servings, unit) => Planner.recipeAmounts({ yield: 1, yield_unit: 'serving', items }, servings, unit).lines;
    assert.deepEqual(at(1, 'oz'), ['1', '1 cube', '1 cup crushed', '4-5']);
    assert.deepEqual(at(3, 'parts'), ['3', '3 cubes', '3 cups crushed', '12-15']);
});
