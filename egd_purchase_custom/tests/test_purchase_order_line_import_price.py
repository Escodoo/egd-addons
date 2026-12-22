# Copyright 2026 - TODAY, Cristiano Mafra Junior <cristiano.mafra@escodoo.com.br>
# License AGPL-3.0 or later (https://www.gnu.org/licenses/agpl).
from odoo.tests import Form
from odoo.tests.common import TransactionCase


class TestPurchaseOrderLineImportPrice(TransactionCase):
    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls.partner = cls.env["res.partner"].create({"name": "Import Price Vendor"})
        cls.product = cls.env["product.product"].create(
            {
                "name": "Import Price Product",
                "type": "consu",
                "standard_price": 10.0,
                # Price/date tests do not need company-default purchase taxes.
                "supplier_taxes_id": [(5, 0, 0)],
            }
        )
        cls.env["product.supplierinfo"].create(
            {
                "partner_id": cls.partner.id,
                "product_tmpl_id": cls.product.product_tmpl_id.id,
                "price": 100.0,
            }
        )
        cls.order = cls.env["purchase.order"].create(
            {
                "partner_id": cls.partner.id,
            }
        )

    def test_import_file_keeps_spreadsheet_price_on_existing_line(self):
        order_line = self.env["purchase.order.line"].create(
            {
                "order_id": self.order.id,
                "product_id": self.product.id,
                "name": self.product.display_name,
                "product_qty": 1.0,
                "price_unit": 100.0,
                "product_uom": self.product.uom_id.id,
                "date_planned": self.order.date_order,
            }
        )
        self.assertEqual(order_line.price_unit, 100.0)

        order_line.with_context(import_file=True).write(
            {
                "product_qty": 5.0,
                "price_unit": 35.0,
            }
        )
        self.assertEqual(order_line.price_unit, 35.0)

    def test_import_file_keeps_spreadsheet_price_on_new_line(self):
        order_line = (
            self.env["purchase.order.line"]
            .with_context(import_file=True)
            .create(
                {
                    "order_id": self.order.id,
                    "product_id": self.product.id,
                    "name": self.product.display_name,
                    "product_qty": 3.0,
                    "price_unit": 42.0,
                    "product_uom": self.product.uom_id.id,
                    "date_planned": self.order.date_order,
                }
            )
        )
        self.assertEqual(order_line.price_unit, 42.0)

    def test_import_file_keeps_zero_price_line(self):
        order_line = self.env["purchase.order.line"].create(
            {
                "order_id": self.order.id,
                "product_id": self.product.id,
                "name": self.product.display_name,
                "product_qty": 2.0,
                "price_unit": 0.0,
                "product_uom": self.product.uom_id.id,
                "date_planned": self.order.date_order,
            }
        )
        self.assertEqual(order_line.price_unit, 0.0)

        # A zero price_unit must also be preserved on import, otherwise the
        # seller price would be applied just like for a non-import write.
        order_line.with_context(
            import_file=True
        )._compute_price_unit_and_date_planned_and_name()
        self.assertEqual(order_line.price_unit, 0.0)

    def test_import_file_keeps_price_for_multiple_lines_in_one_batch(self):
        lines = (
            self.env["purchase.order.line"]
            .with_context(import_file=True)
            .create(
                [
                    {
                        "order_id": self.order.id,
                        "product_id": self.product.id,
                        "name": self.product.display_name,
                        "product_qty": 1.0,
                        "price_unit": 100.0,
                        "product_uom": self.product.uom_id.id,
                        "date_planned": self.order.date_order,
                    },
                    {
                        "order_id": self.order.id,
                        "product_id": self.product.id,
                        "name": self.product.display_name,
                        "product_qty": 1.0,
                        "price_unit": 0.0,
                        "product_uom": self.product.uom_id.id,
                        "date_planned": self.order.date_order,
                    },
                ]
            )
        )
        self.assertEqual(lines[0].price_unit, 100.0)
        self.assertEqual(lines[1].price_unit, 0.0)

        lines.with_context(import_file=True).write({"product_qty": 2.0})

        self.assertEqual(lines[0].price_unit, 100.0)
        self.assertEqual(lines[1].price_unit, 0.0)

    def test_import_file_company_id_on_header_does_not_overwrite_price(self):
        order_line = self.env["purchase.order.line"].create(
            {
                "order_id": self.order.id,
                "product_id": self.product.id,
                "name": self.product.display_name,
                "product_qty": 1.0,
                "price_unit": 0.0,
                "product_uom": self.product.uom_id.id,
                "date_planned": self.order.date_order,
            }
        )
        self.assertEqual(order_line.price_unit, 0.0)

        # Writing company_id on the order header (as the import of a PO
        # spreadsheet with a company column would do) propagates to the
        # line's related company_id field and must not overwrite the price.
        self.order.with_context(import_file=True).write(
            {"company_id": self.order.company_id.id}
        )
        order_line.with_context(
            import_file=True
        )._compute_price_unit_and_date_planned_and_name()
        self.assertEqual(order_line.price_unit, 0.0)

    def test_import_file_computes_date_planned_on_new_line_without_it(self):
        order_line = (
            self.env["purchase.order.line"]
            .with_context(import_file=True)
            .create(
                {
                    "order_id": self.order.id,
                    "product_id": self.product.id,
                    "name": self.product.display_name,
                    "product_qty": 1.0,
                    "price_unit": 42.0,
                    "product_uom": self.product.uom_id.id,
                }
            )
        )
        self.assertEqual(order_line.price_unit, 42.0)
        self.assertTrue(order_line.date_planned)

    def test_without_import_file_uses_seller_price(self):
        with Form(self.order) as order_form:
            with order_form.order_line.new() as line_form:
                line_form.product_id = self.product
                line_form.product_qty = 1.0
        order_line = self.order.order_line[-1]
        self.assertEqual(order_line.price_unit, 100.0)

    def _load_new_line_without_date_planned(self, price_unit):
        # Reproduce base_import creating a new line on an existing order.
        order_xmlid = self.order.export_data(["id"])["datas"][0][0]
        description = "HT02466 imported line without planned date"
        result = (
            self.env["purchase.order"]
            .with_context(import_file=True)
            .load(
                [
                    "id",
                    "company_id/.id",
                    "order_line/product_id/.id",
                    "order_line/name",
                    "order_line/product_qty",
                    "order_line/price_unit",
                ],
                [
                    [
                        order_xmlid,
                        str(self.order.company_id.id),
                        str(self.product.id),
                        description,
                        "1",
                        str(price_unit),
                    ]
                ],
            )
        )
        self.assertEqual(result["ids"], [self.order.id], result.get("messages"))
        self.order.invalidate_recordset(["order_line"])
        self.assertEqual(len(self.order.order_line), 1)
        line = self.order.order_line
        self.assertEqual(line.product_id, self.product)
        self.assertEqual(line.product_qty, 1.0)
        self.assertEqual(line.price_unit, price_unit)
        self.assertEqual(line.name, description)
        self.assertEqual(line.product_uom, self.product.uom_po_id)
        self.assertTrue(line.date_planned)

    def test_load_new_line_without_date_planned_preserves_price(self):
        self._load_new_line_without_date_planned(42.0)

    def test_load_new_line_without_date_planned_preserves_zero_price(self):
        self._load_new_line_without_date_planned(0.0)
