import re

import frappe
from frappe import _
from frappe.model.document import Document

from orbit_desk.presets import DENSITIES, FONTS

HEX = re.compile(r"^#[0-9a-fA-F]{6}$")


class OrbitThemeStudio(Document):
	def validate(self):
		from orbit_desk.api import THEMES
		if self.base_theme not in THEMES:
			frappe.throw(_("Unknown base theme"))
		if self.accent_color and not HEX.match(self.accent_color):
			frappe.throw(_("Accent color must look like #1BA39C"))
		if self.background_color and not HEX.match(self.background_color):
			frappe.throw(_("Background color must look like #0c1d38"))
		self.radius = max(0, min(int(self.radius or 12), 28))
		if self.density not in DENSITIES:
			self.density = "Normal"
		if self.font not in FONTS:
			self.font = "Inter"

	def on_update(self):
		frappe.clear_cache()
