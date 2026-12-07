# License AGPL-3.0 or later (https://www.gnu.org/licenses/agpl.html).

from odoo.tests import common, new_test_user, tagged


@tagged("post_install", "-at_install")
class TestProjectTaskAccess(common.TransactionCase):
    """Users without document rights can read and duplicate tasks with pages."""

    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls.project_user = new_test_user(
            cls.env,
            login="dppt_project_user",
            groups="base.group_user,project.group_project_user",
        )
        cls.project_manager = new_test_user(
            cls.env,
            login="dppt_project_manager",
            groups="base.group_user,project.group_project_manager",
        )
        cls.wiki_user = new_test_user(
            cls.env,
            login="dppt_wiki_user",
            groups="base.group_user,project.group_project_user,"
            "document_knowledge.group_document_user",
        )
        cls.project = cls.env["project.project"].create(
            {"name": "Wiki Project", "privacy_visibility": "employees"}
        )
        cls.task = cls.env["project.task"].create(
            {"name": "Task with page", "project_id": cls.project.id}
        )
        cls.page = cls.env["document.page"].create(
            {
                "name": "Task page",
                "type": "content",
                "project_id": cls.project.id,
                "task_ids": [(4, cls.task.id)],
            }
        )

    def test_read_without_document_rights(self):
        # read() without a field list reads the fields of fields_get()
        for user in (self.project_user, self.project_manager):
            with self.subTest(user=user.login):
                field_names = (
                    self.env["project.task"].with_user(user).fields_get(attributes=())
                )
                self.assertNotIn("document_page_ids", field_names)
                self.assertNotIn("document_page_count", field_names)
        field_names = (
            self.env["project.task"].with_user(self.wiki_user).fields_get(attributes=())
        )
        self.assertIn("document_page_ids", field_names)
        self.assertIn("document_page_count", field_names)

    def test_copy_without_document_rights(self):
        for user in (self.project_user, self.project_manager):
            with self.subTest(user=user.login):
                copy = self.task.with_user(user).copy()
                # read back as the test's superuser
                self.assertFalse(copy.with_env(self.env).document_page_ids)
                self.assertEqual(self.task.document_page_ids, self.page)

    def test_copy_with_document_rights(self):
        copy = self.task.with_user(self.wiki_user).copy()
        self.assertEqual(copy.with_env(self.env).document_page_ids, self.page)
        self.assertEqual(self.task.document_page_ids, self.page)

    def test_copy_project_without_document_rights(self):
        project_copy = self.project.with_user(self.project_manager).copy()
        task_copy = project_copy.with_env(self.env).task_ids
        self.assertEqual(task_copy.mapped("name"), [self.task.name])
        self.assertFalse(task_copy.document_page_ids)
        self.assertEqual(self.task.document_page_ids, self.page)
