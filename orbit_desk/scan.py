"""Item 44: warehouse barcode scanning (stock count + delivery confirmation).
Needs ERPNext (Item, Bin, Stock Reconciliation, Delivery Note). Every endpoint
fails cleanly when those are missing, so the app still installs on plain Frappe."""
import json

import frappe
from frappe import _


def _need_erpnext():
	if not (frappe.db.exists("DocType", "Item") and frappe.db.exists("DocType", "Stock Reconciliation")):
		frappe.throw(_("This feature needs ERPNext installed"))


def _item_for_barcode(barcode):
	barcode = (barcode or "").strip()
	if not barcode:
		frappe.throw(_("Empty barcode"))
	item = frappe.db.get_value("Item Barcode", {"barcode": barcode}, "parent")
	if not item and frappe.db.exists("Item", barcode):
		item = barcode
	return item


@frappe.whitelist()
def scan_lookup(barcode):
	_need_erpnext()
	if not frappe.has_permission("Item", "read"):
		frappe.throw(_("Not permitted"), frappe.PermissionError)
	item = _item_for_barcode(barcode)
	if not item:
		return {"ok": False}
	doc = frappe.get_doc("Item", item)
	stock = []
	try:
		stock = frappe.get_all("Bin", filters={"item_code": item}, fields=["warehouse", "actual_qty"], order_by="actual_qty desc", limit_page_length=20)
	except Exception:
		stock = []
	return {"ok": True, "item_code": item, "item_name": doc.item_name, "stock_uom": doc.stock_uom,
		"barcode": barcode, "stock": [{"warehouse": b.warehouse, "qty": b.actual_qty} for b in stock]}


@frappe.whitelist()
def count_create(warehouse, lines):
	"""Draft a Stock Reconciliation from scanned lines: [{barcode, qty}, ...]. Saved as draft, never submitted here."""
	_need_erpnext()
	if not frappe.has_permission("Stock Reconciliation", "create"):
		frappe.throw(_("Not permitted"), frappe.PermissionError)
	if not warehouse or not frappe.db.exists("Warehouse", warehouse):
		frappe.throw(_("Pick a warehouse"))
	if isinstance(lines, str):
		lines = json.loads(lines)
	if not lines:
		frappe.throw(_("Scan at least one item"))
	company = frappe.db.get_value("Warehouse", warehouse, "company") or frappe.defaults.get_global_default("company")
	items, seen = [], set()
	for ln in lines[:200]:
		item = _item_for_barcode(ln.get("barcode"))
		if not item:
			frappe.throw(_("Unknown barcode") + ": " + str(ln.get("barcode"))[:40])
		if item in seen:
			continue
		seen.add(item)
		qty = float(ln.get("qty") or 0)
		if qty < 0:
			frappe.throw(_("Quantity cannot be negative"))
		items.append({"item_code": item, "warehouse": warehouse, "qty": qty})
	sr = frappe.get_doc({"doctype": "Stock Reconciliation", "purpose": "Stock Reconciliation", "company": company, "items": items})
	sr.insert()
	return {"name": sr.name, "items": len(items)}


@frappe.whitelist()
def delivery_note_info(name):
	_need_erpnext()
	if not frappe.has_permission("Delivery Note", "read", name):
		frappe.throw(_("Not permitted"), frappe.PermissionError)
	doc = frappe.get_doc("Delivery Note", name)
	return {"name": doc.name, "customer": doc.customer, "status": doc.status, "docstatus": doc.docstatus,
		"items": [{"item_code": i.item_code, "item_name": i.item_name, "qty": i.qty, "uom": i.uom, "barcode": frappe.db.get_value("Item Barcode", {"parent": i.item_code}, "barcode")} for i in doc.items]}


@frappe.whitelist()
def delivery_submit(name):
	"""Confirm delivery: submit the Delivery Note after the warehouse scanned its items."""
	_need_erpnext()
	if not frappe.has_permission("Delivery Note", "submit", name):
		frappe.throw(_("Not permitted"), frappe.PermissionError)
	doc = frappe.get_doc("Delivery Note", name)
	if doc.docstatus != 0:
		frappe.throw(_("Already submitted"))
	doc.submit()
	return {"name": doc.name, "docstatus": doc.docstatus}
