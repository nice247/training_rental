from odoo import fields, models, api
from odoo.exceptions import ValidationError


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

    @api.model_create_multi
    def create(self, vals_list):
        for vals in vals_list:
            if vals.get('name', 'New') == 'New':
                vals['name'] = self.env['ir.sequence'].next_by_code('rental.order') or 'New'
        return super(RentalOrder, self).create(vals_list)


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
