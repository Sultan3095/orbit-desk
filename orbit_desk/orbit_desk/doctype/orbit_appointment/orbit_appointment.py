import frappe
from frappe import _
from frappe.model.document import Document


class OrbitAppointment(Document):
	def validate(self):
		if self.status and self.status not in ("Pending", "Confirmed", "Cancelled"):
			frappe.throw(_("Unknown status"))
		if self.phone and not any(ch.isdigit() for ch in self.phone):
			frappe.throw(_("Phone needs digits"))
