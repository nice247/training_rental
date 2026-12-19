import json

from odoo.tests import HttpCase, tagged

from .common import RentalCommon

API = '/api/rental'


@tagged('post_install', '-at_install')
class TestRentalAPI(RentalCommon, HttpCase):

    def setUp(self):
        super().setUp()
        self.authenticate('admin', 'admin')

    def _post(self, path, payload=None, raw=None):
        data = raw if raw is not None else json.dumps(payload if payload is not None else {})
        return self.url_open(
            API + path, data=data, headers={'Content-Type': 'application/json'},
        )

    def _get(self, path):
        return self.url_open(API + path)

    # -------------------------------------------------------------- Auth
    def test_requires_authentication(self):
        self.opener.cookies.clear()
        response = self.url_open(API + '/equipment', allow_redirects=False)
        self.assertIn(response.status_code, (302, 303, 401))

    # --------------------------------------------------------- Equipment
    def test_equipment_list(self):
        response = self._get('/equipment')
        self.assertEqual(response.status_code, 200)
        data = response.json()
        codes = [item['code'] for item in data['results']]
        self.assertIn('DRL-01', codes)
        self.assertIn('SAW-01', codes)
        self.assertGreaterEqual(data['count'], 2)

    def test_equipment_filter_by_status(self):
        self.saw.action_maintenance()
        data = self._get('/equipment?status=maintenance').json()
        codes = [item['code'] for item in data['results']]
        self.assertIn('SAW-01', codes)
        self.assertNotIn('DRL-01', codes)

    def test_equipment_invalid_status(self):
        response = self._get('/equipment?status=broken')
        self.assertEqual(response.status_code, 400)
        self.assertIn('error', response.json())

    def test_equipment_pagination(self):
        data = self._get('/equipment?limit=1').json()
        self.assertEqual(len(data['results']), 1)
        self.assertEqual(self._get('/equipment?limit=abc').status_code, 400)

    def test_equipment_detail(self):
        response = self._get('/equipment/%s' % self.drill.id)
        self.assertEqual(response.status_code, 200)
        data = response.json()
        self.assertEqual(data['name'], 'Drill')
        self.assertEqual(data['daily_rate'], 50.0)
        self.assertEqual(data['status'], 'available')

    def test_equipment_not_found(self):
        self.assertEqual(self._get('/equipment/999999').status_code, 404)

    # ------------------------------------------------------------ Orders
    def test_create_order(self):
        response = self._post('/orders', {
            'customer_id': self.customer.id,
            'lines': [{'equipment_id': self.drill.id, 'quantity': 2, 'rental_days': 3}],
        })
        self.assertEqual(response.status_code, 201)
        data = response.json()
        self.assertEqual(data['status'], 'draft')
        self.assertEqual(data['total_price'], 300.0)
        self.assertEqual(data['customer']['id'], self.customer.id)
        self.assertEqual(len(data['lines']), 1)
        self.assertTrue(self.env['rental.order'].browse(data['id']).exists())

    def test_create_order_validation(self):
        bad_payloads = [
            {},
            {'customer_id': self.customer.id},
            {'customer_id': self.customer.id, 'lines': []},
            {'customer_id': self.customer.id, 'lines': [{'quantity': 1}]},
            {'customer_id': self.customer.id,
             'lines': [{'equipment_id': self.drill.id, 'quantity': 0}]},
        ]
        for payload in bad_payloads:
            response = self._post('/orders', payload)
            self.assertEqual(response.status_code, 400, payload)
            self.assertIn('error', response.json())

    def test_create_order_invalid_json(self):
        response = self._post('/orders', raw='not json')
        self.assertEqual(response.status_code, 400)

    def test_order_list_and_filters(self):
        mine = self._create_order([(self.drill, 1, 1)])
        other = self._create_order([(self.saw, 1, 1)], customer=self.other_customer)
        data = self._get('/orders?customer_id=%s' % self.customer.id).json()
        ids = [item['id'] for item in data['results']]
        self.assertIn(mine.id, ids)
        self.assertNotIn(other.id, ids)

        data = self._get('/orders?status=draft').json()
        self.assertTrue(all(item['status'] == 'draft' for item in data['results']))
        self.assertEqual(self._get('/orders?customer_id=abc').status_code, 400)

    def test_order_detail(self):
        order = self._create_order([(self.drill, 1, 2)])
        response = self._get('/orders/%s' % order.id)
        self.assertEqual(response.status_code, 200)
        data = response.json()
        self.assertEqual(data['reference'], order.name)
        self.assertEqual(data['lines'][0]['amount'], 100.0)
        self.assertEqual(self._get('/orders/999999').status_code, 404)

    # ---------------------------------------------------------- Workflow
    def test_confirm_done_flow(self):
        order = self._create_order()
        response = self._post('/orders/%s/confirm' % order.id)
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.json()['status'], 'confirmed')
        self.assertEqual(self.drill.status, 'reserved')

        response = self._post('/orders/%s/done' % order.id)
        self.assertEqual(response.json()['status'], 'done')
        self.assertEqual(self.drill.status, 'rented')

    def test_cancel_releases_equipment(self):
        order = self._create_order()
        self._post('/orders/%s/confirm' % order.id)
        response = self._post('/orders/%s/cancel' % order.id)
        self.assertEqual(response.json()['status'], 'cancel')
        self.assertEqual(self.drill.status, 'available')

    def test_confirm_unavailable_equipment(self):
        self.drill.action_maintenance()
        order = self._create_order()
        response = self._post('/orders/%s/confirm' % order.id)
        self.assertEqual(response.status_code, 400)
        self.assertIn('Drill', response.json()['error'])

    def test_unknown_action_and_missing_order(self):
        order = self._create_order()
        self.assertEqual(self._post('/orders/%s/explode' % order.id).status_code, 404)
        self.assertEqual(self._post('/orders/999999/confirm').status_code, 404)
