from odoo import _, api, fields, models
from odoo.exceptions import UserError, ValidationError


class RentalOrder(models.Model):
    _name = 'rental.order'
    _description = 'Rental Order'
    _inherit = ['mail.thread', 'mail.activity.mixin']

    name = fields.Char(
        string='Reference',
        default='New',
        copy=False
    )
    customer_id = fields.Many2one(
        'res.partner',
        string='Customer',
        required=True,
        domain=[('category_id.name', '=', 'Customer')],
    )
    status = fields.Selection([
        ('draft', 'Draft'),
        ('confirmed', 'Confirmed'),
        ('done', 'Done'),
        ('cancel', 'Cancelled')
    ], required=True, default='draft')
    line_ids = fields.One2many(
        'rental.order.line',
        'order_id',
        string='Equipments'
    )
    total_price = fields.Float(
        compute='_compute_total_price',
        string='Total Price',
        store=True
    )
    order_date = fields.Datetime(
        default=fields.Datetime.now,
        readonly=True
    )
    customer_order_count = fields.Integer(
        compute='_compute_customer_order_count'
    )

    @api.depends('line_ids.amount')
    def _compute_total_price(self):
        """Compute the order total as the sum of its line amounts."""
        for order in self:
            order.total_price = sum(order.line_ids.mapped('amount'))

    @api.depends('customer_id')
    def _compute_customer_order_count(self):
        """Count the orders of each customer using one grouped query."""
        data = self.env['rental.order']._read_group(
            [('customer_id', 'in', self.customer_id.ids)],
            groupby=['customer_id'],
            aggregates=['__count'],
        )
        counts = {customer.id: count for customer, count in data}
        for order in self:
            order.customer_order_count = counts.get(order.customer_id.id, 0)

    def action_confirm(self):
        """Reserve the equipment of each order and mark it as confirmed."""
        for order in self:
            for line in order.line_ids:
                if line.equipment_id.status != 'available':
                    raise ValidationError(_(
                        "Equipment '%s' is not available at the moment.",
                        line.equipment_id.name,
                    ))
                line.equipment_id.status = 'reserved'
            order.status = 'confirmed'

    def action_cancel(self):
        """Cancel the order and release its equipment if it was reserved."""
        for order in self:
            if order.status == 'confirmed':
                order.line_ids.equipment_id.status = 'available'
            order.status = 'cancel'

    def action_done(self):
        """Mark the order as done and set its equipment as rented."""
        for order in self:
            order.status = 'done'
            order.line_ids.equipment_id.status = 'rented'

    def action_related_customer(self):
        """Open the list of all orders belonging to the same customer."""
        self.ensure_one()
        return {
            'type': 'ir.actions.act_window',
            'name': _('Customer Orders'),
            'res_model': 'rental.order',
            'view_mode': 'list,form',
            'domain': [('customer_id', '=', self.customer_id.id)],
            'context': {'default_customer_id': self.customer_id.id},
        }

    @api.model_create_multi
    def create(self, vals_list):
        """Assign a sequence reference to every new order."""
        for vals in vals_list:
            if vals.get('name', 'New') == 'New':
                vals['name'] = self.env['ir.sequence'].next_by_code('rental.order') or 'New'
        return super().create(vals_list)

    def unlink(self):
        """Allow deleting draft orders only."""
        for order in self:
            if order.status != 'draft':
                raise UserError(_(
                    "You cannot delete order %s because it is not in Draft state. "
                    "Cancel it instead.",
                    order.name,
                ))
        return super().unlink()


class RentalOrderLine(models.Model):
    _name = 'rental.order.line'
    _description = 'Rental Order Line'

    order_id = fields.Many2one(
        'rental.order',
        required=True,
        ondelete='cascade',
    )
    equipment_id = fields.Many2one(
        'rental.equipment',
        required=True
    )
    quantity = fields.Integer(
        string='Quantity',
        default=1
    )
    daily_rate = fields.Float(
        related='equipment_id.daily_rate',
        string='Daily Rate',
        readonly=True,
        store=True
    )
    amount = fields.Float(
        compute='_compute_amount',
        string='Amount',
        store=True
    )
    rental_days = fields.Integer(
        string='Rental Days',
        default=1
    )

    @api.depends('daily_rate', 'quantity', 'rental_days')
    def _compute_amount(self):
        """Compute the line amount as quantity x daily rate x days."""
        for line in self:
            line.amount = line.quantity * line.daily_rate * line.rental_days

    @api.constrains('quantity', 'rental_days')
    def _check_positive_values(self):
        """Ensure quantity and rental days are greater than zero."""
        for line in self:
            if line.quantity <= 0 or line.rental_days <= 0:
                raise ValidationError(_("Quantity and rental days must be greater than 0."))