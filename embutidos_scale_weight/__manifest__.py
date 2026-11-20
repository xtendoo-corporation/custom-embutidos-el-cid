{
    'name': 'Embutidos Scale Weight',
    'version': '19.0.1.1.0',
    'category': 'Inventory/Inventory',
    'summary': 'Botón "Pesar" que lee el peso estable de una báscula Baxtran XTI vía puente local.',
    'description': """
        Widget OWL ``scale_weight`` para campos Float con un botón "Pesar" que consulta
        a un servicio puente local (scale_bridge) conectado por RS232 a la báscula.
        Integrado en la cantidad de las líneas de movimientos de stock de albaranes.
        No requiere IoT Box ni módulos Enterprise.
    """,
    'author': 'Xtendoo',
    'website': 'https://xtendoo.es',
    'depends': ['web', 'stock'],
    'data': [
        'security/ir.model.access.csv',
        'data/ir_config_parameter.xml',
        'views/res_config_settings_views.xml',
        'views/stock_picking_views.xml',
        'views/stock_move_line_views.xml',
        'views/scale_weight_log_views.xml',
        'views/product_template_views.xml',
        'views/res_users_views.xml',
    ],
    'assets': {
        'web.assets_backend': [
            'embutidos_scale_weight/static/src/scale_weight_field/*',
        ],
        'web.assets_tests': [
            'embutidos_scale_weight/static/tests/tours/*.js',
        ],
    },
    'installable': True,
    'application': False,
    'license': 'LGPL-3',
}
