# Copyright (c) 2026, Zineb and Contributors
# See license.txt

from unittest.mock import patch

import frappe
from frappe.tests.utils import FrappeTestCase

# Évite que le lanceur de tests crée les données de test ERPNext (Fiscal Year, etc.)
test_ignore = ["Item"]

STOCK = "it_repair.it_repair.doctype.itr_repair_part.itr_repair_part.ITRRepairPart.get_stock_disponible"


class TestITRRepairPart(FrappeTestCase):
	def creer_article(self, **champs):
		code = "ITR-TEST-" + frappe.generate_hash(length=6)
		return frappe.get_doc(
			{
				"doctype": "Item",
				"item_code": code,
				"item_name": "Pièce " + code,
				"item_group": "All Item Groups",
				"stock_uom": "Nos",
				"is_stock_item": 1,
				"valuation_rate": 50,
				**champs,
			}
		).insert(ignore_permissions=True)

	def creer_piece(self, article, **champs):
		return frappe.get_doc(
			{"doctype": "ITR Repair Part", "item": article.name, "qty": 1, **champs}
		)

	def test_quantite_zero_refusee(self):
		article = self.creer_article()
		with patch(STOCK, return_value=10), self.assertRaises(frappe.ValidationError):
			self.creer_piece(article, qty=0).validate()

	def test_quantite_negative_refusee(self):
		article = self.creer_article()
		with patch(STOCK, return_value=10), self.assertRaises(frappe.ValidationError):
			self.creer_piece(article, qty=-2).validate()

	def test_article_desactive_refuse(self):
		article = self.creer_article(disabled=1)
		with patch(STOCK, return_value=10), self.assertRaises(frappe.ValidationError):
			self.creer_piece(article, qty=1).validate()

	def test_quantite_superieure_au_stock_refusee(self):
		article = self.creer_article()
		piece = self.creer_piece(article, qty=6)
		with patch(STOCK, return_value=5), self.assertRaises(frappe.ValidationError) as ctx:
			piece.validate()
		self.assertIn("stock", str(ctx.exception).lower())

	def test_quantite_egale_au_stock_acceptee(self):
		article = self.creer_article()
		piece = self.creer_piece(article, qty=5)
		with patch(STOCK, return_value=5):
			piece.validate()
		self.assertEqual(piece.qty, 5)

	def test_designation_cout_et_montant(self):
		article = self.creer_article(valuation_rate=50)
		piece = self.creer_piece(article, qty=3)
		with patch(STOCK, return_value=10):
			piece.validate()
		self.assertEqual(piece.item_name, article.item_name)
		self.assertEqual(piece.unit_cost, 50)
		self.assertEqual(piece.amount, 150)

	def test_cout_modifiable(self):
		article = self.creer_article(valuation_rate=50)
		piece = self.creer_piece(article, qty=3, unit_cost=80)
		with patch(STOCK, return_value=10):
			piece.validate()
		self.assertEqual(piece.unit_cost, 80)
		self.assertEqual(piece.amount, 240)

	def test_article_hors_stock_pas_de_controle_de_stock(self):
		article = self.creer_article(is_stock_item=0)
		piece = self.creer_piece(article, qty=100)
		with patch(STOCK, return_value=0):
			piece.validate()
		self.assertEqual(piece.qty, 100)


class TestITRRepairPartDemandeVerrouillee(FrappeTestCase):
	"""Contrôle du statut de la demande parente."""

	def creer_demande(self, statut):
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
				"equipment_name": "PC test pièces",
				"equipment_type": "Portable",
				"customer": client[0],
				"condition": "Bon",
			}
		).insert(ignore_permissions=True)
		demande = frappe.get_doc(
			{
				"doctype": "ITR Repair Request",
				"equipment": equipement.name,
				"reported_problem": "Ne démarre plus",
			}
		).insert(ignore_permissions=True)
		# On force le statut pour tester le contrôle, sans passer par toutes les transitions
		frappe.db.set_value("ITR Repair Request", demande.name, "status", statut)
		return frappe.get_doc("ITR Repair Request", demande.name)

	def creer_article(self):
		code = "ITR-TEST-" + frappe.generate_hash(length=6)
		return frappe.get_doc(
			{
				"doctype": "Item",
				"item_code": code,
				"item_name": "Pièce " + code,
				"item_group": "All Item Groups",
				"stock_uom": "Nos",
				"is_stock_item": 1,
				"valuation_rate": 50,
			}
		).insert(ignore_permissions=True)

	def test_ajout_piece_demande_cloturee_refuse(self):
		demande = self.creer_demande("Clôturée")
		article = self.creer_article()
		demande.append("parts", {"item": article.name, "qty": 1})
		with patch(STOCK, return_value=10), self.assertRaises(frappe.ValidationError):
			demande.save(ignore_permissions=True)

	def test_ajout_piece_demande_annulee_refuse(self):
		demande = self.creer_demande("Annulée")
		article = self.creer_article()
		demande.append("parts", {"item": article.name, "qty": 1})
		with patch(STOCK, return_value=10), self.assertRaises(frappe.ValidationError):
			demande.save(ignore_permissions=True)

	def test_ajout_piece_en_reparation_accepte(self):
		demande = self.creer_demande("En réparation")
		article = self.creer_article()
		demande.append("parts", {"item": article.name, "qty": 2})
		with patch(STOCK, return_value=10):
			demande.save(ignore_permissions=True)
		demande.reload()
		self.assertEqual(len(demande.parts), 1)
		self.assertEqual(demande.parts[0].amount, 100)

	def test_modification_piece_demande_cloturee_refusee(self):
		demande = self.creer_demande("En réparation")
		article = self.creer_article()
		demande.append("parts", {"item": article.name, "qty": 1})
		with patch(STOCK, return_value=10):
			demande.save(ignore_permissions=True)

		frappe.db.set_value("ITR Repair Request", demande.name, "status", "Clôturée")
		demande = frappe.get_doc("ITR Repair Request", demande.name)
		demande.parts[0].qty = 3
		with patch(STOCK, return_value=10), self.assertRaises(frappe.ValidationError):
			demande.save(ignore_permissions=True)

	def test_suppression_piece_demande_cloturee_refusee(self):
		demande = self.creer_demande("En réparation")
		article = self.creer_article()
		demande.append("parts", {"item": article.name, "qty": 1})
		with patch(STOCK, return_value=10):
			demande.save(ignore_permissions=True)

		frappe.db.set_value("ITR Repair Request", demande.name, "status", "Clôturée")
		demande = frappe.get_doc("ITR Repair Request", demande.name)
		demande.remove(demande.parts[0])
		with self.assertRaises(frappe.ValidationError):
			demande.save(ignore_permissions=True)
