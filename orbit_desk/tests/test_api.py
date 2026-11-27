import unittest

import frappe

from orbit_desk import api


class TestOrbitDeskApi(unittest.TestCase):
	def test_theme_roundtrip(self):
		frappe.set_user("Administrator")
		api.set_theme("galaxy")
		boot = frappe._dict()
		api.extend_boot(boot)
		self.assertEqual(boot.orbit_desk["theme"], "galaxy")
		api.set_theme("orbit")

	def test_rejects_unknown_theme(self):
		with self.assertRaises(frappe.ValidationError):
			api.set_theme("neon")

	def test_hover_counts_user_doctype(self):
		frappe.set_user("Administrator")
		d = api.doctype_hover("user")
		self.assertTrue(d["ok"])
		self.assertGreaterEqual(d["total"], 1)

	def test_hover_unknown_slug(self):
		self.assertFalse(api.doctype_hover("no-such-doctype-xyz")["ok"])

	def test_hover_denied_without_permission(self):
		frappe.set_user("Guest")
		try:
			self.assertFalse(api.doctype_hover("user")["ok"])
		finally:
			frappe.set_user("Administrator")
