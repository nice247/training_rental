from odoo import _, fields, models


class ResPartner(models.Model):
    _inherit = 'res.partner'

    rental_count = fields.Integer(
        compute='_compute_rental_count',
        string='Number of Rentals'
    )

    def _compute_rental_count(self):
        """Compute the number of rental orders of each customer in one query."""
        data = self.env['rental.order']._read_group(
            [('customer_id', 'in', self.ids)],
            groupby=['customer_id'],
            aggregates=['__count'],
        )
        counts = {customer.id: count for customer, count in data}
        for customer in self:
            customer.rental_count = counts.get(customer.id, 0)

    def get_rental_count_view(self):
        """Open the rental orders of this customer."""
        self.ensure_one()
        return {
            'type': 'ir.actions.act_window',
            'name': _('Rentals - %s', self.display_name),
            'res_model': 'rental.order',
            'view_mode': 'list,form',
            'domain': [('customer_id', '=', self.id)],
            'context': {'default_customer_id': self.id},
            'target': 'current',
        }