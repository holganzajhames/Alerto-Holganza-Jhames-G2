from io import StringIO
from uuid import uuid4

from django.contrib.auth import get_user_model
from django.core.management import call_command
from django.test import Client, TestCase, override_settings
from django.urls import reverse

from .models import AlertReview, Notification, SOSReport


class SOSFlowTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        users = get_user_model()
        cls.student = users.objects.create_user("student", "student@example.com")
        cls.other = users.objects.create_user("other", "other@example.com")
        cls.reviewer = users.objects.create_user("reviewer", "reviewer@example.com", is_staff=True)
        cls.data = {"category": "medical", "location": "Main Hall", "description": "Demo incident."}

    def url(self, name, report=None):
        return reverse(f"incidents:{name}", args=[report.pk] if report else [])

    def submit(self, **fields):
        return self.client.post(self.url("create"), {**self.data, "submission_key": str(uuid4()), **fields}, follow=True)

    def make_report(self):
        return SOSReport.objects.create(reporter=self.student, **self.data)

    def test_student_crud_and_ownership(self):
        self.client.force_login(self.student)
        response = self.submit(latitude="0", longitude="123.456789", location_accuracy_m="10.5",
                               reporter=self.other.pk, status="confirmed")
        self.assertContains(response, "SOS report submitted.")
        report = SOSReport.objects.get()
        self.assertEqual(report.reporter, self.student)
        self.assertEqual(report.status, SOSReport.Status.UNVERIFIED)
        self.assertEqual(report.location_status, "available")
        self.assertContains(self.client.get(self.url("list")), "Main Hall")
        self.assertContains(self.client.get(self.url("detail", report)), "Approximate GPS coordinates")

        self.client.force_login(self.other)
        self.assertNotContains(self.client.get(self.url("list")), "Main Hall")
        for name in ("detail", "edit", "delete"):
            self.assertEqual(self.client.get(self.url(name, report)).status_code, 404)
        self.assertEqual(self.client.post(self.url("edit", report), self.data).status_code, 404)
        self.assertEqual(self.client.post(self.url("delete", report)).status_code, 404)

        self.client.force_login(self.student)
        self.assertContains(self.client.post(
            self.url("edit", report), {**self.data, "location": "Library"}, follow=True,
        ), "SOS report updated.")
        report.refresh_from_db()
        self.assertEqual(report.location, "Library")
        self.assertEqual(report.location_status, "unavailable")
        self.assertContains(self.client.get(self.url("delete", report)), "permanently removes")
        self.assertTrue(SOSReport.objects.filter(pk=report.pk).exists())
        self.assertContains(self.client.post(self.url("delete", report), follow=True), "SOS report deleted.")
        self.assertFalse(SOSReport.objects.filter(pk=report.pk).exists())

    def test_validation_errors(self):
        self.client.force_login(self.student)
        cases = [
            ({"location": " "}, "location"),
            ({"category": "unexpected"}, "category"),
            ({"latitude": "90.1", "longitude": "123"}, "latitude"),
            ({"longitude": "123"}, "latitude"),
            ({"location_accuracy_m": "10"}, "location_accuracy_m"),
        ]
        for fields, key in cases:
            with self.subTest(fields=fields):
                response = self.submit(**fields)
                self.assertIn(key, response.context["form"].errors)
        self.assertFalse(SOSReport.objects.exists())

    def test_review_finalizes_once_and_locks_student_mutations(self):
        report = self.make_report()
        self.client.force_login(self.reviewer)
        self.assertContains(self.client.get(self.url("review_list")), "Main Hall")
        self.assertContains(self.client.get(self.url("review_detail", report)), "Save decision")
        review_url = self.url("review_detail", report)
        self.assertContains(self.client.post(review_url, {"decision": "confirmed"}, follow=True),
                            "SOS report confirmed.")
        self.assertContains(self.client.post(review_url, {"decision": "dismissed"}, follow=True),
                            "already been reviewed")
        report.refresh_from_db()
        self.assertEqual(report.status, SOSReport.Status.CONFIRMED)
        self.assertEqual(AlertReview.objects.get(report=report).reviewer, self.reviewer)
        self.assertEqual(Notification.objects.filter(report=report).count(), 1)

        self.client.force_login(self.student)
        self.assertContains(self.client.get(self.url("detail", report)), "Confirmed")
        self.assertContains(self.client.post(self.url("edit", report), self.data, follow=True), "no longer be edited")
        self.assertContains(self.client.post(self.url("delete", report), follow=True), "no longer be deleted")

    def test_dismissal_creates_no_notification(self):
        report = self.make_report()
        self.client.force_login(self.reviewer)
        url = self.url("review_detail", report)
        response = self.client.post(url, {"decision": "invalid"})
        self.assertIn("decision", response.context["form"].errors)
        self.assertFalse(AlertReview.objects.exists())
        self.client.post(url, {"decision": "dismissed", "remarks": "Duplicate test entry."})
        report.refresh_from_db()
        self.assertEqual(report.status, SOSReport.Status.DISMISSED)
        self.assertFalse(Notification.objects.exists())

    def test_roles_and_csrf(self):
        report = self.make_report()
        self.assertRedirects(self.client.get(self.url("list")), "/login/?next=/incidents/")
        self.client.force_login(self.student)
        self.assertEqual(self.client.get(self.url("review_list")).status_code, 403)
        self.assertEqual(self.client.post(self.url("review_detail", report), {"decision": "confirmed"}).status_code, 403)
        self.client.force_login(self.reviewer)
        self.assertEqual(self.client.post(self.url("create"), self.data).status_code, 403)
        secure_client = Client(enforce_csrf_checks=True)
        secure_client.force_login(self.student)
        self.assertEqual(secure_client.post(self.url("delete", report)).status_code, 403)

    @override_settings(DEBUG=True)
    def test_demo_accounts_seed_and_sign_in(self):
        output = StringIO()
        call_command("seed_pd2_demo", confirm_demo_database=True, stdout=output)
        credentials = dict(line.split() for line in output.getvalue().splitlines())
        call_command("seed_pd2_demo", confirm_demo_database=True, stdout=StringIO())
        for username, title in [
            ("pd2_student", "Student dashboard"),
            ("pd2_reviewer", "Administrator dashboard"),
        ]:
            self.client.logout()
            response = self.client.post(reverse("login"), {
                "username": username, "password": credentials[username],
            }, follow=True)
            self.assertContains(response, title)


