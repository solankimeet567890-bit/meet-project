from datetime import date
from io import BytesIO

from django import forms
from django.contrib.auth import get_user_model
from django.contrib.auth.forms import AuthenticationForm, PasswordChangeForm, UserCreationForm
from django.core.exceptions import ValidationError
from django.db import transaction
from PIL import Image, UnidentifiedImageError

from .models import (
    BLOOD_GROUP_CHOICES,
    GENDER_CHOICES,
    BloodGroupVerificationRequest,
    Donor,
    DonorProfile,
    phone_validator,
)

User = get_user_model()

MAX_AVATAR_SIZE_BYTES = 2 * 1024 * 1024  # 2 MB
ALLOWED_IMAGE_FORMATS = {'JPEG', 'PNG', 'WEBP', 'GIF'}


class DonorLoginForm(AuthenticationForm):
    """Bootstrap-styled login form for registered donors."""

    username = forms.CharField(
        max_length=150,
        widget=forms.TextInput(
            attrs={
                'class': 'form-control form-control-lg',
                'placeholder': 'Enter your username',
                'autocomplete': 'username',
                'autofocus': True,
            }
        ),
    )
    password = forms.CharField(
        strip=False,
        widget=forms.PasswordInput(
            attrs={
                'class': 'form-control form-control-lg',
                'placeholder': 'Enter your password',
                'autocomplete': 'current-password',
                'id': 'id_login_password',
            }
        ),
    )


class DonorRegistrationForm(UserCreationForm):
    """Registration form creating User, Donor, and DonorProfile atomically."""

    first_name = forms.CharField(
        max_length=150,
        required=True,
        widget=forms.TextInput(
            attrs={'class': 'form-control', 'placeholder': 'First name'}
        ),
    )
    last_name = forms.CharField(
        max_length=150,
        required=True,
        widget=forms.TextInput(
            attrs={'class': 'form-control', 'placeholder': 'Last name'}
        ),
    )
    email = forms.EmailField(
        required=True,
        widget=forms.EmailInput(
            attrs={'class': 'form-control', 'placeholder': 'name@example.com'}
        ),
    )
    blood_group = forms.ChoiceField(
        choices=BLOOD_GROUP_CHOICES,
        required=True,
        widget=forms.Select(attrs={'class': 'form-select'}),
    )

    class Meta:
        model = User
        fields = ('username', 'first_name', 'last_name', 'email', 'password1', 'password2')

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields['username'].widget.attrs.update(
            {'class': 'form-control', 'placeholder': 'Choose a unique username'}
        )
        self.fields['password1'].widget.attrs.update(
            {
                'class': 'form-control',
                'placeholder': 'Create a strong password',
                'id': 'id_reg_password1',
            }
        )
        self.fields['password2'].widget.attrs.update(
            {
                'class': 'form-control',
                'placeholder': 'Confirm your password',
                'id': 'id_reg_password2',
            }
        )

    def clean_email(self):
        email = self.cleaned_data.get('email', '').strip().lower()
        if User.objects.filter(email__iexact=email).exists():
            raise ValidationError('An account with this email address already exists.')
        return email

    def clean_first_name(self):
        value = self.cleaned_data.get('first_name', '').strip()
        if not value:
            raise ValidationError('First name is required.')
        return value

    def clean_last_name(self):
        value = self.cleaned_data.get('last_name', '').strip()
        if not value:
            raise ValidationError('Last name is required.')
        return value

    @transaction.atomic
    def save(self, commit=True):
        user = super().save(commit=False)
        user.email = self.cleaned_data['email']
        user.first_name = self.cleaned_data['first_name']
        user.last_name = self.cleaned_data['last_name']
        if commit:
            user.save()
            donor = Donor.objects.create(
                user=user,
                blood_group=self.cleaned_data['blood_group'],
                blood_group_status='unverified',
            )
            DonorProfile.objects.create(donor=donor)
        return user


