{
    'name': 'Training Rental',
    'version': '1.0',
    'sequence': -1,
    'depends': ['base','mail'],
    'data': [
        'security/ir.model.access.csv',
        'data/ir_seq.xml',
        'views/view_rental_order.xml',
        'views/view_rental_equipment.xml',
        'views/res_partner_views.xml',
        'views/menus.xml'
    ],
    'application': True,
    'installable': True,
}
