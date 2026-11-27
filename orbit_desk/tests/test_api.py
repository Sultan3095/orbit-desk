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


class TestDocsChat(unittest.TestCase):
	def test_finds_english_doc(self):
		from orbit_desk import chat
		r = chat.ask("How do I create a sales invoice?")
		self.assertTrue(r["found"]); self.assertIn("Sales Invoice", r["title"])

	def test_finds_arabic_question(self):
		from orbit_desk import chat
		r = chat.ask("كيف أضيف موظف جديد")
		self.assertTrue(r["found"]); self.assertIn("Employee", r["title"])

	def test_not_found_is_plain(self):
		from orbit_desk import chat
		self.assertFalse(chat.ask("what is the weather in Cairo")["found"])
		r = chat.ask("سعر الدولار اليوم")
		self.assertFalse(r["found"]); self.assertIn("لم أجد", r["answer"])
