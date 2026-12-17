# Copyright (c) 2026, Zineb and Contributors
# See license.txt

import frappe
from frappe.tests.utils import FrappeTestCase
from frappe.utils import today

# Évite que le lanceur de tests crée les données de test ERPNext (Fiscal Year, etc.)
test_ignore = ["Customer", "Item", "ITR Equipment", "User"]


class TestITRRepairRequest(FrappeTestCase):
	def creer_demande(self):
		client = frappe.get_all("Customer", pluck="name", limit=1)
		if not client:
			client = [
				frappe.get_doc(
					{"doctype": "Customer", "customer_name": "Client Test ITR"}
				).insert(ignore_permissions=True).name
			]
		equipement = frappe.get_doc(
			{
				"doctype": "ITR Equipment",
				"equipment_name": "PC test statuts",
				"equipment_type": "Portable",
				"customer": client[0],
				"condition": "Bon",
			}
		).insert(ignore_permissions=True)
		return frappe.get_doc(
			{
				"doctype": "ITR Repair Request",
				"equipment": equipement.name,
				"reported_problem": "Ne démarre plus",
			}
		).insert(ignore_permissions=True)

	def changer_statut(self, demande, statut, **champs):
		demande.status = statut
		demande.update(champs)
		demande.save(ignore_permissions=True)

	def amener_a(self, demande, statut):
		"""Fait avancer la demande jusqu'à un statut en suivant les transitions valides."""
		chemin = ["Diagnostiquée", "En réparation", "Terminée", "Clôturée"]
		for etape in chemin:
			champs = {"diagnosis": "Carte mère HS"} if etape == "Diagnostiquée" else {}
			self.changer_statut(demande, etape, **champs)
			if etape == statut:
				return

	def test_nouvelle_vers_cloturee_refuse(self):
		demande = self.creer_demande()
		with self.assertRaises(frappe.ValidationError):
			self.changer_statut(demande, "Clôturée")

	def test_diagnostiquer_sans_diagnostic_refuse(self):
		demande = self.creer_demande()
		with self.assertRaises(frappe.ValidationError):
			self.changer_statut(demande, "Diagnostiquée")

	def test_diagnostiquer_avec_diagnostic_accepte(self):
		demande = self.creer_demande()
		self.changer_statut(demande, "Diagnostiquée", diagnosis="Carte mère HS")
		self.assertEqual(demande.status, "Diagnostiquée")

	def test_terminee_vers_en_reparation_accepte(self):
		demande = self.creer_demande()
		self.amener_a(demande, "Terminée")
		self.changer_statut(demande, "En réparation")
		self.assertEqual(demande.status, "En réparation")

	def test_terminee_vers_annulee_refuse(self):
		demande = self.creer_demande()
		self.amener_a(demande, "Terminée")
		with self.assertRaises(frappe.ValidationError):
			self.changer_statut(demande, "Annulée")

	def test_cloture_renseigne_la_date(self):
		demande = self.creer_demande()
		self.amener_a(demande, "Clôturée")
		self.assertEqual(str(demande.closing_date), today())

	def test_annulee_ne_peut_pas_redemarrer(self):
		demande = self.creer_demande()
		self.changer_statut(demande, "Annulée")
		with self.assertRaises(frappe.ValidationError):
			self.changer_statut(demande, "En réparation")

	def test_cloturee_est_finale(self):
		demande = self.creer_demande()
		self.amener_a(demande, "Clôturée")
		with self.assertRaises(frappe.ValidationError):
			self.changer_statut(demande, "En réparation")
