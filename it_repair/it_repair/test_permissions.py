# Copyright (c) 2026, Zineb and Contributors
# See license.txt

import frappe
from frappe.tests.utils import FrappeTestCase

from it_repair import hooks

# Droits attendus (voir la matrice dans docs/doctypes.md)
MATRICE = {
	"ITR Technicien": {
		"ITR Equipment": {"read", "write", "create"},
		"ITR Repair Request": {"read", "write", "create"},
	},
	"ITR Responsable": {
		"ITR Equipment": {"read", "write", "create", "delete"},
		"ITR Repair Request": {"read", "write", "create", "delete"},
	},
}
DROITS = ["read", "write", "create", "delete"]
DOCTYPES = ["ITR Equipment", "ITR Repair Request"]


class TestPermissionsITR(FrappeTestCase):
	def creer_utilisateur(self, roles):
		email = f"itr-{frappe.generate_hash(length=8)}@example.com"
		frappe.get_doc(
			{
				"doctype": "User",
				"email": email,
				"first_name": "Test ITR",
				"send_welcome_email": 0,
				"enabled": 1,
				"roles": [{"role": role} for role in roles],
			}
		).insert(ignore_permissions=True)
		return email

	def test_les_roles_existent(self):
		for role in MATRICE:
			self.assertTrue(frappe.db.exists("Role", role), role)

	def test_les_roles_sont_exportes_en_fixtures(self):
		fixtures = [f for f in hooks.fixtures if f["dt"] == "Role"]
		self.assertTrue(fixtures)
		noms = fixtures[0]["filters"][0][2]
		for role in MATRICE:
			self.assertIn(role, noms)

	def test_droits_de_chaque_role_selon_la_matrice(self):
		for role, par_doctype in MATRICE.items():
			utilisateur = self.creer_utilisateur([role])
			for doctype in DOCTYPES:
				for droit in DROITS:
					attendu = droit in par_doctype[doctype]
					self.assertEqual(
						bool(frappe.has_permission(doctype, droit, user=utilisateur)),
						attendu,
						f"{role} / {doctype} / {droit}",
					)

	def test_utilisateur_sans_role_itr_na_aucun_acces(self):
		utilisateur = self.creer_utilisateur([])
		for doctype in DOCTYPES:
			for droit in DROITS:
				self.assertFalse(
					frappe.has_permission(doctype, droit, user=utilisateur),
					f"sans rôle / {doctype} / {droit}",
				)
