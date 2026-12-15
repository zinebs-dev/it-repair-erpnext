import frappe
from frappe import _
from frappe.model.document import Document


class ITRRepairRequest(Document):
    def validate(self):
        self.validate_reported_problem()
        self.set_customer_from_equipment()
        if self.is_new():
            self.status = "Nouvelle"
            self.validate_equipment_not_blocked()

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
