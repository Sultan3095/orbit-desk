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
