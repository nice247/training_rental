{
    'name': 'Training Rental',
    'version': '1.0',
    'depends': ['base','mail'],
    'data': [
        'security/ir.model.access.csv',
        'views/view_rental_order.xml',
        'views/view_rental_equipment.xml',
        'views/menus.xml'
    ],
    'application': True,
    'installable': True,
}
