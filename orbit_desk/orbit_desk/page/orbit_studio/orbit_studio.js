frappe.pages['orbit-studio'].on_page_load = function (wrapper) {
	const page = frappe.ui.make_app_page({ parent: wrapper, title: 'Orbit Studio', single_column: true });
	const t = (s) => s;
	let dt = null;
	let rows = [];
	let dirty = false;
	const api = (m, a) => frappe.call({ method: 'orbit_desk.api.studio.' + m, args: a || {} }).then((r) => r.message);

	const $bar = $('<div class="od-stu-bar"></div>').appendTo(page.main);
	const dtCtl = frappe.ui.form.make_control({
		df: { fieldtype: 'Link', options: 'DocType', fieldname: 'dt', label: t('DocType'), placeholder: t('Pick a form, e.g. ToDo') },
		parent: $('<div class="od-stu-pick"></div>').appendTo($bar).get(0),
		render_input: true,
	});
	const $tip = $('<div class="od-stu-tip"></div>').text(t('Pick a form. Drag fields or use the arrows to reorder, add a field on the right. Save applies to the real form.')).appendTo($bar);

	const $body = $('<div class="od-stu-body"></div>').appendTo(page.main);
	const $list = $('<div class="od-stu-list"></div>').appendTo($body);
	const $side = $('<div class="od-stu-side"></div>').appendTo($body);
	$side.append('<div class="od-stu-side-title">' + t('Add a field') + '</div>');
	const $fLabel = $('<input class="form-control" />').attr('placeholder', t('Field label, e.g. Priority note'));
	const $fType = $(`<select class="form-control">
		<option>Data</option><option>Text</option><option>Small Text</option><option>Select</option>
		<option>Link</option><option>Date</option><option>Datetime</option><option>Time</option>
		<option>Int</option><option>Float</option><option>Currency</option><option>Percent</option>
		<option>Check</option><option>Attach</option><option>Rating</option></select>`);
	const $fOpts = $('<input class="form-control" />').attr('placeholder', t('Options: Select = one per line, Link = doctype')).hide();
	const $fReqd = $('<label class="od-stu-reqd"><input type="checkbox" /> ' + t('Required') + '</label>');
	const $fAdd = $('<button class="btn btn-primary btn-sm btn-block"></button>').text(t('Add field'));
	$side.append($fLabel, $fType, $fOpts, $fReqd, $fAdd);
	$fType.on('change', () => $fOpts.toggle(['Select', 'Link'].includes($fType.val())));

	const $save = $('<button class="btn btn-primary btn-sm"></button>').text(t('Save layout')).appendTo($bar).hide();

	dtCtl.$input.on('change', () => { dt = dtCtl.get_value(); loadFields(); });

	function loadFields() {
		if (!dt) return;
		$list.html('<div class="od-stu-empty">…</div>');
		api('get_fields', { doctype: dt }).then((m) => { rows = m.fields || []; dirty = false; $save.hide(); render(); })
			.catch(() => $list.html('<div class="od-stu-empty">' + t('Cannot read this form') + '</div>'));
	}
	function render() {
		$list.empty();
		rows.forEach((r, i) => {
			const $row = $('<div class="od-stu-row"></div>');
			const $grip = $('<span class="od-stu-grip">⠿</span>');
			const $mid = $('<div class="od-stu-mid"></div>');
			$mid.append('<div class="od-stu-label">' + frappe.utils.escape_html(r.label || r.fieldname) + (r.reqd ? ' <span class="od-stu-star">*</span>' : '') + '</div>');
			$mid.append('<div class="od-stu-meta">' + frappe.utils.escape_html(r.fieldname) + '</div>');
			const $type = $('<span class="od-stu-type"></span>').text(r.fieldtype);
			const $acts = $('<span class="od-stu-acts"></span>');
			const $up = $('<button class="btn btn-xs btn-default" title="Up">↑</button>');
			const $dn = $('<button class="btn btn-xs btn-default" title="Down">↓</button>');
			$up.on('click', () => move(i, -1)); $dn.on('click', () => move(i, 1));
			$acts.append($up, $dn);
			if (r.is_custom) {
				const $del = $('<button class="btn btn-xs od-stu-del">✕</button>');
				$del.on('click', () => {
					frappe.confirm(t('Remove field {0}?', [r.label]), () => {
						api('delete_field', { doctype: dt, fieldname: r.fieldname }).then(() => loadFields());
					});
				});
				$acts.append($del);
			}
			$row.append($grip, $mid, $type, $acts);
			$list.append($row);
		});
		if (!rows.length) $list.html('<div class="od-stu-empty">' + t('No fields') + '</div>');
		if (window.Sortable) {
			new Sortable($list.get(0), {
				handle: '.od-stu-grip',
				animation: 150,
				onEnd: (e) => { const x = rows.splice(e.oldIndex, 1)[0]; rows.splice(e.newIndex, 0, x); dirty = true; $save.show(); },
			});
		}
	}
	function move(i, d) {
		const j = i + d; if (j < 0 || j >= rows.length) return;
		const x = rows.splice(i, 1)[0]; rows.splice(j, 0, x); dirty = true; $save.show(); render();
	}
	$save.on('click', () => {
		$save.prop('disabled', true);
		api('set_field_order', { doctype: dt, order: JSON.stringify(rows.map((r) => r.fieldname)) })
			.then(() => { frappe.show_alert({ message: t('Layout saved'), indicator: 'green' }); $save.hide(); })
			.finally(() => $save.prop('disabled', false));
	});
	$fAdd.on('click', () => {
		const label = ($fLabel.val() || '').trim();
		if (!label) return frappe.msgprint(t('Field label is required'));
		if (!dt) return frappe.msgprint(t('Pick a form first'));
		$fAdd.prop('disabled', true);
		api('add_field', { doctype: dt, label, fieldtype: $fType.val(), options: $fOpts.val() || '', reqd: $fReqd.find('input').is(':checked') ? 1 : 0 })
			.then(() => { frappe.show_alert({ message: t('Field added'), indicator: 'green' }); $fLabel.val(''); $fOpts.val(''); $fReqd.find('input').prop('checked', false); loadFields(); })
			.finally(() => $fAdd.prop('disabled', false));
	});
};
