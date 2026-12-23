from datetime import timedelta
from decimal import Decimal
import uuid

from django.conf import settings
from django.core.validators import MinValueValidator, RegexValidator
from django.db import models
from django.db.models import Sum
from django.utils import timezone


BLOOD_GROUP_CHOICES = [
    ('A+', 'A+'),
    ('A-', 'A-'),
    ('B+', 'B+'),
    ('B-', 'B-'),
    ('AB+', 'AB+'),
    ('AB-', 'AB-'),
    ('O+', 'O+'),
    ('O-', 'O-'),
]

GENDER_CHOICES = [
    ('male', 'Male'),
    ('female', 'Female'),
    ('non_binary', 'Non-Binary'),
    ('prefer_not_to_say', 'Prefer not to say'),
]

BLOOD_GROUP_STATUS_CHOICES = [
    ('verified', 'Verified'),
    ('pending', 'Pending Verification'),
    ('unverified', 'Unverified'),
]

DONATION_TYPE_CHOICES = [
    ('whole_blood', 'Whole Blood'),
    ('platelets', 'Platelets'),
    ('plasma', 'Plasma'),
    ('double_red', 'Double Red Cells'),
]

DONATION_STATUS_CHOICES = [
    ('completed', 'Completed'),
    ('scheduled', 'Scheduled'),
    ('deferred', 'Deferred'),
]

VERIFICATION_REQUEST_STATUS_CHOICES = [
    ('pending', 'Pending Review'),
    ('approved', 'Approved'),
    ('rejected', 'Rejected'),
]

phone_validator = RegexValidator(
    regex=r'^\+?[0-9\s\-\(\)]{7,20}$',
    message='Enter a valid phone number (7 to 20 digits, spaces, hyphens, or leading +).',
)


def generate_donor_code() -> str:
    """Generate a unique human-readable donor identifier."""
    year = timezone.now().year
    token = uuid.uuid4().hex[:6].upper()
    return f'BB-{year}-{token}'


def generate_donation_code() -> str:
    """Generate a unique human-readable blood donation record identifier."""
    year = timezone.now().year
    token = uuid.uuid4().hex[:6].upper()
    return f'DON-{year}-{token}'


