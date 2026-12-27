import os, sys, traceback
from playwright.sync_api import sync_playwright

BASE = "http://127.0.0.1:8000"
OUT = sys.argv[1]; os.makedirs(OUT, exist_ok=True)
EMP = os.environ.get("EMP", "")
THEMES = ["orbit", "galaxy", "galaxy-black", "light", "dark"]

def ready(page, tag):
	try:
		page.wait_for_selector(".desk-sidebar, .layout-side-section, .sidebar-section", state="attached", timeout=45000)
	except Exception:
		print("NOT READY", tag, page.url)
	page.wait_for_timeout(1500)
	try:
		open(f"{OUT}/dom-{tag}.html", "w").write(page.evaluate("() => (document.querySelector('.layout-side-section') || document.body).outerHTML.slice(0, 8000)"))
	except Exception as e:
		print("dom fail", e)

def shot(page, name):
	try: page.evaluate("() => { document.querySelectorAll('.modal.show .btn-modal-close, .modal.show .close').forEach(b => b.click()); document.querySelectorAll('.modal-backdrop').forEach(b => b.remove()); }")
	except Exception: pass
	for i in range(4):
		try:
			page.wait_for_timeout(2500)
			page.screenshot(path=f"{OUT}/{name}.png")
			return
		except Exception as e:
			print("shot retry", name, i, str(e)[:80])

def step(name, fn):
	try:
		fn()
	except Exception:
		print("STEP FAILED", name); traceback.print_exc()

def setlang(page, lang):
	for i in range(3):
		try:
			page.wait_for_function("window.frappe && frappe.xcall && frappe.boot", timeout=30000)
			page.evaluate("l => frappe.xcall('orbit_desk.api.set_language', {lang: l})", lang); page.wait_for_timeout(1500); return
		except Exception as e:
			print("setlang retry", str(e)[:80]); page.wait_for_timeout(3000)

def theme(page, t):
	page.evaluate("t => document.documentElement.setAttribute('data-orbit-theme', t)", t)

