from datetime import timedelta

from psycopg2 import IntegrityError

from odoo import fields
from odoo.exceptions import UserError, ValidationError
from odoo.tests import HttpCase, TransactionCase, new_test_user, tagged
from odoo.tools import mute_logger


class TestBench(TransactionCase):
    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls.customer = cls.env['res.partner'].create({'name': 'Orbit Office'})
        cls.item = cls.env['product.product'].create({
            'name': 'Notebook', 'is_storable': True, 'tracking': 'serial'})
        cls.serial = cls.env['stock.lot'].create({
            'product_id': cls.item.id, 'name': 'BX-0042', 'service_until': fields.Date.today()})
        cls.start = fields.Datetime.now().replace(minute=0, second=0) + timedelta(days=1)
        cls.staff = [new_test_user(cls.env, login=login, groups='stock.group_stock_user')
                     for login in ('tech_alex', 'tech_jules')]
        for user in cls.staff:
            cls.env['benchline.technician'].create({'user_id': user.id, 'skill': 'power'})

    def ticket(self, **kwargs):
        return self.env['repair.order'].create({
            'product_id': self.item.id, 'partner_id': self.customer.id, 'fault': 'power',
            'lot_id': self.serial.id, 'schedule_date': self.start, **kwargs})

    def close(self, ticket):
        ticket.write({'findings': 'Loose contact', 'resolution': 'Socket replaced',
                      'qc_function': True, 'state': 'done'})

    def test_warranty_boundary(self):
        order = self.ticket()
        order.action_apply_coverage()
        self.assertTrue(order.under_warranty)
        self.serial.service_until -= timedelta(days=1)
        order.action_apply_coverage()
        self.assertFalse(order.under_warranty)

    def test_missing_serial(self):
        with self.assertRaises(UserError):
            self.ticket(lot_id=False).action_apply_coverage()

    def test_due_at(self):
        order = self.ticket()
        self.assertEqual(order.due_at - order.create_date, timedelta(hours=48))
        order.priority = '1'
        self.assertEqual(order.due_at - order.create_date, timedelta(hours=4))

    def test_dispatch_load_and_capacity(self):
        first, second, third = self.ticket(), self.ticket(), self.ticket()
        first.action_dispatch()
        second.action_dispatch()
        self.assertNotEqual(first.user_id, second.user_id)
        with self.assertRaises(UserError):
            third.action_dispatch()
        first.action_repair_cancel()
        third.action_dispatch()
        self.assertEqual(third.user_id, first.user_id)

    def test_load_across_hours(self):
        first = self.ticket()
        first.action_dispatch()
        second = self.ticket(schedule_date=self.start + timedelta(hours=1))
        second.action_dispatch()
        self.assertNotEqual(first.user_id, second.user_id)

    @mute_logger('odoo.sql_db')
    def test_database_rejects_double_booking(self):
        self.ticket(user_id=self.staff[0].id, booked=True)
        with self.assertRaises(IntegrityError), self.cr.savepoint():
            self.ticket(user_id=self.staff[0].id, booked=True)
            self.env.flush_all()

    def test_wrong_skill(self):
        with self.assertRaises(ValidationError):
            self.ticket(user_id=self.staff[0].id, booked=True, fault='board')

    def test_fractional_slot(self):
        with self.assertRaises(UserError):
            self.ticket(schedule_date=self.start + timedelta(minutes=10)).action_dispatch()

    def test_release_gate(self):
        with self.assertRaises(ValidationError):
            self.ticket().write({'state': 'done'})

    def test_recurrence(self):
        first = self.ticket()
        self.close(first)
        first.closed_at = fields.Datetime.now() - timedelta(days=1)
        again = self.ticket()
        self.assertTrue(first.lot_id and again.lot_id, "serial missing")
        self.assertEqual(again.previous_id, first)
        with self.assertRaises(ValidationError):
            self.close(again)
        again.qc_stress = True
        self.close(again)
        self.assertTrue(again.closed_at)
        self.assertFalse(self.ticket(fault='thermal').previous_id)

    def test_old_repair_excluded(self):
        old = self.ticket()
        self.close(old)
        old.closed_at = fields.Datetime.now() - timedelta(days=91)
        self.assertFalse(self.ticket().previous_id)

    def test_queue(self):
        order = self.ticket()
        entries = self.env['repair.order'].service_queue()
        self.assertIn(order.id, [entry['id'] for entry in entries])
        order.action_repair_cancel()
        self.assertNotIn(order.id, [entry['id'] for entry in order.service_queue()])

    def test_alert_idempotency(self):
        order = self.ticket(user_id=self.staff[0].id)
        order.due_at = fields.Datetime.now() - timedelta(minutes=30)
        order._cron_escalate()
        order._cron_escalate()
        self.assertTrue(order.escalated)
        self.assertEqual(len(order.activity_ids), 1)

    def test_report_excludes_notes(self):
        order = self.ticket(findings='private123')
        html, _ = self.env['ir.actions.report']._render_qweb_html(
            'benchline.print_report', order.ids)
        self.assertIn(order.name.encode(), html)
        self.assertNotIn(b'private123', html)

    def test_native_repair_cycle(self):
        item = self.env['product.product'].create({'name': 'Dock'})
        order = self.ticket(product_id=item.id, lot_id=False, findings='Loose connector',
                            resolution='Replaced', qc_function=True)
        order.action_validate()
        order.action_repair_start()
        order.action_repair_end()
        self.assertEqual(order.state, 'done')
        self.assertTrue(order.closed_at)




@tagged('post_install', '-at_install')
class TestServicePortal(HttpCase):
    def test_only_own_repairs(self):
        visitor = new_test_user(self.env, login='visit_bench', groups='base.group_portal')
        other = self.env['res.partner'].create({'name': 'Another customer'})
        product = self.env['product.product'].create({'name': 'Workshop battery'})
        own, hidden = self.env['repair.order'].create([
            {'fault': 'power', 'product_id': product.id, 'partner_id': partner.id,
             'findings': 'INTERNAL-ONLY', 'resolution': 'UNAPPROVED-TEXT'}
            for partner in [visitor.partner_id, other]
        ])
        self.authenticate('visit_bench', 'visit_bench')
        result = self.url_open('/my/repairs')
        self.assertEqual(result.status_code, 200)
        self.assertIn(own.name, result.text)
        self.assertNotIn(hidden.name, result.text)
        self.assertNotIn('INTERNAL-ONLY', result.text)
        self.assertNotIn('UNAPPROVED-TEXT', result.text)
