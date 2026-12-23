from datetime import date, timedelta
from decimal import Decimal
from io import BytesIO
import shutil
import tempfile

from django.contrib.auth import get_user_model
from django.core.files.uploadedfile import SimpleUploadedFile
from django.db import IntegrityError, transaction
from django.test import TestCase, override_settings
from django.urls import reverse
from PIL import Image

from .models import (
    BloodDonationRecord,
    BloodGroupVerificationRequest,
    Donor,
    DonorProfile,
)

User = get_user_model()


def create_test_image(filename='avatar.png', fmt='PNG'):
    buffer = BytesIO()
    image = Image.new('RGB', (120, 120), color=(220, 38, 38))
    image.save(buffer, format=fmt)
    buffer.seek(0)
    return SimpleUploadedFile(filename, buffer.read(), content_type=f'image/{fmt.lower()}')


TEMP_MEDIA_ROOT = tempfile.mkdtemp()


@override_settings(MEDIA_ROOT=TEMP_MEDIA_ROOT)
class BloodBankDonorPortalTests(TestCase):
    @classmethod
    def tearDownClass(cls):
        shutil.rmtree(TEMP_MEDIA_ROOT, ignore_errors=True)
        super().tearDownClass()

    def setUp(self):
        self.user = User.objects.create_user(
            username='alice_donor',
            email='alice@example.com',
            password='OldStrongPassword@1',
            first_name='Alice',
            last_name='Morgan',
        )
        self.donor = Donor.objects.create(
            user=self.user,
            blood_group='A+',
            blood_group_status='verified',
        )
        self.profile = DonorProfile.objects.create(
            donor=self.donor,
            phone_number='+1 555 111 2222',
            date_of_birth=date(1995, 4, 12),
            gender='female',
            address='100 Main St',
            city='Austin',
            state='TX',
            postal_code='78701',
        )
        self.donation = BloodDonationRecord.objects.create(
            donor=self.donor,
            donation_date=date.today() - timedelta(days=90),
            blood_group_at_donation='A+',
            donation_type='whole_blood',
            units_donated=Decimal('1.00'),
            volume_ml=450,
            donation_center='Austin Central Blood Bank',
            status='completed',
        )

        # Second donor for authorization/isolation tests
        self.other_user = User.objects.create_user(
            username='bob_donor',
            email='bob@example.com',
            password='BobStrongPassword@1',
            first_name='Bob',
            last_name='Taylor',
        )
        self.other_donor = Donor.objects.create(user=self.other_user, blood_group='O-')
        DonorProfile.objects.create(donor=self.other_donor)
        BloodDonationRecord.objects.create(
            donor=self.other_donor,
            donation_date=date.today() - timedelta(days=30),
            blood_group_at_donation='O-',
            donation_center='Secret Other Center',
            status='completed',
        )

    def test_protected_routes_require_login(self):
        protected_urls = [
            reverse('donors:dashboard'),
            reverse('donors:profile'),
            reverse('donors:donations'),
            reverse('donors:change_password'),
        ]
        for url in protected_urls:
            response = self.client.get(url)
            self.assertEqual(response.status_code, 302)
            self.assertIn(reverse('donors:login'), response.url)

    def test_registration_creates_user_donor_profile_and_hashes_password(self):
        response = self.client.post(
            reverse('donors:register'),
            {
                'username': 'new_donor_99',
                'first_name': 'Clara',
                'last_name': 'Oswald',
                'email': 'clara@example.com',
                'blood_group': 'B+',
                'password1': 'StrongPass@2026',
                'password2': 'StrongPass@2026',
            },
            follow=True,
        )
        self.assertEqual(response.status_code, 200)
        new_user = User.objects.get(username='new_donor_99')
        self.assertNotEqual(new_user.password, 'StrongPass@2026')
        self.assertTrue(new_user.check_password('StrongPass@2026'))
        self.assertEqual(new_user.donor.blood_group, 'B+')
        self.assertTrue(DonorProfile.objects.filter(donor=new_user.donor).exists())
        self.assertContains(response, 'Welcome back, Clara Oswald!')

    def test_login_and_logout_flow_destroys_session_and_shows_message(self):
        login_resp = self.client.post(
            reverse('donors:login'),
            {'username': 'alice_donor', 'password': 'OldStrongPassword@1'},
            follow=True,
        )
        self.assertEqual(login_resp.status_code, 200)
        self.assertContains(login_resp, 'Welcome back, Alice Morgan!')
        self.assertIn('no-store', login_resp.headers.get('Cache-Control', ''))

        logout_resp = self.client.post(reverse('donors:logout'), follow=True)
        self.assertRedirects(logout_resp, reverse('donors:login'))
        self.assertContains(logout_resp, 'You have been logged out securely.')

        # Subsequent dashboard access is blocked
        after_logout = self.client.get(reverse('donors:dashboard'))
        self.assertEqual(after_logout.status_code, 302)
        self.assertIn(reverse('donors:login'), after_logout.url)

    def test_dashboard_displays_summary_and_isolates_other_donor_records(self):
        self.client.force_login(self.user)
        response = self.client.get(reverse('donors:dashboard'))
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, 'Alice Morgan')
        self.assertContains(response, 'Austin Central Blood Bank')
        self.assertNotContains(response, 'Secret Other Center')
        self.assertContains(response, 'A+')

    def test_profile_update_persists_allowed_fields_and_locks_username_and_email(self):
        self.client.force_login(self.user)
        avatar = create_test_image()
        response = self.client.post(
            reverse('donors:profile'),
            {
                # Attempt tampering with immutable fields
                'username': 'hacked_username',
                'email': 'hacker@evil.com',
                # Valid permitted updates
                'first_name': 'Alicia',
                'last_name': 'Vance',
                'phone_number': '+1 555 999 0000',
                'date_of_birth': '1995-04-12',
                'gender': 'female',
                'blood_group': 'A+',  # unchanged
                'address': '250 Oak Blvd',
                'city': 'Houston',
                'state': 'TX',
                'postal_code': '77001',
                'country': 'United States',
                'emergency_contact_name': 'Mark Vance',
                'emergency_contact_phone': '+1 555 888 7777',
                'medical_notes': 'Updated notes',
                'profile_picture': avatar,
            },
            follow=True,
        )
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, 'Your donor profile has been updated successfully.')

        self.user.refresh_from_db()
        self.profile.refresh_from_db()
        # Immutable checks
        self.assertEqual(self.user.username, 'alice_donor')
        self.assertEqual(self.user.email, 'alice@example.com')
        # Updated checks
        self.assertEqual(self.user.first_name, 'Alicia')
        self.assertEqual(self.user.last_name, 'Vance')
        self.assertEqual(self.profile.city, 'Houston')
        self.assertEqual(self.profile.phone_number, '+1 555 999 0000')
        self.assertTrue(bool(self.profile.profile_picture))

    def test_blood_group_update_triggers_pending_verification(self):
        self.client.force_login(self.user)
        response = self.client.post(
            reverse('donors:profile'),
            {
                'first_name': 'Alice',
                'last_name': 'Morgan',
                'blood_group': 'AB+',
                'blood_group_change_reason': 'Hospital lab re-typing',
            },
            follow=True,
        )
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, 'pending clinical verification')

        self.donor.refresh_from_db()
        self.assertEqual(self.donor.blood_group, 'A+')
        self.assertEqual(self.donor.pending_blood_group, 'AB+')
        self.assertEqual(self.donor.blood_group_status, 'pending')
        self.assertTrue(
            BloodGroupVerificationRequest.objects.filter(
                donor=self.donor,
                previous_blood_group='A+',
                requested_blood_group='AB+',
                status='pending',
            ).exists()
        )

    def test_profile_rejects_underage_date_of_birth(self):
        self.client.force_login(self.user)
        too_young = (date.today() - timedelta(days=365 * 15)).isoformat()
        response = self.client.post(
            reverse('donors:profile'),
            {
                'first_name': 'Alice',
                'last_name': 'Morgan',
                'blood_group': 'A+',
                'date_of_birth': too_young,
            },
        )
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, 'at least 18 years old')

    def test_change_password_validation_and_success(self):
        self.client.force_login(self.user)

        # Wrong current password
        bad_old = self.client.post(
            reverse('donors:change_password'),
            {
                'old_password': 'WrongPassword!1',
                'new_password1': 'NewStrongPass@2026',
                'new_password2': 'NewStrongPass@2026',
            },
        )
        self.assertContains(bad_old, 'Your old password was entered incorrectly')

        # Mismatched new passwords
        mismatch = self.client.post(
            reverse('donors:change_password'),
            {
                'old_password': 'OldStrongPassword@1',
                'new_password1': 'NewStrongPass@2026',
                'new_password2': 'DifferentPass@2026',
            },
        )
        self.assertContains(mismatch, 'password fields didn')

        # Valid change
        success = self.client.post(
            reverse('donors:change_password'),
            {
                'old_password': 'OldStrongPassword@1',
                'new_password1': 'NewStrongPass@2026',
                'new_password2': 'NewStrongPass@2026',
            },
            follow=True,
        )
        self.assertContains(success, 'Your password has been updated securely.')
        self.user.refresh_from_db()
        self.assertTrue(self.user.check_password('NewStrongPass@2026'))

    def test_donation_record_database_check_constraints(self):
        with self.assertRaises(IntegrityError):
            with transaction.atomic():
                BloodDonationRecord.objects.create(
                    donor=self.donor,
                    donation_date=date.today(),
                    blood_group_at_donation='A+',
                    units_donated=Decimal('1.00'),
                    volume_ml=0,
                    donation_center='Constraint Test Center',
                )
