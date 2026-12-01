from odoo.tests import tagged

from odoo.addons.point_of_sale.tests.test_frontend import TestPointOfSaleHttpCommon


@tagged("post_install", "-at_install")
class TestPosTicketReport(TestPointOfSaleHttpCommon):
    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls.report = cls.env.ref("embutidos_pos_ticket_report.action_report_pos_ticket")
        cls.printer = cls.env["printing.printer"].create(
            {"name": "POS-80-TEST", "system_name": "POS-80-TEST", "backend": "qztray"}
        )
        cls.report.printing_printer_id = cls.printer
        cls.report.property_printing_action_id = cls.env["printing.action"].search(
            [("action_type", "=", "server")], limit=1
        )

    def test_report_renders(self):
        self.main_pos_config.with_user(self.pos_user).open_ui()
        order = self.env["pos.order"].create(
            {
                "session_id": self.main_pos_config.current_session_id.id,
                "company_id": self.env.company.id,
                "amount_tax": 0,
                "amount_total": 0,
                "amount_paid": 0,
                "amount_return": 0,
            }
        )
        html, _fmt = self.env["ir.actions.report"]._render_qweb_html(
            self.report.report_name, order.ids
        )
        self.assertIn(order.name, html.decode())
        info = order.get_ticket_print_info(order.id)
        self.assertEqual(info["action"], "server")
        self.assertEqual(info["backend"], "qztray")
        self.assertEqual(info["printer_name"], "POS-80-TEST")

    def test_print_on_payment_tour(self):
        self.main_pos_config.with_user(self.pos_user).open_ui()
        self.start_pos_tour("embutidos_pos_ticket_report_tour")
