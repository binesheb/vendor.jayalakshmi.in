from django.test import TestCase

class FoundationTests(TestCase):
    def test_home(self):
        response = self.client.get("/", HTTP_HOST="localhost")
        self.assertContains(response, "Jayalakshmi Vendor Portal")

    def test_health(self):
        response = self.client.get("/health/", HTTP_HOST="localhost")
        self.assertEqual(response.json(), {"status": "ok"})
