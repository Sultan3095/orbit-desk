/* Module icon set for Orbit Desk. Stroke icons on a coloured tile, keyed by workspace slug.
   Own drawings, no external icon font or CDN. Exposed as window.OrbitIcons. */
(function () {
	const P = {
		home: '<path d="M3 11l9-8 9 8"/><path d="M5 10v10h14V10"/><path d="M10 20v-6h4v6"/>',
		accounting: '<rect x="4" y="3" width="16" height="18" rx="2"/><path d="M8 7h8"/><path d="M8 12h2M12 12h2M16 12h0M8 16h2M12 16h2M16 16h0"/>',
		buying: '<circle cx="9" cy="20" r="1.4"/><circle cx="18" cy="20" r="1.4"/><path d="M2 3h3l2.4 11.4a2 2 0 002 1.6h8.2a2 2 0 002-1.5L21 8H6"/>',
		selling: '<path d="M3 17l6-6 4 4 8-8"/><path d="M15 7h6v6"/>',
		stock: '<path d="M21 8l-9-5-9 5 9 5 9-5z"/><path d="M3 8v8l9 5 9-5V8"/><path d="M12 13v8"/>',
		manufacturing: '<path d="M3 21V10l6 4V10l6 4V6h3v15z"/><path d="M3 21h18"/>',
		assets: '<rect x="3" y="7" width="18" height="13" rx="2"/><path d="M9 7V5a2 2 0 012-2h2a2 2 0 012 2v2"/><path d="M3 13h18"/>',
		projects: '<rect x="3" y="4" width="18" height="16" rx="2"/><path d="M3 9h18"/><path d="M8 14h3M8 17h6"/>',
		support: '<path d="M4 14v-2a8 8 0 0116 0v2"/><rect x="2" y="14" width="4" height="6" rx="1.5"/><rect x="18" y="14" width="4" height="6" rx="1.5"/><path d="M20 20c0 1.5-2 2-5 2"/>',
		crm: '<circle cx="9" cy="8" r="3.5"/><path d="M2 20c0-3.5 3-6 7-6s7 2.5 7 6"/><path d="M16 4.5a3.5 3.5 0 010 7M22 20c0-2.6-1.6-4.6-4-5.5"/>',
		hr: '<circle cx="12" cy="8" r="4"/><path d="M4 21c0-4.4 3.6-7 8-7s8 2.6 8 7"/>',
		payroll: '<rect x="2" y="6" width="20" height="12" rx="2"/><circle cx="12" cy="12" r="2.8"/><path d="M6 9v0M18 15v0"/>',
		quality: '<path d="M12 3l7 3v6c0 4.5-3 7.8-7 9-4-1.2-7-4.5-7-9V6z"/><path d="M8.5 12l2.5 2.5 4.5-5"/>',
		website: '<circle cx="12" cy="12" r="9"/><path d="M3 12h18"/><path d="M12 3c3 3.2 3 14.8 0 18M12 3c-3 3.2-3 14.8 0 18"/>',
		users: '<circle cx="12" cy="8" r="4"/><path d="M4 21c0-4.4 3.6-7 8-7s8 2.6 8 7"/><path d="M17 5l1.5 1.5L21 4"/>',
		build: '<path d="M14.7 6.3a4 4 0 005 5L21 13l-8 8-5-5 8-8z" opacity="0"/><path d="M14 6l4 4M3 21l9-9"/><path d="M15 3a4 4 0 00-3 6.5L4.5 17A2.1 2.1 0 007.500 20L15 12.500A4 4 0 0021 9l-3 1-2-2z"/>',
		integrations: '<path d="M9 7V3M15 7V3"/><path d="M6 7h12v4a6 6 0 01-12 0z"/><path d="M12 17v4"/>',
		settings: '<circle cx="12" cy="12" r="3"/><path d="M19.4 15a1.7 1.7 0 00.3 1.8l.1.1a2 2 0 11-2.8 2.800l-.1-.1a1.700 1.700 0 00-1.800-.3 1.700 1.700 0 00-1 1.500V21a2 2 0 11-4 0v-.1a1.700 1.700 0 00-1.100-1.500 1.700 1.700 0 00-1.800.3l-.1.1A2 2 0 114.400 17l.1-.1a1.700 1.700 0 00.3-1.800 1.700 1.700 0 00-1.500-1H3a2 2 0 110-4h.1A1.700 1.700 0 004.600 9a1.700 1.700 0 00-.3-1.800l-.1-.1A2 2 0 117 4.300l.1.1a1.700 1.700 0 001.800.3H9a1.700 1.700 0 001-1.500V3a2 2 0 114 0v.1a1.700 1.700 0 001 1.500 1.700 1.700 0 001.800-.3l.1-.1A2 2 0 1119.700 7l-.1.1a1.700 1.700 0 00-.3 1.800V9a1.700 1.700 0 001.500 1H21a2 2 0 110 4h-.1a1.700 1.700 0 00-1.500 1z"/>',
		tools: '<path d="M14.500 6.500a4 4 0 005 5L21 13l-3 3-3-3"/><path d="M3 21l9-9"/><circle cx="7" cy="7" r="3"/>',
		loans: '<path d="M3 10l9-6 9 6"/><path d="M5 10v8M9.500 10v8M14.500 10v8M19 10v8"/><path d="M3 21h18"/>',
		taxes: '<path d="M19 5L5 19"/><circle cx="7" cy="7" r="2.500"/><circle cx="17" cy="17" r="2.500"/>',
		subcontracting: '<path d="M4 7h10l3 3h3v7h-2"/><circle cx="8" cy="17" r="2"/><circle cx="17" cy="17" r="2"/><path d="M10 17h5M4 7v10h2"/>',
		reports: '<path d="M4 20V10M10 20V4M16 20v-7M22 20H2"/>',
		default: '<rect x="4" y="4" width="7" height="7" rx="2"/><rect x="13" y="4" width="7" height="7" rx="2"/><rect x="4" y="13" width="7" height="7" rx="2"/><rect x="13" y="13" width="7" height="7" rx="2"/>'
	};
	const TONE = { home: 'a', accounting: 'b', buying: 'd', selling: 'f', stock: 'd', manufacturing: 'g', assets: 'c', projects: 'b', support: 'e', crm: 'e',
		hr: 'a', payroll: 'f', quality: 'c', website: 'b', users: 'g', build: 'g', integrations: 'c', settings: 'g', tools: 'd', loans: 'b', taxes: 'e',
		subcontracting: 'g', reports: 'a', default: 'a' };
	// Aliases: slug fragments -> key
	const ALIAS = [['account', 'accounting'], ['financial', 'accounting'], ['buy', 'buying'], ['procure', 'buying'], ['sell', 'selling'], ['sales', 'selling'],
		['stock', 'stock'], ['inventory', 'stock'], ['manufactur', 'manufacturing'], ['asset', 'assets'], ['project', 'projects'], ['support', 'support'],
		['crm', 'crm'], ['people', 'hr'], ['employee', 'hr'], ['hr', 'hr'], ['payroll', 'payroll'], ['salary', 'payroll'], ['quality', 'quality'],
		['website', 'website'], ['user', 'users'], ['build', 'build'], ['integration', 'integrations'], ['setting', 'settings'], ['tool', 'tools'],
		['loan', 'loans'], ['tax', 'taxes'], ['subcontract', 'subcontracting'], ['report', 'reports'], ['home', 'home']];
	function key(slug) {
		slug = (slug || '').toLowerCase();
		for (const [frag, k] of ALIAS) if (slug.indexOf(frag) !== -1) return k;
		return 'default';
	}
	function html(slug) {
		const k = key(slug);
		return '<span class="od-icon" data-tone="' + TONE[k] + '"><svg viewBox="0 0 24 24" aria-hidden="true">' + P[k] + '</svg></span>';
	}
	window.OrbitIcons = { html, key, paths: P };
})();
