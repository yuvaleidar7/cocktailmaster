// ---------- הגדרות ----------
const AXES = [
    { id: 'sweet', label: 'Sweet' },
    { id: 'sour', label: 'Sour' },
    { id: 'bitter', label: 'Bitter' },
    { id: 'strong', label: 'Strong' },
    { id: 'spicy', label: 'Spicy' },
];
const PRESETS = [
    { label: 'Sweet & sour', flavors: { sweet: 6, sour: 7 } },
    { label: 'Extra sour', flavors: { sweet: 3, sour: 9 } },
    { label: 'Bitter', flavors: { bitter: 8 } },
    { label: 'Strong', flavors: { strong: 9 } },
    { label: 'Dry', flavors: { sweet: 1, strong: 8 } },
    { label: 'Dessert', flavors: { sweet: 9, sour: 1, bitter: 1 } },
    { label: 'Spicy', flavors: { spicy: 7 } },
    { label: 'Alcohol-free', flavors: { strong: 0 } },
];
const PAGE_SIZE = 5;
const CHIPS_SHOWN = 10;
const UNDO_STEPS = 50;
const STORE_KEY = 'cocktailmaster-selection';
const AGE_KEY = 'cocktailmaster-legal-age';
const UNIT_KEY = 'cocktailmaster-unit';

