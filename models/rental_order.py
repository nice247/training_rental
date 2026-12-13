from email.policy import default

from odoo import fields, models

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
        domain=[('category_id.name','=','Customer')],
    )
    start_date = fields.Date(string='Start Date')
    end_date = fields.Date(string='End Date')
    status = fields.Selection([
        ('draft', 'Draft'),
        ('confirmed', 'Confirmed'),
        ('done', 'Done'),
        ('cancel', 'Cancelled')
    ])
    line_ids = fields.One2many('rental.order.line', 'order_id', string='Equipments')

class RentalOrderLine(models.Model):
    _name = 'rental.order.line'
    _description = 'Rental Order Line'
    order_id = fields.Many2one(
        'rental.order',
        required=True,
    )
    equipment_id = fields.Many2one('rental.equipment', required=True)
    quantity = fields.Float(string='Quantity', default=1)

    daily_rate = fields.Float(string='Daily Rate')