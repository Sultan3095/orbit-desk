"""Server side of the Odoo-style additions (search palette, today board, chatter,
kanban board, approvals). Same rules as api.py: everything respects the caller's
permissions, no core overrides. Nothing in this file sends messages or email."""
import json

import frappe
from frappe import _
from frappe.utils import now_datetime, today

from orbit_desk import api

PINS_KEY = "orbit_today_pins"
MAX_PINS = 8


# ---------- 31: quick search palette (Ctrl+K) ----------

@frappe.whitelist()
def search_anything(q):
	q = (q or "").strip()
	out = {"workspaces": [], "doctypes": [], "documents": []}
	if not q or frappe.session.user == "Guest":
		return out
	ql = q.lower()

	try:
		workspaces = api.get_workspaces()
	except Exception:
		workspaces = []
	for ws in workspaces:
		if ql in (ws.get("title") or "").lower() or ql in (ws.get("name") or "").lower():
			out["workspaces"].append(ws)
		if len(out["workspaces"]) >= 5:
			break

	names = frappe.get_all("DocType", filters={"istable": 0, "issingle": 0}, pluck="name", limit_page_length=0)
	match = [n for n in names if ql in n.lower()]
	match.sort(key=lambda n: (not n.lower().startswith(ql), len(n)))
	readable = []
	for n in match:
		if frappe.has_permission(n, "read"):
			readable.append(n)
		if len(readable) >= 6:
			break
	out["doctypes"] = readable

	targets = readable[:3]
	if not targets:
		# Nothing matched a screen or type: still try the documents people look for most.
		for dt in ("ToDo", "Note", "Contact", "User", "Event", "File"):
			if frappe.db.exists("DocType", dt) and frappe.has_permission(dt, "read"):
				targets.append(dt)
	for dt in targets[:5]:
		meta = frappe.get_meta(dt)
		cols = meta.get_valid_columns()
		tf = meta.title_field if meta.title_field and meta.title_field in cols and meta.title_field != "name" else None
		fields = ["name", "modified"] + ([tf] if tf else [])
		or_filters = {}
		for col in dict.fromkeys(["name", tf, "full_name", "title", "subject", "description"]):
			if col and col in cols:
				or_filters[col] = ["like", f"%{q}%"]
		try:
			rows = frappe.get_list(dt, fields=fields, or_filters=or_filters, order_by="modified desc", limit_page_length=5)
		except Exception:
			continue
		for r in rows:
			out["documents"].append({"doctype": dt, "name": r.get("name"), "title": (r.get(tf) if tf else None) or r.get("name"), "modified": str(r.get("modified"))})
		if len(out["documents"]) >= 10:
			break
	out["documents"] = out["documents"][:10]
	return out


# ---------- 33: Today board ----------

def _pins():
	raw = frappe.defaults.get_user_default(PINS_KEY)
	try:
		pins = json.loads(raw) if raw else []
	except Exception:
		pins = []
	return [p for p in pins if isinstance(p, str)][:MAX_PINS]


@frappe.whitelist()
def set_today_pins(pins):
	if isinstance(pins, str):
		try:
			pins = json.loads(pins)
		except Exception:
			pins = []
	clean = []
	for p in (pins or []):
		dt = api._resolve_doctype(p)
		if dt and dt not in clean:
			clean.append(dt)
	clean = clean[:MAX_PINS]
	frappe.defaults.set_user_default(PINS_KEY, json.dumps(clean))
	return clean


