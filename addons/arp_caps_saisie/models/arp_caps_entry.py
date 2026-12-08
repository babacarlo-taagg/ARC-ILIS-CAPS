from datetime import timedelta

from odoo import api, fields, models
from odoo.exceptions import AccessError, UserError
from odoo.tools import float_repr

from odoo.addons.arp_caps_base.models.periods import FREQUENCIES, get_period, periods_of_year
from odoo.addons.arp_caps_base.models.res_users import GROUP_AGENT, GROUP_MANAGER, GROUP_ME, GROUP_SG

STATES = [
    ("a_saisir", "À saisir"),
    ("debute", "Débuté"),
    ("en_cours", "En cours de validation"),
    ("valide", "Validé"),
]

TARGET_STATUSES = [
    ("atteinte", "Cible atteinte"),
    ("non_atteinte", "Cible non atteinte"),
    ("sans_cible", "Pas de cible"),
    ("non_renseigne", "Pas encore saisi"),
]

ORIGINS = [("saisie", "Saisie sur la plateforme"), ("import", "Import de l'historique")]

# Champs que la personne qui saisit peut modifier, et dont chaque changement est journalisé.
VALUE_FIELDS = ("value", "numerator", "denominator", "comment", "attachment_ids")
# Champs fixés à la création : une saisie ne change jamais d'indicateur ni de période.
IDENTITY_FIELDS = ("indicator_id", "year", "period_index", "frequency", "period_code",
                   "period_label", "date_start", "date_end")
# Champs que seuls les boutons du circuit de validation modifient.
WORKFLOW_FIELDS = ("state", "submitted_by_id", "submitted_on", "validated_by_id", "validated_on",
                   "was_submitted", "return_reason", "origin", "deadline")

DEFAULT_DELAY_DAYS = 15
EMPTY = "(vide)"


