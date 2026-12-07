"""
PD3 core feature tests: OJT Postings & Applications.

Run with:  python manage.py test            (whole project)
           python manage.py test tests      (only this file)

Grouped by what the PD3 checklist asks for:
  1. Valid input           4. Blocked access to another user's record
  2. Invalid input         5. Business rules and data integrity
  3. Login required        6. Delete confirmation and POST-only actions
"""
from datetime import timedelta

from django.test import TestCase
from django.urls import reverse
from django.utils import timezone

from accounts.models import User
from accounts.tests import make_company, make_coordinator, make_student
from applications.models import MAX_ACTIVE_APPLICATIONS, Application
from postings.models import Field, OjtPosting
from postings.tests import make_posting, posting_form_data

RESUME = "https://drive.google.com/file/d/resume"


class CoreFeatureSetup(TestCase):
    """Two companies, two students, one open posting owned by company A."""

    def setUp(self):
        self.coordinator = make_coordinator()
        self.company_a_user = make_company("hr@acme.com")
        self.company_a = self.company_a_user.company_profile
        self.company_a.verify(self.coordinator)
        self.company_b_user = make_company("hr@globex.com")
        self.company_b = self.company_b_user.company_profile
        self.company_b.verify(self.coordinator)

        self.student_user = make_student(self.coordinator, "juan@school.edu", "23-0001-001")
        self.student = self.student_user.student_profile
        self.student.resume_url = RESUME
        self.student.save()
        self.other_student_user = make_student(self.coordinator, "ana@school.edu", "23-0002-002")
        self.other_student = self.other_student_user.student_profile
        self.other_student.resume_url = RESUME
        self.other_student.save()

        self.posting = make_posting(self.company_a, title="Web Dev Intern", slots=2)

    def apply_as(self, user, posting=None, cover="I would love to join your team."):
        self.client.force_login(user)
        return self.client.post(reverse("applications:apply", args=[(posting or self.posting).pk]),
                                {"cover_letter": cover})


# ---------------------------------------------------------------------------
# 1. Valid input
# ---------------------------------------------------------------------------
class ValidInputTests(CoreFeatureSetup):
    def test_company_creates_and_publishes_posting(self):
        self.client.force_login(self.company_a_user)
        resp = self.client.post(reverse("postings:create"), {**posting_form_data(), "publish": "1"})
        posting = OjtPosting.objects.get(title="QA Intern")
        self.assertRedirects(resp, reverse("postings:manage_detail", args=[posting.pk]))  # redirect after POST
        self.assertEqual(posting.company, self.company_a)
        self.assertEqual(posting.status, OjtPosting.Status.OPEN)
        self.assertIsNotNone(posting.published_at)

    def test_student_applies_with_valid_data(self):
        self.client.force_login(self.student_user)
        resp = self.client.post(reverse("applications:apply", args=[self.posting.pk]),
                                {"cover_letter": "I would love to join your team."}, follow=True)
        application = Application.objects.get(student=self.student, posting=self.posting)
        self.assertEqual(resp.redirect_chain[-1][0], reverse("applications:detail", args=[application.pk]))
        self.assertContains(resp, "was submitted")  # success message
        self.assertEqual(application.status, Application.Status.PENDING)
        self.assertEqual(application.resume_url_snapshot, RESUME)

    def test_company_accepts_applicant(self):
        self.apply_as(self.student_user)
        application = Application.objects.get()
        self.client.force_login(self.company_a_user)
        resp = self.client.post(reverse("applications:decide", args=[application.pk]),
                                {"action": "accept", "remarks": "Welcome aboard"}, follow=True)
        self.assertContains(resp, "You accepted")
        application.refresh_from_db()
        self.assertEqual(application.status, Application.Status.ACCEPTED)
        self.assertIsNotNone(application.reviewed_at)


