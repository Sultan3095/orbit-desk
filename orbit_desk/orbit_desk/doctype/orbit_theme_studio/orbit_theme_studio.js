frappe.ui.form.on('Orbit Theme Studio', {
	refresh(frm) {
		frm.disable_save && frm.page.set_indicator(__('Changes preview live, Save to keep them'), 'blue');
		frm.add_custom_button(__('Reset to Orbit'), () => { frm.events.apply_preset(frm, 'Orbit'); });
		frm.trigger('preview');
	},
	preset(frm) { if (frm.doc.preset) frm.events.apply_preset(frm, frm.doc.preset); },
	apply_preset(frm, name) {
		frappe.xcall('orbit_desk.api.get_presets').then(p => {
			const v = p[name]; if (!v) return;
			frm.set_value({ base_theme: v.base, accent_color: v.accent, background_color: '', radius: v.radius, density: v.density, font: v.font });
			frm.trigger('preview');
		});
	},
	preview(frm) { if (window.OrbitStudio) window.OrbitStudio.apply(frm.doc, true); },
	base_theme(frm) { frm.trigger('preview'); }, accent_color(frm) { frm.trigger('preview'); }, background_color(frm) { frm.trigger('preview'); },
	radius(frm) { frm.trigger('preview'); }, density(frm) { frm.trigger('preview'); }, font(frm) { frm.trigger('preview'); },
	animations(frm) { frm.trigger('preview'); }, topbar_style(frm) { frm.trigger('preview'); }, show_sidebar(frm) { frm.trigger('preview'); }
});