class ArpCapsEntry(models.Model):
    _name = "arp.caps.entry"
    _description = "Saisie d'un indicateur pour une période"
    _inherit = ["mail.thread"]
    _order = "date_end desc, indicator_code"
    _rec_names_search = ["indicator_code", "indicator_name", "period_label"]

    # --- Indicateur et période (fixés à la création) ---
    indicator_id = fields.Many2one("arp.caps.indicator", "Indicateur", required=True, readonly=True,
                                   index=True, ondelete="restrict")
    indicator_code = fields.Char(related="indicator_id.code", string="Code", store=True)
    indicator_name = fields.Char(related="indicator_id.name", string="Intitulé")
    category = fields.Selection(related="indicator_id.category", store=True)
    direction_id = fields.Many2one(related="indicator_id.direction_id", store=True, index=True)
    definition = fields.Text(related="indicator_id.definition")
    calculation_method = fields.Text(related="indicator_id.calculation_method")
    unit = fields.Char(related="indicator_id.unit")
    value_type = fields.Selection(related="indicator_id.value_type")
    input_mode = fields.Selection(related="indicator_id.input_mode")
    numerator_label = fields.Char(related="indicator_id.numerator_label")
    denominator_label = fields.Char(related="indicator_id.denominator_label")
    improvement = fields.Selection(related="indicator_id.improvement")
    attachment_required = fields.Boolean(related="indicator_id.attachment_required")
    baseline_value = fields.Float(related="indicator_id.baseline_value")
    baseline_year = fields.Integer(related="indicator_id.baseline_year")
    has_baseline = fields.Boolean(related="indicator_id.has_baseline")

    frequency = fields.Selection(FREQUENCIES, "Fréquence", required=True, readonly=True)
    year = fields.Integer("Année", required=True, readonly=True, index=True)
    period_index = fields.Integer("N° de période", required=True, readonly=True)
    period_code = fields.Char("Code de période", required=True, readonly=True, index=True,
                              help="Format des périodes DHIS2 : 202503, 2025Q1, 2025S1, 2025.")
    period_label = fields.Char("Période", required=True, readonly=True)
    date_start = fields.Date("Début de période", required=True, readonly=True)
    date_end = fields.Date("Fin de période", required=True, readonly=True)
    deadline = fields.Date("Date limite de saisie", readonly=True)

    # --- Ce que saisit la direction ---
    value = fields.Float("Valeur", digits=(16, 2))
    numerator = fields.Float("Numérateur", digits=(16, 2))
    denominator = fields.Float("Dénominateur", digits=(16, 2))
    comment = fields.Text("Commentaire")
    attachment_ids = fields.Many2many("ir.attachment", "arp_caps_entry_attachment_rel", "entry_id",
                                      "attachment_id", string="Pièces justificatives")
    correction_reason = fields.Text(
        "Motif de la correction",
        help="Obligatoire pour modifier une valeur déjà envoyée pour validation. Il est conservé dans le journal.",
    )

    # --- Circuit de validation ---
    state = fields.Selection(STATES, "Statut", required=True, default="a_saisir", readonly=True,
                             index=True, tracking=True)
    origin = fields.Selection(ORIGINS, "Origine", required=True, default="saisie", readonly=True)
    was_submitted = fields.Boolean("Déjà envoyée", readonly=True)
    submitted_by_id = fields.Many2one("res.users", "Envoyée par", readonly=True)
    submitted_on = fields.Datetime("Envoyée le", readonly=True)
    validated_by_id = fields.Many2one("res.users", "Validée par", readonly=True)
    validated_on = fields.Datetime("Validée le", readonly=True)
    return_reason = fields.Text("Motif du dernier renvoi", readonly=True)
    revision_ids = fields.One2many("arp.caps.entry.revision", "entry_id", string="Journal des modifications",
                                   readonly=True)
    is_late = fields.Boolean("En retard", compute="_compute_is_late", search="_search_is_late")

    # --- Comparaison à la cible ---
    has_target = fields.Boolean("Cible définie", compute="_compute_target", store=True)
    target_value = fields.Float("Cible de l'année", compute="_compute_target", store=True, digits=(16, 2))
    achievement = fields.Float("Taux d'atteinte (%)", compute="_compute_target", store=True, digits=(16, 1))
    target_status = fields.Selection(TARGET_STATUSES, "Atteinte de la cible", compute="_compute_target",
                                     store=True)

    # --- Boutons visibles pour la personne connectée ---
    can_submit = fields.Boolean(compute="_compute_permissions")
    can_validate = fields.Boolean(compute="_compute_permissions")
    can_return = fields.Boolean(compute="_compute_permissions")
    can_reopen = fields.Boolean(compute="_compute_permissions")

    _indicator_period_unique = models.Constraint(
        "UNIQUE (indicator_id, period_code)", "Il existe déjà une saisie de cet indicateur pour cette période."
    )

    # ------------------------------------------------------------------
    # Calculs
    # ------------------------------------------------------------------
    @api.depends("indicator_code", "period_label")
    def _compute_display_name(self):
        for entry in self:
            entry.display_name = "%s – %s" % (entry.indicator_code or "", entry.period_label or "")

    def _compute_is_late(self):
        today = fields.Date.context_today(self)
        for entry in self:
            entry.is_late = entry.state in ("a_saisir", "debute") and bool(entry.deadline) and entry.deadline < today

    def _search_is_late(self, operator, value):
        if operator not in ("=", "!=") or not isinstance(value, bool):
            raise UserError("Recherche non prise en charge.")
        late = ["&", ("state", "in", ("a_saisir", "debute")), ("deadline", "<", fields.Date.context_today(self))]
        return late if (operator == "=") == value else ["!"] + late

    @api.depends("value", "state", "year", "indicator_id.improvement",
                 "indicator_id.target_ids.year", "indicator_id.target_ids.value")
    def _compute_target(self):
        for entry in self:
            target = entry.indicator_id.get_target(entry.year) if entry.indicator_id else None
            entry.has_target = target is not None
            entry.target_value = target or 0.0
            if entry.state == "a_saisir":
                entry.achievement, entry.target_status = 0.0, "non_renseigne"
            elif target is None:
                entry.achievement, entry.target_status = 0.0, "sans_cible"
            else:
                met, rate = self._achievement(entry.value, target, entry.indicator_id.improvement)
                entry.achievement = rate
                entry.target_status = "atteinte" if met else "non_atteinte"

    @staticmethod
    def _achievement(value, target, improvement):
        """(cible atteinte ?, taux d'atteinte en %). Au-delà de 100 %, la cible est dépassée."""
        if improvement == "baisse":
            met = value <= target
            rate = (target / value * 100.0) if value else 100.0
        else:
            met = value >= target
            rate = (value / target * 100.0) if target else (100.0 if met else 0.0)
        return met, rate

    @api.depends_context("uid")
    @api.depends("state", "direction_id", "submitted_by_id")
    def _compute_permissions(self):
        for entry in self:
            can_enter = entry._user_can_enter()
            can_check = entry._user_can_validate()
            entry.can_submit = entry.state in ("a_saisir", "debute") and can_enter
            entry.can_validate = (entry.state == "en_cours" and can_check
                                  and entry.submitted_by_id != self.env.user)
            entry.can_return = entry.state == "en_cours" and can_check
            entry.can_reopen = entry.state == "valide" and can_check

    @api.onchange("numerator", "denominator")
    def _onchange_ratio(self):
        if self.input_mode == "ratio":
            self.value = self._ratio_value(self.numerator, self.denominator, self.value_type)

    @staticmethod
    def _ratio_value(numerator, denominator, value_type):
        if not denominator:
            return 0.0
        ratio = numerator / denominator
        return ratio * 100.0 if value_type == "pourcentage" else ratio

    # ------------------------------------------------------------------
    # Droits
    # ------------------------------------------------------------------
    def _user_can_enter(self):
        self.ensure_one()
        user = self.env.user
        if self.env.su or user.has_group(GROUP_ME):
            return True
        return user.has_group(GROUP_AGENT) and self.direction_id in user.arp_direction_ids

    def _user_can_validate(self):
        self.ensure_one()
        user = self.env.user
        if self.env.su or user.has_group(GROUP_ME):
            return True
        return user.has_group(GROUP_MANAGER) and self.direction_id in user.arp_direction_ids

    # ------------------------------------------------------------------
    # Création, écriture, suppression
    # ------------------------------------------------------------------
    @api.model
    def _period_vals(self, indicator, year, index):
        period = get_period(indicator.frequency, year, index)
        delay = int(self.env["ir.config_parameter"].sudo().get_param(
            "arp_caps.delai_saisie_jours", DEFAULT_DELAY_DAYS))
        return {
            "indicator_id": indicator.id,
            "frequency": indicator.frequency,
            "year": year,
            "period_index": index,
            "period_code": period.code,
            "period_label": period.label,
            "date_start": period.date_start,
            "date_end": period.date_end,
            "deadline": period.date_end + timedelta(days=delay),
        }

    @api.model_create_multi
    def create(self, vals_list):
        indicators = self.env["arp.caps.indicator"]
        for vals in vals_list:
            indicator = indicators.browse(vals["indicator_id"])
            index = vals.get("period_index") or 1
            vals.update(self._period_vals(indicator, vals["year"], index))
        return super().create(vals_list)

    def write(self, vals):
        internal = self.env.context.get("arp_caps_workflow")
        if not internal:
            locked = set(vals) & set(IDENTITY_FIELDS + WORKFLOW_FIELDS)
            if locked:
                raise UserError("Ces informations ne se modifient pas directement ; utilisez les boutons "
                                "du circuit de validation.")
        changed = [f for f in VALUE_FIELDS if f in vals]
        if not changed or internal:
            return super().write(vals)

        for entry in self:
            if entry.state in ("en_cours", "valide"):
                raise UserError("La saisie %s est %s : elle ne peut plus être modifiée. Pour la corriger, "
                                "demandez à votre responsable de la renvoyer ou de la rouvrir."
                                % (entry.display_name, entry._state_label().lower()))
            if not entry._user_can_enter():
                raise AccessError("Vous ne pouvez saisir que les indicateurs de vos directions.")
            if entry.was_submitted and not (vals.get("correction_reason") or entry.correction_reason):
                raise UserError("Cette saisie a déjà été envoyée pour validation : indiquez le motif de la "
                                "correction avant d'enregistrer.")
        before = {entry.id: entry._snapshot() for entry in self}
        res = super().write(vals)
        workflow = self.with_context(arp_caps_workflow=True)
        for entry in workflow:
            logged = list(changed)
            if entry.input_mode == "ratio":
                entry.value = self._ratio_value(entry.numerator, entry.denominator, entry.value_type)
                logged = [f for f in logged if f != "value"]
                if {"numerator", "denominator"} & set(logged):
                    logged.append("value")
            else:
                logged = [f for f in logged if f not in ("numerator", "denominator")]
            reason = entry.correction_reason or ""
            entry._log_changes(before[entry.id], entry._snapshot(empty=False), reason, logged)
            if entry.state == "a_saisir":
                entry._set_state("debute", reason, log=False)
        return res

    def unlink(self):
        raise UserError("Une saisie ne se supprime jamais : corrigez-la, l'ancienne valeur et le motif "
                        "sont conservés dans le journal.")

    # ------------------------------------------------------------------
    # Journal (ALCOA+ : attribuable, daté, rien n'est effacé)
    # ------------------------------------------------------------------
    def _state_label(self, state=None):
        return dict(STATES)[state or self.state]

    def _fmt_number(self, number):
        return float_repr(number, 2).replace(".", ",")

    def _snapshot(self, empty=None):
        """Valeurs lisibles des champs journalisés. Tant que rien n'a été saisi,
        les nombres sont « (vide) » et non 0."""
        self.ensure_one()
        if empty is None:
            empty = self.state == "a_saisir"
        return {
            "value": EMPTY if empty else self._fmt_number(self.value),
            "numerator": EMPTY if empty else self._fmt_number(self.numerator),
            "denominator": EMPTY if empty else self._fmt_number(self.denominator),
            "comment": self.comment or EMPTY,
            "attachment_ids": ", ".join(self.attachment_ids.sorted("id").mapped("name")) or EMPTY,
        }

    def _log_changes(self, before, after, reason, fnames):
        """Écrit une ligne de journal par champ de ``fnames`` qui a changé."""
        self.ensure_one()
        lines = []
        for fname in fnames:
            if before[fname] != after[fname]:
                lines.append({
                    "entry_id": self.id,
                    "kind": "valeur",
                    "field_label": self._fields[fname].string,
                    "old_value": before[fname],
                    "new_value": after[fname],
                    "reason": reason,
                    "user_id": self.env.user.id,
                })
        if lines:
            self.env["arp.caps.entry.revision"].sudo().create(lines)

    def _set_state(self, new_state, reason="", extra=None, log=True):
        """Change le statut et l'écrit dans le journal."""
        for entry in self.with_context(arp_caps_workflow=True):
            old_state = entry.state
            entry.write(dict(extra or {}, state=new_state))
            if log:
                self.env["arp.caps.entry.revision"].sudo().create({
                    "entry_id": entry.id,
                    "kind": "statut",
                    "field_label": "Statut",
                    "old_value": entry._state_label(old_state),
                    "new_value": entry._state_label(new_state),
                    "reason": reason or "",
                    "user_id": self.env.user.id,
                })

    # ------------------------------------------------------------------
    # Circuit de validation
    # ------------------------------------------------------------------
    def action_submit(self):
        for entry in self:
            if entry.state not in ("a_saisir", "debute"):
                raise UserError("La saisie %s a déjà été envoyée." % entry.display_name)
            if not entry._user_can_enter():
                raise AccessError("Vous ne pouvez envoyer que les saisies de vos directions.")
            if entry.input_mode == "ratio" and not entry.denominator:
                raise UserError("Indiquez le %s : il ne peut pas être nul." % (entry.denominator_label or "dénominateur"))
            if entry.attachment_required and not entry.attachment_ids:
                raise UserError("Cet indicateur demande une pièce justificative : ajoutez-la avant d'envoyer.")
            if entry.state == "a_saisir":
                # Envoyer la valeur affichée sans la retoucher (par exemple 0) vaut saisie : on la trace.
                entry._log_changes(entry._snapshot(), entry._snapshot(empty=False), "", ["value"])
            reason = entry.correction_reason or ""
            entry._set_state("en_cours", reason, {
                "submitted_by_id": self.env.user.id,
                "submitted_on": fields.Datetime.now(),
                "was_submitted": True,
                "correction_reason": False,
                "validated_by_id": False,
                "validated_on": False,
            })
            entry.message_post(body="Saisie envoyée pour validation : %s %s." % (
                entry._fmt_number(entry.value), entry.unit or ""))
        return True

    def action_validate(self):
        for entry in self:
            if entry.state != "en_cours":
                raise UserError("Seule une saisie en cours de validation peut être validée.")
            if not entry._user_can_validate():
                raise AccessError("Vous ne pouvez valider que les saisies de vos directions.")
            if entry.submitted_by_id == self.env.user and not self.env.su:
                raise UserError("Vous avez envoyé cette saisie : une autre personne doit la valider.")
            entry._set_state("valide", "", {
                "validated_by_id": self.env.user.id,
                "validated_on": fields.Datetime.now(),
            })
            entry.message_post(body="Saisie validée.")
        return True

    def _do_return(self, reason):
        """Renvoi à la personne qui a saisi, avec un motif."""
        for entry in self:
            if entry.state != "en_cours":
                raise UserError("Seule une saisie en cours de validation peut être renvoyée.")
            if not entry._user_can_validate():
                raise AccessError("Vous ne pouvez renvoyer que les saisies de vos directions.")
            entry._set_state("debute", reason, {"return_reason": reason})
            entry.message_post(body="Saisie renvoyée pour correction. Motif : %s" % reason)

    def _do_reopen(self, reason):
        """Réouverture d'une saisie validée, pour correction, avec un motif."""
        for entry in self:
            if entry.state != "valide":
                raise UserError("Seule une saisie validée peut être rouverte.")
            if not entry._user_can_validate():
                raise AccessError("Vous ne pouvez rouvrir que les saisies de vos directions.")
            entry._set_state("debute", reason, {
                "return_reason": reason,
                "correction_reason": reason,
                "validated_by_id": False,
                "validated_on": False,
            })
            entry.message_post(body="Saisie validée rouverte pour correction. Motif : %s" % reason)

    def _open_reason_wizard(self, action):
        self.ensure_one()
        return {
            "type": "ir.actions.act_window",
            "name": "Renvoyer pour correction" if action == "return" else "Rouvrir pour correction",
            "res_model": "arp.caps.entry.reason",
            "view_mode": "form",
            "target": "new",
            "context": {"default_entry_id": self.id, "default_action": action},
        }

    def action_open_return_wizard(self):
        return self._open_reason_wizard("return")

    def action_open_reopen_wizard(self):
        return self._open_reason_wizard("reopen")

    # ------------------------------------------------------------------
    # Préparation des saisies attendues
    # ------------------------------------------------------------------
    @api.model
    def _prepare_entries(self, indicators=None, today=None):
        """Crée une saisie « À saisir » pour chaque période terminée de chaque
        indicateur actif, depuis son année de début de suivi."""
        today = today or fields.Date.context_today(self)
        if indicators is None:
            indicators = self.env["arp.caps.indicator"].sudo().search([])
        existing = {
            (row["indicator_id"][0], row["period_code"])
            for row in self.sudo().search_read([("indicator_id", "in", indicators.ids)],
                                               ["indicator_id", "period_code"])
        }
        vals_list = []
        for indicator in indicators.filtered("active"):
            for year in range(indicator.first_year, today.year + 1):
                for period in periods_of_year(indicator.frequency, year):
                    if period.date_end >= today:
                        break
                    if (indicator.id, period.code) not in existing:
                        vals_list.append({"indicator_id": indicator.id, "year": year,
                                          "period_index": period.index})
        return self.sudo().create(vals_list)

    @api.model
    def _cron_prepare_entries(self):
        self._prepare_entries()

    # ------------------------------------------------------------------
    # Accueil selon le rôle
    # ------------------------------------------------------------------
    @api.model
    def action_home(self):
        user = self.env.user
        if user.has_group(GROUP_MANAGER) and self.search_count([("state", "=", "en_cours")]):
            xmlid = "arp_caps_saisie.action_entry_to_validate"
        elif user.has_group(GROUP_AGENT):
            xmlid = "arp_caps_saisie.action_entry_todo"
        elif user.has_group(GROUP_SG):
            xmlid = "arp_caps_saisie.action_entry_all"
        else:
            xmlid = "arp_caps_saisie.action_entry_todo"
        return self.env["ir.actions.act_window"]._for_xml_id(xmlid)
