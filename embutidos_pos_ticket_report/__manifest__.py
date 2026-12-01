{
    "name": "Embutidos - Ticket TPV como informe",
    "version": "19.0.1.0.0",
    "category": "Point of Sale",
    "summary": "Ticket del TPV como informe QWeb imprimible por QZ Tray "
    "(Impresoras > Informes) y autoimpresión al cobrar",
    "author": "Xtendoo",
    "website": "https://xtendoo.es",
    "license": "LGPL-3",
    "depends": ["point_of_sale", "base_report_to_printer_qztray"],
    "data": ["data/report_pos_ticket.xml", "views/ir_actions_report_views.xml"],
    "assets": {
        "point_of_sale._assets_pos": [
            "embutidos_pos_ticket_report/static/src/app/**/*",
        ],
        "web.assets_tests": [
            "embutidos_pos_ticket_report/static/tests/tours/*.js",
        ],
    },
    "installable": True,
    "application": False,
}
