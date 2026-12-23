from django.contrib import messages
from django.contrib.auth import login, logout, update_session_auth_hash
from django.contrib.auth.decorators import login_required
from django.shortcuts import redirect, render
from django.views.decorators.http import require_POST

from .forms import (
    DonorLoginForm,
    DonorPasswordChangeForm,
    DonorProfileUpdateForm,
    DonorRegistrationForm,
)
from .models import Donor, DonorProfile


def _get_or_create_donor(user) -> Donor:
    """Safely retrieve or initialize the Donor + DonorProfile for the authenticated user."""
    donor, _ = Donor.objects.get_or_create(user=user)
    DonorProfile.objects.get_or_create(donor=donor)
    return donor


def home_redirect_view(request):
    """Redirect root URL to dashboard if signed in, otherwise to login."""
    if request.user.is_authenticated:
        return redirect('donors:dashboard')
    return redirect('donors:login')


def login_view(request):
    """Authenticate a donor and redirect to the Donor Dashboard."""
    if request.user.is_authenticated:
        return redirect('donors:dashboard')

    if request.method == 'POST':
        form = DonorLoginForm(request, data=request.POST)
        if form.is_valid():
            user = form.get_user()
            login(request, user)
            donor = _get_or_create_donor(user)
            messages.success(request, f'Welcome back, {donor.display_name}!')
            next_url = request.POST.get('next') or request.GET.get('next')
            if next_url and next_url.startswith('/'):
                return redirect(next_url)
            return redirect('donors:dashboard')
        messages.error(request, 'Invalid username or password. Please try again.')
    else:
        form = DonorLoginForm(request)

    return render(
        request,
        'donors/login.html',
        {
            'form': form,
            'next': request.GET.get('next', ''),
        },
    )


def register_view(request):
    """Register a new donor account with secure password hashing."""
    if request.user.is_authenticated:
        return redirect('donors:dashboard')

    if request.method == 'POST':
        form = DonorRegistrationForm(request.POST)
        if form.is_valid():
            user = form.save()
            login(request, user)
            messages.success(
                request,
                f'Account created! Welcome to BloodLink, {user.donor.display_name}. '
                'Please complete your donor profile to stay donation-ready.',
            )
            return redirect('donors:dashboard')
        messages.error(request, 'Please correct the highlighted errors below.')
    else:
        form = DonorRegistrationForm()

    return render(request, 'donors/register.html', {'form': form})


@login_required
def dashboard_view(request):
    """Main Donor Dashboard showing summary metrics, completion status, and recent donations."""
    donor = _get_or_create_donor(request.user)
    completion = donor.get_completion_summary()
    recent_donations = donor.donations.all()[:5]

    context = {
        'active_nav': 'dashboard',
        'donor': donor,
        'profile': donor.profile,
        'completion': completion,
        'recent_donations': recent_donations,
        'total_donations': donor.total_donations_count,
        'total_units': donor.total_units_donated,
        'total_volume_ml': donor.total_volume_ml,
        'last_donation': donor.last_donation,
        'last_donation_date': donor.last_donation_date,
        'next_eligible_date': donor.next_eligible_date,
        'is_eligible_now': donor.is_currently_eligible_by_date,
        'days_until_eligible': donor.days_until_eligible,
    }
    return render(request, 'donors/dashboard.html', context)


@login_required
def donations_history_view(request):
    """Full donation history view scoped strictly to the logged-in donor."""
    donor = _get_or_create_donor(request.user)
    donations = donor.donations.all()

    status_filter = request.GET.get('status', '').strip()
    if status_filter in {'completed', 'scheduled', 'deferred'}:
        donations = donations.filter(status=status_filter)

    context = {
        'active_nav': 'donations',
        'donor': donor,
        'donations': donations,
        'status_filter': status_filter,
        'total_donations': donor.total_donations_count,
        'total_units': donor.total_units_donated,
        'total_volume_ml': donor.total_volume_ml,
    }
    return render(request, 'donors/donations.html', context)


@login_required
def profile_view(request):
    """
    My Profile section: view & edit permitted donor details.
    Username and email are read-only and never modified.
    """
    donor = _get_or_create_donor(request.user)

    if request.method == 'POST':
        form = DonorProfileUpdateForm(request.POST, request.FILES, donor=donor)
        if form.is_valid():
            result = form.save()
            if result['blood_group_verification_triggered']:
                messages.warning(
                    request,
                    f"Your profile was updated. Blood group change to {result['pending_blood_group']} "
                    'has been submitted and is pending clinical verification.',
                )
            else:
                messages.success(request, 'Your donor profile has been updated successfully.')
            return redirect('donors:profile')
        messages.error(request, 'Could not update profile. Please fix the errors below.')
    else:
        form = DonorProfileUpdateForm(donor=donor)

    verification_requests = donor.verification_requests.all()[:5]

    return render(
        request,
        'donors/profile.html',
        {
            'active_nav': 'profile',
            'donor': donor,
            'profile': donor.profile,
            'form': form,
            'completion': donor.get_completion_summary(),
            'verification_requests': verification_requests,
        },
    )


@login_required
def change_password_view(request):
    """Change Password section with current password check and strength validation."""
    donor = _get_or_create_donor(request.user)

    if request.method == 'POST':
        form = DonorPasswordChangeForm(request.user, request.POST)
        if form.is_valid():
            user = form.save()
            update_session_auth_hash(request, user)
            messages.success(
                request,
                'Your password has been updated securely. Your active session remains protected.',
            )
            return redirect('donors:change_password')
        messages.error(request, 'Password update failed. Please review the errors below.')
    else:
        form = DonorPasswordChangeForm(request.user)

    return render(
        request,
        'donors/change_password.html',
        {
            'active_nav': 'change_password',
            'donor': donor,
            'form': form,
        },
    )


@require_POST
def logout_view(request):
    """Securely destroy authenticated session, redirect to login, and display confirmation."""
    logout(request)
    messages.success(request, 'You have been logged out securely. Sign in again to access your dashboard.')
    return redirect('donors:login')
