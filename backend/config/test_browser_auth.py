import json
from django.test import TestCase, Client, override_settings
from django.core.cache import cache
from apps.accounts.services import register_customer
from rest_framework_simplejwt.tokens import RefreshToken, TokenError


@override_settings(BROWSER_COOKIE_SECURE=True)
class BrowserAuthTests(TestCase):
    def setUp(self):
        cache.clear()
        register_customer(username="buyer", password="test-password-123")
        self.client = Client(enforce_csrf_checks=True)
        self.csrf = self.client.get("/browser-auth/csrf/").json()["csrfToken"]

    def post(self, endpoint, body=None, csrf=True):
        headers = {"HTTP_X_CSRFTOKEN": self.csrf} if csrf else {}
        return self.client.post("/browser-auth/" + endpoint + "/", json.dumps(body or {}),
                                content_type="application/json", **headers)

    def login(self):
        return self.post("login", {"username": "buyer", "password": "test-password-123"})

    def test_cookie_login_and_rotation(self):
        r = self.login()
        self.assertEqual(r.status_code, 200)
        self.assertEqual(set(r.json()), {"access"})
        cookie = r.cookies["yantra_refresh"]
        self.assertTrue(cookie["httponly"])
        self.assertTrue(cookie["secure"])
        self.assertEqual(cookie["samesite"], "Strict")
        self.assertEqual(cookie["path"], "/browser-auth/")
        first = cookie.value
        r = self.post("refresh")
        self.assertEqual(r.status_code, 200)
        self.assertNotEqual(first, r.cookies["yantra_refresh"].value)
        with self.assertRaises(TokenError):
            RefreshToken(first)
        self.assertEqual(self.client.get("/api/v1/accounts/me/",
            HTTP_AUTHORIZATION="Bearer "+r.json()["access"]).status_code, 200)

    def test_csrf_required(self):
        self.assertEqual(self.post("login", {"username":"buyer","password":"test-password-123"}, csrf=False).status_code, 403)
        self.assertEqual(self.login().status_code, 200)
        self.assertEqual(self.post("refresh", csrf=False).status_code, 403)
        self.assertEqual(self.post("logout", csrf=False).status_code, 403)

    def test_logout_revokes_refresh(self):
        token = self.login().cookies["yantra_refresh"].value
        r = self.post("logout")
        self.assertEqual(r.status_code, 200)
        self.assertEqual(r.cookies["yantra_refresh"]["max-age"], 0)
        self.client.cookies["yantra_refresh"] = token
        self.assertEqual(self.post("refresh").status_code, 401)

    def test_invalid_credentials(self):
        self.assertEqual(self.post("login", {"username":"buyer","password":"wrong"}).status_code, 401)
        self.assertNotIn("yantra_refresh", self.client.cookies)
