import unittest

import frappe

from orbit_desk import chat
from orbit_desk.patches import seed_chat_brain


class TestChatBrain(unittest.TestCase):
	def setUp(self):
		frappe.set_user("Administrator")
		self.qa = frappe.get_doc({
			"doctype": "Orbit Chat QA",
			"question": "إزاي أطلب خصم خاص لعميل مهم جداً؟",
			"answer": "روح على قواعد التسعير واعمل قاعدة خاصة للعميل ده.",
		}).insert(ignore_permissions=True)
		self.reply = frappe.get_doc({
			"doctype": "Orbit Chat Reply",
			"trigger": "يا أوربت",
			"response": "أيوه يا فندم، اسأل براحتك",
		}).insert(ignore_permissions=True)

	def tearDown(self):
		frappe.delete_doc("Orbit Chat QA", self.qa.name, ignore_permissions=True, force=True)
		frappe.delete_doc("Orbit Chat Reply", self.reply.name, ignore_permissions=True, force=True)
		frappe.set_user("Administrator")

	def test_custom_qa_wins_over_docs(self):
		r = chat.ask("إزاي أطلب خصم خاص لعميل مهم جداً؟")
		self.assertTrue(r["found"])
		self.assertTrue(r["custom"])
		self.assertIn("قواعد التسعير", r["answer"])

	def test_qa_matches_with_extra_words(self):
		r = chat.ask("لو سمحت عايز أعرف إزاي أطلب خصم خاص لعميل مهم جداً بسرعة")
		self.assertTrue(r.get("custom"))
		self.assertIn("قواعد التسعير", r["answer"])

	def test_reply_exact_trigger(self):
		r = chat.ask("يا أوربت")
		self.assertTrue(r.get("custom"))
		self.assertEqual("أيوه يا فندم، اسأل براحتك", r["answer"])

	def test_reply_with_short_extra(self):
		r = chat.ask("يا أوربت موجود؟")
		self.assertTrue(r.get("custom"))

	def test_disabled_qa_is_ignored(self):
		self.qa.disabled = 1
		self.qa.save(ignore_permissions=True)
		try:
			r = chat.ask("إزاي أطلب خصم خاص لعميل مهم جداً؟")
			self.assertFalse(r.get("custom"))
		finally:
			self.qa.disabled = 0
			self.qa.save(ignore_permissions=True)

	def test_unrelated_question_falls_through_to_docs(self):
		r = chat.ask("how do I create a sales invoice")
		self.assertTrue(r["found"])
		self.assertFalse(r.get("custom", False))

	def test_seed_patch_seeds_and_is_idempotent(self):
		seed_chat_brain.execute()
		self.assertTrue(frappe.db.exists("Orbit Chat Reply", {"trigger": "صباح الخير"}))
		before = frappe.db.count("Orbit Chat Reply", {"trigger": "صباح الخير"})
		seed_chat_brain.execute()
		self.assertEqual(before, frappe.db.count("Orbit Chat Reply", {"trigger": "صباح الخير"}))
		self.assertEqual(1, frappe.db.count("Orbit Chat Reply", {"trigger": "صباح الخير"}))

	def test_qa_validation_rejects_empty(self):
		with self.assertRaises(frappe.ValidationError):
			frappe.get_doc({"doctype": "Orbit Chat QA", "question": "  ", "answer": "x"}).insert(ignore_permissions=True)


class TestChatVideos(unittest.TestCase):
	def setUp(self):
		frappe.set_user("Administrator")
		self.video = frappe.get_doc({
			"doctype": "Orbit Chat Video",
			"title": "شرح خصومات الاختبار",
			"video_url": "https://youtu.be/dQw4w9WgXcQ",
			"transcript": "أهلا بيكم\nفي الفيديو ده هنشرح إزاي تعمل قسيمة شراء جديدة\nنفتح قائمة المشتريات ونضيف المورد",
		}).insert(ignore_permissions=True)

	def tearDown(self):
		frappe.delete_doc("Orbit Chat Video", self.video.name, ignore_permissions=True, force=True)
		frappe.set_user("Administrator")

	def test_video_id_extraction(self):
		self.assertEqual("dQw4w9WgXcQ", chat.video_id("https://www.youtube.com/watch?v=dQw4w9WgXcQ"))
		self.assertEqual("dQw4w9WgXcQ", chat.video_id("https://youtu.be/dQw4w9WgXcQ?t=9"))
		self.assertEqual("dQw4w9WgXcQ", chat.video_id("https://www.youtube.com/shorts/dQw4w9WgXcQ"))
		self.assertIsNone(chat.video_id("https://example.com/nope"))

	def test_parse_captions_srt_and_vtt(self):
		srt = "1\n00:00:01,000 --> 00:00:04,000\nأهلا بيكم في الشرح\n\n2\n00:00:04,500 --> 00:00:08,000\nأهلا بيكم في الشرح\nهنتكلم عن الفواتير\n"
		self.assertEqual("أهلا بيكم في الشرح\nهنتكلم عن الفواتير", chat.parse_captions(srt))
		vtt = "WEBVTT\n\n00:00:01.000 --> 00:00:04.000\n<c>How invoices</c> work\n"
		self.assertEqual("How invoices work", chat.parse_captions(vtt))

	def test_transcript_answers_question(self):
		r = chat.ask("إزاي أعمل قسيمة شراء؟")
		self.assertTrue(r.get("custom"))
		self.assertTrue(r.get("video"))
		self.assertIn("قسيمة شراء", r["answer"])
		self.assertEqual("https://youtu.be/dQw4w9WgXcQ", r["sources"][0]["url"])

	def test_disabled_video_is_ignored(self):
		self.video.disabled = 1
		self.video.save(ignore_permissions=True)
		try:
			r = chat.ask("إزاي أعمل قسيمة شراء؟")
			self.assertFalse(r.get("video", False))
		finally:
			self.video.disabled = 0
			self.video.save(ignore_permissions=True)

	def test_load_caption_file(self):
		content = b"WEBVTT\n\n00:00:01.000 --> 00:00:04.000\nfirst caption line\n\n00:00:05.000 --> 00:00:08.000\nsecond caption line\n"
		f = frappe.get_doc({
			"doctype": "File",
			"file_name": "captions_test.vtt",
			"attached_to_doctype": "Orbit Chat Video",
			"attached_to_name": self.video.name,
			"content": content,
		}).insert(ignore_permissions=True)
		try:
			r = chat.load_caption_file(self.video.name)
			self.assertTrue(r["ok"])
			self.assertEqual("first caption line\nsecond caption line", frappe.db.get_value("Orbit Chat Video", self.video.name, "transcript"))
		finally:
			frappe.delete_doc("File", f.name, ignore_permissions=True, force=True)

	def test_load_caption_file_without_attachment_fails(self):
		with self.assertRaises(frappe.ValidationError):
			chat.load_caption_file(self.video.name)
