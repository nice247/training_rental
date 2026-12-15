from odoo import fields, models, api
from odoo.exceptions import ValidationError, UserError


class RentalOrder(models.Model):
    _name = 'rental.order'
    _description = 'Rental Order'
    _inherit = ['mail.thread', 'mail.activity.mixin']

    name = fields.Char(
        string='Reference',
        default='New'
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
        default=fields.Date.today(),
        readonly=True
    )
    customer_order_count = fields.Integer(
        compute='_compute_customer_order_count'
    )

    @api.depends('line_ids.amount')
    def _compute_total_price(self):
        for order in self:
            order.total_price = sum(order.line_ids.mapped('amount'))

    def action_confirm(self):
        for order in self:
            for line in order.line_ids:
                if line.equipment_id.status not in 'available':
                    raise ValidationError("Equipment not available at the moment")
                line.equipment_id.status = 'reserved'
            order.status = 'confirmed'

    def action_cancel(self):
        for order in self:
            order.status = 'cancel'
            for line in order.line_ids:
                line.equipment_id.status = 'available'

    def action_done(self):
        for order in self:
            order.status = 'done'
            for line in order.line_ids:
                line.equipment_id.status = 'rented'

    def action_related_customer(self):
        self.ensure_one()
        return {
            'type': 'ir.actions.act_window',
            'name': 'Customer Orders',
            'res_model': 'rental.order',
            'view_mode': 'list,form',
            'domain': [('customer_id', '=', self.customer_id.id)],
            'context': {'default_customer_id': self.customer_id.id},
        }

    @api.depends('customer_id')
    def _compute_customer_order_count(self):
        for order in self:
            order.customer_order_count = self.env['rental.order'].search_count(
                [('customer_id', '=', order.customer_id.id)]
            ) if order.customer_id else 0

    @api.model_create_multi
    def create(self, vals_list):
        for vals in vals_list:
            if vals.get('name', 'New') == 'New':
                vals['name'] = self.env['ir.sequence'].next_by_code('rental.order') or 'New'
        return super(RentalOrder, self).create(vals_list)

    def unlink(self):
        for order in self:
            if order.status != 'draft':
                raise UserError(
                    f"You cannot delete order {order.name} because it is not in Draft state. "
                "Cancel it instead."
                )
        return super().unlink()


class RentalOrderLine(models.Model):
    _name = 'rental.order.line'
    _description = 'Rental Order Line'
    order_id = fields.Many2one(
        'rental.order',
        required=True,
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
    )

    @api.depends('daily_rate', 'quantity')
    def _compute_amount(self):
        for line in self:
            line.amount = line.quantity * line.daily_rate * line.rental_days