# ---------------------------------------------------------------------------
# 2. Invalid input
# ---------------------------------------------------------------------------
class InvalidInputTests(CoreFeatureSetup):
    def setUp(self):
        super().setUp()
        self.client.force_login(self.company_a_user)

    def test_posting_with_missing_and_out_of_range_values_is_rejected(self):
        resp = self.client.post(reverse("postings:create"),
                                posting_form_data(title="", duration_weeks="30", slots="0"))
        self.assertEqual(resp.status_code, 200)
        self.assertContains(resp, "This field is required")
        self.assertContains(resp, "less than or equal to 24")
        self.assertContains(resp, "greater than or equal to 1")
        self.assertContains(resp, "Please fix the errors below")
        self.assertFalse(OjtPosting.objects.filter(title="").exists())

    def test_past_deadline_is_rejected(self):
        yesterday = (timezone.localdate() - timedelta(days=1)).isoformat()
        resp = self.client.post(reverse("postings:create"), posting_form_data(application_deadline=yesterday))
        self.assertContains(resp, "cannot be earlier than the posting date")
        self.assertFalse(OjtPosting.objects.filter(title="QA Intern").exists())

    def test_whitespace_only_text_is_rejected(self):
        resp = self.client.post(reverse("postings:create"),
                                posting_form_data(title="   ", description="          "))
        self.assertContains(resp, "This field is required", count=2)

    def test_tampered_field_id_is_rejected(self):
        resp = self.client.post(reverse("postings:create"), posting_form_data(field="999999"))
        self.assertContains(resp, "Select a valid choice")

    def test_reject_without_remarks_is_refused(self):
        application = Application.submit(self.student, self.posting)
        resp = self.client.post(reverse("applications:decide", args=[application.pk]),
                                {"action": "reject", "remarks": "   "})
        self.assertContains(resp, "Remarks are required when rejecting")
        application.refresh_from_db()
        self.assertEqual(application.status, Application.Status.PENDING)

    def test_unknown_decision_action_is_refused(self):
        application = Application.submit(self.student, self.posting)
        self.client.post(reverse("applications:decide", args=[application.pk]), {"action": "delete"})
        application.refresh_from_db()
        self.assertEqual(application.status, Application.Status.PENDING)

    def test_overlong_cover_letter_is_rejected(self):
        resp = self.apply_as(self.student_user, cover="x" * 3001)
        self.assertContains(resp, "under 3,000 characters")
        self.assertFalse(Application.objects.exists())


# ---------------------------------------------------------------------------
# 3. Login required
# ---------------------------------------------------------------------------
class LoginRequiredTests(CoreFeatureSetup):
    def test_every_core_page_redirects_anonymous_users_to_login(self):
        application = Application.submit(self.student, self.posting)
        urls = [
            reverse("postings:browse"),
            reverse("postings:detail", args=[self.posting.pk]),
            reverse("postings:my_postings"),
            reverse("postings:create"),
            reverse("postings:manage_detail", args=[self.posting.pk]),
            reverse("postings:edit", args=[self.posting.pk]),
            reverse("postings:close", args=[self.posting.pk]),
            reverse("applications:my_applications"),
            reverse("applications:apply", args=[self.posting.pk]),
            reverse("applications:detail", args=[application.pk]),
            reverse("applications:withdraw", args=[application.pk]),
            reverse("applications:all_applicants"),
            reverse("applications:applicant_detail", args=[application.pk]),
            reverse("applications:student_applications"),
            reverse("accounts:company_list"),
        ]
        login_url = reverse("accounts:login")
        for url in urls:
            with self.subTest(url=url):
                resp = self.client.get(url)
                self.assertEqual(resp.status_code, 302)
                self.assertTrue(resp["Location"].startswith(f"{login_url}?next="))

    def test_anonymous_post_does_not_change_data(self):
        application = Application.submit(self.student, self.posting)
        self.client.post(reverse("applications:decide", args=[application.pk]), {"action": "accept"})
        self.client.post(reverse("postings:close", args=[self.posting.pk]))
        application.refresh_from_db()
        self.posting.refresh_from_db()
        self.assertEqual(application.status, Application.Status.PENDING)
        self.assertEqual(self.posting.status, OjtPosting.Status.OPEN)