class DonorProfileUpdateForm(forms.Form):
    """
    Profile management form.
    Security invariant: username and email are explicitly read-only (disabled=True)
    and are never modified when saving.
    """

    username = forms.CharField(
        required=False,
        disabled=True,
        widget=forms.TextInput(
            attrs={'class': 'form-control bg-light', 'readonly': 'readonly'}
        ),
        help_text='Username is permanent and cannot be modified.',
    )
    email = forms.EmailField(
        required=False,
        disabled=True,
        widget=forms.EmailInput(
            attrs={'class': 'form-control bg-light', 'readonly': 'readonly'}
        ),
        help_text='Email address is locked for account security.',
    )
    first_name = forms.CharField(
        max_length=150,
        required=True,
        widget=forms.TextInput(attrs={'class': 'form-control', 'placeholder': 'First name'}),
    )
    last_name = forms.CharField(
        max_length=150,
        required=True,
        widget=forms.TextInput(attrs={'class': 'form-control', 'placeholder': 'Last name'}),
    )
    phone_number = forms.CharField(
        max_length=20,
        required=False,
        validators=[phone_validator],
        widget=forms.TextInput(
            attrs={'class': 'form-control', 'placeholder': '+1 (555) 123-4567'}
        ),
    )
    date_of_birth = forms.DateField(
        required=False,
        widget=forms.DateInput(attrs={'class': 'form-control', 'type': 'date'}),
    )
    gender = forms.ChoiceField(
        choices=[('', 'Select gender...')] + GENDER_CHOICES,
        required=False,
        widget=forms.Select(attrs={'class': 'form-select'}),
    )
    blood_group = forms.ChoiceField(
        choices=BLOOD_GROUP_CHOICES,
        required=True,
        widget=forms.Select(attrs={'class': 'form-select'}),
        help_text='Changing your blood group submits a clinical verification request.',
    )
    blood_group_change_reason = forms.CharField(
        max_length=255,
        required=False,
        widget=forms.TextInput(
            attrs={
                'class': 'form-control',
                'placeholder': 'Optional note/lab reference if requesting blood group update',
            }
        ),
    )
    address = forms.CharField(
        max_length=255,
        required=False,
        widget=forms.TextInput(
            attrs={'class': 'form-control', 'placeholder': 'Street address, apt/suite'}
        ),
    )
    city = forms.CharField(
        max_length=100,
        required=False,
        widget=forms.TextInput(attrs={'class': 'form-control', 'placeholder': 'City'}),
    )
    state = forms.CharField(
        max_length=100,
        required=False,
        widget=forms.TextInput(attrs={'class': 'form-control', 'placeholder': 'State / Province'}),
    )
    postal_code = forms.CharField(
        max_length=20,
        required=False,
        widget=forms.TextInput(attrs={'class': 'form-control', 'placeholder': 'Postal / ZIP code'}),
    )
    country = forms.CharField(
        max_length=100,
        required=False,
        widget=forms.TextInput(attrs={'class': 'form-control', 'placeholder': 'Country'}),
    )
    emergency_contact_name = forms.CharField(
        max_length=120,
        required=False,
        widget=forms.TextInput(
            attrs={'class': 'form-control', 'placeholder': 'Emergency contact full name'}
        ),
    )
    emergency_contact_phone = forms.CharField(
        max_length=20,
        required=False,
        validators=[phone_validator],
        widget=forms.TextInput(
            attrs={'class': 'form-control', 'placeholder': '+1 (555) 987-6543'}
        ),
    )
    medical_notes = forms.CharField(
        required=False,
        widget=forms.Textarea(
            attrs={
                'class': 'form-control',
                'rows': 3,
                'placeholder': 'Allergies, medications, or donor preferences (optional)',
            }
        ),
    )
    profile_picture = forms.ImageField(
        required=False,
        widget=forms.FileInput(
            attrs={'class': 'form-control', 'accept': 'image/png,image/jpeg,image/webp,image/gif'}
        ),
    )
    remove_profile_picture = forms.BooleanField(
        required=False,
        widget=forms.CheckboxInput(attrs={'class': 'form-check-input'}),
    )

    def __init__(self, *args, donor: Donor, **kwargs):
        self.donor = donor
        self.user = donor.user
        self.profile = donor.profile
        initial = kwargs.setdefault('initial', {})
        initial.setdefault('username', self.user.username)
        initial.setdefault('email', self.user.email)
        initial.setdefault('first_name', self.user.first_name)
        initial.setdefault('last_name', self.user.last_name)
        initial.setdefault('phone_number', self.profile.phone_number)
        initial.setdefault('date_of_birth', self.profile.date_of_birth)
        initial.setdefault('gender', self.profile.gender)
        initial.setdefault(
            'blood_group',
            self.donor.pending_blood_group or self.donor.blood_group,
        )
        initial.setdefault('address', self.profile.address)
        initial.setdefault('city', self.profile.city)
        initial.setdefault('state', self.profile.state)
        initial.setdefault('postal_code', self.profile.postal_code)
        initial.setdefault('country', self.profile.country)
        initial.setdefault('emergency_contact_name', self.profile.emergency_contact_name)
        initial.setdefault('emergency_contact_phone', self.profile.emergency_contact_phone)
        initial.setdefault('medical_notes', self.profile.medical_notes)
        super().__init__(*args, **kwargs)

    def clean_first_name(self):
        value = self.cleaned_data.get('first_name', '').strip()
        if not value:
            raise ValidationError('First name cannot be blank.')
        return value

    def clean_last_name(self):
        value = self.cleaned_data.get('last_name', '').strip()
        if not value:
            raise ValidationError('Last name cannot be blank.')
        return value

    def clean_date_of_birth(self):
        dob = self.cleaned_data.get('date_of_birth')
        if not dob:
            return dob
        today = date.today()
        if dob >= today:
            raise ValidationError('Date of birth must be in the past.')
        age = today.year - dob.year - ((today.month, today.day) < (dob.month, dob.day))
        if age < 18:
            raise ValidationError('Registered blood donors must be at least 18 years old.')
        if age > 80:
            raise ValidationError('Please enter a valid date of birth (donor age must be 80 or under).')
        return dob

    def clean_profile_picture(self):
        image_file = self.cleaned_data.get('profile_picture')
        if not image_file:
            return image_file
        if image_file.size > MAX_AVATAR_SIZE_BYTES:
            raise ValidationError('Profile picture must be smaller than 2 MB.')
        try:
            raw = image_file.read()
            img = Image.open(BytesIO(raw))
            img.verify()
            if img.format not in ALLOWED_IMAGE_FORMATS:
                raise ValidationError('Unsupported image format. Please upload JPG, PNG, WEBP, or GIF.')
            image_file.seek(0)
        except (UnidentifiedImageError, OSError) as exc:
            raise ValidationError('Uploaded file is not a valid image.') from exc
        return image_file

    @transaction.atomic
    def save(self) -> dict:
        """
        Persist permitted profile updates while keeping username & email immutable.
        Returns metadata describing whether blood group verification was triggered.
        """
        data = self.cleaned_data

        # Explicitly update ONLY first_name and last_name on User; never username or email.
        self.user.first_name = data['first_name']
        self.user.last_name = data['last_name']
        self.user.save(update_fields=['first_name', 'last_name'])

        # Handle blood group update subject to verification
        submitted_bg = data['blood_group']
        current_effective_bg = self.donor.pending_blood_group or self.donor.blood_group
        blood_group_verification_triggered = False

        if submitted_bg != current_effective_bg:
            if submitted_bg == self.donor.blood_group and self.donor.pending_blood_group:
                # Donor reverted back to their existing blood group
                self.donor.pending_blood_group = ''
                self.donor.blood_group_status = (
                    'verified' if self.donor.blood_group_verified_at else 'unverified'
                )
                self.donor.verification_requests.filter(status='pending').update(status='rejected')
            else:
                self.donor.pending_blood_group = submitted_bg
                self.donor.blood_group_status = 'pending'
                BloodGroupVerificationRequest.objects.create(
                    donor=self.donor,
                    previous_blood_group=self.donor.blood_group,
                    requested_blood_group=submitted_bg,
                    reason=data.get('blood_group_change_reason', '').strip(),
                    status='pending',
                )
                blood_group_verification_triggered = True
            self.donor.save()

        # Update DonorProfile fields
        self.profile.phone_number = data.get('phone_number', '').strip()
        self.profile.date_of_birth = data.get('date_of_birth')
        self.profile.gender = data.get('gender', '')
        self.profile.address = data.get('address', '').strip()
        self.profile.city = data.get('city', '').strip()
        self.profile.state = data.get('state', '').strip()
        self.profile.postal_code = data.get('postal_code', '').strip()
        self.profile.country = data.get('country', '').strip() or 'United States'
        self.profile.emergency_contact_name = data.get('emergency_contact_name', '').strip()
        self.profile.emergency_contact_phone = data.get('emergency_contact_phone', '').strip()
        self.profile.medical_notes = data.get('medical_notes', '').strip()

        if data.get('remove_profile_picture') and self.profile.profile_picture:
            self.profile.profile_picture.delete(save=False)
            self.profile.profile_picture = None
        elif data.get('profile_picture'):
            if self.profile.profile_picture:
                self.profile.profile_picture.delete(save=False)
            self.profile.profile_picture = data['profile_picture']

        self.profile.save()

        return {
            'blood_group_verification_triggered': blood_group_verification_triggered,
            'pending_blood_group': self.donor.pending_blood_group,
        }


class DonorPasswordChangeForm(PasswordChangeForm):
    """Secure password change form with strength & match validation."""

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields['old_password'].label = 'Current Password'
        self.fields['old_password'].widget.attrs.update(
            {
                'class': 'form-control',
                'placeholder': 'Enter your current password',
                'id': 'id_old_password',
                'autocomplete': 'current-password',
            }
        )
        self.fields['new_password1'].label = 'New Password'
        self.fields['new_password1'].widget.attrs.update(
            {
                'class': 'form-control',
                'placeholder': 'Enter new password',
                'id': 'id_new_password1',
                'autocomplete': 'new-password',
            }
        )
        self.fields['new_password2'].label = 'Confirm New Password'
        self.fields['new_password2'].widget.attrs.update(
            {
                'class': 'form-control',
                'placeholder': 'Re-enter new password',
                'id': 'id_new_password2',
                'autocomplete': 'new-password',
            }
        )

    def clean_new_password1(self):
        new_password = self.cleaned_data.get('new_password1')
        old_password = self.cleaned_data.get('old_password')
        if old_password and new_password and old_password == new_password:
            raise ValidationError('Your new password must be different from your current password.')
        return new_password
