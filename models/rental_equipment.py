from odoo import api, fields, models, tools


class RentalEquipment(models.Model):
    _name = 'rental.equipment'
    _description = 'Rental Equipment'

    name = fields.Char(
        string='Equipment Name',
        required=True
    )
    daily_rate = fields.Float(
        string='Daily Rate'
    )
    status = fields.Selection(
        [
            ('available', 'Available'),
            ('rented', 'Rented'),
            ('maintenance', 'Maintenance')
        ], string='Status')
    active = fields.Boolean(string='Active')
