"""Dynamic roles, personal permissions and their guards."""

from datetime import timedelta

from django.utils import timezone

from apps.accounts.models import AccessRole, User
from apps.core.permissions import ALL_PERMISSIONS, Perm, Role, effective_permissions
from apps.core.testing import APITestBase


class AccessTestBase(APITestBase):
    def patch_user(self, target, by=None, **data):
        self.auth(by or self.admin)
        return self.client.patch(f"/api/v1/users/{target.pk}/", data, format="json")

    def fresh(self, user):
        return User.objects.get(pk=user.pk)

    def task_payload(self, direction=None, executor=None):
        return {
            "title": "Hisobot",
            "description": "Matn",
            "direction": str((direction or self.finance).pk),
            "executor": str((executor or self.executor).pk),
            "due_at": (timezone.now() + timedelta(days=2)).isoformat(),
            "requirement": "TEXT_ONLY",
        }

    def create_status(self, user, **kwargs):
        self.auth(self.fresh(user))
        return self.client.post("/api/v1/tasks/", self.task_payload(**kwargs), format="json").status_code


class RoleTests(AccessTestBase):
    def test_seeded_roles_use_known_permissions(self):
        self.assertEqual(set(AccessRole.objects.values_list("code", flat=True)), set(Role.values))
        for role in AccessRole.objects.all():
            self.assertLessEqual(set(role.permissions), set(ALL_PERMISSIONS), role.code)

    def test_catalogue(self):
        self.auth(self.executor)
        groups = self.client.get("/api/v1/permissions/").json()
        codes = [item["code"] for group in groups for item in group["permissions"]]
        self.assertEqual(codes, ALL_PERMISSIONS)

    def test_role_crud(self):
        self.auth(self.executor)
        body = {"name": "Kotib", "permissions": ["COMMENT", "CREATE_TASK", "COMMENT"]}
        self.assertEqual(self.client.post("/api/v1/roles/", body, format="json").status_code, 403)

        self.auth(self.admin)
        response = self.client.post("/api/v1/roles/", body, format="json")
        self.assertEqual(response.status_code, 201, response.content)
        role = response.json()
        self.assertEqual((role["code"], role["is_system"]), ("KOTIB", False))
        self.assertEqual(role["permissions"], ["CREATE_TASK", "COMMENT"])
        self.assertEqual(self.client.post("/api/v1/roles/", body, format="json").status_code, 400)
        bad = {"name": "X", "permissions": ["ROOT"]}
        self.assertEqual(self.client.post("/api/v1/roles/", bad, format="json").status_code, 400)
        # A name without Latin letters still gets a code.
        response = self.client.post("/api/v1/roles/", {"name": "Котиб", "permissions": []}, format="json")
        self.assertEqual(response.status_code, 201, response.content)

        url = f"/api/v1/roles/{role['id']}/"
        self.assertEqual(self.patch_user(self.executor, role="KOTIB").status_code, 200)
        self.assertEqual(self.client.delete(url).status_code, 409)
        self.assertEqual(self.patch_user(self.executor, role="EXECUTOR").status_code, 200)
        self.assertEqual(self.client.delete(url).status_code, 204)
        system = AccessRole.objects.get(code="EXECUTOR")
        self.assertEqual(self.client.delete(f"/api/v1/roles/{system.pk}/").status_code, 400)

    def test_editing_a_role_changes_its_users_at_once(self):
        self.assertEqual(self.create_status(self.executor), 403)
        role = AccessRole.objects.get(code="EXECUTOR")
        self.auth(self.admin)
        response = self.client.patch(
            f"/api/v1/roles/{role.pk}/", {"permissions": [*role.permissions, "CREATE_TASK"]}, format="json"
        )
        self.assertEqual(response.status_code, 200, response.content)
        self.assertEqual(self.create_status(self.executor), 201)
        # Without VIEW_ALL_TASKS only the employee's own direction is open.
        self.assertEqual(self.create_status(self.executor, direction=self.social, executor=self.other_executor), 403)

    def test_administrator_role_cannot_be_locked_out(self):
        role = AccessRole.objects.get(code="ADMIN")
        self.auth(self.admin)
        response = self.client.patch(f"/api/v1/roles/{role.pk}/", {"permissions": ["VIEW_USERS"]}, format="json")
        self.assertEqual(response.status_code, 400)

    def test_role_manager_cannot_drop_own_right(self):
        role = AccessRole.objects.create(code="HR", name="HR", permissions=["MANAGE_ROLES"])
        user = User.objects.create_user(username="hr", full_name="HR", role="HR")
        self.auth(user)
        response = self.client.patch(f"/api/v1/roles/{role.pk}/", {"permissions": []}, format="json")
        self.assertEqual(response.status_code, 400)


