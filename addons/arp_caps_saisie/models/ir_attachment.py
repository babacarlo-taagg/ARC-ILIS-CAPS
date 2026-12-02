from odoo import models
from odoo.exceptions import UserError


class IrAttachment(models.Model):
    _inherit = "ir.attachment"

    def unlink(self):
        if any(att.res_model == "arp.caps.entry" for att in self.sudo()):
            raise UserError("Une pièce justificative ne se supprime pas. Elle peut être retirée d'une saisie "
                            "non envoyée ; le retrait est noté dans le journal.")
        return super().unlink()
