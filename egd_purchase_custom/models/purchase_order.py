# Copyright 2023 - TODAY, Kaynnan Lemes <kaynnan.lemes@escodoo.com.br>
# License AGPL-3.0 or later (https://www.gnu.org/licenses/agpl).

from odoo import models


class PurchaseOrder(models.Model):
    _inherit = "purchase.order"

    def _load_records_write(self, values):
        result = super()._load_records_write(values)
        if self.env.context.get("import_file"):
            # Finish related-field recomputations before base_import closes
            # its savepoint and flushes with an environment lacking this flag.
            self.order_line.flush_recordset()
        return result
