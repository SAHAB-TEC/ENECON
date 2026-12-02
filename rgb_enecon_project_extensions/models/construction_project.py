from odoo import api, fields, models, _
from odoo.exceptions import AccessError, UserError


class ConstructionProject(models.Model):
    _inherit = "construction.project"

    # The original projects retain their existing states; only new projects
    # default to draft.  Never reassign old projects automatically.
    state = fields.Selection(
        selection_add=[("draft", "مسودة")],
        ondelete={"draft": "set default"},
        default="draft",
    )
    analytic_account_id = fields.Many2one(
        "account.analytic.account",
        string="Analytic Account",
        tracking=True,
        check_company=True,
        help="Analytic account used by linked documents and financial entries.",
    )

    def _check_can_start_project(self):
        if not self.env.user.has_group(
            "rgb_enecon_project_extensions.group_enecon_project_start"
        ):
            raise AccessError(_("You do not have permission to start a project."))

    def _check_can_close_project(self):
        if not self.env.user.has_group(
            "rgb_enecon_project_extensions.group_enecon_project_close"
        ):
            raise AccessError(_("You do not have permission to close a project."))

    @api.model_create_multi
    def create(self, vals_list):
        # Existing base create() provides a stage if none was passed.
        # Supply the draft stage explicitly for new projects only.
        draft_stage = self.env.ref(
            "rgb_enecon_project_extensions.construction_project_stage_draft",
            raise_if_not_found=False,
        )
        for vals in vals_list:
            vals.setdefault("state", "draft")
            if vals["state"] == "draft" and not vals.get("stage_id") and draft_stage:
                vals["stage_id"] = draft_stage.id
        return super().create(vals_list)

    def write(self, vals):
        new_state = vals.get("state")
        if new_state == "ongoing" and self.filtered(lambda p: p.state == "draft"):
            self._check_can_start_project()
        if new_state == "closed" and self.filtered(lambda p: p.state != "closed"):
            self._check_can_close_project()
        result = super().write(vals)
        if new_state == "ongoing":
            stage = self.env.ref(
                "sdlc_construction_management.construction_project_stage_todo",
                raise_if_not_found=False,
            )
            if stage:
                to_update = self.filtered(
                    lambda p: p.stage_id != stage
                    and (not stage.company_id or stage.company_id == p.company_id)
                )
                if to_update:
                    to_update.write({"stage_id": stage.id})
        if new_state == "closed":
            stage = self.env.ref(
                "sdlc_construction_management.construction_project_stage_cancelled",
                raise_if_not_found=False,
            )
            if stage:
                to_update = self.filtered(
                    lambda p: p.stage_id != stage
                    and (not stage.company_id or stage.company_id == p.company_id)
                )
                if to_update:
                    to_update.write({"stage_id": stage.id})
        return result

    def action_set_ongoing(self):
        self._check_can_start_project()
        if any(p.state != "draft" for p in self):
            raise UserError(_("Only draft projects can be started using this action."))
        return super().action_set_ongoing()

    def action_set_closed(self):
        self._check_can_close_project()
        if any(p.state in ("draft", "closed", "completed") for p in self):
            raise UserError(_("Draft, closed or completed projects cannot be closed this way."))
        return super().action_set_closed()