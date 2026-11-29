import frappe
from frappe import _
from frappe.model.document import Document


class OrbitCampaign(Document):
	def validate(self):
		if self.channel not in ("Email", "WhatsApp"):
			frappe.throw(_("Unknown channel"))
		if self.segment == "Manual" and not (self.recipients or []):
			frappe.throw(_("Add at least one recipient, or switch to All Contacts"))
