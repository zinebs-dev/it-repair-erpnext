# Copyright (c) 2026, Zineb and contributors
# For license information, please see license.txt

import frappe
from frappe import _
from frappe.model.document import Document
from frappe.utils import flt

from it_repair.it_repair.doctype.itr_repair_request.itr_repair_request import (
	ETATS_VERROUILLES,
)


class ITRRepairPart(Document):
	# Frappe n'appelle pas automatiquement validate() sur les lignes d'une table enfant :
	# c'est ITR Repair Request.validate_parts() qui le fait pour chaque pièce.
	def validate(self):
		self.valider_demande_non_verrouillee()
		self.valider_quantite()
		article = self.valider_article()
		if not article:
			return
		self.copier_infos_article(article)
		self.calculer_montant()
		self.valider_stock(article)

	def prefixe(self):
		return _("Ligne {0} : ").format(self.idx) if self.idx else ""

	def valider_demande_non_verrouillee(self):
		"""Refuse l'ajout ou la modification d'une pièce si la demande parente est Clôturée ou Annulée."""
		if not self.parent or self.parenttype != "ITR Repair Request":
			return

		statut = frappe.db.get_value("ITR Repair Request", self.parent, "status")
		if statut in ETATS_VERROUILLES:
			frappe.throw(
				self.prefixe()
				+ _(
					"la demande {0} est {1} : les pièces ne peuvent plus être ajoutées ni modifiées."
				).format(frappe.bold(self.parent), frappe.bold(statut)),
				title=_("Demande verrouillée"),
			)

	def valider_quantite(self):
		if flt(self.qty) <= 0:
			frappe.throw(
				self.prefixe() + _("la quantité doit être strictement supérieure à zéro."),
				title=_("Quantité invalide"),
			)

	def valider_article(self):
		"""Retourne les infos de l'article, ou refuse un article désactivé."""
		if not self.item:
			return None

		article = frappe.db.get_value(
			"Item",
			self.item,
			[
				"item_name",
				"disabled",
				"is_stock_item",
				"valuation_rate",
				"standard_rate",
				"last_purchase_rate",
			],
			as_dict=True,
		)
		if not article:
			return None

		if article.disabled:
			frappe.throw(
				self.prefixe()
				+ _("l'article {0} est désactivé et ne peut pas être utilisé.").format(
					frappe.bold(self.item)
				),
				title=_("Article désactivé"),
			)
		return article

	def copier_infos_article(self, article):
		# La désignation est toujours reprise de l'article
		self.item_name = article.item_name
		# Le coût unitaire est initialisé depuis l'article, puis reste modifiable
		if not flt(self.unit_cost):
			self.unit_cost = (
				flt(article.valuation_rate)
				or flt(article.standard_rate)
				or flt(article.last_purchase_rate)
			)

	def calculer_montant(self):
		self.amount = flt(
			flt(self.qty) * flt(self.unit_cost), self.precision("amount")
		)

	def get_stock_disponible(self):
		"""Stock standard ERPNext : somme du stock réel (Bin) de l'article, tous entrepôts."""
		resultat = frappe.db.sql(
			"select coalesce(sum(actual_qty), 0) from `tabBin` where item_code = %s",
			self.item,
		)
		return flt(resultat[0][0])

	def valider_stock(self, article):
		# Un article non géré en stock (service, main-d'œuvre) n'a pas de stock à contrôler
		if not article.is_stock_item:
			return

		stock = self.get_stock_disponible()
		if flt(self.qty) > stock:
			frappe.throw(
				self.prefixe()
				+ _(
					"quantité demandée ({0}) supérieure au stock disponible ({1}) pour l'article {2}."
				).format(flt(self.qty), stock, frappe.bold(self.item)),
				title=_("Stock insuffisant"),
			)
