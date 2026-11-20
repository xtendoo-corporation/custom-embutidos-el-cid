from odoo import fields, models


class ResUsers(models.Model):
    _inherit = 'res.users'

    scale_bridge_url = fields.Char(
        string="Scale Bridge URL (this workstation)",
        help="Si se rellena, sustituye a la URL global de Ajustes para este usuario. "
             "Útil si su PC usa otro puerto o hay varias básculas.",
    )

    @property
    def SELF_READABLE_FIELDS(self):
        return super().SELF_READABLE_FIELDS + ['scale_bridge_url']

    @property
    def SELF_WRITEABLE_FIELDS(self):
        return super().SELF_WRITEABLE_FIELDS + ['scale_bridge_url']
