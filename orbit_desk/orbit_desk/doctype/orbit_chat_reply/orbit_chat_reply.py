import frappe
from frappe import _
from frappe.model.document import Document


class OrbitChatReply(Document):
	def validate(self):
		self.trigger = (self.trigger or "").strip()
		self.response = (self.response or "").strip()
		if not self.trigger or not self.response:
			frappe.throw(_("Trigger and response are required"))
