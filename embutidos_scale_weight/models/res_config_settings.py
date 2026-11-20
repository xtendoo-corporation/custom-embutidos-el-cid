from odoo import fields, models


class ResConfigSettings(models.TransientModel):
    _inherit = 'res.config.settings'

    scale_weight_bridge_url = fields.Char(
        string="Scale Bridge URL",
        config_parameter='embutidos_scale_weight.bridge_url',
        default='http://127.0.0.1:8765',
        help="URL del servicio puente de la báscula, visible desde el navegador del usuario "
             "(normalmente http://127.0.0.1:PUERTO).",
    )
