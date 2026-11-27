"""Server side of Orbit Desk. Everything respects the caller's permissions.
No guest endpoints, no ignore_permissions, no core overrides."""
import frappe
from frappe import _

THEMES = ("orbit", "galaxy", "galaxy-black", "light", "dark")
DEFAULT_THEME = "orbit"
PREF_KEY = "orbit_desk_theme"

# Statuses that count as "closed" when a doctype has a status field.
CLOSED_WORDS = {
	"closed", "completed", "cancelled", "canceled", "paid", "delivered", "resolved",
	"billed", "received", "stopped", "lost", "expired", "fully billed", "fully paid",
	"to bill and delivered", "done", "converted", "lapsed", "ordered", "partially ordered",
}


def extend_boot(bootinfo):
	user = frappe.session.user
	theme = frappe.defaults.get_user_default(PREF_KEY) if user != "Guest" else None
	bootinfo.orbit_desk = {
		"theme": theme if theme in THEMES else DEFAULT_THEME,
		"lang": frappe.local.lang or "en",
	}


@frappe.whitelist()
def set_theme(theme):
	if theme not in THEMES:
		frappe.throw(_("Unknown theme"))
	frappe.defaults.set_user_default(PREF_KEY, theme)
	return theme


@frappe.whitelist()
def set_language(lang):
	if lang not in ("en", "ar"):
		frappe.throw(_("Unsupported language"))
	# Same field My Settings uses; every user may edit their own.
	frappe.db.set_value("User", frappe.session.user, "language", lang, update_modified=False)
	frappe.clear_cache(user=frappe.session.user)
	return lang


def _resolve_doctype(slug_or_name):
	"""Find a readable DocType from a URL slug or a name. Never trusts the input as a name."""
	key = frappe.scrub(slug_or_name.replace("-", " ")) if slug_or_name else ""
	mapping = frappe.cache.get_value("orbit_desk_slug_map")
	if not mapping:
		mapping = {frappe.scrub(d): d for d in frappe.get_all("DocType", pluck="name", limit_page_length=0)}
		frappe.cache.set_value("orbit_desk_slug_map", mapping, expires_in_sec=3600)
	name = mapping.get(key)
	if name and frappe.has_permission(name, "read"):
		return name
	return None


@frappe.whitelist()
def doctype_hover(slug):
	"""Counts for the hover popup: total, open, closed, drafts, today, last change."""
	doctype = _resolve_doctype(slug)
	if not doctype:
		return {"ok": False}
	meta = frappe.get_meta(doctype)
	if meta.issingle or meta.istable:
		return {"ok": False}

	cache_key = f"orbit_hover::{frappe.session.user}::{doctype}"
	cached = frappe.cache.get_value(cache_key)
	if cached:
		return cached

	total = frappe.get_list(doctype, fields=["count(name) as c"])[0].c
	out = {"ok": True, "doctype": doctype, "label": _(doctype), "total": total, "open": None, "closed": None, "draft": None}

	status_field = meta.get_field("status")
	if status_field and status_field.fieldtype in ("Select", "Data"):
		rows = frappe.get_list(doctype, fields=["status", "count(name) as c"], group_by="status")
		closed = sum(r.c for r in rows if (r.status or "").strip().lower() in CLOSED_WORDS)
		out["closed"], out["open"] = closed, total - closed
		out["by_status"] = [{"status": r.status or "-", "count": r.c} for r in sorted(rows, key=lambda r: -r.c)[:4]]
	elif meta.is_submittable:
		rows = frappe.get_list(doctype, fields=["docstatus", "count(name) as c"], group_by="docstatus")
		by = {r.docstatus: r.c for r in rows}
		out["draft"] = by.get(0, 0)
		out["open"] = by.get(0, 0)
		out["closed"] = by.get(1, 0) + by.get(2, 0)

	if meta.is_submittable and out["draft"] is None:
		out["draft"] = frappe.get_list(doctype, filters={"docstatus": 0}, fields=["count(name) as c"])[0].c

	today = frappe.utils.today()
	out["today"] = frappe.get_list(doctype, filters={"creation": [">=", today]}, fields=["count(name) as c"])[0].c
	last = frappe.get_list(doctype, fields=["modified"], order_by="modified desc", limit_page_length=1)
	out["last_modified"] = str(last[0].modified) if last else None

	frappe.cache.set_value(cache_key, out, expires_in_sec=60)
	return out
