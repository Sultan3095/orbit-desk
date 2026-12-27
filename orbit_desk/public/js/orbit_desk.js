/* Orbit Desk runtime. No MutationObserver, no polling loops, one delegated hover listener. */
(function () {
	const THEMES = [['orbit', 'Orbit'], ['galaxy', 'Galaxy'], ['galaxy-black', 'Galaxy Black'], ['light', 'Light'], ['dark', 'Dark']];
	const AR = { Orbit: 'أوربت', Galaxy: 'المجرة', 'Galaxy Black': 'المجرة السوداء', Light: 'فاتح', Dark: 'داكن', Theme: 'المظهر', Open: 'مفتوح', Closed: 'مغلق', Draft: 'مسودة',
		Total: 'الإجمالي', Today: 'اليوم', 'Last change': 'آخر تعديل', Loading: 'جارٍ التحميل', New: 'جديد', 'Latest documents': 'آخر المستندات', 'No documents yet': 'لا توجد مستندات بعد', 'Theme changed': 'تم تغيير المظهر', 'Shortcut: Alt+Shift+T': 'اختصار: Alt+Shift+T' };
	const isAr = () => (frappe.boot.orbit_desk && frappe.boot.orbit_desk.lang || frappe.boot.lang) === 'ar';
	const t = (s) => (isAr() && AR[s]) || s;

	/* ---------- theme ---------- */
	function apply(theme) {
		document.documentElement.setAttribute('data-orbit-theme', theme);
		try { localStorage.setItem('orbit_desk_theme', theme); } catch (e) {}
	}
	const boot = (frappe.boot && frappe.boot.orbit_desk) || {};
	apply(boot.theme || 'orbit');

	function setTheme(theme) {
		apply(theme);
		frappe.xcall('orbit_desk.api.set_theme', { theme }).catch(() => {});
		renderMenus();
	}
	/* Keyboard: Alt+Shift+T cycles themes, Alt+Shift+1..5 picks one. Uses e.code so it works on any keyboard layout, Arabic included. */
	document.addEventListener('keydown', (e) => {
		if (!e.altKey || !e.shiftKey || e.ctrlKey || e.metaKey) return;
		let next = null; const cur = document.documentElement.getAttribute('data-orbit-theme');
		if (e.code === 'KeyT') { const i = THEMES.findIndex(x => x[0] === cur); next = THEMES[(i + 1) % THEMES.length][0]; }
		else { const m = /^Digit([1-5])$/.exec(e.code); if (m) next = THEMES[+m[1] - 1][0]; }
		if (!next) return;
		e.preventDefault(); setTheme(next);
		const name = t(THEMES.find(x => x[0] === next)[1]);
		if (frappe.show_alert) frappe.show_alert({ message: t('Theme changed') + ': ' + name, indicator: 'green' }, 2);
	});
	function setLang(lang) {
		frappe.xcall('orbit_desk.api.set_language', { lang }).then(() => location.reload());
	}

	/* ---------- navbar controls ---------- */
	function control(id, label, items, onpick, current) {
		const el = document.createElement('div');
		el.className = 'od-ctl'; el.id = id;
		el.innerHTML = '<button type="button" aria-haspopup="true"><span class="od-dot"></span><span class="od-lbl"></span></button><div class="od-menu" role="menu"></div>';
		el.querySelector('.od-lbl').textContent = label;
		const menu = el.querySelector('.od-menu');
		items.forEach(([v, text, sw]) => {
			const b = document.createElement('button'); b.type = 'button'; b.setAttribute('role', 'menuitemradio');
			b.setAttribute('aria-checked', String(v === current));
			b.innerHTML = (sw ? '<span class="od-swatch" data-t="' + v + '"></span>' : '') + '<span></span>';
			b.lastChild.textContent = text;
			b.onclick = () => { el.classList.remove('open'); onpick(v); };
			menu.appendChild(b);
		});
		el.querySelector('button').onclick = (e) => { e.stopPropagation(); document.querySelectorAll('.od-ctl.open').forEach(x => x !== el && x.classList.remove('open')); el.classList.toggle('open'); };
		return el;
	}
	function renderMenus() {
		['od-theme', 'od-lang'].forEach(id => { const o = document.getElementById(id); if (o) o.remove(); });
		const cur = document.documentElement.getAttribute('data-orbit-theme');
		const themeCtl = control('od-theme', t('Theme'), THEMES.map(([v, n]) => [v, t(n), true]), setTheme, cur);
		themeCtl.querySelector('button').title = t('Shortcut: Alt+Shift+T');
		const lang = isAr() ? 'ar' : 'en';
		const langCtl = control('od-lang', lang === 'ar' ? 'العربية' : 'English', [['en', 'English'], ['ar', 'العربية']], setLang, lang);
		/* v16: the top bar is the only header, so the theme and language switches live in its chevron
		   panel (topbar.js renders them there). No pill is built here: a pill could sit over the page
		   head and cover Save / Submit / Actions. */
		const bar = document.getElementById('od-topbar');
		if (bar) {
			const floating = document.getElementById('od-floating'); if (floating) floating.remove();
			return true;
		}
		let anchor = document.querySelector('header.navbar .navbar-nav') || document.querySelector('header.navbar .container');
		if (!anchor && window.__odFallback) {
			// v16 desk (or any layout without the classic navbar): a small fixed bar, always reachable.
			let bar = document.getElementById('od-floating');
			if (!bar) { bar = document.createElement('div'); bar.id = 'od-floating'; document.body.appendChild(bar); }
			bar.appendChild(themeCtl); bar.appendChild(langCtl); return true;
		}
		const old = document.getElementById('od-floating'); if (anchor && old) old.remove();
		if (!anchor) return false;
		if (anchor.tagName === 'UL') { [themeCtl, langCtl].forEach(c => { const li = document.createElement('li'); li.className = 'nav-item'; li.appendChild(c); anchor.insertBefore(li, anchor.firstChild); }); }
		else { anchor.appendChild(themeCtl); anchor.appendChild(langCtl); }
		return true;
	}
	document.addEventListener('click', () => document.querySelectorAll('.od-ctl.open').forEach(x => x.classList.remove('open')));

	/* ---------- module icons ---------- */
	function slugOf(a) { const m = (a.getAttribute('href') || '').match(/\/(?:app|desk)\/([^/?#]+)/); return m ? decodeURIComponent(m[1]) : ''; }
	function decorateSidebar() {
		document.querySelectorAll('.desk-sidebar .standard-sidebar-item, .desk-sidebar .sidebar-item-container').forEach(item => {
			if (item.dataset.odIcon) return;
			const a = item.querySelector('a[href*="/app/"], a[href*="/desk/"]'); if (!a) return;
			const holder = item.querySelector('.sidebar-item-icon') || item.querySelector('.item-anchor');
			if (!holder) return;
			item.dataset.odIcon = '1';
			const tmp = document.createElement('span'); tmp.innerHTML = window.OrbitIcons.html(slugOf(a));
			if (holder.classList.contains('sidebar-item-icon')) { holder.innerHTML = ''; holder.appendChild(tmp.firstChild); }
			else holder.insertBefore(tmp.firstChild, holder.firstChild);
		});
	}

	/* ---------- count-up on dashboard numbers ---------- */
	function countUp() {
		if (matchMedia('(prefers-reduced-motion: reduce)').matches) return;
		document.querySelectorAll('.number-card .number:not([data-od-n])').forEach(el => {
			const raw = el.textContent.trim(); const m = raw.match(/^([^\d-]*)([\d,]+(?:\.\d+)?)(.*)$/);
			if (!m) return; el.dataset.odN = '1';
			const end = parseFloat(m[2].replace(/,/g, '')); if (!isFinite(end) || end === 0) return;
			const dec = (m[2].split('.')[1] || '').length; const t0 = performance.now();
			(function step(now) {
				const p = Math.min(1, Math.max(0, (now - t0) / 700)), v = end * (1 - Math.pow(1 - p, 3));
				el.textContent = m[1] + v.toLocaleString('en-US', { minimumFractionDigits: dec, maximumFractionDigits: dec }) + m[3];
				if (p < 1) requestAnimationFrame(step);
			})(t0);
		});
	}

	/* ---------- hover popups ---------- */
	let pop, timer, hideTimer, cache = {}, tipEl = null;
	function ensurePop() {
		if (!pop) {
			pop = document.createElement('div'); pop.id = 'od-pop'; document.body.appendChild(pop);
			// The card stays open while the pointer is on it, so documents and the New button can be clicked.
			pop.addEventListener('mouseenter', () => clearTimeout(hideTimer));
			pop.addEventListener('mouseleave', () => { if (!pop.classList.contains('tip')) softHide(); });
		}
		return pop;
	}
	function place(target) {
		const r = target.getBoundingClientRect(), p = ensurePop(), pw = p.offsetWidth, ph = p.offsetHeight;
		let x = isAr() ? r.left - pw - 10 : r.right + 10;
		if (x + pw > innerWidth - 8) x = Math.max(8, r.left - pw - 10); if (x < 8) x = Math.min(innerWidth - pw - 8, r.left);
		let y = Math.min(Math.max(8, r.top + r.height / 2 - ph / 2), innerHeight - ph - 8);
		if (r.width > 300) { x = r.left + 12; y = r.bottom + 8 > innerHeight - ph ? r.top - ph - 8 : r.bottom + 8; }
		p.style.left = x + 'px'; p.style.top = y + 'px';
	}
	function show(target, inner, tip) { const p = ensurePop(); p.className = tip ? 'tip' : ''; p.innerHTML = '<div class="od-card">' + inner + '</div>'; place(target); requestAnimationFrame(() => { p.classList.add('show'); p.querySelectorAll('.od-bar i').forEach(i => i.style.width = i.dataset.w); }); }
	function hide() { clearTimeout(timer); clearTimeout(hideTimer); if (pop) pop.classList.remove('show'); tipEl = null; }
	function wireCard(d) {
		const p = ensurePop();
		p.querySelectorAll('.od-doc').forEach(a => { a.onclick = (ev) => { ev.preventDefault(); const r = d.recent[+a.dataset.i]; hide(); frappe.set_route('Form', d.doctype, r.name); }; });
		const nb = p.querySelector('.od-new'); if (nb) nb.onclick = () => { hide(); frappe.new_doc(d.doctype); };
	}
	function softHide() { clearTimeout(hideTimer); hideTimer = setTimeout(hide, 260); }
	const esc = (s) => frappe.utils.escape_html(String(s == null ? '' : s));
	function card(d) {
		const tot = d.total || 0, o = d.open, c = d.closed;
		let h = '<h6>' + esc(d.label) + '</h6><div class="od-total">' + tot.toLocaleString() + '</div><div class="od-sub">' + t('Total') + '</div>';
		if (o != null && c != null && tot) h += '<div class="od-bar"><i class="o" data-w="' + (o / tot * 100) + '%"></i><i class="c" data-w="' + (c / tot * 100) + '%"></i></div>';
		if (o != null) h += '<div class="od-row"><span class="od-k">' + t('Open') + '</span><b>' + o.toLocaleString() + '</b></div>';
		if (c != null) h += '<div class="od-row"><span class="od-k c">' + t('Closed') + '</span><b>' + c.toLocaleString() + '</b></div>';
		if (d.draft != null && d.draft !== o) h += '<div class="od-row"><span class="od-k d">' + t('Draft') + '</span><b>' + d.draft.toLocaleString() + '</b></div>';
		h += '<div class="od-row"><span class="od-k">' + t('Today') + '</span><b>+' + (d.today || 0) + '</b></div>';
		if (d.last_modified) h += '<div class="od-row"><span class="od-k c">' + t('Last change') + '</span><b>' + esc(frappe.datetime.prettyDate(d.last_modified, true)) + '</b></div>';
		h += '<div class="od-recent"><div class="od-rt">' + t('Latest documents') + '</div>';
		if (d.recent && d.recent.length) d.recent.forEach((r, i) => { h += '<a class="od-doc" data-i="' + i + '" href="#"><span class="od-dn">' + esc(r.title) + '</span><span class="od-dt">' + esc(frappe.datetime.prettyDate(r.modified, true)) + '</span></a>'; });
		else h += '<div class="od-none">' + t('No documents yet') + '</div>';
		h += '</div>';
		if (d.can_create) h += '<button type="button" class="od-new">+ ' + t('New') + '</button>';
		return h;
	}
	function doctypeLink(el) {
		const a = el.closest('a[href*="/app/"], a[href*="/desk/"]'); if (!a) return null;
		const href = a.getAttribute('href').split('?')[0].split('#')[0];
		let m = href.match(/\/(?:app|desk)\/([^/?#]+)(?:\/([^/?#]*))?/); if (!m) return null;
		// Frappe 16 puts the app (shell) in front: /desk/selling/customer. Drop it when it names a sidebar shell.
		if (m[2] && frappe.boot && frappe.boot.module_sidebars && frappe.router && frappe.router.shell_slug && Object.keys(frappe.boot.module_sidebars).some(k => frappe.router.shell_slug(k) === m[1])) {
			const m2 = href.match(/\/(?:app|desk)\/[^/]+\/([^/?#]+)(?:\/([^/?#]*))?/); if (m2) m = m2;
		}
		// Only list links (/app/sales-invoice) or workspace tiles; skip records and special routes.
		if (m[2] && m[2] !== 'view' && m[2] !== 'list') return null;
		if (/^(home|workspace|dashboard|dashboard-view|query-report|report|page)$/.test(m[1])) return null;
		return { a, slug: m[1] };
	}
	document.addEventListener('mouseover', (e) => {
		const el = e.target; if (!(el instanceof Element) || el.closest('#od-pop')) return;
		const tipSrc = el.closest('[title],[data-od-tip]');
		const dt = doctypeLink(el);
		const target = (dt && dt.a) || tipSrc;
		if (!target || target === tipEl) return;
		clearTimeout(timer); tipEl = target;
		if (dt) {
			timer = setTimeout(() => {
				const hit = cache[dt.slug];
				if (hit && Date.now() - hit.t < 60000) { if (hit.d.ok) { show(target, card(hit.d)); wireCard(hit.d); } return; }
				show(target, '<div class="od-load">' + t('Loading') + '...</div>', true);
				frappe.xcall('orbit_desk.api.doctype_hover', { slug: dt.slug }).then(d => {
					cache[dt.slug] = { d, t: Date.now() };
					if (tipEl !== target) return; if (d.ok) { show(target, card(d)); wireCard(d); } else hide();
				}).catch(hide);
			}, 280);
		} else if (tipSrc) {
			const text = tipSrc.getAttribute('data-od-tip') || tipSrc.getAttribute('title');
			if (!text) return; tipSrc.setAttribute('data-od-tip', text); tipSrc.removeAttribute('title'); // hide the native tooltip
			timer = setTimeout(() => show(tipSrc, esc(text), true), 350);
		}
	});
	document.addEventListener('mouseout', (e) => { if (tipEl && !tipEl.contains(e.relatedTarget) && !(pop && pop.contains(e.relatedTarget))) softHide(); });
	document.addEventListener('scroll', hide, true); document.addEventListener('mousedown', (e) => { if (pop && pop.contains(e.target)) return; hide(); });

	/* ---------- Employee Overview ---------- */
	function yearsSince(d) { if (!d) return ''; const ms = Date.now() - new Date(d).getTime(); const y = Math.floor(ms / 31557600000), m = Math.floor((ms % 31557600000) / 2629800000); return (y ? y + (isAr() ? ' سنة ' : 'y ') : '') + m + (isAr() ? ' شهر' : 'm'); }
	function overview(frm) {
		const old = frm.layout.wrapper.parent().find('.od-emp'); old.remove();
		if (frm.is_new()) return;
		const d = frm.doc, L = isAr()
			? { sub: 'نظرة عامة على الموظف', dept: 'القسم', co: 'الشركة', br: 'الفرع', join: 'تاريخ التعيين', ten: 'مدة الخدمة', mgr: 'المدير المباشر', ph: 'الموبايل', em: 'البريد', type: 'نوع التوظيف', num: 'الرقم الوظيفي', grade: 'الدرجة' }
			: { sub: 'Employee Overview', dept: 'Department', co: 'Company', br: 'Branch', join: 'Joined', ten: 'Tenure', mgr: 'Reports to', ph: 'Mobile', em: 'Email', type: 'Employment type', num: 'Employee no.', grade: 'Grade' };
		const facts = [[L.dept, d.department], [L.co, d.company], [L.br, d.branch], [L.join, d.date_of_joining && frappe.datetime.str_to_user(d.date_of_joining)], [L.ten, yearsSince(d.date_of_joining)],
			[L.mgr, d.reports_to], [L.ph, d.cell_number], [L.em, d.company_email || d.personal_email], [L.type, d.employment_type], [L.num, d.employee_number], [L.grade, d.grade]].filter(f => f[1]);
		const initials = (d.employee_name || '?').split(/\s+/).slice(0, 2).map(w => w[0]).join('');
		const photo = d.image ? '<img src="' + esc(d.image) + '" alt="">' : '<span>' + esc(initials) + '</span>';
		const html = '<div class="od-emp"><div class="od-emp-photo">' + photo + '</div><div class="od-emp-main"><div class="od-emp-sub">' + L.sub + '</div>' +
			'<h3>' + esc(d.employee_name) + '</h3><div class="od-emp-role">' + esc([d.designation, d.department].filter(Boolean).join(' · ')) + '</div>' +
			'<span class="od-emp-status ' + esc((d.status || '').toLowerCase()) + '">' + esc(__(d.status || '')) + '</span></div>' +
			'<div class="od-emp-facts">' + facts.map(f => '<div><small>' + esc(f[0]) + '</small><b>' + esc(f[1]) + '</b></div>').join('') + '</div></div>';
		frm.layout.wrapper.before(html);
		if (d.reports_to) frappe.db.get_value('Employee', d.reports_to, 'employee_name').then(r => { const n = r.message && r.message.employee_name; if (!n) return; const box = frm.layout.wrapper.parent().find('.od-emp-facts div').filter(function () { return this.querySelector('small').textContent === L.mgr; }); box.find('b').text(n); });
	}
	frappe.ui.form.on('Employee', { refresh: overview, image: overview });

	/* Public surface for the bar's module panel: it renders the same switches there, so one place
	   owns theme and language changes. */
	window.OrbitDesk = { themes: THEMES, theme: () => document.documentElement.getAttribute('data-orbit-theme') || 'orbit', setTheme, setLang, lang: () => (isAr() ? 'ar' : 'en'), t };

	/* ---------- start ---------- */
	function afterRoute() { decorateSidebar(); setTimeout(decorateSidebar, 400); setTimeout(countUp, 500); setTimeout(countUp, 1500); }
	let started = false;
	function start() {
		if (started) return; started = true;
		let tries = 0; (function put() { if (!renderMenus()) { if (tries++ === 24) window.__odFallback = true; if (tries < 60) setTimeout(put, 250); } })();
		afterRoute();
		try { frappe.router.on('change', () => { afterRoute(); if (!document.getElementById('od-theme')) renderMenus(); }); } catch (e) {}
	}
	$(document).on('startup', start);
	$(function () { setTimeout(() => { if (frappe.session && frappe.session.user && frappe.session.user !== 'Guest') start(); }, 1500); });
})();
