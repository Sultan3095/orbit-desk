import json
import unittest

import frappe

from orbit_desk import additions


def make_user(email, first="Od"):
	if not frappe.db.exists("User", email):
		frappe.get_doc({"doctype": "User", "email": email, "first_name": first, "send_welcome_email": 0}).insert(ignore_permissions=True)


class TestSearchPalette(unittest.TestCase):
	def setUp(self):
		frappe.set_user("Administrator")

	def tearDown(self):
		frappe.set_user("Administrator")

	def test_finds_doctype(self):
		r = additions.search_anything("user")
		self.assertIn("User", r["doctypes"])

	def test_finds_document_by_title(self):
		make_user("test_od_search@example.com", "Zebraquest")
		frappe.db.commit()
		r = additions.search_anything("Zebraquest")
		self.assertTrue(any(d["doctype"] == "User" and d["name"] == "test_od_search@example.com" for d in r["documents"]))

	def test_empty_and_guest(self):
		self.assertEqual(additions.search_anything(""), {"workspaces": [], "doctypes": [], "documents": []})
		frappe.set_user("Guest")
		try:
			self.assertEqual(additions.search_anything("user")["doctypes"], [])
		finally:
			frappe.set_user("Administrator")

	def test_respects_permissions(self):
		make_user("test_od_noperms@example.com")
		frappe.db.commit()
		frappe.set_user("test_od_noperms@example.com")
		try:
			r = additions.search_anything("user")
			self.assertNotIn("User", r["doctypes"])
			self.assertEqual(r["documents"], [])
		finally:
			frappe.set_user("Administrator")
