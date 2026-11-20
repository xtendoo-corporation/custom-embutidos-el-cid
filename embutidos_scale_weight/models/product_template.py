from odoo import fields, models


class ProductTemplate(models.Model):
    _inherit = 'product.template'

    scale_tare = fields.Float(
        string="Scale Tare (kg)",
        digits=(16, 3),
        help="Peso del envase/bandeja en kg. Se resta del peso leído en la báscula al usar el botón Pesar.",
    )
