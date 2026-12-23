from datetime import date, timedelta
from decimal import Decimal

from django.contrib.auth import get_user_model
from django.core.management.base import BaseCommand
from django.db import transaction
from django.utils import timezone

from donors.models import BloodDonationRecord, Donor, DonorProfile

User = get_user_model()


class Command(BaseCommand):
    help = 'Seed sample donor accounts and blood donation records for testing.'

    @transaction.atomic
    def handle(self, *args, **options):
        today = timezone.localdate()

        # Primary Sample Donor: john_donor
        john_user, created = User.objects.get_or_create(
            username='john_donor',
            defaults={
                'email': 'john.carter@bloodlink.org',
                'first_name': 'John',
                'last_name': 'Carter',
            },
        )
        if created:
            john_user.set_password('Donor@2026!')
            john_user.save()

        john_donor, _ = Donor.objects.get_or_create(
            user=john_user,
            defaults={
                'donor_code': 'BB-2026-1001',
                'blood_group': 'O+',
                'blood_group_status': 'verified',
                'blood_group_verified_at': timezone.now() - timedelta(days=365),
                'is_eligible': True,
            },
        )

        DonorProfile.objects.get_or_create(
            donor=john_donor,
            defaults={
                'phone_number': '+1 (555) 234-8910',
                'date_of_birth': date(1994, 5, 18),
                'gender': 'male',
                'address': '742 Evergreen Medical Plaza, Apt 4B',
                'city': 'Austin',
                'state': 'TX',
                'postal_code': '78701',
                'country': 'United States',
                'emergency_contact_name': 'Emily Carter',
                'emergency_contact_phone': '+1 (555) 234-9901',
                'medical_notes': 'No known allergies. Regular whole-blood donor.',
            },
        )

        sample_donations = [
            {
                'donation_code': 'DON-2025-0412',
                'donation_date': today - timedelta(days=340),
                'blood_group_at_donation': 'O+',
                'donation_type': 'whole_blood',
                'units_donated': Decimal('1.00'),
                'volume_ml': 450,
                'donation_center': 'Central Metro Blood Center - Austin',
                'hemoglobin_g_dl': Decimal('14.8'),
                'status': 'completed',
                'notes': 'Smooth donation, normal post-donation vitals.',
            },
            {
                'donation_code': 'DON-2025-0819',
                'donation_date': today - timedelta(days=235),
                'blood_group_at_donation': 'O+',
                'donation_type': 'whole_blood',
                'units_donated': Decimal('1.00'),
                'volume_ml': 450,
                'donation_center': 'St. Jude Regional Blood Bank',
                'hemoglobin_g_dl': Decimal('14.5'),
                'status': 'completed',
                'notes': 'Routine community blood drive.',
            },
            {
                'donation_code': 'DON-2026-0115',
                'donation_date': today - timedelta(days=145),
                'blood_group_at_donation': 'O+',
                'donation_type': 'platelets',
                'units_donated': Decimal('1.50'),
                'volume_ml': 300,
                'donation_center': 'Central Metro Blood Center - Austin',
                'hemoglobin_g_dl': Decimal('15.1'),
                'status': 'completed',
                'notes': 'Apheresis platelet donation.',
            },
            {
                'donation_code': 'DON-2026-0602',
                'donation_date': today - timedelta(days=70),
                'blood_group_at_donation': 'O+',
                'donation_type': 'whole_blood',
                'units_donated': Decimal('1.00'),
                'volume_ml': 450,
                'donation_center': 'University Health Donor Pavilion',
                'hemoglobin_g_dl': Decimal('14.9'),
                'status': 'completed',
                'notes': 'Donor eligible again after standard 56-day recovery.',
            },
        ]

        for item in sample_donations:
            BloodDonationRecord.objects.get_or_create(
                donation_code=item['donation_code'],
                defaults={'donor': john_donor, **item},
            )

        # Secondary Sample Donor: sarah_donor (useful for authorization/isolation tests)
        sarah_user, sarah_created = User.objects.get_or_create(
            username='sarah_donor',
            defaults={
                'email': 'sarah.jenkins@bloodlink.org',
                'first_name': 'Sarah',
                'last_name': 'Jenkins',
            },
        )
        if sarah_created:
            sarah_user.set_password('Donor@2026!')
            sarah_user.save()

        sarah_donor, _ = Donor.objects.get_or_create(
            user=sarah_user,
            defaults={
                'donor_code': 'BB-2026-1002',
                'blood_group': 'A-',
                'blood_group_status': 'verified',
                'blood_group_verified_at': timezone.now() - timedelta(days=90),
                'is_eligible': True,
            },
        )
        DonorProfile.objects.get_or_create(
            donor=sarah_donor,
            defaults={
                'phone_number': '+1 (555) 890-3321',
                'date_of_birth': date(1997, 11, 4),
                'gender': 'female',
                'address': '118 Oakridge Ave',
                'city': 'Dallas',
                'state': 'TX',
                'postal_code': '75201',
                'country': 'United States',
            },
        )
        BloodDonationRecord.objects.get_or_create(
            donation_code='DON-2026-0701',
            defaults={
                'donor': sarah_donor,
                'donation_date': today - timedelta(days=28),
                'blood_group_at_donation': 'A-',
                'donation_type': 'whole_blood',
                'units_donated': Decimal('1.00'),
                'volume_ml': 450,
                'donation_center': 'Dallas Regional Blood Center',
                'hemoglobin_g_dl': Decimal('13.6'),
                'status': 'completed',
                'notes': 'Recent successful donation.',
            },
        )

        self.stdout.write(
            self.style.SUCCESS(
                'Sample donors seeded successfully! '
                'Test account -> username: john_donor | password: Donor@2026!'
            )
        )
