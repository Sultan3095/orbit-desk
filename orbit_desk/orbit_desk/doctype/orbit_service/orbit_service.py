import frappe
from frappe import _
from frappe.model.document import Document


class OrbitService(Document):
	def validate(self):
		self.duration_minutes = max(5, min(int(self.duration_minutes or 30), 480))
		self.slot_minutes = max(5, min(int(self.slot_minutes or 30), 240))
		if self.open_time and self.close_time and str(self.open_time) >= str(self.close_time):
			frappe.throw(_("Closing time must be after opening time"))
