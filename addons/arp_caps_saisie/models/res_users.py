from odoo import api, models


class ResUsers(models.Model):
    _inherit = "res.users"

    def _arp_set_home_action(self):
        """Les utilisateurs de la plateforme arrivent sur leur liste de travail,
        pas sur l'écran des applications d'Odoo."""
        home = self.env.ref("arp_caps_saisie.action_server_home", raise_if_not_found=False)
        if not home:
            return
        users = self.filtered(lambda u: not u.action_id and not u.arp_full_interface and u._arp_is_caps_user())
        if users:
            users.sudo().with_context(arp_caps_home=True).write({"action_id": home.id})

    @api.model_create_multi
    def create(self, vals_list):
        users = super().create(vals_list)
        users._arp_set_home_action()
        return users

    def write(self, vals):
        res = super().write(vals)
        if not self.env.context.get("arp_caps_home"):
            self._arp_set_home_action()
        return res
