/* Odoo-style top bar: every workspace in one row, hover opens a menu of its items.
   Items are fetched once per workspace on first hover and cached. No polling, no MutationObserver. */
(function () {
	if (window.OrbitTopbar) return;
	const isAr = () => (frappe.boot.orbit_desk && frappe.boot.orbit_desk.lang || frappe.boot.lang) === 'ar';
	const esc = (s) => String(s == null ? '' : s).replace(/[&<>"]/g, c => ({ '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;' }[c]));
	const OPEN_DELAY = 110, CLOSE_DELAY = 320;
	let bar, nav, more, pages = [], cache = {}, openTimer, closeTimer, current = null, built = false;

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
		closeMenu();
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

	function fit() {
		if (!nav) return;
		const tabs = [...nav.querySelectorAll('.od-ws:not(.od-more)')]; tabs.forEach(t => t.style.display = '');
		more.style.display = 'none'; const overflow = [];
		const limit = nav.clientWidth;
		let used = 0; const mw = 84;
		tabs.forEach((t, i) => { used += t.offsetWidth + 2; });
		if (used > limit) {
			used = mw; tabs.forEach(t => { used += t.offsetWidth + 2; if (used > limit) { t.style.display = 'none'; overflow.push(t); } });
			more.style.display = '';
			more._hidden = overflow.map(t => pages.find(p => p.name === t.dataset.name)).filter(Boolean);
		} else more._hidden = [];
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
			'<a class="od-tb-brand" href="/' + ((window.location.pathname.indexOf('/desk') === 0) ? 'desk' : 'app') + '"><span class="od-tb-logo">E</span><span class="od-tb-co"></span></a><nav class="od-tb-nav"></nav>';
		document.body.appendChild(bar); nav = bar.querySelector('.od-tb-nav'); publishMetrics();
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
		}).catch(() => {});
	}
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
	function start() {
		try { if (localStorage.getItem('od_sidebar') === '1') document.documentElement.classList.add('od-show-sidebar'); } catch (e) {}
		if (!(frappe.session && frappe.session.user && frappe.session.user !== 'Guest')) return;
		markLayout();
		if (document.documentElement.classList.contains('od-odoo')) build();
		try { frappe.router.on('change', () => { markActive(); closeMenu(); markLayout(); publishMetrics(); setTimeout(publishMetrics, 500); }); } catch (e) {}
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
	window.OrbitTopbar = { refresh, build, fit, metrics: publishMetrics, layout: markLayout };
	$(document).on('startup', () => setTimeout(start, 300));
	$(function () { setTimeout(() => { if (!built) start(); }, 1800); });
})();
