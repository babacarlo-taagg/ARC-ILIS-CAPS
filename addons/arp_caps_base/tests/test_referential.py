from psycopg2 import IntegrityError

from odoo.exceptions import AccessError, UserError, ValidationError
from odoo.tests import TransactionCase, new_test_user, tagged
from odoo.tools import mute_logger


@tagged("post_install", "-at_install")
class TestReferential(TransactionCase):
    """Les indicateurs utilisés ici sont fictifs (codes TEST-...)."""

    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls.direction = cls.env["arp.caps.direction"].create({"code": "dtest", "name": "Direction test"})
        cls.indicator = cls.env["arp.caps.indicator"].create({
            "code": " test-01 ",
            "name": "Indicateur fictif",
            "direction_id": cls.direction.id,
            "frequency": "trimestrielle",
            "value_type": "pourcentage",
            "unit": "%",
        })

    def test_codes_are_normalised(self):
        self.assertEqual(self.direction.code, "DTEST")
        self.assertEqual(self.indicator.code, "TEST-01")
        self.assertEqual(self.indicator.display_name, "TEST-01 – Indicateur fictif")

    def test_code_is_unique(self):
        with mute_logger("odoo.sql_db"), self.assertRaises(IntegrityError), self.cr.savepoint():
            self.env["arp.caps.indicator"].create({
                "code": "TEST-01", "name": "Doublon", "direction_id": self.direction.id,
            })

    def test_nothing_is_deleted(self):
        with self.assertRaises(UserError):
            self.indicator.unlink()
        with self.assertRaises(UserError):
            self.direction.unlink()
        target = self.env["arp.caps.target"].create({"indicator_id": self.indicator.id, "year": 2025, "value": 90})
        with self.assertRaises(UserError):
            target.unlink()
        self.indicator.action_archive()
        self.assertFalse(self.indicator.active)

    def test_targets_are_traced(self):
        target = self.env["arp.caps.target"].create({"indicator_id": self.indicator.id, "year": 2025, "value": 90})
        target.value = 95
        bodies = self.indicator.message_ids.mapped("body")
        self.assertTrue(any("Cible 2025 fixée à 90" in b for b in bodies))
        self.assertTrue(any("2025 = 95 (auparavant 2025 = 90)" in b for b in bodies))
        self.assertEqual(self.indicator.get_target(2025), 95)
        self.assertIsNone(self.indicator.get_target(2030))

    def test_baseline(self):
        self.assertFalse(self.indicator.has_baseline)
        with self.assertRaises(ValidationError):
            self.indicator.baseline_value = 25.5
        with self.assertRaises(ValidationError):
            self.indicator.write({"baseline_value": 25.5, "baseline_year": 1999})
        self.indicator.write({"baseline_value": 25.5, "baseline_year": 2019})
        self.assertTrue(self.indicator.has_baseline)
        self.env.flush_all()
        self.env.cr.precommit.run()  # le suivi des champs est écrit à la validation
        tracked = self.indicator.message_ids.tracking_value_ids.field_id.mapped("name")
        self.assertIn("baseline_value", tracked)
        self.assertIn("baseline_year", tracked)
        # Une référence nulle est une vraie référence, dès lors que l'année est connue.
        self.indicator.baseline_value = 0
        self.assertTrue(self.indicator.has_baseline)

    def test_ratio_needs_labels(self):
        with self.assertRaises(ValidationError):
            self.indicator.input_mode = "ratio"
        self.indicator.write({"input_mode": "ratio", "numerator_label": "Lots conformes", "denominator_label": "Lots contrôlés"})

    def test_agent_reads_but_cannot_edit_referential(self):
        agent = new_test_user(self.env, "agent_ref", groups="arp_caps_base.group_agent")
        self.assertEqual(self.indicator.with_user(agent).name, "Indicateur fictif")
        with self.assertRaises(AccessError):
            self.indicator.with_user(agent).name = "Modifié"
        me = new_test_user(self.env, "me_ref", groups="arp_caps_base.group_me")
        self.indicator.with_user(me).name = "Modifié par le suivi-évaluation"

    def test_caps_users_only_see_the_caps_app(self):
        agent = new_test_user(self.env, "agent_menu", groups="arp_caps_base.group_agent")
        root = self.env.ref("arp_caps_base.menu_root")
        menus = self.env["ir.ui.menu"].with_user(agent).load_menus(debug=False)
        app_ids = menus["root"]["children"]
        self.assertEqual(app_ids, [root.id])
        agent.arp_full_interface = True
        self.env.registry.clear_cache()
        menus = self.env["ir.ui.menu"].with_user(agent).load_menus(debug=False)
        self.assertIn(root.id, menus["root"]["children"])
