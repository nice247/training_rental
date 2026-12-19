from odoo.tests import tagged

from .common import RentalCommon


@tagged('post_install', '-at_install')
class TestResPartner(RentalCommon):

    def test_rental_count(self):
        self._create_order([(self.drill, 1, 1)])
        self._create_order([(self.saw, 1, 1)])
        self._create_order(customer=self.other_customer)
        self.assertEqual(self.customer.rental_count, 2)
        self.assertEqual(self.other_customer.rental_count, 1)

    def test_rental_count_is_zero_without_orders(self):
        partner = self.env['res.partner'].create({'name': 'No Rentals'})
        self.assertEqual(partner.rental_count, 0)

    def test_rental_count_on_multiple_partners(self):
        self._create_order()
        partners = self.customer | self.other_customer
        self.assertEqual(partners.mapped('rental_count'), [1, 0])

    def test_smart_button_action(self):
        action = self.customer.get_rental_count_view()
        self.assertEqual(action['res_model'], 'rental.order')
        self.assertEqual(action['domain'], [('customer_id', '=', self.customer.id)])
        self.assertEqual(action['context']['default_customer_id'], self.customer.id)
