import os
from uuid import UUID

from django.contrib.auth import get_user_model
from django.core.management.base import BaseCommand, CommandError
from django.db import transaction

from incidents.models import AlertReview, Notification, SOSReport


class Command(BaseCommand):
    help = "Create synthetic assessment accounts and sample reports on a dedicated demo database."

    @transaction.atomic
    def handle(self, *args, **options):
        if os.environ.get("DEMO_SEED") != "True":
            raise CommandError("Set DEMO_SEED=True only on a dedicated assessment database.")
        users = get_user_model()
        accounts = []
        for name, staff, env in (
            ("demo_student", False, "DEMO_STUDENT_PASSWORD"),
            ("demo_reviewer", True, "DEMO_REVIEWER_PASSWORD"),
        ):
            password = os.environ.get(env)
            if not password or len(password) < 12:
                raise CommandError(f"{env} must contain a test password of at least 12 characters.")
            email = f"{name}@example.com"
            user, created = users.objects.get_or_create(
                username=name, defaults={"email": email, "is_staff": staff}
            )
            if user.email != email or user.is_staff != staff or user.is_superuser or not user.is_active:
                raise CommandError(f"{name} conflicts with an existing non-demo account.")
            if not user.check_password(password):
                user.set_password(password)
                user.save(update_fields=["password"])
            accounts.append(user)
        student, reviewer = accounts
        for number, category, location, description, decision in (
            (1, "medical", "Demo campus clinic", "SAMPLE ONLY: simulated medical incident.", "unverified"),
            (2, "security", "Demo library entrance", "SAMPLE ONLY: simulated security concern.", "confirmed"),
            (3, "other", "Demo courtyard", "SAMPLE ONLY: simulated report dismissed after review.", "dismissed"),
        ):
            report, created = SOSReport.objects.get_or_create(
                reporter=student, submission_key=UUID(int=number),
                defaults={"category": category, "location": location, "description": description, "status": decision},
            )
            if created and decision != "unverified":
                AlertReview.objects.create(report=report, reviewer=reviewer, decision=decision, remarks="Synthetic demonstration only.")
                if decision == "confirmed":
                    Notification.objects.create(report=report, title=f"Confirmed campus incident #{report.pk}", message=f"{report.get_category_display()} at {report.location}.")
        self.stdout.write(self.style.SUCCESS("Assessment demo accounts and sample reports are ready."))
