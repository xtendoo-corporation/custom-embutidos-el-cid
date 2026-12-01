from odoo import api, models


class PosOrder(models.Model):
    _inherit = "pos.order"

    @api.model
    def get_ticket_print_info(self, order_id):
        """Devuelve cómo imprimir el ticket de este pedido (lo llama el TPV).

        Reutiliza la configuración de Ajustes > Impresoras > Informes del
        informe "Ticket TPV": impresora y acción (enviar a impresora / cliente).
        """
        report = self.env.ref(
            "embutidos_pos_ticket_report.action_report_pos_ticket",
            raise_if_not_found=False,
        )
        order = self.browse(order_id).exists()
        if not report or not order:
            return {}
        info = report.print_action_for_report_name(report.report_name)
        info.update(report_id=report.id, report_name=report.report_name)
        return info
