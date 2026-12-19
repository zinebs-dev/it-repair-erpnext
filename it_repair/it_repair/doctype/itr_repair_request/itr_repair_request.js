// Copyright (c) 2026, Zineb and contributors
// For license information, please see license.txt

// Ce fichier affiche seulement les boutons : toutes les règles de changement de statut
// (transitions autorisées, diagnostic obligatoire, verrouillage) sont dans le contrôleur Python.

var CHEMIN = "it_repair.it_repair.doctype.itr_repair_request.itr_repair_request.";

// Libellé du bouton selon le statut visé
var LIBELLES = {
	"Diagnostiquée": __("Diagnostiquer"),
	"En réparation": __("Démarrer la réparation"),
	"Attente pièces": __("Attente pièces"),
	"Terminée": __("Terminer"),
	"Clôturée": __("Clôturer"),
	"Annulée": __("Annuler"),
};

// Actions définitives : on demande une confirmation avant d'appeler le serveur
var A_CONFIRMER = ["Clôturée", "Annulée"];

frappe.ui.form.on("ITR Repair Request", {
	refresh(frm) {
		frm.clear_custom_buttons();
		if (frm.is_new()) {
			return;
		}

		// Le serveur indique les transitions autorisées : aucun bouton sur Clôturée ou Annulée
		frappe
			.call({
				method: CHEMIN + "transitions_autorisees",
				args: { demande: frm.doc.name },
			})
			.then((r) => {
				frm.clear_custom_buttons();
				(r.message || []).forEach((statut) => {
					let libelle = LIBELLES[statut];
					if (frm.doc.status === "Terminée" && statut === "En réparation") {
						libelle = __("Rouvrir");
					}
					frm.add_custom_button(libelle, () => changer_statut(frm, statut));
				});
			});
	},
});

function changer_statut(frm, statut) {
	const executer = () => {
		// On enregistre d'abord les saisies en cours (par exemple le diagnostic)
		const sauvegarde = frm.is_dirty() ? frm.save() : Promise.resolve();

		sauvegarde.then(() => {
			frappe
				.call({
					method: CHEMIN + "changer_statut",
					args: { demande: frm.doc.name, statut: statut },
					freeze: true,
				})
				// Les erreurs du serveur s'affichent automatiquement ; on rafraîchit dans tous les cas
				.then(
					() => frm.reload_doc(),
					() => frm.reload_doc()
				);
		});
	};

	if (A_CONFIRMER.includes(statut)) {
		frappe.confirm(
			__("Passer la demande au statut {0} ? Cette action est définitive.", [__(statut)]),
			executer
		);
	} else {
		executer();
	}
}