class PD3HardeningTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        users = get_user_model()
        cls.student = users.objects.create_user("pd3student", "student3@example.com")
        cls.other = users.objects.create_user("pd3other", "other3@example.com")
        cls.reviewer = users.objects.create_user("pd3staff", "staff3@example.com", is_staff=True)
        cls.data = {"category": "medical", "location": "Main Hall", "description": "Demo incident."}

    def setUp(self):
        self.report = SOSReport.objects.create(reporter=self.student, **self.data)
        self.create_url = reverse("incidents:create")
        self.detail_url = reverse("incidents:detail", args=[self.report.pk])
        self.edit_url = reverse("incidents:edit", args=[self.report.pk])
        self.delete_url = reverse("incidents:delete", args=[self.report.pk])
        self.review_url = reverse("incidents:review_detail", args=[self.report.pk])

    def payload(self, **fields):
        return {**self.data, "submission_key": str(uuid4()), **fields}

    def test_valid_manual_location_submission(self):
        self.client.force_login(self.student)
        response = self.client.post(self.create_url, self.payload(location="Library"))
        self.assertEqual(response.status_code, 302)
        report = SOSReport.objects.get(location="Library")
        self.assertEqual(report.reporter_id, self.student.pk)
        self.assertEqual(report.location_status, "unavailable")
        self.assertEqual(report.status, "unverified")

    def test_invalid_location_and_gps_rejected(self):
        self.client.force_login(self.student)
        for fields, error in [
            ({"location": "  "}, "location"),
            ({"description": " "}, "description"),
            ({"latitude": "10"}, "longitude"),
            ({"latitude": "-91", "longitude": "10"}, "latitude"),
            ({"latitude": "10", "longitude": "181"}, "longitude"),
            ({"latitude": "10", "longitude": "20", "location_accuracy_m": "-1"}, "location_accuracy_m"),
            ({"submission_key": "not-a-uuid"}, "submission_key"),
        ]:
            with self.subTest(fields=fields):
                response = self.client.post(self.create_url, self.payload(**fields))
                self.assertEqual(response.status_code, 200)
                self.assertIn(error, response.context["form"].errors)
                self.assertContains(response, "could not be saved")
        self.assertEqual(SOSReport.objects.count(), 1)

    def test_login_required_for_every_core_url(self):
        urls = [
            reverse("incidents:list"), self.create_url, self.detail_url, self.edit_url,
            self.delete_url, reverse("incidents:review_list"), self.review_url,
        ]
        for url in urls:
            with self.subTest(url=url):
                self.assertRedirects(self.client.get(url), f"/login/?next={url}", fetch_redirect_response=False)
                self.assertRedirects(self.client.post(url), f"/login/?next={url}", fetch_redirect_response=False)

    def test_other_student_cannot_view_or_mutate(self):
        self.client.force_login(self.other)
        for url in (self.detail_url, self.edit_url, self.delete_url):
            self.assertEqual(self.client.get(url).status_code, 404)
        self.assertEqual(self.client.post(self.edit_url, self.data).status_code, 404)
        self.assertEqual(self.client.post(self.delete_url).status_code, 404)
        self.report.refresh_from_db()
        self.assertEqual(self.report.location, "Main Hall")

    def test_student_cannot_review_and_staff_cannot_submit(self):
        self.client.force_login(self.student)
        self.assertEqual(self.client.get(self.review_url).status_code, 403)
        self.assertEqual(self.client.post(self.review_url, {"decision": "confirmed"}).status_code, 403)
        self.client.force_login(self.reviewer)
        self.assertEqual(self.client.get(self.create_url).status_code, 403)
        self.assertEqual(self.client.post(self.create_url, self.payload()).status_code, 403)
        self.assertFalse(AlertReview.objects.exists())

    def test_duplicate_post_returns_same_report(self):
        self.client.force_login(self.student)
        payload = self.payload(location="Library")
        first = self.client.post(self.create_url, payload)
        second = self.client.post(self.create_url, payload)
        self.assertEqual(first.status_code, 302)
        self.assertEqual(first["Location"], second["Location"])
        self.assertEqual(SOSReport.objects.filter(location="Library").count(), 1)
        # A separate intentional report has a new token.
        self.client.post(self.create_url, self.payload(location="Library"))
        self.assertEqual(SOSReport.objects.filter(location="Library").count(), 2)

    def test_get_does_not_update_delete_or_review(self):
        self.client.force_login(self.student)
        self.assertEqual(self.client.get(self.edit_url, {"location": "Tampered"}).status_code, 200)
        self.assertContains(self.client.get(self.delete_url), "permanently removes")
        self.report.refresh_from_db()
        self.assertEqual(self.report.location, "Main Hall")
        self.client.force_login(self.reviewer)
        self.assertEqual(self.client.get(self.review_url, {"decision": "confirmed"}).status_code, 200)
        self.assertFalse(AlertReview.objects.exists())
        self.assertFalse(Notification.objects.exists())

    def test_mutation_posts_require_csrf(self):
        client = Client(enforce_csrf_checks=True)
        client.force_login(self.student)
        for url in (self.create_url, self.edit_url, self.delete_url):
            self.assertEqual(client.post(url, self.payload()).status_code, 403)
        client.force_login(self.reviewer)
        self.assertEqual(client.post(self.review_url, {"decision": "confirmed"}).status_code, 403)

    @override_settings(DEBUG=False)
    def test_custom_404_for_missing_invalid_and_large_ids(self):
        self.client.force_login(self.student)
        for url in ("/unknown-page/", "/incidents/not-a-number/", "/incidents/9999999999999999999999999/"):
            response = self.client.get(url)
            self.assertContains(response, "Page not found", status_code=404)
            self.assertTemplateUsed(response, "404.html")

    @override_settings(DEBUG=False)
    def test_review_rolls_back_and_custom_500_hides_error(self):
        from unittest.mock import patch
        client = Client(raise_request_exception=False)
        client.force_login(self.reviewer)
        with patch("incidents.views.Notification.objects.create", side_effect=RuntimeError("private failure detail")):
            response = client.post(self.review_url, {"decision": "confirmed"})
        self.assertContains(response, "Something went wrong", status_code=500)
        self.assertNotContains(response, "private failure detail", status_code=500)
        self.report.refresh_from_db()
        self.assertEqual(self.report.status, "unverified")
        self.assertFalse(AlertReview.objects.exists())
        self.assertFalse(Notification.objects.exists())

    def test_database_rejects_bad_records_and_duplicate_key(self):
        from django.db import IntegrityError, transaction
        key = uuid4()
        SOSReport.objects.create(reporter=self.student, submission_key=key, **self.data)
        for fields in [
            {"category": "bad"}, {"location": " "}, {"description": ""},
            {"latitude": 10}, {"latitude": 10, "longitude": 200}, {"submission_key": key},
        ]:
            with self.subTest(fields=fields):
                with self.assertRaises(IntegrityError), transaction.atomic():
                    SOSReport.objects.create(reporter=self.student, **{**self.data, **fields})

    def test_description_is_escaped(self):
        self.report.description = "<script>alert('xss')</script>"
        self.report.save(update_fields=["description"])
        self.client.force_login(self.student)
        response = self.client.get(self.detail_url)
        self.assertNotContains(response, "<script>alert(")
        self.assertContains(response, "&lt;script&gt;")
