import frappe
from frappe import _
from frappe.model.document import Document
from frappe.utils import flt, get_datetime, now_datetime, today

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


# États dans lesquels la demande est entièrement verrouillée
ETATS_VERROUILLES = ("Clôturée", "Annulée")
# Seuls ces statuts permettent de supprimer la demande
STATUTS_SUPPRIMABLES = ("Nouvelle", "Annulée")


def est_demande_verrouillee(nom_demande):
    """Indique si une demande est verrouillée (Clôturée ou Annulée).

    Utilisable depuis un autre DocType, par exemple ITR Repair Part avec `self.parent`.
    """
    statut = frappe.db.get_value("ITR Repair Request", nom_demande, "status")
    return statut in ETATS_VERROUILLES


class ITRRepairRequest(Document):
    def validate(self):
        self.validate_reported_problem()
        self.validate_parts()
        self.calculer_cout_total_pieces()
        self.set_customer_from_equipment()
        if self.is_new():
            self.status = "Nouvelle"
            self.validate_equipment_not_blocked()
            self.initialiser_journal()
        else:
            self.validate_not_locked()
            self.validate_journal_intact()
            self.validate_status_transition()
            self.ajouter_entree_journal()

    def est_verrouillee(self):
        """Vrai si la demande, telle qu'enregistrée, est Clôturée ou Annulée."""
        if self.is_new():
            return False
        return est_demande_verrouillee(self.name)

    def validate_not_locked(self):
        avant = self.get_doc_before_save()
        if avant and avant.status in ETATS_VERROUILLES:
            frappe.throw(
                _("La demande {0} est {1} : elle est verrouillée et ne peut plus être modifiée.").format(
                    frappe.bold(self.name), frappe.bold(avant.status)
                ),
                title=_("Demande verrouillée"),
            )

    def on_trash(self):
        if self.status not in STATUTS_SUPPRIMABLES:
            frappe.throw(
                _(
                    "Suppression refusée : une demande ne peut être supprimée que si son statut est {0} (statut actuel : {1})."
                ).format(
                    " ou ".join(frappe.bold(statut) for statut in STATUTS_SUPPRIMABLES),
                    frappe.bold(self.status),
                ),
                title=_("Suppression refusée"),
            )

    def validate_reported_problem(self):
        # "Mandatory" laisse passer un texte fait uniquement d'espaces
        if not (self.reported_problem or "").strip():
            frappe.throw(_("Le problème signalé est obligatoire."))

    def validate_parts(self):
        # Frappe n'appelle pas validate() sur les lignes enfants : on le fait ici
        for part in self.parts:
            part.validate()

    def calculer_cout_total_pieces(self):
        # Recalculé à chaque enregistrement : ajout, modification ou suppression de ligne
        self.total_parts_cost = flt(
            sum(flt(piece.amount) for piece in self.parts),
            self.precision("total_parts_cost"),
        )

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

    def initialiser_journal(self):
        # Le journal est écrit uniquement par le contrôleur : on ignore toute ligne fournie
        self.set("log", [])
        self.append(
            "log",
            {
                "log_datetime": now_datetime(),
                "user": frappe.session.user,
                "old_status": None,
                "new_status": self.status,
            },
        )

    def validate_journal_intact(self):
        """Refuse tout ajout, suppression ou modification manuelle des lignes du journal."""
        avant = self.get_doc_before_save()
        if not avant:
            return

        def empreinte(lignes):
            return [
                (
                    ligne.name,
                    get_datetime(ligne.log_datetime) if ligne.log_datetime else None,
                    ligne.user,
                    ligne.old_status or "",
                    ligne.new_status or "",
                    ligne.comment or "",
                )
                for ligne in lignes
            ]

        if empreinte(avant.log) != empreinte(self.log):
            frappe.throw(
                _(
                    "Le journal des statuts est géré automatiquement : il ne peut être ni modifié, ni complété, ni vidé à la main."
                ),
                title=_("Journal protégé"),
            )

    def ajouter_entree_journal(self):
        avant = self.get_doc_before_save()
        if not avant or avant.status == self.status:
            return

        self.append(
            "log",
            {
                "log_datetime": now_datetime(),
                "user": frappe.session.user,
                "old_status": avant.status,
                "new_status": self.status,
                # Commentaire facultatif, fourni par l'action de statut via doc.flags
                "comment": self.flags.get("status_comment"),
            },
        )


@frappe.whitelist()
def transitions_autorisees(demande):
    """Statuts vers lesquels la demande peut passer (utilisé par les boutons du formulaire)."""
    frappe.has_permission("ITR Repair Request", "read", demande, throw=True)
    statut = frappe.db.get_value("ITR Repair Request", demande, "status")
    return list(TRANSITIONS.get(statut, []))


@frappe.whitelist()
def changer_statut(demande, statut, commentaire=None):
    """Change le statut d'une demande.

    Toutes les règles (transitions, diagnostic, verrouillage, journal) restent dans
    le contrôleur : cette fonction ne fait que demander le changement et enregistrer.
    """
    doc = frappe.get_doc("ITR Repair Request", demande)
    doc.check_permission("write")
    doc.flags.status_comment = (commentaire or "").strip() or None
    doc.status = statut
    doc.save()
    return doc.status
