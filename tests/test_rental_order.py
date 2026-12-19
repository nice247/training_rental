from odoo.exceptions import UserError, ValidationError
from odoo.tests import tagged

from .common import RentalCommon


@tagged('post_install', '-at_install')
class TestRentalOrder(RentalCommon):

    # ------------------------------------------------------------ Amounts
    """Test the rental order, its lines and its workflow."""
    def test_line_amount_and_order_total(self):
        """Line amounts and the order total are computed correctly."""
        order = self._create_order([(self.drill, 2, 3), (self.saw, 1, 4)])
        drill_line, saw_line = order.line_ids
        self.assertEqual(drill_line.amount, 2 * 50.0 * 3)
        self.assertEqual(saw_line.amount, 1 * 30.0 * 4)
        self.assertEqual(order.total_price, 300.0 + 120.0)

    def test_total_updates_when_line_changes(self):
        """The order total follows the changes made on a line."""
        order = self._create_order([(self.drill, 1, 1)])
        order.line_ids.rental_days = 5
        self.assertEqual(order.total_price, 250.0)

    def test_line_values_must_be_positive(self):
        """Zero or negative quantity and rental days are rejected."""
        for quantity, days in ((0, 1), (1, 0), (-1, 1)):
            with self.assertRaises(ValidationError):
                self._create_order([(self.drill, quantity, days)])

    # ---------------------------------------------------------- Reference
    def test_sequence_reference(self):
        """Each new order gets its own sequence reference."""
        order = self._create_order()
        self.assertNotEqual(order.name, 'New')
        self.assertNotEqual(order.name, self._create_order().name)

    # ----------------------------------------------------------- Workflow
    def test_confirm_reserves_equipment(self):
        """Confirming an order reserves its equipment."""
        order = self._create_order([(self.drill, 1, 1), (self.saw, 1, 1)])
        order.action_confirm()
        self.assertEqual(order.status, 'confirmed')
        self.assertEqual(self.drill.status, 'reserved')
        self.assertEqual(self.saw.status, 'reserved')

    def test_confirm_fails_if_equipment_unavailable(self):
        """Confirming fails when a piece of equipment is not available."""
        self.drill.action_maintenance()
        order = self._create_order()
        with self.assertRaises(ValidationError):
            order.action_confirm()

    def test_cannot_confirm_same_equipment_twice(self):
        """The same equipment cannot be reserved by two orders."""
        self._create_order().action_confirm()
        with self.assertRaises(ValidationError):
            self._create_order().action_confirm()

    def test_done_sets_equipment_rented(self):
        """Marking an order as done sets its equipment as rented."""
        order = self._create_order()
        order.action_confirm()
        order.action_done()
        self.assertEqual(order.status, 'done')
        self.assertEqual(self.drill.status, 'rented')

    def test_cancel_confirmed_releases_equipment(self):
        """Cancelling a confirmed order releases its equipment."""
        order = self._create_order()
        order.action_confirm()
        order.action_cancel()
        self.assertEqual(order.status, 'cancel')
        self.assertEqual(self.drill.status, 'available')

    def test_cancel_draft_keeps_equipment_status(self):
        """Cancelling a draft order leaves the equipment status untouched."""
        self.drill.action_maintenance()
        order = self._create_order()
        order.action_cancel()
        self.assertEqual(order.status, 'cancel')
        self.assertEqual(self.drill.status, 'maintenance')

    # ------------------------------------------------------------- Delete
    def test_only_draft_orders_can_be_deleted(self):
        """Only draft orders can be deleted."""
        confirmed = self._create_order()
        confirmed.action_confirm()
        with self.assertRaises(UserError):
            confirmed.unlink()

        draft = self._create_order([(self.saw, 1, 1)])
        draft.unlink()
        self.assertFalse(draft.exists())

    def test_deleting_order_removes_lines(self):
        """Deleting an order also deletes its lines."""
        order = self._create_order()
        lines = order.line_ids
        order.unlink()
        self.assertFalse(lines.exists())

    # ------------------------------------------------------ Customer count
    def test_customer_order_count(self):
        """The customer order count is computed per customer."""
        first = self._create_order([(self.drill, 1, 1)])
        second = self._create_order([(self.saw, 1, 1)])
        other = self._create_order(customer=self.other_customer)
        orders = first | second | other
        self.assertEqual(first.customer_order_count, 2)
        self.assertEqual(second.customer_order_count, 2)
        self.assertEqual(other.customer_order_count, 1)
        self.assertEqual(orders.mapped('customer_order_count'), [2, 2, 1])

    def test_related_customer_action(self):
        """The customer orders action filters on the order's customer."""
        order = self._create_order()
        action = order.action_related_customer()
        self.assertEqual(action['res_model'], 'rental.order')
        self.assertEqual(action['domain'], [('customer_id', '=', self.customer.id)])