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

RECENT_COUNT = 5


def extend_boot(bootinfo):
	user = frappe.session.user
	theme = frappe.defaults.get_user_default(PREF_KEY) if user != "Guest" else None
	studio = _studio()
	bootinfo.orbit_desk = {
		"theme": theme if theme in THEMES else (studio.get("base_theme") if studio.get("base_theme") in THEMES else DEFAULT_THEME),
		"lang": frappe.local.lang or "en",
		"studio": studio,
	}


STUDIO_FIELDS = ("base_theme", "accent_color", "background_color", "radius", "density", "font", "animations", "topbar_style", "show_sidebar")


def _studio():
	"""Saved Theme Studio values, safe for every user to read (colors, sizes, switches only)."""
	try:
		vals = frappe.db.get_singles_dict("Orbit Theme Studio") or {}
	except Exception:
		vals = {}
	out = {k: vals.get(k) for k in STUDIO_FIELDS}
	out["animations"] = 0 if str(vals.get("animations", "1")) in ("0", "") else 1
	out["show_sidebar"] = 1 if str(vals.get("show_sidebar", "0")) in ("1",) else 0
	out["topbar_style"] = vals.get("topbar_style") or "Odoo"
	return out


@frappe.whitelist()
def get_presets():
	from orbit_desk.presets import PRESETS
	return PRESETS


@frappe.whitelist()
def get_workspaces():
	"""Workspaces the current user may open, in sidebar order. Permission filtering is Frappe's own."""
	pages = []
	try:
		from frappe.desk.desktop import get_workspace_sidebar_items
		pages = (get_workspace_sidebar_items() or {}).get("pages") or []
	except Exception:
		pages = []
	if not pages:
		pages = frappe.get_list("Workspace", filters={"public": 1, "is_hidden": 0}, fields=["name", "title", "label", "module", "parent_page", "sequence_id"], order_by="sequence_id asc, name asc", limit_page_length=200)
	out = []
	for p in pages:
		if p.get("is_hidden") or p.get("parent_page"):
			continue
		out.append({"name": p.get("name"), "title": p.get("title") or p.get("label") or p.get("name")})
	return out


def _link_ok(link_type, link_to):
	try:
		if link_type == "DocType":
			return frappe.has_permission(link_to, "read")
		if link_type == "Report":
			return frappe.has_permission("Report", "read", link_to)
		if link_type == "Page":
			return frappe.has_permission("Page", "read", link_to)
		if link_type == "Dashboard":
			return frappe.has_permission("Dashboard", "read", link_to)
	except Exception:
		return False
	return bool(link_to)


@frappe.whitelist()
def get_workspace_items(name):
	"""Items for the hover menu: the workspace shortcuts first, then its link cards. Only what the user may read."""
	if not frappe.has_permission("Workspace", "read", name):
		return []
	doc = frappe.get_doc("Workspace", name)
	items, seen = [], set()

	def add(label, link_type, link_to, group, doc_view=None):
		k = (link_type, link_to)
		if not link_to or k in seen or len(items) >= 60:
			return
		if not _link_ok(link_type, link_to):
			return
		seen.add(k)
		items.append({"label": label or link_to, "type": link_type, "to": link_to, "group": group, "view": doc_view or ""})

	for sc in (doc.get("shortcuts") or []):
		add(sc.label, sc.type, sc.link_to, "", sc.doc_view)
	group = ""
	for ln in (doc.get("links") or []):
		if ln.type == "Card Break":
			group = ln.label or ""
		elif ln.type == "Link":
			add(ln.label, ln.link_type, ln.link_to, group)
	return items


@frappe.whitelist()
def set_theme(theme):
	if theme not in THEMES:
		frappe.throw(_("Unknown theme"))
	frappe.defaults.set_user_default(PREF_KEY, theme)
	return theme


@frappe.whitelist()
def reset_theme():
	"""Drop this user's own choice; they follow the site default (Theme Studio base theme) again."""
	frappe.defaults.clear_user_default(PREF_KEY)
	studio = _studio()
	return studio.get("base_theme") if studio.get("base_theme") in THEMES else DEFAULT_THEME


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
	def squash(x):
		return "".join(ch for ch in str(x).lower() if ch.isalnum())
	key = squash(slug_or_name) if slug_or_name else ""
	mapping = frappe.cache.get_value("orbit_desk_slug_map")
	if not mapping:
		mapping = {squash(d): d for d in frappe.get_all("DocType", pluck="name", limit_page_length=0)}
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

	cache_key = f"orbit_hover::{frappe.session.user}::{frappe.local.lang}::{doctype}"
	cached = frappe.cache.get_value(cache_key)
	if cached:
		return cached

	# One permission-aware query, counted in Python. Works on v15 and v16 (v16 refuses SQL functions in fields).
	cap = 10001
	has_status = bool(meta.get_field("status")) and meta.get_field("status").fieldtype in ("Select", "Data")
	title_field = meta.title_field if meta.title_field and meta.title_field in meta.get_valid_columns() else None
	fields = ["name", "docstatus", "creation", "modified"] + (["status"] if has_status else []) + ([title_field] if title_field and title_field != "name" else [])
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
	# Latest documents for the card (5), plus whether this user may create a new one.
	out["recent"] = [
		{"name": r.get("name"), "title": (r.get(title_field) if title_field else None) or r.get("name"), "modified": str(r.get("modified")), "status": r.get("status") if has_status else None}
		for r in rows[:RECENT_COUNT]
	]
	out["can_create"] = bool(frappe.has_permission(doctype, "create"))

	frappe.cache.set_value(cache_key, out, expires_in_sec=60)
	return out
