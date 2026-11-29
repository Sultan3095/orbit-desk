# Item 37: backend for Orbit Studio (no-code form tweaks). Everything here uses
# Frappe's own Custom Field + Property Setter machinery, so added fields and the
# saved order behave exactly like Customize Form changes.
import json

import frappe
from frappe import _

ALLOWED_TYPES = (
	"Data", "Text", "Small Text", "Select", "Link", "Date", "Datetime", "Time",
	"Int", "Float", "Currency", "Percent", "Check", "Attach", "Rating",
)
BREAK_TYPES = ("Section Break", "Column Break", "Tab Break", "HTML", "Heading", "Button")


def _guard():
	frappe.only_for("System Manager")


@frappe.whitelist()
def get_fields(doctype):
	_guard()
	meta = frappe.get_meta(doctype)
	custom = set(frappe.get_all("Custom Field", filters={"dt": doctype}, pluck="fieldname"))
	out = []
	for f in meta.get("fields"):
		if f.fieldtype in BREAK_TYPES:
			out.append({"fieldname": f.fieldname, "label": f.label or f.fieldtype, "fieldtype": f.fieldtype, "reqd": 0, "is_custom": 0, "is_break": 1})
			continue
		out.append({
			"fieldname": f.fieldname,
			"label": f.label or f.fieldname,
			"fieldtype": f.fieldtype,
			"reqd": int(f.reqd or 0),
			"is_custom": 1 if f.fieldname in custom else 0,
			"is_break": 0,
		})
	return {"fields": out}


@frappe.whitelist()
def add_field(doctype, label, fieldtype, options="", reqd=0):
	_guard()
	if fieldtype not in ALLOWED_TYPES:
		frappe.throw(_("Field type {0} is not supported here").format(fieldtype))
	if not frappe.db.exists("DocType", doctype):
		frappe.throw(_("Unknown form {0}").format(doctype))
	fieldname = frappe.scrub(label).strip("_")[:130] or "custom_field"
	base, n = fieldname, 2
	while frappe.db.exists("Custom Field", {"dt": doctype, "fieldname": fieldname}):
		fieldname = "%s_%s" % (base, n)
		n += 1
	doc = frappe.get_doc({
		"doctype": "Custom Field",
		"dt": doctype,
		"label": label,
		"fieldname": fieldname,
		"fieldtype": fieldtype,
		"options": options or None,
		"reqd": int(reqd or 0),
	}).insert(ignore_permissions=True)
	frappe.clear_cache(doctype=doctype)
	return {"fieldname": doc.fieldname}


@frappe.whitelist()
def set_field_order(doctype, order):
	_guard()
	order = json.loads(order) if isinstance(order, str) else order
	if not isinstance(order, list) or not all(isinstance(x, str) for x in order):
		frappe.throw(_("Bad order payload"))
	args = {
		"doctype": doctype,
		"doctype_or_field": "DocType",
		"property": "field_order",
		"value": json.dumps(order),
		"property_type": "Small Text",
	}
	existing = frappe.db.get_value(
		"Property Setter",
		{"doc_type": doctype, "doctype_or_field": "DocType", "property": "field_order"},
		"name",
	)
	if existing:
		ps = frappe.get_doc("Property Setter", existing)
		ps.value = args["value"]
		ps.save(ignore_permissions=True)
	else:
		frappe.make_property_setter(args, validate_fields_for_doctype=False)
	frappe.clear_cache(doctype=doctype)
	return {"ok": True}


@frappe.whitelist()
def delete_field(doctype, fieldname):
	_guard()
	name = frappe.db.get_value("Custom Field", {"dt": doctype, "fieldname": fieldname}, "name")
	if not name:
		frappe.throw(_("Only fields added as custom fields can be removed here"))
	frappe.delete_doc("Custom Field", name, ignore_permissions=True)
	frappe.clear_cache(doctype=doctype)
	return {"ok": True}
