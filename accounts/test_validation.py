"""PD3: server-side validation on the standard feature forms."""
from django.test import TestCase
from django.urls import reverse

from .models import User
from .tests import PASSWORD, make_coordinator


class RegistrationValidationTests(TestCase):
    def setUp(self):
        self.coordinator = make_coordinator()

    def data(self, **overrides):
        data = {
            "first_name": "Juan", "last_name": "Dela Cruz", "email": "juan@school.edu",
            "student_number": "23-1111-222", "program": "BSCS", "year_level": "2",
            "coordinator": self.coordinator.pk, "contact_number": "",
            "password1": PASSWORD, "password2": PASSWORD,
        }
        data.update(overrides)
        return data

    def test_invalid_contact_number_shows_error_instead_of_crashing(self):
        # Before PD3 this raised an uncaught ValidationError in save() (HTTP 500).
        resp = self.client.post(reverse("accounts:register_student"), self.data(contact_number="call me"))
        self.assertEqual(resp.status_code, 200)
        self.assertContains(resp, "Enter a valid contact number")
        self.assertFalse(User.objects.filter(email="juan@school.edu").exists())

    def test_contact_number_spaces_and_dashes_are_accepted(self):
        self.client.post(reverse("accounts:register_student"), self.data(contact_number="0917-123 4567"))
        user = User.objects.get(email="juan@school.edu")
        self.assertEqual(user.student_profile.contact_number, "09171234567")

    def test_names_must_be_letters(self):
        resp = self.client.post(reverse("accounts:register_student"), self.data(first_name="<b>J0hn</b>"))
        self.assertContains(resp, "Use letters only")
        self.assertFalse(User.objects.filter(email="juan@school.edu").exists())

    def test_tampered_coordinator_id_is_rejected(self):
        resp = self.client.post(reverse("accounts:register_student"), self.data(coordinator="999999"))
        self.assertContains(resp, "Select a valid choice")
        self.assertFalse(User.objects.filter(email="juan@school.edu").exists())
