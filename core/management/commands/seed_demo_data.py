import uuid
from datetime import timedelta
from django.core.management.base import BaseCommand, CommandError
from django.conf import settings
from django.utils import timezone
from django.db import transaction
from accounts.models import User
from tourists.models import TouristProfile, EmergencyContact
from teams.models import ResponseTeam, IncidentAssignment, ResponseNote
from incidents.models import Incident, StatusHistory
from emergency.models import SOSAlert
from locations.models import Location, SharingSession
from notifications.models import Notification


class Command(BaseCommand):
    help = "Seeds clearly labeled demonstration data for local development (Refuses to run when DEBUG=False)."

    def handle(self, *args, **options):
        # Strict safety guard: refuse to run if DEBUG is False per Section 13
        if not settings.DEBUG:
            raise CommandError("REFUSED: seed_demo_data cannot be executed when DEBUG=False.")

        self.stdout.write(self.style.WARNING("Seeding demo data into database..."))

        with transaction.atomic():
            # 1. Admin Account
            admin_user, _ = User.objects.get_or_create(
                email="admin@example.com",
                defaults={"role": User.ROLE_ADMIN, "is_staff": True, "is_superuser": True},
            )
            admin_user.set_password("AdminPass123!")
            admin_user.save()

            # 2. Two Response Teams
            # Team 1: Alpha
            t1_user, _ = User.objects.get_or_create(
                email="team.alpha@responder.local",
                defaults={"role": User.ROLE_RESPONSE_TEAM},
            )
            t1_user.set_password("TeamAlpha123!")
            t1_user.save()
            team1, _ = ResponseTeam.objects.get_or_create(
                user=t1_user,
                defaults={
                    "team_name": "North Sector Alpha Rescue",
                    "contact_number": "+15551112222",
                    "availability_status": ResponseTeam.STATUS_AVAILABLE,
                },
            )

            # Team 2: Bravo
            t2_user, _ = User.objects.get_or_create(
                email="team.bravo@responder.local",
                defaults={"role": User.ROLE_RESPONSE_TEAM},
            )
            t2_user.set_password("TeamBravo123!")
            t2_user.save()
            team2, _ = ResponseTeam.objects.get_or_create(
                user=t2_user,
                defaults={
                    "team_name": "Coastal Patrol Bravo",
                    "contact_number": "+15553334444",
                    "availability_status": ResponseTeam.STATUS_BUSY,
                },
            )

            # 3. Three Tourists
            tourists_data = [
                ("emma.tourist@example.com", "TouristPass123!", "Emma Watson", "+15559871111", "David Watson", "Father", "+15559872222"),
                ("carlos.tourist@example.com", "TouristPass123!", "Carlos Garcia", "+34612345678", "Maria Garcia", "Spouse", "+34687654321"),
                ("yuki.tourist@example.com", "TouristPass123!", "Yuki Tanaka", "+81901234567", "Ken Tanaka", "Brother", "+81909876543"),
            ]

            created_tourists = []
            for email, pwd, full_name, mobile, c_name, c_rel, c_phone in tourists_data:
                user, _ = User.objects.get_or_create(email=email, defaults={"role": User.ROLE_TOURIST})
                user.set_password(pwd)
                user.save()

                profile, _ = TouristProfile.objects.get_or_create(
                    user=user,
                    defaults={
                        "full_name": full_name,
                        "mobile_number": mobile,
                        "privacy_policy_accepted": True,
                        "privacy_policy_accepted_at": timezone.now(),
                    },
                )

                EmergencyContact.objects.get_or_create(
                    profile=profile,
                    contact_name=c_name,
                    defaults={"relationship": c_rel, "phone_number": c_phone, "is_primary": True},
                )
                created_tourists.append(user)

            t_emma, t_carlos, t_yuki = created_tourists

            # 4. Active Consented Location Sharing Session for Emma
            session = SharingSession.objects.create(
                tourist=t_emma,
                is_active=True,
                started_at=timezone.now(),
            )
            Location.objects.create(
                tourist=t_emma,
                latitude=15.2993260,
                longitude=74.1239960,
                accuracy=10.0,
                recorded_at=timezone.now(),
                sharing_session_id=str(session.session_id),
                source=Location.SOURCE_SHARING,
            )

            # 5. Incidents & Varied Statuses
            # Incident 1: SOS Alert by Carlos (PENDING Triage)
            sos_inc = Incident.objects.create(
                tourist=t_carlos,
                incident_type=Incident.TYPE_MEDICAL,
                title="EMERGENCY SOS: Severe allergic reaction on mountain trek",
                description="Tourist stung by insect, swelling and difficulty breathing. Requires immediate medical kit.",
                latitude=15.3120000,
                longitude=74.1350000,
                location_text="Valley view trail, marker 12",
                incident_datetime=timezone.now() - timedelta(minutes=15),
                priority=Incident.PRIORITY_HIGH,
                status=Incident.STATUS_PENDING,
                contact_info="+34612345678",
            )
            SOSAlert.objects.create(
                tourist=t_carlos,
                incident=sos_inc,
                client_request_id=uuid.uuid4(),
                alert_message="Severe allergic reaction on mountain trek",
                latitude=15.3120000,
                longitude=74.1350000,
                location_text="Valley view trail, marker 12",
                location_recorded_at=timezone.now() - timedelta(minutes=15),
                status=SOSAlert.STATUS_PENDING,
            )
            StatusHistory.objects.create(
                incident=sos_inc,
                old_status=Incident.STATUS_PENDING,
                new_status=Incident.STATUS_PENDING,
                changed_by=t_carlos,
                note="SOS Emergency triggered.",
            )

            # Incident 2: Responding Incident by Yuki assigned to Coastal Patrol Bravo
            resp_inc = Incident.objects.create(
                tourist=t_yuki,
                incident_type=Incident.TYPE_ACCIDENT,
                title="Riptide distress near South Beach",
                description="Swimmer caught in undertow, assisted to shore by bystanders. Requires evaluation.",
                latitude=15.2850000,
                longitude=73.9900000,
                location_text="South Beach lifeguard tower 2",
                incident_datetime=timezone.now() - timedelta(hours=1),
                priority=Incident.PRIORITY_HIGH,
                status=Incident.STATUS_RESPONDING,
                contact_info="+81901234567",
            )
            IncidentAssignment.objects.create(
                incident=resp_inc,
                team=team2,
                assigned_by=admin_user,
                assignment_status=IncidentAssignment.STATUS_ACCEPTED,
                accepted_at=timezone.now() - timedelta(minutes=45),
                notes="Deployed coastal rescue boat unit.",
            )
            ResponseNote.objects.create(
                incident=resp_inc,
                team=team2,
                author=t2_user,
                note="Unit arrived on scene. First aid administered, vitals stable.",
            )

            # Incident 3: Resolved Incident by Emma
            res_inc = Incident.objects.create(
                tourist=t_emma,
                incident_type=Incident.TYPE_MISSING_BELONGINGS,
                title="Lost passport wallet at heritage museum",
                description="Wallet containing passport and credit card left near ticket booth.",
                location_text="National Heritage Museum Main Lobby",
                incident_datetime=timezone.now() - timedelta(days=1),
                priority=Incident.PRIORITY_LOW,
                status=Incident.STATUS_RESOLVED,
                resolved_at=timezone.now() - timedelta(hours=18),
                resolution_notes="Wallet located at museum lost & found desk and verified by tourist.",
            )
            StatusHistory.objects.create(
                incident=res_inc,
                old_status=Incident.STATUS_RESPONDING,
                new_status=Incident.STATUS_RESOLVED,
                changed_by=admin_user,
                note="Wallet returned to tourist.",
            )

            # Welcome notifications
            for u in [admin_user, t_emma, t_carlos, t_yuki, t1_user, t2_user]:
                Notification.objects.create(
                    user=u,
                    title="Welcome to Tourist Safety",
                    message="Demo dataset initialized successfully. All systems operational.",
                    notification_type=Notification.TYPE_REGISTRATION,
                )

        self.stdout.write(self.style.SUCCESS("\n" + "="*60))
        self.stdout.write(self.style.SUCCESS("DEMO DATA SEEDED SUCCESSFULLY"))
        self.stdout.write(self.style.SUCCESS("="*60))
        self.stdout.write("Credentials (for development use only):")
        self.stdout.write("  • Admin:         admin@example.com           / AdminPass123!")
        self.stdout.write("  • Response Team: team.alpha@responder.local  / TeamAlpha123! (Alpha Rescue - Available)")
        self.stdout.write("  • Response Team: team.bravo@responder.local  / TeamBravo123! (Bravo Patrol - Busy)")
        self.stdout.write("  • Tourist 1:     emma.tourist@example.com    / TouristPass123! (Active GPS sharing)")
        self.stdout.write("  • Tourist 2:     carlos.tourist@example.com  / TouristPass123! (Active SOS Alert)")
        self.stdout.write("  • Tourist 3:     yuki.tourist@example.com    / TouristPass123!")
        self.stdout.write(self.style.SUCCESS("="*60 + "\n"))
