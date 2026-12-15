from odoo import api, fields, models, tools
from odoo.exceptions import ValidationError


class RentalEquipment(models.Model):
    _name = 'rental.equipment'
    _description = 'Rental Equipment'
    _inherit = ['mail.thread', 'mail.activity.mixin']

    name = fields.Char(
        string='Equipment Name',
        required=True
    )
    code = fields.Char(
        string='Equipment Code',
        required=True
    )
    daily_rate = fields.Float(
        string='Daily Rate'
    )
    status = fields.Selection(
        [
            ('available', 'Available'),
            ('rented', 'Rented'),
            ('reserved', 'Reserved'),
            ('maintenance', 'Maintenance')
        ], string='Status')
    active = fields.Boolean(string='Active')
    tag_ids = fields.Many2many('equipment.tag')
    _chek_code = models.Constraint(
        'UNIQUE(code)',
        'Equipment Code must be unique'
    )

    def action_maintenance(self):
        for equipment in self:
            equipment.status = 'maintenance'

    def action_available(self):
        for equipment in self:
            equipment.status = 'available'

    @api.constrains('daily_rate')
    def _check_daily_rate(self):
        for equipment in self:
            if equipment.daily_rate <= 0:
                raise ValidationError("Daily rate must be greater than 0")


class EquipmentTag(models.Model):
    _name = 'equipment.tag'
    _description = 'Equipment Tag'
    name = fields.Char()
    color = fields.Integer()
