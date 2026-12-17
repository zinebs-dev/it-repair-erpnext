# Copyright (c) 2026, Zineb and Contributors
# See license.txt

import frappe
from frappe.tests.utils import FrappeTestCase

test_ignore = ["Customer"]

class TestITREquipment(FrappeTestCase):
	def creer_equipement(self):
		client = frappe.get_all("Customer", pluck="name", limit=1)
		if not client:
			client = [
				frappe.get_doc(
					{"doctype": "Customer", "customer_name": "Client Test ITR"}
				).insert(ignore_permissions=True).name
			]
		return frappe.get_doc(
			{
				"doctype": "ITR Equipment",
				"equipment_name": "PC test suppression",
				"equipment_type": frappe.get_meta("ITR Equipment")
				.get_field("equipment_type")
				.options.split("\n")[0],
				"customer": client[0],
				"condition": frappe.get_meta("ITR Equipment")
				.get_field("condition")
				.options.split("\n")[0],
			}
		).insert(ignore_permissions=True)

	def test_suppression_sans_reparation(self):
		equipement = self.creer_equipement()
		frappe.delete_doc("ITR Equipment", equipement.name)
		self.assertFalse(frappe.db.exists("ITR Equipment", equipement.name))

	def test_suppression_refusee_avec_reparation(self):
		equipement = self.creer_equipement()
		frappe.get_doc(
			{
				"doctype": "ITR Repair Request",
				"equipment": equipement.name,
				"reported_problem": "Ne démarre plus",
			}
		).insert(ignore_permissions=True)

		with self.assertRaises(frappe.ValidationError):
			frappe.delete_doc("ITR Equipment", equipement.name)
		self.assertTrue(frappe.db.exists("ITR Equipment", equipement.name))