with sync_playwright() as p:
	b = p.chromium.launch(args=["--disable-gpu", "--disable-dev-shm-usage"])
	ctx = b.new_context(viewport={"width": 1400, "height": 850}); page = ctx.new_page(); page.set_default_timeout(90000); page.set_default_navigation_timeout(90000)
	PREFIX = ["/app"]
	def go(path):
		for i in range(3):
			try:
				page.goto(BASE + PREFIX[0] + path, wait_until="domcontentloaded"); page.wait_for_timeout(2500); return
			except Exception as e:
				print("goto retry", path, str(e)[:80]); page.wait_for_timeout(4000)
	page.goto(f"{BASE}/login"); shot(page, "login")
	for t in ("galaxy-black", "light"):
		theme(page, t); shot(page, f"login-{t}")
	page.fill("#login_email", "Administrator"); page.fill("#login_password", "admin"); page.press("#login_password", "Enter")
	page.wait_for_timeout(9000); print("AFTER LOGIN URL", page.url)
	PREFIX[0] = "/desk" if "/desk" in page.url else "/app"; print("PREFIX", PREFIX[0])
	step("after-login", lambda: (go(""), page.wait_for_timeout(6000), print("APP URL", page.url), shot(page, "after-login")))

	def themes():
		go("/selling")
		try: ready(page, "selling")
		except Exception as e: print("ready err", e)
		page.wait_for_timeout(4000)
		for t in THEMES:
			try:
				theme(page, t); page.evaluate("window.scrollTo(0,0)"); shot(page, f"home-{t}")
			except Exception as e: print("theme shot err", t, e)
		theme(page, "orbit")
	step("themes", themes)

	def menu():
		go("/selling"); page.wait_for_selector("#od-topbar .od-tb-mod", state="attached", timeout=60000); page.wait_for_timeout(2500)
		print("od-theme pill removed:", page.query_selector("#od-theme") is None, "html attr:", page.evaluate("document.documentElement.getAttribute('data-orbit-theme')"))
		page.click("#od-topbar .od-tb-mod"); page.wait_for_timeout(700)
		cards = page.eval_on_selector_all("#od-mod-panel .od-mp-card", "e => e.map(x => x.textContent.trim())")
		langs = page.eval_on_selector_all("#od-mod-panel .od-mp-lang", "e => e.map(x => x.textContent.trim())")
		themes = page.eval_on_selector_all("#od-mod-panel .od-mp-theme", "e => e.length")
		print("MODULE PANEL cards", len(cards), cards[:8], "langs", langs, "themes", themes)
		shot(page, "module-panel")
		# the panel hangs from the bar and the page head keeps its own row: the panel must not cover it
		geo = page.evaluate("() => { const b = document.querySelector('#od-topbar').getBoundingClientRect(); const p = document.querySelector('#od-mod-panel').getBoundingClientRect(); const h = document.querySelector('.page-head'); const hr = h ? h.getBoundingClientRect() : null; return {barBottom: b.bottom, panelTop: p.top, headTop: hr ? hr.top : null, barTop: b.top}; }")
		print("PANEL GEOMETRY", geo, "OK" if abs(geo["panelTop"] - geo["barBottom"]) <= 2 else "FAIL")
		page.keyboard.press("Escape"); page.wait_for_timeout(400)
		print("PANEL CLOSED on Escape", page.eval_on_selector("#od-mod-panel", "e => e.hidden"))
		page.click("#od-topbar .od-tb-mod"); page.wait_for_timeout(500); page.mouse.click(700, 620); page.wait_for_timeout(400)
		print("PANEL CLOSED on click away", page.eval_on_selector("#od-mod-panel", "e => e.hidden"))
	step("menu", menu)

	def vis_links(page_):
		return page_.evaluate("() => Array.from(document.querySelectorAll('a[href]')).filter(a => { const r = a.getBoundingClientRect(); return r.width > 4 && r.height > 4 && r.top > 50 && r.top < 800 && /\\/(desk|app)\\/[^/]+$/.test(a.getAttribute('href')); }).map(a => a.getAttribute('href')).slice(0, 15)")
	def hover_any(tag):
		links = vis_links(page); print("VISIBLE LINKS", tag, links)
		for sel in ['a[href$="/lead"]', 'a[href$="/customer"]', 'a[href$="/item"]', 'a[href$="/sales-invoice"]', 'a[href$="/sales-order"]', 'a[href$="/quotation"]']:
			el = next((e for e in page.query_selector_all(sel) if e.is_visible() and e.bounding_box() and e.bounding_box()["y"] > 50), None)
			if el:
				el.hover(); page.wait_for_timeout(2000)
				print("HOVERCARD", tag, sel, "DOCS", page.evaluate("document.querySelectorAll('#od-pop .od-doc').length"), "NEWBTN", page.evaluate("!!document.querySelector('#od-pop .od-new')"))
				shot(page, tag); return True
		print("HOVER no link", tag)
		# v16 workspace pages link to reports; use the sidebar (restored with the top-bar button) instead
		page.click("#od-topbar .od-tb-side"); page.wait_for_timeout(1500)
		print("SIDEBAR LINKS", tag, vis_links(page))
		for sel in ['a[href$="/customer"]', 'a[href$="/quotation"]', 'a[href$="/sales-order"]', 'a[href$="/sales-invoice"]']:
			el = next((e for e in page.query_selector_all(sel) if e.is_visible()), None)
			if el:
				el.hover(); page.mouse.move(el.bounding_box()["x"] + 30, el.bounding_box()["y"] + 12); page.wait_for_timeout(3500)
				print("HOVERCARD", tag, "sidebar", sel, "DOCS", page.evaluate("document.querySelectorAll('#od-pop .od-doc').length"), "NEWBTN", page.evaluate("!!document.querySelector('#od-pop .od-new')"), "POP", page.evaluate("() => { const p = document.querySelector('#od-pop'); return p ? [p.className, p.innerText.slice(0, 80), JSON.stringify(p.getBoundingClientRect())] : null; }")); shot(page, tag); break
		page.mouse.move(700, 500); page.click("#od-topbar .od-tb-side"); page.wait_for_timeout(500)
		return False
	def hover():
		go("/selling"); ready(page, "crm"); page.wait_for_timeout(2500)
		hover_any("hover-doctype")
	step("hover", hover)

	def emp():
		if not EMP:
			print("no employee"); return
		go(f"/employee/{EMP}"); page.wait_for_selector(".od-emp", timeout=60000); page.evaluate("window.scrollTo(0,0)"); shot(page, "employee-overview")
		theme(page, "galaxy-black"); shot(page, "employee-overview-galaxy-black")
	step("employee", emp)

	def arabic():
		setlang(page, "ar")
		go("/selling"); ready(page, "ar"); theme(page, "galaxy"); shot(page, "arabic-rtl-galaxy")
		go("/selling"); ready(page, "ar2"); page.wait_for_timeout(2500)
		hover_any("arabic-hover")
	step("arabic", arabic)
	def topbar():
		setlang(page, "en"); go("/selling"); page.wait_for_selector("#od-topbar .od-ws", state="attached", timeout=60000); page.wait_for_timeout(2500)
		names = page.eval_on_selector_all("#od-topbar .od-ws", "e => e.map(x => x.textContent)"); print("TOPBAR WORKSPACES", len(names), names[:12])
		ws = None
		for cand in page.query_selector_all('#od-topbar .od-ws:not(.od-more)'):
			if cand.is_visible(): ws = cand; break
		print("HOVER TARGET", ws.get_attribute("data-name"))
		ws.hover(); page.wait_for_timeout(1800)
		items = page.eval_on_selector_all("#od-tb-menu a", "e => e.map(x => x.textContent)"); print("TOPBAR MENU", len(items), items[:10])
		# move the pointer across the gap into the menu: it must stay open
		box = page.query_selector("#od-tb-menu").bounding_box(); page.mouse.move(box["x"] + 40, box["y"] + 60); page.wait_for_timeout(800)
		print("MENU STAYS OPEN", page.eval_on_selector("#od-tb-menu", "e => e.classList.contains('open')"))
		shot(page, "topbar-hover")
		page.mouse.move(1300, 780); page.wait_for_timeout(1200)
		print("MENU CLOSES", not page.eval_on_selector("#od-tb-menu", "e => e.classList.contains('open')"))
	step("topbar", topbar)
	def sidebtn():
		setlang(page, "en"); go("/selling"); page.wait_for_selector("#od-topbar .od-tb-side", state="attached", timeout=60000); page.wait_for_timeout(2500)
		SB = ".layout-side-section, .desk-sidebar, .body-sidebar-container"
		def shown(): return page.evaluate("(sel) => Array.from(document.querySelectorAll(sel)).some(e => { const r = e.getBoundingClientRect(); return r.width > 40 && r.height > 40 && getComputedStyle(e).display !== 'none'; })", SB)
		before = shown(); page.click("#od-topbar .od-tb-side"); page.wait_for_timeout(1200); shot(page, "sidebar-restored"); after = shown()
		page.click("#od-topbar .od-tb-side"); page.wait_for_timeout(800); again = shown()
		print("SIDEBAR BUTTON hidden-by-default", not before, "restored", after, "hidden-again", not again)
	step("sidebtn", sidebtn)

	def keys():
		setlang(page, "en"); go("/selling"); page.wait_for_selector("#od-topbar .od-ws", state="attached", timeout=60000); page.wait_for_timeout(2500)
		cur = lambda: page.evaluate("document.documentElement.getAttribute('data-orbit-theme')")
		theme(page, "orbit"); page.wait_for_timeout(300)
		page.keyboard.press("Alt+Shift+T"); page.wait_for_timeout(700); a = cur()
		page.keyboard.press("Alt+Shift+T"); page.wait_for_timeout(700); b = cur()
		page.keyboard.press("Alt+Shift+Digit4"); page.wait_for_timeout(900); c = cur(); shot(page, "shortcut-light")
		print("SHORTCUT cycle", a, b, "digit4", c, "OK" if (a, b, c) == ("galaxy", "galaxy-black", "light") else "FAIL")
		# per-user: choice is saved on the server, survives a reload with browser storage cleared
		page.wait_for_timeout(1500); page.evaluate("localStorage.clear()"); page.reload(wait_until="domcontentloaded"); page.wait_for_selector("#od-topbar .od-ws", state="attached", timeout=60000); page.wait_for_timeout(2000)
		print("THEME PERSIST after reload", cur(), "OK" if cur() == "light" else "FAIL")
		theme(page, "orbit")
		page.keyboard.press("Alt+Shift+Digit1")
	step("keys", keys)

	def cardclick():
		setlang(page, "en"); go("/selling"); page.wait_for_selector("#od-topbar .od-ws", state="attached", timeout=60000); page.wait_for_timeout(2500)
		def find():
			return next((e for e in page.query_selector_all('a[href$="/customer"]') if e.is_visible() and e.bounding_box() and e.bounding_box()["y"] > 50), None)
		el = find()
		if not el:
			page.click("#od-topbar .od-tb-side"); page.wait_for_timeout(1500); el = find()
		el.hover(); page.wait_for_timeout(2500)
		docs = page.query_selector_all("#od-pop .od-doc"); print("CARD DOCS", len(docs), [d.inner_text().split("\n")[0] for d in docs])
		page.hover("#od-pop .od-new"); page.wait_for_timeout(600)
		print("CARD STAYS OPEN on pointer", page.evaluate("document.querySelector('#od-pop').classList.contains('show')"))
		shot(page, "card-new-hover")
		page.click("#od-pop .od-new"); page.wait_for_timeout(3000)
		modal = page.evaluate("!!document.querySelector('.modal.show, .modal.in')")
		shot(page, "card-new-result")
		print("NEW BUTTON ROUTE", page.url, "quick-entry dialog:", modal, "OK" if (modal or ("customer" in page.url and "new" in page.url)) else "FAIL")
		go("/selling"); page.wait_for_timeout(2500)
		el = find()
		if not el:
			page.click("#od-topbar .od-tb-side"); page.wait_for_timeout(1500); el = find()
		el.hover(); page.wait_for_timeout(2500); page.hover("#od-pop .od-doc"); page.wait_for_timeout(300); page.click("#od-pop .od-doc"); page.wait_for_timeout(3000)
		print("DOC CLICK ROUTE", page.url, "OK" if "/customer/" in page.url else "FAIL")
		setlang(page, "ar"); go("/selling"); page.wait_for_selector("#od-topbar .od-ws", state="attached", timeout=60000); page.wait_for_timeout(2500)
		el = find()
		if not el:
			page.click("#od-topbar .od-tb-side"); page.wait_for_timeout(1500); el = find()
		el.hover(); page.wait_for_timeout(2500); shot(page, "card-ar"); setlang(page, "en")
	step("cardclick", cardclick)

	def studio():
		go("/orbit-theme-studio"); page.wait_for_selector(".frappe-control[data-fieldname='preset']", timeout=60000); page.wait_for_timeout(2000)
		page.select_option("[data-fieldname='preset'] select", "Sunset"); page.wait_for_timeout(1500)
		acc = page.evaluate("getComputedStyle(document.documentElement).getPropertyValue('--od-accent')"); print("STUDIO ACCENT AFTER SUNSET", acc.strip())
		shot(page, "theme-studio-sunset")
		page.select_option("[data-fieldname='preset'] select", "Orbit"); page.wait_for_timeout(1000)
	step("studio", studio)

	def chat():
		setlang(page, "en")
		go("/selling"); page.wait_for_selector("#od-chat-btn", state="attached", timeout=60000); page.wait_for_timeout(3000)
		theme(page, "orbit"); page.click("#od-chat-btn"); page.wait_for_timeout(600)
		def ask(q):
			page.fill("#od-chat input", q); page.press("#od-chat input", "Enter"); page.wait_for_timeout(2500)
		ask("How do I create a sales invoice?")
		ask("what is the weather in Cairo")
		bot = page.eval_on_selector_all("#od-chat .od-msg.bot", "e => e.map(x => x.innerText.slice(0, 70))"); print("CHAT EN", bot)
		shot(page, "chatbot-en")
		setlang(page, "ar")
		go("/selling"); page.wait_for_selector("#od-chat-btn", state="attached", timeout=60000); page.wait_for_timeout(3000)
		theme(page, "galaxy"); page.click("#od-chat-btn"); page.wait_for_timeout(600)
		ask("كيف أضيف موظف جديد"); ask("سعر الدولار اليوم")
		bot = page.eval_on_selector_all("#od-chat .od-msg.bot", "e => e.map(x => x.innerText.slice(0, 70))"); print("CHAT AR", bot)
		shot(page, "chatbot-ar")
	step("chatbot", chat)

	def additions():
		setlang(page, "en"); page.wait_for_timeout(7000)
		try:
			page.evaluate("window.OrbitToday && OrbitToday.show()"); page.wait_for_timeout(3000)
			print("TODAY BOARD", page.evaluate("() => { const e = document.querySelector('#od-today .od-td-hello'); return e ? e.textContent : null; }"),
				"TASKS", page.evaluate("document.querySelectorAll('#od-today .od-td-tasks .od-td-row').length"),
				"CARDS", page.evaluate("document.querySelectorAll('#od-today .od-td-card').length"))
			shot(page, "today-board")
			page.evaluate("window.OrbitToday && OrbitToday.hide()")
		except Exception as e: print("today err", e)
		try:
			page.evaluate("window.OrbitPalette && OrbitPalette.open()"); page.wait_for_timeout(800)
			page.fill("#od-palette input", "customer"); page.wait_for_timeout(3000)
			print("PALETTE ITEMS", page.evaluate("document.querySelectorAll('#od-palette .od-pal-item').length"), "VISIBLE", page.evaluate("() => { const p = document.querySelector('#od-palette'); return p && p.style.display !== 'none'; }"))
			shot(page, "palette")
			page.evaluate("window.OrbitPalette && OrbitPalette.close()")
		except Exception as e: print("palette err", e)
		go("/orbit-board"); page.wait_for_timeout(4000)
		try:
			page.fill('input[data-fieldname="dt"]', "Orbit Work Order"); page.wait_for_timeout(1500)
			page.keyboard.press("Escape"); page.wait_for_timeout(400)
			page.evaluate("() => { const b = Array.from(document.querySelectorAll('button')).find(x => x.textContent.trim() === 'Load' || x.textContent.trim() === 'عرض'); if (b) b.click(); }")
			page.wait_for_timeout(3000)
			print("BOARD COLUMNS", page.evaluate("document.querySelectorAll('.od-kb-col').length"), "CARDS", page.evaluate("document.querySelectorAll('.od-kb-card').length"))
			shot(page, "kanban-board")
		except Exception as e: print("board err", e)
		go("/orbit-approvals"); page.wait_for_timeout(3500)
		print("APPROVALS ROWS", page.evaluate("document.querySelectorAll('.od-ap-row').length"))
		shot(page, "approvals")
		go("/orbit-scan"); page.wait_for_timeout(2500)
		print("SCAN BUTTONS", page.evaluate("document.querySelectorAll('.od-sc-mode button').length"))
		print("SCAN BTN CSS", page.evaluate("() => { const b = document.querySelector('.od-sc-mode button'); if (!b) return 'none'; const r = b.getBoundingClientRect(); return ['rect', Math.round(r.x), Math.round(r.y), Math.round(r.width), Math.round(r.height)].join(' '); }"))
		print("CHATTER JS", page.evaluate("!!window.OrbitChatter"))
		shot(page, "scan-count")
		go("/orbit-work-order"); page.wait_for_timeout(3500)
		rows = page.query_selector_all(".list-row-container, .list-row")
		print("WO LIST ROWS", len(rows))
		shot(page, "work-orders")
		try:
			go("/orbit-work-order/WO-00001"); page.wait_for_timeout(6000)
			print("CUR FRM", page.evaluate("() => { try { return (window.cur_frm ? cur_frm.doctype + '/' + cur_frm.docname : 'none'); } catch (e) { return 'err'; } }"))
			print("CH ERR", page.evaluate("() => window.odChErr || 'none'"))
			print("CH MANUAL", page.evaluate("() => { try { const frm = cur_frm; const d = document.createElement('div'); d.className = 'od-probe'; const a = frm.wrapper.get(0).querySelector('.form-footer, .form-dashboard, .layout-main'); (a && a.parentNode ? a.parentNode : frm.wrapper.get(0)).insertBefore(d, a ? a.nextSibling : null); const r = d.getBoundingClientRect(); const out = 'ok anchor=' + (a ? a.className : 'none') + ' y=' + Math.round(r.y); d.remove(); return out; } catch (e) { return 'ERR ' + e.message; } }"))
			print("CHATTER BOX", page.evaluate("!!document.querySelector('.od-chatter')"), "STICKY HEAD", page.evaluate("() => { const e = document.querySelector('.form-page .page-head, .page-head'); return e ? getComputedStyle(e).position : null; }"))
			page.evaluate("() => { const e = document.querySelector('.od-chatter'); if (e) e.scrollIntoView({block: 'center'}); }")
			page.wait_for_timeout(800)
			shot(page, "work-order-form-chatter")
		except Exception as e: print("wo form err", e)
		try:
			go("/orbit-studio/ToDo"); page.wait_for_timeout(5000)
			print("STUDIO ROWS", page.evaluate("document.querySelectorAll('.od-stu-row').length"))
			shot(page, "studio-designer")
			page.evaluate("() => { const b = document.querySelector('.od-stu-addbar'); if (b) b.click(); }")
			page.wait_for_timeout(800)
			shot(page, "studio-add-field")
		except Exception as e: print("studio err", e)
		page.goto(BASE + "/book", wait_until="domcontentloaded"); page.wait_for_timeout(3000)
		try:
			page.select_option("#od-service", "زيارة صيانة"); page.wait_for_timeout(2500)
			print("BOOK SLOTS", page.evaluate("document.querySelectorAll('.od-slot').length"), "FREE", page.evaluate("document.querySelectorAll('.od-slot:not(.off)').length"))
			shot(page, "booking-page")
		except Exception as e: print("book err", e)
		page.goto(BASE + "/app", wait_until="domcontentloaded"); page.wait_for_timeout(5000)
	def mate():
		for dt, name in [("orbit-chat-qa", "mate-qa-list"), ("orbit-chat-reply", "mate-reply-list"), ("orbit-chat-video", "mate-video-list")]:
			go("/" + dt); page.wait_for_timeout(3500)
			print(name.upper(), "ROWS", page.evaluate("document.querySelectorAll('.list-row-container, .list-row').length"))
			shot(page, name)
		go("/orbit-mate-settings"); page.wait_for_timeout(3500)
		print("SETTINGS FORM", page.evaluate("() => { try { return cur_frm ? cur_frm.doctype : 'none'; } catch (e) { return 'err'; } }"))
		shot(page, "mate-settings")
		setlang(page, "ar")
		go("/selling"); page.wait_for_selector("#od-chat-btn", state="attached", timeout=60000); page.wait_for_timeout(3000)
		theme(page, "orbit"); page.click("#od-chat-btn"); page.wait_for_timeout(600)
		def qask(q):
			page.fill("#od-chat input", q); page.press("#od-chat input", "Enter"); page.wait_for_timeout(3000)
		qask("صباح الخير")
		shot(page, "mate-chat-greeting")
		qask("إزاي أعمل عرض سعر لعميل جديد؟")
		shot(page, "mate-chat-custom-qa")
		qask("عايز أعرف أعمل فاتورة مبيعات إزاي")
		bot = page.eval_on_selector_all("#od-chat .od-msg.bot", "e => e.map(x => x.innerText.slice(0, 90))"); print("MATE CHAT", bot)
		shot(page, "mate-chat-video")
	step("mate", mate)
	step("additions", additions)
	b.close()
