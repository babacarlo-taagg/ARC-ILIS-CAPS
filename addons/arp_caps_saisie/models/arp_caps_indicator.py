from odoo import fields, models


class ArpCapsIndicator(models.Model):
    _inherit = "arp.caps.indicator"

    entry_ids = fields.One2many("arp.caps.entry", "indicator_id", string="Saisies")
    entry_count = fields.Integer("Nombre de saisies", compute="_compute_entry_count")

    def _compute_entry_count(self):
        counts = dict(self.env["arp.caps.entry"]._read_group(
            [("indicator_id", "in", self.ids)], ["indicator_id"], ["__count"]))
        for indicator in self:
            indicator.entry_count = counts.get(indicator, 0)

    def action_prepare_entries(self):
        """Prépare tout de suite les saisies des périodes terminées."""
        created = self.env["arp.caps.entry"]._prepare_entries(self)
        return {
            "type": "ir.actions.client",
            "tag": "display_notification",
            "params": {
                "message": "%d saisie(s) préparée(s)." % len(created),
                "type": "success",
                "next": {"type": "ir.actions.act_window_close"},
            },
        }

    def action_view_entries(self):
        action = self.env["ir.actions.act_window"]._for_xml_id("arp_caps_saisie.action_entry_all")
        action["domain"] = [("indicator_id", "in", self.ids)]
        action["context"] = {}
        return action
