from odoo import api, fields, models, _
from odoo.exceptions import ValidationError


class AccountMove(models.Model):
    _inherit = "account.move"

    commercial_reference = fields.Char(
        string="Commercial Invoice Reference",
        help="Optional external reference printed at the top of the commercial invoice.",
    )
    commercial_contract_project_id = fields.Many2one(
        related="contract_id.construction_project_id",
        string="Contract Construction Project",
        readonly=True,
    )
    commercial_project_id = fields.Many2one(
        "construction.project",
        string="Construction Project (if no contract project)",
        check_company=True,
        ondelete="set null",
        help=(
            "Optional direct project relation. A project linked on the invoice's "
            "contract takes precedence. The report never guesses using names "
            "or analytic accounts."
        ),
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
    commercial_signatory_user_id = fields.Many2one(
        "res.users",
        string="Authorized Commercial Invoice Signatory",
        ondelete="set null",
        copy=False,
        help=(
            "Optional person authorized to sign this commercial invoice. "
            "If blank, a posted invoice identifies the user who actually "
            "posted it, labelled 'Posted by', rather than falsely calling "
            "them an authorized signatory."
        ),
    )
    commercial_posted_by_id = fields.Many2one(
        "res.users",
        string="Invoice Posted By",
        readonly=True,
        copy=False,
        ondelete="set null",
        help=(
            "Recorded when this module observes the invoice being posted. "
            "Existing previously-posted invoices are intentionally not "
            "assigned a guessed approver."
        ),
    )
    commercial_posted_at = fields.Datetime(
        string="Invoice Posted At",
        readonly=True,
        copy=False,
    )
    # Legacy values retained for existing records. They are not a trustworthy
    # signature and are no longer printed as an authorized user's identity.
    commercial_signatory_name = fields.Char(
        string="Legacy Commercial Signatory Name"
    )
    commercial_signatory_title = fields.Char(
        string="Legacy Commercial Signatory Title"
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

    def _post(self, soft=True):
        """Audit only new successful postings; never change core posting logic."""
        posted = super()._post(soft=soft)
        fresh = posted.filtered(
            lambda move:
                move.state == "posted"
                and move.move_type in ("out_invoice", "in_invoice", "out_refund", "in_refund")
                and not move.commercial_posted_by_id
        )
        if fresh:
            # Audit metadata must not mark a posted accounting entry as
            # manually modified or interfere with invoice line synchronization.
            fresh.with_context(
                skip_is_manually_modified=True,
                skip_account_move_synchronization=True,
            ).write({
                "commercial_posted_by_id": self.env.user.id,
                "commercial_posted_at": fields.Datetime.now(),
            })
        return posted