@frappe.whitelist()
def today_board():
	user = frappe.session.user
	if user == "Guest":
		frappe.throw(_("Not permitted"), frappe.PermissionError)
	day = today()
	todos = frappe.get_list("ToDo", filters={"allocated_to": user, "status": "Open"},
		fields=["name", "description", "reference_type", "reference_name", "date"], order_by="date asc, modified desc", limit_page_length=200)
	events = []
	if frappe.db.exists("DocType", "Event") and frappe.has_permission("Event", "read"):
		try:
			events = frappe.get_list("Event", filters={"starts_on": ["between", [day + " 00:00:00", day + " 23:59:59"]]},
				fields=["name", "subject", "starts_on"], order_by="starts_on asc", limit_page_length=6)
		except Exception:
			events = []
	cards = []
	for dt in _pins():
		try:
			h = api.doctype_hover(dt)
		except Exception:
			continue
		if h.get("ok"):
			cards.append({"doctype": h["doctype"], "label": h["label"], "today": h.get("today"), "open": h.get("open"), "total": h.get("total")})
	now = now_datetime()
	full = frappe.utils.get_fullname(user) or user
	return {
		"name": full.split(" ")[0],
		"full_name": full,
		"hour": now.hour,
		"now": str(now),
		"date": day,
		"todos_open": len(todos),
		"todos": [{"name": t.name, "description": frappe.utils.strip_html(t.description or "")[:160], "ref": (t.reference_type or "") + (" / " + t.reference_name if t.reference_name else ""), "date": str(t.date or "")} for t in todos[:6]],
		"events": [{"name": e.name, "subject": e.subject, "starts_on": str(e.starts_on)} for e in events],
		"cards": cards,
		"can_search": True,
	}


# ---------- 34: chatter (follow box under each document) ----------

def _check_doc(doctype, name):
	if frappe.session.user == "Guest" or not frappe.has_permission(doctype, "read", name):
		frappe.throw(_("Not permitted"), frappe.PermissionError)
	if not frappe.db.exists(doctype, name):
		frappe.throw(_("Not found"), frappe.DoesNotExistError)


@frappe.whitelist()
def chatter_list(doctype, name):
	_check_doc(doctype, name)
	rows = frappe.get_list("Comment",
		filters={"reference_doctype": doctype, "reference_name": name, "comment_type": ["in", ("Comment", "Info", "Workflow")]},
		fields=["name", "comment_by", "comment_email", "content", "comment_type", "creation"],
		order_by="creation desc", limit_page_length=50)
	return {"comments": [{"name": r.name, "by": r.comment_by or r.comment_email, "text": r.content, "type": r.comment_type, "at": str(r.creation)} for r in rows]}


@frappe.whitelist()
def chatter_post(doctype, name, text):
	_check_doc(doctype, name)
	text = (text or "").strip()
	if not text:
		frappe.throw(_("Empty message"))
	text = text[:5000]
	c = frappe.get_doc({
		"doctype": "Comment", "comment_type": "Comment",
		"reference_doctype": doctype, "reference_name": name,
		"content": frappe.utils.escape_html(text).replace("\n", "<br>"),
	})
	# The read check above is the gate, mirroring how the desk timeline posts comments.
	c.insert(ignore_permissions=True)
	return {"ok": True, "name": c.name}


# ---------- 36: kanban board with drag and drop ----------

def _status_field(meta):
	f = meta.get_field("status")
	if f and f.fieldtype in ("Select", "Data"):
		return f
	return None


@frappe.whitelist()
def board_columns(doctype):
	dt = api._resolve_doctype(doctype)
	if not dt:
		frappe.throw(_("Not permitted"), frappe.PermissionError)
	meta = frappe.get_meta(dt)
	if meta.issingle or meta.istable:
		frappe.throw(_("Not a list"))
	f = _status_field(meta)
	if not f:
		frappe.throw(_("This document type has no status field"))
	options = [o.strip() for o in (f.options or "").split("\n") if o.strip()] if f.fieldtype == "Select" else []
	cols = meta.get_valid_columns()
	tf = meta.title_field if meta.title_field and meta.title_field in cols and meta.title_field != "name" else None
	fields = ["name", "status", "modified"] + ([tf] if tf else [])
	rows = frappe.get_list(dt, fields=fields, order_by="modified desc", limit_page_length=300)
	buckets = {o: [] for o in options}
	for r in rows:
		st = (r.get("status") or "").strip() or "-"
		buckets.setdefault(st, [])
		if len(buckets[st]) < 60:
			buckets[st].append({"name": r.get("name"), "title": (r.get(tf) if tf else None) or r.get("name"), "modified": str(r.get("modified"))})
	ordered = list(options) + [k for k in buckets if k not in options]
	return {"doctype": dt, "options": options, "can_write": bool(frappe.has_permission(dt, "write")),
		"columns": [{"status": k, "cards": buckets[k]} for k in ordered]}


