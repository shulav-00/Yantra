from django.contrib.auth import get_user_model
from django.test import TestCase

class FoundationTests(TestCase):
    def test_custom_user(self):
        user = get_user_model().objects.create_user(username="customer", password="test-password")
        self.assertTrue(user.check_password("test-password"))

    def test_health(self):
        self.assertEqual(self.client.get("/api/v1/health/").json(), {"status": "ok"})
