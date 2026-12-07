"""PD3: custom error pages instead of Django debug pages, and invalid IDs never crash."""
from django.http import HttpResponse
from django.test import Client, TestCase, override_settings
from django.urls import path, reverse

from .tests import make_company, make_coordinator, make_student


def boom(request):
    raise RuntimeError("simulated server error")


def ok(request):
    return HttpResponse("ok")


from config.urls import urlpatterns as project_urlpatterns  # noqa: E402

urlpatterns = [path("boom/", boom), path("ok/", ok), *project_urlpatterns]


class ErrorPageTests(TestCase):
    def setUp(self):
        self.coordinator = make_coordinator()
        self.student_user = make_student(self.coordinator)
        self.company_user = make_company()

    def test_unknown_url_shows_custom_404(self):
        resp = self.client.get("/this-page-does-not-exist/")
        self.assertEqual(resp.status_code, 404)
        self.assertTemplateUsed(resp, "404.html")
        self.assertContains(resp, "Page not found", status_code=404)

    def test_missing_posting_id_returns_404_not_crash(self):
        self.client.force_login(self.student_user)
        resp = self.client.get(reverse("postings:detail", args=[999999]))
        self.assertEqual(resp.status_code, 404)
        self.assertTemplateUsed(resp, "404.html")

    def test_missing_ids_return_404_for_every_role(self):
        self.client.force_login(self.company_user)
        for name in ("postings:manage_detail", "postings:edit", "applications:applicant_detail"):
            with self.subTest(url=name):
                self.assertEqual(self.client.get(reverse(name, args=[999999])).status_code, 404)
        self.client.force_login(self.coordinator.user)
        self.assertEqual(self.client.get(reverse("accounts:company_detail", args=[999999])).status_code, 404)

    def test_non_numeric_id_is_404(self):
        self.client.force_login(self.student_user)
        self.assertEqual(self.client.get("/postings/abc/").status_code, 404)

    @override_settings(ROOT_URLCONF="accounts.test_error_pages", DEBUG=False)
    def test_server_error_shows_custom_500_without_traceback(self):
        client = Client(raise_request_exception=False)
        with self.assertLogs("django.request", level="ERROR") as logs:
            resp = client.get("/boom/")
        self.assertIn("simulated server error", " ".join(logs.output))  # logged for the developer only
        self.assertEqual(resp.status_code, 500)
        self.assertContains(resp, "Something went wrong", status_code=500)
        self.assertNotContains(resp, "Traceback", status_code=500)
        self.assertNotContains(resp, "simulated server error", status_code=500)

    @override_settings(ROOT_URLCONF="accounts.test_error_pages")
    def test_post_without_csrf_token_is_rejected_with_custom_page(self):
        client = Client(enforce_csrf_checks=True)
        resp = client.post("/ok/", {})
        self.assertEqual(resp.status_code, 403)
        self.assertContains(resp, "This form has expired", status_code=403)
