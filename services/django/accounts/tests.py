from uuid import uuid4

from agents.models import Agent
from django.core.cache import cache
from django.core.management import call_command
from django.test import TestCase
from rest_framework.test import APIClient

from .models import Audit, Membership, User, Workspace


class SessionTests(TestCase):
    def setUp(self):
        cache.clear()
        self.client = APIClient(enforce_csrf_checks=True)
        self.creds = {"email": "One@example.org", "password": "Cobalt!37-river"}
        self.signup = dict(self.creds, name="Test user", role="admin")

    def post(self, action, data, csrf=True):
        headers = {}
        if csrf:
            headers["HTTP_X_CSRFTOKEN"] = self.client.get("/api/v1/auth/csrf/").json()[
                "csrfToken"
            ]
        return self.client.post(
            f"/api/v1/auth/{action}/", data, format="json", **headers
        )

    def test_session_lifecycle(self):
        me = "/api/v1/auth/me/"
        self.assertEqual(self.client.get(me).status_code, 401)
        self.assertEqual(self.post("signup", self.signup, False).status_code, 403)
        self.assertEqual(self.post("signup", self.signup).status_code, 201)
        self.assertEqual(
            self.post("signup", dict(self.signup, email="one@example.org")).status_code,
            409,
        )
        self.assertEqual(self.post("login", self.creds, False).status_code, 403)
        self.assertEqual(
            self.post("login", dict(self.creds, password="wrong")).status_code, 401
        )
        result = self.post("login", self.creds)
        self.assertEqual(result.status_code, 200)
        self.assertTrue(result.cookies["sessionid"]["httponly"])
        self.assertEqual(result.json(), self.client.get(me).json())
        self.assertEqual(result.json()["user"]["memberships"], [])
        self.assertEqual(result.json()["user"]["email"], "one@example.org")
        self.assertNotIn("password", result.json()["user"])
        self.assertEqual(self.post("logout", {}, False).status_code, 403)
        self.assertEqual(self.post("logout", {}).status_code, 204)
        self.assertEqual(self.client.get(me).status_code, 401)

    def test_weak_password(self):
        self.assertEqual(
            self.post("signup", dict(self.signup, password="abc")).status_code, 400
        )
        self.assertFalse(User.objects.exists())


class RegistryTests(TestCase):
    def setUp(self):
        self.client = APIClient()
        self.user = User.objects.create_user("a@example.org")
        call_command("grant_access", self.user.email, "North", "admin")
        self.scope = Workspace.objects.get()
        self.other = Workspace.objects.create(name="South")
        self.base = "/api/v1/agents/"
        self.data = {"id": str(uuid4()), "name": "Node", "workspace_id": self.scope.id}

    def register(self, **kwargs):
        return self.client.post(
            self.base + "register/", {**self.data, **kwargs}, format="json"
        )

    def test_registration_and_access(self):
        self.assertEqual(self.register().status_code, 401)
        self.client.force_login(self.user)
        self.assertEqual(self.register(workspace_id=self.other.id).status_code, 404)
        response = self.register()
        self.assertEqual(response.status_code, 201)
        token = response.json()["token"]
        self.assertEqual(self.register().status_code, 409)
        self.assertEqual(Agent.objects.count(), 1)
        url = self.base + self.data["id"] + "/"
        self.assertNotIn(token, self.client.get(url).content.decode())
        self.assertNotIn("digest", self.client.get(self.base).content.decode())
        self.assertNotEqual(token, self.client.post(url + "rotate/").json()["token"])
        self.assertFalse(self.client.post(url + "revoke/").json()["agent"]["active"])
        self.assertIsNone(Agent.objects.get().key_digest)
        self.assertEqual(Audit.objects.count(), 4)
        Membership.objects.update(role="analyst")
        self.assertEqual(self.client.get(url).status_code, 200)
        self.assertEqual(self.register().status_code, 403)
        self.assertEqual(self.client.post(url + "rotate/").status_code, 403)
        Membership.objects.update(workspace=self.other, role="admin")
        self.assertEqual(self.client.get(self.base).json()["count"], 0)
        self.assertEqual(self.client.get(url).status_code, 404)
        self.assertEqual(self.client.post(url + "revoke/").status_code, 404)