# ---------------------------------------------------------------------------
# 4. Blocked access to another user's record / wrong role
# ---------------------------------------------------------------------------
class BlockedAccessTests(CoreFeatureSetup):
    def test_company_cannot_view_or_edit_another_companys_posting(self):
        self.client.force_login(self.company_b_user)
        for name in ("postings:manage_detail", "postings:edit", "applications:posting_applicants"):
            with self.subTest(url=name):
                self.assertEqual(self.client.get(reverse(name, args=[self.posting.pk])).status_code, 404)
        resp = self.client.post(reverse("postings:edit", args=[self.posting.pk]), posting_form_data(title="Hacked"))
        self.assertEqual(resp.status_code, 404)
        self.client.post(reverse("postings:close", args=[self.posting.pk]))
        self.posting.refresh_from_db()
        self.assertEqual(self.posting.title, "Web Dev Intern")
        self.assertEqual(self.posting.status, OjtPosting.Status.OPEN)

    def test_student_cannot_view_or_withdraw_another_students_application(self):
        application = Application.submit(self.other_student, self.posting)
        self.client.force_login(self.student_user)
        self.assertEqual(self.client.get(reverse("applications:detail", args=[application.pk])).status_code, 404)
        self.assertEqual(self.client.get(reverse("applications:edit", args=[application.pk])).status_code, 404)
        self.assertEqual(self.client.post(reverse("applications:withdraw", args=[application.pk])).status_code, 404)
        application.refresh_from_db()
        self.assertEqual(application.status, Application.Status.PENDING)

    def test_company_cannot_decide_on_another_companys_applicant(self):
        application = Application.submit(self.student, self.posting)
        self.client.force_login(self.company_b_user)
        self.assertEqual(
            self.client.get(reverse("applications:applicant_detail", args=[application.pk])).status_code, 404)
        resp = self.client.post(reverse("applications:decide", args=[application.pk]), {"action": "accept"})
        self.assertEqual(resp.status_code, 404)
        application.refresh_from_db()
        self.assertEqual(application.status, Application.Status.PENDING)

    def test_wrong_role_is_blocked_in_the_view(self):
        application = Application.submit(self.student, self.posting)
        self.client.force_login(self.student_user)
        resp = self.client.post(reverse("applications:decide", args=[application.pk]), {"action": "accept"},
                                follow=True)
        self.assertContains(resp, "You do not have permission")
        self.client.force_login(self.company_a_user)
        resp = self.client.post(reverse("accounts:company_verify", args=[self.company_b.pk]), follow=True)
        self.assertContains(resp, "You do not have permission")
        application.refresh_from_db()
        self.assertEqual(application.status, Application.Status.PENDING)

    def test_student_cannot_open_draft_posting_by_id(self):
        draft = make_posting(self.company_a, title="Secret draft", status=OjtPosting.Status.DRAFT)
        self.client.force_login(self.student_user)
        self.assertEqual(self.client.get(reverse("postings:detail", args=[draft.pk])).status_code, 404)
        self.assertEqual(self.client.get(reverse("applications:apply", args=[draft.pk])).status_code, 404)

    def test_account_without_profile_gets_403_not_500(self):
        orphan = User.objects.create_user(email="orphan@acme.com", password="Konek2026pass", role=User.Role.COMPANY)
        self.client.force_login(orphan)
        resp = self.client.get(reverse("postings:my_postings"))
        self.assertEqual(resp.status_code, 403)
        self.assertTemplateUsed(resp, "403.html")


