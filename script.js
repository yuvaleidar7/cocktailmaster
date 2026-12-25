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
    { label: 'Spirit-forward', flavors: { strong: 9 } },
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

const $ = id => document.getElementById(id);
const esc = text => String(text).replace(/[&<>"']/g, c => `&#${c.charCodeAt(0)};`);

// ---------- מצב ----------
const FOCUS = ['balanced', 'ingredients', 'taste'];
const EMPTY = { results: [], total: 0, ready: 0, notice: '', spirits: [], error: '' };
const state = { flavors: {}, bar: new Set(), focus: 'balanced', ...EMPTY };
// הבחירות שלפיהן מוצגות התוצאות: המפתח להשוואה והבחירות עצמן. null = עוד לא הייתה הרצה
let ran = null, ranPicks = null;
let categories = [];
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
    } catch { /* אין אחסון זמין: מתחילים מבחירה ריקה */ }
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

const snapshot = () => ({ flavors: { ...state.flavors }, bar: [...state.bar], focus: state.focus });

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
}

function undo() {
    const previous = history.pop();
    if (!previous) return;
    state.flavors = { ...previous.flavors };
    state.bar = new Set(previous.bar);
    state.focus = previous.focus;
    current = snapshot();
    lastStep = {};
    if (previous.shown) {
        pending?.abort();
        // ביטול של "Reset all" מחזיר גם את הקוקטיילים שהוצגו
        ({ ran, ranPicks } = previous.shown);
        Object.assign(state, previous.shown.state);
        renderResults();
    }
    refresh();
}

function clearResults() {
    pending?.abort();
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
    $('ingredientSearch').value = '';
    changed();
    history.at(-1).shown = shown;
    renderResults();
    $('undo').focus({ preventScroll: true });
}

function renderActions() {
    const picks = state.bar.size + Object.keys(state.flavors).length;
    $('actions').hidden = !picks && !history.length;
    $('pickCount').textContent = picks === 1 ? '1 choice' : `${picks} choices`;
    $('undo').disabled = !history.length;
    $('resetAll').disabled = !picks;
}

// ---------- מד הטעמים ----------
function flavorWord(value) {
    if (value === 0) return 'None';
    if (value <= 3) return 'A hint';
    if (value <= 6) return 'Medium';
    return value <= 8 ? 'Bold' : 'Intense';
}

function buildMixer() {
    $('sliders').innerHTML = AXES.map(({ id, label }) => `
        <div class="slider off" id="row-${id}" style="--c:var(--${id})">
            <label for="flavor-${id}">${label}</label>
            <input type="range" id="flavor-${id}" min="1" max="10" step="1" value="5">
            <output for="flavor-${id}"></output>
        </div>`).join('');
    $('presets').innerHTML = PRESETS.map((p, i) =>
        `<button type="button" class="chip" data-preset="${i}">${esc(p.label)}</button>`).join('');
    $('layers').innerHTML = AXES.map(({ id }) =>
        `<rect id="layer-${id}" x="30" y="0" width="140" height="1" fill="var(--${id})" style="transform:translateY(250px) scaleY(0)"/>`).join('');

    for (const { id } of AXES) {
        const input = $(`flavor-${id}`);
        const set = () => { state.flavors[id] = Number(input.value); changed(id); };
        input.addEventListener('input', set);
        // לחיצה על הידית בלי להזיז אותה גם מפעילה את הטעם
        input.addEventListener('click', () => { if (state.flavors[id] !== Number(input.value)) set(); });
        // בטלפון: אצבע שהתחילה על מחוון וגללה את הדף לא אמורה לשנות את הטעם
        let before;
        input.addEventListener('pointerdown', () => { before = { flavors: { ...state.flavors }, steps: history.length }; });
        input.addEventListener('pointercancel', () => {
            state.flavors = before.flavors;
            history.length = Math.min(history.length, before.steps);
            current = snapshot();
            lastStep = {};
            refresh();
        });
        $(`row-${id}`).addEventListener('click', event => {
            if (event.target.closest('output button')) { delete state.flavors[id]; changed(); input.focus(); }
        });
    }
    $('presets').addEventListener('click', event => {
        const button = event.target.closest('[data-preset]');
        if (!button) return;
        const active = button.getAttribute('aria-pressed') === 'true';
        state.flavors = active ? {} : { ...PRESETS[button.dataset.preset].flavors };
        changed();
    });
    $('resetFlavors').addEventListener('click', () => { state.flavors = {}; changed(); $('mixerTitle').focus({ preventScroll: true }); });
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
        input.min = value === 0 ? 0 : 1;  // "ללא אלכוהול": הידית נמצאת על 0, ומשם אפשר לחזור ל-1
        input.value = on ? value : 5;
        input.style.setProperty('--fill', `${(input.value - input.min) / (10 - input.min) * 100}%`);
        input.setAttribute('aria-valuetext', on ? `${value} of 10, ${flavorWord(value)}` : 'Any');
        const output = row.querySelector('output');
        output.innerHTML = on
            ? `<button type="button" aria-label="${label}: ${value} of 10. Set back to any">${value || 'None'}</button>`
            : '<span class="any">Any</span>';
        const height = total ? liquid * (value || 0) / total : 0;
        bottom -= height;
        $(`layer-${id}`).style.transform = `translateY(${bottom}px) scaleY(${height})`;
    }
    for (const button of $('presets').children) {
        button.setAttribute('aria-pressed', sameFlavors(PRESETS[button.dataset.preset].flavors, state.flavors));
    }
    $('resetFlavors').hidden = !Object.keys(state.flavors).length;
}

