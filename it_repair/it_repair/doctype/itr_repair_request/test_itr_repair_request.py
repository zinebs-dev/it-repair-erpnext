# Copyright (c) 2026, Zineb and Contributors
# See license.txt

from unittest.mock import patch

import frappe
from frappe.tests.utils import FrappeTestCase
from frappe.utils import now_datetime, today

from it_repair.it_repair.doctype.itr_repair_request.itr_repair_request import (
	changer_statut as changer_statut_demande,
	est_demande_verrouillee,
	transitions_autorisees,
)

# Évite que le lanceur de tests crée les données de test ERPNext (Fiscal Year, etc.)
test_ignore = ["Customer", "Item", "ITR Equipment", "User"]

STOCK = "it_repair.it_repair.doctype.itr_repair_part.itr_repair_part.ITRRepairPart.get_stock_disponible"


class TestITRRepairRequest(FrappeTestCase):
	def creer_demande(self, **champs):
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
				**champs,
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

	def test_creation_ajoute_entree_initiale(self):
		demande = self.creer_demande()
		demande.reload()
		self.assertEqual(len(demande.log), 1)
		self.assertFalse(demande.log[0].old_status)
		self.assertEqual(demande.log[0].new_status, "Nouvelle")
		self.assertEqual(demande.log[0].user, frappe.session.user)

	def test_creation_ignore_le_journal_fourni(self):
		demande = self.creer_demande(
			log=[{"new_status": "Clôturée", "old_status": "Terminée"}]
		)
		demande.reload()
		self.assertEqual(len(demande.log), 1)
		self.assertEqual(demande.log[0].new_status, "Nouvelle")

	def test_parcours_complet_produit_4_changements(self):
		demande = self.creer_demande()
		self.amener_a(demande, "Clôturée")
		demande.reload()
		# 1 entrée de création + 4 changements : Nouvelle → Clôturée
		self.assertEqual(len(demande.log), 5)
		changements = [(l.old_status, l.new_status) for l in demande.log if l.old_status]
		self.assertEqual(
			changements,
			[
				("Nouvelle", "Diagnostiquée"),
				("Diagnostiquée", "En réparation"),
				("En réparation", "Terminée"),
				("Terminée", "Clôturée"),
			],
		)

	def test_entree_contient_utilisateur_et_date(self):
		demande = self.creer_demande()
		avant = now_datetime()
		self.changer_statut(demande, "Annulée")
		apres = now_datetime()
		demande.reload()
		entree = demande.log[-1]
		self.assertEqual(entree.user, frappe.session.user)
		self.assertTrue(avant <= entree.log_datetime <= apres)

	def test_commentaire_du_changement(self):
		demande = self.creer_demande()
		demande.flags.status_comment = "Client injoignable"
		self.changer_statut(demande, "Annulée")
		demande.reload()
		self.assertEqual(demande.log[-1].comment, "Client injoignable")

	def test_ajout_manuel_refuse(self):
		demande = self.creer_demande()
		demande.append("log", {"old_status": "Nouvelle", "new_status": "Terminée"})
		with self.assertRaises(frappe.ValidationError):
			demande.save(ignore_permissions=True)

	def test_suppression_manuelle_refusee(self):
		demande = self.creer_demande()
		demande.remove(demande.log[0])
		with self.assertRaises(frappe.ValidationError):
			demande.save(ignore_permissions=True)

	def test_modification_manuelle_refusee(self):
		demande = self.creer_demande()
		demande.log[0].new_status = "Clôturée"
		with self.assertRaises(frappe.ValidationError):
			demande.save(ignore_permissions=True)

	def test_modifier_cloturee_refuse(self):
		demande = self.creer_demande()
		self.amener_a(demande, "Clôturée")
		demande.reported_problem = "Autre problème"
		with self.assertRaises(frappe.ValidationError):
			demande.save(ignore_permissions=True)

	def test_modifier_annulee_refuse(self):
		demande = self.creer_demande()
		self.changer_statut(demande, "Annulée")
		demande.priority = "Urgente"
		with self.assertRaises(frappe.ValidationError):
			demande.save(ignore_permissions=True)

	def test_supprimer_en_reparation_refuse(self):
		demande = self.creer_demande()
		self.amener_a(demande, "En réparation")
		with self.assertRaises(frappe.ValidationError):
			frappe.delete_doc("ITR Repair Request", demande.name, ignore_permissions=True)
		self.assertTrue(frappe.db.exists("ITR Repair Request", demande.name))

	def test_supprimer_nouvelle_accepte(self):
		demande = self.creer_demande()
		frappe.delete_doc("ITR Repair Request", demande.name, ignore_permissions=True)
		self.assertFalse(frappe.db.exists("ITR Repair Request", demande.name))

	def test_supprimer_annulee_accepte(self):
		demande = self.creer_demande()
		self.changer_statut(demande, "Annulée")
		frappe.delete_doc("ITR Repair Request", demande.name, ignore_permissions=True)
		self.assertFalse(frappe.db.exists("ITR Repair Request", demande.name))

	def test_etat_de_verrouillage_expose(self):
		demande = self.creer_demande()
		self.assertFalse(demande.est_verrouillee())
		self.assertFalse(est_demande_verrouillee(demande.name))
		self.changer_statut(demande, "Annulée")
		self.assertTrue(demande.est_verrouillee())
		self.assertTrue(est_demande_verrouillee(demande.name))

	def test_cloturee_est_verrouillee(self):
		demande = self.creer_demande()
		self.amener_a(demande, "Clôturée")
		self.assertTrue(est_demande_verrouillee(demande.name))

	def creer_article(self, valuation_rate):
		code = "ITR-TEST-" + frappe.generate_hash(length=6)
		return frappe.get_doc(
			{
				"doctype": "Item",
				"item_code": code,
				"item_name": "Pièce " + code,
				"item_group": "All Item Groups",
				"stock_uom": "Nos",
				"is_stock_item": 1,
				"valuation_rate": valuation_rate,
			}
		).insert(ignore_permissions=True)

	def creer_demande_avec_deux_pieces(self):
		demande = self.creer_demande()
		ecran = self.creer_article(50)
		ssd = self.creer_article(30)
		demande.append("parts", {"item": ecran.name, "qty": 2})
		demande.append("parts", {"item": ssd.name, "qty": 3})
		with patch(STOCK, return_value=100):
			demande.save(ignore_permissions=True)
		return demande

	def test_cout_total_sans_piece(self):
		demande = self.creer_demande()
		self.assertEqual(demande.total_parts_cost, 0)

	def test_deux_pieces_donnent_la_somme_exacte(self):
		demande = self.creer_demande_avec_deux_pieces()
		demande.reload()
		# 2 x 50 + 3 x 30
		self.assertEqual(demande.total_parts_cost, 190)

	def test_modifier_une_piece_met_a_jour_le_total(self):
		demande = self.creer_demande_avec_deux_pieces()
		demande.parts[0].qty = 4
		with patch(STOCK, return_value=100):
			demande.save(ignore_permissions=True)
		demande.reload()
		# 4 x 50 + 3 x 30
		self.assertEqual(demande.total_parts_cost, 290)

	def test_supprimer_une_ligne_met_a_jour_le_total(self):
		demande = self.creer_demande_avec_deux_pieces()
		demande.remove(demande.parts[0])
		with patch(STOCK, return_value=100):
			demande.save(ignore_permissions=True)
		demande.reload()
		self.assertEqual(len(demande.parts), 1)
		self.assertEqual(demande.total_parts_cost, 90)

	def test_supprimer_toutes_les_lignes_remet_le_total_a_zero(self):
		demande = self.creer_demande_avec_deux_pieces()
		demande.set("parts", [])
		demande.save(ignore_permissions=True)
		demande.reload()
		self.assertEqual(demande.total_parts_cost, 0)

	def test_transitions_autorisees_selon_le_statut(self):
		demande = self.creer_demande()
		self.assertEqual(transitions_autorisees(demande.name), ["Diagnostiquée", "Annulée"])
		self.amener_a(demande, "Terminée")
		self.assertEqual(transitions_autorisees(demande.name), ["En réparation", "Clôturée"])

	def test_aucune_transition_sur_demande_cloturee_ou_annulee(self):
		cloturee = self.creer_demande()
		self.amener_a(cloturee, "Clôturée")
		self.assertEqual(transitions_autorisees(cloturee.name), [])

		annulee = self.creer_demande()
		self.changer_statut(annulee, "Annulée")
		self.assertEqual(transitions_autorisees(annulee.name), [])

	def test_changer_statut_par_le_controleur_avec_commentaire(self):
		demande = self.creer_demande()
		frappe.db.set_value("ITR Repair Request", demande.name, "diagnosis", "Carte mère HS")
		changer_statut_demande(demande.name, "Diagnostiquée", "Contrôle effectué")
		demande.reload()
		self.assertEqual(demande.status, "Diagnostiquée")
		self.assertEqual(demande.log[-1].new_status, "Diagnostiquée")
		self.assertEqual(demande.log[-1].comment, "Contrôle effectué")

	def test_changer_statut_refuse_une_transition_interdite(self):
		demande = self.creer_demande()
		with self.assertRaises(frappe.ValidationError):
			changer_statut_demande(demande.name, "Clôturée")
		demande.reload()
		self.assertEqual(demande.status, "Nouvelle")

	def test_changer_statut_sans_diagnostic_refuse(self):
		demande = self.creer_demande()
		with self.assertRaises(frappe.ValidationError):
			changer_statut_demande(demande.name, "Diagnostiquée")

	def test_parcours_de_la_demo_avec_les_actions_de_statut(self):
		demande = self.creer_demande()
		frappe.db.set_value("ITR Repair Request", demande.name, "diagnosis", "Carte mère HS")
		for statut in [
			"Diagnostiquée",
			"En réparation",
			"Attente pièces",
			"En réparation",
			"Terminée",
			"Clôturée",
		]:
			changer_statut_demande(demande.name, statut)
		demande.reload()
		self.assertEqual(demande.status, "Clôturée")
		self.assertEqual(str(demande.closing_date), today())
		self.assertEqual(len(demande.log), 7)
