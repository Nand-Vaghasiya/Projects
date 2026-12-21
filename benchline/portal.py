from odoo import fields, http
from odoo.http import request
from odoo.addons.portal.controllers.portal import CustomerPortal


class MyRepairs(CustomerPortal):
    @http.route('/my/repairs', type='http', auth='user', website=True, methods=['GET'])
    def list_repairs(self):
        # No caller-provided record IDs. Restrict the read to the exact customer.
        orders = request.env['repair.order'].sudo().search([
            ('partner_id', '=', request.env.user.partner_id.id),
            ('fault', '!=', False),
        ], order='create_date desc', limit=50)
        states = dict(orders._fields['state']._description_selection(request.env))
        rows = [dict(reference=o.name, product=o.product_id.name, status=states[o.state],
                     updated=fields.Date.to_string(o.write_date),
                     result=o.resolution if o.state == 'done' else '') for o in orders]
        values = self._prepare_portal_layout_values()
        values.update(rows=rows, page_name='my_repairs')
        return request.render('benchline.my_repairs', values)