// ---------- הבר שלי ----------
function chip({ name }) {
    return `<button type="button" class="chip" data-name="${esc(name)}" aria-pressed="${state.bar.has(name)}">` +
        `${esc(name)}</button>`;
}

// "Bailey's", "7up" ו-"anejo" מוצאים את "baileys", "7-up" ו-"añejo"
const plain = text => text.normalize('NFD').replace(/[\u0300-\u036f]/g, '').toLowerCase().replace(/[^a-z0-9]/g, '');

function renderCategories() {
    // הקבוצה הראשונה היא סוגי האלכוהול, והיא מוצגת למעלה ליד הטעמים
    const [spirits, ...others] = categories;
    $('spirits').innerHTML = spirits.items.map(chip).join('');
    const typed = $('ingredientSearch').value.trim(), term = plain(typed);
    if (typed) {
        const hits = !term ? [] : categories.flatMap(c => c.items).filter(i =>
            plain(i.name).includes(term) || i.aliases.some(alias => plain(alias).includes(term)));
        $('categories').innerHTML = `<div class="chips" style="padding-top:14px">${
            hits.map(chip).join('') || `“${esc(typed)}” is not in the list. Try a more general name.`}</div>`;
    } else {
        const open = new Set([...document.querySelectorAll('#categories details[open]')].map(d => d.dataset.category));
        const first = !document.querySelector('#categories details') && !renderBar.drawn;
        $('categories').innerHTML = others.map(({ category, items }, index) => {
            const all = expanded.has(category);
            const shown = items.filter((item, i) => all || i < CHIPS_SHOWN || state.bar.has(item.name));
            const more = items.length - shown.length;
            const isOpen = first || renderBar.reopen ? index === 0 : open.has(category);
            return `<details data-category="${esc(category)}" ${isOpen ? 'open' : ''}>
                <summary>${esc(category)}</summary>
                <div class="chips">${shown.map(chip).join('')}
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
        `<button type="button" data-name="${esc(name)}" aria-label="Remove ${esc(name)}">${esc(name)} ×</button>`).join('')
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
                .querySelectorAll('.chip')[shown]?.focus({ preventScroll: true });
            return;
        }
        const button = event.target.closest('[data-name]');
        if (!button) return;
        const { name } = button.dataset, top = button.getBoundingClientRect().top;
        const list = button.closest('#categories, #spirits');
        if (!state.bar.delete(name)) state.bar.add(name);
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
    $('clearBar').addEventListener('click', () => { state.bar.clear(); changed(); $('barTitle').focus({ preventScroll: true }); });
    $('ingredientSearch').addEventListener('input', renderBar);
}

// ---------- תוצאות ----------
function tasteBars(drink) {
    return `<div class="taste">${AXES.map(({ id, label }) => {
        const value = drink.flavor[id], target = ranPicks?.flavors[id];
        const wanted = target === undefined ? '' : `<u style="left:${Math.max(1, target) * 10}%"></u>`;
        const title = `${label} ${value} of 10` + (target === undefined ? '' : `, you asked for ${target}`);
        return `<div style="--c:var(--${id})" title="${title}"><span>${label}</span>` +
            `<i><b style="width:${value * 10}%"></b>${wanted}</i><span>${value}</span></div>`;
    }).join('')}</div>`;
}

// התמונה הראשונה נטענת מיד, והשאר רק כשמתקרבים אליהן בגלילה
function photo(drink, index) {
    let badge = '';
    if (drink.ready) badge = '<span class="badge ready">You can make this</span>';
    else if (drink.match !== null || drink.fit !== null) badge = `<span class="badge">${drink.score}% match</span>`;
    return `<span class="photo"><img ${index ? 'loading="lazy"' : 'fetchpriority="high"'} decoding="async" width="640" height="640" alt="${esc(drink.name)}"
        src="/images/${encodeURIComponent(drink.image)}">${badge}</span>`;
}

function haveLine(drink) {
    const parts = [];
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
    const label = drink.source === 'Home bar' ? 'Photo of a similar drink' : 'Photo';
    const license = c.license ? `, <a href="${esc(c.license_url)}">${esc(c.license)}</a>, ${esc(c.changes || 'cropped')}` : '';
    return `<p class="credit">${label}: <a href="${esc(c.page)}">${esc(c.title)}</a> by ${esc(c.author)}${license}</p>`;
}

// כרטיס מלא: טעמים, מרכיבים במ"ל והוראות הכנה
function card(result, index) {
    const version = result.picked || result.version;
    const drink = result.versions[version] || result;
    const names = { everyday: 'Everyday version', original: 'Original recipe' };
    const switcher = Object.keys(result.versions).length < 2 ? '' : `<div class="versions" role="group" aria-label="Recipe version">${
        ['everyday', 'original'].map(v =>
            `<button type="button" data-version="${v}" aria-pressed="${v === version}">${names[v]}</button>`).join('')}</div>`;
    const changed = !Object.keys(result.versions).length ? '' : `<p class="hint">${version === 'everyday'
        ? `Everyday version. The original uses ${esc(result.original_rare.join(', '))}, so this one tastes a little different.`
        : `Needs something most homes don't have: ${esc(drink.rare.join(', '))}.`}</p>`;
    const missing = new Set(drink.missing);
    const items = drink.ingredients.map(({ name, measure, key }) => {
        const state = drink.match === null || !key ? '' : missing.has(key) ? 'add' : 'have';
        const note = { have: '<span class="sr"> (you have it)</span>', add: ' <em>add</em>', '': '' }[state];
        return `<li class="${state}"><span>${esc(name)}${note}</span><span>${esc(measure)}</span></li>`;
    }).join('');
    return `<article class="card" data-index="${index}">
        ${photo(drink, index)}
        <div class="card-body">
            <h3 class="name">${index + 1}. ${esc(drink.name)}</h3>
            <p class="tags">${esc(describe(drink))}</p>
            ${tasteBars(drink)}
            <p class="missing">${haveLine(drink)}</p>
        </div>
        <div class="recipe">
            ${switcher}${changed}
            <h4>Ingredients</h4>
            <ul>${items}</ul>
            <h4>Preparation</h4>
            <ol>${drink.preparation.map(step => `<li>${esc(step)}</li>`).join('')}</ol>
            ${drink.notes.length ? `<div class="notes"><h4>Special instructions</h4>${
                drink.notes.map(note => `<p>${esc(note)}</p>`).join('')}</div>` : ''}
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
    focusMatters() ? state.focus : null]);

// from: כשמוסיפים "5 הבאים" מציירים רק את החדשים, כדי שהתמונות הקיימות לא יהבהבו
function renderResults(from = 0) {
    const { results, total, ready } = state;
    const searched = ran !== null;
    $('resultsTitle').textContent = !searched ? 'Your five cocktails' : !total ? 'No match'
        : results.length < 5 ? plural(results.length) : `Your top ${results.length}`;
    for (const bone of $('grid').querySelectorAll('.skeleton')) bone.remove();
    if (from) $('grid').insertAdjacentHTML('beforeend', results.slice(from).map((r, i) => card(r, from + i)).join(''));
    else $('grid').innerHTML = !searched
        ? '<div class="empty"><h3>Nothing mixed yet</h3><p id="emptyText"></p></div>'
        : results.map(card).join('') || `<div class="empty"><h3>Nothing fits that combination</h3>
            <p>Remove an ingredient or set a flavor back to “Any”.</p></div>`;
    $('showMore').hidden = !searched || results.length >= total;
    $('noteBox').hidden = !searched || !total;
    renderStatus();
}

// אומר למשתמש אם התוצאות עדיין תואמות את מה שמסומן
function renderStatus() {
    const stale = ran !== null && ran !== selectionKey();
    $('grid').classList.toggle('stale', stale);
    $('resultsNote').textContent = state.error ? state.error
        : ran === null || !state.total && !stale ? ''
        : stale && !hasPicks() ? 'Nothing is selected now. Pick an ingredient or a flavor to search again.'
        : stale ? 'Your choices changed. Press “Find my cocktails” to update.'
        : [state.notice, 'Best match first.', state.ready ? `You can already make ${state.ready}${
            state.spirits.length ? ` with ${state.spirits.join(' or ')}` : ''} without adding anything.` : ''].filter(Boolean).join(' ');
    if ($('emptyText')) $('emptyText').textContent = hasPicks() ? 'Your choices are ready. Press “Find my cocktails”.'
        : 'Pick a flavor, a kind of alcohol or both, then press “Find my cocktails”.';
    $('find').disabled = $('findTop').disabled = $('findBar').disabled = !hasPicks();
    $('focusBox').hidden = !focusMatters();
    for (const radio of document.querySelectorAll('[name=focus]')) radio.checked = radio.value === state.focus;
}

const picksNow = () => ({ ingredients: [...state.bar], flavors: { ...state.flavors }, focus: state.focus });
const requestBody = (picks, extra = {}) => JSON.stringify({ ...picks, session_id: sessionId(), ...extra });

const post = (url, body, signal) =>
    fetch(url, { method: 'POST', headers: { 'Content-Type': 'application/json' }, body, signal });

// מחזיר true כשהתוצאות הוצגו, false בשגיאה ו-null כשהחיפוש בוטל
let pending;
async function search({ append = false, onWait } = {}) {
    // "5 הבאים" ממשיך את הרשימה שעל המסך, גם אם הבחירות השתנו מאז
    const key = append ? ran : selectionKey(), picks = append ? ranPicks : picksNow();
    pending?.abort();
    const request = pending = new AbortController();
    $('grid').setAttribute('aria-busy', 'true');
    // תשובה מהירה מוצגת מיד. רק כשמחכים מופיע שלד, ואחרי כמה שניות גם הסבר
    const waits = [setTimeout(() => {
        if (append) $('grid').insertAdjacentHTML('beforeend', SKELETON);
        else {
            $('grid').classList.remove('stale');
            $('grid').innerHTML = SKELETON.repeat(2);
            $('resultsTitle').textContent = 'Mixing your cocktails';
            $('resultsNote').textContent = '';
            $('showMore').hidden = $('noteBox').hidden = true;
        }
        onWait?.();
    }, 180), setTimeout(() => {
        $('resultsNote').textContent = 'Still mixing. The first search after a break can take up to a minute.';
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
        renderResults(offset);
        return true;
    } catch (error) {
        if (error.name === 'AbortError') return null;
        state.error = error.status === 429 ? 'That was a lot of searches. Wait a minute, then try again.'
            : append ? 'Could not load more cocktails. Press “Show the next 5” to try again.'
            : 'Could not load cocktails. Check your connection and press “Find my cocktails” again.';
        renderResults(append ? state.results.length : 0);
        return false;
    } finally {
        waits.forEach(clearTimeout);
        if (pending === request) $('grid').removeAttribute('aria-busy');
    }
}

// ---------- הערת הברמן (AI) ----------
const NOTE_HINT = 'Get a short AI tip on which of these to make first.';
let noteRequest;

function resetNote() {
    noteRequest?.abort();
    $('noteText').textContent = NOTE_HINT;
    $('askBartender').disabled = false;
}

async function askBartender() {
    noteRequest?.abort();
    const request = noteRequest = new AbortController();
    $('askBartender').disabled = true;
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
    $('askBartender').disabled = false;
}

// ---------- חיבור הכול ----------
async function run() {
    if (!hasPicks()) return;
    resetNote();
    const show = () => $('results').querySelector('.results-head').scrollIntoView({ block: 'start' });
    const found = await search({ onWait: show });
    if (found === null) return;
    show();
    if (found) post('/api/search', requestBody(ranPicks, { limit: 1, track: true })).catch(() => {});  // אנליטיקה: פעם אחת לכל הרצה
}

function changed(source) {
    remember(source);
    refresh();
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
    setupDialogs();
    $('grid').addEventListener('click', event => {
        const button = event.target.closest('[data-version]');
        if (!button) return;
        const article = button.closest('.card'), index = Number(article.dataset.index);
        state.results[index].picked = button.dataset.version;
        const image = article.querySelector('img');
        article.outerHTML = card(state.results[index], index);
        $('grid').querySelector(`.card[data-index="${index}"] img`).replaceWith(image);  // אותה תמונה, בלי טעינה מחדש
        $('grid').querySelector(`.card[data-index="${index}"] [data-version="${button.dataset.version}"]`).focus({ preventScroll: true });
    });
    // load ו-error לא מבעבעים, לכן מאזינים בשלב הלכידה
    for (const type of ['load', 'error']) {
        $('grid').addEventListener(type, event => event.target.classList.add(type === 'load' ? 'loaded' : 'failed'), true);
    }
    $('showMore').addEventListener('click', () => search({ append: true }));
    $('askBartender').addEventListener('click', askBartender);
    $('undo').addEventListener('click', undo);
    $('resetAll').addEventListener('click', resetAll);
    for (const radio of document.querySelectorAll('[name=focus]')) {
        radio.addEventListener('change', () => { state.focus = radio.value; changed(); });
    }
    $('find').addEventListener('click', run);
    $('findBar').addEventListener('click', run);
    $('findTop').addEventListener('click', run);
    renderActions();
    renderMixer();
    renderBar();
    renderResults();
    $('categories').addEventListener('click', event => {
        if (event.target.closest('[data-retry]')) loadIngredients();
    });
    loadIngredients();
}

async function loadIngredients() {
    try {
        const response = await fetch('/api/ingredients');
        if (!response.ok) throw new Error(`Server answered ${response.status}`);
        categories = (await response.json()).categories;
    } catch {
        $('spirits').innerHTML = '';
        $('categories').innerHTML = `<p class="load-error">Could not load the ingredients. Check your connection.</p>
            <button type="button" class="button" data-retry>Try again</button>`;
        return;
    }
    // מצרך שנשמר בעבר וכבר לא בתפריט יוצא מהבחירה
    const known = new Set(categories.flatMap(c => c.items.map(i => i.name)));
    state.bar = new Set([...state.bar].filter(name => known.has(name)));
    current = snapshot();
    refresh();
}

start();
