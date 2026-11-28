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

	def test_hover_has_five_recent_and_create_flag(self):
		frappe.set_user("Administrator")
		d = api.doctype_hover("user")
		self.assertTrue(1 <= len(d["recent"]) <= 5)
		self.assertTrue(all(r["name"] and r["title"] for r in d["recent"]))
		self.assertTrue(d["can_create"])

	def test_theme_is_per_user_and_resettable(self):
		for u in ("test_od_a@example.com", "test_od_b@example.com"):
			if not frappe.db.exists("User", u):
				frappe.get_doc({"doctype": "User", "email": u, "first_name": "Od", "send_welcome_email": 0}).insert(ignore_permissions=True)
		try:
			frappe.set_user("test_od_a@example.com"); api.set_theme("light")
			frappe.set_user("test_od_b@example.com"); api.set_theme("galaxy")
			b = frappe._dict(); frappe.set_user("test_od_a@example.com"); api.extend_boot(b); self.assertEqual(b["orbit_desk"]["theme"], "light")
			b = frappe._dict(); frappe.set_user("test_od_b@example.com"); api.extend_boot(b); self.assertEqual(b["orbit_desk"]["theme"], "galaxy")
			default = api.reset_theme()
			b = frappe._dict(); api.extend_boot(b); self.assertEqual(b["orbit_desk"]["theme"], default)
			b = frappe._dict(); frappe.set_user("test_od_a@example.com"); api.extend_boot(b); self.assertEqual(b["orbit_desk"]["theme"], "light")
		finally:
			frappe.set_user("Administrator")

	def test_hover_unknown_slug(self):
		self.assertFalse(api.doctype_hover("no-such-doctype-xyz")["ok"])

	def test_hover_denied_without_permission(self):
		frappe.set_user("Guest")
		try:
			self.assertFalse(api.doctype_hover("user")["ok"])
		finally:
			frappe.set_user("Administrator")


def chat_file():
	from orbit_desk import chat
	return chat.__file__


class TestDocsChat(unittest.TestCase):
	def test_finds_english_doc(self):
		from orbit_desk import chat
		r = chat.ask("How do I create a sales invoice?")
		self.assertTrue(r["found"]); self.assertIn("Sales Invoice", r["title"])

	def test_finds_arabic_question(self):
		from orbit_desk import chat
		r = chat.ask("كيف أضيف موظف جديد")
		self.assertTrue(r["found"]); self.assertIn("Employee", r["title"])

	def test_arabic_question_gets_arabic_passage(self):
		import re
		from orbit_desk import chat
		r = chat.ask("كيف أضيف موظف جديد")
		self.assertTrue(r["found"]); self.assertTrue(r.get("translated"))
		body = r["answer"].split("\n", 1)[1]
		self.assertGreater(len(re.findall("[\u0600-\u06ff]", body)), 40)
		self.assertIn("ترجمة آلية", r["answer"])
		self.assertTrue(r["sources"][0]["url"].startswith("https://docs.erpnext.com"))

	def test_english_question_stays_english(self):
		from orbit_desk import chat
		r = chat.ask("How do I create a sales invoice?")
		self.assertFalse(r.get("translated")); self.assertTrue(r["answer"].startswith("From the official documentation"))

	def test_arabic_coverage_complete(self):
		import json, os
		d = os.path.join(os.path.dirname(chat_file()), "docs_index")
		en = json.load(open(os.path.join(d, "en.json"), encoding="utf-8")); ar = json.load(open(os.path.join(d, "ar.json"), encoding="utf-8"))
		self.assertEqual(len(ar), len(en))

	def test_not_found_is_plain(self):
		from orbit_desk import chat
		self.assertFalse(chat.ask("what is the weather in Cairo")["found"])
		r = chat.ask("سعر الدولار اليوم")
		self.assertFalse(r["found"]); self.assertIn("لم أجد", r["answer"])


class TestStudioAndNav(unittest.TestCase):
	def test_boot_has_studio(self):
		frappe.set_user("Administrator")
		boot = frappe._dict(); api.extend_boot(boot)
		self.assertIn("studio", boot.orbit_desk)
		self.assertEqual(boot.orbit_desk["studio"]["topbar_style"] in ("Odoo", "Classic"), True)

	def test_presets_valid(self):
		from orbit_desk.presets import PRESETS
		for name, p in PRESETS.items():
			self.assertIn(p["base"], api.THEMES, name)
			self.assertRegex(p["accent"], r"^#[0-9a-fA-F]{6}$")

	def test_studio_save_and_validate(self):
		frappe.set_user("Administrator")
		d = frappe.get_doc("Orbit Theme Studio")
		d.accent_color = "#F2A93B"; d.radius = 99; d.save()
		frappe.db.commit()
		self.assertEqual(frappe.db.get_single_value("Orbit Theme Studio", "radius"), 28)
		d = frappe.get_doc("Orbit Theme Studio"); d.accent_color = "red"
		with self.assertRaises(frappe.ValidationError):
			d.save()
		d = frappe.get_doc("Orbit Theme Studio"); d.accent_color = "#1BA39C"; d.radius = 12; d.save()

	def test_workspaces_and_items(self):
		frappe.set_user("Administrator")
		ws = api.get_workspaces()
		self.assertTrue(len(ws) > 3)
		names = [w["name"] for w in ws]
		sel = "Selling" if "Selling" in names else names[0]
		items = api.get_workspace_items(sel)
		self.assertIsInstance(items, list)
		self.assertTrue(all("label" in i and "to" in i for i in items))
