// swaps.js
// תחליפים למצרך: חלונית שנפתחת ליד המצרך, עם תחליפים קבועים מהשרת ושאלה חופשית ל-AI.
// נטען לפני script.js, ומשתמש ב-$, esc ו-post שמוגדרים שם.
const Swaps = (() => {
    const EDGE = 12;  // מרחק מינימלי מקצה המסך
    let book = null;  // { swaps, tips } מהשרת
    let loading = null;
    let current = null;  // { button, drink, version, index, above }
    let question = null;  // AbortController של הבדיקה הפתוחה

    function load() {
        if (!loading) {
            loading = fetch('/api/substitutions').then(response => {
                if (!response.ok) throw new Error(`Server answered ${response.status}`);
                return response.json();
            }).then(data => { book = data; }).catch(() => { loading = null; });  // הפתיחה הבאה תנסה שוב
        }
        return loading;
    }

    function button(name, index) {
        return `<button type="button" class="swap" data-swap="${index}" aria-haspopup="dialog" aria-expanded="false">${esc(name)}
            <i class="swap-mark" aria-hidden="true">?</i><span class="sr"> (see swaps)</span></button>`;
    }

    // ---------- תוכן ----------
    function listHtml(item) {
        if (!book) return '<p>Could not load the swaps. Close this and try again, or ask below.</p>';
        const entry = book.swaps[item.swap];
        if (!entry) return '<p>No ready swaps for this one. Ask about something you have.</p>';
        const allowed = entry.swaps.filter(([, , alcohol]) => !(alcohol && current.drink.alcohol_free));
        const swaps = allowed.map(([name, how]) => `<li><b>${esc(name)}</b><span>${esc(how)}</span></li>`).join('');
        const tip = book.tips[current.drink.family]?.[entry.role];
        let tipHtml = '';
        if (tip) tipHtml = `<p class="swap-tip">${esc(tip)}</p>`;
        return `<ul>${swaps}</ul>${tipHtml}`;
    }

    function render(item) {
        $('swapPop').innerHTML = `<div class="swap-scroll">
            <div class="swap-head">
                <h3 id="swapTitle">${esc(item.name)}</h3>
                <button type="button" class="swap-close" aria-label="Close">
                    <svg viewBox="0 0 24 24" width="18" height="18" aria-hidden="true"><path d="M5 5 19 19M19 5 5 19" stroke="currentColor" stroke-width="2.5" stroke-linecap="round"/></svg>
                </button>
            </div>
            <h4>Don't have it, or don't like it?</h4>
            <div id="swapList"><p>Loading swaps…</p></div>
            <form id="swapForm">
                <label for="swapHave">I have something else</label>
                <div class="swap-ask">
                    <input type="text" id="swapHave" maxlength="60" placeholder="For example: mango" autocomplete="off" enterkeyhint="go" dir="auto">
                    <button type="submit">Check</button>
                </div>
            </form>
            <div id="swapAnswer" role="status"></div>
        </div>`;
    }

    // ---------- מיקום ----------
    // קואורדינטות של הדף ולא של המסך, כדי שהחלונית תיגלל יחד עם המצרך
    function place() {
        if (!current) return;
        const pop = $('swapPop');
        const row = current.button.getBoundingClientRect();
        const mark = current.button.querySelector('.swap-mark').getBoundingClientRect();
        const middle = mark.left + mark.width / 2;
        const farthest = document.documentElement.clientWidth - pop.offsetWidth - EDGE;
        const left = Math.max(EDGE, Math.min(middle - pop.offsetWidth / 2, farthest));
        const needed = pop.offsetHeight + EDGE;
        if (current.above === undefined) current.above = window.innerHeight - row.bottom < needed && row.top > needed;
        let top = row.bottom + 4;
        if (current.above) top = row.top - pop.offsetHeight - 4;
        pop.classList.toggle('above', current.above);
        pop.style.left = `${left + window.scrollX}px`;
        pop.style.top = `${top + window.scrollY}px`;
        pop.style.setProperty('--arrow', `${middle - left}px`);
    }

    // ---------- פתיחה וסגירה ----------
    async function open(trigger, { drink, version }) {
        close();
        const index = Number(trigger.dataset.swap), item = drink.ingredients[index];
        const opened = current = { button: trigger, drink, version, index };
        trigger.setAttribute('aria-expanded', 'true');
        render(item);
        $('swapPop').hidden = false;
        place();
        $('swapPop').focus({ preventScroll: true });
        if (!book) await load();
        if (current !== opened) return;  // נסגרה או עברה למצרך אחר בזמן הטעינה
        $('swapList').innerHTML = listHtml(item);
        opened.above = undefined;  // הגובה השתנה, אז בוחרים צד מחדש
        place();
        $('swapPop').scrollIntoView({ block: 'nearest' });
    }

    function close() {
        if (!current) return;
        const { button: trigger } = current, pop = $('swapPop');
        const hadFocus = pop.contains(document.activeElement);
        question?.abort();
        current = null;
        trigger.setAttribute('aria-expanded', 'false');
        if (hadFocus) trigger.focus({ preventScroll: true });
        pop.hidden = true;
    }

    function toggle(trigger, shown) {
        if (current?.button === trigger) close();
        else open(trigger, shown);
    }

    // ---------- "יש לי מצרך אחר" ----------
    function answer(html) {
        $('swapAnswer').innerHTML = html;
        place();
        const inside = $('swapPop').querySelector('.swap-scroll');
        inside.scrollTop = inside.scrollHeight;
        $('swapPop').scrollIntoView({ block: 'nearest' });
    }

    function answerHtml({ fits, why, balance }) {
        let verdict = '<strong class="no">✕ Not a good fit</strong>', next = 'Try instead';
        if (fits) {
            verdict = '<strong class="yes">✓ Good fit</strong>';
            next = 'How to balance';
        }
        let balanceHtml = '';
        if (balance) balanceHtml = `<p dir="auto"><b>${next}:</b> ${esc(balance)}</p>`;
        return `${verdict}<p dir="auto">${esc(why)}</p>${balanceHtml}<p class="swap-small">Answered by AI, so it can be wrong. It does not check allergies.</p>`;
    }

    function problem(status) {
        if (status === 429) return 'That was a lot of questions. Try again in a little while.';
        if (status === 422) return 'Type the name of one ingredient, for example “mango”.';
        return 'Could not check this right now. The swaps above still work.';
    }

    async function check() {
        const have = $('swapHave').value.trim();
        if (!have) {
            $('swapHave').focus();
            return;
        }
        question?.abort();
        const request = question = new AbortController();
        const { drink, version, index } = current;
        const submit = $('swapForm').querySelector('button');
        submit.setAttribute('aria-disabled', 'true');
        $('swapPop').focus({ preventScroll: true });  // סוגר את המקלדת בטלפון, שמסתירה את התשובה
        answer('<p>Checking…</p>');
        let html;
        try {
            const response = await post('/api/substitution-check',
                JSON.stringify({ cocktail: drink.name, version, ingredient: index, have }), request.signal);
            if (response.ok) html = answerHtml(await response.json());
            else html = `<p>${problem(response.status)}</p>`;
        } catch {
            html = `<p>${problem()}</p>`;
        }
        if (request.signal.aborted) return;  // החלונית נסגרה, או שנשלחה שאלה חדשה
        submit.removeAttribute('aria-disabled');
        answer(html);
    }

    // החלונית נמצאת בסוף הדף. יציאה ממנה עם Tab סוגרת אותה ומחזירה למצרך, ולא לתחתית העמוד
    function leaveWithTab(event) {
        if (event.key !== 'Tab') return;
        const controls = [...$('swapPop').querySelectorAll('button, input')], active = document.activeElement;
        const leavesBack = event.shiftKey && (active === $('swapPop') || active === controls[0]);
        const leavesForward = !event.shiftKey && active === controls.at(-1);
        if (!leavesBack && !leavesForward) return;
        event.preventDefault();
        close();
    }

    // ---------- חיבור ----------
    function setup() {
        const pop = $('swapPop');
        const isOutside = target => !pop.contains(target) && !target.closest?.('[data-swap]');
        load();
        pop.addEventListener('click', event => {
            if (event.target.closest('.swap-close')) close();
        });
        pop.addEventListener('keydown', leaveWithTab);
        pop.addEventListener('submit', event => {
            event.preventDefault();
            if (!$('swapForm').querySelector('[aria-disabled]')) check();
        });
        // גלילה באצבע שולחת pointercancel ולא pointerup, ולכן היא לא סוגרת את החלונית
        let pressedOutside = false;
        document.addEventListener('pointerdown', event => { pressedOutside = isOutside(event.target); });
        document.addEventListener('pointercancel', () => { pressedOutside = false; });
        document.addEventListener('pointerup', event => {
            if (current && pressedOutside && isOutside(event.target)) close();
        });
        document.addEventListener('focusin', event => {
            if (current && isOutside(event.target)) close();
        });
        document.addEventListener('keydown', event => {
            if (event.key === 'Escape' && !event.isComposing) close();
        });
        window.addEventListener('resize', place);
    }

    return { button, toggle, close, setup };
})();
