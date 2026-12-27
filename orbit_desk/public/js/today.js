/* Item 33: "Today" board: greeting with the user's name, a live clock, my open tasks,
   today's events, and pinned counters. It opens only from the Today button: it used to open
   itself one second after the desk loaded, and that full-screen panel (inset 0, z-index 1900,
   pointer-events auto) sat over the page and swallowed every click on Save, Submit and New. */
(function () {
	if (window.OrbitToday) return;
	const isAr = () => (frappe.boot.orbit_desk && frappe.boot.orbit_desk.lang || frappe.boot.lang) === 'ar';
	const esc = (s) => String(s == null ? '' : s).replace(/[&<>"]/g, c => ({ '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;' }[c]));
	const T = {
		morning: ['Good morning', 'صباح الخير'], evening: ['Good evening', 'مساء الخير'],
		tasks: ['My open tasks', 'مهامي المفتوحة'], events: ["Today's events", 'مواعيد النهاردة'],
		notasks: ['Nothing open. Enjoy your day!', 'مفيش حاجة مفتوحة. يومك حلو!'],
		noevents: ['No events today', 'مفيش مواعيد النهاردة'], cards: ['Your numbers', 'أرقامك'],
		add: ['+ Add a counter', '+ ضيف رقم'], close: ['Close', 'قفل'], todaybtn: ['Today', 'النهاردة'],
		opencard: ['Open', 'فتح'], newtoday: ['new today', 'جديد النهاردة'], total: ['total', 'الكل'],
		loadfail: ['Could not load your board. Try again.', 'مقدرتش أحمل لوحتك. جرب تاني.']
	};
	const t = (k) => (T[k] || [])[isAr() ? 1 : 0] || k;
	let overlay, clockTimer, data = null;

	function build() {
		overlay = document.createElement('div'); overlay.id = 'od-today'; overlay.style.display = 'none';
		overlay.innerHTML = '<div class="od-td-panel"><div class="od-td-head"><div><div class="od-td-hello"></div><div class="od-td-date"></div></div>' +
			'<div class="od-td-clockwrap"><div class="od-td-clock"></div></div>' +
			'<button type="button" class="od-td-close" aria-label="close">×</button></div>' +
			'<div class="od-td-body"><div class="od-td-col od-td-tasks"></div><div class="od-td-col od-td-events"></div></div>' +
			'<div class="od-td-cardswrap"><div class="od-td-cardshead"></div><div class="od-td-cards"></div></div></div>';
		document.body.appendChild(overlay);
		overlay.querySelector('.od-td-close').onclick = hide;
		overlay.addEventListener('click', (e) => { if (e.target === overlay) hide(); });
		document.addEventListener('keydown', (e) => { if (e.key === 'Escape' && overlay.classList.contains('open')) hide(); });
	}
	function greet(h) { return h < 12 ? t('morning') : t('evening'); }
	function tick() {
		if (!overlay || !overlay.classList.contains('open')) return;
		const d = new Date();
		overlay.querySelector('.od-td-clock').textContent = d.toLocaleTimeString(isAr() ? 'ar-EG' : 'en-GB', { hour: '2-digit', minute: '2-digit', second: '2-digit' });
	}
	function render() {
		if (!data) return;
		overlay.querySelector('.od-td-hello').textContent = greet(data.hour) + '، ' + (data.name || '') + ' 👋';
		overlay.querySelector('.od-td-date').textContent = new Date().toLocaleDateString(isAr() ? 'ar-EG' : 'en-GB', { weekday: 'long', day: 'numeric', month: 'long', year: 'numeric' });
		const tc = overlay.querySelector('.od-td-tasks');
		let h = '<div class="od-td-title">' + esc(t('tasks')) + ' (' + data.todos_open + ')</div>';
		if (!data.todos.length) h += '<div class="od-td-empty">' + esc(t('notasks')) + '</div>';
		data.todos.forEach(td => { h += '<div class="od-td-row" data-dt="' + esc((td.ref || '').split(' / ')[0]) + '" data-dn="' + esc((td.ref || '').split(' / ')[1] || '') + '"><span>' + esc(td.description || td.ref) + '</span>' + (td.date ? '<span class="od-td-when">' + esc(td.date) + '</span>' : '') + '</div>'; });
		tc.innerHTML = h;
		const ec = overlay.querySelector('.od-td-events');
		h = '<div class="od-td-title">' + esc(t('events')) + '</div>';
		if (!data.events.length) h += '<div class="od-td-empty">' + esc(t('noevents')) + '</div>';
		data.events.forEach(ev => { h += '<div class="od-td-row" data-evt="' + esc(ev.name) + '"><span>' + esc(ev.subject) + '</span><span class="od-td-when">' + esc(String(ev.starts_on).slice(11, 16)) + '</span></div>'; });
		ec.innerHTML = h;
		overlay.querySelectorAll('.od-td-row[data-dn]').forEach(el => { if (el.dataset.dn) el.onclick = () => { hide(); frappe.set_route('Form', el.dataset.dt, el.dataset.dn); }; });
		overlay.querySelectorAll('.od-td-row[data-evt]').forEach(el => { el.onclick = () => { hide(); frappe.set_route('Form', 'Event', el.dataset.evt); }; });
		overlay.querySelector('.od-td-cardshead').innerHTML = esc(t('cards')) + ' <button type="button" class="od-td-add">' + esc(t('add')) + '</button>';
		const cw = overlay.querySelector('.od-td-cards');
		cw.innerHTML = (data.cards || []).map(c =>
			'<div class="od-td-card" data-dt="' + esc(c.doctype) + '"><button type="button" class="od-td-unpin" data-dt="' + esc(c.doctype) + '">×</button>' +
			'<div class="od-td-cardlabel">' + esc(c.label) + '</div><div class="od-td-cardnum">' + (c.today || 0) + '</div>' +
			'<div class="od-td-cardsub">' + esc(t('newtoday')) + (c.open != null ? ' · ' + c.open + ' ' + esc(t('opencard')) : '') + ' · ' + c.total + ' ' + esc(t('total')) + '</div></div>').join('');
		cw.querySelectorAll('.od-td-card').forEach(el => { el.onclick = (e) => { if (e.target.classList.contains('od-td-unpin')) return; hide(); frappe.set_route('List', el.dataset.dt, 'List'); }; });
		cw.querySelectorAll('.od-td-unpin').forEach(el => { el.onclick = () => { const pins = (data.cards || []).map(c => c.doctype).filter(d => d !== el.dataset.dt); savePins(pins); }; });
		overlay.querySelector('.od-td-add').onclick = pickPin;
	}
	function savePins(pins) {
		frappe.xcall('orbit_desk.additions.set_today_pins', { pins: JSON.stringify(pins) }).then(() => load(true));
	}
	function pickPin() {
		frappe.prompt({ fieldname: 'dt', fieldtype: 'Link', options: 'DocType', label: __('Document type'), reqd: 1 },
			(v) => { const pins = (data.cards || []).map(c => c.doctype); if (!pins.includes(v.dt)) pins.push(v.dt); savePins(pins); });
	}
	function load(rerender) {
		return frappe.xcall('orbit_desk.additions.today_board').then((r) => { data = r; if (rerender) render(); });
	}
	function show() {
		if (!overlay) build();
		overlay.style.display = 'flex'; overlay.classList.add('open');
		clearInterval(clockTimer); tick(); clockTimer = setInterval(tick, 1000);
		if (data) render();
		/* A failed load must never leave an empty panel over the desk - that is what blocked
		   every click when the board could not fetch its data. */
		load(true).catch(() => {
			if (!data) hide();
			if (frappe.show_alert) frappe.show_alert({ message: t('loadfail'), indicator: 'orange' });
		});
	}
	function hide() { if (overlay) { overlay.style.display = 'none'; overlay.classList.remove('open'); } clearInterval(clockTimer); }
	function button() {
		if (document.getElementById('od-today-btn')) return;
		const bar = document.querySelector('.navbar .navbar-nav, header.navbar .navbar-right, .navbar-nav.ml-auto, header .container .navbar-nav');
		const tb = document.getElementById('od-topbar');
		if (!bar && !tb) return;
		const btn = document.createElement('button'); btn.type = 'button'; btn.id = 'od-today-btn';
		btn.textContent = '☀ ' + t('todaybtn'); btn.onclick = show;
		if (bar) { btn.className = 'btn btn-sm od-today-open'; const li = document.createElement('li'); li.appendChild(btn); bar.prepend(li); return; }
		/* v16 has no header.navbar: the theme's own top bar is the only header, so the button
		   goes in it. Without this the board would have no way to open once it stops opening itself. */
		btn.className = 'od-tb-today';
		let slot = tb.querySelector('.od-tb-right');
		if (!slot) { slot = document.createElement('div'); slot.className = 'od-tb-right'; tb.appendChild(slot); }
		slot.prepend(btn);
	}
	let started = false;
	function start() {
		if (!frappe.session || !frappe.session.user || frappe.session.user === 'Guest') return;
		button(); setTimeout(button, 1200); setTimeout(button, 2600);
		if (started) return; started = true;
		try { frappe.router.on('change', () => setTimeout(button, 400)); } catch (e) {}
	}
	$(document).on('startup', () => setTimeout(start, 600));
	$(function () { setTimeout(start, 2500); });
	window.OrbitToday = { show, hide };
})();
