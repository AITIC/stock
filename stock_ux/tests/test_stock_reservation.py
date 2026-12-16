from odoo import Command
from odoo.exceptions import ValidationError
from odoo.tests.common import TransactionCase


class TestStockReservation(TransactionCase):

    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        meter = cls.env.ref('uom.product_uom_meter')
        cls.product = cls.env['product.product'].create({
            'name': 'Cable carrier',
            'detailed_type': 'product',
            'uom_id': meter.id,
            'uom_po_id': meter.id,
        })
        cls.receipt_type = cls.env.ref('stock.picking_type_in')
        cls.delivery_type = cls.env.ref('stock.picking_type_out')
        cls.delivery_type.write({
            'block_manual_lines': True,
            'block_additional_quantity': True,
            'reservation_method': 'at_confirm',
        })
        cls.supplier = cls.env.ref('stock.stock_location_suppliers')
        cls.stock = cls.delivery_type.warehouse_id.lot_stock_id
        cls.customer = cls.env.ref('stock.stock_location_customers')

    def _create_picking(self, picking_type, source, destination, quantity):
        return self.env['stock.picking'].create({
            'picking_type_id': picking_type.id,
            'location_id': source.id,
            'location_dest_id': destination.id,
            'move_ids': [Command.create({
                'name': self.product.name,
                'product_id': self.product.id,
                'product_uom': self.product.uom_id.id,
                'product_uom_qty': quantity,
                'location_id': source.id,
                'location_dest_id': destination.id,
            })],
        })

    def test_second_receipt_completes_linked_delivery_reservation(self):
        delivery = self._create_picking(self.delivery_type, self.stock, self.customer, 7.6)
        first_receipt = self._create_picking(self.receipt_type, self.supplier, self.stock, 3.6)
        second_receipt = self._create_picking(self.receipt_type, self.supplier, self.stock, 4.0)
        delivery_move = delivery.move_ids
        (first_receipt | second_receipt).move_ids.write({
            'move_dest_ids': [Command.link(delivery_move.id)],
        })
        delivery.action_confirm()

        first_receipt.button_validate()
        first_reservation = delivery_move.move_line_ids
        self.assertEqual(first_receipt.state, 'done')
        self.assertEqual(delivery_move.state, 'partially_available')
        self.assertAlmostEqual(first_reservation.quantity, 3.6)

        second_receipt.button_validate()

        self.assertEqual(second_receipt.state, 'done')
        self.assertEqual(delivery_move.state, 'assigned')
        self.assertEqual(delivery_move.move_line_ids, first_reservation)
        self.assertAlmostEqual(first_reservation.quantity, 7.6)
        quant = self.env['stock.quant'].search([
            ('product_id', '=', self.product.id),
            ('location_id', '=', self.stock.id),
        ])
        self.assertAlmostEqual(quant.quantity, 7.6)
        self.assertAlmostEqual(quant.reserved_quantity, 7.6)

    def test_force_availability_blocks_quantity_without_stock(self):
        self.env['stock.quant']._update_available_quantity(self.product, self.stock, 3.6)
        delivery = self._create_picking(self.delivery_type, self.stock, self.customer, 7.6)
        delivery.action_confirm()
        self.assertAlmostEqual(delivery.move_ids.quantity, 3.6)

        with self.assertRaises(ValidationError) as error:
            delivery.new_force_availability()

        self.assertIn("You can't transfer more quantity", str(error.exception))
        self.assertAlmostEqual(delivery.move_ids.quantity, 3.6)
