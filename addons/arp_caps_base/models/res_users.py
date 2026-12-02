from odoo import fields, models

GROUP_AGENT = "arp_caps_base.group_agent"
GROUP_MANAGER = "arp_caps_base.group_manager"
GROUP_ME = "arp_caps_base.group_me"
GROUP_SG = "arp_caps_base.group_sg"
GROUP_ADMIN = "arp_caps_base.group_admin"


class ResUsers(models.Model):
    _inherit = "res.users"

    arp_direction_ids = fields.Many2many(
        "arp.caps.direction", "arp_caps_direction_user_rel", "user_id", "direction_id",
        string="Directions (indicateurs CAPS)",
        help="Directions dont la personne saisit ou valide les indicateurs.",
    )
    arp_full_interface = fields.Boolean(
        "Interface Odoo complète",
        help="Décoché, la personne ne voit que l'application « Indicateurs CAPS ». "
             "À cocher seulement pour les administrateurs techniques.",
    )

    def _arp_is_caps_user(self):
        self.ensure_one()
        return any(self.has_group(g) for g in (GROUP_AGENT, GROUP_SG))
