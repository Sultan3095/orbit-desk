"""Item 43: marketing campaigns. This version SIMULATES ONLY: it renders the message
per recipient and writes a log on the campaign. It never sends email or WhatsApp,
and no sending function exists here on purpose."""
import frappe
from frappe import _
from frappe.utils import now_datetime


def _get(name, perm="read"):
	if frappe.session.user == "Guest" or not frappe.has_permission("Orbit Campaign", perm, name):
		frappe.throw(_("Not permitted"), frappe.PermissionError)
	return frappe.get_doc("Orbit Campaign", name)


def _render(template, name, company):
	return (template or "").replace("{name}", name or "").replace("{company}", company or "")


def _resolve_recipients(doc):
	recips, seen = [], set()

	def add(ident, name, company):
		ident = (ident or "").strip()
		if ident and ident not in seen:
			seen.add(ident)
			recips.append({"id": ident, "name": name or "", "company": company or ""})

	if doc.segment == "All Contacts":
		emails, phones = {}, {}
		for r in frappe.get_all("Contact Email", fields=["parent", "email_id"]):
			emails.setdefault(r.parent, r.email_id)
		for r in frappe.get_all("Contact Phone", fields=["parent", "phone"]):
			phones.setdefault(r.parent, r.phone)
		for c in frappe.get_all("Contact", fields=["name", "first_name", "last_name", "company_name"], limit_page_length=5000):
			ident = emails.get(c.name) if doc.channel == "Email" else phones.get(c.name)
			add(ident, " ".join(x for x in [c.first_name, c.last_name] if x), c.company_name)
	else:
		for r in (doc.recipients or []):
			add(r.identifier, r.display_name, "")
	return recips


@frappe.whitelist()
def campaign_preview(name):
	doc = _get(name)
	recips = _resolve_recipients(doc)
	return {"count": len(recips), "sample": [
		{"to": r["id"], "subject": _render(doc.subject, r["name"], r["company"]), "message": _render(doc.message, r["name"], r["company"])}
		for r in recips[:3]]}


@frappe.whitelist()
def campaign_simulate(name):
	"""Render for every recipient and log it. Sends nothing, to anyone, ever."""
	doc = _get(name, "write")
	recips = _resolve_recipients(doc)
	if not recips:
		frappe.throw(_("No recipients"))
	doc.set("simulate_log", [])
	for r in recips:
		doc.append("simulate_log", {"at": str(now_datetime()), "identifier": r["id"],
			"preview": _render(doc.message, r["name"], r["company"])[:200]})
	doc.total_simulated = len(recips)
	doc.last_simulated = now_datetime()
	doc.save()
	return {"simulated": len(recips)}