const $ = id => document.getElementById(id);
const unlessDisabled = action => event => {
    if (event.currentTarget.getAttribute('aria-disabled') !== 'true') action();
};
const esc = text => String(text).replace(/[&<>"']/g, c => `&#${c.charCodeAt(0)};`);

// סמל וצבע לכל מצרך: הסמלים מצוירים ב-icons.svg, והצבע הוא פסטל מ-style.css. מה שלא כאן מקבל את של הקבוצה
const CATEGORY_LOOK = {
    'Base spirits': ['bottle', 'sky'],
    'Liqueurs & wine': ['wine', 'pink'],
    'Syrups & sweeteners': ['honey', 'lemon'],
    'Juices & mixers': ['fizz', 'lime'],
    'Bitters, herbs & extras': ['leaf', 'mint'],
};
const LOOK = {
    'Vodka': ['bottle', 'sky'], 'Gin': ['martini', 'mint'], 'White Rum': ['rum', 'lemon'], 'Whiskey': ['tumbler', 'peach'],
    'Dark Rum': ['rum', 'cocoa'], 'Brandy': ['snifter', 'peach'], 'Tequila': ['agave', 'lime'],
    'Orange Liqueur': ['citrus', 'peach'], 'Almond Liqueur': ['almond', 'cocoa'], 'Campari / Aperol': ['spritz', 'pink'],
    'Anise Liqueur': ['anise', 'cocoa'], 'Coffee Liqueur': ['cup', 'cocoa'], 'Berry Liqueur': ['berry', 'pink'],
    'Fruit Liqueur': ['fruit', 'lime'], 'Dry Vermouth': ['wine', 'lime'], 'Sweet Vermouth': ['wine', 'pink'],
    'Red Wine': ['wine', 'lilac'], 'White Wine': ['wine', 'lemon'], 'Cherry Liqueur': ['cherry', 'pink'],
    'Cream Liqueur': ['milk', 'cocoa'], 'Peach Liqueur': ['peach', 'peach'], 'Sparkling Wine': ['flute', 'lemon'],
    'Beer': ['beer', 'lemon'], 'Chocolate Liqueur': ['chocolate', 'cocoa'], 'Coconut Liqueur': ['coconut', 'cocoa'],
    'Mint Liqueur': ['leaf', 'mint'],
    'Sugar / Sugar Syrup': ['cubes', 'pink'], 'Fruit Syrup': ['berry', 'pink'], 'Honey': ['honey', 'lemon'],
    'Chocolate': ['chocolate', 'cocoa'], 'Ice Cream': ['icecream', 'pink'], 'Almond Syrup': ['almond', 'cocoa'],
    'Coconut Cream': ['coconut', 'cocoa'], 'Jelly Powder': ['jelly', 'lilac'],
    'Lemon Juice': ['citrus', 'lemon'], 'Lime Juice': ['citrus', 'lime'], 'Orange Juice': ['citrus', 'peach'],
    'Grapefruit Juice': ['citrus', 'pink'], 'Lemonade': ['citrus', 'lemon'], 'Lemon-Lime Soda': ['can', 'lime'],
    'Soda Water': ['fizz', 'sky'], 'Tonic Water': ['fizz', 'sky'], 'Ginger Ale / Ginger Beer': ['fizz', 'peach'],
    'Cola': ['can', 'cocoa'], 'Cream': ['milk', 'lemon'], 'Milk': ['milk', 'sky'], 'Yoghurt': ['milk', 'pink'],
    'Coffee': ['cup', 'cocoa'], 'Tea': ['cup', 'lime'], 'Pineapple Juice': ['pineapple', 'lemon'], 'Fresh Fruit': ['fruit', 'pink'],
    'Cranberry Juice': ['cherry', 'pink'], 'Pomegranate or Cherry Juice': ['cherry', 'lilac'], 'Apple Juice': ['fruit', 'lime'],
    'Tomato Juice': ['tomato', 'pink'], 'Passion Fruit': ['peach', 'lilac'], 'Peach Puree': ['peach', 'peach'],
    'Grape Juice': ['grapes', 'lilac'],
    'Bitters': ['dropper', 'cocoa'], 'Warm Spices': ['spice', 'peach'], 'Egg': ['egg', 'lemon'], 'Mint': ['leaf', 'mint'],
    'Vanilla': ['flower', 'lemon'], 'Hot Sauce / Chili': ['chili', 'pink'], 'Fresh Ginger': ['ginger', 'cocoa'],
    'Worcestershire or Soy Sauce': ['sauce', 'cocoa'], 'Fresh Herbs': ['leaf', 'lime'], 'Olive': ['olive', 'lime'],
    'Butter': ['butter', 'lemon'],
};
const FAME = {
    'Classic': 'One of the most famous cocktails',
    'Popular': 'Well known, and on many bar menus',
    'Uncommon': 'Less known, with ingredients many recipes use',
    'Rare Gem': 'Little known, with an ingredient few recipes use',
};
// אריחים שמאחדים כמה בקבוקים שונים. בכרטיס כתוב לאיזה מהם הכוונה
const BROAD = new Set(['Fruit Liqueur', 'Berry Liqueur', 'Campari / Aperol', 'Fresh Fruit', 'Fruit Syrup', 'Anise Liqueur']);
const PLAN_KEY = 'cocktailmaster-plan';

// ---------- מצב ----------
const MODES = ['plan', 'own'];
const FAMILIARITY = ['any', 'known', 'rare'];
const FOCUS = ['balanced', 'ingredients', 'taste'];
const SORT_NOTE = { match: 'Best match first.', fewest: 'Fewest ingredients first.', most: 'Most ingredients first.',
    closest: 'Closest taste first.', farthest: 'Farthest taste first.' };
const EMPTY = { results: [], total: 0, ready: 0, notice: '', spirits: [], error: '' };
const state = { flavors: {}, bar: new Set(), focus: 'balanced', mode: 'plan', familiarity: 'any', servings: 1, unit: 'ml', ...EMPTY };
// הבחירות שלפיהן מוצגות התוצאות: המפתח להשוואה והבחירות עצמן. null = עוד לא הייתה הרצה
let ran = null, ranPicks = null;
let categories = [], rare = [];  // rare: מצרכים שמופיעים רק בחיפוש
const expanded = new Set();

function loadSelection() {
    try {
        const saved = JSON.parse(localStorage.getItem(STORE_KEY)) || {};
        for (const { id } of AXES) {
            const value = saved.flavors?.[id];
            if (Number.isFinite(value) && value >= 0 && value <= 10) state.flavors[id] = value;
        }
        state.bar = new Set(Array.isArray(saved.bar) ? saved.bar : []);
        if (FOCUS.includes(saved.focus)) state.focus = saved.focus;
        if (MODES.includes(saved.mode)) state.mode = saved.mode;
        if (FAMILIARITY.includes(saved.familiarity)) state.familiarity = saved.familiarity;
    } catch { /* אין אחסון זמין או שהנתונים פגומים: מתחילים מבחירה ריקה */ }
    try {
        const unit = localStorage.getItem(UNIT_KEY);
        if (Planner.UNITS.includes(unit)) state.unit = unit;  // מספר המנות לא נשמר: כל כניסה מתחילה ממנה אחת
    } catch { /* אין אחסון זמין */ }
}

function saveSelection() {
    try {
        localStorage.setItem(STORE_KEY, JSON.stringify(snapshot()));
    } catch { /* לא קריטי */ }
}

function sessionId() {
    try {
        let id = sessionStorage.getItem('cocktail_session_id');
        if (!id) {
            id = 'sess_' + Date.now() + '_' + Math.random().toString(36).slice(2, 11);
            sessionStorage.setItem('cocktail_session_id', id);
        }
        return id;
    } catch {
        return 'anonymous_session';
    }
}

// ---------- ביטול ואיפוס ----------
const history = [];
let current, lastStep = {};

const snapshot = () => ({ flavors: { ...state.flavors }, bar: [...state.bar], focus: state.focus, servings: state.servings,
    mode: state.mode, familiarity: state.familiarity });

// גרירה רצופה של אותו מחוון נחשבת לצעד אחד
function remember(source) {
    const now = Date.now();
    const sameDrag = source && source === lastStep.source && now - lastStep.time < 1000;
    lastStep = { source, time: now };
    if (!sameDrag) {
        history.push(current);
        if (history.length > UNDO_STEPS) history.shift();
    }
    current = snapshot();
    if (sameDrag && JSON.stringify(current) === JSON.stringify({ ...history.at(-1), shown: undefined })) {
        history.pop();  // חזרנו בדיוק לנקודת ההתחלה, אז אין מה לבטל
        lastStep = {};
    }
}

function undo() {
    const previous = history.pop();
    if (!previous) return;
    state.flavors = { ...previous.flavors };
    state.bar = new Set(previous.bar);
    state.focus = previous.focus;
    state.servings = previous.servings;
    state.mode = previous.mode;
    state.familiarity = previous.familiarity;
    current = snapshot();
    lastStep = {};
    if (previous.shown) {
        stopSearch();
        resetNote();  // הטיפ נכתב על רשימה אחרת
        // ביטול של "Reset all" מחזיר גם את הקוקטיילים שהוצגו
        ({ ran, ranPicks } = previous.shown);
        Object.assign(state, previous.shown.state);
        renderResults();
    }
    refresh();
    renderAmounts();
    if ($('actions').hidden) $('mixerTitle').focus({ preventScroll: true });
}

function stopSearch() {
    pending?.abort();
    pending = null;
    $('grid').removeAttribute('aria-busy');
    $('moreStatus').textContent = '';
}

function clearResults() {
    stopSearch();
    resetNote();
    ran = ranPicks = null;
    Object.assign(state, EMPTY);
}

function resetAll() {
    const { results, total, ready, notice, spirits } = state;
    const shown = ran === null ? null : { ran, ranPicks, state: { results, total, ready, notice, spirits, error: '' } };
    clearResults();
    state.flavors = {};
    state.bar.clear();
    state.focus = 'balanced';
    state.servings = 1;
    state.mode = 'plan';
    state.familiarity = 'any';
    $('ingredientSearch').value = '';
    changed();
    history.at(-1).shown = shown;
    renderResults();
    renderAmounts();
    $('undo').focus({ preventScroll: true });
}

function renderActions() {
    const picks = state.bar.size + Object.keys(state.flavors).length;
    $('actions').hidden = !picks && !history.length && !planned.plan.length;
    $('planCount').textContent = planned.plan.length;
    $('openPlan').setAttribute('aria-label', `My plan, ${plural(planned.plan.length)}`);
    $('pickCount').textContent = picks === 1 ? '1 choice' : picks ? `${picks} choices` : 'Nothing picked';
    // aria-disabled ולא disabled, כדי שהפוקוס לא יברח מהכפתור שנלחץ
    $('undo').setAttribute('aria-disabled', !history.length);
    $('resetAll').setAttribute('aria-disabled', !picks && state.servings === 1 && state.mode === 'plan' && state.familiarity === 'any');
}

// ---------- מד הטעמים ----------
function flavorWord(value) {
    if (value === 0) return 'None';
    if (value <= 3) return 'A hint';
    if (value <= 6) return 'Medium';
    return value <= 8 ? 'Bold' : 'Intense';
}

// המחוון: "Any", רווח של צעד אחד, ואז 0 עד 10. הרווח מפריד בין "לא משנה לי" ל"בלי הטעם הזה"
const ANY = -2, SPAN = 10 - ANY;

function buildMixer() {
    $('sliders').innerHTML = AXES.map(({ id, label }) => `
        <div class="slider off" id="row-${id}" style="--c:var(--${id})">
            <label for="flavor-${id}">${label}</label>
            <span class="rail"><input type="range" id="flavor-${id}" min="${ANY}" max="10" step="1" value="${ANY}">
                <span class="scale" aria-hidden="true"><i>Any</i><i>0</i><i>5</i><i>10</i></span></span>
            <span class="value"></span>
            <button type="button" class="reset" aria-label="Reset ${label} to any" title="Reset ${label}">
                <svg viewBox="0 0 24 24" aria-hidden="true"><path d="M4 4v6h6M4.6 10a8 8 0 1 1-.4 4.5"/></svg></button>
        </div>${id === 'strong' ? '<label class="dry"><input type="checkbox" id="alcoholFree">Alcohol-free</label>' : ''}`).join('');
    $('presets').innerHTML = PRESETS.map((p, i) =>
        `<button type="button" class="chip" data-preset="${i}">${esc(p.label)}</button>`).join('');
    $('layers').innerHTML = AXES.map(({ id }) =>
        `<rect id="layer-${id}" x="30" y="0" width="140" height="1" fill="var(--${id})" style="transform:translateY(250px) scaleY(0)"/>`).join('');

    for (const { id } of AXES) {
        const input = $(`flavor-${id}`);
        let before, dragging = false;
        input.addEventListener('input', () => {
            let value = Number(input.value);
            // הרווח שבין Any ל-0: בגרירה הוא שייך ל-Any, ובמקלדת מדלגים מעליו לצד השני
            if (value < 0) value = !dragging && value > ANY && state.flavors[id] === undefined ? 0 : ANY;
            if (value >= 0) state.flavors[id] = value;
            else delete state.flavors[id];
            changed(id);
        });
        // בטלפון: אצבע שהתחילה על מחוון וגללה את הדף לא אמורה לשנות את הטעם
        input.addEventListener('pointerdown', () => { dragging = true; before = { flavors: { ...state.flavors }, steps: history.length }; });
        input.addEventListener('pointerup', () => { dragging = false; });
        input.addEventListener('pointercancel', () => {
            dragging = false;
            state.flavors = before.flavors;
            history.length = Math.min(history.length, before.steps);
            current = snapshot();
            lastStep = {};
            refresh();
        });
        $(`row-${id}`).querySelector('.reset').addEventListener('click', unlessDisabled(() => { delete state.flavors[id]; changed(); }));
    }
    $('presets').addEventListener('click', event => {
        const button = event.target.closest('[data-preset]');
        if (!button) return;
        // כל בחירה מהירה מחליפה את כל מה שנבחר לפניה, כולל "Alcohol-free". לחיצה חוזרת מבטלת אותה
        const active = button.getAttribute('aria-pressed') === 'true';
        state.flavors = active ? {} : { ...PRESETS[button.dataset.preset].flavors };
        changed();
    });
    // הסימון שליד Strong משנה רק את האלכוהול, וכך משלבים "בלי אלכוהול" עם כל טעם
    $('alcoholFree').addEventListener('change', event => {
        if (event.target.checked) state.flavors.strong = 0;
        else delete state.flavors.strong;
        changed();
    });
    // רק הטעמים מתאפסים. המצרכים, הסינון והקוקטיילים שעל המסך נשארים
    $('resetFlavors').addEventListener('click', unlessDisabled(() => { state.flavors = {}; changed(); }));
}

function sameFlavors(a, b) {
    return AXES.every(({ id }) => a[id] === b[id]);
}

function renderMixer() {
    let bottom = 250;
    const total = AXES.reduce((sum, { id }) => sum + (state.flavors[id] || 0), 0);
    const liquid = 185 * Math.min(1, total / 16);  // הכוס מלאה בסך 16 נקודות טעם
    for (const { id, label } of AXES) {
        const value = state.flavors[id];
        const on = value !== undefined;
        const row = $(`row-${id}`), input = $(`flavor-${id}`);
        row.classList.toggle('off', !on);
        input.value = value ?? ANY;
        input.style.setProperty('--fill', (input.value - ANY) / SPAN);
        input.setAttribute('aria-valuetext', on ? `${value} of 10, ${id === 'strong' && !value ? 'Alcohol-free' : flavorWord(value)}` : 'Any');
        row.querySelector('.value').textContent = value ?? 'Any';
        row.querySelector('.reset').setAttribute('aria-disabled', !on);
        const height = total ? liquid * (value || 0) / total : 0;
        bottom -= height;
        $(`layer-${id}`).style.transform = `translateY(${bottom}px) scaleY(${height})`;
    }
    const poured = AXES.filter(({ id }) => state.flavors[id]).map(({ id, label }) => `${label.toLowerCase()} ${state.flavors[id]}`);
    $('glass').setAttribute('aria-label', poured.length ? `Glass filled with ${poured.join(', ')}` : 'Empty glass');
    // משקה בלי אלכוהול ובלי טעם שנבחר: הכוס מתמלאת מים, כדי שיהיה ברור שהבחירה נקלטה
    $('waterLayer').style.transform = state.flavors.strong === 0 && !poured.length ? 'none' : 'translateY(200px)';
    for (const button of $('presets').children) {
        button.setAttribute('aria-pressed', sameFlavors(PRESETS[button.dataset.preset].flavors, state.flavors));
    }
    $('alcoholFree').checked = state.flavors.strong === 0;
    $('resetFlavors').setAttribute('aria-disabled', !Object.keys(state.flavors).length);
}

// ---------- מספר מנות ויחידות ----------
function setServings(value) {
    const servings = Planner.clampServings(value);
    if (servings === state.servings) return;
    state.servings = servings;
    changed('servings');
    renderAmounts();
}

function buildAmounts() {
    const input = $('servings');
    $('fewer').addEventListener('click', () => setServings(state.servings - 1));
    $('moreServings').addEventListener('click', () => setServings(state.servings + 1));
    // תוך כדי הקלדה מקבלים רק מספר תקין. כשיוצאים מהשדה, מה שלא תקין חוזר לטווח 1-99
    input.addEventListener('input', () => {
        const value = Number(input.value);
        if (Number.isInteger(value) && value >= 1 && value <= Planner.MAX_SERVINGS) setServings(value);
    });
    input.addEventListener('change', () => {
        setServings(input.value);
        input.value = state.servings;
    });
    input.addEventListener('focus', () => input.select());
    for (const radio of document.querySelectorAll('[name=unit]')) {
        radio.addEventListener('change', () => {
            state.unit = radio.value;
            try { localStorage.setItem(UNIT_KEY, state.unit); } catch { /* לא קריטי */ }
            renderAmounts();
        });
    }
}

// מעדכן את הכמויות בכרטיסים שכבר מוצגים, בלי לצייר מחדש את התמונות
function renderAmounts() {
    Swaps.close();  // הרשימה מצוירת מחדש, והמצרך שהחלונית הצביעה עליו כבר לא קיים
    $('servings').value = state.servings;
    // aria-disabled ולא disabled, כדי שהפוקוס לא יברח מהכפתור כשמגיעים לקצה
    $('fewer').setAttribute('aria-disabled', state.servings <= 1);
    $('moreServings').setAttribute('aria-disabled', state.servings >= Planner.MAX_SERVINGS);
    for (const radio of document.querySelectorAll('[name=unit]')) radio.checked = radio.value === state.unit;
    for (const box of $('grid').querySelectorAll('[data-amounts]')) {
        box.innerHTML = amountsHtml(shownVersion(state.results[box.closest('.card').dataset.index]));
    }
    renderPlanButtons();
}

// ---------- הבר שלי ----------
function lookOf(name) {
    const category = rare.find(item => item.name === name)?.category
        || categories.find(c => c.items.some(item => item.name === name))?.category;
    return LOOK[name] || CATEGORY_LOOK[category] || ['fizz', 'lemon'];
}

// מילים ארוכות נשברות במסך צר עם מקף ובמקום הגיוני
const softHyphens = label => label.replace('Pomegranate', 'Pome&shy;granate').replace('Worcestershire', 'Worcester&shy;shire');

function tile({ name }, alias) {
    const [icon, color] = lookOf(name);
    return `<button type="button" class="tile" data-name="${esc(name)}" aria-pressed="${state.bar.has(name)}" style="--c:var(--${color})">
        <svg class="icon" aria-hidden="true"><use href="/images/icons.svg?v=9#${icon}"/></svg><span>${softHyphens(esc(name))}${typeof alias === 'string' ? `<small>includes ${esc(alias)}</small>` : ''}</span></button>`;
}

// "Bailey's", "7up" ו-"anejo" מוצאים את "baileys", "7-up" ו-"añejo"
const plain = text => text.normalize('NFD').replace(/[\u0300-\u036f]/g, '').toLowerCase().replace(/[^a-z0-9]/g, '');

const STAPLES = ['ice', 'icecubes', 'water', 'salt', 'pepper', 'blackpepper'];

function noHitText(typed, term, raw) {
    const name = raw ? typed : esc(typed);
    return STAPLES.includes(term) ? `We assume you already have ${name}.` : `“${name}” is not in the list. Try a more general name.`;
}

// כמה המילה שהוקלדה קרובה לשם: 0 = אותו שם, 1 = תחילת השם, 2 = תחילת מילה בתוכו, 9 = לא מתאים
// joined = גם כשהמילים כתובות יחד ("7up"). בלי זה "limes" היה מוצא רק את "lemon-lime soda"
function nameRank(name, term, joined) {
    const words = name.toLowerCase().split(/[^\p{L}\p{N}']+/u);
    if (plain(name) === term) return 0;
    const fits = i => plain(joined ? words.slice(i).join(' ') : words[i]).startsWith(term);
    return fits(0) ? 1 : words.some((word, i) => fits(i)) ? 2 : 9;
}

// המתאימים ביותר קודם. alias = השם שבזכותו נמצא המצרך, כשהוא לא השם שכתוב על האריח
function findIngredients(typed, term) {
    if (!term) return [];
    const search = (word, joined) => [...categories.flatMap(c => c.items), ...rare].map(item => {
        const own = nameRank(item.name, word, joined);
        const alias = item.aliases.map(name => ({ name, rank: nameRank(name, word, joined) })).sort((a, b) => a.rank - b.rank || a.name.length - b.name.length)[0];
        if (own < 9 || !alias) return { item, rank: own };
        return { item, rank: alias.rank < 9 ? alias.rank + 3 : 9, alias: alias.name };
    }).filter(hit => hit.rank < 9).sort((a, b) => a.rank - b.rank);
    // "limes" ו-"cherries" מוצאים את "lime" ו-"cherry"
    const single = [term.replace(/ies$/, 'y'), term.replace(/es$/, ''), term.replace(/s$/, '')].filter(word => word !== term && word.length > 2);
    for (const joined of [false, true]) {
        for (const word of [term, ...single]) {
            const hits = search(word, joined);
            if (hits.length) return hits;
        }
    }
    return [];
}

function renderCategories() {
    // הקבוצה הראשונה היא סוגי האלכוהול, והיא מוצגת למעלה ליד הטעמים
    // מצרך נדיר שנבחר בחיפוש מצטרף לקבוצה שלו, כדי שיופיע מסומן גם ברשימה
    const [spirits, ...others] = categories.map(({ category, items }) =>
        ({ category, items: [...items, ...rare.filter(item => item.category === category && state.bar.has(item.name))] }));
    $('spirits').innerHTML = spirits.items.map(item => tile(item)).join('');
    const typed = $('ingredientSearch').value.trim(), term = plain(typed);
    if (typed) {
        const hits = findIngredients(typed, term);
        $('categories').innerHTML = `<div class="tiles found">${
            hits.map(({ item, alias }) => tile(item, alias)).join('') || ''}${hits.length && !STAPLES.includes(term) ? '' : `<p class="no-hits">${noHitText(typed, term)}</p>`}</div>`;
        $('searchStatus').textContent = hits.length ? `${hits.length} ingredient${hits.length === 1 ? '' : 's'} found` : noHitText(typed, term, true);
    } else {
        $('searchStatus').textContent = '';
        const open = new Set([...document.querySelectorAll('#categories details[open]')].map(d => d.dataset.category));
        const anyPicked = others.some(({ items }) => items.some(item => state.bar.has(item.name)));
        const first = !document.querySelector('#categories details') && !renderBar.drawn;
        $('categories').innerHTML = others.map(({ category, items }, index) => {
            const all = expanded.has(category);
            const shown = items.filter((item, i) => all || i < CHIPS_SHOWN || state.bar.has(item.name));
            const more = items.length - shown.length;
            const picked = items.filter(item => state.bar.has(item.name)).length;
            // אחרי חיפוש נפתחות הקבוצות שיש בהן בחירות, אחרת מה שנבחר היה נשאר חבוי
            const isOpen = first || renderBar.reopen ? (anyPicked ? picked > 0 : index === 0) : open.has(category);
            return `<details data-category="${esc(category)}" ${isOpen ? 'open' : ''}>
                <summary>${esc(category)}${picked ? `<small>${picked} picked</small>` : ''}</summary>
                <div class="tiles">${shown.map(item => tile(item)).join('')}
                ${more > 0 ? `<button type="button" class="link" data-more="${esc(category)}">${more} more</button>` : ''}</div>
            </details>`;
        }).join('');
        renderBar.drawn = true;
    }
    renderBar.reopen = Boolean(typed);
}

function renderBar() {
    if (categories.length) renderCategories();  // בלי רשימה מהשרת נשארת הודעת השגיאה
    $('picked').innerHTML = [...state.bar].map(name =>
        `<button type="button" data-name="${esc(name)}" style="--c:var(--${lookOf(name)[1]})" aria-label="Remove ${esc(name)}">${esc(name)} ×</button>`).join('')
        || 'Nothing ticked yet.';
    $('clearBar').hidden = !state.bar.size;
}

function buildBar() {
    const toggle = event => {
        const more = event.target.closest('[data-more]');
        if (more) {
            const group = more.closest('details').dataset.category, shown = more.parentElement.children.length - 1;
            expanded.add(group);
            renderBar();
            [...document.querySelectorAll('#categories details')].find(d => d.dataset.category === group)
                .querySelectorAll('.tile')[shown]?.focus({ preventScroll: true });
            return;
        }
        const button = event.target.closest('[data-name]');
        if (!button) return;
        const { name } = button.dataset, top = button.getBoundingClientRect().top;
        const list = button.closest('#categories, #spirits');
        if (!state.bar.delete(name)) state.bar.add(name);
        forgetTicks(name);
        changed();
        // הרשימה צוירה מחדש: מחזירים את הפוקוס, ושומרים את הכפתור מתחת לאצבע גם כשהשורה שמעליו גדלה
        const again = list && [...list.querySelectorAll('[data-name]')].find(b => b.dataset.name === name);
        (again || $('picked').querySelector('button') || $('barTitle')).focus({ preventScroll: true });
        if (again) {
            const box = list.closest('.bar') || document.body, moved = again.getBoundingClientRect().top - top;
            const scroller = getComputedStyle(box).overflowY === 'auto' ? box : window;
            scroller.scrollBy({ top: moved, behavior: 'instant' });
        }
    };
    $('categories').addEventListener('click', toggle);
    $('spirits').addEventListener('click', toggle);
    $('picked').addEventListener('click', toggle);
    $('clearBar').addEventListener('click', () => { for (const name of state.bar) forgetTicks(name); state.bar.clear(); changed(); $('barTitle').focus({ preventScroll: true }); });
    $('ingredientSearch').addEventListener('input', renderBar);
}

// ---------- תוצאות ----------
function tasteBars(drink) {
    return `<div class="taste">${AXES.map(({ id, label }) => {
        const value = id === 'strong' && drink.alcohol_free ? 0 : drink.flavor[id], target = ranPicks?.flavors[id];
        const wanted = target === undefined ? '' : `<u style="left:${target * 10}%"></u>`;
        const title = `${label} ${value} of 10` + (target === undefined ? '' : `, you asked for ${target}`);
        return `<div style="--c:var(--${id})" title="${title}"><span>${label}</span>` +
            `<i><b style="width:${value * 10}%"></b>${wanted}</i><span>${value}</span></div>`;
    }).join('')}${Object.keys(ranPicks?.flavors || {}).length ? '<p class="hint">The line marks what you asked for.</p>' : ''}</div>`;
}

// התמונה הראשונה נטענת מיד, והשאר רק כשמתקרבים אליהן בגלילה
function photo(drink, index) {
    let badge = '';
    if (drink.ready) badge = '<span class="badge ready">You can make this</span>';
    else if (drink.extra) badge = '<span class="badge">Close idea</span>';
    else if (drink.match !== null || drink.fit !== null) badge = `<span class="badge">${drink.score}% match</span>`;
    return `<span class="photo"><img ${index ? 'loading="lazy"' : 'fetchpriority="high"'} decoding="async" width="640" height="640" alt="${esc(drink.name)}"
        src="/images/${encodeURIComponent(drink.image)}">${badge}</span>`;
}

function haveLine(drink) {
    const parts = [];
    parts.push(`${drink.ingredients.length} ingredient${drink.ingredients.length === 1 ? '' : 's'}.`);
    if (drink.fit !== null) parts.push(`Taste: ${drink.fit}% match.`);
    if (drink.extra) parts.push('Does not use your ingredients.');
    if (drink.match !== null) parts.push(drink.missing.length
        ? `Add ${drink.missing.length}: ${esc(drink.missing.join(', '))}.` : 'Nothing to add.');
    return parts.join(' ');
}

// "Sour and sweet, about 8% alcohol. Highball glass."
function describe(drink) {
    const tags = drink.tags.map((tag, i) => i ? tag.toLowerCase() : tag);
    const taste = tags.length > 1 ? `${tags.slice(0, -1).join(', ')} and ${tags.at(-1)}` : tags[0];
    const strength = drink.alcohol_free ? 'alcohol-free' : drink.abv < 1 ? 'under 1% alcohol' : `about ${Math.round(drink.abv)}% alcohol`;
    return `${taste}, ${strength}.${drink.glass ? ` ${drink.glass}.` : ''}`;
}

// הקרדיט לצלם, כפי שרישיון Creative Commons דורש
function photoCredit(drink) {
    const c = drink.credit;
    if (!c) return '';
    // איורי AI מסומנים ככאלה, כדי שלא ייראו כצילום של המשקה
    const label = c.book ? 'Recipe and AI-generated picture' : drink.source === 'Home bar' ? 'Photo of a similar drink' : 'Photo';
    const license = c.license ? `, <a href="${esc(c.license_url)}">${esc(c.license)}</a>, ${esc(c.changes || 'cropped')}` : '';
    return `<p class="credit">${label}: <a href="${esc(c.page)}">${esc(c.title)}</a> by ${esc(c.author)}${license}${c.book ? `. Based on ${esc(c.book)}` : ''}${c.recipe ? `. Recipe based on <a href="${esc(c.recipe)}">Wikipedia</a>` : ''}</p>`;
}

function fameBadge(drink) {
    if (!FAME[drink.popularity]) return '';
    const style = drink.popularity.toLowerCase().replace(' ', '-');
    return `<span class="fame ${style}" title="${FAME[drink.popularity]}">${drink.popularity}</span>`;
}

// הגרסה שמוצגת עכשיו בכרטיס: יומיומית או מקורית
function shownVersion(result) {
    return result.versions[result.picked || result.version] || result;
}

function servingsWord(count) {
    if (count === 1) return '1 serving';
    return `${count} servings`;
}

// משפט מתחת לכותרת המצרכים: לכמה מנות הכמויות, ומה גודל החלק ביחסים
function amountsNote(drink, part) {
    if (drink.yield_unit === 'batch') return 'One full batch. The number of servings does not change it.';
    const parts = [`For ${servingsWord(state.servings)}.`];
    if (drink.yield > 1) parts.push(`The original recipe makes ${drink.yield}.`);
    if (part) parts.push(`1 part = ${Planner.formatMl(part)}.`);
    else if (state.unit === 'parts') parts.push('This drink has no ratio, so amounts are in ml.');
    if (state.servings !== drink.yield && drink.preparation.some(step => /\d\s*(?:ml|g|tsp|tbsp)\b/i.test(step))) {
        parts.push(`Amounts inside the steps are for ${servingsWord(drink.yield)}.`);
    }
    return parts.join(' ');
}

// "about 22 ml (juice of 1/2)" -> "about 20 ml (juice of 1/2)": הפירוט נשאר, והמספר מעוגל לכפולה של 5
function writtenAmount(measure, rounded) {
    const written = measure.match(/([\d.,]+) ml/), step = rounded.match(/[\d,]+ ml/);
    if (!written) return measure;
    if (step) return measure.replace(written[0], step[0]);
    if (Number(written[1].replaceAll(',', '')) % 5 === 0) return measure;
    return rounded;
}

function amountsHtml(drink) {
    const recipe = { yield: drink.yield, yield_unit: drink.yield_unit, items: drink.ingredients.map(item => item.shop) };
    const { lines, part } = Planner.recipeAmounts(recipe, state.servings, state.unit);
    // בכמות המקורית נשאר גם הפירוט שבסוגריים: "5 ml (1 tsp)"
    const asWritten = state.unit === 'ml' && (state.servings === drink.yield || drink.yield_unit === 'batch');
    const missing = new Set(drink.missing);
    const items = drink.ingredients.map(({ name, measure, key, shop }, index) => {
        let status = '', note = '', amount = lines[index];
        if (asWritten && !shop.whole) amount = writtenAmount(measure, amount);
        if (drink.match !== null && key) {
            if (missing.has(key)) {
                status = 'add';
                note = ' <em>add</em>';
            } else {
                status = 'have';
                note = '<span class="sr"> (you have it)</span>';
                if (BROAD.has(key) && name !== key) note += `<small>Counts as your ${esc(key)}</small>`;
            }
        }
        return `<li class="${status}"><span>${Swaps.button(name, index)}${note}</span><span>${esc(amount)}</span></li>`;
    }).join('');
    // מתכון של קנקן שהוקטן: כמויות זעירות לא מעשיות, אז מציעים את המתכון המלא
    const full = drink.yield > 1 && state.servings < drink.yield
        ? `<button type="button" class="link" data-full="${drink.yield}">Show the full recipe (${servingsWord(drink.yield)})</button>` : '';
    return `<p class="hint">${esc(amountsNote(drink, part))}</p>${full}<ul>${items}</ul>`;
}

// כרטיס מלא: טעמים, מרכיבים והוראות הכנה. ההכנה סגורה עד לחיצה, כדי שכל המשקה ייכנס במסך אחד
function card(result, index) {
    const version = result.picked || result.version;
    const drink = result.versions[version] || result;
    const steps = drink.preparation.length;
    const names = { everyday: 'Everyday version', original: 'Original recipe' };
    const switcher = Object.keys(result.versions).length < 2 ? '' : `<div class="versions" role="group" aria-label="Recipe version">${
        ['everyday', 'original'].map(v =>
            `<button type="button" data-version="${v}" aria-pressed="${v === version}">${names[v]}</button>`).join('')}</div>`;
    const changed = !Object.keys(result.versions).length ? '' : `<p class="hint">${version === 'everyday'
        ? `Everyday version. The original uses ${esc(result.original_rare.join(', '))}, so this one tastes a little different.`
        : `Needs something most homes don't have: ${esc(drink.rare.join(', '))}.`}</p>`;
    return `<article class="card" data-index="${index}">
        ${photo(drink, index)}
        <div class="card-body">
            ${fameBadge(drink)}
            <h3 class="name" tabindex="-1">${index + 1}. ${esc(drink.name)}</h3>
            <p class="tags">${esc(describe(drink))}</p>
            ${tasteBars(drink)}
            <p class="missing">${haveLine(drink)}</p>
            <div class="add-plan" data-plan>${planButton(drink)}</div>
        </div>
        <div class="recipe">
            ${switcher}${changed}
            <h4>Ingredients</h4>
            <div data-amounts>${amountsHtml(drink)}</div>
            <details class="prep">
                <summary><h4>Preparation</h4><span class="hint">${steps} step${steps === 1 ? '' : 's'}</span></summary>
                <ol>${drink.preparation.map(step => `<li>${esc(step)}</li>`).join('')}</ol>
                ${drink.notes.length ? `<div class="notes"><h4>Special instructions</h4>${
                    drink.notes.map(note => `<p>${esc(note)}</p>`).join('')}</div>` : ''}
            </details>
            ${photoCredit(drink)}
        </div>
    </article>`;
}

// שלד של כרטיס, תופס את אותו מקום עד שהקוקטיילים מגיעים
const SKELETON = `<div class="card skeleton" aria-hidden="true"><span class="photo"></span><div class="card-body">
    <i class="bone title"></i><i class="bone"></i><i class="bone bars"></i><i class="bone short"></i></div></div>`;

const plural = n => `${n} cocktail${n === 1 ? '' : 's'}`;

const hasPicks = () => Boolean(state.bar.size || Object.keys(state.flavors).length);
// הדגש משנה את הדירוג רק כשיש מה לאזן: גם מצרכים וגם טעמים
const focusMatters = () => Boolean(state.bar.size && Object.keys(state.flavors).length);
const selectionKey = () => JSON.stringify([[...state.bar].sort(), AXES.map(({ id }) => state.flavors[id] ?? null),
    focusMatters() ? state.focus : null, state.mode, state.familiarity]);

// כשאין תוצאות: קודם מציעים לוותר על הסינון שגרם לזה
function noResults() {
    const action = (data, text, light) => `<button type="button" class="button${light ? ' light' : ''}" ${data}>${text}</button>`;
    const own = ranPicks?.mode === 'own', group = { known: 'famous', rare: 'unusual' }[ranPicks?.familiarity];
    let title = 'Nothing fits that combination', text = state.notice || 'Remove an ingredient or set a flavor back to “Any”.', buttons = '';
    if (group) {
        title = `No ${group} drinks match`;
        if (!state.notice) text = `Include ${group === 'famous' ? 'unusual' : 'famous'} drinks too, or remove one of your choices.`;
        buttons = action('data-both', `Include ${group === 'famous' ? 'unusual' : 'famous'} drinks`);
    } else if (own) title = 'Nothing you can make yet';
    if (own) buttons += action('data-switch-mode', 'Show drinks I need to shop for', group);
    return `<div class="empty"><h3>${title}</h3><p>${esc(text)}</p><div class="empty-actions">${buttons}</div></div>`;
}

// from: כשמוסיפים "5 הבאים" מציירים רק את החדשים, כדי שהתמונות הקיימות לא יהבהבו
function renderResults(from = 0) {
    const { results, total, ready } = state;
    if (!from) Swaps.close();
    const searched = ran !== null;
    $('resultsTitle').textContent = !searched && state.error ? 'Something went wrong' : !searched ? 'Your five cocktails' : !total ? 'No match'
        : results.length < 5 ? plural(results.length) : `Your top ${results.length}`;
    for (const bone of $('grid').querySelectorAll('.skeleton')) bone.remove();
    if (from) $('grid').insertAdjacentHTML('beforeend', results.slice(from).map((r, i) => card(r, from + i)).join(''));
    else $('grid').innerHTML = !searched && state.error
        ? `<div class="empty"><h3>Could not load cocktails</h3><p>${esc(state.error)}</p>
            <div class="empty-actions"><button type="button" class="button" data-again>Try again</button></div></div>`
        : !searched
        ? '<div class="empty"><h3>Nothing mixed yet</h3><p id="emptyText"></p></div>'
        : results.map(card).join('') || noResults();
    $('showMore').hidden = !searched || results.length >= total;
    $('noteBox').hidden = $('amounts').hidden = !searched || !total;
    $('changeFilters').hidden = !searched;
    renderPlanButtons();
    renderStatus();
}

// אומר למשתמש אם התוצאות עדיין תואמות את מה שמסומן
function renderStatus() {
    const loading = pending && !$('grid').querySelector('.card:not(.skeleton)');  // אין עדיין רשימה שיכולה להתיישן
    const stale = !loading && ran !== null && ran !== selectionKey();
    $('grid').classList.toggle('stale', stale);
    $('staleBox').hidden = !stale || !hasPicks();
    $('findBar').innerHTML = stale ? 'Update<span class="wide"> cocktails</span>' : 'Find<span class="wide"> my cocktails</span>';
    if ($('emptyText')) $('emptyText').textContent = hasPicks() ? 'Your choices are ready. Press “Find my cocktails”.'
        : 'Pick a flavor, a kind of alcohol or both, then press “Find my cocktails”.';
    $('find').disabled = $('findTop').disabled = $('findBar').disabled = !hasPicks();
    for (const button of $('grid').querySelectorAll('.empty-actions button')) button.disabled = !hasPicks();
    $('focusBox').hidden = !focusMatters();
    for (const radio of document.querySelectorAll('[name=focus]')) radio.checked = radio.value === state.focus;
    for (const radio of document.querySelectorAll('[name=mode]')) radio.checked = radio.value === state.mode;
    for (const radio of document.querySelectorAll('[name=familiarity]')) radio.checked = radio.value === state.familiarity;
    renderSort();
    if (pending) return;  // בזמן חיפוש השורה הזאת מראה את ההתקדמות
    $('resultsNote').textContent = state.error ? (ran === null ? '' : state.error)
        : ran === null || !state.total && !stale ? ''
        : stale && !hasPicks() ? 'Nothing is selected now. Pick an ingredient or a flavor to search again.'
        : stale ? ''
        : [SORT_NOTE[ranPicks.sort], state.ready ? `You can already make ${state.ready}${
            state.spirits.length ? ` with ${state.spirits.join(' or ')}` : ''} without adding anything.` : '', state.notice].filter(Boolean).join(' ');
}

// המיון שייך לרשימה שעל המסך ולא לבחירות, ולכן הוא נשמר ב-ranPicks ולא הופך את הרשימה ללא מעודכנת. חיפוש חדש מתחיל מההתאמה הטובה ביותר
function renderSort() {
    const byTaste = Boolean(Object.keys(ranPicks?.flavors || {}).length);
    $('sortBox').hidden = state.total < 2;
    for (const label of $('sortBox').querySelectorAll('[data-taste]')) label.hidden = !byTaste;
    $('sortHint').hidden = byTaste;
    if (!pending) for (const radio of document.querySelectorAll('[name=sort]')) radio.checked = radio.value === (ranPicks?.sort || 'match');
}

const picksNow = () => ({ sort: 'match', ingredients: [...state.bar], flavors: { ...state.flavors }, focus: state.focus,
    mode: state.mode, familiarity: state.familiarity });
const requestBody = (picks, extra = {}) => JSON.stringify({ ...picks, session_id: sessionId(), ...extra });

const post = (url, body, signal) =>
    fetch(url, { method: 'POST', headers: { 'Content-Type': 'application/json' }, body, signal });

// מחזיר true כשהתוצאות הוצגו, false בשגיאה ו-null כשהחיפוש בוטל
let pending = null;
async function search({ append = false, sort = null, onWait } = {}) {
    // "5 הבאים" ממשיך את הרשימה שעל המסך, גם אם הבחירות השתנו מאז
    // וגם מיון חדש מסדר את אותה רשימה
    const key = append || sort ? ran : selectionKey();
    const picks = append ? ranPicks : sort ? { ...ranPicks, sort } : picksNow();
    pending?.abort();
    const request = pending = new AbortController();
    $('grid').setAttribute('aria-busy', 'true');
    // תשובה מהירה מוצגת מיד. רק כשמחכים מופיע שלד, ואחרי כמה שניות גם הסבר
    const progress = $(append ? 'moreStatus' : 'resultsNote');
    state.error = $('moreStatus').textContent = '';
    if (append) $('showMore').setAttribute('aria-disabled', true);
    const waits = [setTimeout(() => {
        if (append) $('grid').insertAdjacentHTML('beforeend', SKELETON);
        else if (!sort) {
            $('grid').classList.remove('stale');
            $('grid').innerHTML = SKELETON.repeat(2);
            $('resultsTitle').textContent = 'Mixing your cocktails';
            $('resultsNote').textContent = '';
            $('staleBox').hidden = true;
            $('showMore').hidden = $('noteBox').hidden = $('amounts').hidden = $('changeFilters').hidden = true;
        }
        onWait?.();
    }, 180), setTimeout(() => {
        progress.textContent = 'Still mixing. The first search after a break can take up to a minute.';
    }, 4000)];
    try {
        const offset = append ? state.results.length : 0;
        const response = await post('/api/search', requestBody(picks, { offset, limit: PAGE_SIZE }), request.signal);
        if (!response.ok) throw Object.assign(new Error(`Server answered ${response.status}`), { status: response.status });
        const data = await response.json();
        state.results = append ? [...state.results, ...data.results] : data.results;
        Object.assign(state, { total: data.total, ready: data.ready, notice: data.notice, spirits: data.spirits, error: '' });
        ran = key;
        ranPicks = picks;
        pending = null;
        progress.textContent = '';
        renderResults(offset);
        return true;
    } catch (error) {
        if (error.name === 'AbortError') return null;
        pending = null;
        const message = error.status === 429 ? 'That was a lot of searches. Wait a minute, then try again.'
            : append ? 'Could not load more cocktails. Check your connection and try again.'
            : 'Check your connection, then try again.';
        if (append) $('moreStatus').textContent = message;  // ליד הכפתור שנלחץ, ולא בראש הרשימה
        else state.error = message;
        renderResults(append ? state.results.length : 0);
        return false;
    } finally {
        waits.forEach(clearTimeout);
        if (!pending) $('grid').removeAttribute('aria-busy');
        $('showMore').setAttribute('aria-disabled', false);
    }
}

// ---------- הערת הברמן (AI) ----------
const NOTE_HINT = 'Get a short AI tip on which of these to make first.';
let noteRequest;

function resetNote() {
    noteRequest?.abort();
    $('noteText').textContent = NOTE_HINT;
    $('askBartender').setAttribute('aria-disabled', false);
}

async function askBartender() {
    noteRequest?.abort();
    const request = noteRequest = new AbortController();
    $('askBartender').setAttribute('aria-disabled', true);
    $('noteText').textContent = 'Thinking it over…';
    try {
        const response = await post('/chat', requestBody(ranPicks), request.signal);
        if (!response.ok) throw Object.assign(new Error(), { status: response.status });
        const reader = response.body.getReader(), decoder = new TextDecoder();
        let text = '';
        for (;;) {
            const { done, value } = await reader.read();
            if (done) break;
            text += decoder.decode(value, { stream: true });
            $('noteText').textContent = text.trim() || 'Thinking it over…';
        }
        if (!text.trim()) throw new Error('Empty answer');
    } catch (error) {
        if (error.name === 'AbortError') return;
        $('noteText').textContent = error.status === 429 ? 'You have asked the bartender a lot. Try again later. The recipes above still work.'
            : 'The bartender is not available right now. The recipes above still work.';
    }
    $('askBartender').setAttribute('aria-disabled', false);
}

// ---------- התכנון ורשימת הקניות ----------
const planned = { plan: [], overrides: {}, amounts: 'rounded', cleared: null };

function loadPlan() {
    let saved = null;
    try { saved = localStorage.getItem(PLAN_KEY); } catch { /* אין אחסון: התכנון נשמר רק עד סגירת הדף */ }
    Object.assign(planned, Planner.parse(saved));
}

function planChanged() {
    try {
        localStorage.setItem(PLAN_KEY, Planner.serialize(planned.plan, planned.overrides));
    } catch { /* לא קריטי */ }
    renderActions();
    renderPlanButtons();
    renderPlan();
}

// שינוי בבר גובר על סימון קודם של אותו מצרך ברשימת הקניות
function forgetTicks(name) {
    const same = Planner.aggregate(planned.plan).filter(item => item.bar.includes(name) && item.name in planned.overrides);
    if (!same.length) return;
    for (const item of same) delete planned.overrides[item.name];
    planChanged();
}

const versionOf = drink => {
    if (Object.keys(drink.versions || {}).length && drink.version) return drink.version;
    return 'original';
};
const inPlan = (name, version) => planned.plan.find(d => d.name === name && d.version === version);

// הגרסאות נשלחות כמילון, ולכן שם הגרסה נקבע לפי מה שמוצג בכרטיס
function cardDrink(index) {
    const result = state.results[index], drink = shownVersion(result);
    let version = versionOf(result);
    if (result.picked) version = result.picked;
    return { drink, version };
}

function batchWord(count) {
    if (count === 1) return '1 batch';
    return `${count} batches`;
}

function servingsLabel(drink, count) {
    if (drink.yield_unit === 'batch') return batchWord(count);
    return servingsWord(count);
}

function planButton(drink, version = 'original') {
    let count = state.servings;
    if (drink.yield_unit === 'batch') count = 1;
    const already = inPlan(drink.name, version);
    let note = '';
    if (already) note = `<span class="hint">${servingsLabel(drink, already.servings)} in your plan</span>`;
    return `<button type="button" class="button light" data-add>Add ${servingsLabel(drink, count)} to my plan</button>${note}`;
}

function renderPlanButtons() {
    for (const box of $('grid').querySelectorAll('[data-plan]')) {
        const { drink, version } = cardDrink(box.closest('.card').dataset.index);
        // הכפתור עצמו נשאר במקומו, אחרת לחיצה שמגיעה מיד אחרי הקלדה הייתה נעלמת
        const fresh = document.createElement('div');
        fresh.innerHTML = planButton(drink, version);
        box.querySelector('button').textContent = fresh.querySelector('button').textContent;
        box.querySelector('.hint')?.remove();
        if (fresh.querySelector('.hint')) box.append(fresh.querySelector('.hint'));
    }
}

function addToPlan(index) {
    const { drink, version } = cardDrink(index), already = inPlan(drink.name, version);
    let count = state.servings;
    if (drink.yield_unit === 'batch') count = 1;
    if (already) {
        // גם המצרכים מתעדכנים: תכנון שנשמר לפני שהמתכון תוקן מחזיק כמויות ישנות
        Object.assign(already, { servings: Planner.clampServings(already.servings + count), yield: drink.yield, yield_unit: drink.yield_unit,
            items: drink.ingredients.map(item => item.shop) });
    } else {
        planned.plan.push({ name: drink.name, version, servings: count, yield: drink.yield, yield_unit: drink.yield_unit,
            items: drink.ingredients.map(item => item.shop) });
    }
    planned.cleared = null;
    planChanged();
}

function planDrinkHtml(drink, index) {
    const name = esc(Planner.drinkName(drink));
    let unit = 'servings', note = '';
    if (drink.yield_unit === 'batch') {
        unit = 'batches';
        note = '<small>Counted in full batches</small>';
    }
    return `<li><span class="plan-name">${name}${note}</span>
        <div class="stepper small">
            <button type="button" data-less="${index}" aria-label="Fewer ${unit} of ${name}" aria-disabled="${drink.servings <= 1}">−</button>
            <input type="number" min="1" max="99" step="1" inputmode="numeric" value="${drink.servings}" data-count="${index}" aria-label="${name}, ${unit}">
            <button type="button" data-more-of="${index}" aria-label="More ${unit} of ${name}" aria-disabled="${drink.servings >= Planner.MAX_SERVINGS}">+</button>
        </div>
        <button type="button" class="link" data-remove="${index}" aria-label="Remove ${name}">Remove</button></li>`;
}

function shopItemHtml(item, owned) {
    let checked = '';
    if (owned) checked = 'checked';
    const note = Planner.itemNote(item);
    return `<li><label><input type="checkbox" data-own="${esc(item.name)}" ${checked}>
        <span><b>${esc(item.name)}${note ? ` <i>(${esc(note)})</i>` : ''}</b><small>${esc(item.drinks.join(', '))}</small></span>
        <span class="amount">${esc(Planner.formatItem(item, planned.amounts))}</span></label></li>`;
}

function shopSection(title, items, owned, empty) {
    let body = `<p class="hint">${empty}</p>`;
    if (items.length) body = `<ul class="shop">${items.map(item => shopItemHtml(item, owned)).join('')}</ul>`;
    return `<h3>${title} (${items.length})</h3>${body}`;
}

function amountsChoice(value, label) {
    let checked = '';
    if (planned.amounts === value) checked = 'checked';
    return `<label class="choice"><input type="radio" name="planAmounts" value="${value}" ${checked}><span>${label}</span></label>`;
}

function shoppingHtml() {
    const items = Planner.aggregate(planned.plan);
    const { need, have } = Planner.split(items, state.bar, planned.overrides);
    const unclear = items.flatMap(item => item.check.map(line => ({ name: item.name, ...line })));
    let check = '';
    if (unclear.length) {
        check = `<h3>Check the amount</h3><ul class="unclear">${unclear.map(({ name, text, drink }) =>
            `<li>${esc(name)}: “${esc(text)}” in ${esc(drink)}</li>`).join('')}</ul>`;
    }
    return `<p><strong>${plural(planned.plan.length)}, ${Planner.totalLabel(planned.plan)} in total</strong></p>
        <fieldset class="units"><legend class="amounts-label">Show the list as</legend>
            ${amountsChoice('rounded', 'What to buy')}${amountsChoice('exact', 'Exact amounts')}</fieldset>
        ${shopSection('Need to buy', need, false, 'Nothing. You have it all.')}
        ${shopSection('Already have', have, true, 'Tick anything above that you already have.')}
        ${check}`;
}

function planHtml() {
    if (!planned.plan.length) {
        let back = '';
        if (planned.cleared) back = '<button type="button" class="button" data-restore>Bring my plan back</button>';
        return `<p>Your plan is empty. Press “Add to my plan” on a cocktail to get one shopping list for all your drinks.</p>${back}`;
    }
    return `<ul class="plan-drinks">${planned.plan.map(planDrinkHtml).join('')}</ul>
        <div id="shopping"></div>
        <div class="plan-actions"><button type="button" class="button" data-copy>Copy shopping list</button>
            <button type="button" class="link" data-clear>Clear plan</button></div>
        <textarea id="copyText" readonly hidden rows="8" aria-label="Shopping list text"></textarea>`;
}

/*
 * שורות המשקאות נבנות מחדש רק כשהרשימה עצמה השתנתה. שינוי כמות מעדכן אותן במקום:
 * כך ההקלדה, הפוקוס והלחיצה הבאה לא הולכים לאיבוד.
 */
function renderPlan() {
    if (!$('planner').open) return;
    const active = document.activeElement;
    let selector = null;
    if ($('planBody').contains(active)) {
        const attribute = [...active.attributes].find(a => a.name.startsWith('data-'));
        if (attribute) selector = `[${attribute.name}="${CSS.escape(attribute.value)}"]`;
        else if (active.name === 'planAmounts') selector = `[name=planAmounts][value=${active.value}]`;
    }
    if ($('copyText')) $('copyText').hidden = true;  // הטקסט להעתקה כבר לא תואם את הרשימה
    const top = $('planner').scrollTop;
    const drawn = JSON.stringify([planned.plan.map(Planner.drinkName), Boolean(planned.cleared)]);
    if (renderPlan.drawn !== drawn) {
        $('planBody').innerHTML = planHtml();
        renderPlan.drawn = drawn;
    }
    planned.plan.forEach((drink, index) => {
        const input = $('planBody').querySelector(`[data-count="${index}"]`);
        if (input !== document.activeElement) input.value = drink.servings;
        input.previousElementSibling.setAttribute('aria-disabled', drink.servings <= 1);
        input.nextElementSibling.setAttribute('aria-disabled', drink.servings >= Planner.MAX_SERVINGS);
    });
    if ($('shopping')) $('shopping').innerHTML = shoppingHtml();
    $('planner').scrollTop = top;
    if (selector && !$('planBody').contains(document.activeElement)) {
        ($('planBody').querySelector(selector) || $('plannerTitle')).focus({ preventScroll: true });
    }
}

function setPlanServings(index, value) {
    const servings = Planner.clampServings(value);
    if (planned.plan[index].servings === servings) return;
    planned.plan[index].servings = servings;
    planChanged();
}

async function copyList() {
    const text = Planner.buildText(planned.plan, state.bar, planned.overrides, planned.amounts);
    try {
        await navigator.clipboard.writeText(text);
        $('planStatus').textContent = 'Copied. Paste it into Notes or WhatsApp.';
    } catch {
        const box = $('copyText');  // הדפדפן חסם את ההעתקה: מציגים את הטקסט מסומן
        box.value = text;
        box.hidden = false;
        box.focus();
        box.select();
        $('planStatus').textContent = 'Your browser blocked copying. The list is selected, so you can copy it yourself.';
    }
}

function buildPlan() {
    $('openPlan').addEventListener('click', () => {
        $('planStatus').textContent = '';
        renderPlan.drawn = null;
        $('planner').showModal();
        renderPlan();
    });
    $('closePlan').addEventListener('click', () => $('planner').close());
    $('planBody').addEventListener('click', event => {
        const button = event.target.closest('button');
        if (!button) return;
        const { less, moreOf, remove } = button.dataset;
        $('planStatus').textContent = '';
        if (less) setPlanServings(less, planned.plan[less].servings - 1);
        else if (moreOf) setPlanServings(moreOf, planned.plan[moreOf].servings + 1);
        else if (remove && planned.plan.length > 1) {
            planned.plan.splice(remove, 1);
            const left = new Set(Planner.aggregate(planned.plan).map(item => item.name));
            for (const name of Object.keys(planned.overrides)) if (!left.has(name)) delete planned.overrides[name];
            planChanged();
        } else if (remove || 'clear' in button.dataset) {  // הסרת המשקה האחרון: גם אותה אפשר לבטל
            planned.cleared = { plan: planned.plan, overrides: planned.overrides };
            planned.plan = [];
            planned.overrides = {};
            planChanged();
        } else if ('restore' in button.dataset) {
            Object.assign(planned, planned.cleared, { cleared: null });
            planChanged();
        } else if ('copy' in button.dataset) copyList();
    });
    // תוך כדי הקלדה מקבלים רק מספר תקין. מה שלא תקין חוזר לטווח 1-99 כשיוצאים מהשדה
    $('planBody').addEventListener('focusin', event => {
        if (event.target.matches('[data-count]')) event.target.select();
    });
    $('planBody').addEventListener('input', event => {
        const { count } = event.target.dataset, value = Number(event.target.value);
        $('planStatus').textContent = '';
        if (count && Number.isInteger(value) && value >= 1 && value <= Planner.MAX_SERVINGS) setPlanServings(count, value);
    });
    $('planBody').addEventListener('change', event => {
        const input = event.target;
        if (input.dataset.own) {
            const name = input.dataset.own, item = Planner.aggregate(planned.plan).find(one => one.name === name);
            // סימון שחוזר למצב הרגיל נמחק, כדי שהרשימה תמשיך לעקוב אחרי הבר
            if (Planner.isOwned(item, state.bar, {}) === input.checked) delete planned.overrides[name];
            else planned.overrides[name] = input.checked;
            planChanged();
        } else if (input.dataset.count) {
            setPlanServings(input.dataset.count, input.value);
            input.value = planned.plan[input.dataset.count].servings;
        } else if (input.name === 'planAmounts') {
            planned.amounts = input.value;
            renderPlan();
        }
    });
    // שינוי בלשונית אחרת מתעדכן גם כאן
    window.addEventListener('storage', event => {
        if (event.key !== PLAN_KEY) return;
        loadPlan();
        $('planStatus').textContent = '';
        renderActions();
        renderPlanButtons();
        renderPlan();
    });
}

// ---------- חיבור הכול ----------
async function run() {
    if (!hasPicks()) return;
    resetNote();
    // גוללים פעם אחת בלבד, כדי לא להחזיר למעלה מי שכבר המשיך הלאה בזמן ההמתנה
    let moved = false;
    const show = () => {
        if (moved) return;
        moved = true;
        $('results').querySelector('.results-head').scrollIntoView({ block: 'start' });
        $('resultsTitle').focus({ preventScroll: true });
    };
    const found = await search({ onWait: show });
    if (found === null) return;
    show();
    if (found) post('/api/search', requestBody(ranPicks, { limit: 1, track: true })).catch(() => {});  // אנליטיקה: פעם אחת לכל הרצה
}

async function showMore() {
    const from = state.results.length;
    // הכרטיס החדש הראשון מקבל את הפוקוס, כדי שהמקלדת תמשיך משם
    // רק אם הגולש לא עבר בינתיים למקום אחר, למשל התחיל להקליד
    const more = await search({ append: true }), active = document.activeElement;
    if (more && (active === $('showMore') || active === document.body)) $('grid').querySelector(`.card[data-index="${from}"] .name`)?.focus({ preventScroll: true });
}

function changed(source) {
    remember(source);
    const failed = state.error && ran === null;
    state.error = '';
    refresh();
    if (failed) renderResults();  // כרטיס השגיאה כבר לא רלוונטי
}

function refresh() {
    saveSelection();
    renderActions();
    renderMixer();
    renderBar();
    renderStatus();
}

function setupDialogs() {
    for (const dialog of document.querySelectorAll('dialog')) {
        dialog.addEventListener('click', event => {
            if (event.target === dialog) dialog.close();
        });
    }
    // בכניסה הראשונה צריך לאשר גיל. אחרי האישור החלון הוא "About" רגיל שאפשר לסגור בכל דרך
    const welcome = $('welcome');
    let confirmed = false;
    try { confirmed = localStorage.getItem(AGE_KEY) === 'true'; } catch { /* שואלים שוב */ }
    const showWelcome = () => {
        $('closeX').hidden = !confirmed;
        $('closeWelcome').textContent = confirmed ? 'Back to the cocktails' : 'I am of legal drinking age';
        $('guide').open = confirmed;  // בכניסה הראשונה קצר, וב-"About" ההסבר המלא פתוח
        welcome.showModal();
    };
    $('closeWelcome').addEventListener('click', () => {
        confirmed = true;
        try { localStorage.setItem(AGE_KEY, 'true'); } catch { /* לא קריטי */ }
        welcome.close();
    });
    $('closeX').addEventListener('click', () => welcome.close());
    $('openAbout').addEventListener('click', showWelcome);
    welcome.addEventListener('close', () => { if (!confirmed) showWelcome(); });
    if (!confirmed) showWelcome();
}

function start() {
    loadSelection();
    current = snapshot();
    buildMixer();
    buildBar();
    buildAmounts();
    loadPlan();
    buildPlan();
    setupDialogs();
    Swaps.setup();
    $('grid').addEventListener('click', event => {
        const full = event.target.closest('[data-full]');
        if (full) {
            const article = full.closest('.card');
            setServings(full.dataset.full);
            article.querySelector('.name').focus({ preventScroll: true });
        }
        const swap = event.target.closest('[data-swap]');
        if (swap) Swaps.toggle(swap, cardDrink(swap.closest('.card').dataset.index));
        const add = event.target.closest('[data-add]');
        if (add) addToPlan(add.closest('.card').dataset.index);
        if (event.target.closest('[data-again]')) run();
        if (event.target.closest('[data-both]')) {
            state.familiarity = 'any';
            changed();
            run();
        }
        if (event.target.closest('[data-switch-mode]')) {
            state.mode = 'plan';
            changed();
            run();
        }
        const button = event.target.closest('[data-version]');
        if (!button) return;
        const article = button.closest('.card'), index = Number(article.dataset.index);
        state.results[index].picked = button.dataset.version;
        const image = article.querySelector('img'), open = article.querySelector('.prep').open;
        article.outerHTML = card(state.results[index], index);
        renderPlanButtons();
        $('grid').querySelector(`.card[data-index="${index}"] .prep`).open = open;  // מי שפתח את ההכנה ממשיך לראות אותה
        $('grid').querySelector(`.card[data-index="${index}"] img`).replaceWith(image);  // אותה תמונה, בלי טעינה מחדש
        $('grid').querySelector(`.card[data-index="${index}"] [data-version="${button.dataset.version}"]`).focus({ preventScroll: true });
    });
    // load ו-error לא מבעבעים, לכן מאזינים בשלב הלכידה
    for (const type of ['load', 'error']) {
        $('grid').addEventListener(type, event => event.target.classList.add(type === 'load' ? 'loaded' : 'failed'), true);
    }
    $('showMore').addEventListener('click', unlessDisabled(showMore));
    $('askBartender').addEventListener('click', unlessDisabled(askBartender));
    $('undo').addEventListener('click', unlessDisabled(undo));
    $('resetAll').addEventListener('click', unlessDisabled(resetAll));
    for (const radio of document.querySelectorAll('[name=focus]')) {
        radio.addEventListener('change', () => { state.focus = radio.value; changed(); });
    }
    for (const radio of document.querySelectorAll('[name=mode], [name=familiarity]')) {
        radio.addEventListener('change', () => {
            state[radio.name] = radio.value;
            changed();
        });
    }
    for (const radio of document.querySelectorAll('[name=sort]')) {
        radio.addEventListener('change', () => { resetNote(); search({ sort: radio.value }); });
    }
    $('find').addEventListener('click', run);
    $('findBar').addEventListener('click', run);
    $('findTop').addEventListener('click', run);
    $('update').addEventListener('click', run);
    renderActions();
    renderMixer();
    renderBar();
    renderResults();
    renderAmounts();
    for (const box of [$('spirits'), $('categories')]) {
        box.addEventListener('click', event => {
            if (event.target.closest('[data-retry]')) loadIngredients(box);
        });
    }
    loadIngredients();
}

// retryFrom: האזור שבו נלחץ "Try again", כדי להחזיר אליו את הפוקוס
async function loadIngredients(retryFrom) {
    for (const button of document.querySelectorAll('[data-retry]')) button.textContent = 'Loading…';
    $('ingredientSearch').disabled = true;
    try {
        const response = await fetch('/api/ingredients');
        if (!response.ok) throw new Error(`Server answered ${response.status}`);
        ({ categories, rare = [] } = await response.json());
    } catch {
        const problem = `<div class="load-error"><p role="alert">${retryFrom ? 'Still could not' : 'Could not'} load the ingredients. Check your connection.</p>
            <button type="button" class="button light" data-retry>Try again</button></div>`;
        $('spirits').innerHTML = $('categories').innerHTML = problem;
        retryFrom?.querySelector('[data-retry]').focus({ preventScroll: true });
        return;
    }
    $('ingredientSearch').disabled = false;
    // מצרך שנשמר בעבר וכבר לא בתפריט יוצא מהבחירה
    const known = new Set([...categories.flatMap(c => c.items), ...rare].map(i => i.name));
    state.bar = new Set([...state.bar].filter(name => known.has(name)));
    current = snapshot();
    refresh();
    retryFrom?.querySelector('.tile, summary')?.focus({ preventScroll: true });
}

start();
