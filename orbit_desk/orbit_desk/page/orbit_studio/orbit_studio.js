/* Item 37: Orbit Studio, a friendlier Customize Form. Pick a form, drag fields to
   reorder, add a field without code. Single column layout (picked design). */
frappe.pages['orbit-studio'].on_page_load = function (wrapper) {
	const page = frappe.ui.make_app_page({ parent: wrapper, title: 'Orbit Studio', single_column: true });
	const t = (s) => s;
	let dt = null, rows = [], dirty = false, addOpen = false;
	const api = (m, a) => frappe.call({ method: 'orbit_desk.studio.' + m, args: a || {} }).then((r) => r.message);

	const $col = $('<div class="od-stu"></div>').appendTo(page.main);
	const dtCtl = frappe.ui.form.make_control({
		df: { fieldtype: 'Link', options: 'DocType', fieldname: 'dt', label: t('DocType'), placeholder: t('Pick a form, e.g. ToDo') },
		parent: $('<div class="od-stu-pick"></div>').appendTo($col).get(0),
		render_input: true,
	});
	$col.append('<div class="od-stu-tip">' + t('One simple list: drag ⠿ to reorder. Tap ＋ Add field at the bottom to add one.') + '</div>');
	const $list = $('<div class="od-stu-list"></div>').appendTo($col);

	const $addBox = $('<div class="od-stu-addbox"></div>').appendTo($col);
	const $save = $('<button class="btn btn-primary od-stu-save"></button>').text(t('Save layout')).appendTo($col).hide();

	function renderAdd() {
		$addBox.empty();
		if (!addOpen) {
			$addBox.append('<div class="od-stu-addbar">＋ ' + t('Add field') + '</div>').on('click', () => { addOpen = true; renderAdd(); });
			return;
		}
		const $inner = $('<div class="od-stu-addopen"></div>').appendTo($addBox);
		$inner.append('<div class="od-stu-addtitle">＋ ' + t('Add field') + '</div>');
		const $row = $('<div class="od-stu-addrow"></div>').appendTo($inner);
		const $fLabel = $('<input class="form-control" />').attr('placeholder', t('Field label, e.g. Customer phone')).appendTo($row);
		const $fType = $(`<select class="form-control">
			<option>Data</option><option>Text</option><option>Small Text</option><option>Select</option>
			<option>Link</option><option>Date</option><option>Datetime</option><option>Time</option>
			<option>Int</option><option>Float</option><option>Currency</option><option>Percent</option>
			<option>Check</option><option>Attach</option><option>Rating</option></select>`).appendTo($row);
		const $fOpts = $('<input class="form-control" />').attr('placeholder', t('Options: Select = one per line, Link = doctype')).hide().appendTo($inner);
		$fType.on('change', () => $fOpts.toggle(['Select', 'Link'].includes($fType.val())));
		const $row2 = $('<div class="od-stu-addrow2"></div>').appendTo($inner);
		const $fReqd = $('<label class="od-stu-reqd"><input type="checkbox" /> ' + t('Required') + '</label>').appendTo($row2);
		const $fAdd = $('<button class="btn btn-primary btn-sm"></button>').text(t('Add')).appendTo($row2);
		$fAdd.on('click', () => {
			const label = ($fLabel.val() || '').trim();
			if (!label) return frappe.msgprint(t('Field label is required'));
			if (!dt) return frappe.msgprint(t('Pick a form first'));
			$fAdd.prop('disabled', true);
			api('add_field', { doctype: dt, label, fieldtype: $fType.val(), options: $fOpts.val() || '', reqd: $fReqd.find('input').is(':checked') ? 1 : 0 })
				.then(() => { frappe.show_alert({ message: t('Field added'), indicator: 'green' }); addOpen = false; renderAdd(); loadFields(); })
				.finally(() => $fAdd.prop('disabled', false));
		});
	}
	renderAdd();

	dtCtl.$input.on('change', () => { dt = dtCtl.get_value(); loadFields(); });

	function loadFields() {
		if (!dt) return;
		$list.html('<div class="od-stu-empty">…</div>');
		api('get_fields', { doctype: dt }).then((m) => { rows = m.fields || []; dirty = false; $save.hide(); render(); })
			.catch(() => $list.html('<div class="od-stu-empty">' + t('Cannot read this form') + '</div>'));
	}
	function render() {
		$list.empty();
		rows.forEach((r) => {
			if (r.is_break) {
				$list.append('<div class="od-stu-break">' + frappe.utils.escape_html(r.label || r.fieldtype) + '</div>');
				return;
			}
			const $row = $('<div class="od-stu-row"></div>');
			$row.append('<span class="od-stu-grip">⠿</span>');
			$row.append('<div class="od-stu-label">' + frappe.utils.escape_html(r.label || r.fieldname) + (r.reqd ? ' <span class="od-stu-star">*</span>' : '') + (r.is_custom ? ' <span class="od-stu-tag">custom</span>' : '') + '</div>');
			$row.append('<span class="od-stu-type">' + frappe.utils.escape_html(r.fieldtype) + '</span>');
			if (r.is_custom) {
				const $del = $('<button class="btn btn-xs od-stu-del">✕</button>');
				$del.on('click', () => {
					frappe.confirm(t('Remove field {0}?', [r.label]), () => {
						api('delete_field', { doctype: dt, fieldname: r.fieldname }).then(() => loadFields());
					});
				});
				$row.append($del);
			}
			$list.append($row);
		});
		if (!rows.length) $list.html('<div class="od-stu-empty">' + t('No fields') + '</div>');
		if (window.Sortable && $list.data('sortable') !== 1) {
			$list.data('sortable', 1);
			new Sortable($list.get(0), {
				handle: '.od-stu-grip',
				animation: 150,
				onEnd: (e) => {
					const item = rows.splice(e.oldIndex, 1)[0];
					rows.splice(e.newIndex, 0, item);
					dirty = true; $save.show();
				},
			});
		}
	}
	$save.on('click', () => {
		$save.prop('disabled', true);
		api('set_field_order', { doctype: dt, order: JSON.stringify(rows.map((r) => r.fieldname)) })
			.then(() => { frappe.show_alert({ message: t('Layout saved'), indicator: 'green' }); dirty = false; $save.hide(); })
			.finally(() => $save.prop('disabled', false));
	});

	// Deep link: /orbit-studio/<doctype> preselects a form (also used by screenshots).
	const wanted = (frappe.get_route() || [])[1] || (frappe.route_options && frappe.route_options.dt);
	if (wanted) {
		frappe.route_options = null;
		dt = wanted;
		dtCtl.set_value(wanted);
		loadFields();
	}
};
