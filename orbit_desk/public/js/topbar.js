/* Odoo-style top bar: every workspace in one row, hover opens a menu of its items.
   Items are fetched once per workspace on first hover and cached. No polling, no MutationObserver. */
(function () {
	if (window.OrbitTopbar) return;
	const isAr = () => (frappe.boot.orbit_desk && frappe.boot.orbit_desk.lang || frappe.boot.lang) === 'ar';
	const esc = (s) => String(s == null ? '' : s).replace(/[&<>"]/g, c => ({ '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;' }[c]));
	const OPEN_DELAY = 110, CLOSE_DELAY = 320;
	let bar, nav, more, pages = [], cache = {}, openTimer, closeTimer, current = null, built = false, modBtn = null, panel = null;
	const WORDS = {
		en: { modules: 'Modules', lang: 'Language', theme: 'Theme', none: 'No modules to show', label: 'Modules and language' },
		ar: { modules: 'الموديولز', lang: 'اللغة', theme: 'المظهر', none: 'لا توجد موديولز', label: 'الموديولز واللغة' }
	};
	const words = () => isAr() ? WORDS.ar : WORDS.en;

	function slug(s) { return (frappe.router && frappe.router.slug) ? frappe.router.slug(s) : String(s).toLowerCase().replace(/\s+/g, '-'); }
	function push(path) { if (frappe.router && frappe.router.push_state) frappe.router.push_state(path); else window.location.assign(path); }
	function go(item) {
		closeMenu();
		if (item.path) return push(item.path);
		const t = item.type, to = item.to;
		if (t === 'DocType') frappe.set_route(item.view === 'Tree' ? ['Tree', to] : slug(to));
		else if (t === 'Report') frappe.set_route('query-report', to);
		else if (t === 'Page') frappe.set_route(to);
		else if (t === 'Dashboard') frappe.set_route('dashboard-view', to);
		else frappe.set_route(slug(to));
	}
	function open_workspace(name) {
		closeMenu(); closePanel();
		if (v16()) { const ws = pages.find(p => p.name === name); const first = ws && ws.first; if (first) return push(first); return push('/desk/' + ((frappe.router && frappe.router.shell_slug) ? frappe.router.shell_slug(name) : slug(name))); }
		frappe.set_route(slug(name));
	}
	/* Frappe 16 keeps its navigation in frappe.boot.module_sidebars (one entry per app or module), so we read that. */
	function v16() { return !!(frappe.boot && frappe.boot.module_sidebars && frappe.ui && frappe.ui.sidebar_item && frappe.ui.sidebar_item.get_route); }
	function v16_pages() {
		const out = [], ms = frappe.boot.module_sidebars;
		Object.keys(ms).forEach(shell => {
			const items = v16_items(shell); if (!items.length) return;
			out.push({ name: shell, title: shell, first: items[0].path });
		});
		return out;
	}
	function v16_items(shell) {
		const entry = frappe.boot.module_sidebars[shell], res = []; let group = '';
		((entry && entry.items) || []).forEach(it => {
			if (it.type === 'Section Break') { group = it.label || ''; return; }
			if (it.type === 'Spacer' || it.hidden || !it.link_to && !it.url) return;
			let path = '';
			try { path = frappe.ui.sidebar_item.get_route(it, false, shell) || ''; } catch (e) { path = ''; }
			if (!path) return;
			if (typeof path === 'object') path = path.path || '';
			res.push({ label: it.label || it.link_to, group, path });
		});
		return res;
	}

	function menuEl() {
		let m = document.getElementById('od-tb-menu');
		if (!m) {
			m = document.createElement('div'); m.id = 'od-tb-menu'; m.setAttribute('role', 'menu'); document.body.appendChild(m);
			m.addEventListener('mouseenter', () => clearTimeout(closeTimer));
			m.addEventListener('mouseleave', scheduleClose);
		}
		return m;
	}
	function closeMenu() { clearTimeout(openTimer); clearTimeout(closeTimer); const m = document.getElementById('od-tb-menu'); if (m) m.classList.remove('open'); document.querySelectorAll('#od-topbar .od-ws.hov').forEach(x => x.classList.remove('hov')); current = null; }
	function scheduleClose() { clearTimeout(openTimer); clearTimeout(closeTimer); closeTimer = setTimeout(closeMenu, CLOSE_DELAY); }

	function render(menu, ws, items) {
		let h = '<a class="od-tb-head" data-ws="' + esc(ws.name) + '">' + window.OrbitIcons.html(ws.name) + '<b>' + esc(ws.title) + '</b></a>', last = null;
		if (!items.length) h += '<div class="od-tb-empty">' + (isAr() ? 'لا توجد عناصر' : 'No items') + '</div>';
		items.forEach((it, i) => {
			if (it.group !== last) { last = it.group; if (it.group) h += '<div class="od-tb-group">' + esc(it.group) + '</div>'; }
			h += '<a class="od-tb-item" data-i="' + i + '">' + esc(it.label) + '</a>';
		});
		menu.innerHTML = h;
		menu.querySelector('.od-tb-head').onclick = () => open_workspace(ws.name);
		menu.querySelectorAll('.od-tb-item').forEach(a => a.onclick = () => go(items[+a.dataset.i]));
	}
	function openFor(tab, ws) {
		const menu = menuEl(); current = ws.name;
		document.querySelectorAll('#od-topbar .od-ws.hov').forEach(x => x.classList.remove('hov')); tab.classList.add('hov');
		const place = () => {
			const r = tab.getBoundingClientRect(), w = Math.min(300, window.innerWidth - 16);
			let x = isAr() ? r.right - w : r.left; x = Math.max(8, Math.min(x, window.innerWidth - w - 8));
			menu.style.cssText = 'left:' + x + 'px;top:' + (r.bottom - 2) + 'px;width:' + w + 'px';
			menu.classList.add('open');
		};
		if (v16() && !cache[ws.name]) cache[ws.name] = v16_items(ws.name);
		if (cache[ws.name]) { render(menu, ws, cache[ws.name]); place(); return; }
		menu.innerHTML = '<div class="od-tb-empty">' + (isAr() ? 'جارٍ التحميل...' : 'Loading...') + '</div>'; place();
		frappe.xcall('orbit_desk.api.get_workspace_items', { name: ws.name }).then(items => {
			cache[ws.name] = items || [];
			if (current === ws.name) { render(menu, ws, cache[ws.name]); place(); }
		}).catch(() => { if (current === ws.name) menu.innerHTML = '<div class="od-tb-empty">' + (isAr() ? 'تعذر التحميل' : 'Could not load') + '</div>'; });
	}
	function hookTab(tab, ws) {
		tab.addEventListener('mouseenter', () => { clearTimeout(closeTimer); clearTimeout(openTimer); openTimer = setTimeout(() => openFor(tab, ws), current ? 0 : OPEN_DELAY); });
		tab.addEventListener('mouseleave', scheduleClose);
		tab.addEventListener('focus', () => openFor(tab, ws));
		tab.addEventListener('click', (e) => { e.preventDefault(); open_workspace(ws.name); });
	}

	/* Keep the row on whole tabs. The old version measured the bar once, assumed "More" was 84px,
	   and never ran again, so anything that took width afterwards (the Today button arrives a beat
	   later, a longer company name, a zoom change) pushed the last tab past the edge and clipped it
	   mid-word: "Integrations" showed as "Le". Now every tab that does not fit is hidden and listed
	   under "More", measured from the real widths, and a ResizeObserver re-runs it whenever the row
	   itself changes width. */
	function fit() {
		if (!nav) return;
		const tabs = [...nav.querySelectorAll('.od-ws:not(.od-more)')]; tabs.forEach(t => t.style.display = '');
		more.style.display = 'none';
		const limit = nav.clientWidth;
		let used = tabs.reduce((s, t) => s + t.offsetWidth + 2, 0);
		if (used <= limit) { more._hidden = []; return; }
		more.style.display = '';
		used = more.offsetWidth + 2;
		let keep = 0;
		for (; keep < tabs.length; keep++) {
			const w = tabs[keep].offsetWidth + 2;
			if (used + w > limit) break;
			used += w;
		}
		const overflow = tabs.slice(keep);
		overflow.forEach(t => { t.style.display = 'none'; });
		more._hidden = overflow.map(t => pages.find(p => p.name === t.dataset.name)).filter(Boolean);
	}
	function openMore() {
		const menu = menuEl(); current = '__more';
		const r = more.getBoundingClientRect(), w = 240; let x = isAr() ? r.right - w : r.left; x = Math.max(8, Math.min(x, window.innerWidth - w - 8));
		menu.style.cssText = 'left:' + x + 'px;top:' + (r.bottom - 2) + 'px;width:' + w + 'px';
		menu.innerHTML = (more._hidden || []).map(p => '<a class="od-tb-head" data-ws="' + esc(p.name) + '">' + window.OrbitIcons.html(p.name) + '<b>' + esc(p.title) + '</b></a>').join('');
		menu.querySelectorAll('.od-tb-head').forEach(a => a.onclick = () => open_workspace(a.dataset.ws));
		menu.classList.add('open'); more.classList.add('hov');
	}

	function build() {
		if (built || !document.body) return; built = true;
		bar = document.createElement('div'); bar.id = 'od-topbar'; bar.setAttribute('role', 'navigation');
		bar.innerHTML = '<button type="button" class="od-tb-side" title="Sidebar" aria-label="Sidebar"><svg viewBox="0 0 24 24" width="18" height="18" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round"><path d="M4 6h16M4 12h16M4 18h16"/></svg></button>' +
			'<a class="od-tb-brand" href="/' + ((window.location.pathname.indexOf('/desk') === 0) ? 'desk' : 'app') + '"><span class="od-tb-logo">E</span><span class="od-tb-co"></span></a><nav class="od-tb-nav"></nav>' +
			'<div class="od-tb-right"><div class="od-tb-lang" role="group" aria-label="' + esc(words().lang) + '" title="' + esc(words().lang) + '">' +
			'<button type="button" class="od-tb-lgb" data-lang="en" aria-pressed="false">EN</button>' +
			'<button type="button" class="od-tb-lgb" data-lang="ar" aria-pressed="false">\u0639\u0631\u0628\u064a</button></div>' +
			'<button type="button" class="od-tb-mod" aria-haspopup="true" aria-expanded="false" aria-label="' + esc(words().label) + '" title="' + esc(words().label) + '"><svg viewBox="0 0 24 24" width="18" height="18" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path d="M6 9l6 6 6-6"/></svg></button></div>' +
			'<div id="od-mod-panel" role="dialog" aria-label="' + esc(words().label) + '" hidden></div>';
		document.body.appendChild(bar); nav = bar.querySelector('.od-tb-nav'); publishMetrics();
		modBtn = bar.querySelector('.od-tb-mod'); panel = bar.querySelector('#od-mod-panel');
		modBtn.onclick = (e) => { e.stopPropagation(); togglePanel(); };
		/* The language switch sits on the bar itself, so switching is one click and never a trip
		   into the panel. The panel keeps its own pills; both call the same setLang. */
		const langNow = () => (isAr() ? 'ar' : 'en');
		bar.querySelectorAll('.od-tb-lgb').forEach(b => {
			b.setAttribute('aria-pressed', String(b.dataset.lang === langNow()));
			b.onclick = () => { if (b.dataset.lang === langNow()) return; if (window.OrbitDesk && window.OrbitDesk.setLang) window.OrbitDesk.setLang(b.dataset.lang); };
		});
		bar.querySelector('.od-tb-co').textContent = (frappe.boot && (frappe.boot.sysdefaults && frappe.boot.sysdefaults.company)) || (frappe.defaults && frappe.defaults.get_default && frappe.defaults.get_default('company')) || 'ERPNext';
		bar.querySelector('.od-tb-side').onclick = () => { const on = document.documentElement.classList.toggle('od-show-sidebar'); try { localStorage.setItem('od_sidebar', on ? '1' : '0'); } catch (e) {} };
		more = document.createElement('a'); more.className = 'od-ws od-more'; more.tabIndex = 0; more.innerHTML = (isAr() ? 'المزيد' : 'More') + ' \u25be'; more.style.display = 'none';
		more.addEventListener('mouseenter', () => { clearTimeout(closeTimer); openMore(); }); more.addEventListener('mouseleave', scheduleClose);
		let rt, rt2; window.addEventListener('resize', () => { clearTimeout(rt); rt = setTimeout(fit, 150); });
		(v16() ? Promise.resolve(v16_pages()) : frappe.xcall('orbit_desk.api.get_workspaces')).then(list => {
			pages = list || [];
			pages.forEach(ws => {
				const a = document.createElement('a'); a.className = 'od-ws'; a.tabIndex = 0; a.dataset.name = ws.name; a.textContent = ws.title; a.href = '#'; hookTab(a, ws); nav.appendChild(a);
			});
			nav.appendChild(more); markActive(); setTimeout(fit, 50); setTimeout(fit, 600);
			/* The bar's own width changes after this point: the Today button is added by today.js a
			   beat later, and zoom or a longer company name moves everything too. */
			try { if (window.ResizeObserver) { const ro = new ResizeObserver(() => fit()); ro.observe(nav); ro.observe(bar); } } catch (e) {}
		}).catch(() => {});
	}
	/* ---------- module panel: the chevron in the bar drops down every module card plus the
	   language and theme switches. It hangs from the bar (never floats over the page head),
	   and closes on a pick, a click away, Escape, scroll or a route change. ---------- */
	function renderPanel() {
		if (!panel) return;
		const w = words(), od = window.OrbitDesk || {}, themes = od.themes || [];
		const curTheme = od.theme ? od.theme() : document.documentElement.getAttribute('data-orbit-theme');
		const curLang = od.lang ? od.lang() : ((frappe.boot && frappe.boot.lang) === 'ar' ? 'ar' : 'en');
		let h = '<div class="od-mp-head">' + esc(w.modules) + '</div>';
		if (!pages.length) h += '<div class="od-mp-empty">' + esc(w.none) + '</div>';
		else {
			h += '<div class="od-mp-grid">';
			pages.forEach(p => { h += '<a class="od-mp-card" data-ws="' + esc(p.name) + '" href="#" title="' + esc(p.title) + '">' + (window.OrbitIcons ? window.OrbitIcons.html(p.name) : '') + '<b>' + esc(p.title) + '</b></a>'; });
			h += '</div>';
		}
		h += '<div class="od-mp-sep"></div><div class="od-mp-row"><span>' + esc(w.lang) + '</span>' +
			'<button type="button" class="od-mp-pill od-mp-lang" data-lang="en" aria-pressed="' + (curLang !== 'ar') + '">English</button>' +
			'<button type="button" class="od-mp-pill od-mp-lang" data-lang="ar" aria-pressed="' + (curLang === 'ar') + '">العربية</button></div>';
		if (themes.length) {
			h += '<div class="od-mp-row"><span>' + esc(w.theme) + '</span>';
			themes.forEach(([v, n]) => { h += '<button type="button" class="od-mp-pill od-mp-theme" data-theme="' + esc(v) + '" aria-pressed="' + (v === curTheme) + '"><span class="od-swatch" data-t="' + esc(v) + '"></span>' + esc(od.t ? od.t(n) : n) + '</button>'; });
			h += '</div>';
		}
		panel.innerHTML = h;
		panel.querySelectorAll('.od-mp-card').forEach(a => { a.onclick = (ev) => { ev.preventDefault(); const name = a.dataset.ws; closePanel(); open_workspace(name); }; });
		panel.querySelectorAll('.od-mp-lang').forEach(b => { b.onclick = () => { const l = b.dataset.lang; closePanel(); if (window.OrbitDesk && window.OrbitDesk.setLang) window.OrbitDesk.setLang(l); }; });
		panel.querySelectorAll('.od-mp-theme').forEach(b => { b.onclick = () => { if (window.OrbitDesk && window.OrbitDesk.setTheme) window.OrbitDesk.setTheme(b.dataset.theme); closePanel(); }; });
	}
	function openPanel() { if (!panel || !modBtn) return; renderPanel(); panel.hidden = false; modBtn.classList.add('on'); modBtn.setAttribute('aria-expanded', 'true'); requestAnimationFrame(() => panel.classList.add('open')); }
	function closePanel() { if (!panel || panel.hidden) return; panel.classList.remove('open'); panel.hidden = true; if (modBtn) { modBtn.classList.remove('on'); modBtn.setAttribute('aria-expanded', 'false'); } }
	function togglePanel() { if (!panel) return; if (panel.hidden) openPanel(); else closePanel(); }

	function markActive() {
		if (!nav) return; const r = (frappe.get_route && frappe.get_route()[1]) || '';
		nav.querySelectorAll('.od-ws').forEach(a => a.classList.toggle('on', !!a.dataset.name && slug(a.dataset.name) === slug(r)));
	}
	/* Publish the bar's real height so no rule has to assume 46px: the bar's own content can grow
	   with zoom, font size or a longer company name, and a hard-coded offset would then leave the
	   page head sitting under the bar. */
	function publishMetrics() {
		const de = document.documentElement, bar = document.getElementById('od-topbar');
		if (!bar) return;
		const h = Math.round(bar.getBoundingClientRect().height) || 46;
		const nav = document.querySelector('header.navbar');
		const navH = nav ? (Math.round(nav.getBoundingClientRect().height) || 46) : 0;
		de.style.setProperty('--od-bar-h', h + 'px');
		de.style.setProperty('--od-chrome-h', (h + navH) + 'px');
	}
	function refresh() { if (document.documentElement.classList.contains('od-odoo')) { build(); } }
	/* ---------- landing ---------- */
	/* On v16 a bare /desk (and the brand link, which points there) opens Frappe's own Desktop page,
	   a screen of app icons. This desk is the workspace page, so an empty route goes to the user's
	   home workspace instead: the page with the shortcuts and cards. /desk/desktop still opens the
	   apps screen for anyone who wants it. */
	function homeWorkspace() {
		const aw = (frappe.boot && frappe.boot.allowed_workspaces) || [];
		const def = (frappe.boot && frappe.boot.user && frappe.boot.user.default_workspace) || null;
		const name = (def && (def.name || def)) || '';
		const mine = name && aw.find(w => w.name === name);
		if (mine) return mine;
		return aw.find(w => /^home$/i.test(w.title || '') || /^home$/i.test(w.name || '')) || null;
	}
	function landHome() {
		try {
			if (!v16()) return false;
			/* The empty route arrives as [""], not [], so ask whether any segment names something. */
			const route = (frappe.get_route && frappe.get_route()) || [];
			if (route.some(seg => seg)) return false;
			const ws = homeWorkspace();
			if (!ws) return false;
			/* The address has to be the one the desk itself writes, /desk/<shell>/<workspace>:
			   set_route would leave /desk/Workspaces/Home in the bar, which a reload cannot read. */
			const r = frappe.router;
			if (r && r.push_state && r.shell_slug && r.slug && ws.module) r.push_state('/desk/' + r.shell_slug(ws.module) + '/' + r.slug(ws.name));
			else frappe.set_route('Workspaces', ws.name);
			return true;
		} catch (e) { return false; }
	}
	function start() {
		try { if (localStorage.getItem('od_sidebar') === '1') document.documentElement.classList.add('od-show-sidebar'); } catch (e) {}
		if (!(frappe.session && frappe.session.user && frappe.session.user !== 'Guest')) return;
		markLayout();
		landHome();
		if (document.documentElement.classList.contains('od-odoo')) build();
		try { frappe.router.on('change', () => { if (landHome()) return; markActive(); closeMenu(); closePanel(); markLayout(); publishMetrics(); setTimeout(publishMetrics, 500); fit(); }); } catch (e) {}
		/* The panel is a dropdown, not a layer: any of these closes it, so it can never sit on
		   top of the page head or its Save / Submit / Actions buttons. */
		document.addEventListener('click', (e) => { if (panel && !panel.hidden && !panel.contains(e.target) && !(modBtn && modBtn.contains(e.target))) closePanel(); });
		document.addEventListener('keydown', (e) => { if (e.key === 'Escape' || e.key === 'Esc') closePanel(); });
		document.addEventListener('scroll', () => { if (panel && !panel.hidden) closePanel(); }, true);
		window.addEventListener('resize', () => closePanel());
		publishMetrics(); setTimeout(publishMetrics, 400); setTimeout(publishMetrics, 1500);
		setTimeout(markLayout, 1200); setTimeout(markLayout, 2500);
		window.addEventListener('resize', () => { clearTimeout(rt2); rt2 = setTimeout(publishMetrics, 150); });
	}
	/* v16 has no classic navbar. Saying so with a class means the layout rules that used to hang
	   off :has(header.navbar) apply on every browser, and the bar is in flow instead of fixed. */
	function markLayout() {
		try {
			/* Wait until the desk has rendered: a v15 navbar appears with it, so asking earlier
			   would call every page v16 for a moment. */
			if (!document.querySelector('.main-section') && !document.querySelector('.page-head')) return;
			document.documentElement.classList.toggle('od-no-navbar', !document.querySelector('header.navbar'));
		} catch (e) {}
	}
	markLayout();
	window.OrbitTopbar = { refresh, build, fit, metrics: publishMetrics, layout: markLayout, panel: { open: openPanel, close: closePanel, toggle: togglePanel } };
	$(document).on('startup', () => setTimeout(start, 300));
	$(function () { setTimeout(() => { if (!built) start(); }, 1800); });
})();
