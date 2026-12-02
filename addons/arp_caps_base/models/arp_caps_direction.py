from odoo import api, fields, models
from odoo.exceptions import UserError


class ArpCapsDirection(models.Model):
    _name = "arp.caps.direction"
    _description = "Direction ou service de l'ARP"
    _inherit = ["mail.thread"]
    _order = "code, name"
    _rec_names_search = ["code", "name"]

    code = fields.Char("Sigle", required=True, tracking=True)
    name = fields.Char("Nom", required=True, tracking=True)
    active = fields.Boolean(default=True, tracking=True)
    user_ids = fields.Many2many(
        "res.users", "arp_caps_direction_user_rel", "direction_id", "user_id",
        string="Personnes rattachées",
        help="Agents de saisie et responsables qui saisissent ou valident les indicateurs de cette direction.",
    )
    indicator_ids = fields.One2many("arp.caps.indicator", "direction_id", string="Indicateurs")
    indicator_count = fields.Integer("Nombre d'indicateurs", compute="_compute_indicator_count")
    note = fields.Text("Remarques")

    _code_unique = models.Constraint("UNIQUE (code)", "Ce sigle est déjà utilisé par une autre direction.")

    @api.depends("indicator_ids")
    def _compute_indicator_count(self):
        for direction in self:
            direction.indicator_count = len(direction.indicator_ids)

    @api.depends("code", "name")
    def _compute_display_name(self):
        for direction in self:
            direction.display_name = "%s – %s" % (direction.code, direction.name) if direction.code else direction.name

    @api.model_create_multi
    def create(self, vals_list):
        for vals in vals_list:
            if vals.get("code"):
                vals["code"] = vals["code"].strip().upper()
        return super().create(vals_list)

    def write(self, vals):
        if vals.get("code"):
            vals["code"] = vals["code"].strip().upper()
        return super().write(vals)

    def unlink(self):
        raise UserError("Une direction ne se supprime pas : archivez-la pour garder l'historique de ses indicateurs.")
