{
    'name': 'Embutidos Scale Weight POS',
    'version': '19.0.1.0.0',
    'category': 'Sales/Point of Sale',
    'summary': 'Punto de venta: escribe como cantidad el peso estable de la báscula Baxtran XTI.',
    'description': """
        En el TPV, cuando la báscula (vía el puente local de embutidos_scale_weight) da un peso
        estable, lo escribe como cantidad en la línea seleccionada si su producto es "pesar con báscula".
        Resta la tara del producto y convierte a la unidad del producto. Ajuste por TPV.
    """,
    'author': 'Xtendoo',
    'website': 'https://xtendoo.es',
    'depends': ['point_of_sale', 'embutidos_scale_weight'],
    'data': [
        'views/res_config_settings_views.xml',
    ],
    'assets': {
        'point_of_sale._assets_pos': [
            'embutidos_scale_weight_pos/static/src/app/**/*',
        ],
        'web.assets_tests': [
            'embutidos_scale_weight_pos/static/tests/tours/*.js',
        ],
    },
    'installable': True,
    'application': False,
    'license': 'LGPL-3',
}
