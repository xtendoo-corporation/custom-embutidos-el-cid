from odoo.tools.misc import formatLang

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
        info.update(
            report_id=report.id,
            report_name=report.report_name,
            auto_cut=report.qz_auto_cut,
        )
        return info

    def _ticket_money(self, amount):
        """Importe formateado sin espacios (igual que el recibo del TPV)."""
        self.ensure_one()
        text = formatLang(self.env, amount, currency_obj=self.currency_id)
        return text.replace(" ", "").replace(" ", "")

    def _ticket_qty(self, qty):
        return ("%g" % qty).replace(".", ",") if qty != int(qty) else str(int(qty))

    def _ticket_tax_details(self):
        """Desglose de impuestos por grupo: [(nombre, base, cuota)]."""
        self.ensure_one()
        groups = {}
        lang = (
            self.env.context.get("lang")
            or self.user_id.lang
            or self.company_id.partner_id.lang
        )
        for line in self.lines:
            taxes = line.tax_ids_after_fiscal_position
            if not taxes:
                continue
            res = taxes.compute_all(
                line.price_unit * (1 - (line.discount or 0.0) / 100.0),
                currency=self.currency_id,
                quantity=line.qty,
                product=line.product_id,
                partner=self.partner_id,
            )
            for tax_vals in res["taxes"]:
                tax = self.env["account.tax"].with_context(lang=lang).browse(tax_vals["id"])
                name = tax.tax_group_id.name or tax.name
                key = (tax.tax_group_id.id, name)
                entry = groups.setdefault(key, [name, 0.0, 0.0])
                entry[1] += tax_vals["base"]
                entry[2] += tax_vals["amount"]
        return list(groups.values())

    def _ticket_cashier(self):
        """Empleado (si pos_hr está instalado) o usuario que atendió."""
        self.ensure_one()
        if "employee_id" in self._fields and self.employee_id:
            return self.employee_id.name
        return self.user_id.name
