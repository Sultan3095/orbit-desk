/* Item 36: generic kanban board with drag and drop. Pick a document type with a
   status field, drag cards between columns to change their status. */
frappe.pages['orbit-board'].on_page_load = function (wrapper) {
	const isAr = () => (frappe.boot.orbit_desk && frappe.boot.orbit_desk.lang || frappe.boot.lang) === 'ar';
	const esc = (s) => String(s == null ? '' : s).replace(/[&<>"]/g, c => ({ '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;' }[c]));
	const T = { pick: ['Document type', 'نوع المستند'], load: ['Load', 'عرض'], drag: ['Drag cards between columns', 'اسحب الكروت بين الأعمدة'], empty: ['Nothing here', 'فاضي'], err: ['This type has no status field to build columns from', 'النوع ده مفيهوش خانة حالة تتعمل منها أعمدة'] };
	const t = (k) => (T[k] || [])[isAr() ? 1 : 0] || k;
	const page = frappe.ui.make_app_page({ parent: wrapper, title: t('load') === 'عرض' ? 'الكانبان' : 'Board', single_column: true });
	const $bar = $('<div style="display:flex;gap:8px;margin-bottom:12px;align-items:center"></div>').appendTo(page.main);
	const dt = new frappe.ui.form.ControlLink({ df: { fieldname: 'dt', fieldtype: 'Link', options: 'DocType', label: t('pick'), placeholder: t('pick') }, parent: $bar.get(0), only_input: true });
	dt.make_input();
	$('<button class="btn btn-primary btn-sm"></button>').text(t('load')).appendTo($bar).on('click', () => load(dt.get_value()));
	const $hint = $('<div class="text-muted small" style="margin-bottom:8px"></div>').text(t('drag')).appendTo(page.main);
	const $board = $('<div class="od-kb"></div>').appendTo(page.main);
	let canWrite = false, curDt = null;
	try { const last = localStorage.getItem('od_board_dt'); if (last) { dt.set_value(last); load(last); } } catch (e) {}

	function load(doctype) {
		if (!doctype) return;
		curDt = doctype;
		try { localStorage.setItem('od_board_dt', doctype); } catch (e) {}
		frappe.xcall('orbit_desk.additions.board_columns', { doctype }).then((r) => {
			canWrite = !!r.can_write;
			$hint.text(canWrite ? t('drag') : __('Read only'));
			render(r);
		}).catch((e) => { $board.empty().append($('<div class="alert alert-warning"></div>').text(t('err'))); });
	}
	function render(r) {
		$board.empty();
		(r.columns || []).forEach((col) => {
			const $col = $('<div class="od-kb-col"></div>').appendTo($board);
			$col.append('<div class="od-kb-head">' + esc(__(col.status)) + ' <span class="od-kb-n">' + col.cards.length + '</span></div>');
			const $body = $('<div class="od-kb-body" data-st="' + esc(col.status) + '"></div>').appendTo($col);
			if (!col.cards.length) $body.append('<div class="od-kb-empty">' + esc(t('empty')) + '</div>');
			col.cards.forEach((card) => {
				const $c = $('<div class="od-kb-card" tabindex="0"><div class="od-kb-card-title"></div><div class="od-kb-card-name text-muted small"></div></div>');
				$c.find('.od-kb-card-title').text(card.title); $c.find('.od-kb-card-name').text(card.name);
				$c.on('click', () => frappe.set_route('Form', r.doctype, card.name));
				if (canWrite) { $c.attr('draggable', 'true'); $c.on('dragstart', (e) => { e.originalEvent.dataTransfer.setData('text/plain', card.name); $c.addClass('dragging'); }); $c.on('dragend', () => $c.removeClass('dragging')); }
				$body.append($c);
			});
			if (canWrite) {
				$col.on('dragover', (e) => { e.preventDefault(); $col.addClass('over'); });
				$col.on('dragleave', () => $col.removeClass('over'));
				$col.on('drop', (e) => {
					e.preventDefault(); $col.removeClass('over');
					const name = e.originalEvent.dataTransfer.getData('text/plain');
					if (!name) return;
					frappe.xcall('orbit_desk.additions.board_move', { doctype: r.doctype, name, value: col.status })
						.then(() => load(r.doctype))
						.catch(() => load(r.doctype));
				});
			}
		});
	}
};
