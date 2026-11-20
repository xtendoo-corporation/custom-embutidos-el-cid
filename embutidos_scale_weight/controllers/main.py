from odoo import http
from odoo.http import request


class ScaleWeightController(http.Controller):

    @http.route('/embutidos_scale_weight/config', type='jsonrpc', auth='user', readonly=True)
    def config(self):
        """URL del puente (la del usuario o la global). El parámetro del sistema no es legible
        por usuarios no administradores, por eso se expone aquí (solo a usuarios autenticados)."""
        return {'bridge_url': request.env['scale.weight.log']._get_bridge_url()}

    @http.route('/embutidos_scale_weight/prepare', type='jsonrpc', auth='user', readonly=True)
    def prepare(self, product_id=False, uom_id=False):
        """URL, tara del producto y factor de conversión kg -> unidad de la línea."""
        return request.env['scale.weight.log']._prepare_weighing(product_id, uom_id)

    @http.route('/embutidos_scale_weight/log', type='jsonrpc', auth='user')
    def log(self, **vals):
        """Registra una pesada correcta. Se crea con sudo: los usuarios no necesitan acceso al modelo."""
        res_model = vals.get('res_model')
        if res_model not in request.env:
            return False
        numbers = {}
        for key in ('raw_weight', 'tare', 'net_weight', 'value'):
            try:
                numbers[key] = float(vals.get(key) or 0.0)
            except (TypeError, ValueError):
                return False
        request.env['scale.weight.log'].sudo().create({
            'user_id': request.env.user.id,
            'res_model': res_model,
            'res_id': int(vals.get('res_id') or 0),
            'field_name': str(vals.get('field_name') or '')[:64],
            'product_id': int(vals.get('product_id') or 0) or False,
            'uom_id': int(vals.get('uom_id') or 0) or False,
            'scale_state': str(vals.get('estado') or '')[:8],
            **numbers,
        })
        return True
