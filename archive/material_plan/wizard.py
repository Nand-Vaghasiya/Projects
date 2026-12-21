from odoo import fields, models
from odoo.exceptions import ValidationError

from . import engine


class MaterialPlan(models.TransientModel):
    _name = 'material.plan'
    _description = 'Material requirements scenario'
    _rec_name = 'name'

    name = fields.Char(required=True, default='Assembly scenario')
    items = fields.Text(required=True, default=engine.SAMPLE)
    links = fields.Text(required=True, default=engine.LINKS)
    output = fields.Text(readonly=True, copy=False)
    horizon = fields.Integer(string='Completion time (days)', readonly=True, copy=False)

    def write(self, vals):
        if 'items' in vals or 'links' in vals:
            vals = dict(vals, output=False, horizon=0)
        return super().write(vals)

    def action_plan(self):
        self.ensure_one()
        try:
            results = engine.plan(self.items, self.links)
        except ValueError as exc:
            raise ValidationError(str(exc)) from exc
        self.write({'output': engine.format_rows(results),
                    'horizon': max(row['days'] for row in results)})
        return {'type': 'ir.actions.act_window', 'name': self.name,
                'res_model': self._name, 'res_id': self.id, 'view_mode': 'form',
                'target': 'current'}
