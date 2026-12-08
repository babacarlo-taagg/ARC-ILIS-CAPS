from odoo import api, fields, models
from odoo.exceptions import UserError, ValidationError

from .periods import FREQUENCIES

CATEGORIES = [("caps", "Indicateur CAPS"), ("interne", "Indicateur interne")]

VALUE_TYPES = [
    ("nombre", "Nombre"),
    ("pourcentage", "Pourcentage (%)"),
    ("jours", "Durée (jours)"),
    ("montant", "Montant (FCFA)"),
    ("ratio", "Ratio"),
]

INPUT_MODES = [
    ("direct", "La direction saisit la valeur"),
    ("ratio", "La direction saisit un numérateur et un dénominateur"),
]

DIRECTIONS_OF_IMPROVEMENT = [
    ("hausse", "Plus la valeur est haute, mieux c'est"),
    ("baisse", "Plus la valeur est basse, mieux c'est"),
]


class ArpCapsIndicator(models.Model):
    _name = "arp.caps.indicator"
    _description = "Indicateur du référentiel CAPS"
    _inherit = ["mail.thread"]
    _order = "category, code"
    _rec_names_search = ["code", "name"]

    code = fields.Char(
        "Code", required=True, tracking=True,
        help="Identifiant stable de l'indicateur. Il sert aux échanges de données (exports, futur hub ILIS 4.0) : "
             "ne le changez pas une fois des valeurs saisies.",
    )
    name = fields.Char("Intitulé", required=True, tracking=True)
    category = fields.Selection(CATEGORIES, "Catégorie", required=True, default="caps", tracking=True)
    active = fields.Boolean(default=True, tracking=True)
    definition = fields.Text("Définition", tracking=True)
    calculation_method = fields.Text("Mode de calcul", tracking=True)
    value_type = fields.Selection(VALUE_TYPES, "Type de valeur", required=True, default="nombre", tracking=True)
    unit = fields.Char("Unité", tracking=True, help="Unité affichée à côté de la valeur, par exemple « % », « jours », « dossiers ».")
    frequency = fields.Selection(FREQUENCIES, "Fréquence", required=True, default="trimestrielle", tracking=True)
    direction_id = fields.Many2one("arp.caps.direction", "Direction responsable", required=True, tracking=True, index=True)
    source = fields.Text("Source des données", tracking=True)
    improvement = fields.Selection(
        DIRECTIONS_OF_IMPROVEMENT, "Sens d'amélioration", required=True, default="hausse", tracking=True,
    )
    input_mode = fields.Selection(INPUT_MODES, "Mode de saisie", required=True, default="direct", tracking=True)
    numerator_label = fields.Char("Libellé du numérateur", tracking=True)
    denominator_label = fields.Char("Libellé du dénominateur", tracking=True)
    attachment_required = fields.Boolean(
        "Justificatif obligatoire", tracking=True,
        help="Si coché, une saisie ne peut pas être envoyée pour validation sans pièce justificative.",
    )
    first_year = fields.Integer(
        "Suivi depuis l'année", required=True, tracking=True,
        default=lambda self: fields.Date.context_today(self).year,
        help="Les saisies sont préparées pour chaque période à partir de cette année.",
    )
    baseline_value = fields.Float(
        "Valeur de référence", digits=(16, 2), tracking=True,
        help="Situation de départ, à laquelle on compare les valeurs saisies. Pour un pourcentage, "
             "écrivez 25,5 pour 25,5 %.",
    )
    baseline_year = fields.Integer(
        "Année de référence", tracking=True,
        help="Année de la valeur de référence. Sans année, l'indicateur n'a pas de valeur de référence.",
    )
    has_baseline = fields.Boolean("Valeur de référence connue", compute="_compute_has_baseline")
    target_ids = fields.One2many("arp.caps.target", "indicator_id", string="Cibles annuelles")
    note = fields.Text("Remarques")

    _code_unique = models.Constraint("UNIQUE (code)", "Ce code est déjà utilisé par un autre indicateur.")

    @api.depends("code", "name")
    def _compute_display_name(self):
        for indicator in self:
            indicator.display_name = "%s – %s" % (indicator.code, indicator.name) if indicator.code else indicator.name

    @api.constrains("input_mode", "numerator_label", "denominator_label")
    def _check_ratio_labels(self):
        for indicator in self:
            if indicator.input_mode == "ratio" and not (indicator.numerator_label and indicator.denominator_label):
                raise ValidationError(
                    "L'indicateur %s se saisit en numérateur et dénominateur : "
                    "donnez un libellé à chacun pour guider la saisie." % indicator.code
                )

    @api.depends("baseline_year")
    def _compute_has_baseline(self):
        for indicator in self:
            indicator.has_baseline = bool(indicator.baseline_year)

    @api.constrains("baseline_value", "baseline_year")
    def _check_baseline(self):
        for indicator in self:
            if indicator.baseline_value and not indicator.baseline_year:
                raise ValidationError(
                    "Indiquez l'année de la valeur de référence de l'indicateur %s." % indicator.code
                )
            if indicator.baseline_year and not 2000 <= indicator.baseline_year <= 2100:
                raise ValidationError("L'année de référence doit être comprise entre 2000 et 2100.")

    @api.constrains("first_year")
    def _check_first_year(self):
        for indicator in self:
            if not 2000 <= indicator.first_year <= 2100:
                raise ValidationError("L'année de début du suivi doit être comprise entre 2000 et 2100.")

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
        raise UserError("Un indicateur ne se supprime pas : archivez-le pour garder son historique.")

    def get_target(self, year):
        """Cible de l'année ``year``, ou ``None`` s'il n'y en a pas."""
        self.ensure_one()
        target = self.target_ids.filtered(lambda t: t.year == year)[:1]
        return target.value if target else None


class ArpCapsTarget(models.Model):
    _name = "arp.caps.target"
    _description = "Cible annuelle d'un indicateur"
    _order = "indicator_id, year"

    indicator_id = fields.Many2one("arp.caps.indicator", "Indicateur", required=True, ondelete="restrict", index=True)
    year = fields.Integer("Année", required=True)
    value = fields.Float("Cible", required=True, digits=(16, 2))
    note = fields.Char("Remarque")

    _indicator_year_unique = models.Constraint(
        "UNIQUE (indicator_id, year)", "Une seule cible par indicateur et par année."
    )

    @api.model_create_multi
    def create(self, vals_list):
        targets = super().create(vals_list)
        for target in targets:
            target.indicator_id.message_post(body="Cible %s fixée à %s." % (target.year, target._fmt(target.value)))
        return targets

    def write(self, vals):
        old = {t.id: (t.year, t.value) for t in self}
        res = super().write(vals)
        for target in self:
            old_year, old_value = old[target.id]
            if (old_year, old_value) != (target.year, target.value):
                target.indicator_id.message_post(
                    body="Cible modifiée : %s = %s (auparavant %s = %s)."
                    % (target.year, target._fmt(target.value), old_year, target._fmt(old_value))
                )
        return res

    def unlink(self):
        raise UserError("Une cible ne se supprime pas : modifiez sa valeur, la modification est tracée.")

    @staticmethod
    def _fmt(value):
        return ("%.2f" % value).rstrip("0").rstrip(".").replace(".", ",")
