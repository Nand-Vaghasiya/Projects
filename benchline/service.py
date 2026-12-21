from datetime import timedelta

from odoo import api, fields, models, _
from odoo.exceptions import UserError, ValidationError

FAULTS = [('power', 'Power & charging'), ('display', 'Display'), ('thermal', 'Cooling'),
          ('board', 'Mainboard'), ('other', 'Other')]
OPEN = ('draft', 'confirmed', 'under_repair')


class Lot(models.Model):
    _inherit = 'stock.lot'

    service_until = fields.Date('Warranty expires', copy=False)


class Technician(models.Model):
    _name = 'benchline.technician'
    _description = 'Service technician qualification'
    _rec_name = 'user_id'
    _check_company_auto = True

    user_id = fields.Many2one('res.users', required=True, check_company=True,
                              domain=[('share', '=', False)], ondelete='cascade')
    skill = fields.Selection(FAULTS, required=True)
    company_id = fields.Many2one('res.company', required=True, default=lambda self: self.env.company)
    _qualification = models.Constraint('unique(company_id,user_id,skill)', 'Qualification already exists.')

    @api.constrains('user_id')
    def _check_technician(self):
        for rec in self:
            if rec.user_id.share or not rec.user_id.has_group('stock.group_stock_user'):
                raise ValidationError(_('Technicians need Inventory access.'))


class Repair(models.Model):
    _inherit = 'repair.order'

    fault = fields.Selection(FAULTS, string='Fault category', copy=False, tracking=True)
    findings = fields.Text('Diagnosis', copy=False)
    resolution = fields.Text('Customer summary', copy=False)
    qc_function = fields.Boolean('Functional check', copy=False, tracking=True)
    qc_stress = fields.Boolean('Extended load test', copy=False, tracking=True)
    due_at = fields.Datetime(compute='_service_metrics', store=True, index=True)
    previous_id = fields.Many2one('repair.order', compute='_previous', string='Last matching repair')
    closed_at = fields.Datetime(readonly=True, copy=False)
    booked = fields.Boolean('Reserve one hour', copy=False, tracking=True)
    escalated = fields.Boolean(copy=False, readonly=True)
    _slot = models.UniqueIndex(
        "(user_id, schedule_date) WHERE booked AND state NOT IN ('cancel','done')",
        'This technician is already booked for that hour.')

    @api.depends('create_date', 'fault', 'priority')
    def _service_metrics(self):
        for rec in self:
            rec.due_at = (rec.create_date + timedelta(hours=4 if rec.priority == '1' else 48)
                          if rec.fault and rec.create_date else False)

    @api.depends('lot_id', 'fault', 'create_date', 'company_id')
    def _previous(self):
        for rec in self:
            rec.previous_id = False
            if rec.lot_id and rec.fault and rec.create_date:
                rec.previous_id = self.search([
                    ('company_id', '=', rec.company_id.id), ('lot_id', '=', rec.lot_id.id),
                    ('fault', '=', rec.fault), ('state', '=', 'done'),
                    ('id', '!=', rec._origin.id or 0),
                    ('closed_at', '>=', rec.create_date - timedelta(days=90)),
                    ('closed_at', '<=', rec.create_date),
                ], order='closed_at desc, id desc', limit=1)

    def action_apply_coverage(self):
        self.ensure_one()
        if not self.lot_id.service_until:
            raise UserError(_('Record the serial number and its warranty expiry first.'))
        self.under_warranty = self.lot_id.service_until >= fields.Date.to_date(self.create_date)

    def _technicians(self):
        self.ensure_one()
        return self.env['benchline.technician'].search([
            ('company_id', '=', self.company_id.id), ('skill', '=', self.fault),
            ('user_id.active', '=', True)]).user_id

    @api.constrains('booked', 'user_id', 'schedule_date', 'company_id', 'fault')
    def _validate_slot(self):
        for rec in self.filtered(lambda r: r.booked and r.state in OPEN):
            slot = rec.schedule_date
            if not rec.fault or not rec.user_id or rec.user_id not in rec._technicians():
                raise ValidationError(_('Choose a technician qualified for this fault.'))
            if slot.minute or slot.second:
                raise ValidationError(_('Bookings start on the UTC hour.'))

    def action_dispatch(self):
        self.ensure_one()
        self.check_access('write')
        if self.state not in OPEN or not self.fault:
            raise UserError(_('Select an open repair with a fault category.'))
        slot = self.schedule_date
        if slot.minute or slot.second:
            raise UserError(_('Select a slot on the UTC hour, for example 10:30 in India.'))
        techs = self._technicians()
        # Count work across companies without returning other companies' records.
        domain = [('id', '!=', self.id), ('user_id', 'in', techs.ids),
                  ('state', 'in', OPEN), ('booked', '=', True)]
        busy = self.sudo().search(domain + [('schedule_date', '=', slot)]).user_id.ids
        available = [u.id for u in techs if u.id not in busy]
        if not available:
            raise UserError(_('No qualified technician is free. Try another hour.'))
        loads = {u.id: count for u, count in self.sudo()._read_group(
            domain, ['user_id'], ['__count'])}
        self.write({'user_id': min(available, key=lambda uid: (loads.get(uid, 0), uid)),
                    'booked': True})

    @api.constrains('state', 'fault', 'findings', 'resolution', 'qc_function', 'qc_stress', 'lot_id')
    def _quality_gate(self):
        for rec in self.filtered(lambda r: r.fault and r.state == 'done'):
            if not ((rec.findings or '').strip() and (rec.resolution or '').strip() and rec.qc_function):
                raise ValidationError(_('Complete diagnosis, customer summary and functional check.'))
            if rec.previous_id and not rec.qc_stress:
                raise ValidationError(_('Repeat fault within 90 days. Run the extended load test.'))

    def write(self, vals):
        if vals.get('state') == 'done':
            vals = dict(vals, closed_at=fields.Datetime.now())
        elif vals.get('state') in OPEN:
            vals = dict(vals, closed_at=False)
        return super().write(vals)

    @api.model
    def _cron_escalate(self):
        late = self.search([('state', 'in', OPEN), ('due_at', '<', fields.Datetime.now()),
                            ('escalated', '=', False), ('user_id', '!=', False)], limit=200)
        for rec in late:
            rec.activity_schedule('mail.mail_activity_data_todo', user_id=rec.user_id.id,
                                  summary=_('Overdue repair – review promised completion'))
            rec.escalated = True

    @api.model
    def service_queue(self):
        now = fields.Datetime.now()
        tickets = self.search([('fault', '!=', False), ('state', 'in', OPEN)],
                              order='due_at, id', limit=100)
        labels = dict(self._fields['fault']._description_selection(self.env))
        return [dict(id=r.id, name=r.name, item=r.product_id.display_name or '—',
                     fault=labels[r.fault], owner=r.user_id.name or _('Unassigned'),
                     step=r.state, repeat=bool(r.previous_id), booked=r.booked,
                     minutes=int((r.due_at - now).total_seconds() // 60),
                     parts=r.parts_availability or '') for r in tickets]
