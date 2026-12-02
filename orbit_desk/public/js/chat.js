/* Orbit Desk docs assistant. Floating button + panel. Answers come only from the bundled docs. */
(function () {
	if (window.__odChat) return; window.__odChat = true;
	const isAr = () => (frappe.boot && frappe.boot.orbit_desk && frappe.boot.orbit_desk.lang || frappe.boot.lang) === 'ar';
	const T = {
		title: ['Orbit Mate', 'أوربت ميت'], ph: ['Ask about any module...', 'اسأل عن أي وحدة...'], send: ['Send', 'إرسال'],
		hello: ['Ask me how to do something in ERPNext. I answer only from the documentation.', 'اسألني كيف تعمل أي شيء في ERPNext. أجيب من التوثيق فقط.'],
		src: ['Sources', 'المصادر'], think: ['Searching...', 'جارٍ البحث...'], err: ['Something went wrong.', 'حدث خطأ.'],
		custom: ['Your answer', 'إجابتك المخصصة'], ai: ['AI answer (Groq)', 'رد ذكاء اصطناعي (Groq)']
	};
	const t = (k) => T[k][isAr() ? 1 : 0];
	const esc = (s) => String(s == null ? '' : s).replace(/[&<>"]/g, c => ({ '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;' }[c]));
	let panel, log, input;
	function add(cls, html) { const d = document.createElement('div'); d.className = 'od-msg ' + cls; d.innerHTML = html; log.appendChild(d); log.scrollTop = log.scrollHeight; return d; }
	function build() {
		if (document.getElementById('od-chat-btn')) return;
		const btn = document.createElement('button'); btn.id = 'od-chat-btn'; btn.type = 'button'; btn.setAttribute('aria-label', t('title'));
		btn.innerHTML = '<svg viewBox="0 0 24 24" width="24" height="24" fill="none" stroke="currentColor" stroke-width="1.9" stroke-linecap="round" stroke-linejoin="round"><path d="M21 12a8 8 0 0 1-11.6 7.1L4 20l1-4.6A8 8 0 1 1 21 12z"/><path d="M9 10h6M9 13.5h4"/></svg>';
		panel = document.createElement('div'); panel.id = 'od-chat'; panel.setAttribute('dir', isAr() ? 'rtl' : 'ltr');
		panel.innerHTML = '<div class="od-chat-head"><b>' + esc(t('title')) + '</b><button type="button" class="od-chat-x" aria-label="close">\u00d7</button></div><div class="od-chat-log"></div>' +
			'<form class="od-chat-form"><input type="text" maxlength="400" autocomplete="off" placeholder="' + esc(t('ph')) + '"><button type="submit">' + esc(t('send')) + '</button></form>';
		document.body.appendChild(btn); document.body.appendChild(panel);
		log = panel.querySelector('.od-chat-log'); input = panel.querySelector('input');
		add('bot', esc(t('hello')));
		let briefDone = false;
		btn.onclick = () => {
			panel.classList.toggle('open');
			if (!panel.classList.contains('open')) return;
			input.focus();
			if (briefDone) return; briefDone = true;
			frappe.xcall('orbit_desk.work.brief', { lang: isAr() ? 'ar' : 'en' }).then(r => {
				if (r && r.show && r.answer) add('bot', '<div class="od-ans">' + esc(r.answer).replace(/\n/g, '<br>') + '</div>');
			}).catch(() => {});
		};
		panel.querySelector('.od-chat-x').onclick = () => panel.classList.remove('open');
		panel.querySelector('form').onsubmit = (e) => {
			e.preventDefault(); const q = input.value.trim(); if (!q) return; input.value = '';
			add('me', esc(q)); const wait = add('bot dim', esc(t('think')));
			frappe.xcall('orbit_desk.chat.ask', { question: q, lang: isAr() ? 'ar' : 'en' }).then(r => {
				wait.remove();
				let h;
				if (r.found && r.custom) {
					h = '<div class="od-ans">' + esc(r.answer).replace(/\n/g, '<br>') + '</div><div class="od-src"><small>' + esc(t('custom')) + '</small></div>';
				} else if (r.found && r.ai) {
					h = '<div class="od-ans">' + esc(r.answer).replace(/\n/g, '<br>') + '</div><div class="od-src"><small>' + esc(t('ai')) + '</small></div>';
				} else if (r.found) {
					const i = r.answer.indexOf('\n');
					h = i < 0 ? esc(r.answer) : '<span class="od-lead">' + esc(r.answer.slice(0, i)) + '</span><div class="od-ans">' + esc(r.answer.slice(i + 1)).replace(/\n/g, '<br>') + '</div>';
				} else h = esc(r.answer);
				if (r.found && r.sources && r.sources.length) h += '<div class="od-src"><small>' + esc(t('src')) + '</small>' + r.sources.map(s => '<a target="_blank" rel="noopener" href="' + esc(s.url) + '">' + esc(s.module) + ' \u00b7 ' + esc(s.title) + '</a>').join('') + '</div>';
				add('bot' + (r.found ? '' : ' none'), h);
			}).catch(() => { wait.remove(); add('bot none', esc(t('err'))); });
		};
	}
	function start() { if (frappe.session && frappe.session.user !== 'Guest') build(); }
	if (window.frappe && frappe.boot) $(start); else document.addEventListener('DOMContentLoaded', () => setTimeout(start, 800));
})();
