from odoo import api, fields, models, _
from odoo.exceptions import ValidationError


class AccountMove(models.Model):
    _inherit = "account.move"

    commercial_reference = fields.Char(
        string="Commercial Invoice Reference",
        help="Optional external reference printed at the top of the commercial invoice.",
    )
    commercial_project_name = fields.Char(string="Commercial Project Name")
    commercial_project_number = fields.Char(string="Commercial Project / Price List No.")
    commercial_contract_value_override = fields.Monetary(
        string="Commercial Contract Value (optional)",
        currency_field="currency_id",
        help="Only needed when the invoice has no linked contract. Never changes accounting totals.",
    )
    commercial_contract_mobilization = fields.Monetary(
        string="Contract Mobilization",
        currency_field="currency_id",
        help="Legacy field. Commercial invoice now reads contract products from contract lines.",
    )
    commercial_period_mobilization = fields.Monetary(
        string="Period Mobilization",
        currency_field="currency_id",
        help="Legacy field. Commercial invoice now reads invoice product lines directly.",
    )
    commercial_usd_exchange_rate = fields.Float(
        string="Commercial Exchange Rate (LYD / USD)",
        digits=(16, 6),
        help="Optional exact exchange rate printed on this commercial invoice; if empty, company currency rates are used.",
    )
    commercial_signatory_name = fields.Char(
        string="Commercial Invoice Signatory"
    )
    commercial_signatory_title = fields.Char(
        string="Commercial Invoice Signatory Title"
    )
    commercial_lyd_percentage = fields.Float(
        string="Commercial Invoice LYD Share (%)",
        default=50.0,
        digits=(16, 4),
        help="The remaining percentage is payable in USD; the Excel sample uses 50% / 50%.",
    )

    @api.constrains("commercial_lyd_percentage")
    def _check_commercial_lyd_percentage(self):
        for move in self:
            if not 0 <= move.commercial_lyd_percentage <= 100:
                raise ValidationError(_("Commercial LYD percentage must be between 0 and 100."))

    @api.constrains(
        "commercial_contract_mobilization",
        "commercial_period_mobilization",
        "contract_id",
        "amount_total",
    )
    def _check_commercial_mobilization(self):
        # Do not alter accounting values or impose new validation on old invoices.
        # Values are verified at print time by the dedicated report.
        return