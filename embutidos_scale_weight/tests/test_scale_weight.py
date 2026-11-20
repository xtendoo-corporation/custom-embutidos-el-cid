from odoo.tests import HttpCase, TransactionCase, tagged


@tagged('post_install', '-at_install')
class TestScaleWeightServer(TransactionCase):

    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls.kg = cls.env.ref('uom.product_uom_kgm')
        cls.gram = cls.env.ref('uom.product_uom_gram')
        cls.units = cls.env.ref('uom.product_uom_unit')
        cls.product = cls.env['product.product'].create({
            'name': 'Chorizo test', 'type': 'consu', 'is_storable': True,
            'uom_id': cls.kg.id, 'scale_tare': 0.2})
        cls.Log = cls.env['scale.weight.log']

    def test_prepare_kg_with_tare(self):
        res = self.Log._prepare_weighing(self.product.id, self.kg.id)
        self.assertTrue(res['compatible'])
        self.assertAlmostEqual(res['factor'], 1.0)
        self.assertAlmostEqual(res['tare_kg'], 0.2)

    def test_prepare_converts_to_grams(self):
        res = self.Log._prepare_weighing(self.product.id, self.gram.id)
        self.assertTrue(res['compatible'])
        self.assertAlmostEqual(res['factor'], 1000.0)

    def test_prepare_uses_product_uom_when_no_uom(self):
        res = self.Log._prepare_weighing(self.product.id, False)
        self.assertEqual(res['uom_id'], self.kg.id)
        self.assertAlmostEqual(res['factor'], 1.0)

    def test_prepare_rejects_non_weight_uom(self):
        res = self.Log._prepare_weighing(self.product.id, self.units.id)
        self.assertFalse(res['compatible'])
        self.assertIn(self.units.display_name, res['message'])

    def test_prepare_without_product_or_uom_assumes_kg(self):
        res = self.Log._prepare_weighing(False, False)
        self.assertTrue(res['compatible'])
        self.assertEqual((res['factor'], res['tare_kg']), (1.0, 0.0))

    def test_user_url_overrides_global(self):
        self.env['ir.config_parameter'].set_param('embutidos_scale_weight.bridge_url', 'http://127.0.0.1:1111/')
        self.assertEqual(self.Log._get_bridge_url(), 'http://127.0.0.1:1111')
        self.env.user.scale_bridge_url = 'http://localhost:2222'
        self.assertEqual(self.Log._get_bridge_url(), 'http://localhost:2222')

    def test_user_can_edit_own_bridge_url(self):
        self.assertIn('scale_bridge_url', self.env['res.users'].SELF_WRITEABLE_FIELDS)

    def test_weighed_flag_reset_on_manual_change(self):
        supplier = self.env.ref('stock.stock_location_suppliers')
        stock = self.env.ref('stock.stock_location_stock')
        picking = self.env['stock.picking'].create({
            'picking_type_id': self.env.ref('stock.picking_type_in').id,
            'location_id': supplier.id, 'location_dest_id': stock.id,
            'move_ids': [(0, 0, {
                'product_id': self.product.id, 'product_uom_qty': 5,
                'location_id': supplier.id, 'location_dest_id': stock.id})],
        })
        picking.action_confirm()
        move = picking.move_ids
        # Lo que hace el widget: cantidad + marca de pesada
        move.write({'quantity': 2.5, 'scale_weighed': True})
        self.assertTrue(move.scale_weighed)
        self.assertTrue(move.move_line_ids.scale_weighed)
        self.assertEqual(move.quantity, 2.5)
        # Mismo valor reescrito: la marca se mantiene
        move.write({'quantity': 2.5})
        self.assertTrue(move.scale_weighed)
        # Cambio manual: el movimiento deja de contar como pesado. Odoo reparte los 0,5 kg
        # tecleados en una línea nueva (sin marca) y conserva la de 2,5 kg realmente pesada.
        move.write({'quantity': 3})
        self.assertFalse(move.scale_weighed)
        self.assertEqual(move.quantity, 3)
        self.assertTrue(move.move_line_ids.filtered(lambda l: not l.scale_weighed))
        # Editar a mano la línea pesada sí le quita la marca
        weighed = move.move_line_ids.filtered('scale_weighed')
        weighed.write({'quantity': 2})
        self.assertFalse(weighed.scale_weighed)


