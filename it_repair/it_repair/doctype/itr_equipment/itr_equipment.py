# Copyright (c) 2026, Zineb and contributors
# For license information, please see license.txt

import frappe
from frappe import _
from frappe.model.document import Document


class ITREquipment(Document):
	def validate(self):
		self.valider_serie_unique()

	def on_trash(self):
		self.refuser_suppression_si_reparations()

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

	def refuser_suppression_si_reparations(self):
		"""Refuse la suppression d'un équipement qui a des demandes de réparation."""
		demandes = frappe.get_all(
			"ITR Repair Request",
			filters={"equipment": self.name},
			pluck="name",
			limit=5,
		)
		if not demandes:
			return

		nb_total = frappe.db.count("ITR Repair Request", {"equipment": self.name})
		liste = ", ".join(demandes)
		if nb_total > len(demandes):
			liste += ", …"

		frappe.throw(
			_(
				"Impossible de supprimer l'équipement {0} : {1} demande(s) de réparation y sont liées ({2})."
			).format(frappe.bold(self.name), nb_total, liste),
			title=_("Suppression refusée"),
		)
