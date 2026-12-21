"""Run once via odoo-bin shell in an isolated demo database with demo users."""
from odoo import fields
from datetime import timedelta

Order = env['repair.order']  # noqa: F821  (odoo shell)
if Order.search_count([('fault', '!=', False)]):
    raise RuntimeError("Only use a new demo database without existing Benchline repairs")
admin = env.ref('base.user_admin')
partner = env['res.partner'].create({'name': 'Kite Studio'})
for i, (name, category) in enumerate([
    ('Orion 14 • Creator notebook', 'power'), ('NovaView 27 • IPS monitor', 'display'),
    ('Atlas Workstation', 'thermal'), ('Sonic USB-C dock', 'board'),
    ('Terra Mini • Desktop', 'power'), ('Vista 24 • Studio display', 'display'),
    ('Helio 16 • Workstation', 'thermal'), ('Arc wireless keyboard', 'other'),
    ('Volt 90W adapter', 'power'),
]):
    product = env['product.product'].create({'name': name})
    order = Order.create({'partner_id': partner.id, 'fault': category, 'product_id': product.id,
                          'user_id': admin.id if i % 3 else False,
                          'priority': '1' if i < 4 else '0',
                          'schedule_date': fields.Datetime.now().replace(minute=0, second=0)
                                           + timedelta(hours=i+1)})
    if i % 3:
        order.action_validate()
    if i % 3 == 2:
        order.action_repair_start()
    # Stagger deadlines in the sample only.
    order.due_at = fields.Datetime.now() + timedelta(minutes=115*i - 150)
env.cr.commit()
