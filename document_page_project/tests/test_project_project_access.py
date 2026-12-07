# License AGPL-3.0 or later (https://www.gnu.org/licenses/agpl.html).

from lxml import etree

from odoo.exceptions import AccessError
from odoo.tests import common, new_test_user, tagged
from odoo.tools.safe_eval import safe_eval


@tagged("post_install", "-at_install")
class TestProjectProjectAccess(common.TransactionCase):
    """Users without document rights can open projects; wiki users keep the box."""

    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls.project_user = new_test_user(
            cls.env,
            login="dpp_project_user",
            groups="base.group_user,project.group_project_user",
        )
        cls.project_manager = new_test_user(
            cls.env,
            login="dpp_project_manager",
            groups="base.group_user,project.group_project_manager",
        )
        cls.wiki_user = new_test_user(
            cls.env,
            login="dpp_wiki_user",
            groups="base.group_user,project.group_project_user,"
            "document_knowledge.group_document_user",
        )
        cls.project = cls.env["project.project"].create(
            {"name": "Wiki Project", "privacy_visibility": "employees"}
        )
        cls.page = cls.env["document.page"].create(
            {"name": "Project page", "type": "content", "project_id": cls.project.id}
        )
        cls.projects_action = cls.env.ref("project.open_view_project_all")
        cls.wiki_action = cls.env.ref(
            "document_page_project.action_document_page_projects"
        )
        cls.kanban_view = cls.projects_action.view_id
        cls.form_view = cls.env.ref("project.edit_project")

    def _get_views(self, user):
        return (
            self.env["project.project"]
            .with_user(user)
            .get_views([(self.kanban_view.id, "kanban"), (self.form_view.id, "form")])
        )

    def _view_fields(self, arch):
        """Names of the project fields a view reads (not those of its subviews)."""
        return {
            node.get("name")
            for node in etree.fromstring(arch).xpath("//field[not(ancestor::field)]")
        }

    def test_views_without_document_rights(self):
        wiki_action_name = f'name="{self.wiki_action.id}"'
        for user in (self.project_user, self.project_manager):
            with self.subTest(user=user.login):
                views = self._get_views(user)["views"]
                # what the web client reads to show the projects kanban and form
                Project = self.env["project.project"].with_user(user)
                kanban_spec = dict.fromkeys(
                    self._view_fields(views["kanban"]["arch"]), {}
                )
                result = Project.web_search_read(
                    safe_eval(self.projects_action.domain), kanban_spec
                )
                self.assertIn(self.project.id, [rec["id"] for rec in result["records"]])
                form_spec = dict.fromkeys(self._view_fields(views["form"]["arch"]), {})
                records = Project.browse(self.project.id).web_read(form_spec)
                self.assertEqual(records[0]["id"], self.project.id)
                for view_type in ("kanban", "form"):
                    arch = views[view_type]["arch"]
                    self.assertNotIn("document_page_count", arch)
                    self.assertNotIn(wiki_action_name, arch)

    def test_read_without_document_rights(self):
        # read() without a field list reads the fields of fields_get()
        for user in (self.project_user, self.project_manager):
            with self.subTest(user=user.login):
                Project = self.env["project.project"].with_user(user)
                field_names = Project.fields_get(attributes=())
                self.assertNotIn("document_page_ids", field_names)
                self.assertNotIn("document_page_count", field_names)
        field_names = (
            self.env["project.project"]
            .with_user(self.wiki_user)
            .fields_get(attributes=())
        )
        self.assertIn("document_page_ids", field_names)
        self.assertIn("document_page_count", field_names)

    def test_pages_stay_hidden_without_document_rights(self):
        for user in (self.project_user, self.project_manager):
            with self.subTest(user=user.login):
                with self.assertRaises(AccessError):
                    self.env["document.page"].with_user(user).search([])

    def test_wiki_user_keeps_box_and_button(self):
        views = self._get_views(self.wiki_user)["views"]
        wiki_action_name = f'name="{self.wiki_action.id}"'
        for view_type in ("kanban", "form"):
            arch = views[view_type]["arch"]
            self.assertIn("document_page_count", arch)
            self.assertIn(wiki_action_name, arch)
        project = self.project.with_user(self.wiki_user)
        self.assertEqual(project.document_page_count, 1)
        domain = safe_eval(self.wiki_action.domain, {"active_id": project.id})
        self.assertEqual(
            self.env["document.page"].with_user(self.wiki_user).search_count(domain),
            project.document_page_count,
        )
