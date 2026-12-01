import frappe
from frappe import _
from frappe.model.document import Document


class OrbitChatQA(Document):
	def validate(self):
		self.question = (self.question or "").strip()
		self.answer = (self.answer or "").strip()
		if not self.question or not self.answer:
			frappe.throw(_("Question and answer are required"))
