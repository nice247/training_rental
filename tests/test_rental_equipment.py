from psycopg2 import IntegrityError

from odoo.exceptions import ValidationError
from odoo.tests import tagged
from odoo.tools import mute_logger

from .common import RentalCommon


@tagged('post_install', '-at_install')
class TestRentalEquipment(RentalCommon):

    def test_default_status_is_available(self):
        self.assertEqual(self.drill.status, 'available')

    def test_daily_rate_must_be_positive(self):
        for rate in (0, -10):
            with self.assertRaises(ValidationError):
                self.env['rental.equipment'].create({
                    'name': 'Bad', 'code': 'BAD-%s' % rate, 'daily_rate': rate,
                })

    def test_code_must_be_unique(self):
        with mute_logger('odoo.sql_db'), self.assertRaises(IntegrityError):
            self.env['rental.equipment'].create({
                'name': 'Duplicate', 'code': self.drill.code, 'daily_rate': 10,
            })

    def test_maintenance_and_back_to_available(self):
        self.drill.action_maintenance()
        self.assertEqual(self.drill.status, 'maintenance')
        self.drill.action_available()
        self.assertEqual(self.drill.status, 'available')

    def test_equipment_tags(self):
        tag = self.env['equipment.tag'].create({'name': 'Heavy'})
        self.drill.tag_ids = tag
        self.assertEqual(self.drill.tag_ids.name, 'Heavy')