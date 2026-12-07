# Copyright 2025 Marcel Savegnago - Escodoo <https://escodoo.com.br>
# License AGPL-3.0 or later (https://www.gnu.org/licenses/agpl.html).

from odoo import api, fields, models


class ProjectTask(models.Model):
    _inherit = "project.task"

    document_page_ids = fields.Many2many(
        string="Wiki Pages",
        comodel_name="document.page",
        relation="document_page_project_task_rel",
        column1="task_id",
        column2="document_page_id",
        groups="document_knowledge.group_document_user",
    )
    document_page_count = fields.Integer(
        compute="_compute_document_page_count",
        groups="document_knowledge.group_document_user",
    )

    @api.depends("document_page_ids")
    def _compute_document_page_count(self):
        for rec in self:
            rec.document_page_count = len(rec.document_page_ids)

    def copy_data(self, default=None):
        # Users without document rights cannot read the page links: the copy gets
        # none, instead of failing on reading them.
        default = dict(default or {})
        if "document_page_ids" not in default and not self._has_field_access(
            self._fields["document_page_ids"], "read"
        ):
            default["document_page_ids"] = False
        return super().copy_data(default=default)
