from odoo.tests import TransactionCase


class RentalCommon(TransactionCase):
    """Shared data for the rental tests."""

    @classmethod
    def setUpClass(cls):
        """Create the customers and the equipment used by the tests."""
        super().setUpClass()
        customer_tag = cls.env['res.partner.category'].create({'name': 'Customer'})
        cls.customer = cls.env['res.partner'].create({
            'name': 'Test Customer',
            'category_id': [(4, customer_tag.id)],
        })
        cls.other_customer = cls.env['res.partner'].create({
            'name': 'Other Customer',
            'category_id': [(4, customer_tag.id)],
        })
        Equipment = cls.env['rental.equipment']
        cls.drill = Equipment.create({'name': 'Drill', 'code': 'DRL-01', 'daily_rate': 50.0})
        cls.saw = Equipment.create({'name': 'Saw', 'code': 'SAW-01', 'daily_rate': 30.0})

    @classmethod
    def _create_order(cls, lines=None, customer=None):
        """Create a draft order. `lines` is a list of (equipment, quantity, days)."""
        lines = lines if lines is not None else [(cls.drill, 1, 1)]
        return cls.env['rental.order'].create({
            'customer_id': (customer or cls.customer).id,
            'line_ids': [(0, 0, {
                'equipment_id': equipment.id,
                'quantity': quantity,
                'rental_days': days,
            }) for equipment, quantity, days in lines],
        })