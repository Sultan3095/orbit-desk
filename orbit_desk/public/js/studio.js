/* Orbit Theme Studio runtime: turns saved studio values into CSS variables. No network calls. */
(function () {
	function hex2rgb(h) { const m = /^#?([0-9a-f]{6})$/i.exec(h || ''); if (!m) return null; const n = parseInt(m[1], 16); return [n >> 16 & 255, n >> 8 & 255, n & 255]; }
	function shade(h, f) { const c = hex2rgb(h); if (!c) return h; return '#' + c.map(v => Math.max(0, Math.min(255, Math.round(v * f))).toString(16).padStart(2, '0')).join(''); }
	const FONT = {
		Inter: "Inter, -apple-system, 'Segoe UI', Roboto, 'Helvetica Neue', Arial, sans-serif",
		Cairo: "'Orbit Cairo', Cairo, 'Segoe UI', Arial, sans-serif",
		Tajawal: "'Orbit Tajawal', Tajawal, 'Segoe UI', Arial, sans-serif",
		System: "-apple-system, 'Segoe UI', Roboto, Arial, sans-serif"
	};
	function apply(cfg, preview) {
		cfg = cfg || {}; const root = document.documentElement, st = root.style;
		if (preview && cfg.base_theme) root.setAttribute('data-orbit-theme', cfg.base_theme);
		const set = (k, v) => { if (v === '' || v == null) st.removeProperty(k); else st.setProperty(k, v); };
		if (cfg.accent_color && hex2rgb(cfg.accent_color)) {
			const c = hex2rgb(cfg.accent_color);
			set('--od-accent', cfg.accent_color); set('--od-accent-2', shade(cfg.accent_color, .82)); set('--od-glow', 'rgba(' + c.join(',') + ',.30)');
		}
		set('--od-bg', cfg.background_color && hex2rgb(cfg.background_color) ? cfg.background_color : '');
		const r = Math.max(0, Math.min(28, parseInt(cfg.radius, 10) || 12));
		set('--od-radius', r + 'px'); set('--border-radius', Math.max(2, r - 4) + 'px'); set('--border-radius-md', r + 'px'); set('--border-radius-lg', (r + 2) + 'px'); set('--border-radius-xl', (r + 6) + 'px');
		set('--od-font', FONT[cfg.font] || FONT.Inter);
		root.setAttribute('data-od-density', (cfg.density || 'Normal').toLowerCase());
		root.classList.toggle('od-no-anim', !(cfg.animations === undefined || +cfg.animations));
		const odoo = (cfg.topbar_style || 'Odoo') === 'Odoo';
		root.classList.toggle('od-odoo', odoo);
		root.classList.toggle('od-show-sidebar', !!+cfg.show_sidebar);
		if (preview && window.OrbitTopbar) window.OrbitTopbar.refresh();
	}
	window.OrbitStudio = { apply };
	function boot() { const b = frappe.boot && frappe.boot.orbit_desk; if (b && b.studio) apply(b.studio, false); }
	if (window.frappe && frappe.boot) boot(); else document.addEventListener('DOMContentLoaded', boot);
})();