@tagged('post_install', '-at_install')
class TestScaleWeight(HttpCase):

    def _picking(self, product, qty=5):
        supplier = self.env.ref('stock.stock_location_suppliers')
        stock = self.env.ref('stock.stock_location_stock')
        picking = self.env['stock.picking'].create({
            'picking_type_id': self.env.ref('stock.picking_type_in').id,
            'location_id': supplier.id, 'location_dest_id': stock.id,
            'move_ids': [(0, 0, {
                'product_id': product.id, 'product_uom_qty': qty,
                'location_id': supplier.id, 'location_dest_id': stock.id})],
        })
        picking.action_confirm()
        return picking

    def test_controller_routes(self):
        self.authenticate('admin', 'admin')
        res = self.make_jsonrpc_request('/embutidos_scale_weight/config', {})
        self.assertEqual(res, {'bridge_url': 'http://127.0.0.1:8765'})
        self.env['ir.config_parameter'].set_param(
            'embutidos_scale_weight.bridge_url', 'http://localhost:9999/')
        res = self.make_jsonrpc_request('/embutidos_scale_weight/config', {})
        self.assertEqual(res, {'bridge_url': 'http://localhost:9999'})
        res = self.make_jsonrpc_request('/embutidos_scale_weight/prepare', {'product_id': False, 'uom_id': False})
        self.assertTrue(res['compatible'])
        # registro de pesadas (lo crea cualquier usuario autenticado, sin acceso directo al modelo)
        self.assertTrue(self.make_jsonrpc_request('/embutidos_scale_weight/log', {
            'res_model': 'stock.move', 'res_id': 1, 'field_name': 'quantity',
            'raw_weight': 2.7, 'tare': 0.2, 'net_weight': 2.5, 'value': 2.5, 'estado': 'A'}))
        log = self.env['scale.weight.log'].search([], limit=1)
        self.assertEqual((log.raw_weight, log.tare, log.net_weight, log.scale_state), (2.7, 0.2, 2.5, 'A'))
        # modelo inexistente o número inválido: se rechaza
        self.assertFalse(self.make_jsonrpc_request('/embutidos_scale_weight/log', {'res_model': 'no.existe'}))
        self.assertFalse(self.make_jsonrpc_request('/embutidos_scale_weight/log', {
            'res_model': 'stock.move', 'raw_weight': 'abc'}))

    def test_scale_weight_widget_tour(self):
        product = self.env['product.product'].create({
            'name': 'Chorizo test', 'type': 'consu', 'uom_id': self.env.ref('uom.product_uom_kgm').id,
            'scale_tare': 0.2})
        picking = self._picking(product)
        self.start_tour(
            f'/odoo/action-stock.action_picking_tree_all/{picking.id}',
            'embutidos_scale_weight_tour', login='admin')
        self.assertEqual(picking.move_ids.quantity, 4.0)
        self.assertTrue(picking.move_ids.scale_weighed)
        logs = self.env['scale.weight.log'].search([('res_model', '=', 'stock.move')])
        self.assertEqual(sorted(logs.mapped('value')), [2.5, 4.0])

    def test_scale_weight_details_dialog_tour(self):
        """El botón también funciona en la cantidad de las líneas de operación con lote."""
        product = self.env['product.product'].create({
            'name': 'Chorizo lote test', 'type': 'consu', 'is_storable': True, 'tracking': 'lot',
            'uom_id': self.env.ref('uom.product_uom_kgm').id, 'scale_tare': 0.2})
        picking = self._picking(product)
        move = picking.move_ids
        self.env['stock.move.line'].create({
            'move_id': move.id, 'picking_id': picking.id, 'product_id': product.id,
            'location_id': move.location_id.id, 'location_dest_id': move.location_dest_id.id,
            'lot_name': 'LOTE-1', 'quantity': 1,
        })
        self.start_tour(
            f'/odoo/action-stock.action_picking_tree_all/{picking.id}',
            'embutidos_scale_weight_details_tour', login='admin')
        self.assertIn(3.25, move.move_line_ids.mapped('quantity'))
        self.assertTrue(move.move_line_ids.filtered(lambda l: l.quantity == 3.25).scale_weighed)

    def test_settings_test_connection_tour(self):
        self.env['ir.config_parameter'].set_param('embutidos_scale_weight.bridge_url', 'http://127.0.0.1:1')
        self.start_tour('/odoo/action-stock.action_stock_config_settings',
                        'embutidos_scale_weight_settings_tour', login='admin')
