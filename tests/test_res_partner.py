from odoo.tests import tagged

from .common import RentalCommon


@tagged('post_install', '-at_install')
class TestResPartner(RentalCommon):
    """Test the rental field and actions added to partners."""

    def test_rental_count(self):
        """The rental count matches the orders of each customer."""
        self._create_order([(self.drill, 1, 1)])
        self._create_order([(self.saw, 1, 1)])
        self._create_order(customer=self.other_customer)
        self.assertEqual(self.customer.rental_count, 2)
        self.assertEqual(self.other_customer.rental_count, 1)

    def test_rental_count_is_zero_without_orders(self):
        """A partner without orders has a rental count of zero."""
        partner = self.env['res.partner'].create({'name': 'No Rentals'})
        self.assertEqual(partner.rental_count, 0)

    def test_rental_count_on_multiple_partners(self):
        """The rental count is computed correctly on several partners at once."""
        self._create_order()
        partners = self.customer | self.other_customer
        self.assertEqual(partners.mapped('rental_count'), [1, 0])

    def test_smart_button_action(self):
        """The smart button opens the orders of the customer."""
        action = self.customer.get_rental_count_view()
        self.assertEqual(action['res_model'], 'rental.order')
        self.assertEqual(action['domain'], [('customer_id', '=', self.customer.id)])
        self.assertEqual(action['context']['default_customer_id'], self.customer.id)