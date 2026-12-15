# Copyright (c) 2026, Zineb and contributors
# For license information, please see license.txt

import frappe
from frappe import _
from frappe.model.document import Document


class ITREquipment(Document):
	def validate(self):
		self.valider_serie_unique()

	def valider_serie_unique(self):
		"""Refuse un n° de série déjà utilisé par un autre équipement."""
		if self.serial_no:
			self.serial_no = self.serial_no.strip()

		if not self.serial_no:
			return

		doublon = frappe.db.exists(
			"ITR Equipment",
			{"serial_no": self.serial_no, "name": ["!=", self.name or ""]},
		)
		if doublon:
			frappe.throw(
				_("Le numéro de série {0} est déjà utilisé par l'équipement {1}.").format(
					self.serial_no, doublon
				),
				title=_("Numéro de série en double"),
			)
