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

	# One permission-aware query, counted in Python. Works on v15 and v16 (v16 refuses SQL functions in fields).
	cap = 10001
	has_status = bool(meta.get_field("status")) and meta.get_field("status").fieldtype in ("Select", "Data")
	fields = ["name", "docstatus", "creation", "modified"] + (["status"] if has_status else [])
	rows = frappe.get_list(doctype, fields=fields, order_by="modified desc", limit_page_length=cap)
	total = len(rows)
	out = {"ok": True, "doctype": doctype, "label": _(doctype), "total": total, "capped": total >= cap, "open": None, "closed": None, "draft": None}

	if has_status:
		from collections import Counter

		counts = Counter((r.get("status") or "").strip() for r in rows)
		closed = sum(c for st, c in counts.items() if st.lower() in CLOSED_WORDS)
		out["closed"], out["open"] = closed, total - closed
		out["by_status"] = [{"status": st or "-", "count": c} for st, c in counts.most_common(4)]
	elif meta.is_submittable:
		out["draft"] = sum(1 for r in rows if r.get("docstatus") == 0)
		out["open"] = out["draft"]
		out["closed"] = total - out["draft"]
	if meta.is_submittable and out["draft"] is None:
		out["draft"] = sum(1 for r in rows if r.get("docstatus") == 0)

	today = frappe.utils.today()
	out["today"] = sum(1 for r in rows if str(r.get("creation") or "") >= today)
	out["last_modified"] = str(rows[0].modified) if rows else None

	frappe.cache.set_value(cache_key, out, expires_in_sec=60)
	return out
