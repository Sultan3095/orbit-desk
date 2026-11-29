/* Item 31: quick search palette. Ctrl+K (or Cmd+K) opens it anywhere on the desk.
   Results: screens (workspaces), document types, then documents. Keyboard: up/down/enter/esc. */
(function () {
	if (window.OrbitPalette) return;
	const isAr = () => (frappe.boot.orbit_desk && frappe.boot.orbit_desk.lang || frappe.boot.lang) === 'ar';
	const esc = (s) => String(s == null ? '' : s).replace(/[&<>"]/g, c => ({ '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;' }[c]));
	const T = {
		ph: ['Search anything…', 'ابحث في أي حاجة…'], screens: ['Screens', 'شاشات'], types: ['Document types', 'أنواع المستندات'],
		docs: ['Documents', 'مستندات'], none: ['Nothing found', 'لا توجد نتائج'], hint: ['Enter to open · Esc to close', 'Enter للفتح · Esc للقفل']
	};
	const t = (k) => (T[k] || [])[isAr() ? 1 : 0] || k;
	let box, input, list, items = [], sel = 0, timer = null, seq = 0;

	function v16() { return !!(frappe.boot && frappe.boot.module_sidebars); }
	function slug(s) { return (frappe.router && frappe.router.slug) ? frappe.router.slug(s) : String(s).toLowerCase().replace(/\s+/g, '-'); }
	function open_route(it) {
		close();
		if (it.kind === 'ws') { if (v16()) frappe.router.push_state('/desk/' + slug(it.id)); else frappe.set_route(slug(it.id)); }
		else if (it.kind === 'dt') frappe.set_route('List', it.id, 'List');
		else frappe.set_route('Form', it.dt, it.id);
	}
	function build() {
		box = document.createElement('div'); box.id = 'od-palette'; box.style.display = 'none';
		box.innerHTML = '<div class="od-pal-panel"><input type="text" autocomplete="off"><div class="od-pal-list"></div><div class="od-pal-hint"></div></div>';
		document.body.appendChild(box);
		input = box.querySelector('input'); list = box.querySelector('.od-pal-list');
		box.querySelector('.od-pal-hint').textContent = t('hint');
		input.placeholder = t('ph');
		input.addEventListener('input', () => { clearTimeout(timer); timer = setTimeout(run, 220); });
		input.addEventListener('keydown', (e) => {
			if (e.key === 'ArrowDown') { e.preventDefault(); move(1); }
			else if (e.key === 'ArrowUp') { e.preventDefault(); move(-1); }
			else if (e.key === 'Enter') { e.preventDefault(); if (items[sel]) open_route(items[sel]); }
			else if (e.key === 'Escape') close();
		});
		box.addEventListener('click', (e) => { if (e.target === box) close(); });
	}
	function open() {
		if (!box) build();
		input.placeholder = t('ph'); box.querySelector('.od-pal-hint').textContent = t('hint');
		box.style.display = 'flex'; input.value = ''; items = []; sel = 0; render(); input.focus();
	}
	function close() { if (box) box.style.display = 'none'; }
	function move(d) { sel = (sel + d + items.length) % Math.max(items.length, 1); render(); }
	function run() {
		const q = input.value.trim(); const my = ++seq;
		if (!q) { items = []; render(); return; }
		frappe.xcall('orbit_desk.additions.search_anything', { q }).then((r) => {
			if (my !== seq) return;
			items = [];
			(r.workspaces || []).forEach(w => items.push({ kind: 'ws', id: w.name, label: w.title || w.name, group: t('screens') }));
			(r.doctypes || []).forEach(d => items.push({ kind: 'dt', id: d, label: __(d), group: t('types') }));
			(r.documents || []).forEach(d => items.push({ kind: 'doc', id: d.name, dt: d.doctype, label: d.title, sub: __(d.doctype), group: t('docs') }));
			sel = 0; render();
		}).catch(() => {});
	}
	function render() {
		if (!items.length) { list.innerHTML = '<div class="od-pal-empty">' + esc(t('none')) + '</div>'; return; }
		let html = '', lastGroup = null;
		items.forEach((it, i) => {
			if (it.group !== lastGroup) { html += '<div class="od-pal-group">' + esc(it.group) + '</div>'; lastGroup = it.group; }
			html += '<div class="od-pal-item' + (i === sel ? ' sel' : '') + '" data-i="' + i + '"><span class="od-pal-label">' + esc(it.label) + '</span>' + (it.sub ? '<span class="od-pal-sub">' + esc(it.sub) + '</span>' : '') + '</div>';
		});
		list.innerHTML = html;
		list.querySelectorAll('.od-pal-item').forEach(el => { el.onclick = () => open_route(items[+el.dataset.i]); });
		const cur = list.querySelector('.od-pal-item.sel'); if (cur) cur.scrollIntoView({ block: 'nearest' });
	}
	document.addEventListener('keydown', (e) => {
		if (!(e.ctrlKey || e.metaKey) || e.altKey || e.shiftKey) return;
		if (e.code !== 'KeyK') return;
		if (!frappe.boot || !frappe.session || frappe.session.user === 'Guest') return;
		e.preventDefault();
		if (box && box.style.display !== 'none') close(); else open();
	});
	window.OrbitPalette = { open, close };
})();