# ---------------------------------------------------------------------------
# 5. Business rules and data integrity
# ---------------------------------------------------------------------------
class BusinessRuleTests(CoreFeatureSetup):
    def test_duplicate_submission_creates_only_one_application(self):
        self.apply_as(self.student_user)
        resp = self.apply_as(self.student_user)  # e.g. double click or browser back + resubmit
        self.assertEqual(Application.objects.filter(student=self.student).count(), 1)
        self.assertRedirects(resp, reverse("applications:detail", args=[Application.objects.get().pk]))

    def test_cannot_exceed_max_active_applications(self):
        for i in range(MAX_ACTIVE_APPLICATIONS):
            Application.submit(self.student, make_posting(self.company_b, title=f"Posting {i}"))
        resp = self.apply_as(self.student_user)
        self.assertEqual(resp.status_code, 302)
        self.assertFalse(Application.objects.filter(posting=self.posting).exists())

    def test_cannot_accept_more_students_than_slots(self):
        posting = make_posting(self.company_a, title="One slot", slots=1)
        first = Application.submit(self.student, posting)
        second = Application.submit(self.other_student, posting)
        first.accept()
        self.client.force_login(self.company_a_user)
        resp = self.client.post(reverse("applications:decide", args=[second.pk]), {"action": "accept"}, follow=True)
        self.assertContains(resp, "already filled")
        second.refresh_from_db()
        posting.refresh_from_db()
        self.assertEqual(second.status, Application.Status.PENDING)
        self.assertEqual(posting.status, OjtPosting.Status.CLOSED)  # auto-closed when full

    def test_final_decision_cannot_be_changed(self):
        application = Application.submit(self.student, self.posting)
        application.reject("Not a fit right now")
        self.client.force_login(self.company_a_user)
        resp = self.client.post(reverse("applications:decide", args=[application.pk]), {"action": "accept"},
                                follow=True)
        self.assertContains(resp, "cannot be changed")
        application.refresh_from_db()
        self.assertEqual(application.status, Application.Status.REJECTED)

    def test_rejecting_company_closes_postings_atomically(self):
        self.client.force_login(self.coordinator.user)
        self.client.post(reverse("accounts:company_reject", args=[self.company_a.pk]),
                         {"rejection_reason": "Business permit could not be verified."})
        self.company_a.refresh_from_db()
        self.posting.refresh_from_db()
        self.assertEqual(self.company_a.verification_status, "rejected")
        self.assertEqual(self.posting.status, OjtPosting.Status.CLOSED)

    def test_postings_are_protected_from_hard_delete(self):
        from django.db.models import ProtectedError

        Application.submit(self.student, self.posting)
        with self.assertRaises(ProtectedError):  # on_delete=PROTECT keeps application history (BR-06)
            self.posting.delete()


# ---------------------------------------------------------------------------
# 6. Delete confirmation and POST-only actions
# ---------------------------------------------------------------------------
class ConfirmationTests(CoreFeatureSetup):
    def test_close_posting_asks_for_confirmation_first(self):
        self.client.force_login(self.company_a_user)
        resp = self.client.get(reverse("postings:close", args=[self.posting.pk]))
        self.assertContains(resp, "Close this posting?")
        self.posting.refresh_from_db()
        self.assertEqual(self.posting.status, OjtPosting.Status.OPEN)  # GET changed nothing
        self.client.post(reverse("postings:close", args=[self.posting.pk]))
        self.posting.refresh_from_db()
        self.assertEqual(self.posting.status, OjtPosting.Status.CLOSED)

    def test_withdraw_asks_for_confirmation_first(self):
        application = Application.submit(self.student, self.posting)
        self.client.force_login(self.student_user)
        resp = self.client.get(reverse("applications:withdraw", args=[application.pk]))
        self.assertContains(resp, "Withdraw this application?")
        application.refresh_from_db()
        self.assertEqual(application.status, Application.Status.PENDING)
        resp = self.client.post(reverse("applications:withdraw", args=[application.pk]), follow=True)
        self.assertContains(resp, "was withdrawn")
        application.refresh_from_db()
        self.assertEqual(application.status, Application.Status.WITHDRAWN)

    def test_state_changing_actions_refuse_get(self):
        application = Application.submit(self.student, self.posting)
        self.client.force_login(self.company_a_user)
        self.assertEqual(self.client.get(reverse("applications:decide", args=[application.pk])).status_code, 405)
        self.assertEqual(self.client.get(reverse("postings:publish", args=[self.posting.pk])).status_code, 405)
        self.client.force_login(self.coordinator.user)
        self.assertEqual(self.client.get(reverse("accounts:company_verify", args=[self.company_b.pk])).status_code,
                         405)
        self.assertEqual(self.client.get(reverse("accounts:logout")).status_code, 405)
