from odoo import fields, models
from odoo.exceptions import UserError


class ArpCapsEntryReason(models.TransientModel):
    _name = "arp.caps.entry.reason"
    _description = "Motif d'un renvoi ou d'une réouverture"

    entry_id = fields.Many2one("arp.caps.entry", required=True, ondelete="cascade")
    action = fields.Selection([("return", "Renvoyer"), ("reopen", "Rouvrir")], required=True)
    reason = fields.Text("Motif", required=True)

    def action_confirm(self):
        self.ensure_one()
        reason = (self.reason or "").strip()
        if not reason:
            raise UserError("Le motif est obligatoire.")
        if self.action == "return":
            self.entry_id._do_return(reason)
        else:
            self.entry_id._do_reopen(reason)
        return {"type": "ir.actions.act_window_close"}
