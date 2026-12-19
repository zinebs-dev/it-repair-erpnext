// Copyright (c) 2026, Zineb and contributors
// For license information, please see license.txt

frappe.ui.form.on("ITR Equipment", {
	refresh(frm) {
		// Pas de bouton sur un équipement non enregistré : il n'a encore aucune réparation
		if (frm.is_new()) {
			return;
		}

		frm.add_custom_button(__("Voir les réparations"), () => {
			// Ouvre la liste des demandes, filtrée sur cet équipement
			frappe.set_route("List", "ITR Repair Request", {
				equipment: frm.doc.name,
			});
		});
	},
});
