from email.policy import default

from odoo import fields, models

class RentalOrder(models.Model):
    _name = 'rental.order'
    _description = 'Rental Order'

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
