from odoo.tests.common import TransactionCase
from odoo.exceptions import ValidationError


class TestMaterialPlan(TransactionCase):
    def test_recompute(self):
        obj = self.env['material.plan'].create({'name': 'Test'})
        obj.action_plan()
        self.assertIn('Bolt,66,12,0,60,6,4', obj.output)
        self.assertEqual(obj.horizon, 8)
        obj.links += '\nBolt,Kit,1'
        self.assertFalse(obj.output)
        with self.assertRaises(ValidationError):
            obj.action_plan()
