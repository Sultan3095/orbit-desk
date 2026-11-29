import frappe
from frappe import _
from frappe.model.document import Document

STATUSES = ("New", "In Progress", "Done", "Cancelled")


class OrbitWorkOrder(Document):
	def validate(self):
		if self.status and self.status not in STATUSES:
			frappe.throw(_("Unknown status"))
		if self.status == "Done" and not self.completion_note:
			frappe.throw(_("Write a completion note before closing the work order"))
