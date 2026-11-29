/* Item 38: one inbox for everything waiting on me: workflow approvals and plain assignments. */
frappe.pages['orbit-approvals'].on_page_load = function (wrapper) {
	const isAr = () => (frappe.boot.orbit_desk && frappe.boot.orbit_desk.lang || frappe.boot.lang) === 'ar';
	const esc = (s) => String(s == null ? '' : s).replace(/[&<>"]/g, c => ({ '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;' }[c]));
	const T = { title: ['Approvals', 'الموافقات'], empty: ['Nothing is waiting for you 🎉', 'مفيش حاجة مستنياك 🎉'], open: ['Open', 'فتح'], done: ['Mark done', 'تمت'], refresh: ['Refresh', 'تحديث'] };
	const t = (k) => (T[k] || [])[isAr() ? 1 : 0] || k;
	const page = frappe.ui.make_app_page({ parent: wrapper, title: t('title'), single_column: true });
	page.set_primary_action(t('refresh'), () => load());
	const $list = $('<div class="od-ap"></div>').appendTo(page.main);
	function load() {
		frappe.xcall('orbit_desk.additions.approvals_list').then((r) => render((r && r.items) || []));
	}
	function render(items) {
		$list.empty();
		if (!items.length) { $list.append($('<div class="od-ap-empty"></div>').text(t('empty'))); return; }
		items.forEach((it) => {
			const $row = $('<div class="od-ap-row"></div>');
			const $info = $('<div class="od-ap-info"></div>').appendTo($row);
			$info.append('<div class="od-ap-title">' + esc(__(it.doctype)) + ' · <a href="#" class="od-ap-open">' + esc(it.name) + '</a></div>');
			if (it.description) $info.append('<div class="od-ap-desc text-muted"></div>').find('.od-ap-desc').text(it.description);
			if (it.state) $info.append('<div class="od-ap-state">' + esc(__('Status')) + ': ' + esc(__(it.state)) + '</div>');
			const $acts = $('<div class="od-ap-acts"></div>').appendTo($row);
			(it.actions || []).forEach((a) => {
				const cls = /approve|accept|finish|confirm|موافق/i.test(a) ? 'btn-primary' : (/reject|cancel|مرفوض/i.test(a) ? 'btn-danger' : 'btn-default');
				$('<button class="btn btn-sm ' + cls + '"></button>').text(__(a)).appendTo($acts).on('click', () => decide(it.todo, a));
			});
			if (!(it.actions || []).length) $('<button class="btn btn-sm btn-default"></button>').text(t('done')).appendTo($acts).on('click', () => decide(it.todo, null));
			$row.find('.od-ap-open').on('click', (e) => { e.preventDefault(); frappe.set_route('Form', it.doctype, it.name); });
			$list.append($row);
		});
	}
	function decide(todo, action) {
		frappe.xcall('orbit_desk.additions.approvals_decide', { todo, action }).then(() => load()).catch(() => load());
	}
	load();
};
