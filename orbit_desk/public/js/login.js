/* Frappe's own login script attaches the submit handler inside frappe.ready(), which waits for
   every stylesheet. Until then the form has no action and its inputs have no name attributes, so a
   click or Enter does a plain GET submit to the current URL: the fields are dropped, the page
   reloads as "/?" and nothing says why. Hold that first submit until Frappe's handler exists, then
   submit once - one click, one login attempt. */
(function () {
	function bound(form) {
		try { var ev = window.jQuery && jQuery._data(form, "events"); return !!(ev && ev.submit && ev.submit.length); }
		catch (e) { return false; }
	}
	var queued = false;
	document.addEventListener("submit", function (e) {
		var form = e.target;
		if (!form || !form.classList || !form.classList.contains("form-login")) return;
		if (bound(form)) return;                        // Frappe's handler runs; nothing to do
		e.preventDefault();                             // never let the browser reload the empty form
		if (e.stopImmediatePropagation) e.stopImmediatePropagation();
		if (queued) return;                             // a retry is already waiting
		queued = true;
		var tries = 0;
		(function wait() {
			if (bound(form)) { queued = false; form.requestSubmit ? form.requestSubmit() : form.submit(); return; }
			if (++tries > 50) { queued = false; form.submit(); return; }   // ~10s: fall back to the old behaviour
			setTimeout(wait, 200);
		})();
	}, true);
})();

/* Login page: starfield, theme from the last desk choice, EN/AR switch (Frappe's own _lang param). */
(function () {
	const saved = (function () { try { return localStorage.getItem('orbit_desk_theme'); } catch (e) { return null; } })();
	document.documentElement.setAttribute('data-orbit-theme', saved || 'orbit');
	document.addEventListener('DOMContentLoaded', () => {
		const stars = document.createElement('div'); stars.id = 'od-stars'; document.body.prepend(stars);
		const url = new URL(location.href), cur = url.searchParams.get('_lang') || document.documentElement.lang || 'en';
		const box = document.createElement('div'); box.className = 'od-login-ctl';
		[['en', 'EN'], ['ar', 'عربي']].forEach(([l, label]) => {
			const b = document.createElement('button'); b.type = 'button'; b.textContent = label; b.setAttribute('aria-pressed', String(cur.slice(0, 2) === l));
			b.onclick = () => { url.searchParams.set('_lang', l); location.href = url.toString(); }; box.appendChild(b);
		});
		const th = document.createElement('button'); th.type = 'button'; th.textContent = '◐';
		const order = ['orbit', 'galaxy', 'galaxy-black', 'light', 'dark'];
		th.onclick = () => { const c = document.documentElement.getAttribute('data-orbit-theme'); const n = order[(order.indexOf(c) + 1) % order.length]; document.documentElement.setAttribute('data-orbit-theme', n); try { localStorage.setItem('orbit_desk_theme', n); } catch (e) {} };
		box.appendChild(th); document.body.appendChild(box);
	});
})();
