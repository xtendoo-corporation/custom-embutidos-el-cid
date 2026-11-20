from odoo.tests import tagged
from odoo.addons.point_of_sale.tests.test_frontend import TestPointOfSaleHttpCommon


@tagged('post_install', '-at_install')
class TestPosScaleAutoWeight(TestPointOfSaleHttpCommon):

    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        kg = cls.env.ref('uom.product_uom_kgm')
        cls.cheese = cls.env['product.template'].create({
            'name': 'Queso Pesado', 'available_in_pos': True, 'list_price': 10.0,
            'taxes_id': False, 'to_weight': True, 'uom_id': kg.id, 'scale_tare': 0.5})
        cls.plain = cls.env['product.template'].create({
            'name': 'Articulo Normal', 'available_in_pos': True, 'list_price': 3.0, 'taxes_id': False})
        cls.main_pos_config.scale_auto_weight = True

    def test_setting_loaded_in_pos(self):
        self.assertTrue(self.main_pos_config.read(['scale_auto_weight'])[0]['scale_auto_weight'])
        settings = self.env['res.config.settings'].create({'pos_config_id': self.main_pos_config.id})
        self.assertTrue(settings.pos_scale_auto_weight)

    def test_auto_weight_tour(self):
        self.main_pos_config.with_user(self.pos_user).open_ui()
        self.start_pos_tour('embutidos_scale_weight_pos_tour')
        logs = self.env['scale.weight.log'].search([('res_model', '=', 'pos.order.line')])
        self.assertEqual(sorted(logs.mapped('value')), [1.2, 2.0, 3.0])
        self.assertEqual(sorted(logs.mapped('tare')), [0.5, 0.5, 0.5])
