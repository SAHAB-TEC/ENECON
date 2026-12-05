from odoo import fields, models


class RgbContract(models.Model):
    _inherit = "rgb.contract"

    construction_project_id = fields.Many2one(
        "construction.project",
        string="Construction Project",
        check_company=True,
        ondelete="set null",
        tracking=True,
        help=(
            "Explicit construction project for this contract. Commercial invoice "
            "PDFs linked to the contract read the project's name and reference "
            "from this relation, never by guessing from analytic accounts."
        ),
    )
