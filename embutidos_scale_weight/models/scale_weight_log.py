from odoo import api, fields, models

PARAM_KEY = 'embutidos_scale_weight.bridge_url'
DEFAULT_URL = 'http://127.0.0.1:8765'


class ScaleWeightLog(models.Model):
    _name = 'scale.weight.log'
    _description = 'Scale Weighing Log'
    _order = 'id desc'

    user_id = fields.Many2one('res.users', string="User", required=True, readonly=True,
                              default=lambda self: self.env.user)
    date = fields.Datetime(default=fields.Datetime.now, readonly=True)
    res_model = fields.Char(string="Model", readonly=True)
    res_id = fields.Integer(string="Record ID", readonly=True)
    field_name = fields.Char(string="Field", readonly=True)
    product_id = fields.Many2one('product.product', readonly=True)
    uom_id = fields.Many2one('uom.uom', string="Unit", readonly=True)
    raw_weight = fields.Float(string="Scale reading (kg)", digits=(16, 3), readonly=True)
    tare = fields.Float(string="Tare (kg)", digits=(16, 3), readonly=True)
    net_weight = fields.Float(string="Net (kg)", digits=(16, 3), readonly=True)
    value = fields.Float(string="Value written", digits=(16, 3), readonly=True)
    scale_state = fields.Char(string="Scale status code", readonly=True)

    @api.model
    def _get_bridge_url(self):
        """URL del puente: la del usuario si la tiene, si no la global."""
        url = self.env.user.sudo().scale_bridge_url or \
            self.env['ir.config_parameter'].sudo().get_param(PARAM_KEY) or DEFAULT_URL
        return url.strip().rstrip('/')

    @api.model
    def _prepare_weighing(self, product_id=False, uom_id=False):
        """Datos que necesita el navegador antes de pesar: URL, tara y factor kg -> unidad de la línea."""
        product = self.env['product.product'].sudo().browse(product_id or []).exists()
        uom = self.env['uom.uom'].sudo().browse(uom_id or []).exists() or product.uom_id
        res = {
            'bridge_url': self._get_bridge_url(),
            'tare_kg': product.product_tmpl_id.scale_tare if product else 0.0,
            'factor': 1.0,
            'uom_id': uom.id if uom else False,
            'uom_name': uom.display_name if uom else 'kg',
            'compatible': True,
            'message': '',
        }
        if uom:
            kg = self.env.ref('uom.product_uom_kgm')
            # En Odoo 19 las unidades no tienen categoría: son compatibles las que
            # cuelgan de la misma unidad raíz que el kg.
            if uom.parent_path.split('/')[0] != kg.parent_path.split('/')[0]:
                res['compatible'] = False
                res['message'] = self.env._(
                    "The unit of measure '%s' is not a weight unit; the scale cannot be used here.",
                    uom.display_name)
            else:
                res['factor'] = kg.factor / uom.factor
        return res
