import frappe
from frappe import _
from frappe.model.document import Document


class OrbitChatVideo(Document):
	def validate(self):
		self.title = (self.title or "").strip()
		if not self.title:
			frappe.throw(_("Title is required"))
		if self.video_url:
			self.video_url = self.video_url.strip()
