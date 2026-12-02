from odoo import models


class IrUiMenu(models.Model):
    _inherit = "ir.ui.menu"

    def _load_menus_blacklist(self):
        """Interface allégée : les utilisateurs de la plateforme ne voient que
        l'application « Indicateurs CAPS ». Les droits ne changent pas, seuls les
        menus des autres applications sont masqués."""
        blacklist = super()._load_menus_blacklist()
        user = self.env.user
        if user.arp_full_interface or not user._arp_is_caps_user():
            return blacklist
        root = self.env.ref("arp_caps_base.menu_root", raise_if_not_found=False)
        if not root:
            return blacklist
        menus = self.sudo().with_context(active_test=False)
        hidden = menus.search([]) - menus.search([("id", "child_of", root.id)])
        return blacklist + hidden.ids
