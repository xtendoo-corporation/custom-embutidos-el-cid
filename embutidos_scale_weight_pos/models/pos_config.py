from odoo import fields, models


class PosConfig(models.Model):
    _inherit = 'pos.config'

    scale_auto_weight = fields.Boolean(
        string="Scale Auto-weight",
        help="Escribe automáticamente como cantidad el peso estable de la báscula en la línea "
             "seleccionada (productos marcados para pesar con báscula). Mantén desactivada la "
             "«Electronic Scale» estándar de Odoo, que abre su propia pantalla de báscula.",
    )
