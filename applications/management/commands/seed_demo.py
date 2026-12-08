"""
Create one test account per role plus sample companies, postings and applications, so the core
feature can be demonstrated (locally or on the deployed site).

Usage:  python manage.py seed_demo

Safe to run more than once: existing records are reused. Each run also keeps the demo postings
usable on a long-running deployment: deadlines that are less than 30 days away are moved to
120 days from today, and demo postings that were closed but still have free slots are reopened.
"""
from datetime import timedelta

from django.core.management.base import BaseCommand
from django.db import transaction
from django.utils import timezone

from accounts.models import Company, SchoolCoordinator, Student, User
from applications.models import Application
from postings.models import Field, OjtPosting

PASSWORD = "OjtKonek2026"
MIN_DAYS_LEFT, NEW_DEADLINE_DAYS = 30, 120


def get_or_create_user(email, role):
    user, created = User.objects.get_or_create(email=email, defaults={"role": role})
    if created:
        user.set_password(PASSWORD)
        user.save()
    return user


def get_or_create_company(email, coordinator, verify, **profile):
    user = get_or_create_user(email, User.Role.COMPANY)
    company, _ = Company.objects.get_or_create(user=user, defaults=profile)
    if verify and not company.is_verified:
        company.verify(coordinator)
    return company


def get_or_create_student(email, coordinator, **profile):
    user = get_or_create_user(email, User.Role.STUDENT)
    student, _ = Student.objects.get_or_create(user=user, defaults=dict(coordinator=coordinator, **profile))
    return student


def keep_open(posting):
    """Keep a demo posting usable: future deadline, and Open unless all its slots are filled."""
    today = timezone.localdate()
    if posting.application_deadline < today + timedelta(days=MIN_DAYS_LEFT):
        OjtPosting.objects.filter(pk=posting.pk).update(
            application_deadline=today + timedelta(days=NEW_DEADLINE_DAYS), updated_at=timezone.now()
        )
        posting.refresh_from_db()
    if posting.status != OjtPosting.Status.OPEN and posting.accepted_count < posting.slots:
        posting.publish()


def apply(student, posting, cover_letter, outcome=None, remarks=""):
    """Create an application once and move it to the wanted status (only when first created)."""
    application, created = Application.objects.get_or_create(
        student=student, posting=posting,
        defaults=dict(cover_letter=cover_letter, resume_url_snapshot=student.resume_url),
    )
    if created and outcome == "under_review":
        application.mark_under_review()
    elif created and outcome == "accepted":
        application.mark_under_review()
        application.accept(remarks)
    elif created and outcome == "rejected":
        application.reject(remarks)
    return application


class Command(BaseCommand):
    help = "Create demo accounts (coordinator, students, companies), sample postings and applications."

    @transaction.atomic
    def handle(self, *args, **options):
        coord_user = get_or_create_user("coordinator@ojtkonek.test", User.Role.COORDINATOR)
        coordinator, _ = SchoolCoordinator.objects.get_or_create(
            user=coord_user,
            defaults=dict(first_name="Maria", last_name="Santos", department="College of Computer Studies",
                          contact_number="09171112222"),
        )

        juan = get_or_create_student(
            "student@ojtkonek.test", coordinator, student_number="23-0001-001", first_name="Juan",
            last_name="Dela Cruz", program="BSIT", year_level=3, contact_number="09181234567",
            resume_url="https://drive.google.com/file/d/demo-resume/view",
        )
        ana = get_or_create_student(
            "ana.student@ojtkonek.test", coordinator, student_number="23-0002-002", first_name="Ana",
            last_name="Reyes", program="BSCS", year_level=4, contact_number="09191234567",
            resume_url="https://drive.google.com/file/d/demo-resume-ana/view",
            portfolio_url="https://github.com/",
        )

        bytewave = get_or_create_company(
            "company@ojtkonek.test", coordinator, verify=True,
            company_name="Bytewave Solutions Inc.", industry="Software Development", address="Unit 5, IT Park",
            city="Cebu City", contact_person="Ana Reyes", contact_number="0322345678",
            website_url="https://example.com", description="We build web and mobile apps for local businesses.",
        )
        datalabs = get_or_create_company(
            "datalabs@ojtkonek.test", coordinator, verify=True,
            company_name="Cebu Data Labs", industry="Data and Analytics", address="3F Skyrise 4, IT Park",
            city="Cebu City", contact_person="Paolo Lim", contact_number="0323456789",
            website_url="https://example.org", description="Analytics and dashboards for retail and logistics.",
        )
        get_or_create_company(
            "pending.company@ojtkonek.test", coordinator, verify=False,
            company_name="Northpoint Networks", industry="Telecommunications", address="88 Osmeña Blvd",
            city="Cebu City", contact_person="Mark Lim", contact_number="0329876543",
        )

        deadline = timezone.localdate() + timedelta(days=NEW_DEADLINE_DAYS)
        samples = [
            (bytewave, "Junior Web Developer Intern", "Web Development", "Cebu City", 12, 3,
             "Build features in Django and React with our product team.", "Python, HTML/CSS, Git"),
            (bytewave, "QA Tester Intern", "QA/Testing", "Mandaue City", 8, 2,
             "Write test cases and test our web apps before release.", "Attention to detail"),
            (bytewave, "Network Support Intern", "Networking", "Cebu City", 16, 1,
             "Help maintain office networks and troubleshoot issues.", "Basic networking (CCNA a plus)"),
            (datalabs, "Data Analyst Intern", "Data and Analytics", "Cebu City", 10, 2,
             "Clean data and build dashboards for our clients.", "SQL, Excel or Python"),
            (datalabs, "Mobile App Developer Intern", "Mobile Development", "Lapu-Lapu City", 12, 2,
             "Help build our Flutter field-sales app.", "Dart or Kotlin basics"),
        ]
        postings = {}
        for company, title, field, location, weeks, slots, desc, req in samples:
            field_obj = Field.objects.filter(field_name=field).first() or Field.objects.get(field_name="Web Development")
            posting, _ = OjtPosting.objects.get_or_create(
                company=company, title=title,
                defaults=dict(field=field_obj, location=location, duration_weeks=weeks, slots=slots,
                              application_deadline=deadline, description=desc, requirements=req),
            )
            keep_open(posting)
            postings[title] = posting

        apply(juan, postings["Junior Web Developer Intern"],
              "I am a 3rd-year BSIT student who enjoys building web apps.")
        apply(juan, postings["Data Analyst Intern"], "I like working with SQL and spreadsheets.",
              outcome="under_review")
        apply(ana, postings["QA Tester Intern"], "I have written unit tests for my thesis project.",
              outcome="accepted", remarks="Welcome! Please report on the first Monday of next month.")
        apply(ana, postings["Mobile App Developer Intern"], "I built a Flutter app for a class project.",
              outcome="rejected", remarks="We are looking for someone who can start this month.")

        self.stdout.write(self.style.SUCCESS("Demo data ready. Test accounts (password for all: %s):" % PASSWORD))
        for email, role in [
            ("coordinator@ojtkonek.test", "School Coordinator"),
            ("student@ojtkonek.test", "Student"),
            ("ana.student@ojtkonek.test", "Student (second)"),
            ("company@ojtkonek.test", "Company (verified)"),
            ("datalabs@ojtkonek.test", "Company (verified, second)"),
            ("pending.company@ojtkonek.test", "Company (pending verification)"),
        ]:
            self.stdout.write(f"  {role:32} {email}")
