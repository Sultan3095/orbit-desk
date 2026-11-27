import os, sys
from playwright.sync_api import sync_playwright

BASE = "http://127.0.0.1:8000"
OUT = sys.argv[1]; os.makedirs(OUT, exist_ok=True)
EMP = os.environ.get("EMP", "")
THEMES = ["orbit", "galaxy", "galaxy-black", "light", "dark"]

def shot(page, name):
	page.wait_for_timeout(1800)
	page.screenshot(path=f"{OUT}/{name}.png")

with sync_playwright() as p:
	b = p.chromium.launch()
	ctx = b.new_context(viewport={"width": 1400, "height": 850}); page = ctx.new_page()
	page.goto(f"{BASE}/login"); shot(page, "login")
	page.fill("#login_email", "Administrator"); page.fill("#login_password", "admin"); page.click(".btn-login")
	page.wait_for_url("**/app**", timeout=60000)
	for t in THEMES:
		page.goto(f"{BASE}/app/selling"); page.wait_for_selector(".desk-sidebar", timeout=60000)
		page.evaluate("t => document.documentElement.setAttribute('data-orbit-theme', t)", t)
		shot(page, f"home-{t}")
	page.evaluate("document.documentElement.setAttribute('data-orbit-theme','orbit')")
	page.click("#od-theme > button"); shot(page, "theme-menu"); page.keyboard.press("Escape"); page.mouse.click(700, 500)
	page.goto(f"{BASE}/app/crm"); page.wait_for_selector(".desk-sidebar", timeout=60000); page.wait_for_timeout(1500)
	for sel in ['a[href*="/app/lead"]', 'a[href*="/app/customer"]']:
		el = page.query_selector(sel)
		if el:
			el.scroll_into_view_if_needed(); el.hover(); page.wait_for_timeout(1500); shot(page, "hover-doctype"); break
	if EMP:
		page.goto(f"{BASE}/app/employee/{EMP}"); page.wait_for_selector(".od-emp", timeout=60000); shot(page, "employee-overview")
		page.evaluate("document.documentElement.setAttribute('data-orbit-theme','galaxy-black')"); shot(page, "employee-overview-galaxy-black")
	page.evaluate("document.documentElement.setAttribute('data-orbit-theme','galaxy')")
	page.evaluate("frappe.xcall('orbit_desk.api.set_language', {lang: 'ar'})"); page.wait_for_timeout(1500)
	page.goto(f"{BASE}/app/selling"); page.wait_for_selector(".desk-sidebar", timeout=60000)
	page.evaluate("document.documentElement.setAttribute('data-orbit-theme','galaxy')"); shot(page, "arabic-rtl-galaxy")
	page.goto(f"{BASE}/app/crm"); page.wait_for_timeout(1500)
	el = page.query_selector('a[href*="/app/lead"]')
	if el: el.hover(); page.wait_for_timeout(1500); shot(page, "arabic-hover")
	b.close()