class PersonalPermissionTests(AccessTestBase):
    def test_executor_with_administrator_permissions(self):
        admin_permissions = AccessRole.objects.get(code="ADMIN").permissions
        response = self.patch_user(self.executor, extra_permissions=admin_permissions)
        self.assertEqual(response.status_code, 200, response.content)

        executor = self.fresh(self.executor)
        self.assertEqual(executor.role, "EXECUTOR")
        self.assertLessEqual(set(admin_permissions), effective_permissions(executor))
        self.auth(executor)
        self.assertIn("MANAGE_ROLES", self.client.get("/api/v1/auth/me/").json()["permissions"])
        self.assertEqual(
            self.client.post("/api/v1/roles/", {"name": "Y", "permissions": []}, format="json").status_code, 201
        )
        self.assertEqual(self.create_status(executor, direction=self.social, executor=self.other_executor), 201)

    def test_denied_permission_wins_over_the_role(self):
        self.assertEqual(self.patch_user(self.mayor, denied_permissions=["CREATE_TASK"]).status_code, 200)
        self.assertEqual(self.create_status(self.mayor), 403)

    def test_same_permission_cannot_be_granted_and_denied(self):
        response = self.patch_user(self.mayor, extra_permissions=["COMMENT"], denied_permissions=["COMMENT"])
        self.assertEqual(response.status_code, 400)

    def test_only_employees_with_accept_permission_get_tasks(self):
        self.assertEqual(self.create_status(self.admin, executor=self.deputy), 400)
        self.assertEqual(self.patch_user(self.deputy, extra_permissions=["ACCEPT_TASK"]).status_code, 200)
        self.assertEqual(self.create_status(self.admin, executor=self.deputy), 201)

        self.auth(self.admin)
        rows = self.client.get("/api/v1/users/?can_execute=true").json()["results"]
        self.assertEqual({row["username"] for row in rows}, {"executor", "executor2", "deputy"})
        self.assertTrue(all(row["can_execute"] for row in rows))

    def test_unknown_role_is_rejected(self):
        self.assertEqual(self.patch_user(self.executor, role="NOPE").status_code, 400)

    def test_nobody_edits_their_own_access(self):
        self.assertEqual(self.patch_user(self.admin, role="EXECUTOR").status_code, 400)
        self.assertEqual(self.patch_user(self.admin, extra_permissions=["FINAL_SIGN"]).status_code, 400)
        self.assertEqual(self.patch_user(self.admin, blocked=True).status_code, 400)
        # Sending unchanged values together with other fields is fine.
        self.assertEqual(self.patch_user(self.admin, role="ADMIN", position="Bosh admin").status_code, 200)

    def test_direction_managers_can_pick_from_all_employees(self):
        self.auth(self.executor)
        self.assertEqual(self.client.get("/api/v1/users/").status_code, 403)
        self.patch_user(self.executor, extra_permissions=["MANAGE_DIRECTIONS"])
        self.auth(self.fresh(self.executor))
        response = self.client.get("/api/v1/users/")
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.json()["count"], User.objects.count())


