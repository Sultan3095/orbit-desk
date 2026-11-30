/* Item 34: a follow-up (chatter) box under every document form: read the thread, post a note. */
(function () {
	if (window.OrbitChatter) return;
	const isAr = () => (frappe.boot.orbit_desk && frappe.boot.orbit_desk.lang || frappe.boot.lang) === 'ar';
	const esc = (s) => String(s == null ? '' : s).replace(/[&<>"]/g, c => ({ '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;' }[c]));
	const T = { title: ['Follow-up', 'متابعة'], ph: ['Write a note…', 'اكتب ملاحظة…'], send: ['Post', 'أرسل'], empty: ['No notes yet', 'مفيش ملاحظات لسه'], open: ['Open thread', 'افتح المتابعة'] };
	const t = (k) => (T[k] || [])[isAr() ? 1 : 0] || k;

	function frmEl(frm) {
		return (frm.wrapper && frm.wrapper.get) ? frm.wrapper.get(0) : frm.wrapper;
	}
	function box(frm) {
		let el = frmEl(frm).querySelector('.od-chatter');
		if (el) return el;
		el = document.createElement('div'); el.className = 'od-chatter';
		el.innerHTML = '<div class="od-ch-head"><span class="od-ch-title"></span> <span class="od-ch-count"></span> <button type="button" class="od-ch-toggle">▾</button></div>' +
			'<div class="od-ch-body"><div class="od-ch-list"></div><div class="od-ch-compose"><textarea rows="2"></textarea><button type="button" class="btn btn-primary btn-sm od-ch-send"></button></div></div>';
		el.querySelector('.od-ch-title').textContent = '💬 ' + t('title');
		el.querySelector('.od-ch-send').textContent = t('send');
		el.querySelector('textarea').placeholder = t('ph');
		el.querySelector('.od-ch-toggle').onclick = () => el.classList.toggle('closed');
		el.querySelector('.od-ch-send').onclick = () => {
			const ta = el.querySelector('textarea'), text = ta.value.trim();
			if (!text) return;
			frappe.xcall('orbit_desk.additions.chatter_post', { doctype: frm.doctype, name: frm.docname, text }).then(() => { ta.value = ''; fill(frm, el); });
		};
		const host = frmEl(frm);
		const anchor = host.querySelector('.form-footer, .form-dashboard, .layout-main');
		(anchor && anchor.parentNode ? anchor.parentNode : host).insertBefore(el, anchor ? anchor.nextSibling : null);
		return el;
	}
	function fill(frm, el) {
		frappe.xcall('orbit_desk.additions.chatter_list', { doctype: frm.doctype, name: frm.docname }).then((r) => {
			const cs = (r && r.comments) || [];
			el.querySelector('.od-ch-count').textContent = cs.length ? '(' + cs.length + ')' : '';
			el.querySelector('.od-ch-list').innerHTML = cs.length
				? cs.map(c => '<div class="od-ch-row"><div class="od-ch-meta"><b>' + esc(c.by || '?') + '</b> · ' + esc(frappe.datetime.prettyDate ? frappe.datetime.prettyDate(c.at) : c.at) + '</div><div class="od-ch-text">' + c.text + '</div></div>').join('')
				: '<div class="od-ch-empty">' + esc(t('empty')) + '</div>';
		}).catch(() => {});
	}
	try {
		frappe.ui.form.on('*', {
			refresh(frm) {
				if (!frm || !frm.docname || frm.is_new()) return;
				const el = box(frm);
				el.querySelector('.od-ch-title').textContent = '💬 ' + t('title');
				el.querySelector('.od-ch-send').textContent = t('send');
				el.querySelector('textarea').placeholder = t('ph');
				fill(frm, el);
			}
		});
	} catch (e) {}
	setInterval(() => {
		try {
			const frm = window.cur_frm;
			if (!frm || !frm.docname || !frm.wrapper || (frm.is_new && frm.is_new())) return;
			const w = frmEl(frm);
			if (!w || !document.contains(w) || w.querySelector('.od-chatter')) return;
			const el = box(frm);
			el.querySelector('.od-ch-title').textContent = '💬 ' + t('title');
			el.querySelector('.od-ch-send').textContent = t('send');
			el.querySelector('textarea').placeholder = t('ph');
			fill(frm, el);
		} catch (e) { window.odChErr = String((e && e.stack) || e).slice(0, 300); }
	}, 1500);
	window.OrbitChatter = true;
})();
