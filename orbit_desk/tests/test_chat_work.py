import unittest

import frappe
from frappe.utils import add_days, nowdate

from orbit_desk import chat, work


class TestChatWork(unittest.TestCase):
	def setUp(self):
		frappe.set_user("Administrator")
		work._store_del(work._PENDING_KEY.format(u="Administrator"))
		self._todos = []
		self._docs = []

	def tearDown(self):
		frappe.set_user("Administrator")
		work._store_del(work._PENDING_KEY.format(u="Administrator"))
		for doctype, name in self._docs + [("ToDo", t) for t in self._todos]:
			try:
				frappe.delete_doc(doctype, name, force=True, ignore_permissions=True)
			except Exception:
				pass
		frappe.db.commit()

	def mk_todo(self, desc, date=None):
		d = frappe.get_doc({"doctype": "ToDo", "description": desc, "allocated_to": "Administrator",
			"date": date, "status": "Open"})
		d.insert(ignore_permissions=True)
		self._todos.append(d.name)
		return d

	def test_pending_answer_lists_open_todos(self):
		self.mk_todo("أراجع عرض الأسعار بتاع أمس")
		r = chat.ask("مهامي المعلقة", lang="ar")
		self.assertTrue(r["found"])
		self.assertIn("أراجع عرض الأسعار", r["answer"])
		self.assertIn("1", r["answer"])

	def test_pending_answer_empty(self):
		s = work._summary_text({"total": 0, "overdue": 0, "due_today": 0, "top": []}, ar=True)
		self.assertIn("مفيش مهام", s)

	def test_pending_answer_marks_overdue(self):
		self.mk_todo("مهمة قديمة", date=add_days(nowdate(), -3))
		r = chat.ask("pending", lang="en")
		self.assertTrue(r["found"])
		self.assertIn("overdue", r["answer"])

	def test_non_pending_question_not_hijacked(self):
		self.assertIsNone(work.pending_answer("ازاي اعمل فاتورة مبيعات؟", True))

	def test_create_todo_waits_for_yes(self):
		r = chat.ask("اعمل مهمة أتصل بالمورد", lang="ar")
		self.assertTrue(r["confirm"])
		self.assertIn("أتصل بالمورد", r["answer"])
		self.assertEqual(0, frappe.db.count("ToDo", {"description": ["like", "%أتصل بالمورد%"], "status": "Open"}))

	def test_create_todo_after_yes(self):
		chat.ask("اعمل مهمة أراجع المخزون", lang="ar")
		r = chat.ask("أيوه", lang="ar")
		self.assertTrue(r.get("action_done"))
		name = frappe.db.get_value("ToDo", {"description": ["like", "%أراجع المخزون%"], "status": "Open"}, "name")
		self.assertTrue(name)
		self._todos.append(name)
		doc = frappe.get_doc("ToDo", name)
		self.assertEqual("Administrator", doc.owner)
		self.assertEqual("Administrator", doc.allocated_to)
		self.assertEqual(0, doc.docstatus)

	def test_create_todo_cancelled_by_no(self):
		chat.ask("اعمل مهمة حاجة مش هعملها", lang="ar")
		r = chat.ask("لا", lang="ar")
		self.assertIn("مفيش حاجة", r["answer"])
		self.assertEqual(0, frappe.db.count("ToDo", {"description": ["like", "%حاجة مش هعملها%"]}))

	def test_pending_confirmation_is_per_user(self):
		work._store_set("someoneelse@example.com", '{"kind":"todo","text":"x"}', 60)
		self.assertIsNone(work.confirm_answer("أيوه", True))
		work._store_del("someoneelse@example.com")

	def test_create_note_with_dash_split(self):
		chat.ask("اعمل ملاحظة: فكرة العرض - نجربه في الفرع الجديد", lang="ar")
		r = chat.ask("نعم", lang="ar")
		self.assertTrue(r.get("action_done"))
		name = frappe.db.get_value("Note", {"title": "فكرة العرض"}, "name")
		self.assertTrue(name)
		self._docs.append(("Note", name))
		doc = frappe.get_doc("Note", name)
		self.assertIn("الفرع الجديد", doc.content or "")
		self.assertEqual("Administrator", doc.owner)

	def test_create_customer_in_users_name(self):
		chat.ask("create customer named ACME Orbit Test", lang="en")
		r = chat.ask("yes", lang="en")
		self.assertTrue(r.get("action_done"))
		self.assertIn("draft", r["answer"])
		name = frappe.db.get_value("Customer", {"customer_name": "ACME Orbit Test"}, "name")
		self.assertTrue(name)
		self._docs.append(("Customer", name))
		doc = frappe.get_doc("Customer", name)
		self.assertEqual("Administrator", doc.owner)
		self.assertEqual(0, doc.docstatus)

	def test_create_lead_uses_arabic_term(self):
		r = chat.ask("اعمل عميل محتمل اسمه شركة الاختبار", lang="ar")
		self.assertTrue(r["confirm"])
		self.assertIn("شركة الاختبار", r["answer"])
		r = chat.ask("أيوه", lang="ar")
		self.assertTrue(r.get("action_done"))
		name = frappe.db.get_value("Lead", {"lead_name": "شركة الاختبار"}, "name")
		self.assertTrue(name)
		self._docs.append(("Lead", name))

	def test_yes_without_pending_is_normal(self):
		r = work.confirm_answer("أيوه", True)
		self.assertIsNone(r)

	def test_brief_shows_once_per_day(self):
		self.mk_todo("مهمة ملخص الصبح")
		work._store_del(work._BRIEF_SHOWN.format(u="Administrator", d=nowdate()))
		work._store_del(work._BRIEF_KEY.format(u="Administrator"))
		r1 = work.brief(lang="ar")
		self.assertTrue(r1["show"])
		self.assertIn("صباح الخير", r1["answer"])
		self.assertIn("مهمة ملخص الصبح", r1["answer"])
		r2 = work.brief(lang="ar")
		self.assertFalse(r2["show"])
		work._store_del(work._BRIEF_SHOWN.format(u="Administrator", d=nowdate()))

	def test_daily_briefs_scheduler_runs(self):
		work.daily_briefs()
		cached = work._store_get(work._BRIEF_KEY.format(u="Administrator"))
		self.assertTrue(cached)