class EscalationTests(AccessTestBase):
    """MANAGE_USERS alone must not lead to administrator or signer rights."""

    def setUp(self):
        AccessRole.objects.create(code="HR", name="Kadrlar", permissions=["VIEW_USERS", "MANAGE_USERS"])
        self.hr = User.objects.create_user(username="hr", full_name="Kadrlar", role="HR")

    def test_can_manage_ordinary_employees(self):
        self.auth(self.hr)
        body = {"full_name": "Yangi", "role": "EXECUTOR", "phone": "+998901112233"}
        self.assertEqual(self.client.post("/api/v1/users/", body, format="json").status_code, 201)
        self.assertEqual(self.patch_user(self.executor, by=self.hr, position="Bosh").status_code, 200)

    def test_cannot_create_or_promote_privileged_employees(self):
        self.auth(self.hr)
        for role in ("ADMIN", "FINAL_SIGNER", "HR"):
            body = {"full_name": "Yangi", "role": role}
            self.assertEqual(self.client.post("/api/v1/users/", body, format="json").status_code, 403, role)
        bulk = {"employees": [{"full_name": "Yangi", "role": "ADMIN"}]}
        self.assertEqual(self.client.post("/api/v1/users/import/", bulk, format="json").status_code, 403)
        self.assertEqual(self.patch_user(self.executor, by=self.hr, role="ADMIN").status_code, 403)
        self.assertEqual(self.patch_user(self.executor, by=self.hr, extra_permissions=["COMMENT"]).status_code, 403)
        self.assertFalse(User.objects.filter(full_name="Yangi").exists())

    def test_cannot_take_over_an_administrator(self):
        self.assertEqual(self.patch_user(self.admin, by=self.hr, phone="+998901112233").status_code, 403)
        self.assertEqual(self.client.delete(f"/api/v1/users/{self.admin.pk}/").status_code, 403)
        response = self.client.post(f"/api/v1/users/{self.admin.pk}/set-password/", {"password": "An0ther-Pass-99"})
        self.assertEqual(response.status_code, 403)

    def test_cannot_edit_roles(self):
        self.auth(self.hr)
        self.assertEqual(self.client.post("/api/v1/roles/", {"name": "Z", "permissions": []}).status_code, 403)


class DynamicWorkflowTests(AccessTestBase):
    def test_custom_roles_run_the_whole_workflow(self):
        """No built-in role takes part: permissions alone drive every step."""
        AccessRole.objects.create(
            code="CHIEF",
            name="Bo'lim boshlig'i",
            permissions=[Perm.VIEW_DIRECTION_TASKS, Perm.CREATE_TASK, Perm.FIRST_SIGN, Perm.RETURN_TASK],
        )
        AccessRole.objects.create(code="WORKER", name="Xodim", permissions=[Perm.ACCEPT_TASK, Perm.SUBMIT_REPORT])
        AccessRole.objects.create(code="BOSS", name="Rahbar", permissions=[Perm.VIEW_ALL_TASKS, Perm.FINAL_SIGN])

        def make(role, direction=None):
            return User.objects.create_user(username=role.lower(), full_name=role, role=role, direction=direction)

        chief, worker, boss = make("CHIEF", self.social), make("WORKER", self.social), make("BOSS")
        self.auth(chief)
        response = self.client.post("/api/v1/tasks/", self.task_payload(self.social, worker), format="json")
        self.assertEqual(response.status_code, 201, response.content)
        url = f"/api/v1/tasks/{response.json()['id']}/"

        self.assertEqual(self.client.post(f"{url}accept/").status_code, 403)
        self.auth(worker)
        self.assertEqual(self.client.post(f"{url}accept/").status_code, 200)
        with self.captureOnCommitCallbacks(execute=True):
            response = self.client.post(f"{url}submit/", {"report_text": "Bajarildi"}, format="json")
        self.assertEqual(response.json()["status"], "DEPUTY_REVIEW")
        self.assertEqual(self.client.post(f"{url}sign/").status_code, 403)
        # Nobody leads the direction, so every eligible reviewer is told.
        self.auth(chief)
        self.assertEqual(self.client.get("/api/v1/notifications/unread-count/").json()["unread"], 1)
        self.assertEqual(self.client.get("/api/v1/tasks/?awaiting_me=true").json()["count"], 1)
        self.assertEqual(self.client.post(f"{url}sign/").json()["status"], "FINAL_REVIEW")
        self.assertEqual(self.client.post(f"{url}sign/").status_code, 403)
        self.auth(boss)
        self.assertEqual(self.client.post(f"{url}return/", {"reason": "x"}, format="json").status_code, 403)
        self.assertEqual(self.client.post(f"{url}sign/").json()["status"], "COMPLETED")

    def test_audit_is_limited_to_own_direction_without_wide_rights(self):
        self.create_task(direction=self.social, executor=self.other_executor)
        self.assertEqual(self.patch_user(self.executor, extra_permissions=["VIEW_AUDIT"]).status_code, 200)
        self.auth(self.fresh(self.executor))
        entries = self.client.get("/api/v1/audit/").json()["results"]
        self.assertFalse([entry for entry in entries if entry["category"] == "TASK"])
