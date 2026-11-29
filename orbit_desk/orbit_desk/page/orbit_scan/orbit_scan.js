/* Item 44: mobile warehouse scanner. Two modes: stock count (draft Stock Reconciliation)
   and delivery (scan a Delivery Note's items, then confirm). Made for scanner guns: the
   barcode box keeps focus and Enter adds the line. */
frappe.pages['orbit-scan'].on_page_load = function (wrapper) {
	const isAr = () => (frappe.boot.orbit_desk && frappe.boot.orbit_desk.lang || frappe.boot.lang) === 'ar';
	const esc = (s) => String(s == null ? '' : s).replace(/[&<>"]/g, c => ({ '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;' }[c]));
	const T = {
		title: ['Warehouse scan', 'سكان المخزن'], count: ['Count', 'جرد'], delivery: ['Delivery', 'تسليم'],
		warehouse: ['Warehouse', 'المخزن'], barcode: ['Scan or type the barcode', 'امسح أو اكتب الباركود'],
		save: ['Save draft count', 'احفظ الجرد كمسودة'], dn: ['Delivery Note', 'إذن التسليم'], load: ['Load', 'عرض'],
		confirm: ['Confirm delivery (submit)', 'تأكيد التسليم (اعتماد)'], unknown: ['Unknown barcode', 'باركود غير معروف'],
		saved: ['Draft saved: ', 'اتحفظت المسودة: '], done: ['Delivered and submitted ✅', 'اتسلم واتعتمد ✅']
	};
	const t = (k) => (T[k] || [])[isAr() ? 1 : 0] || k;
	const page = frappe.ui.make_app_page({ parent: wrapper, title: t('title'), single_column: true });
	let mode = 'count', lines = [], dn = null;
	const $mode = $('<div class="btn-group" style="margin-bottom:10px"></div>').appendTo(page.main);
	const $bCount = $('<button class="btn btn-sm btn-primary"></button>').text(t('count')).appendTo($mode);
	const $bDel = $('<button class="btn btn-sm btn-default"></button>').text(t('delivery')).appendTo($mode);
	const $wrap = $('<div class="od-sc"></div>').appendTo(page.main);
	function setMode(m) { mode = m; lines = []; dn = null; $bCount.toggleClass('btn-primary', m === 'count').toggleClass('btn-default', m !== 'count'); $bDel.toggleClass('btn-primary', m === 'delivery').toggleClass('btn-default', m !== 'delivery'); render(); }
	$bCount.on('click', () => setMode('count')); $bDel.on('click', () => setMode('delivery'));
	function render() {
		$wrap.empty();
		if (mode === 'count') renderCount(); else renderDelivery();
	}
	function renderCount() {
		const wh = new frappe.ui.form.ControlLink({ df: { fieldname: 'wh', fieldtype: 'Link', options: 'Warehouse', label: t('warehouse'), reqd: 1 }, parent: $('<div class="od-sc-field"></div>').appendTo($wrap).get(0), only_input: true });
		wh.make_input();
		const $in = $('<input class="form-control od-sc-scan" inputmode="numeric" autocomplete="off">').attr('placeholder', t('barcode')).appendTo($wrap);
		const $list = $('<div class="od-sc-list"></div>').appendTo($wrap);
		const $save = $('<button class="btn btn-primary" style="margin-top:10px"></button>').text(t('save')).appendTo($wrap);
		$in.trigger('focus');
		function draw() {
			$list.empty();
			lines.forEach((ln, i) => {
				const $r = $('<div class="od-sc-row"></div>');
				$r.append('<span class="od-sc-name">' + esc(ln.item_name || ln.barcode) + '</span>');
				const $q = $('<input type="number" min="0" step="any" class="form-control od-sc-qty">').val(ln.qty).appendTo($r);
				$q.on('input', () => { ln.qty = parseFloat($q.val()) || 0; });
				$('<button class="btn btn-sm btn-link">×</button>').appendTo($r).on('click', () => { lines.splice(i, 1); draw(); });
				$list.append($r);
			});
		}
		$in.on('keydown', (e) => {
			if (e.key !== 'Enter') return;
			e.preventDefault();
			const code = $in.val().trim(); if (!code) return;
			$in.val('');
			frappe.xcall('orbit_desk.scan.scan_lookup', { barcode: code }).then((r) => {
				if (!r || !r.ok) { frappe.show_alert({ message: t('unknown') + ': ' + code, indicator: 'red' }, 4); return; }
				const ex = lines.find((l) => l.barcode === code || l.item_code === r.item_code);
				if (ex) ex.qty += 1; else lines.push({ barcode: code, item_code: r.item_code, item_name: r.item_name, qty: 1 });
				draw();
			}).catch(() => { frappe.show_alert({ message: t('unknown') + ': ' + code, indicator: 'red' }, 4); });
			setTimeout(() => $in.trigger('focus'), 50);
		});
		$save.on('click', () => {
			if (!lines.length) return;
			frappe.xcall('orbit_desk.scan.count_create', { warehouse: wh.get_value(), lines: JSON.stringify(lines.map((l) => ({ barcode: l.barcode, qty: l.qty }))) })
				.then((r) => { frappe.show_alert({ message: t('saved') + r.name, indicator: 'green' }, 6); lines = []; draw(); })
				.catch(() => {});
		});
	}
	function renderDelivery() {
		const $row = $('<div style="display:flex;gap:8px;margin-bottom:10px"></div>').appendTo($wrap);
		const $dn = $('<input class="form-control" style="max-width:280px">').attr('placeholder', t('dn')).appendTo($row);
		$('<button class="btn btn-default btn-sm"></button>').text(t('load')).appendTo($row).on('click', () => loadDN($dn.val().trim()));
		const $list = $('<div class="od-sc-list"></div>').appendTo($wrap);
		function loadDN(name) {
			if (!name) return;
			$wrap.find('.od-sc-scan, .od-sc-confirm').remove();
			frappe.xcall('orbit_desk.scan.delivery_note_info', { name }).then((r) => {
				dn = r; drawDN($list);
				const $in = $('<input class="form-control od-sc-scan" inputmode="numeric" autocomplete="off">').attr('placeholder', t('barcode')).appendTo($wrap);
				$in.trigger('focus');
				$in.on('keydown', (e) => {
					if (e.key !== 'Enter') return;
					e.preventDefault();
					const code = $in.val().trim(); if (!code) return;
					$in.val('');
					frappe.xcall('orbit_desk.scan.scan_lookup', { barcode: code }).then((res) => {
						if (!res || !res.ok) { frappe.show_alert({ message: t('unknown') + ': ' + code, indicator: 'red' }, 4); return; }
						const line = (dn.items || []).find((i) => i.item_code === res.item_code);
						if (line) { line.scanned = (line.scanned || 0) + 1; drawDN($list); }
						else frappe.show_alert({ message: esc(res.item_name) + ' ' + __('not in this note'), indicator: 'orange' }, 4);
					});
					setTimeout(() => $in.trigger('focus'), 50);
				});
				const $go = $('<button class="btn btn-primary od-sc-confirm" style="margin-top:10px"></button>').text(t('confirm')).appendTo($wrap);
				$go.on('click', () => {
					frappe.xcall('orbit_desk.scan.delivery_submit', { name: dn.name })
						.then(() => { frappe.show_alert({ message: t('done'), indicator: 'green' }, 6); dn = null; render(); })
						.catch(() => {});
				});
			}).catch(() => {});
		}
	}
	function drawDN($list) {
		$list.empty();
		(dn.items || []).forEach((i) => {
			const left = i.qty - (i.scanned || 0);
			$list.append('<div class="od-sc-row"><span class="od-sc-name">' + esc(i.item_name) + '</span><span class="' + (left <= 0 ? 'od-sc-ok' : '') + '">' + (i.scanned || 0) + ' / ' + i.qty + '</span></div>');
		});
	}
	render();
};
