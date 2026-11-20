from odoo import fields, models


class ResConfigSettings(models.TransientModel):
    _inherit = 'res.config.settings'

    pos_scale_auto_weight = fields.Boolean(
        related='pos_config_id.scale_auto_weight', readonly=False)
