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


class TestTodayBoard(unittest.TestCase):
	def setUp(self):
		frappe.set_user("Administrator")

	def tearDown(self):
		frappe.set_user("Administrator")
		additions.set_today_pins([])

	def test_board_shape_and_todo(self):
		td = frappe.get_doc({"doctype": "ToDo", "description": "od today test", "allocated_to": "Administrator", "reference_type": "User", "reference_name": "Administrator"}).insert(ignore_permissions=True)
		b = additions.today_board()
		self.assertTrue(b["name"])
		self.assertGreaterEqual(b["todos_open"], 1)
		self.assertTrue(any(t["name"] == td.name for t in b["todos"]))
		frappe.delete_doc("ToDo", td.name, ignore_permissions=True)

	def test_pins_roundtrip(self):
		additions.set_today_pins(["user", "to-do", "user"])
		self.assertEqual(additions._pins(), ["User", "ToDo"])
		b = additions.today_board()
		self.assertEqual([c["doctype"] for c in b["cards"]], ["User", "ToDo"])

	def test_guest_denied(self):
		frappe.set_user("Guest")
		try:
			self.assertRaises(frappe.PermissionError, additions.today_board)
		finally:
			frappe.set_user("Administrator")


class TestChatter(unittest.TestCase):
	def setUp(self):
		frappe.set_user("Administrator")

	def tearDown(self):
		frappe.set_user("Administrator")

	def test_post_and_list(self):
		td = frappe.get_doc({"doctype": "ToDo", "description": "od chatter test"}).insert(ignore_permissions=True)
		additions.chatter_post("ToDo", td.name, "hello <b>world</b>\nline2")
		r = additions.chatter_list("ToDo", td.name)
		self.assertEqual(len(r["comments"]), 1)
		self.assertIn("line2", r["comments"][0]["text"])
		self.assertNotIn("<b>world</b>", r["comments"][0]["text"])
		frappe.delete_doc("ToDo", td.name, ignore_permissions=True)

	def test_guest_denied(self):
		frappe.set_user("Guest")
		try:
			self.assertRaises(frappe.PermissionError, additions.chatter_list, "ToDo", "x")
			self.assertRaises(frappe.PermissionError, additions.chatter_post, "ToDo", "x", "hi")
		finally:
			frappe.set_user("Administrator")


class TestBoard(unittest.TestCase):
	def setUp(self):
		frappe.set_user("Administrator")

	def tearDown(self):
		frappe.set_user("Administrator")

	def test_columns_for_todo(self):
		td = frappe.get_doc({"doctype": "ToDo", "description": "od board test"}).insert(ignore_permissions=True)
		r = additions.board_columns("ToDo")
		self.assertEqual(r["doctype"], "ToDo")
		self.assertIn("Open", r["options"])
		open_col = [c for c in r["columns"] if c["status"] == "Open"][0]
		self.assertTrue(any(c["name"] == td.name for c in open_col["cards"]))
		self.assertTrue(r["can_write"])
		frappe.delete_doc("ToDo", td.name, ignore_permissions=True)

	def test_move_changes_status(self):
		td = frappe.get_doc({"doctype": "ToDo", "description": "od board move"}).insert(ignore_permissions=True)
		r = additions.board_move("ToDo", td.name, "Closed")
		self.assertEqual(r["status"], "Closed")
		self.assertEqual(frappe.db.get_value("ToDo", td.name, "status"), "Closed")
		frappe.delete_doc("ToDo", td.name, ignore_permissions=True)

	def test_move_rejects_bad_status(self):
		td = frappe.get_doc({"doctype": "ToDo", "description": "od board bad"}).insert(ignore_permissions=True)
		self.assertRaises(frappe.ValidationError, additions.board_move, "ToDo", td.name, "Flying")
		frappe.delete_doc("ToDo", td.name, ignore_permissions=True)

	def test_no_status_field_rejected(self):
		self.assertRaises(frappe.ValidationError, additions.board_columns, "Comment")

	def test_move_denied_without_write(self):
		make_user("test_od_board@example.com")
		frappe.db.commit()
		frappe.set_user("test_od_board@example.com")
		try:
			self.assertRaises(frappe.PermissionError, additions.board_move, "User", "Administrator", "Active")
		finally:
			frappe.set_user("Administrator")
