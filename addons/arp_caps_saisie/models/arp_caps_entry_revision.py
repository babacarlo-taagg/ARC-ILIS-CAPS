from odoo import fields, models
from odoo.exceptions import UserError


class ArpCapsEntryRevision(models.Model):
    """Journal des modifications d'une saisie.

    Une ligne par changement : qui, quand, quoi, ancienne et nouvelle valeur,
    motif. Les lignes ne s'écrivent que par le code de la saisie ; personne ne
    peut les modifier ni les supprimer.
    """
    _name = "arp.caps.entry.revision"
    _description = "Journal des modifications d'une saisie"
    _order = "date desc, id desc"

    entry_id = fields.Many2one("arp.caps.entry", "Saisie", required=True, readonly=True, index=True,
                               ondelete="restrict")
    indicator_id = fields.Many2one(related="entry_id.indicator_id", store=True)
    direction_id = fields.Many2one(related="entry_id.direction_id", store=True)
    period_label = fields.Char(related="entry_id.period_label")
    date = fields.Datetime("Date", required=True, readonly=True, default=fields.Datetime.now)
    user_id = fields.Many2one("res.users", "Par", required=True, readonly=True,
                              default=lambda self: self.env.user)
    kind = fields.Selection([("valeur", "Donnée"), ("statut", "Statut")], "Type", required=True, readonly=True)
    field_label = fields.Char("Élément", required=True, readonly=True)
    old_value = fields.Text("Avant", readonly=True)
    new_value = fields.Text("Après", readonly=True)
    reason = fields.Text("Motif", readonly=True)

    def write(self, vals):
        raise UserError("Le journal des modifications ne peut pas être modifié.")

    def unlink(self):
        raise UserError("Le journal des modifications ne peut pas être effacé.")
