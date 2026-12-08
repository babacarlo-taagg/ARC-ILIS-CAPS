import base64
from datetime import date

from odoo.exceptions import AccessError, UserError
from odoo.tests import Form, TransactionCase, new_test_user, tagged


@tagged("post_install", "-at_install")
class TestWorkflow(TransactionCase):
    """Saisie, circuit de validation et journal. Indicateurs et directions fictifs."""

    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        Direction = cls.env["arp.caps.direction"]
        cls.dir_a = Direction.create({"code": "DTA", "name": "Direction test A"})
        cls.dir_b = Direction.create({"code": "DTB", "name": "Direction test B"})
        cls.agent = new_test_user(cls.env, "agent_a", name="Agent A", groups="arp_caps_base.group_agent")
        cls.agent_b = new_test_user(cls.env, "agent_b", name="Agent B", groups="arp_caps_base.group_agent")
        cls.manager = new_test_user(cls.env, "resp_a", name="Responsable A", groups="arp_caps_base.group_manager")
        cls.me = new_test_user(cls.env, "se", name="Suivi-évaluation", groups="arp_caps_base.group_me")
        cls.sg = new_test_user(cls.env, "sg", name="Secrétaire général", groups="arp_caps_base.group_sg")
        cls.agent.arp_direction_ids = cls.dir_a
        cls.manager.arp_direction_ids = cls.dir_a
        cls.agent_b.arp_direction_ids = cls.dir_b

        Indicator = cls.env["arp.caps.indicator"]
        cls.ind = Indicator.create({
            "code": "TEST-01", "name": "Taux fictif", "direction_id": cls.dir_a.id,
            "frequency": "trimestrielle", "value_type": "pourcentage", "unit": "%",
            "first_year": 2025, "improvement": "hausse",
            "target_ids": [(0, 0, {"year": 2025, "value": 80})],
        })
        cls.ind_ratio = Indicator.create({
            "code": "TEST-02", "name": "Ratio fictif", "direction_id": cls.dir_a.id,
            "frequency": "annuelle", "value_type": "pourcentage", "unit": "%", "first_year": 2024,
            "input_mode": "ratio", "numerator_label": "Dossiers traités", "denominator_label": "Dossiers reçus",
        })
        cls.ind_b = Indicator.create({
            "code": "TEST-03", "name": "Délai fictif", "direction_id": cls.dir_b.id,
            "frequency": "mensuelle", "value_type": "jours", "unit": "jours", "first_year": 2025,
            "improvement": "baisse", "target_ids": [(0, 0, {"year": 2025, "value": 30})],
        })
        cls.Entry = cls.env["arp.caps.entry"]
        cls.Entry._prepare_entries(cls.ind | cls.ind_ratio | cls.ind_b, today=date(2025, 8, 10))
        cls.q1 = cls.Entry.search([("indicator_id", "=", cls.ind.id), ("period_code", "=", "2025Q1")])

    # ------------------------------------------------------------------
    def _revisions(self, entry, kind=None):
        revs = entry.revision_ids
        return revs.filtered(lambda r: r.kind == kind) if kind else revs

    def _submit_value(self, entry, value, user=None):
        entry.with_user(user or self.agent).value = value
        entry.with_user(user or self.agent).action_submit()

    # --- Préparation des saisies -------------------------------------
    def test_entries_prepared_for_ended_periods_only(self):
        codes = self.Entry.search([("indicator_id", "=", self.ind.id)]).mapped("period_code")
        self.assertEqual(sorted(codes), ["2025Q1", "2025Q2"], "T3 2025 n'est pas terminé le 10 août")
        self.assertEqual(self.q1.state, "a_saisir")
        self.assertEqual(self.q1.deadline, date(2025, 4, 15), "fin de période + 15 jours")
        self.assertEqual(self.q1.period_label, "T1 2025")
        ratio_codes = self.Entry.search([("indicator_id", "=", self.ind_ratio.id)]).mapped("period_code")
        self.assertEqual(ratio_codes, ["2024"])
        self.assertEqual(len(self.Entry.search([("indicator_id", "=", self.ind_b.id)])), 7)
        again = self.Entry._prepare_entries(self.ind | self.ind_ratio | self.ind_b, today=date(2025, 8, 10))
        self.assertFalse(again, "pas de doublon")

    def test_archived_indicator_gets_no_new_entries(self):
        self.ind.action_archive()
        self.assertFalse(self.Entry._prepare_entries(self.ind, today=date(2025, 12, 31)))

    # --- Saisie et journal --------------------------------------------
    def test_first_entry_is_attributed_and_dated(self):
        self.q1.with_user(self.agent).write({"value": 85.5, "comment": "Données du registre"})
        self.assertEqual(self.q1.state, "debute")
        rev = self._revisions(self.q1, "valeur").filtered(lambda r: r.field_label == "Valeur")
        self.assertEqual((rev.old_value, rev.new_value, rev.user_id), ("(vide)", "85,50", self.agent))
        self.assertTrue(rev.date)
        self.assertTrue(self._revisions(self.q1).filtered(lambda r: r.field_label == "Commentaire"))

    def test_zero_sent_without_typing_is_logged(self):
        self.q1.with_user(self.agent).action_submit()
        rev = self._revisions(self.q1, "valeur")
        self.assertEqual((rev.old_value, rev.new_value), ("(vide)", "0,00"))
        self.assertEqual(self.q1.state, "en_cours")

    def test_agents_only_see_their_directions(self):
        self.assertEqual(self.Entry.with_user(self.agent_b).search([]).indicator_id, self.ind_b)
        with self.assertRaises(AccessError):
            self.q1.with_user(self.agent_b).write({"value": 10})
        self.assertEqual(len(self.Entry.with_user(self.sg).search([])), 10, "le SG voit tout")
        with self.assertRaises(AccessError):
            self.q1.with_user(self.sg).write({"value": 10})

    def test_workflow_fields_cannot_be_forced(self):
        with self.assertRaises(UserError):
            self.q1.with_user(self.agent).write({"state": "valide"})
        with self.assertRaises(UserError):
            self.q1.with_user(self.me).write({"year": 2024})

    def test_nothing_is_deleted(self):
        self.q1.with_user(self.agent).value = 50
        with self.assertRaises(UserError):
            self.q1.with_user(self.me).unlink()
        with self.assertRaises(UserError):
            self.q1.sudo().unlink()
        rev = self.q1.revision_ids[:1]
        with self.assertRaises(UserError):
            rev.sudo().write({"new_value": "falsifié"})
        with self.assertRaises(UserError):
            rev.sudo().unlink()

    # --- Circuit de validation -----------------------------------------
    def test_submit_then_validate(self):
        self._submit_value(self.q1, 85)
        self.assertEqual((self.q1.state, self.q1.submitted_by_id), ("en_cours", self.agent))
        with self.assertRaises(UserError):
            self.q1.with_user(self.agent).value = 90
        self.assertFalse(self.q1.with_user(self.agent).can_validate)
        with self.assertRaises(AccessError):
            self.q1.with_user(self.agent).action_validate()
        self.assertTrue(self.q1.with_user(self.manager).can_validate)
        self.q1.with_user(self.manager).action_validate()
        self.assertEqual((self.q1.state, self.q1.validated_by_id), ("valide", self.manager))
        statuses = self._revisions(self.q1, "statut").mapped("new_value")
        self.assertEqual(sorted(statuses), ["En cours de validation", "Validé"])

    def test_nobody_validates_their_own_entry(self):
        self._submit_value(self.q1, 85, user=self.manager)
        self.assertFalse(self.q1.with_user(self.manager).can_validate)
        with self.assertRaises(UserError):
            self.q1.with_user(self.manager).action_validate()
        self.q1.with_user(self.me).action_validate()
        self.assertEqual(self.q1.state, "valide")

    def test_manager_of_other_direction_cannot_validate(self):
        manager_b = new_test_user(self.env, "resp_b", groups="arp_caps_base.group_manager")
        manager_b.arp_direction_ids = self.dir_b
        self._submit_value(self.q1, 85)
        with self.assertRaises(AccessError):
            self.q1.with_user(manager_b).action_validate()

    def test_return_requires_reason_and_keeps_history(self):
        self._submit_value(self.q1, 85)
        wizard = Form(self.env["arp.caps.entry.reason"].with_user(self.manager).with_context(
            default_entry_id=self.q1.id, default_action="return"))
        wizard.reason = "Le chiffre ne correspond pas au registre"
        wizard.save().action_confirm()
        self.assertEqual(self.q1.state, "debute")
        self.assertEqual(self.q1.return_reason, "Le chiffre ne correspond pas au registre")
        # Correction sans motif : refusée.
        with self.assertRaises(UserError):
            self.q1.with_user(self.agent).value = 78
        self.q1.with_user(self.agent).write({"value": 78, "correction_reason": "Erreur de report"})
        last = self._revisions(self.q1, "valeur").sorted("id")[-1]
        self.assertEqual((last.old_value, last.new_value, last.reason), ("85,00", "78,00", "Erreur de report"))
        self.q1.with_user(self.agent).action_submit()
        self.assertFalse(self.q1.correction_reason, "le motif est vidé après l'envoi")
        status = self._revisions(self.q1, "statut").filtered(lambda r: r.new_value == "Débuté")
        self.assertEqual(status.reason, "Le chiffre ne correspond pas au registre")

    def test_returned_entry_can_be_resent_unchanged(self):
        """L'agent qui maintient sa valeur la renvoie telle quelle, sans motif de correction."""
        self._submit_value(self.q1, 85)
        self.q1.with_user(self.manager)._do_return("Merci de vérifier")
        self.q1.with_user(self.agent).message_post(body="La valeur est confirmée par le registre.")
        self.q1.with_user(self.agent).action_submit()
        self.assertEqual((self.q1.state, self.q1.value), ("en_cours", 85))

    def test_empty_reason_is_refused(self):
        self._submit_value(self.q1, 85)
        wizard = self.env["arp.caps.entry.reason"].with_user(self.manager).create(
            {"entry_id": self.q1.id, "action": "return", "reason": "   "})
        with self.assertRaises(UserError):
            wizard.action_confirm()

    def test_reopen_validated_entry(self):
        self._submit_value(self.q1, 85)
        self.q1.with_user(self.manager).action_validate()
        with self.assertRaises(AccessError):
            self.q1.with_user(self.agent)._do_reopen("essai")
        self.q1.with_user(self.manager)._do_reopen("Rapport d'inspection rectifié")
        self.assertEqual((self.q1.state, self.q1.validated_by_id.id), ("debute", False))
        self.q1.with_user(self.agent).value = 82
        last = self._revisions(self.q1, "valeur").sorted("id")[-1]
        self.assertEqual((last.old_value, last.new_value, last.reason), ("85,00", "82,00", "Rapport d'inspection rectifié"))

    # --- Ratio, cibles, retards, justificatifs ------------------------
    def test_ratio_computes_percentage(self):
        entry = self.Entry.search([("indicator_id", "=", self.ind_ratio.id)])
        with self.assertRaises(UserError):
            entry.with_user(self.agent).action_submit()
        entry.with_user(self.agent).write({"numerator": 45, "denominator": 60})
        self.assertAlmostEqual(entry.value, 75.0)
        labels = self._revisions(entry, "valeur").mapped("field_label")
        self.assertIn("Valeur", labels)
        self.assertIn("Dénominateur", labels)

    def test_target_achievement(self):
        self.q1.with_user(self.agent).value = 60
        self.assertEqual(self.q1.target_status, "non_atteinte")
        self.assertAlmostEqual(self.q1.achievement, 75.0)
        self.q1.with_user(self.agent).value = 88
        self.assertEqual(self.q1.target_status, "atteinte")
        jan = self.Entry.search([("indicator_id", "=", self.ind_b.id), ("period_code", "=", "202501")])
        jan.with_user(self.agent_b).value = 40
        self.assertEqual(jan.target_status, "non_atteinte", "délai : plus bas est mieux")
        self.assertAlmostEqual(jan.achievement, 75.0)
        no_target = self.Entry.search([("indicator_id", "=", self.ind_ratio.id)])
        no_target.with_user(self.agent).write({"numerator": 1, "denominator": 2})
        self.assertEqual(no_target.target_status, "sans_cible")

    def test_baseline_shown_on_entry(self):
        self.assertFalse(self.q1.has_baseline)
        self.ind.write({"baseline_value": 62, "baseline_year": 2023})
        self.assertTrue(self.q1.with_user(self.agent).has_baseline)
        self.assertEqual((self.q1.baseline_value, self.q1.baseline_year), (62, 2023))

    def test_late_entries(self):
        late = self.Entry.search([("is_late", "=", True), ("indicator_id", "=", self.ind.id)])
        self.assertEqual(late, self.Entry.search([("indicator_id", "=", self.ind.id)]),
                         "aujourd'hui, T1 et T2 2025 sont hors délai")
        self._submit_value(self.q1, 85)
        self.assertFalse(self.q1.is_late, "une saisie envoyée n'est plus en retard")

    def test_attachments(self):
        self.ind.attachment_required = True
        self.q1.with_user(self.agent).value = 85
        with self.assertRaises(UserError):
            self.q1.with_user(self.agent).action_submit()
        att = self.env["ir.attachment"].with_user(self.agent).create({
            "name": "registre.pdf", "datas": base64.b64encode(b"%PDF-1.4 test"),
            "res_model": "arp.caps.entry", "res_id": self.q1.id,
        })
        self.q1.with_user(self.agent).attachment_ids = [(4, att.id)]
        rev = self._revisions(self.q1, "valeur").filtered(lambda r: r.field_label == "Pièces justificatives")
        self.assertEqual(rev.new_value, "registre.pdf")
        with self.assertRaises(UserError):
            att.sudo().unlink()
        self.q1.with_user(self.agent).action_submit()
        self.assertEqual(self.q1.state, "en_cours")

    # --- Accueil ---------------------------------------------------------
    def test_home_action_by_role(self):
        home = self.env.ref("arp_caps_saisie.action_server_home")
        self.assertEqual(self.agent.action_id.id, home.id)
        self.assertEqual(self.Entry.with_user(self.agent).action_home()["name"], "Mes saisies à faire")
        self.assertEqual(self.Entry.with_user(self.sg).action_home()["name"], "Toutes les saisies")
        self._submit_value(self.q1, 85)
        self.assertEqual(self.Entry.with_user(self.manager).action_home()["name"], "À valider")

    def test_read_only_sg_can_open_home(self):
        """Défaut trouvé au navigateur : l'action d'accueil exigeait le droit d'écriture."""
        home = self.env.ref("arp_caps_saisie.action_server_home")
        self.assertEqual(self.sg.action_id.id, home.id)
        result = home.with_user(self.sg).run()
        self.assertEqual(result["name"], "Toutes les saisies")
