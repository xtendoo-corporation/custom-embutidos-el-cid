from odoo import fields, models
from odoo.tools import float_compare


class ScaleWeighedMixin(models.AbstractModel):
    _name = 'scale.weighed.mixin'
    _description = 'Marks quantities set by the scale'

    scale_weighed = fields.Boolean(
        string="Weighed on scale", copy=False, readonly=True,
        help="La cantidad se obtuvo de la báscula y no se ha modificado a mano desde entonces.")

    def _scale_reset_flag(self, vals):
        """Si se cambia la cantidad sin marcar la pesada, deja de contar como pesada."""
        if 'quantity' in vals and 'scale_weighed' not in vals:
            changed = self.filtered(lambda r: r.scale_weighed and float_compare(
                r.quantity, vals['quantity'], precision_digits=6))
            return changed
        return self.browse()

    def write(self, vals):
        reset = self._scale_reset_flag(vals)
        res = super().write(vals)
        if reset:
            super(ScaleWeighedMixin, reset).write({'scale_weighed': False})
        return res


class StockMove(models.Model):
    _name = 'stock.move'
    _inherit = ['stock.move', 'scale.weighed.mixin']

    def write(self, vals):
        res = super().write(vals)
        if vals.get('scale_weighed') and 'quantity' in vals:
            # El movimiento reparte la cantidad en sus líneas: también quedan como pesadas.
            self.move_line_ids.write({'scale_weighed': True})
        return res


class StockMoveLine(models.Model):
    _name = 'stock.move.line'
    _inherit = ['stock.move.line', 'scale.weighed.mixin']
