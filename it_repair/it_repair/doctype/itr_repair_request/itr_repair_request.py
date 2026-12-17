import frappe
from frappe import _
from frappe.model.document import Document
from frappe.utils import today

# Transitions de statut autorisées (source de vérité).
# Clôturée et Annulée sont des états finals : aucune sortie possible.
TRANSITIONS = {
    "Nouvelle": ["Diagnostiquée", "Annulée"],
    "Diagnostiquée": ["En réparation", "Annulée"],
    "En réparation": ["Attente pièces", "Terminée", "Annulée"],
    "Attente pièces": ["En réparation", "Annulée"],
    "Terminée": ["En réparation", "Clôturée"],
    "Clôturée": [],
    "Annulée": [],
}


class ITRRepairRequest(Document):
    def validate(self):
        self.validate_reported_problem()
        self.set_customer_from_equipment()
        if self.is_new():
            self.status = "Nouvelle"
            self.validate_equipment_not_blocked()
        else:
            self.validate_status_transition()

    def validate_reported_problem(self):
        # "Mandatory" laisse passer un texte fait uniquement d'espaces
        if not (self.reported_problem or "").strip():
            frappe.throw(_("Le problème signalé est obligatoire."))

    def set_customer_from_equipment(self):
        if not self.equipment:
            return
        self.customer = frappe.db.get_value(
            "ITR Equipment", self.equipment, "customer"
        )

    def validate_equipment_not_blocked(self):
        if not self.equipment:
            return
        if frappe.db.get_value("ITR Equipment", self.equipment, "is_blocked"):
            frappe.throw(
                _("L'équipement {0} est bloqué : aucune nouvelle demande de réparation n'est possible.").format(
                    frappe.bold(self.equipment)
                )
            )

    def validate_status_transition(self):
        avant = self.get_doc_before_save()
        if not avant or avant.status == self.status:
            return

        ancien, nouveau = avant.status, self.status
        autorisees = TRANSITIONS.get(ancien, [])

        if nouveau not in autorisees:
            if not autorisees:
                message = _(
                    "La demande est {0} : c'est un état final, le statut ne peut plus changer."
                ).format(frappe.bold(ancien))
            elif ancien == "Terminée" and nouveau == "Annulée":
                message = _(
                    "Une réparation terminée ne peut pas être annulée : elle doit être clôturée ou rouverte."
                )
            else:
                message = _(
                    "Passage de {0} à {1} impossible. Depuis {0}, les statuts autorisés sont : {2}."
                ).format(
                    frappe.bold(ancien), frappe.bold(nouveau), ", ".join(autorisees)
                )
            frappe.throw(message, title=_("Transition de statut refusée"))

        if nouveau == "Diagnostiquée" and not (self.diagnosis or "").strip():
            frappe.throw(
                _("Le diagnostic est obligatoire pour passer au statut Diagnostiquée."),
                title=_("Diagnostic manquant"),
            )

        if nouveau == "Clôturée":
            self.closing_date = today()