@frappe.whitelist()
def board_move(doctype, name, value):
	dt = api._resolve_doctype(doctype)
	if not dt or not frappe.has_permission(dt, "write", name):
		frappe.throw(_("Not permitted"), frappe.PermissionError)
	meta = frappe.get_meta(dt)
	f = _status_field(meta)
	if not f:
		frappe.throw(_("This document type has no status field"))
	value = (value or "").strip()
	if f.fieldtype == "Select":
		options = [o.strip() for o in (f.options or "").split("\n") if o.strip()]
		if value not in options:
			frappe.throw(_("Unknown status"))
	doc = frappe.get_doc(dt, name)
	if doc.get("docstatus") not in (0, None) and doc.docstatus != 0:
		frappe.throw(_("Submitted documents cannot move"))
	doc.set("status", value)
	doc.save()
	return {"ok": True, "name": doc.name, "status": doc.get("status")}


# ---------- 38: approvals inbox ----------

def _workflow(doctype):
	name = frappe.db.get_value("Workflow", {"document_type": doctype, "is_active": 1}, "name")
	return frappe.get_doc("Workflow", name) if name else None


@frappe.whitelist()
def approvals_list():
	user = frappe.session.user
	if user == "Guest":
		frappe.throw(_("Not permitted"), frappe.PermissionError)
	todos = frappe.get_list("ToDo",
		filters={"allocated_to": user, "status": "Open", "reference_type": ["is", "set"]},
		fields=["name", "reference_type", "reference_name", "description", "date", "modified"],
		order_by="modified desc", limit_page_length=100)
	out = []
	for td in todos:
		dt, dn = td.reference_type, td.reference_name
		if not dt or not dn:
			continue
		try:
			if not frappe.has_permission(dt, "read", dn):
				continue
		except Exception:
			continue
		item = {"todo": td.name, "doctype": dt, "name": dn,
			"description": frappe.utils.strip_html(td.description or "")[:200], "date": str(td.date or ""), "actions": [], "state": None}
		wf = _workflow(dt)
		if wf:
			try:
				from frappe.model.workflow import get_transitions
				doc = frappe.get_doc(dt, dn)
				item["state"] = doc.get(wf.workflow_state_field or "workflow_state")
				item["actions"] = [t.action for t in get_transitions(doc)]
			except Exception:
				item["actions"] = []
		out.append(item)
	return {"items": out}


def _close_my_todos(doctype, name):
	for t in frappe.get_all("ToDo", filters={"reference_type": doctype, "reference_name": name, "status": "Open"}, pluck="name"):
		frappe.db.set_value("ToDo", t, "status", "Closed")


@frappe.whitelist()
def approvals_decide(todo, action=None):
	td = frappe.get_doc("ToDo", todo)
	if td.allocated_to != frappe.session.user and "System Manager" not in frappe.get_roles():
		frappe.throw(_("Not permitted"), frappe.PermissionError)
	if td.status != "Open":
		frappe.throw(_("Already closed"))
	dt, dn = td.reference_type, td.reference_name
	if not dt or not dn or not frappe.db.exists(dt, dn):
		frappe.throw(_("Nothing to approve"))
	wf = _workflow(dt)
	if wf:
		if not action:
			frappe.throw(_("Pick an action"))
		doc = frappe.get_doc(dt, dn)
		from frappe.model.workflow import apply_workflow
		doc = apply_workflow(doc, action)
		_close_my_todos(dt, dn)
		return {"ok": True, "state": doc.get(wf.workflow_state_field or "workflow_state"), "docstatus": doc.docstatus}
	td.status = "Closed"
	td.save(ignore_permissions=True)
	return {"ok": True, "state": "Done"}


# ---------- 42: work orders for technicians ----------

@frappe.whitelist()
def work_order_set_status(name, status, note=None):
	"""Technicians move their own work orders; managers move any."""
	doc = frappe.get_doc("Orbit Work Order", name)
	user = frappe.session.user
	if doc.technician != user and "System Manager" not in frappe.get_roles():
		frappe.throw(_("Not permitted"), frappe.PermissionError)
	if status not in ("New", "In Progress", "Done", "Cancelled"):
		frappe.throw(_("Unknown status"))
	doc.status = status
	if note:
		doc.completion_note = note
	# The technician/manager check above is the gate; the DocType itself is read-only for non-managers.
	doc.save(ignore_permissions=True)
	return {"ok": True, "name": doc.name, "status": doc.status}
