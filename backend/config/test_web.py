from django.test import SimpleTestCase, override_settings


class WebAppTests(SimpleTestCase):
    def test_pwa_routes(self):
        for path in ("/", "/app/app.js", "/app/style.css", "/app/manifest.webmanifest", "/sw.js"):
            self.assertEqual(self.client.get(path).status_code, 200, path)
        self.assertEqual(self.client.get("/app/unknown").status_code, 404)

    @override_settings(STRIPE_PUBLISHABLE_KEY="pk_live_fake")
    def test_live_key_not_exposed(self):
        self.assertEqual(self.client.get("/web-config/").json(), {"stripe_publishable_key": ""})

    @override_settings(STRIPE_PUBLISHABLE_KEY="pk_test_fake")
    def test_test_key_exposed(self):
        self.assertEqual(self.client.get("/web-config/").json(), {"stripe_publishable_key": "pk_test_fake"})
