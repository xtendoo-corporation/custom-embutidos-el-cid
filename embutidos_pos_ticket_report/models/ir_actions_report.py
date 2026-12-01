from odoo import fields, models


class IrActionsReport(models.Model):
    _inherit = "ir.actions.report"

    qz_auto_cut = fields.Boolean(
        string="Cortar al terminar (QZ Tray)",
        help="Tras imprimir el ticket desde el TPV por QZ Tray, envía a la "
        "impresora la orden ESC/POS de avance y corte parcial. Desactívalo "
        "si el driver de la impresora ya corta al final del documento.",
        default=False,
    )
