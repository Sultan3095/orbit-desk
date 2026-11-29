/* Item 32: Odoo-style form. Sticky header with the status and main action always visible,
   tab styling (CSS), and autosave for saved draft documents. Autosave defaults on; toggle per browser. */
(function () {
	if (window.OrbitForm) return;
	const isAr = () => (frappe.boot.orbit_desk && frappe.boot.orbit_desk.lang || frappe.boot.lang) === 'ar';
	const T = { on: ['Autosave: on', 'حفظ تلقائي: شغال'], off: ['Autosave: off', 'حفظ تلقائي: مقفول'], saved: ['Saved automatically', 'اتحفظ تلقائيًا'] };
	const t = (k) => (T[k] || [])[isAr() ? 1 : 0] || k;
	let timer = null, lastFrm = null;

	function enabled() { try { return localStorage.getItem('od_autosave') !== '0'; } catch (e) { return true; } }
	function setEnabled(v) { try { localStorage.setItem('od_autosave', v ? '1' : '0'); } catch (e) {} }

	function schedule(frm) {
		if (!enabled() || !frm || frm.is_new() || !frm.doc || frm.doc.docstatus !== 0) return;
		if (!(frm.perm && frm.perm[0] && frm.perm[0].write)) return;
		clearTimeout(timer);
		timer = setTimeout(() => {
			if (!frm.dirty() || frm.saving) return;
			frm.save('Save', () => { if (frappe.show_alert) frappe.show_alert({ message: t('saved') + ' ✓', indicator: 'green' }, 2); }, null, () => {});
		}, 3500);
	}
	try {
		frappe.ui.form.on('*', {
			refresh(frm) {
				lastFrm = frm;
				if (!frm.__od_autosave_menu && frm.page && frm.page.add_menu_item) {
					frm.__od_autosave_menu = true;
					frm.page.add_menu_item(enabled() ? t('on') : t('off'), () => {
						setEnabled(!enabled());
						frappe.show_alert({ message: enabled() ? t('on') : t('off'), indicator: enabled() ? 'green' : 'orange' }, 3);
					});
				}
				if (frm.wrapper && !frm.__od_autosave_input) {
					frm.__od_autosave_input = true;
					frm.wrapper.on('input change', () => schedule(frm));
				}
			}
		});
	} catch (e) {}
	window.OrbitForm = true;
})();