class Donor(models.Model):
    """Core donor information linked 1-to-1 with Django's User authentication model."""

    user = models.OneToOneField(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name='donor',
    )
    donor_code = models.CharField(
        max_length=24,
        unique=True,
        default=generate_donor_code,
        editable=False,
    )
    blood_group = models.CharField(
        max_length=3,
        choices=BLOOD_GROUP_CHOICES,
        default='O+',
    )
    pending_blood_group = models.CharField(
        max_length=3,
        choices=BLOOD_GROUP_CHOICES,
        blank=True,
        default='',
    )
    blood_group_status = models.CharField(
        max_length=20,
        choices=BLOOD_GROUP_STATUS_CHOICES,
        default='unverified',
    )
    blood_group_verified_at = models.DateTimeField(null=True, blank=True)
    is_eligible = models.BooleanField(default=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        db_table = 'donors_donor'
        ordering = ['-created_at']
        indexes = [
            models.Index(fields=['blood_group'], name='idx_donor_blood_group'),
            models.Index(fields=['donor_code'], name='idx_donor_code'),
        ]

    def __str__(self) -> str:
        full_name = self.user.get_full_name() or self.user.username
        return f'{full_name} ({self.donor_code} - {self.blood_group})'

    @property
    def display_name(self) -> str:
        full_name = self.user.get_full_name().strip()
        return full_name if full_name else self.user.username

    @property
    def completed_donations(self):
        return self.donations.filter(status='completed').order_by('-donation_date', '-created_at')

    @property
    def total_donations_count(self) -> int:
        return self.completed_donations.count()

    @property
    def total_units_donated(self) -> Decimal:
        agg = self.completed_donations.aggregate(total=Sum('units_donated'))
        return agg['total'] or Decimal('0.00')

    @property
    def total_volume_ml(self) -> int:
        agg = self.completed_donations.aggregate(total=Sum('volume_ml'))
        return agg['total'] or 0

    @property
    def last_donation(self):
        return self.completed_donations.first()

    @property
    def last_donation_date(self):
        last = self.last_donation
        return last.donation_date if last else None

    @property
    def next_eligible_date(self):
        """Standard 56-day (8-week) whole-blood recovery interval."""
        if not self.last_donation_date:
            return timezone.localdate()
        return self.last_donation_date + timedelta(days=56)

    @property
    def is_currently_eligible_by_date(self) -> bool:
        if not self.is_eligible:
            return False
        if not self.last_donation_date:
            return True
        return timezone.localdate() >= self.next_eligible_date

    @property
    def days_until_eligible(self) -> int:
        if not self.last_donation_date:
            return 0
        delta = (self.next_eligible_date - timezone.localdate()).days
        return max(delta, 0)

    def get_completion_summary(self) -> dict:
        """Calculate dynamic profile completion percentage and field checklist."""
        profile = getattr(self, 'profile', None)
        checks = [
            ('Full Name', bool(self.user.first_name and self.user.last_name)),
            ('Blood Group', bool(self.blood_group)),
            ('Contact Number', bool(profile and profile.phone_number)),
            ('Date of Birth', bool(profile and profile.date_of_birth)),
            ('Gender', bool(profile and profile.gender)),
            ('Street Address', bool(profile and profile.address)),
            ('City & State', bool(profile and profile.city and profile.state)),
            ('Postal Code', bool(profile and profile.postal_code)),
            (
                'Emergency Contact',
                bool(profile and profile.emergency_contact_name and profile.emergency_contact_phone),
            ),
            ('Profile Picture', bool(profile and profile.profile_picture)),
        ]
        completed = sum(1 for _, is_done in checks if is_done)
        total = len(checks)
        percentage = round((completed / total) * 100) if total else 0
        items = [{'label': label, 'completed': is_done} for label, is_done in checks]
        return {
            'percentage': percentage,
            'completed_count': completed,
            'total_count': total,
            'items': items,
            'missing_items': [item['label'] for item in items if not item['completed']],
        }


class DonorProfile(models.Model):
    """Extended personal, contact, and location profile for a donor."""

    donor = models.OneToOneField(
        Donor,
        on_delete=models.CASCADE,
        related_name='profile',
    )
    phone_number = models.CharField(
        max_length=20,
        blank=True,
        default='',
        validators=[phone_validator],
    )
    date_of_birth = models.DateField(null=True, blank=True)
    gender = models.CharField(
        max_length=20,
        choices=GENDER_CHOICES,
        blank=True,
        default='',
    )
    address = models.CharField(max_length=255, blank=True, default='')
    city = models.CharField(max_length=100, blank=True, default='')
    state = models.CharField(max_length=100, blank=True, default='')
    postal_code = models.CharField(max_length=20, blank=True, default='')
    country = models.CharField(max_length=100, blank=True, default='United States')
    emergency_contact_name = models.CharField(max_length=120, blank=True, default='')
    emergency_contact_phone = models.CharField(
        max_length=20,
        blank=True,
        default='',
        validators=[phone_validator],
    )
    profile_picture = models.ImageField(
        upload_to='profile_pics/',
        null=True,
        blank=True,
    )
    medical_notes = models.TextField(blank=True, default='')
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        db_table = 'donors_donorprofile'

    def __str__(self) -> str:
        return f'Profile for {self.donor.display_name}'

    @property
    def full_location(self) -> str:
        parts = [p for p in (self.address, self.city, self.state, self.postal_code, self.country) if p]
        return ', '.join(parts)


class BloodDonationRecord(models.Model):
    """Historical and scheduled blood donation records for a donor."""

    donor = models.ForeignKey(
        Donor,
        on_delete=models.CASCADE,
        related_name='donations',
    )
    donation_code = models.CharField(
        max_length=25,
        unique=True,
        default=generate_donation_code,
        editable=False,
    )
    donation_date = models.DateField()
    blood_group_at_donation = models.CharField(
        max_length=3,
        choices=BLOOD_GROUP_CHOICES,
    )
    donation_type = models.CharField(
        max_length=20,
        choices=DONATION_TYPE_CHOICES,
        default='whole_blood',
    )
    units_donated = models.DecimalField(
        max_digits=4,
        decimal_places=2,
        default=Decimal('1.00'),
        validators=[MinValueValidator(Decimal('0.25'))],
    )
    volume_ml = models.PositiveIntegerField(
        default=450,
        validators=[MinValueValidator(50)],
    )
    donation_center = models.CharField(max_length=150)
    hemoglobin_g_dl = models.DecimalField(
        max_digits=4,
        decimal_places=1,
        null=True,
        blank=True,
    )
    status = models.CharField(
        max_length=20,
        choices=DONATION_STATUS_CHOICES,
        default='completed',
    )
    notes = models.TextField(blank=True, default='')
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        db_table = 'donors_blooddonationrecord'
        ordering = ['-donation_date', '-created_at']
        indexes = [
            models.Index(fields=['donor', '-donation_date'], name='idx_donation_donor_date'),
            models.Index(fields=['status'], name='idx_donation_status'),
        ]
        constraints = [
            models.CheckConstraint(
                condition=models.Q(volume_ml__gt=0),
                name='chk_donation_volume_positive',
            ),
            models.CheckConstraint(
                condition=models.Q(units_donated__gt=0),
                name='chk_donation_units_positive',
            ),
        ]

    def __str__(self) -> str:
        return f'{self.donation_code} - {self.donor.display_name} ({self.donation_date})'


class BloodGroupVerificationRequest(models.Model):
    """Audit trail for donor blood group updates pending clinical verification."""

    donor = models.ForeignKey(
        Donor,
        on_delete=models.CASCADE,
        related_name='verification_requests',
    )
    previous_blood_group = models.CharField(max_length=3, choices=BLOOD_GROUP_CHOICES)
    requested_blood_group = models.CharField(max_length=3, choices=BLOOD_GROUP_CHOICES)
    reason = models.CharField(max_length=255, blank=True, default='')
    status = models.CharField(
        max_length=20,
        choices=VERIFICATION_REQUEST_STATUS_CHOICES,
        default='pending',
    )
    reviewed_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name='reviewed_blood_group_requests',
    )
    reviewed_at = models.DateTimeField(null=True, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        db_table = 'donors_bloodgroupverificationrequest'
        ordering = ['-created_at']
        indexes = [
            models.Index(fields=['donor', 'status'], name='idx_bg_req_donor_status'),
        ]

    def __str__(self) -> str:
        return (
            f'{self.donor.donor_code}: {self.previous_blood_group} -> '
            f'{self.requested_blood_group} ({self.status})'
        )
