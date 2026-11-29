# Item 37: Studio backend tests. Each test cleans up what it creates so a site
# is left untouched.
import json

import frappe
from frappe.tests.utils import FrappeTestCase

from orbit_desk import studio

DT = "ToDo"
LABEL = "Studio Temp Field"


def _cleanup():
	name = frappe.db.get_value("Custom Field", {"dt": DT, "label": LABEL}, "name")
	if name:
		frappe.delete_doc("Custom Field", name, ignore_permissions=True)
	ps = frappe.db.get_value(
		"Property Setter",
		{"doc_type": DT, "doctype_or_field": "DocType", "property": "field_order"},
		"name",
	)
	if ps:
		frappe.delete_doc("Property Setter", ps, ignore_permissions=True)
	frappe.clear_cache(doctype=DT)


class TestStudio(FrappeTestCase):
	def tearDown(self):
		_cleanup()

	def test_add_get_delete_field(self):
		_cleanup()
		r = studio.add_field(DT, LABEL, "Data")
		self.assertTrue(r["fieldname"])
		fields = studio.get_fields(DT)["fields"]
		match = [f for f in fields if f["label"] == LABEL]
		self.assertEqual(len(match), 1)
		self.assertEqual(match[0]["is_custom"], 1)
		studio.delete_field(DT, r["fieldname"])
		fields = studio.get_fields(DT)["fields"]
		self.assertFalse([f for f in fields if f["label"] == LABEL])

	def test_add_field_rejects_bad_type(self):
		self.assertRaises(frappe.ValidationError, studio.add_field, DT, LABEL, "NotAType")

	def test_delete_standard_field_refused(self):
		self.assertRaises(frappe.ValidationError, studio.delete_field, DT, "status")

	def test_set_field_order(self):
		_cleanup()
		before = [f["fieldname"] for f in studio.get_fields(DT)["fields"] if not f.get("is_break")]
		self.assertTrue(len(before) >= 2)
		order = [before[1], before[0]] + before[2:]
		studio.set_field_order(DT, json.dumps(order))
		frappe.clear_cache(doctype=DT)
		after = [f["fieldname"] for f in studio.get_fields(DT)["fields"] if not f.get("is_break")]
		self.assertEqual(after[0], order[0])
		self.assertEqual(after[1], order[1])
