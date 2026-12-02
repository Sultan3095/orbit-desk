import sys
import types
import unittest

import frappe

from orbit_desk import chat


class FakeResp:
	def __init__(self, status_code=200, payload=None):
		self.status_code = status_code
		self._payload = payload or {}

	def json(self):
		return self._payload


def stub_requests(result=None, error=None):
	"""Replace the requests module with a recorder. Returns the calls list."""
	calls = []
	mod = types.ModuleType("requests")

	def post(url, headers=None, json=None, timeout=None):
		calls.append({"url": url, "headers": headers, "json": json, "timeout": timeout})
		if error:
			raise error
		return result or FakeResp(200, {"choices": [{"message": {"content": "إجابة تجريبية من النموذج"}}]})

	mod.post = post
	old = sys.modules.get("requests")
	sys.modules["requests"] = mod
	return calls, old


def restore_requests(old):
	if old is None:
		sys.modules.pop("requests", None)
	else:
		sys.modules["requests"] = old


class TestChatAi(unittest.TestCase):
	def setUp(self):
		frappe.set_user("Administrator")
		self.settings = frappe.get_single("Orbit Mate Settings")

	def tearDown(self):
		self.settings.enabled = 0
		self.settings.api_key = None
		self.settings.save(ignore_permissions=True)
		frappe.set_user("Administrator")

	def enable(self):
		self.settings.enabled = 1
		self.settings.api_key = "test-groq-key"
		self.settings.model = "llama-3.3-70b-versatile"
		self.settings.save(ignore_permissions=True)

	def test_off_by_default_no_http_call(self):
		calls, old = stub_requests()
		try:
			self.assertIsNone(chat._ai_answer("سؤال غريب تماماً مش موجود في الوثائق"))
			self.assertEqual([], calls)
		finally:
			restore_requests(old)

	def test_enabled_without_key_no_http_call(self):
		self.settings.enabled = 1
		self.settings.api_key = None
		self.settings.save(ignore_permissions=True)
		calls, old = stub_requests()
		try:
			self.assertIsNone(chat._ai_answer("سؤال غريب تماماً مش موجود في الوثائق"))
			self.assertEqual([], calls)
		finally:
			restore_requests(old)

	def test_enabled_sends_only_question_and_system_prompt(self):
		self.enable()
		calls, old = stub_requests()
		try:
			r = chat._ai_answer("سؤال تجريبي عن المخزون")
			self.assertTrue(r["found"])
			self.assertTrue(r["ai"])
			self.assertEqual(1, len(calls))
			c = calls[0]
			self.assertEqual("https://api.groq.com/openai/v1/chat/completions", c["url"])
			self.assertEqual("Bearer test-groq-key", c["headers"]["Authorization"])
			msgs = c["json"]["messages"]
			self.assertEqual(2, len(msgs))
			self.assertEqual("system", msgs[0]["role"])
			self.assertEqual({"role": "user", "content": "سؤال تجريبي عن المخزون"}, msgs[1])
		finally:
			restore_requests(old)

	def test_provider_error_is_graceful_and_bilingual(self):
		self.enable()
		calls, old = stub_requests(result=FakeResp(500))
		try:
			r = chat._ai_answer("سؤال")
			self.assertFalse(r["found"])
			self.assertTrue(r["ai_error"])
			self.assertIn("AI service", r["answer"])
			self.assertIn("الذكاء الاصطناعي", r["answer"])
		finally:
			restore_requests(old)

	def test_timeout_is_graceful(self):
		self.enable()
		calls, old = stub_requests(error=TimeoutError("slow"))
		try:
			r = chat._ai_answer("سؤال")
			self.assertTrue(r["ai_error"])
		finally:
			restore_requests(old)

	def test_ask_uses_ai_only_when_nothing_found_locally(self):
		self.enable()
		calls, old = stub_requests()
		try:
			# an unknown question: local brain + docs miss, AI answers
			r = chat.ask("zzqq لا يوجد مستند عن هذا الموضوع إطلاقاً xxww")
			self.assertTrue(r.get("ai"))
			self.assertEqual(1, len(calls))
			# a docs question: answered locally, no HTTP call
			r = chat.ask("how do I create a sales invoice")
			self.assertTrue(r["found"])
			self.assertFalse(r.get("ai", False))
			self.assertEqual(1, len(calls))
		finally:
			restore_requests(old)

	def test_ask_disabled_keeps_old_not_found(self):
		calls, old = stub_requests()
		try:
			r = chat.ask("zzqq لا يوجد مستند عن هذا الموضوع إطلاقاً xxww")
			self.assertFalse(r["found"])
			self.assertFalse(r.get("ai", False))
			self.assertEqual([], calls)
		finally:
			restore_requests(old)
